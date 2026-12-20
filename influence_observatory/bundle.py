"""Local dataset contract and the Social Confluence five-column bridge."""

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import json
import re

from .core import canonical_url, parse_timestamp
from .ingest import file_hash, import_dataset, iter_rows, stable_hash
from .observations import import_observations

SCHEMA = "observatory-dataset/1"
BRIDGE = "social-confluence-csv"
RELATIONS = {"reply": "reply_to", "quote": "quote_of", "repost": "repost_of"}
BRIDGE_COLUMNS = ["post_id", "account_id", "timestamp", "text", "url"]


def _identifier(value, limit=200):
    return isinstance(value, str) and 0 < len(value) <= limit and value == value.strip()


def _namespace(value):
    return _identifier(value, 80) and ":" not in value


def _source(root, spec):
    path = spec.get("path") if isinstance(spec, dict) else None
    if not _identifier(path, 1024) or any(char in path for char in ("\\", ":", "\0")):
        raise ValueError("Expected a local relative bundle path")
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError("Bundle paths must stay inside the manifest directory")
    target = root
    for part in parts:
        target /= part
        if target.is_symlink():
            raise ValueError("Symbolic links are not allowed in bundle paths")
    if not target.is_file() or not target.resolve().is_relative_to(root):
        raise ValueError(f"Missing or unsafe local file: {path}")
    return target


def _range(period, *, optional=False):
    if optional and period is None:
        return {"start": None, "end": None}
    if not isinstance(period, dict):
        raise ValueError("Expected a period with start and end")
    first, last = period.get("start"), period.get("end")
    if not optional or first is not None:
        parse_timestamp(first)
    if not optional or last is not None:
        parse_timestamp(last)
    if first and last and parse_timestamp(first) > parse_timestamp(last):
        raise ValueError("Period start must precede end")
    return {"start": first, "end": last}


def _scope(data):
    if not _identifier(data.get("dataset_id")):
        raise ValueError("Set a nonempty dataset_id of at most 200 characters")
    producer = data.get("producer")
    if producer is not None and (not isinstance(producer, dict) or
                                 not all(_identifier(v) for v in producer.values() if v is not None)):
        raise ValueError("Expected a producer object with name and version strings")
    for field in ("query", "provenance", "redistribution"):
        if data.get(field) is not None and not _identifier(data[field], 10000):
            raise ValueError(f"Expected a string or null for {field}")
    completeness = data.get("completeness")
    if completeness is None:
        completeness = "unknown"
    if completeness not in ("unknown", "partial", "complete"):
        raise ValueError("completeness must be partial, complete or unknown")
    gaps, exclusions = data.get("gaps", []), data.get("exclusions", [])
    if not isinstance(gaps, list) or not isinstance(exclusions, list) or not all(
            _identifier(v, 2000) for v in exclusions):
        raise ValueError("gaps and exclusions must be lists, with text for each exclusion")
    for gap in gaps:
        _range(gap)
        if not _identifier(gap.get("reason"), 2000):
            raise ValueError("Each collection gap needs a reason")
    if gaps and completeness == "complete":
        raise ValueError("A collection with declared gaps cannot be marked complete")
    return dict(dataset_id=data["dataset_id"], producer=producer, query=data.get("query"),
                completeness=completeness, period=_range(data.get("period"), optional=True),
                gaps=gaps, exclusions=exclusions, provenance=data.get("provenance"),
                redistribution=data.get("redistribution") or "unknown")


def _files(root, data):
    files = data.get("files")
    if not isinstance(files, dict) or "posts" not in files or set(files) - {"posts", "observations"}:
        raise ValueError("Expected files.posts and optional files.observations")
    paths = {}
    for name, spec in files.items():
        path = _source(root, spec)
        if path.suffix != ".jsonl" or path in paths.values():
            raise ValueError("Supply distinct .jsonl files for posts and observations")
        if type(spec.get("bytes")) is not int or spec["bytes"] != path.stat().st_size:
            raise ValueError(f"{name} byte count mismatch")
        if spec.get("sha256") != file_hash(path):
            raise ValueError(f"{name} SHA-256 mismatch")
        paths[name] = path
    return paths


def _bridge(root, data):
    path = _source(root, {"path": "observatory_posts.csv"})
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if next(csv.reader(stream), None) != BRIDGE_COLUMNS:
            raise ValueError("Expected the five Social Confluence Observatory CSV columns")
    skipped = data.get("skipped")
    if (not isinstance(skipped, dict) or any(type(n) is not int or n < 0 for n in skipped.values())
            or type(data.get("rows")) is not int or data["rows"] < 0
            or type(data.get("posts_with_multiple_links")) is not int
            or not 0 <= data["posts_with_multiple_links"] <= data["rows"]):
        raise ValueError("Malformed Social Confluence export summary")
    return {"posts": path}, _scope(dict(
        dataset_id="csv-" + file_hash(path), producer={"name": "Social Confluence"},
        exclusions=[f"{reason}: {count}" for reason, count in skipped.items()],
        provenance="Social Confluence Observatory CSV. Checksums computed on receipt."))


def _project(raw, bridge):
    """Pass canonical fields to ingest while keeping the untouched producer row for audit."""
    if bridge:
        ns, _, post = raw["post_id"].partition(":")
        platform, _, actor = raw["account_id"].partition(":")
        if ns != platform or not actor:
            raise ValueError("Expected matching platform prefixes in the Social Confluence IDs")
        row = dict(raw, platform_namespace=ns, post_id=post, account_id=actor)
    else:
        row = {key: raw.get(key) for key in (
            "post_id", "account_id", "platform_namespace", "display_name", "timestamp", "timestamp_precision",
            "language", "text", "source_url", "quoted_text", "quoted_speaker", "parent_text", "parent_speaker",
            "post_type", "repost_author_id")}
        if any(v is not None and not isinstance(v, str) for v in row.values()):
            raise ValueError("Expected string or null for scalar post fields")
    if not _namespace(row["platform_namespace"]) or not _identifier(row["post_id"]):
        raise ValueError("Supply platform_namespace without colons and a post_id")
    if row.get("account_id") and not _identifier(row["account_id"]):
        raise ValueError("Supply an account_id of at most 200 characters without surrounding whitespace")

    flags, links, relations = [], [], []
    for key in ("observed_at", "collected_at"):
        stamp = raw.get(key)
        try:
            row[key] = parse_timestamp(stamp).isoformat() if stamp is not None else None
        except (ValueError, OverflowError):
            flags.append("invalid_" + key)
            row[key] = None
    values = ([raw["url"]] if raw.get("url") else []) if bridge else raw.get("links")
    if values is not None and not isinstance(values, list):
        flags.append("invalid_links")
        values = []
    for url in values or []:
        try:
            if not _identifier(url, 4000) or not canonical_url(url):
                raise ValueError
            links.append(url)
        except ValueError:
            flags.append("invalid_links")
    row["url"] = min(links, default="")
    supplied = raw.get("relations")
    if supplied is not None and not isinstance(supplied, list):
        flags.append("invalid_relation")
        supplied = []
    for relation in supplied or []:
        if (not isinstance(relation, dict) or relation.get("type") not in tuple(RELATIONS)
                or not _namespace(relation.get("platform_namespace")) or not _identifier(relation.get("post_id"))):
            flags.append("invalid_relation")
            continue
        link = {k: relation[k] for k in ("type", "platform_namespace", "post_id")}
        if relation.get("actor_id") is not None:
            if _identifier(relation["actor_id"]):
                link["actor_id"] = relation["actor_id"]
            else:
                flags.append("invalid_actor_id")
        if relation.get("action_at") is not None:
            try:
                link["action_at"] = parse_timestamp(relation["action_at"]).isoformat()
                clock = re.search(r"[T ]\d\d:\d\d:(\d\d)(?:[.,](\d+))?", relation["action_at"])
                fraction = clock and clock.group(2)
                link["action_precision"] = ("microsecond" if len(fraction) > 3 else "millisecond") if fraction else (
                    "second" if clock else "unknown")
            except (ValueError, OverflowError):
                flags.append("invalid_action_at")
        if link["platform_namespace"] == row["platform_namespace"]:
            row.setdefault(RELATIONS[link["type"]], link["post_id"])
        if link["type"] == "repost":
            row["post_type"] = "repost"
        relations.append(link)
    return dict(row, links=links, relations=relations, _flags=sorted(set(flags)), _original=raw)


def _excluded(row):
    return (row.get("status", "active") != "active"
            or any(row.get(key) for key in ("is_deleted", "is_suppressed", "is_excluded")))


def _post_key(row):
    ns, pid = row.get("platform_namespace"), row.get("post_id")
    if _namespace(ns) and _identifier(pid):
        return ns, pid
    return None


def _scan(path, limit):
    if type(limit) is not int or limit < 1:
        raise ValueError("max_scan_rows must be positive")
    for n, item in enumerate(iter_rows(path), 1):
        if n > limit:
            raise ValueError("Scan limit exceeded; raise --max-scan-rows explicitly. No partial import returned.")
        yield item


def _posts(path, bridge, selection):
    limit = selection["max_scan_rows"]
    blocked = set()
    if not bridge:
        # A later tombstone also suppresses earlier versions of that post, including raw content.
        for _, row, error in _scan(path, limit):
            if not error and _excluded(row) and _post_key(row):
                blocked.add(_post_key(row))
    omitted = scanned = previous = 0
    malformed = []
    with TemporaryDirectory() as scratch:
        prepared = Path(scratch) / "prepared.jsonl"
        with prepared.open("w", encoding="utf-8") as out:
            for line, raw, error in _scan(path, limit):
                scanned += 1
                if _excluded(raw) or _post_key(raw) in blocked:
                    omitted += 1
                    continue
                try:
                    if error:
                        raise ValueError(error)
                    row = _project(raw, bridge)
                    serialized = json.dumps(row, allow_nan=False)
                except ValueError as exc:
                    if len(malformed) >= selection["max_records"] * 10:
                        raise ValueError("Too many validation issues; repair the source before importing") from exc
                    malformed.append(dict(file_index=0, file=path.name, line=line, code="malformed_record",
                                          message=str(exc), raw=raw))
                    continue
                out.write("\n" * (line - previous - 1))
                previous = line
                out.write(serialized + "\n")
        result = import_dataset([prepared], account_mode=True, **selection)
    for origin in [o for r in result.records for o in r["origins"]] + result.issues:
        origin.update(file=path.name)
    for issue in result.issues:
        if "raw" in issue:
            issue["raw"] = issue["raw"]["_original"]
    result.issues.extend(malformed)
    for record in result.records:
        row = record["raw"]
        record.update(raw=row["_original"], **{key: row[key] for key in (
            "observed_at", "collected_at", "links", "relations")})
        record["quality_flags"].extend(row["_flags"])
        for flag in row["_flags"]:
            result.issues.append(dict(record["origins"][0], code=flag, message="Invalid optional evidence omitted."))
    m = result.manifest
    m["counts"]["quarantined_rows"] += len(malformed)
    m["counts"].update(scanned_rows=scanned, excluded_rows=omitted)
    m["issue_counts"] = dict(Counter(i["code"] for i in result.issues))
    m["sources"] = [dict(name=path.name, sha256=file_hash(path), bytes=path.stat().st_size)]
    return result, blocked


def _observations(path, blocked):
    if path is None:
        return import_observations()
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Observation byte budget exceeded; narrow the input files")
    # Keep source line numbers even when dropping suppressed measurements.
    omitted = scanned = previous = 0
    invalid_namespaces = {}
    with TemporaryDirectory() as scratch:
        prepared = Path(scratch) / path.name
        with prepared.open("w", encoding="utf-8") as out:
            for line, raw, error in _scan(path, 20000):
                scanned += 1
                ns = raw.get("namespace")
                if _excluded(raw) or any((_namespace(ns) and _identifier(raw.get(field))
                                          and (ns, raw[field]) in blocked)
                                         for field in ("post_id", "object_id", "source_post_id")):
                    omitted += 1
                    continue
                out.write("\n" * (line - previous - 1))
                previous = line
                if error:
                    out.write(raw["unparsed_line"] + "\n")
                else:
                    if not _namespace(ns):
                        invalid_namespaces[line] = dict(raw)
                        raw["namespace"] = " "  # Force an issue instead of a fallback platform.
                    out.write(json.dumps(raw, ensure_ascii=False, allow_nan=False) + "\n")
        obs = import_observations([prepared])
    for issue in obs["issues"]:
        if issue.get("line") in invalid_namespaces:
            issue.update(raw=invalid_namespaces[issue["line"]], message="Supply an explicit platform namespace")
    obs["sources"] = [dict(name=path.name, sha256=file_hash(path), bytes=path.stat().st_size)]
    obs["counts"].update(scanned=scanned, excluded_rows=omitted)
    obs["fingerprint"] = stable_hash([obs["schema_version"], obs["sources"], obs["config"]])
    return obs


def load_bundle(path, *, start=None, end=None, languages=(), max_records=10000, max_scan_rows=1000000):
    """Read a local manifest. Publication filters never retime observations or infer actions."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise ValueError("Expected a local manifest file of at most 1 MiB, without symlinks")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("Expected a manifest object")
    root = path.resolve().parent
    bridge = "schema_version" not in data and path.name == "export_manifest.json"
    if bridge:
        files, scope = _bridge(root, data)
    elif data.get("schema_version") == SCHEMA:
        files, scope = _files(root, data), _scope(data)
    else:
        raise ValueError(f"Unsupported schema_version. Supply {SCHEMA} or the current Social Confluence export_manifest.json")
    result, blocked = _posts(files["posts"], bridge, dict(start=start, end=end, languages=languages,
                                                        max_records=max_records, max_scan_rows=max_scan_rows))
    m = result.manifest
    if bridge and m["counts"]["scanned_rows"] != data["rows"]:
        raise ValueError("Social Confluence CSV row count disagrees with its sidecar")
    observations = _observations(files.get("observations"), blocked)
    m.update(scope, bundle_format=BRIDGE if bridge else SCHEMA, bundle_manifest=data)
    m["dataset_fingerprint"] = stable_hash([m["bundle_format"], data, m["sources"], m["config"],
                                             observations["fingerprint"]])
    return result, observations


def capabilities(result, observations=None):
    """Describe input support, separate from the result of running any analysis."""
    from .contextual import _context

    m, rows = result.manifest, result.records
    obs = [row for row in (observations or {}).get("records", []) if row["eligible"]]
    active = [r for r in rows if r["analysis_eligible"]]
    actors = {r["account_id"] for r in active}
    contextual = sum(_context(r, m["config"]["namespace"], m["config"]) is not None for r in active)
    kinds = Counter(row["kind"] for row in obs)
    counts = dict(retained=len(rows), eligible=len(active), accounts=len(actors),
                  undated=sum(not r["timestamp"] for r in rows),
                  missing_language=sum(not r["language"] for r in rows),
                  multi_link=sum(len(r.get("links", [])) > 1 for r in rows),
                  linked_posts=sum(bool(r["url"]) for r in rows),
                  relations=sum(len(r.get("relations", [])) for r in rows),
                  observed=sum(bool(r.get("observed_at")) for r in rows),
                  collected=sum(bool(r.get("collected_at")) for r in rows),
                  observations=len(obs), observation_kinds=dict(kinds))
    views = []

    def view(name, available, detail, *, limited=False):
        status = ("limited" if limited else "available") if available else "unavailable"
        views.append(dict(name=name, status=status, detail=detail))

    view("Account history", active, f"{len(active)} dated posts with account IDs. Undated items stay in review.")
    view("Sharing communities", len(actors) >= 2, f"{len(actors)} observed accounts. Edges still need matching events.")
    view("Claim review", any(r["text"].strip() for r in rows),
         "Review passages before comparing claims. Missing language stays unknown.", limited=counts["missing_language"])
    view("Shared URLs", counts["linked_posts"], "At most one URL per post contributes to matching.")
    view("Explicit relations", counts["relations"], "Endpoints track supplied links. Missing action times remain unknown.")
    view("Follow snapshots", kinds["follow"] or kinds["list"], "Only at recorded observation times.")
    view("Engagement", kinds["account_metric"] or kinds["post_metric"] or kinds["interaction"],
         "Counters are measurements. Only explicit interaction records describe individual actions.")
    view("Contextual reference", len(actors) >= 2 and contextual,
         f"{contextual} eligible posts have usable platform, language and time fields. Check mobility in the reference.",
         limited=contextual < len(active))
    return dict(format=m.get("bundle_format", m["config"]["format"]),
                dataset_id=m.get("dataset_id", m["dataset_fingerprint"]),
                completeness=m.get("completeness", "unknown"), period=m.get("period", {"start": None, "end": None}),
                gaps=m.get("gaps", []), exclusions=m.get("exclusions", []),
                redistribution=m.get("redistribution", "unknown"), counts=counts, views=views)
