"""Time synthetic evidence collection separately from filtering, as in benchmark_content."""

from datetime import datetime, timedelta, timezone
import gc
import hashlib
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter
import tracemalloc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from influence_observatory.content import content_evidence, relationship_pairs
from influence_observatory.core import Post


def workloads():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    # Neighbors share a sparse notice. Dense notices have a common prefix,
    # with only identical topic templates reaching the positive score floor.
    for name, size, accounts, spacing, floor in [
        ("sparse", 4000, 100, 60, 70),
        ("dense", 1000, 25, 4, 70),
        ("zero floor", 500, 25, 4, 0),
        ("one author", 2001, 1, 0, 70),
    ]:
        posts = []
        for i in range(size):
            if name == "sparse":
                text = f"district{i // 2} bulletin{i // 2} update{i // 2}"
            else:
                topic = i % 20
                text = f"Public notice for the next meeting of ward{topic} issue{topic} route{topic}"
            posts.append(Post(str(i), str(i % accounts), start + timedelta(seconds=i * spacing), text))
        yield name, posts, floor


def measure(name, posts, floor, trials=5):
    window = min(86400, (posts[-1].timestamp - posts[0].timestamp).total_seconds())

    def collect():
        return content_evidence(posts, "jaccard", floor, window)

    collection, filtering = [], []
    for _ in range(trials):
        gc.collect()
        start = perf_counter()
        bundle = collect()
        middle = perf_counter()
        edges = relationship_pairs(bundle["evidence"], 1, floor, window)
        end = perf_counter()
        collection.append(middle - start)
        filtering.append(end - middle)
        del bundle, edges

    # Allocation tracing slows down the inner loop. Keep it out of timings.
    gc.collect()
    tracemalloc.start()
    bundle = collect()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    edges = relationship_pairs(bundle["evidence"], 1, floor, window)
    digest = hashlib.sha256()
    for rows in (bundle["evidence"], edges):
        for row in rows:
            digest.update(json.dumps(row, sort_keys=True).encode() + b"\n")
    return {
        "workload": name, "posts": len(posts), "accounts": len({p.account_id for p in posts}),
        "span_seconds": (posts[-1].timestamp - posts[0].timestamp).total_seconds(),
        "window_seconds": window, "floor": floor, "comparisons": bundle["comparisons"],
        "witnesses": len(bundle["evidence"]), "pairs": len(edges),
        "events": sum(edge["matching_events"] for edge in edges),
        "ordered_witnesses_and_pairs_sha256": digest.hexdigest(),
        "median_collection_seconds": median(collection), "median_filter_seconds": median(filtering),
        "peak_traced_collection_bytes": peak,
    }


if __name__ == "__main__":
    print(json.dumps({
        "python": platform.python_version(), "platform": platform.platform(),
        "method": "jaccard", "min_events": 1, "timing_trials": 5,
        "results": [measure(*workload) for workload in workloads()],
    }, indent=2))
