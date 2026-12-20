"""Build the small offline comparison and optionally measure both full report paths."""
import argparse
import json
from pathlib import Path
import platform
import sys
import tempfile
import time
import tracemalloc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from influence_observatory.ingest import file_hash, import_dataset
from influence_observatory.report import build_import_payload, save_report

CASE = ROOT / "data/open_case"
INPUTS = [CASE / "posts.jsonl", CASE / "context.jsonl"]


def build(profile="open-en", cache=None):
    data = import_dataset(INPUTS, namespace="hansard", account_mode=True, assume_timezone="Europe/London",
                          source_card=json.loads((CASE / "source.json").read_text(encoding="utf-8")))
    return build_import_payload(data, "English issue discovery · Commons debates and notices",
                                narrative_profile=profile, narrative_cache=cache, include_accounts=True,
                                methods=["normalized", "jaccard", "tfidf"], minimum_similarity=0.0,
                                max_window_seconds=86400, run_references=False)


def measure():
    results = {"environment": {"python": platform.python_version(), "platform": platform.platform()},
               "scope": "Source import to saved HTML. One pass per stage. The open report also runs civic uncached.",
               "input_bytes": {p.name: p.stat().st_size for p in INPUTS},
               "inputs_sha256": {p.name: file_hash(p) for p in INPUTS}}
    with tempfile.TemporaryDirectory() as tmp:
        for profile in ("civic", "open-en"):
            cache, timings = {}, {}
            for stage in ("cold", "warm"):
                tracemalloc.start()
                start = time.perf_counter()
                payload = build(profile, cache)
                output = save_report(payload, Path(tmp) / "report.html")
                seconds = time.perf_counter() - start
                peak = tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
                run = payload["narrative"]
                timings[stage] = {"seconds": round(seconds, 6), "peak_traced_bytes": peak,
                                  "html_bytes": output.stat().st_size, "cache": run["cache_stats"],
                                  "run_id": run["run_id"], "status": run["scope"]["status_counts"],
                                  "truncated": run["scope"]["truncated"]}
                if stage == "cold":
                    reference = run
                elif any(reference[k] != run[k] for k in ("run_id", "records", "groups", "queue")):
                    raise ValueError("Cold and warm runs differ")
            results[profile] = timings
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/Open_Narrative_Observatory.html")
    parser.add_argument("--measure", type=Path, help="Optional cold/warm measurement JSON path")
    args = parser.parse_args()
    if args.measure:
        args.measure.parent.mkdir(parents=True, exist_ok=True)
        args.measure.write_text(json.dumps(measure(), indent=2) + "\n", encoding="utf-8")
    payload = build()
    review = json.loads((CASE / "example_review_066.json").read_text(encoding="utf-8"))
    run = payload["narrative"]
    print(save_report(payload, args.out), run["scope"]["status_counts"])
    if run["run_id"] != review["run_id"]:
        print("The saved example review requires reassessment on this run.")
