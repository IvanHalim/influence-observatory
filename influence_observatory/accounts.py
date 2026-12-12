"""Prepare versioned account evidence for the same offline browser/Node analysis engine."""
from urllib.parse import urlsplit
import json
import re

from .core import canonical_url
from .ingest import stable_hash


VERSION = "account-history/1"


def timestamp_precision(record, config):
    """Granularity of the supplied literal/format, separate from clock accuracy."""
    declared = (record.get("timestamp_precision") or "").strip().lower().removesuffix("s")
    if declared:
        return declared if declared in {"day", "hour", "minute", "second", "millisecond", "microsecond"} else "unknown"
    if not record.get("timestamp"):
        return "unknown"
    fmt = config["timestamp_format"]
    if fmt in {"epoch-ms", "epoch-s"}:
        return "millisecond" if fmt == "epoch-ms" else "second"
    if fmt != "iso":
        for token, precision in (("%f","microsecond"),("%S","second"),("%M","minute"),("%H","hour"),("%I","hour"),("%d","day")):
            if token in fmt:
                return precision
        return "unknown"
    raw = str(record["raw"].get(config["mapping"].get("timestamp"), "")).strip()
    parts = re.match(r"^\d{4}-\d{2}-\d{2}(?:[T ](\d{2})(?::(\d{2})(?::(\d{2})(?:[.,](\d+))?)?)?)?", raw)
    if not parts:
        return "unknown"
    hr, minute, sec, fraction = parts.groups()
    if fraction:
        return "millisecond" if len(fraction) <= 3 else "microsecond"
    return "second" if sec else "minute" if minute else "hour" if hr else "day"


def account_bundle(result, narrative=None, observations=None, *, experimental=True):
    from .observations import import_observations
    namespace = result.manifest["config"]["namespace"]
    obs = observations if observations is not None else import_observations(namespace=namespace)
    annotated = {r["post_id"]: r for r in (narrative or {}).get("records", [])}
    rows = []
    for original in result.records:
        ns = original.get("platform_namespace", namespace)
        actor = original.get("source_account_id", original["account_id"])
        uri = canonical_url(original["url"]) if original["url"] else None
        # Full raw and narrative records already have stable identifiers in the import/report.
        annotation = annotated.get(original["post_id"])
        public = {k: v for k, v in original.items() if k != "raw"}
        rows.append({**public, "platform_namespace": ns, "source_account_id": actor,
                     "account_key": json.dumps([ns, actor], ensure_ascii=False, separators=(",", ":")) if actor else None,
                     "timestamp_precision": timestamp_precision(original, result.manifest["config"]),
                     "canonical_url": uri, "domain": urlsplit(uri).hostname if uri else None,
                     "source_hash": stable_hash(original["raw"]), "analysis": annotation})
    semantics = {k: narrative[k] for k in ("schema_version", "run_id", "backend", "codebook_version") if narrative and k in narrative}
    source_run = stable_hash([VERSION, result.manifest["dataset_fingerprint"], semantics, [r["source_hash"] for r in rows]])
    return {"schema_version": VERSION, "algorithm_revision": "0.6.0/1",
            "dataset_fingerprint": result.manifest["dataset_fingerprint"], "namespace": namespace,
            "source_run_id": source_run, "run_id": stable_hash([source_run, obs["fingerprint"], experimental, "0.6.0/1"]),
            "experimental_enabled": experimental, "narrative": semantics, "groups": (narrative or {}).get("groups", []),
            "post_manifest": result.manifest, "records": rows, "observations": obs["records"],
            "observation_manifest": {k: v for k, v in obs.items() if k != "records"}}


def analyze_account_view(bundle, query=None, *, node="node"):
    """Run the desk's exact analytical implementation from Python (requires Node 18+)."""
    from pathlib import Path
    import subprocess

    if query is not None and not isinstance(query, dict):
        raise ValueError("Expected an account query object.")
    data = json.dumps({"accounts": bundle, "query": query or {}}, ensure_ascii=True, allow_nan=False)
    try:
        process = subprocess.run([node, str(Path(__file__).with_name("account_export.js"))], input=data,
                                 text=True, encoding="utf-8", capture_output=True)
    except FileNotFoundError as exc:
        raise ValueError("Account JSON queries require Node.js 18+ on PATH. Offline HTML viewing uses the browser.") from exc
    if process.returncode:
        raise ValueError("Account query failed: " + process.stderr.strip())
    return json.loads(process.stdout)
