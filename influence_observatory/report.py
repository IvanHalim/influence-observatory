"""Package evidence into an offline, interactive HTML report."""

from dataclasses import asdict
from pathlib import Path
import json

from .core import shared_evidence, null_comparison, score_pairs, evaluate_pairs


def build_payload(posts, title=None, truth=None, repeats=31):
    rows = []
    for post in posts:
        row = asdict(post)
        row["timestamp"] = post.timestamp.isoformat()
        rows.append(row)
    title = title or ("Synthetic sharing study" if truth is not None else "Imported dataset")
    payload = {"schema_version": 1, "title": title,
               "synthetic": truth is not None, "posts": rows,
               "max_window_seconds": 300,
               "signals": {signal: shared_evidence(posts, 300, signal) for signal in ("url", "text")},
               "reference": null_comparison(posts, repeats=repeats)}
    if truth is not None:
        payload["synthetic_evaluation"] = evaluate_pairs(
            score_pairs(payload["signals"]["url"], 3, 60), truth)
        payload["ground_truth"] = truth
    return payload


def render_html(payload):
    template = Path(__file__).with_name("explorer.html").read_text(encoding="utf-8")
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
