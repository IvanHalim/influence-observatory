"""Reproducible synthetic evaluation and descriptive temporal randomization."""

from collections import defaultdict
from dataclasses import replace
import random
import time

from .content import content_evidence, relationship_pairs
from .core import evaluate_pairs


def shuffle_in_blocks(posts, seed, block_seconds=7*86400):
    """Retain author counts per fixed UTC block; reassign authors to timed texts."""
    if not isinstance(block_seconds, int) or isinstance(block_seconds, bool) or block_seconds < 1:
        raise ValueError("block_seconds must be a positive integer")
    rng, groups, shuffled = random.Random(seed), defaultdict(list), list(posts)
    for i, post in enumerate(posts):
        groups[int(post.timestamp.timestamp()) // block_seconds].append(i)
    for indices in groups.values():
        authors = [posts[i].account_id for i in indices]
        rng.shuffle(authors)
        for i, author in zip(indices, authors):
            shuffled[i] = replace(posts[i], account_id=author)
    return shuffled


def content_null(posts, method="jaccard", min_similarity=70, window_seconds=14*86400,
                 min_events=3, repeats=19, seed=100, block_seconds=28*86400, encoder=None,
                 *, comparison_limit=2000000):
    if not isinstance(repeats, int) or isinstance(repeats, bool) or repeats < 1:
        raise ValueError("repeats must be a positive integer")
    def count(rows):
        ev = content_evidence(rows, method, min_similarity, window_seconds, encoder=encoder,
                              comparison_limit=comparison_limit)
        return len(relationship_pairs(ev["evidence"], min_events, min_similarity, window_seconds))
    observed = count(posts)
    counts = [count(shuffle_in_blocks(posts, seed+i, block_seconds)) for i in range(repeats)]
    return {"observed_edges": observed, "shuffled_edge_counts": counts,
            "shuffled_mean": sum(counts)/repeats, "repeats": repeats, "seed": seed,
            "block_seconds": block_seconds, "method": method, "min_similarity": min_similarity,
            "window_seconds": window_seconds, "min_events": min_events,
            "interpretation": "Descriptive fixed reference, not a p-value or probability of coordination. UTC block exchangeability may fail for specialized topics, news and schedules."}


def benchmark_content(posts, truth, methods=("exact", "normalized", "jaccard", "tfidf"),
                      thresholds=(30, 50, 70, 90, 100), windows=(60, 86400, 14*86400, 90*86400),
                      min_events=3, encoder=None):
    results = []
    accounts = {p.account_id for p in posts}
    expected = {tuple(sorted(pair)) for pair in truth["coordinated_pairs"]}
    if any(len(pair) != 2 or pair[0] == pair[1] or not set(pair) <= accounts for pair in expected):
        raise ValueError("Evaluation labels must be distinct pairs of observed accounts")
    for method in methods:
        begun = time.perf_counter()
        bundle = content_evidence(posts, method, min(thresholds), max(windows), encoder=encoder)
        collected = time.perf_counter() - begun
        for threshold in thresholds:
            for window in windows:
                begun = time.perf_counter()
                edges = relationship_pairs(bundle["evidence"], min_events, threshold, window)
                metrics = evaluate_pairs(edges, truth)
                all_pairs = len(accounts)
                all_pairs = all_pairs * (all_pairs-1) // 2
                negatives = all_pairs - len(expected)
                predicted = {tuple(sorted((e["a"], e["b"]))) for e in edges}
                results.append({"method": method, "similarity": threshold, "window_seconds": window,
                    "min_events": min_events, **metrics,
                    "false_positive_rate": metrics["false_positive_pairs"] / negatives if negatives else None,
                    "false_positive_pairs_detail": sorted(predicted - expected),
                    "missed_pairs": sorted(expected - predicted),
                    "scenario_detections": {name: tuple(sorted(info["accounts"])) in predicted
                                            for name, info in truth.get("scenarios", {}).items()},
                    "candidate_comparisons": bundle["comparisons"],
                    "collection_seconds": collected, "filter_seconds": time.perf_counter()-begun})
    return results
