"""Package evidence into an offline, interactive HTML report."""

from dataclasses import asdict
from pathlib import Path
import json

from .core import shared_evidence, null_comparison, score_pairs, evaluate_pairs
from .content import content_evidence, finite_number
from .experiments import content_null


def build_payload(posts, title=None, truth=None, repeats=31, *, minimum_similarity=30,
                  max_window_seconds=90*86400, encoder=None, comparison_limit=2000000):
    if not posts:
        raise ValueError("A report requires at least one post")
    finite_number(max_window_seconds, "max_window_seconds")
    finite_number(minimum_similarity, "minimum_similarity", maximum=100)
    rows = []
    for post in posts:
        row = asdict(post)
        row["timestamp"] = post.timestamp.isoformat()
        row["timestamp_seconds"] = post.timestamp.timestamp()
        rows.append(row)
    title = title or ("Synthetic sharing study" if truth is not None else "Imported dataset")
    stamps = [p.timestamp.timestamp() for p in posts]
    scope_window = min(max_window_seconds, max(stamps)-min(stamps))
    methods = ["url", "text", "exact", "normalized", "jaccard", "tfidf"]
    if encoder is not None:
        methods.append("semantic")
    analyses = {method: content_evidence(posts, method, minimum_similarity, scope_window,
                                         encoder=encoder, comparison_limit=comparison_limit)
                for method in methods}
    payload = {"schema_version": 3, "version": "0.3.0", "title": title,
               "synthetic": truth is not None, "posts": rows,
               "max_window_seconds": 300,
               "signals": {signal: shared_evidence(posts, 300, signal) for signal in ("url", "text")},
               "reference": null_comparison(posts, repeats=repeats),
               "analyses": analyses,
               "scope": {"start": min(stamps), "end": max(stamps),
                         "max_window_seconds": scope_window, "minimum_similarity": minimum_similarity,
                         "complete_within_bounds": True},
               "semantic": encoder.metadata() if encoder is not None else {
                   "unavailable": "Not precomputed. Rebuild with --semantic-model and a local sentence model."},
               "event_definition": "Maximum one-to-one matching of distinct normalized text per account pair (canonical URLs for links). Repeated identical content counts once across the selected period.",
               "defaults": {"method": "jaccard", "similarity": max(70, minimum_similarity),
                            "window_seconds": min(14*86400, scope_window), "min_events": 3},
               "content_reference": content_null(posts, repeats=repeats)}
    if truth is not None:
        payload["synthetic_evaluation"] = evaluate_pairs(
            score_pairs(payload["signals"]["url"], 3, 60), truth)
        payload["ground_truth"] = truth
    return payload


def render_html(payload):
    template = Path(__file__).with_name("explorer.html").read_text(encoding="utf-8")
    template = template.replace("__OBSERVATORY_SCORER__", Path(__file__).with_name("relationships.js").read_text(encoding="utf-8"))
    # The JSON lives inside a script element. Escape '<' even for application/json
    # so imported text cannot terminate that element with a closing script tag.
    encoded = json.dumps(payload, ensure_ascii=True).replace("<", "\\u003c").replace(
        ">", "\\u003e").replace("&", "\\u0026")
    return template.replace("__OBSERVATORY_PAYLOAD__", encoded)


def save_report(payload, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html(payload), encoding="utf-8")
    return path
