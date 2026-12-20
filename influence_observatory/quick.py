"""Local CSV preparation and the single, bounded Quick overview preset."""

from collections import Counter, defaultdict
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import __version__
from .accounts import timestamp_precision
from .core import canonical_url
from .ingest import CONTEXT_FIELDS, import_dataset, stable_hash
from .review import review_groups


QUICK_LIMIT = 500
FULL_LIMIT = 10_000
SCAN_LIMIT = 1_000_000
MAX_COLUMNS = 128
DELIMITERS = (",", ";", "\t", "|")
ENCODINGS = ("utf-8", "cp1252", "latin-1", "utf-16")
ALIASES = {
    "text": ("body", "content", "message", "post_text", "tweet_text"),
    "account_id": ("username", "user_name", "author", "author_id", "account", "user_id", "handle"),
    "timestamp": ("created_at", "date", "posted_at", "published_at", "publication_time", "datetime", "publish_date"),
    "post_id": ("id", "tweet_id", "status_id"),
    "url": ("link", "shared_url", "shared_link"),
    "language": ("lang", "language_code"),
    "platform_namespace": ("platform",),
    "source_url": ("permalink", "source_link", "post_url"),
    "display_name": (), "timestamp_precision": (), "repost_author_id": (),
}
for _field in CONTEXT_FIELDS:
    ALIASES.setdefault(_field, ())
FIELDS = {alias: field for field, aliases in ALIASES.items() for alias in (field, *aliases)}


def _field_for(label):
    return FIELDS.get(re.sub(r"[ .-]+", "_", label.strip().casefold()))


def _detect(text):
    """Prefer recognizable headings, then consistent row widths. Return ties to the UI."""
    candidates = {}
    with StringIO(text, newline="") as stream:
        for delimiter in DELIMITERS:
            stream.seek(0)
            reader = csv.reader(stream, delimiter=delimiter, strict=True)
            head = []
            try:
                head = next((row for row in reader if row), [])
                if len(head) < 2:
                    continue
                if len(head) > MAX_COLUMNS:
                    # Avoid normalizing a very wide misread header. The actual
                    # reader will explain this limit if no alternative fits.
                    candidates[delimiter] = (-1, 0)
                    continue
                match = sum(bool(_field_for(h)) for h in head)
                good = 0
                for _ in range(8):
                    row = next(reader, None)
                    if row is None:
                        break
                    good += len(row) == len(head)
                candidates[delimiter] = (match, good)
            except csv.Error:
                # A bad data row must not hide an otherwise identifiable header.
                if len(head) > 1:
                    candidates[delimiter] = (sum(bool(_field_for(h)) for h in head), 0)
    if not candidates:
        return ",", False  # Includes ordinary one-column input.
    best = max(candidates.values())
    return max(candidates, key=candidates.get), list(candidates.values()).count(best) > 1


def _headers(original):
    """Give repeated and blank headings unique UI labels without losing their positions."""
    labels, used = [], set()
    for i, raw in enumerate(original):
        base = raw if raw.strip() else f"Column {i+1}"
        label, n = base, 1
        while label in used or label != raw and label in original:
            n += 1
            label = f"{base} ({n})"
        labels.append(label)
        used.add(label)
    return labels


def _map(preview, requested):
    by_role = defaultdict(list)
    for raw, label in zip(preview["original_headers"], preview["headers"]):
        role = _field_for(raw)
        if role:
            by_role[role].append(label)
    choices = preview["options"]["mapping"]
    if not isinstance(requested, dict):
        raise ValueError("Choose columns from the preview.")
    for role, label in requested.items():
        if role not in ALIASES or not isinstance(label, str) or label and label not in preview["headers"]:
            raise ValueError("The columns have changed. Check the mapping against this file.")
        choices[role] = label  # An explicit empty string disables auto-detection.
    for role, labels in by_role.items():
        if role in choices:
            continue
        available = [h for h in labels if h not in choices.values()]
        if len(available) == 1:
            choices[role] = available[0]
        elif available:
            preview["ambiguous"][role] = available
    mapping = preview["mapping"] = {k: v for k, v in choices.items() if v}
    if len(set(mapping.values())) < len(mapping):
        raise ValueError("Use a different column for each field.")
    if "text" in preview["ambiguous"]:
        raise ValueError("More than one column could contain post text. Choose one to continue.")
    if not (mapping.get("text") or mapping.get("url")):
        raise ValueError("Choose a column for post text or a shared link. A single column named text is enough.")


def _read(text, preview, options, full):
    opts = preview["options"]
    delimiter = opts["delimiter"]
    if delimiter and delimiter not in DELIMITERS:
        raise ValueError("Choose comma, semicolon, tab or vertical bar as the separator.")
    ambiguous = False
    if not delimiter:
        delimiter, ambiguous = _detect(text)
    opts["delimiter"] = delimiter
    limit = FULL_LIMIT if full else QUICK_LIMIT
    rows, headers = [], []
    start, total = 1, 0
    reader = csv.reader(StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        for row in reader:
            line, start = start, reader.line_num + 1
            if not row:
                continue
            if len(row) > MAX_COLUMNS:
                raise ValueError(f"Too many columns. Check the separator or export at most {MAX_COLUMNS} columns.")
            if not headers:
                if opts["header"] and any(len(h) > 200 for h in row):
                    raise ValueError("The first row looks like data. Check the header setting or shorten column names.")
                original = row if opts["header"] else [f"Column {i+1}" for i in range(len(row))]
                preview["original_headers"] = original
                preview["headers"] = headers = _headers(original)
                if opts["header"]:
                    continue
            total += 1
            if total > SCAN_LIMIT:
                raise ValueError(f"More than {SCAN_LIMIT:,} data rows. Export a smaller file and try again.")
            if len(rows) < limit:
                rows.append((line, reader.line_num, row))
            if len(preview["rows"]) < 5:
                preview["rows"].append([v if len(v) <= 160 else v[:159] + "…" for v in row])
    except csv.Error as exc:
        raise ValueError(f"Check the separator, quotes or field lengths near line {reader.line_num}.") from exc
    preview.update(total=total, selected=len(rows), sampled=total > limit)
    if ambiguous:
        raise ValueError("Several separators fit these rows. Choose the one that separates your columns.")
    if full and total > limit:
        raise ValueError(f"A full run supports up to {limit:,} data rows. Export a smaller file or keep the overview.")
    if not rows:
        raise ValueError("No data rows found. Check the header setting or add a row below a column named text.")
    # Long headings repeat for every retained raw record in the JSON report.
    if len(json.dumps(headers)) * len(rows) > 32 * 1024 * 1024:
        raise ValueError("The retained source columns would exceed 32 MiB in the report. Shorten the headings or select fewer rows.")
    _map(preview, options.get("mapping", {}))
    return rows


def _check_date_format(value):
    if value in ("iso", "mdy", "dmy", "epoch-s", "epoch-ms"):
        return
    if (isinstance(value, str) and len(value) <= 64 and re.fullmatch(r"(?:%[YmdHMSfz]|[- /.:T])+", value)
            and all(value.count(k) == 1 for k in ("%Y", "%m", "%d"))
            and all(value.count("%"+k) <= 1 for k in "HMSfz")):
        return
    raise ValueError("Choose ISO, day/month/year, month/day/year or a supported numeric date format.")


def _timestamp(value, fmt):
    """Reorder only explicitly mapped numeric dates. The normal importer validates time and zone."""
    if fmt not in ("dmy", "mdy") or not value.strip():
        return value
    match = re.fullmatch(r"(\d{1,2})([/-])(\d{1,2})\2(\d{4})([ T].*)?", value.strip())
    if not match:
        return ""  # Raw value stays in the source for correction.
    left, _, right, year, suffix = match.groups()
    month, day = (left, right) if fmt == "mdy" else (right, left)
    return f"{year}-{month.zfill(2)}-{day.zfill(2)}{suffix or ''}"


def _ingest(rows, preview, source):
    """Project selected cells into the existing auditable importer, then recover raw CSV provenance."""
    opts, headers, mapping = preview["options"], preview["headers"], preview["mapping"]
    indices = {role: headers.index(header) for role, header in mapping.items()}
    fmt = opts["date_format"]
    parser = "iso" if fmt in ("dmy", "mdy") else fmt
    source_key = source["sha256"][:16]
    wrong_width, lines, synthetic = [], [], set()
    with TemporaryDirectory() as work:
        path = Path(work) / "selected.jsonl"
        with path.open("w", encoding="utf-8") as stream:
            for first, last, cells in rows:
                if len(cells) != len(headers):
                    wrong_width.append(dict(file_index=0, file=source["name"], line=last, start_line=first,
                                            code="malformed_record", message="Wrong number of columns", raw=cells))
                    continue
                item = {k: cells[i] for k, i in indices.items()}
                if not item.get("post_id", "").strip():
                    # A source location is deliberately different from a platform post ID.
                    item["post_id"] = f"csv-row-{source_key}-{first}"
                    synthetic.add(last)
                if "timestamp" in item:
                    item["timestamp"] = _timestamp(item["timestamp"], fmt)
                    if fmt in ("dmy", "mdy") and item["timestamp"] and not item.get("timestamp_precision", "").strip():
                        # Derive precision before restoring the date in its original, non-ISO order.
                        item["timestamp_precision"] = timestamp_precision(
                            {"timestamp": item["timestamp"], "raw": item},
                            {"timestamp_format": "iso", "mapping": {"timestamp": "timestamp"}})
                # The duplicate check must compare *all* original cells, even unselected columns.
                item["_cells"] = cells
                stream.write(json.dumps(item) + "\n")
                lines.append((first, last))
        result = import_dataset([path], account_mode=True, timestamp_format=parser, max_records=FULL_LIMIT,
                                assume_timezone=opts["timezone"] or None)

    def restore(origin):
        first, last = lines[origin["line"]-1]
        origin.update(file=source["name"], line=last, start_line=first)

    for issue in result.issues:
        restore(issue)
        if "raw" in issue:
            issue["raw"] = dict(zip(headers, issue["raw"]["_cells"]))
    for record in result.records:
        for origin in record["origins"]:
            restore(origin)
        record["raw"] = dict(zip(headers, record["raw"]["_cells"]))
        origin = record["origins"][0]
        record["source_row_id"] = origin["line"] in synthetic
        if record["source_row_id"]:
            record["quality_flags"].append("generated_id")
            result.issues.append(dict(origin, code="generated_id",
                                       message="Source row key only. Platform post ID unavailable."))
    result.issues.extend(wrong_width)
    result.issues.sort(key=lambda i: i["line"])
    m = result.manifest
    counts = m["counts"]
    counts.update(scanned_rows=len(rows), generated_ids=len(synthetic),
                  quarantined_rows=counts["quarantined_rows"] + len(wrong_width))
    config = m["config"]
    # A form may submit empty values for ignored/absent optional roles. Preserve
    # those UI choices in preview, but only the applied mapping binds reviews.
    config.update(format="csv", mapping=mapping, csv_options={**opts, "mapping": mapping},
                  selection={k: preview[k] for k in ("total", "selected", "sampled")},
                  original_headers=preview["original_headers"], adapter="quick-csv/1")
    m["notes"][0] = ("First selected CSV data rows in file order. No extrapolation. "
                     "Without a source post ID, repeated rows remain separate.")
    m.update(sources=[source], issue_counts=dict(Counter(i["code"] for i in result.issues)),
             dataset_fingerprint=stable_hash([source, config]))
    return result


def _usable(record):
    return "conflicting_id" not in record["quality_flags"] and bool(record["text"].strip() or record["url"])


def prepare(raw, name, options, *, full=False):
    """Return (bounded preview, ImportResult). For a correctable input problem the result is None."""
    source = dict(name=name, bytes=len(raw), sha256=sha256(raw).hexdigest())
    opts = dict(mapping={}, encoding="utf-8", delimiter="", timezone="", date_format="iso", header=True)
    preview = dict(filename=name, headers=[], original_headers=[], rows=[], mapping={}, ambiguous={}, options=opts,
                   total=None, selected=0, sampled=False, source_sha256=source["sha256"], message="")
    try:
        if not isinstance(options, dict) or set(options) - opts.keys():
            raise ValueError("Choose CSV settings from the available fields.")
        opts.update({k: v for k, v in options.items() if k != "mapping"})
        if not isinstance(opts["header"], bool):
            raise ValueError("Choose whether the first row contains column names.")
        encoding = opts["encoding"] or "utf-8"
        if "encoding" not in options and raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            encoding = "utf-16"
        if encoding not in ENCODINGS:
            raise ValueError("Choose UTF-8, UTF-16 with a byte order mark, Windows-1252 or Latin-1.")
        opts["encoding"] = encoding
        try:
            if encoding == "utf-16" and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
                raise ValueError("UTF-16 needs a byte order mark. Check the encoding or export as UTF-8.")
            text = raw.decode("utf-8-sig" if encoding == "utf-8" else encoding)
        except UnicodeDecodeError as exc:
            preview["decoded_prefix"] = exc.object[:exc.start].decode(exc.encoding).removeprefix("\ufeff")[:400]
            position = len(raw) - len(exc.object) + exc.start + 1
            raise ValueError(f"Cannot read {encoding} near byte {position}. Check the encoding or export as UTF-8.") from exc
        if "\x00" in text:
            raise ValueError("This file contains null bytes. Choose the correct encoding or export a plain CSV.")
        rows = _read(text, preview, options, full)
        _check_date_format(opts["date_format"])
        zone = opts["timezone"]
        if not isinstance(zone, str) or (zone and not re.fullmatch(r"[A-Za-z0-9_+/-]{1,96}", zone)):
            raise ValueError("Use a time zone such as UTC, Asia/Jakarta or America/New_York.")
        if zone:
            try:
                ZoneInfo(zone)
            except (ValueError, ZoneInfoNotFoundError) as exc:
                raise ValueError("Unknown time zone. Try UTC, Asia/Jakarta or America/New_York.") from exc
        result = _ingest(rows, preview, source)
        if not any(_usable(r) for r in result.records):
            scope = "No usable posts."
            if preview["sampled"]:
                scope = f"No usable posts in the first {preview['selected']:,} of {preview['total']:,} data rows."
                if preview["total"] <= FULL_LIMIT:
                    preview["offer_full"] = True
                else:
                    scope += " Export a smaller file to check later rows."
            if result.manifest["issue_counts"].get("conflicting_id"):
                raise ValueError(f"{scope} The same ID has different versions. Check the post ID column.")
            if result.manifest["issue_counts"].get("malformed_record"):
                raise ValueError(f"{scope} Check the separator or rows with a different number of columns.")
            raise ValueError(f"{scope} Choose nonempty post text (up to 20,000 characters) or a valid HTTP(S) link (up to 4,000).")
        return preview, result
    except ValueError as exc:
        preview["message"] = str(exc)
        return preview, None


def _links(records):
    buckets = defaultdict(list)
    for r in records:
        if r["url"]:
            buckets[canonical_url(r["url"])].append(r)
    return [dict(value=url, ids=[r["post_id"] for r in group], count=len(group),
                 accounts=len({r["account_id"] for r in group if r["account_id"]}))
            for url, group in buckets.items() if len(group) > 1]


def _problems(result):
    buckets = defaultdict(list)
    labels = {
        "malformed_record": "Wrong number of columns",
        "invalid_url": "Invalid shared link",
        "invalid_content": "Missing or oversized post text or link",
        "invalid_identifier": "Identifier too long",
        "conflicting_id": "Conflicting versions of a post ID",
        "missing_account": "No account",
        "generated_id": "Row key used instead of a post ID",
        "invalid_timestamp": "Missing or unreadable publication time",
        "conflicting_post_type": "Conflicting publication types",
        "timezone": "Local time needs a time zone",
    }
    for issue in result.issues:
        code = issue["code"]
        if code == "invalid_timestamp" and "Naive timestamp" in issue["message"]:
            code = "timezone"
        buckets[code].append(issue["line"])
    return [dict(code=code, label=labels.get(code, code.replace("_", " ")), count=len(lines), lines=lines[:5])
            for code, lines in buckets.items()]


def summarize(result, preview):
    """Preserve all contributors. The UI limits examples, not the underlying group membership."""
    records = [r for r in result.records if _usable(r)]
    ids = [r["post_id"] for r in records]
    order = {k: i for i, k in enumerate(ids)}
    contributing = {r["origins"][0]["line"] for r in records}
    needs_zone = sum(i["code"] == "invalid_timestamp" and "Naive timestamp" in i["message"]
                     and i["line"] in contributing for i in result.issues)
    day_ids = defaultdict(list)
    for record in records:
        if record["timestamp"]:
            day_ids[record["timestamp"][:10]].append(record["post_id"])
    wording = []
    for g in review_groups(records):
        if g["post_count"] > 1:
            members = sorted(g["post_ids"], key=order.get)
            wording.append(dict(value=records[order[members[0]]]["text"], count=g["post_count"],
                                accounts=g["account_count"], ids=members))
    links = _links(records)
    for groups in (wording, links):
        groups.sort(key=lambda g: (-g["count"], order[g["ids"][0]]))
    days = [dict(date=k, count=len(v), ids=v) for k, v in sorted(day_ids.items())]
    issues = _problems(result)
    counts = result.manifest["counts"]
    dated = sum(len(day["ids"]) for day in days)
    settings = dict(preset="Quick overview", version=__version__, revision="quick/1",
                    dataset_fingerprint=result.manifest["dataset_fingerprint"], source_sha256=preview["source_sha256"],
                    options=result.manifest["config"]["csv_options"], total=preview["total"], selected=preview["selected"],
                    sampled=preview["sampled"], selection="First data records in CSV order, including rejected rows",
                    methods=["normalized text equality", "canonical URL equality", "UTC publication day"],
                    minimum_group_size=2, seed=None, time_gap=None, review_basis="original imported values")
    return dict(posts=len(records), accounts=len({r["account_id"] for r in records if r["account_id"]}),
                dated=dated, eligible=counts["analysis_eligible"], with_account=sum(bool(r["account_id"]) for r in records),
                with_text=sum(bool(r["text"].strip()) for r in records), with_url=sum(bool(r["url"]) for r in records),
                duplicates=counts["duplicate_rows"], conflicts=sum("conflicting_id" in r["quality_flags"] for r in result.records),
                excluded=preview["selected"]-len(records)-counts["duplicate_rows"], undated=len(records)-dated,
                needs_timezone=needs_zone,
                missing_language=sum(not r["language"] for r in records), ids=ids, days=days, wording=wording,
                links=links, issues=issues, settings=settings, run_id=stable_hash(settings))
