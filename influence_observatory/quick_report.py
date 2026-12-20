"""Bind the CSV overview and the existing offline workspace to the same import."""

import json
from pathlib import Path

from . import __version__
from .bundle import capabilities
from .content import finite_number
from .ingest import stable_hash
from .report import attach_community, build_import_payload, render_html

HERE = Path(__file__).parent
INPUT_OPTIONS = {"mapping", "delimiter", "header", "encoding", "timezone", "date_format"}
LAYERS = ("normalized", "url", "jaccard", "tfidf", "text", "exact")


def example():
    return (HERE / "riverside.csv").read_bytes(), "Riverside market.csv"


def analysis_options(options):
    full = options.get("full", False)
    if type(full) is not bool:
        raise ValueError("Choose the quick overview or a full run.")
    if not options.keys() <= INPUT_OPTIONS | {"full", "methods", "gap", "score", "profile", "references", "experiments"}:
        raise ValueError("Unknown study option. Reopen the settings to retry.")
    if not full and options.keys() - INPUT_OPTIONS - {"full"}:
        raise ValueError("Use the advanced workspace to change comparison settings.")
    methods = options.get("methods", list(LAYERS[:4 if full else 2]))
    if (not isinstance(methods, list) or not methods or any(v not in LAYERS for v in methods)
            or len(set(methods)) != len(methods)):
        raise ValueError("Choose at least one distinct text or link comparison.")
    gap, score = options.get("gap", 1), options.get("score", 70)
    for key, value, maximum in (("Gap in days", gap, 3660), ("Minimum score", score, 100)):
        if type(value) not in (int, float):
            raise ValueError(f"{key} needs a number.")
        finite_number(value, key, maximum=maximum)
    profile = options.get("profile", "civic")
    if profile not in ("civic", "open-en", "none"):
        raise ValueError("Choose a supported offline reading profile.")
    reference = options.get("references", full)
    experiments = options.get("experiments", False)
    if type(reference) is not bool or type(experiments) is not bool:
        raise ValueError("Choose whether to run references.")
    return dict(full=full, methods=methods, score=score, gap=gap, profile=profile,
                references=reference, experiments=experiments, seed=17, repeats=19,
                comparison_limit=100000 if full else 5000)


def analyze(raw, name, options):
    """Quick findings always use the same records as the embedded review desk."""
    from .quick import prepare, summarize

    if not isinstance(options, dict):
        raise ValueError("Expected CSV settings.")
    settings = analysis_options(options)
    preview, result = prepare(raw, name, {k: v for k, v in options.items() if k in INPUT_OPTIONS},
                              full=settings["full"])
    if result is None:
        return {"preview": preview}
    fictional = (raw, name) == example()
    if fictional:
        result.manifest["source_card"] = {"title": "Riverside market · fictional example", "kind": "fictional"}
    summary = summarize(result, preview)
    scope = (f"First {preview['selected']:,} of {preview['total']:,} data rows" if preview["sampled"]
             else f"All {preview['selected']:,} data rows")
    try:
        payload = build_import_payload(
            result, f"{name} · {scope}", include_accounts=True,
            include_narrative=settings["profile"] != "none", narrative_profile=settings["profile"],
            methods=settings["methods"], minimum_similarity=settings["score"],
            max_window_seconds=settings["gap"] * 86400, comparison_limit=settings["comparison_limit"],
            run_references=settings["experiments"], repeats=settings["repeats"], review_seed=settings["seed"],
            skip_dense_layers=not settings["full"])
    except ValueError as exc:
        if "comparison" in str(exc).lower() or "candidate" in str(exc).lower():
            raise ValueError("Too many pairs for a complete run. Try a shorter time gap, fewer methods "
                             "or turn off the extra experiments. No partial results were saved.") from exc
        raise
    methods = list(payload["analyses"])
    attach_community(payload, result, capabilities(result), method=methods[0] if methods else settings["methods"][0],
                     gap=min(3600, settings["gap"] * 86400), score=settings["score"],
                     repeats=settings["repeats"] if settings["references"] else 0,
                     seed=settings["seed"], comparison_limit=settings["comparison_limit"])
    settings.update(completed_methods=methods, omitted=payload["scope"].get("omitted_methods", {}),
                    reference_status=payload["community"]["reference"]["status"],
                    narrative_run_id=payload.get("narrative", {}).get("run_id"),
                    review_basis="Original import. Review changes stay in the advanced workspace.")
    identity = stable_hash(["overview/1", __version__, preview["source_sha256"], preview["options"],
                            result.manifest["dataset_fingerprint"], summary["run_id"], settings])
    run = dict(format="influence-observatory/overview/1", version=__version__, id=identity,
               scope=scope, fictional=fictional, analysis=settings)
    payload["overview"] = run
    return {"run": run, "preview": preview, "summary": summary, "advanced": render_html(payload)}


def _page(data):
    # Source text enters the page only here. No further template processing.
    encoded = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    html = (HERE / "overview.html").read_text(encoding="utf-8")
    return (html.replace("__CSS__", (HERE / "overview.css").read_text(encoding="utf-8"))
            .replace("__JS__", (HERE / "overview.js").read_text(encoding="utf-8"))
            .replace("__SESSION__", encoded))


def shell(token):
    return _page({"token": token})


def offline(result):
    """Never serialize the service URL, token or absolute input path."""
    return _page({"report": result})
