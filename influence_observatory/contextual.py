"""Descriptive constrained and legacy author reassignments on a fixed import."""

from collections import defaultdict
from dataclasses import replace
import random
from statistics import mean, pstdev

from .accounts import timestamp_precision
from .content import METHODS, content_evidence, finite_number, relationship_pairs, tokenize
from .core import content_key
from .experiments import shuffle_in_blocks
from .ingest import stable_hash


LEGACY_SECONDS = 28 * 86400
MIN_STRATUM = 4
MAX_REPEATS = 99
MAX_POSTS = 5000
MAX_CHARACTERS = 2_000_000
MAX_CANDIDATES = 50_000
MAX_TOTAL = 2_000_000
UNKNOWN = {"", "?", "unknown", "und", "zxx", "mul", "n/a", "none", "null", "unspecified"}


def _context(record, namespace, config=None):
    platform = record.get("platform_namespace") or namespace
    language = (record.get("language") or "").strip().casefold()
    precision = (timestamp_precision(record, config) if config and "raw" in record else
                 (record.get("timestamp_precision") or "").strip().casefold().removesuffix("s"))
    if (platform.strip().casefold() in UNKNOWN or platform == "import"
            or language.partition("-")[0] in UNKNOWN
            or precision not in {"", "hour", "minute", "second", "millisecond", "microsecond"}):
        return None
    return platform, language


def _has_signal(post, method):
    if method in ("url", "text"):
        return bool(content_key(post, method))
    if method in ("jaccard", "tfidf"):
        return bool(tokenize(post.text))
    return bool(post.text.strip())


def _strata(posts, contexts, legacy=False):
    """Use fixed UTC hours, preserving the historical block calculation verbatim."""
    groups = defaultdict(list)
    for i, post in enumerate(posts):
        if legacy:
            key = int(post.timestamp.timestamp()) // LEGACY_SECONDS
        else:
            key = contexts[i], post.timestamp.replace(minute=0, second=0, microsecond=0)
        groups[key].append(i)
    movable = []
    for indices in groups.values():
        if not legacy and (contexts[indices[0]] is None or len(indices) < MIN_STRATUM):
            continue
        if len({posts[i].account_id for i in indices}) > 1:
            movable.append(indices)
    return len(groups), movable


def _shuffle(authors, groups, seed):
    rng = random.Random(seed)
    result = list(authors)
    for indices in groups:
        labels = [authors[i] for i in indices]
        rng.shuffle(labels)
        for i, label in zip(indices, labels):
            result[i] = label
    return tuple(result)


def _reassign(evidence, authors):
    """Restore the collector's cross-account filter and both endpoint orientations."""
    for row in evidence:
        a, b = authors[row["a"]], authors[row["b"]]
        if a == b:
            continue
        if a < b:
            yield dict(row, a=a, b=b)
        else:
            yield dict(row, a=b, b=a, post_a=row["post_b"], post_b=row["post_a"],
                       time_a=row["time_b"], time_b=row["time_a"],
                       event_a=row["event_b"], event_b=row["event_a"])


def _summarize(name, counts, observed, effective, strata, groups, comparisons):
    reason = None
    if not groups:
        reason = "No movable stratum. All assignments are fixed."
    elif not effective:
        reason = "No sampled assignment changed."
    elif effective < 2:
        reason = "Fewer than two distinct changed assignments."
    elif len(set(counts)) == 1:
        reason = "The edge count was constant across sampled assignments."
    center = mean(counts)
    return dict(name=name, counts=counts, mean=center, sd=pstdev(counts),
                difference=observed - center, valid=len(counts), effective=effective,
                degenerate=bool(reason), reason=reason, strata=strata,
                movable_strata=len(groups), movable_posts=sum(map(len, groups)),
                comparisons=comparisons)


def compare(result, *, method="normalized", min_events=2, min_similarity=70,
            window_seconds=3600, repeats=19, seed=17, comparison_limit=2_000_000):
    """Compare all qualifying account pairs, without conditioning on observed edges.

    Cache author-independent candidates once, including same-author slots. Never
    substitute a broader stratum or publish an incomplete set of draws.
    """
    if method not in METHODS or method == "semantic":
        raise ValueError("Choose an offline lexical or URL method")
    for value, lower, field in ((min_events, 1, "min_events"), (repeats, 1, "repeats"),
                                (comparison_limit, 0, "comparison_limit"), (seed, None, "seed")):
        if type(value) is not int or (lower is not None and value < lower):
            raise ValueError(f"Invalid integer for {field}")
    finite_number(min_similarity, "min_similarity", maximum=100)
    finite_number(window_seconds, "window_seconds")
    # Explicit CLI defaults (70.0) and API defaults (70) have the same identity.
    if min_similarity == int(min_similarity):
        min_similarity = int(min_similarity)
    if window_seconds == int(window_seconds):
        window_seconds = int(window_seconds)
    settings = dict(model="contextual/1", scope="full eligible import", method=method,
                    min_events=min_events, min_similarity=min_similarity,
                    window_seconds=window_seconds, repeats=repeats, seed=seed,
                    comparison_limit=comparison_limit, legacy_seconds=LEGACY_SECONDS,
                    constraints=["platform", "declared language", "UTC hour"],
                    min_stratum_posts=MIN_STRATUM, min_stratum_authors=2)
    fingerprint = result.manifest.get("dataset_fingerprint")
    records = {r["post_id"]: r for r in result.records if r["analysis_eligible"]}
    output = dict(settings=settings, dataset_fingerprint=fingerprint,
                  run_id=stable_hash([fingerprint, settings]), eligible=len(records),
                  comparisons=0, candidate_pairs=None, comparison_bound=None,
                  observed=None, contextual=None, legacy=None,
                  interpretation="Descriptive sensitivity to author assignment. "
                  "Simulation spread does not measure intent or population uncertainty.")

    def stop(status, reason):
        return dict(output, status=status, reason=reason)

    if len(records) > MAX_POSTS or repeats > MAX_REPEATS:
        return stop("limited", f"Reference caps are {MAX_POSTS:,} eligible posts and {MAX_REPEATS} draws per family.")
    posts = result.posts
    if sum(len(p.text) + len(p.url) for p in posts) > MAX_CHARACTERS:
        return stop("limited", f"Reference cap is {MAX_CHARACTERS:,} text and URL characters.")
    config = result.manifest.get("config", {})
    contexts = [_context(records[p.post_id], config.get("namespace", ""), config) for p in posts]
    authors = tuple(p.account_id for p in posts)
    output.update(unknown_context_posts=contexts.count(None), accounts=len(set(authors)))
    output["run_id"] = stable_hash([fingerprint, settings, [
        stable_hash([p.post_id, p.timestamp.isoformat(), p.account_id, p.text, p.url, context])
        for p, context in zip(posts, contexts)]])
    if output["accounts"] < 2:
        return stop("unavailable", "At least two eligible accounts are needed.")
    output["signal_posts"] = sum(_has_signal(p, method) for p in posts)
    if not output["signal_posts"]:
        return stop("unavailable", "No usable source values for the selected method.")

    # Give each slot a distinct temporary account. A pair from the same author
    # can become a cross-account match in a draw, and conversely.
    passes = 1 + 2 * repeats
    budget = min(comparison_limit, MAX_TOTAL)
    cap = min(MAX_CANDIDATES, budget // passes)
    try:
        pool = content_evidence([replace(p, account_id=i) for i, p in enumerate(posts)],
                                method, min_similarity, window_seconds, comparison_limit=cap)
    except ValueError as exc:
        if not str(exc).startswith("Too many content comparisons"):
            raise
        output["comparisons"] = cap
        return stop("limited", f"Over {cap:,} potential candidates per pass for {passes} passes "
                    f"({budget:,} total budget, {MAX_CANDIDATES:,} per-pass cap). Narrow the import or gap.")
    output.update(candidate_pairs=pool["comparisons"], comparisons=pool["comparisons"],
                  comparison_bound=passes * pool["comparisons"])
    # Local to this complete corpus, context and settings. Cache counts only.
    cache = {}

    def count(assignment):
        if assignment not in cache:
            rows = _reassign(pool["evidence"], assignment)
            cache[assignment] = len(relationship_pairs(rows, min_events, min_similarity, window_seconds))
        return cache[assignment]

    observed = output["observed"] = count(authors)
    for family, name in (("contextual", "Platform × declared language × UTC hour"),
                         ("legacy", "Legacy 28-day UTC author shuffle")):
        legacy = family == "legacy"
        strata, groups = _strata(posts, contexts, legacy)
        start = len(cache)
        counts, changed = [], set()
        for i in range(repeats):
            if legacy:
                draw = tuple(p.account_id for p in shuffle_in_blocks(posts, seed + i, LEGACY_SECONDS))
            else:
                draw = _shuffle(authors, groups, seed + i)
            if draw != authors:
                changed.add(draw)
            counts.append(count(draw))
        comparisons = (len(cache) - start) * len(pool["evidence"])
        output["comparisons"] += comparisons
        output[family] = _summarize(name, counts, observed, len(changed), strata, groups, comparisons)
    return dict(output, status="complete", reason=None)
