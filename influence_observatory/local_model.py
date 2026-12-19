"""Single-model English inference with a bounded worker and a revalidated local journal."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, TimeoutError as WorkerTimeout
from copy import deepcopy
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import model_worker as worker
from .ingest import file_hash, stable_hash
from .model_grounding import GroundingError, ground
from .narrative import DEFAULT_CONFIG, _groups, _prepare
from .open_analysis import _by_target, _context_size

ERRORS = {
    "missing_dependency": "Pinned weights or local runtime unavailable. No fallback was used.",
    "timeout": "The worker exceeded its deadline and was stopped.",
    "resource_limit": "Input, generation, call or study limit exceeded. No partial output accepted.",
    "malformed_output": "Invalid structured output. The reading was withheld.",
    "invalid_evidence": "The passage or target could not be located unambiguously.",
    "unsupported_inference": "Insufficient context or unresolved reference.",
    "wrong_speaker": "The cited voice does not support that attribution.",
    "cache_invalid": "Incompatible or damaged prediction cache entry.",
    "replay_missing": "No recorded response matches this exact input.",
}
LIMITS = {"max_context_chars": 2000, "max_field_chars": 4000, "call_seconds": 45,
          "max_occurrences": 8, "retries": 0}


def identity(test=False):
    return {"name": "open-model", "revision": "0.6.5-r1", "kind": "test double" if test else "local instruction model",
            "model": "test double" if test else worker.MODEL, "digest": "test" if test else worker.DIGEST,
            "runtime": "test" if test else "llama-cpp-python " + worker.RUNTIME,
            "prompt_revision": "stance-en/2", "schema_revision": "readings/1",
            "prompt_sha256": stable_hash([worker.SYSTEM, worker.DISCOVERY, worker.SUPPLIED, worker.TEMPLATE,
                                          worker.GRAMMAR, worker.ROOTS]),
            "decoding": dict(worker.DECODING), "limits": dict(LIMITS),
            "score_semantics": "Uncalibrated proposed reading. Verify the source and speaker."}


def _failure(error, mode, **cost):
    return {"mode": mode, "error": error, "calls": 0, "seconds": 0, "prompt_tokens": 0,
            "output_tokens": 0, **cost}


def _status(error):
    return error if error in ("resource_limit", "timeout", "missing_dependency") else "invalid_output"


class ModelSession:
    """A single serial session. The worker accepts only text fields, never callbacks or tools."""

    def __init__(self, model_path, *, checkpoint=None, max_calls=500, wall_seconds=2400,
                 replay=False, transport=None):
        if type(max_calls) is not int or not 1 <= max_calls <= 500:
            raise ValueError("Model call budget must be in 1..500")
        if type(wall_seconds) is not int or not 1 <= wall_seconds <= 2400:
            raise ValueError("Study deadline must be in 1..2400 seconds")
        if replay and (not checkpoint or model_path or transport):
            raise ValueError("Replay uses only a recorded journal")
        self.identity = identity(transport is not None)
        self._path = Path(model_path) if model_path else None
        self._transport = transport
        self._worker = None
        self._executor = None
        self._replay = replay
        self._journal = Path(checkpoint) if checkpoint else None
        self._entries = {}
        self._available = None
        self._started = time.monotonic()
        self._max_calls, self._wall_seconds = max_calls, wall_seconds
        self._spent = self._previous = self._hits = 0
        self._modes, self._errors, self._usage = Counter(), Counter(), Counter()
        self._header = {"format": "local-readings/1", "identity": self.identity,
                        "max_calls": max_calls, "wall_seconds": wall_seconds}
        if self._journal and self._journal.exists():
            with self._journal.open(encoding="utf-8") as stream:
                if json.loads(next(stream, "null")) != self._header:
                    raise ValueError("Journal configuration changed. Use a new checkpoint.")
                for line in stream:
                    entry = json.loads(line)
                    key = entry.get("key") if isinstance(entry, dict) else None
                    if not isinstance(key, str) or key in self._entries or not self._valid(entry, key):
                        raise ValueError("Damaged or repeated journal entry")
                    self._entries[key] = entry
                    self._spent += entry["cost"]["calls"]
                    self._previous += entry["cost"]["seconds"]
        elif replay:
            raise ValueError("Replay journal is missing")
        self._before = self._spent

    @staticmethod
    def _valid(entry, key):
        if not isinstance(entry, dict) or set(entry) != {"key", "raw", "cost", "digest"}:
            return False
        cost = entry["cost"]
        return (isinstance(cost, dict) and set(cost) == {"calls", "seconds", "mode", "error", "prompt_tokens", "output_tokens"}
                and cost["mode"] in ("fresh", "test_double", "unavailable") and cost["calls"] in (0, 1)
                and all(type(cost[k]) in (int, float) and 0 <= cost[k] < 100000
                        for k in ("seconds", "prompt_tokens", "output_tokens"))
                and (cost["error"] is None or isinstance(cost["error"], str) and cost["error"] in ERRORS)
                and entry["key"] == key and entry["digest"] == stable_hash([key, entry["raw"], cost]))

    def _record(self, key, raw, cost, cache):
        entry = {"key": key, "raw": raw, "cost": cost, "digest": stable_hash([key, raw, cost])}
        if self._journal:
            self._journal.parent.mkdir(parents=True, exist_ok=True)
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
            with os.fdopen(os.open(self._journal, flags, 0o600), "a", encoding="utf-8") as f:
                if f.tell() == 0:
                    f.write(json.dumps(self._header) + "\n")
                f.write(json.dumps(entry, allow_nan=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
        self._entries[key] = entry
        if cache is not None and not cost["error"]:
            cache[key] = deepcopy(entry)

    def _exchange(self, request):
        if self._transport is not None:
            return {"raw": self._transport(request)}
        if self._worker is None:
            self._worker = subprocess.Popen([sys.executable, "-m", "influence_observatory.model_worker", str(self._path)],
                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self._worker.stdin.write((json.dumps(request) + "\n").encode())
        self._worker.stdin.flush()
        line = self._worker.stdout.readline(65536)
        if not line:
            raise OSError("Worker unavailable")
        return json.loads(line)

    def _stop(self):
        if self._worker is not None:
            self._worker.kill()
            self._worker.wait()
            self._worker.stdin.close()
            self._worker.stdout.close()
            self._worker = None

    def close(self):
        self._stop()
        if self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _call(self, request):
        mode = "test_double" if self._transport else "fresh"
        if not self._transport and self._available is None:
            try:
                self._available = bool(self._path and self._path.is_file()
                                       and version("llama-cpp-python") == worker.RUNTIME
                                       and file_hash(self._path) == worker.DIGEST)
            except (OSError, PackageNotFoundError):
                self._available = False
        if self._available is False:
            return None, _failure("missing_dependency", "unavailable")
        remaining = self._wall_seconds - self._previous - (time.monotonic() - self._started)
        if remaining <= 0 or self._spent >= self._max_calls:
            return None, _failure("resource_limit", "unavailable")
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=1)
        self._spent += 1
        start = time.monotonic()
        response = {}
        try:
            future = self._executor.submit(self._exchange, request)
            response = future.result(timeout=min(remaining, LIMITS["call_seconds"]))
            error = response.get("error")
        except (WorkerTimeout, TimeoutError):
            self._stop()
            error = "timeout"
        except (OSError, ImportError):
            self._stop()
            self._available = False
            error = "missing_dependency"
        except (ValueError, TypeError, AttributeError):
            response, error = {}, "malformed_output"
        return response.get("raw"), _failure(error, mode, calls=1, seconds=round(time.monotonic()-start, 6),
                prompt_tokens=response.get("prompt_tokens", 0), output_tokens=response.get("output_tokens", 0))

    def _predict(self, source, settings, key, cache=None, target=None):
        base = _prepare(source, settings, limit_status="resource_limit")
        if base["analysis_status"] != "analyzed":
            base["inference"] = _failure("resource_limit" if base["analysis_status"] == "resource_limit" else None,
                                         "skipped")
            return base, {}
        request = {"text": base["text"], "post_type": base["post_type"], "context": base["context"]}
        if target is not None:
            request["supplied_target"] = target
        cached = key in self._entries or (not self._replay and cache is not None and key in cache)
        save = False
        raw = None
        if _context_size(base["context"]) > LIMITS["max_context_chars"]:
            cost = _failure("resource_limit", "skipped")
        elif cached:
            entry = self._entries[key] if key in self._entries else cache[key]
            if not self._valid(entry, key):
                cost = _failure("cache_invalid", "cache")
            else:
                self._hits += 1
                raw = entry["raw"]
                cost = _failure(entry["cost"]["error"], "replay" if self._replay else "cache")
        elif self._replay:
            cost = _failure("replay_missing", "replay")
        else:
            raw, cost = self._call(request)
            save = True
        row, catalog = base, {}
        if not cost["error"]:
            try:
                row, catalog = ground(base, raw, key, supplied_target=target)
            except GroundingError as exc:
                cost["error"] = exc.category
        if cost["error"]:
            error = cost["error"]
            self._errors[error] += 1
            row.update(analysis_status=_status(error), abstention_reason=ERRORS[error])
        if save:
            self._record(key, raw if not cost["error"] else None, cost, cache)
        row["inference"] = dict(cost)
        self._modes[cost["mode"]] += 1
        self._usage.update({k: cost[k] for k in ("seconds", "prompt_tokens", "output_tokens")})
        return row, catalog

    def classify(self, source, target):
        """A diagnostic only. The externally supplied topic never enters discovery."""
        if not isinstance(target, str) or not target.strip() or len(target) > 160:
            raise ValueError("Supply a nonempty target of at most 160 characters")
        key = stable_hash([self.identity, "supplied", source, target])
        settings = {**DEFAULT_CONFIG, "max_field_chars": LIMITS["max_field_chars"]}
        return self._predict(source, settings, key, target=target)[0]

    def stats(self):
        modes = list(self._modes)
        return {"mode": modes[0] if len(modes) == 1 else ("mixed" if modes else "unavailable"),
                "calls": self._spent - self._before, "prior_calls": self._before, "hits": self._hits,
                "seconds": round(self._usage["seconds"], 6), "prior_seconds": round(self._previous, 6),
                "prompt_tokens": self._usage["prompt_tokens"], "output_tokens": self._usage["output_tokens"],
                "max_calls": self._max_calls, "wall_seconds": self._wall_seconds, "errors": dict(self._errors)}


def run(records, fingerprint, settings, session, cache):
    meta = {"dataset_fingerprint": fingerprint, "backend": deepcopy(session.identity),
            "schema_version": "narrative/2", "codebook_version": "open-model/1", "config": settings}
    prefix = stable_hash(meta)
    rows, identities, targets = [], {}, {}
    for source in records:
        if len(rows) >= settings["max_records"]:
            raise ValueError("Too many narrative records. Narrow the input.")
        pid = source.get("post_id")
        if not isinstance(pid, str) or not pid or pid in identities:
            raise ValueError("Narrative analysis requires unique nonempty imported post IDs")
        key = stable_hash([prefix, source])
        row, catalog = session._predict(source, settings, key, cache)
        rows.append(row)
        targets.update(catalog)
        # Timing and cache hits must never invalidate a portable review.
        identities[pid] = [key, stable_hash({k: v for k, v in row.items() if k != "inference"})]
    rows.sort(key=lambda r: r["post_id"])
    counts = Counter(r["analysis_status"] for r in rows)
    hits = sum(r["inference"]["mode"] in ("replay", "cache") for r in rows)
    return {**meta, "run_id": "run-" + stable_hash([prefix, identities]), "inference": session.stats(),
            "records": rows, "groups": _groups(rows, targets), "target_groups": _by_target(rows),
            "target_catalog": {k: {"target": v[0], "topic": v[1]} for k, v in sorted(targets.items())},
            "scope": {"record_count": len(rows), "truncated": False, "sampled": False,
                      "incomplete_records": sum(counts[s] for s in ("missing_dependency", "resource_limit",
                                                                   "invalid_output", "timeout")),
                      "analysis_language": "English, explicitly identified in source metadata",
                      "status_counts": dict(sorted(counts.items())),
                      "aggregation": "original predictions within the imported corpus and date scope",
                      "offsets": "zero-based Unicode code points, end exclusive, indexed in the named source field",
                      "grouping": "whole claims by voice, context, target, wording and UTC day",
                      "pairwise_comparisons": 0},
            "cache_stats": {"enabled": True, "hits": hits, "misses": len(rows)-hits}}
