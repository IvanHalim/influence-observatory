"""Optional, typed, provenance-preserving observations for account history reports."""

from collections import Counter, defaultdict
from pathlib import Path
import re

from .core import parse_timestamp
from .ingest import file_hash, iter_rows, stable_hash


SCHEMA = "account-observations/1"
KINDS = {"interaction", "account_metric", "post_metric", "follow", "list"}
COVERAGE = {"complete", "partial", "unknown", "unavailable"}
MAX_SAFE_INTEGER = 9007199254740991


def _field(raw, name, *, required=True, max_length=200):
    value = raw.get(name)
    if value is None or value == "":
        if required:
            raise ValueError(f"Missing {name}")
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise ValueError(f"{name} must be a nonempty string of at most {max_length} characters")
    return value.strip()


def _choice(raw, name, choices):
    value = _field(raw, name)
    if value not in choices:
        raise ValueError(f"{name} must be one of {', '.join(sorted(choices))}")
    return value


def _count(value):
    if value is None or value == "":
        return None
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,16}", value):
        value = int(value)
    if type(value) is not int or not 0 <= value <= MAX_SAFE_INTEGER:
        raise ValueError("Count must be a nonnegative browser-safe integer or missing")
    return value


def _parse(raw, default_namespace):
    kind = _choice(raw, "kind", KINDS)
    namespace = _field(raw, "namespace", required=False, max_length=80) or default_namespace
    stamp = parse_timestamp(_field(raw, "observed_at"))
    row = {"id": _field(raw, "id"), "kind": kind, "namespace": namespace, "observed_at": stamp.isoformat()}
    if kind in {"follow", "list"}:
        row["snapshot_id"] = _field(raw, "snapshot_id")
        if kind == "follow":
            row["source_account_id"] = _field(raw, "source_account_id")
            row["target_account_id"] = _field(raw, "target_account_id")
        else:
            row["account_id"] = _field(raw, "account_id")
            row["direction"] = _choice(raw, "direction", {"followers", "following"})
            row["coverage"] = _choice(raw, "coverage", COVERAGE)
            row["scope"] = _field(raw, "scope", max_length=1000)
    elif kind in {"account_metric", "post_metric"}:
        entity = "account_id" if kind == "account_metric" else "post_id"
        row[entity] = _field(raw, entity)
        metrics = {"followers", "following"} if kind == "account_metric" else {"likes", "reposts"}
        row["metric"] = _choice(raw, "metric", metrics)
        row["definition"] = _field(raw, "definition", max_length=1000)
        row["value"] = _count(raw.get("value"))
    else:
        row["actor_id"] = _field(raw, "actor_id")
        row["action"] = _choice(raw, "action", {"like", "repost"})
        row["object_id"] = _field(raw, "object_id")
        for key in ("target_author_id", "source_post_id", "event_id"):
            row[key] = _field(raw, key, required=False)
        when = _field(raw, "occurred_at", required=False)
        occurrence = parse_timestamp(when) if when else None
        if occurrence and occurrence > stamp:
            raise ValueError("occurred_at is later than observed_at")
        if row["source_post_id"] and row["action"] != "repost":
            raise ValueError("source_post_id identifies a repost publication and is invalid on a like")
        row["occurred_at"] = occurrence.isoformat() if occurrence else None
        precision = _field(raw, "occurred_at_precision", required=False)
        if not precision and when:
            clock = re.search(r"[T ]\d\d:\d\d(?::\d\d(?:[.,](\d+))?)?", when)
            if clock:
                precision = ("microsecond" if len(clock.group(1) or "") > 3 else "millisecond") if clock.group(1) else (
                    "second" if clock[0].count(":") == 2 else "minute")
        row["occurred_at_precision"] = precision or "unknown"
    return row


def _conflicts(records):
    """Check different source IDs which refer to the same measurement or event."""
    buckets = defaultdict(list)
    for row in records:
        if not row["eligible"]:
            continue
        ns, kind = row["namespace"], row["kind"]
        if kind in {"list", "follow"}:
            buckets[("snapshot_time_conflict", ns, row["snapshot_id"])].append(row)
        if kind == "list":
            buckets[("list_coverage_conflict", ns, row["snapshot_id"], row["account_id"], row["direction"])].append(row)
        elif kind in {"account_metric", "post_metric"}:
            buckets[("measurement_conflict", ns, kind, row.get("account_id", row.get("post_id")),
                     row["metric"], row["definition"], row["observed_at"])].append(row)
        elif kind == "interaction":
            for ref in ("event_id", "source_post_id"):
                if row[ref]:
                    buckets[("event_identity_conflict", ns, ref, row[ref])].append(row)
    for key, members in buckets.items():
        flag = key[0]
        fields = {"snapshot_time_conflict": ("observed_at",), "list_coverage_conflict": ("coverage", "scope"),
                  "measurement_conflict": ("value",),
                  "event_identity_conflict": ("actor_id", "action", "object_id", "target_author_id", "occurred_at",
                                              "event_id", "source_post_id")}[flag]
        if any(len({r[f] for r in members if r[f] is not None}) > 1 for f in fields):
            for row in members:
                if flag not in row["flags"]:
                    row["eligible"] = False
                    row["flags"].append(flag)


def import_observations(paths=(), *, namespace="import", max_rows=20000, max_source_bytes=32 * 1024 * 1024):
    """Import optional CSV/JSONL observations; explicit limits fail the whole import."""
    _field({"namespace": namespace}, "namespace", max_length=80)
    if type(max_rows) is not int or not 1 <= max_rows <= 100000:
        raise ValueError("max_rows must be an integer in 1..100000")
    if type(max_source_bytes) is not int or not 1 <= max_source_bytes <= 128 * 1024 * 1024:
        raise ValueError("max_source_bytes must be an integer between one byte and 128 MiB")
    paths = [Path(path) for path in paths]
    source_sizes = [path.stat().st_size for path in paths]
    if sum(source_sizes) > max_source_bytes:
        raise ValueError("Observation byte budget exceeded; narrow the input files")
    sources, issues, records = [], [], []
    identities = defaultdict(dict)
    invalid_ids = set()
    scanned = duplicates = 0
    for index, (path, size) in enumerate(zip(paths, source_sizes)):
        sources.append({"name": path.name, "sha256": file_hash(path), "bytes": size})
        for line, raw, error in iter_rows(path):
            scanned += 1
            if scanned > max_rows:
                raise ValueError("Observation row budget exceeded; narrow the input or raise max_rows")
            origin = {"file": path.name, "file_index": index, "line": line}
            try:
                if error:
                    raise ValueError(error)
                row = _parse(raw, namespace)
            except (ValueError, TypeError, OverflowError) as exc:
                issues.append({"code": "invalid_observation", "message": str(exc), "raw": raw, **origin})
                ns = raw.get("namespace") or namespace
                if isinstance(ns, str) and isinstance(raw.get("id"), str):
                    invalid_ids.add((ns.strip(), raw["id"].strip()))
                continue
            identity = (row["namespace"], row["id"])
            digest = stable_hash(raw)
            prior = identities[identity]
            if digest in prior:
                prior[digest]["origins"].append(origin)
                duplicates += 1
                continue
            row.update(raw=raw, content_hash=digest, origins=[origin], eligible=True, flags=[])
            records.append(row)
            prior[digest] = row
    for identity, variants in identities.items():
        if len(variants) > 1 or identity in invalid_ids:
            for row in variants.values():
                row["eligible"] = False
                row["flags"].append("conflicting_id")
    _conflicts(records)
    for row in records:
        for flag in row["flags"]:
            issues.append({"code": flag, "namespace": row["namespace"], "id": row["id"],
                           "content_hash": row["content_hash"], "origins": row["origins"]})
    config = {"namespace": namespace, "max_rows": max_rows, "max_source_bytes": max_source_bytes}
    return {"schema_version": SCHEMA, "namespace": namespace, "config": config, "sources": sources,
            "fingerprint": stable_hash([SCHEMA, sources, config]), "records": records, "issues": issues,
            "counts": {"scanned": scanned, "retained": len(records), "eligible": sum(r["eligible"] for r in records),
                       "duplicate_rows": duplicates, "by_kind": dict(Counter(r["kind"] for r in records)),
                       "issues": dict(Counter(i["code"] for i in issues))}}
