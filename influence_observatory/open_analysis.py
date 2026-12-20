"""Bounded, source-validated English issue discovery. No inference service or weights."""
from collections import Counter, defaultdict
from copy import deepcopy
import time

from .core import parse_timestamp
from .ingest import stable_hash
from .narrative import _groups, _normal, _prepare, _quote_ranges, validate_prediction


BACKEND = {"name": "open-en", "revision": "0.6.6-r1", "kind": "local deterministic English clause grammar",
           "score_semantics": "categorical rule match, no probability of correctness"}
LIMITS = {"max_context_chars": 20000, "timeout_ms": 30000}
FAILURES = {"invalid_output", "missing_dependency", "resource_limit"}


def _signature(row, claim):
    """Keep context and the expression intact. Identical objects alone are insufficient."""
    role = claim["speaker_role"]
    if role == "author":
        who = ["account", row["account_id"]] if row["account_id"] else ["unknown", row["post_id"]]
    else:
        who = ["reported", _normal(claim["speaker"])]
    day = parse_timestamp(row["timestamp"]).date().isoformat() if row["timestamp"] else None
    context = stable_hash([row["context"], _normal(row["text"] or "").rstrip(".!")])
    return ["open-passage", claim["target_id"], claim["stance"], who, day, row["post_type"],
            context, _normal(claim["label"]).rstrip(".!")]


def _validate(row, base, source):
    """Check the grammar's output before caching and again on cache reads."""
    writable = {"topics", "stances", "claims", "analysis_status", "abstention_reason"}
    if (not isinstance(row, dict) or row.keys() != base.keys() or
            any(row[k] != base[k] for k in base.keys() - writable) or
            row["analysis_status"] not in {"analyzed", "partial", "abstained"} or
            bool(row["claims"]) != (row["analysis_status"] != "abstained") or
            (row["analysis_status"] == "analyzed" and row["abstention_reason"] is not None) or
            (row["analysis_status"] != "analyzed" and not isinstance(row["abstention_reason"], str))):
        raise ValueError("Unexpected output fields, source or status")
    if len(row["stances"]) > 128 or len(row["claims"]) > 64:
        raise TimeoutError("Occurrence limit exceeded.")
    targets, readings = {}, set()
    quotes = _quote_ranges(base["text"] or "")
    fields = {"id", "target", "target_id", "speaker", "speaker_role", "label", "evidence", "target_evidence"}
    for kind in ("stances", "claims"):
        for item in row[kind]:
            if item.keys() != (fields if kind == "stances" else fields | {"stance"}):
                raise ValueError("Unexpected annotation fields")
            e, t = item["evidence"], item["target_evidence"]
            if e.keys() != {"field", "text", "start", "end"} or t.keys() != e.keys():
                raise ValueError("Unexpected evidence fields")
            label = _normal(t["text"])
            key = "open-" + stable_hash(label)[:24]
            if (not label or item["target"] != label or item["target_id"] != key or
                    t["field"] != e["field"] or type(t["start"]) is not int or type(t["end"]) is not int or
                    not e["start"] <= t["start"] < t["end"] <= e["end"] or
                    e["text"][t["start"]-e["start"]:t["end"]-e["start"]] != t["text"]):
                raise ValueError("Target does not reconstruct within its passage")
            targets[key] = (label, label, "")
            voice = item["speaker_role"]
            if voice == "author":
                # A marker can cite the quoted passage to explain why an
                # author stance is absent. An author claim cannot use it.
                marker = kind == "stances" and item["label"] in {"no_explicit_author_stance", "unclear"}
                if item["speaker"] != "author" or (not marker and (
                        e["field"] != "text" or row["post_type"] in {"repost", "share", "retweet"}
                        or row["context"].get("repost_of") or quotes is None
                        or any(e["start"] < right and e["end"] > left for left, right in quotes))):
                    raise ValueError("Quoted or shared position assigned to author")
            ref = (voice, item["speaker"], key, stable_hash([e, t]))
            if kind == "stances":
                readings.add((*ref, item["label"]))
            else:
                if (*ref, item["stance"]) not in readings or voice == "unattributed" or item["stance"] == "unclear":
                    raise ValueError("Claim without a resolved matching reading")
                item["signature"] = _signature(row, item)
    if row["topics"] != sorted(t[0] for t in targets.values()):
        raise ValueError("Topic list differs from the evidence")
    validate_prediction(row, source, targets)
    return targets


def _context_size(value):
    if isinstance(value, dict):
        return sum(_context_size(v) for v in value.values())
    return len(str(value)) if value is not None else 0


def _predict(base, source, key, cache, check):
    """Failures return an untouched source with empty predictions and a reason."""
    if base["analysis_status"] != "analyzed":
        return base, {}, False
    try:
        check()
        hit = cache is not None and key in cache
        if hit:
            entry = cache[key]
            row = deepcopy(entry["prediction"])
            if entry["digest"] != stable_hash([key, row]):
                raise ValueError("Cache entry does not match this input")
        else:
            from .open_english import extract
            row = extract(deepcopy(base), check)
        # Cache only raw extractor output. Rebuild signatures and identifiers even on hits.
        raw = deepcopy(row) if cache is not None and not hit else None
        targets = _validate(row, base, source)
        check()
        if cache is not None and not hit:
            cache[key] = {"digest": stable_hash([key, raw]), "prediction": raw}
        # Bind annotations to context, backend, precise argument and interpretation.
        # The cached entry has no run-specific grouping or review decisions.
        for item in row["stances"] + row["claims"]:
            kind = item["id"].split("-")[0]
            item["id"] = kind + "-" + stable_hash([key, item])[:24]
        return row, targets, hit
    except ImportError:
        status, reason = "missing_dependency", "English grammar unavailable. Check the package installation."
    except TimeoutError as exc:
        status, reason = "resource_limit", str(exc) or "Analysis budget exhausted."
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        status, reason = "invalid_output", "Invalid prediction structure, source span, attribution or cache entry."
    return {**base, "analysis_status": status, "abstention_reason": reason}, {}, False


def _by_target(rows):
    posts, claims, labels = defaultdict(set), defaultdict(list), {}
    for row in rows:
        for s in row["stances"]:
            posts[s["target_id"]].add(row["post_id"])
            labels[s["target_id"]] = s["target"]
        for c in row["claims"]:
            claims[c["target_id"]].append(c["id"])
    return [{"id": k, "target": labels[k], "post_ids": sorted(posts[k]), "claim_ids": sorted(claims[k])}
            for k in sorted(posts, key=lambda k: (-len(posts[k]), labels[k]))]


def run(records, fingerprint, settings, cache):
    for k, maximum in (("max_context_chars", 80000), ("timeout_ms", 300000)):
        if type(settings[k]) is not int or not 1 <= settings[k] <= maximum:
            raise ValueError(f"{k} must be an integer in 1..{maximum}")
    meta = {"schema_version": "narrative/2", "backend": dict(BACKEND), "codebook_version": "open-en/1",
            "dataset_fingerprint": fingerprint, "config": settings}
    prefix = stable_hash(meta)
    deadline = time.monotonic() + settings["timeout_ms"] / 1000

    def check():
        if time.monotonic() >= deadline:
            raise TimeoutError("Batch deadline exceeded. Narrow the scope or increase timeout_ms.")

    rows, targets, identities = [], {}, {}
    hits = 0
    for source in records:
        if len(rows) >= settings["max_records"]:
            raise ValueError("Narrative analysis record limit exceeded. Narrow the scope or raise max_records.")
        pid = source.get("post_id")
        if not isinstance(pid, str) or not pid or pid in identities:
            raise ValueError("Narrative analysis requires unique nonempty imported post IDs")
        key = stable_hash([prefix, source])
        base = _prepare(source, settings, limit_status="resource_limit")
        if base["analysis_status"] == "analyzed" and _context_size(base["context"]) > settings["max_context_chars"]:
            base.update(analysis_status="resource_limit", abstention_reason="Context limit exceeded. No truncation.")
        row, catalog, hit = _predict(base, source, key, cache, check)
        targets.update(catalog)
        hits += hit
        identities[pid] = [key, stable_hash(row)]
        rows.append(row)
    rows.sort(key=lambda r: r["post_id"])
    groups = _groups(rows, targets)
    counts = Counter(r["analysis_status"] for r in rows)
    return {**meta, "run_id": "run-" + stable_hash([prefix, identities]),
            "records": rows, "groups": groups, "target_groups": _by_target(rows),
            "target_catalog": {k: {"target": v[0], "topic": v[1]} for k, v in sorted(targets.items())},
            "scope": {"record_count": len(rows), "sampled": False, "truncated": False,
                      "incomplete_records": sum(counts[s] for s in FAILURES),
                      "analysis_language": "English, explicitly identified in source metadata",
                      "status_counts": dict(sorted(counts.items())),
                      "aggregation": "original predictions within the imported corpus and date scope",
                      "offsets": "zero-based Unicode code points, end exclusive, indexed in the named source field",
                      "grouping": "normalized target text, separately repeated whole claims by voice, context and UTC day",
                      "pairwise_comparisons": 0},
            "cache_stats": {"enabled": cache is not None, "hits": hits, "misses": len(rows)-hits}}
