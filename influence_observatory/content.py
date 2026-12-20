"""Content relationships, with explicit observations and no inferred intent.

The lightweight methods use the standard library. All thresholds are similarity
points in [0, 100], not percentages of certainty. No generator labels enter here.
"""

from collections import Counter, defaultdict, deque
from datetime import datetime
import hashlib
import math
import re
import unicodedata

from .core import canonical_url, content_key, parse_timestamp


METHODS = ("url", "text", "exact", "normalized", "jaccard", "tfidf", "semantic")


def normalize_text(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


def tokenize(text):
    """Unicode word tokens; no stemming, stopword list, or language inference."""
    return _tokens(normalize_text(text))


def _tokens(normalized):
    return re.findall(r"[^\W_]+", normalized, flags=re.UNICODE)


def tfidf_vectors(texts):
    """Raw TF × smoothed IDF, followed by L2 normalization over this corpus.

    idf(t) = 1 + log((1 + N)/(1 + df(t))). Empty vectors stay empty.
    """
    counts = [Counter(tokenize(text)) for text in texts]
    frequency = Counter(token for row in counts for token in row)
    result = []
    for row in counts:
        weights = {t: n * (1 + math.log((1 + len(texts)) / (1 + frequency[t])))
                   for t, n in row.items()}
        norm = math.sqrt(sum(v * v for v in weights.values()))
        result.append({t: v / norm for t, v in weights.items()} if norm else {})
    return result


def similarity_score(left, right, method):
    """Score prepared strings, token sets, sparse TF–IDF, or unit vectors."""
    if method in {"url", "text", "exact", "normalized"}:
        return 100.0 if left and left == right else 0.0
    if method == "jaccard":
        overlap = len(left & right)
        union_size = len(left) + len(right) - overlap
        return 100 * overlap / union_size if union_size else 0.0
    if method == "tfidf":
        dot = sum(v * right.get(t, 0) for t, v in left.items())
        return 100.0 if math.isclose(dot, 1, rel_tol=0, abs_tol=1e-12) else min(100.0, 100 * dot)
    if method == "semantic":
        dot = sum(a * b for a, b in zip(left, right))
        return 100.0 if math.isclose(dot, 1, rel_tol=0, abs_tol=1e-12) else 100 * max(0.0, min(1.0, dot))
    raise ValueError(f"Unknown similarity method: {method}")


def finite_number(value, name, minimum=0, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"{name} outside supported range")
    return value


def period_bound(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        value = value.isoformat()
    return parse_timestamp(value).timestamp()


def content_evidence(posts, method="jaccard", min_similarity=0, window_seconds=90*86400,
                     start=None, end=None, comparison_limit=2000000, encoder=None):
    """Collect ALL qualifying source witnesses, with deterministic ordering.

    Equality uses content buckets; positive lexical thresholds use inverted token
    indexes with temporal eviction. Threshold zero and semantic search require all
    cross-account temporal candidates. No lexical blocking is applied to semantics.
    Dense jobs fail explicitly at comparison_limit, never silently lose evidence.
    TF–IDF is fitted to the supplied corpus BEFORE period filtering, so narrower
    exported periods retain the same scores. Refitting is a separate analysis.
    """
    if method not in METHODS:
        raise ValueError(f"Unknown similarity method: {method}")
    finite_number(min_similarity, "min_similarity", maximum=100)
    finite_number(window_seconds, "window_seconds")
    if not isinstance(comparison_limit, int) or isinstance(comparison_limit, bool) or comparison_limit < 0:
        raise ValueError("comparison_limit must be a nonnegative integer")
    lo, hi = period_bound(start), period_bound(end)
    if lo is not None and hi is not None and lo > hi:
        raise ValueError("Analysis start must not follow end")
    posts = sorted(posts, key=lambda p: (p.timestamp, p.post_id))
    if len({p.post_id for p in posts}) != len(posts):
        raise ValueError("Post IDs must be unique; use load_posts to collapse duplicate rows")
    stamps = [period_bound(p.timestamp) for p in posts]
    norms = [normalize_text(p.text) for p in posts]
    if method == "url":
        prepared = [canonical_url(p.url) for p in posts]
    elif method == "text":
        prepared = [content_key(p, "text") for p in posts]
    elif method == "exact":
        prepared = [p.text if p.text.strip() else "" for p in posts]
    elif method == "normalized":
        prepared = norms
    elif method == "jaccard":
        prepared = [set(_tokens(text)) for text in norms]
    elif method == "tfidf":
        prepared = tfidf_vectors([p.text for p in posts])
    else:
        if encoder is None:
            raise ValueError("Semantic analysis requires an explicit local SentenceEncoder")
        prepared = encoder.encode(norms)
        if len(prepared) != len(posts):
            raise ValueError("Encoder returned the wrong number of vectors")
    event_keys = [hashlib.sha256((canonical_url(p.url) if method == "url" else norms[i]).encode()).hexdigest()
                  for i, p in enumerate(posts)]
    indexed = method in {"url", "text", "exact", "normalized"} or (
        method in {"jaccard", "tfidf"} and min_similarity > 0)
    equality = method in {"url", "text", "exact", "normalized"}
    index = defaultdict(set)
    recent = deque()
    active_counts = Counter()
    result, comparisons = [], 0
    for i, post in enumerate(posts):
        if (lo is not None and stamps[i] < lo) or (hi is not None and stamps[i] > hi):
            continue
        if not prepared[i] or (method != "url" and not norms[i]):
            continue
        keys = [prepared[i]] if equality else list(prepared[i]) if indexed else []
        while recent and stamps[i] - stamps[recent[0][0]] > window_seconds:
            old, old_keys = recent.popleft()
            author = posts[old].account_id
            active_counts[author] -= 1
            if not active_counts[author]:
                del active_counts[author]
            for key in old_keys:
                index[key].discard(old)
                if not index[key]:
                    del index[key]
        if active_counts[post.account_id] == len(recent):
            # Even a dense window has no candidates if all posts are by this author.
            candidates = ()
        elif equality:
            candidates = sorted(index.get(prepared[i], ()))
        elif indexed:
            candidates = sorted(set().union(*(index.get(k, ()) for k in keys)))
        else:
            # The deque already follows (timestamp, post ID) order.
            candidates = (j for j, _ in recent)
        for j in candidates:
            if posts[j].account_id == post.account_id:
                continue
            comparisons += 1
            if comparisons > comparison_limit:
                hint = (" A positive --min-similarity enables token indexing for this method."
                        if method in {"jaccard", "tfidf"} and min_similarity == 0 else "")
                raise ValueError(
                    f"Too many content comparisons for {method} (gap {window_seconds:g}s, floor {min_similarity:g}). "
                    f"Cross-account candidate {comparisons:,} exceeds the per-call limit of {comparison_limit:,}. "
                    "Narrow the input dates or --max-window-days, restrict --methods, "
                    "or use --skip-references for fixed reference runs." + hint)
            score = similarity_score(prepared[i], prepared[j], method)
            if score < min_similarity:
                continue
            a, b = (i, j) if post.account_id < posts[j].account_id else (j, i)
            result.append({"a": posts[a].account_id, "b": posts[b].account_id,
                           "post_a": posts[a].post_id, "post_b": posts[b].post_id,
                           "time_a": stamps[a], "time_b": stamps[b],
                           "delta_seconds": abs(stamps[a] - stamps[b]),
                           "similarity": score, "method": method,
                           "event_a": event_keys[a], "event_b": event_keys[b]})
        recent.append((i, keys))
        active_counts[post.account_id] += 1
        for key in keys:
            index[key].add(i)
    return {"evidence": result, "method": method, "minimum_similarity": min_similarity,
            "max_window_seconds": window_seconds, "comparisons": comparisons,
            "corpus_posts": len(posts), "tfidf_scope": "full supplied corpus; frozen during filtering"}


def event_rank(e):
    return (-e["similarity"], e["delta_seconds"], max(e["time_a"], e["time_b"]), e["post_a"], e["post_b"])


def distinct_matches(evidence):
    """Maximum bipartite matching of distinct content keys, using augmenting paths.

    Each normalized text may contribute at most once per account pair across the
    selected period. Witness quality breaks ties; count is maximum cardinality,
    NOT a maximum-weight or causal matching. Iterative paths avoid recursion limits.
    """
    best = {}
    for e in evidence:
        key = (e["event_a"], e["event_b"])
        if key not in best or event_rank(e) < event_rank(best[key]):
            best[key] = e
    adjacent = defaultdict(list)
    for (left, right), e in best.items():
        adjacent[left].append(right)
    for left in adjacent:
        adjacent[left].sort(key=lambda right: (event_rank(best[left, right]), right))
    left_match, right_match = {}, {}
    for root in sorted(adjacent):
        queue, seen, parents, free = deque([root]), {root}, {}, None
        while queue and free is None:
            left = queue.popleft()
            for right in adjacent[left]:
                if right in parents:
                    continue
                parents[right] = left
                if right not in right_match:
                    free = right
                    break
                other = right_match[right]
                if other not in seen:
                    seen.add(other)
                    queue.append(other)
        while free is not None:
            left = parents[free]
            previous = left_match.get(left)
            left_match[left], right_match[free] = free, left
            free = previous
    return sorted((best[left, right] for left, right in left_match.items()),
                  key=lambda e: (max(e["time_a"], e["time_b"]), e["post_a"], e["post_b"]))


def relationship_pairs(evidence, min_events=3, min_similarity=70, window_seconds=86400,
                       start=None, end=None, max_similarity=100, include_maximum=True):
    """Match distinct events after filtering post scores to the requested interval.

    Both endpoints are inclusive by default. Use include_maximum=False with
    max_similarity=100 to keep near matches and remove only perfect scores.
    """
    if not isinstance(min_events, int) or isinstance(min_events, bool) or min_events < 1:
        raise ValueError("min_events must be a positive integer")
    finite_number(min_similarity, "min_similarity", maximum=100)
    finite_number(max_similarity, "max_similarity", minimum=min_similarity, maximum=100)
    if not isinstance(include_maximum, bool):
        raise ValueError("include_maximum must be a boolean")
    finite_number(window_seconds, "window_seconds")
    lo, hi = period_bound(start), period_bound(end)
    if lo is not None and hi is not None and lo > hi:
        raise ValueError("Analysis start must not follow end")
    groups = defaultdict(list)
    for e in evidence:
        score = e["similarity"]
        if score < min_similarity or score > max_similarity or (score == max_similarity and not include_maximum):
            continue
        if e["delta_seconds"] > window_seconds:
            continue
        if lo is not None and min(e["time_a"], e["time_b"]) < lo:
            continue
        if hi is not None and max(e["time_a"], e["time_b"]) > hi:
            continue
        groups[e["a"], e["b"]].append(e)
    result = []
    for (a, b), rows in groups.items():
        events = distinct_matches(rows)
        if len(events) >= min_events:
            result.append({"a": a, "b": b, "matching_events": len(events),
                           "evidence": events, "candidate_witnesses": len(rows)})
    return sorted(result, key=lambda row: (-row["matching_events"], row["a"], row["b"]))


def sensitivity_grid(evidence, thresholds, windows, min_events=3, start=None, end=None,
                     max_similarity=100, include_maximum=True):
    return [{"similarity": threshold, "window_seconds": window,
             "relationships": len(relationship_pairs(evidence, min_events, threshold, window, start, end,
                                                     max_similarity, include_maximum))}
            for threshold in thresholds for window in windows]
