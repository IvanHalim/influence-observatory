"""Auditable streaming CSV/JSONL adapters; original values never become detector labels."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import csv
import hashlib
import json
import math

from .core import Post, canonical_url, parse_timestamp, save_posts

PRESETS = {
    "canonical": {"post_id": "post_id", "account_id": "account_id", "timestamp": "timestamp",
                  "text": "text", "url": "url", "language": "language"},
    "fivethirtyeight": {"post_id": "tweet_id", "account_id": "external_author_id",
                        "timestamp": "publish_date", "text": "content", "language": "language",
                        "source_url": "article_url", "retweet": "retweet"},
    "zenodo": {"post_id": "tweetid", "account_id": "userid", "timestamp": "tweet_time",
               "text": "tweet_text", "language": "tweet_language", "reply_to": "in_reply_to_tweetid",
               "quote_of": "quoted_tweet_tweetid", "repost_of": "retweet_tweetid"},
}
CONTEXT_FIELDS = ("source_url", "reply_to", "quote_of", "repost_of", "retweet",
                  "post_type", "quoted_text", "quoted_speaker", "parent_text", "parent_speaker")
POST_TYPES = {"retweet": "repost", "retweeted": "repost", "shared": "repost", "share": "repost",
              "quotation": "quote", "quoted": "quote", "quoted_post": "quote", "response": "reply"}
ALLOWED_FIELDS = {"platform_namespace", "display_name", "timestamp_precision", "repost_author_id"}.union(CONTEXT_FIELDS).union(*(set(p) for p in PRESETS.values()))


def stable_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def import_timestamp(value, timestamp_format="iso", assume_timezone=None):
    """Epoch units are explicit. Never infer a timezone from location or language."""
    raw = str(value).strip()
    if timestamp_format in {"epoch-s", "epoch-ms"}:
        number = float(raw)
        if not math.isfinite(number):
            raise ValueError("Non-finite timestamp")
        return datetime.fromtimestamp(number / (1000 if timestamp_format == "epoch-ms" else 1), timezone.utc), False
    stamp = (datetime.fromisoformat(raw.replace("Z", "+00:00")) if timestamp_format == "iso"
             else datetime.strptime(raw, timestamp_format))
    assumed = stamp.tzinfo is None or stamp.utcoffset() is None
    if assumed:
        if not assume_timezone:
            raise ValueError("Naive timestamp: supply an explicit --assume-timezone or retain for review only")
        zone = ZoneInfo(assume_timezone)
        a, b = stamp.replace(tzinfo=zone, fold=0), stamp.replace(tzinfo=zone, fold=1)
        if a.utcoffset() != b.utcoffset() or a.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) != stamp:
            raise ValueError("Ambiguous/nonexistent local time: supply an explicit UTC offset in source data")
        stamp = a
    return stamp.astimezone(timezone.utc), assumed


def iter_rows(path, file_format="auto"):
    path = Path(path)
    kind = ("jsonl" if path.suffix.lower() in {".jsonl", ".ndjson"} else "csv") if file_format == "auto" else file_format
    if kind not in {"csv", "jsonl"}:
        raise ValueError("format must be auto, csv or jsonl")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if kind == "csv":
            reader = csv.DictReader(stream, strict=True)
            try:
                headers = reader.fieldnames
                if not headers or not all(h.strip() for h in headers) or len(headers) != len(set(headers)):
                    raise ValueError(f"{path.name}: missing or duplicate CSV headers")
                for row in reader:
                    error = "Wrong number of CSV columns" if None in row or any(v is None for v in row.values()) else None
                    yield reader.line_num, row if not error else {"malformed_csv": str(row)}, error
            except csv.Error as exc:
                raise ValueError(f"{path.name}, near line {reader.reader.line_num}: malformed CSV ({exc})") from exc
        else:
            for line, text in enumerate(stream, 1):
                if not text.strip():
                    continue
                try:
                    row = json.loads(text, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
                    if not isinstance(row, dict):
                        raise ValueError("JSONL record must be an object")
                    yield line, row, None
                except (ValueError, TypeError) as exc:
                    yield line, {"unparsed_line": text.rstrip("\r\n")}, str(exc)


@dataclass
class ImportResult:
    records: list
    issues: list
    manifest: dict

    @property
    def posts(self):
        return sorted([Post(r["post_id"], r["account_id"], parse_timestamp(r["timestamp"]), r["text"], r["url"])
                       for r in self.records if r["analysis_eligible"]], key=lambda p: (p.timestamp, p.post_id))

    def as_dict(self):
        return {"schema_version": 1, "manifest": self.manifest, "records": self.records, "issues": self.issues}


def import_dataset(paths, *, preset="canonical", mapping=None, file_format="auto", namespace="import",
                   timestamp_format=None, assume_timezone=None, start=None, end=None, languages=(),
                   max_records=10000, max_scan_rows=1000000, source_card=None, account_mode=False):
    """Stream all supplied files; fail on limits, never silently truncate or sample.

    Invalid/absent account IDs or times remain review-only. Conflicting source IDs
    quarantine *all* versions. Source labels and metadata are never copied into Post.
    """
    if preset not in PRESETS:
        raise ValueError("Unknown import preset")
    if not namespace or len(namespace) > 80:
        raise ValueError("namespace must contain 1–80 characters")
    if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= 100000:
        raise ValueError("max_records must be 1–100000; narrow filters for browser-sized reports")
    if not isinstance(max_scan_rows, int) or isinstance(max_scan_rows, bool) or max_scan_rows < 1:
        raise ValueError("max_scan_rows must be positive")
    if source_card is not None and not isinstance(source_card, dict):
        raise ValueError("source_card must be a JSON object")
    fields = dict(PRESETS[preset])
    if mapping is not None:
        if not isinstance(mapping, dict) or set(mapping) - ALLOWED_FIELDS or any(not isinstance(v, str) or not v for v in mapping.values()):
            raise ValueError("mapping must map supported canonical fields to nonempty source field names")
        fields.update(mapping)
    if assume_timezone:
        try:
            ZoneInfo(assume_timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown timezone; use an IANA name, e.g. UTC or Asia/Jakarta") from exc
    fmt = timestamp_format or {"zenodo": "epoch-ms", "fivethirtyeight": "%m/%d/%Y %H:%M"}.get(preset, "iso")
    first, last = parse_timestamp(start) if start else None, parse_timestamp(end) if end else None
    if first and last and first > last:
        raise ValueError("start must not be after end")
    languages = sorted({str(v).casefold() for v in languages})
    sources, records, issues, seen, conflicts = [], [], [], {}, set()
    counts = Counter(scanned_rows=0, filtered_rows=0, duplicate_rows=0, quarantined_rows=0,
                     timezone_assumptions=0, generated_ids=0)
    paths = [Path(p) for p in paths]
    if not paths:
        raise ValueError("At least one input file is required")
    for index, path in enumerate(paths):
        sources.append({"name": path.name, "sha256": file_hash(path), "bytes": path.stat().st_size})
        for line, raw, error in iter_rows(path, file_format):
            counts["scanned_rows"] += 1
            if counts["scanned_rows"] > max_scan_rows:
                raise ValueError("Scan limit exceeded; raise --max-scan-rows explicitly. No partial import returned.")
            origin = {"file_index": index, "file": path.name, "line": line}
            def issue(code, message, raw_row=None):
                item = {**origin, "code": code, "message": message}
                if raw_row is not None:
                    item["raw"] = raw_row
                issues.append(item)
            if len(issues) > max_records * 10:
                raise ValueError("Too many validation issues; repair or narrow the source before importing")
            if error:
                counts["quarantined_rows"] += 1
                issue("malformed_record", error, raw)
                if len(issues) > max_records * 10:
                    raise ValueError("Too many invalid rows; repair the source before importing")
                continue
            def value(key):
                v = raw.get(fields.get(key, ""))
                return "" if v is None else str(v)
            language = value("language").strip().casefold()
            if languages and language not in languages:
                counts["filtered_rows"] += 1
                continue
            stamp, assumed, stamp_error = None, False, None
            try:
                stamp, assumed = import_timestamp(value("timestamp"), fmt, assume_timezone)
            except (ValueError, TypeError, OverflowError, OSError) as exc:
                stamp_error = str(exc)
            if stamp and ((first and stamp < first) or (last and stamp > last)):
                counts["filtered_rows"] += 1
                continue
            text, url = value("text"), value("url").strip()
            if len(text) > 20000 or len(url) > 4000 or (not text.strip() and not url):
                counts["quarantined_rows"] += 1
                issue("invalid_content", "Empty content or text/URL exceeds size limits", raw)
                continue
            problems = []
            if url:
                try:
                    canonical_url(url)
                except ValueError as exc:
                    issue("invalid_url", str(exc)); problems.append("invalid_url"); url = ""
            account, source_id = value("account_id").strip(), value("post_id").strip()
            def account_field(key):
                return value(key) if key in fields else (str(raw.get(key) or "") if preset == "canonical" else "")
            row_namespace = account_field("platform_namespace").strip() or namespace
            if account_mode or row_namespace != namespace:
                if ":" in row_namespace or len(row_namespace) > 80:
                    raise ValueError("Account workspace namespaces must contain 1–80 characters and exclude colons")
            if len(account) > 200 or len(row_namespace) + 1 + len(source_id) > 200:
                counts["quarantined_rows"] += 1
                issue("invalid_identifier", "IDs including namespace exceed 200 characters", raw)
                continue
            if not source_id:
                source_id = "generated-" + stable_hash(raw)
                counts["generated_ids"] += 1
                issue("generated_id", "No source ID; stable raw-record digest used. Identity across edits is unknown.")
                problems.append("generated_id")
            post_id = row_namespace + ":" + source_id
            if not account:
                issue("missing_account", "Retained for review; excluded from account/time analysis")
                problems.append("missing_account")
            if stamp_error:
                issue("invalid_timestamp", stamp_error + "; retained for review only")
                problems.append("invalid_timestamp")
            if assumed:
                counts["timezone_assumptions"] += 1
                problems.append("timezone_assumed")
            if (first or last) and not stamp:
                problems.append("time_filter_unresolved")
            metadata = {}
            for key in CONTEXT_FIELDS:
                column = fields.get(key, key if preset == "canonical" else None)
                source_value = raw.get(column)
                if source_value is not None and str(source_value).strip():
                    metadata[key] = str(source_value)
            supplied_type = metadata.get("post_type", "").strip().casefold()
            if supplied_type:
                metadata["post_type"] = POST_TYPES.get(supplied_type, supplied_type)
            if metadata.get("repost_of") or metadata.get("retweet", "").strip().lower() in {"1", "true"}:
                if supplied_type and metadata["post_type"] != "repost":
                    problems.append("conflicting_post_type")
                    issue("conflicting_post_type", "Source type and repost metadata disagree. Treated as a repost for speaker attribution.")
                metadata["post_type"] = "repost"
            elif not supplied_type:
                if metadata.get("quote_of") or metadata.get("quoted_text"):
                    metadata["post_type"] = "quote"
                elif metadata.get("reply_to") or metadata.get("parent_text"):
                    metadata["post_type"] = "reply"
                elif preset == "zenodo" and all(fields[k] in raw for k in ("repost_of", "reply_to", "quote_of")):
                    metadata["post_type"] = "original"
                else:
                    metadata["post_type"] = "unspecified"
            record = {"post_id": post_id, "source_post_id": source_id, "account_id": account,
                      "timestamp": stamp.isoformat() if stamp else None, "text": text, "url": url,
                      "language": language, "metadata": metadata, "raw": raw, "origins": [origin],
                      "quality_flags": problems, "analysis_eligible": bool(account and stamp and (text.strip() or url))}
            if account_mode or any(account_field(k) for k in ("platform_namespace", "display_name", "timestamp_precision", "repost_author_id")):
                record.update(platform_namespace=row_namespace, source_account_id=account,
                              display_name=account_field("display_name"), timestamp_precision=account_field("timestamp_precision"),
                              repost_author_id=account_field("repost_author_id"))
            digest = stable_hash(raw)
            if post_id in seen:
                previous, prior_digest = seen[post_id]
                if digest == prior_digest and post_id not in conflicts:
                    previous["origins"].append(origin)
                    counts["duplicate_rows"] += 1
                    continue
                conflicts.add(post_id)
                previous["analysis_eligible"] = False
                if "conflicting_id" not in previous["quality_flags"]:
                    previous["quality_flags"].append("conflicting_id")
                issue("conflicting_id", f"All versions of {post_id} excluded from analysis; conflicting raw row retained here", raw)
                counts["quarantined_rows"] += 1
                continue
            seen[post_id] = (record, digest)
            records.append(record)
            if len(records) > max_records:
                raise ValueError("Selected-record limit exceeded; narrow dates/languages or raise --max-records. No silent truncation.")
    if len({r.get("platform_namespace", namespace) for r in records}) > 1:
        for record in records:
            record.setdefault("platform_namespace", namespace)
            record.setdefault("source_account_id", record["account_id"])
            if record["source_account_id"]:
                record["account_id"] = json.dumps([record["platform_namespace"], record["source_account_id"]], ensure_ascii=False, separators=(",", ":"))
    config = {"preset": preset, "mapping": fields, "namespace": namespace, "format": file_format,
              "timestamp_format": fmt, "assume_timezone": assume_timezone, "start": start, "end": end,
              "languages": languages, "max_records": max_records, "max_scan_rows": max_scan_rows}
    counts["retained_records"] = len(records)
    counts["analysis_eligible"] = sum(r["analysis_eligible"] for r in records)
    counts["review_only"] = len(records) - counts["analysis_eligible"]
    manifest = {"schema_version": 1, "sources": sources, "config": config, "counts": dict(counts),
                "source_card": source_card or {}, "issue_counts": dict(Counter(i["code"] for i in issues)),
                "languages": dict(Counter(r["language"] or "unknown" for r in records)),
                "dataset_fingerprint": stable_hash({"sources": sources, "config": config}),
                "notes": ["No automatic sampling; all selected rows were scanned.",
                          "Duplicate source records collapse; identical text from different posts is preserved.",
                          "Missing/invalid times or accounts remain review-only. Conflicting IDs exclude all versions.",
                          "Source labels stay in raw records, never in the detector inputs."]}
    return ImportResult(records, issues, manifest)


def save_import(result, directory):
    """Keep raw records/issues and normalized detector CSV as distinct artifacts."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "import.json").write_text(json.dumps(result.as_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (directory / "quality.json").write_text(json.dumps(result.manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    save_posts(result.posts, directory / "posts.csv")
    return directory
