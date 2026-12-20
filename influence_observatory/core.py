"""Transparent baselines. Standard library only; no services or model downloads."""

from collections import defaultdict, deque
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import csv
import math
import random
import re
import unicodedata


@dataclass(frozen=True)
class Post:
    post_id: str
    account_id: str
    timestamp: datetime
    text: str
    url: str = ""


def canonical_url(value):
    """Remove fragments and common tracking keys; preserve content-bearing keys."""
    value = value.strip()
    if not value:
        return ""
    parts = urlsplit(value)
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        raise ValueError("URLs must be absolute http:// or https:// links.")
    if parts.username is not None or parts.password is not None:
        raise ValueError("URLs containing credentials are not accepted.")
    host = parts.hostname.lower()
    if ":" in host:
        host = f"[{host}]"
    port = parts.port  # Also validates malformed ports.
    scheme = parts.scheme.lower()
    if port is not None and (scheme, port) not in {("http", 80), ("https", 443)}:
        host += f":{port}"
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}]
    return urlunsplit((scheme, host, parts.path or "/", urlencode(sorted(query)), ""))


def parse_timestamp(value):
    """Require an explicit offset: silently guessing a timezone changes findings."""
    try:
        stamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except (ValueError, AttributeError) as exc:
        raise ValueError("Timestamp must be ISO 8601, e.g. 2026-01-01T12:00:00Z.") from exc
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("Timestamp must include Z or an explicit UTC offset.")
    return stamp.astimezone(timezone.utc)


def load_posts(path, max_rows=10000):
    """Read CSV, collapse identical duplicate IDs, reject conflicting duplicate IDs."""
    posts = {}
    duplicate_rows = 0
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"post_id", "account_id", "timestamp", "text", "url"}
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not required.issubset(fields):
            raise ValueError("CSV needs unique headers: post_id, account_id, timestamp, text, url.")
        for line, row in enumerate(reader, start=2):
            if line > max_rows + 1:
                raise ValueError(f"This teaching version accepts at most {max_rows:,} CSV rows.")
            try:
                if None in row or any(row.get(k) is None for k in required):
                    raise ValueError("Row has too many or too few columns.")
                post_id, account_id = row["post_id"].strip(), row["account_id"].strip()
                if not post_id or not account_id:
                    raise ValueError("Post and account IDs must be nonempty.")
                if max(len(post_id), len(account_id)) > 200:
                    raise ValueError("IDs must be at most 200 characters.")
                text, url = row["text"].strip(), row["url"].strip()
                if len(text) > 20000 or len(url) > 4000:
                    raise ValueError("Text or URL exceeds this teaching version's size limit.")
                canonical_url(url)
                if not text and not url:
                    raise ValueError("A post needs text or a URL.")
                post = Post(post_id, account_id, parse_timestamp(row["timestamp"]), text, url)
                if post_id in posts:
                    if posts[post_id] != post:
                        raise ValueError(f"Conflicting rows for post ID {post_id!r}.")
                    duplicate_rows += 1
                posts[post_id] = post
            except (ValueError, TypeError) as exc:
                raise ValueError(f"CSV line {line}: {exc}") from exc
    if not posts:
        raise ValueError("CSV has no posts.")
    result = sorted(posts.values(), key=lambda p: (p.timestamp, p.post_id))
    return result, {"unique_posts": len(result), "identical_duplicates_removed": duplicate_rows}


def save_posts(posts, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["post_id", "account_id", "timestamp", "text", "url"])
        for p in posts:
            writer.writerow([p.post_id, p.account_id, p.timestamp.isoformat(), p.text, p.url])


def content_key(post, signal="url"):
    """One signal at a time: do not count a link and its caption as two events."""
    if signal == "url":
        return canonical_url(post.url)
    if signal == "text":
        text = unicodedata.normalize("NFKC", post.text).casefold()
        text = re.sub(r"\s+", " ", text).strip()
        return text if len(text) >= 20 and len(text.split()) >= 3 else ""
    raise ValueError("signal must be 'url' or 'text'")


def shared_evidence(posts, window_seconds=60, signal="url", comparison_limit=2000000):
    """Return one closest witness per unordered account pair and distinct object.

    The window is inclusive. Repeating one URL 100 times still contributes one
    object to a pair's score. Each witness retains both source post IDs.
    The comparison limit counts cross-account candidates per collector call.
    """
    if not math.isfinite(window_seconds) or window_seconds < 0:
        raise ValueError("window_seconds must be finite and nonnegative")
    if signal not in {"url", "text"}:
        raise ValueError("signal must be 'url' or 'text'")
    if not isinstance(comparison_limit, int) or isinstance(comparison_limit, bool) or comparison_limit < 0:
        raise ValueError("comparison_limit must be a nonnegative integer")
    by_object = defaultdict(list)
    for post in posts:
        key = content_key(post, signal)
        if key:
            by_object[key].append(post)
    witnesses = {}
    comparisons = 0
    for key, group in sorted(by_object.items()):
        recent = deque()
        for post in sorted(group, key=lambda p: (p.timestamp, p.post_id)):
            while recent and (post.timestamp - recent[0].timestamp).total_seconds() > window_seconds:
                recent.popleft()
            for earlier in recent:
                if post.account_id == earlier.account_id:
                    continue
                comparisons += 1
                if comparisons > comparison_limit:
                    raise ValueError(
                        f"Too many within-window comparisons for shared {signal} (gap {window_seconds:g}s). "
                        f"Cross-account candidate {comparisons:,} exceeds the per-call limit of {comparison_limit:,}. "
                        "Narrow the input dates or the sharing window. For reports, --skip-references "
                        "omits these fixed-window checks.")
                left, right = sorted((post, earlier), key=lambda p: p.account_id)
                delta = abs((left.timestamp - right.timestamp).total_seconds())
                identity = (left.account_id, right.account_id, key)
                evidence = {"a": left.account_id, "b": right.account_id, "object": key,
                            "post_a": left.post_id, "post_b": right.post_id,
                            "delta_seconds": delta, "signal": signal}
                old = witnesses.get(identity)
                rank = (delta, left.post_id, right.post_id)
                if old is None or rank < (old["delta_seconds"], old["post_a"], old["post_b"]):
                    witnesses[identity] = evidence
            recent.append(post)
    return sorted(witnesses.values(), key=lambda e: (e["a"], e["b"], e["object"]))


def score_pairs(evidence, min_objects=3, window_seconds=None):
    if not isinstance(min_objects, int) or isinstance(min_objects, bool) or min_objects < 1:
        raise ValueError("min_objects must be a positive integer")
    if window_seconds is not None and (not math.isfinite(window_seconds) or window_seconds < 0):
        raise ValueError("window_seconds must be finite and nonnegative")
    groups = defaultdict(dict)
    for item in evidence:
        if window_seconds is None or item["delta_seconds"] <= window_seconds:
            groups[(item["a"], item["b"])][item["object"]] = item
    rows = []
    for (a, b), objects in groups.items():
        if len(objects) >= min_objects:
            rows.append({"a": a, "b": b, "shared_objects": len(objects),
                         "evidence": sorted(objects.values(), key=lambda e: e["object"])})
    return sorted(rows, key=lambda row: (-row["shared_objects"], row["a"], row["b"]))


def connected_components(edges):
    """Connected components are a visual grouping, not inferred organizations."""
    adjacency = defaultdict(set)
    for row in edges:
        adjacency[row["a"]].add(row["b"])
        adjacency[row["b"]].add(row["a"])
    remaining = set(adjacency)
    components = []
    while remaining:
        todo, found = [min(remaining)], set()
        while todo:
            node = todo.pop()
            if node in found:
                continue
            found.add(node)
            todo.extend(adjacency[node] - found)
        remaining -= found
        components.append(sorted(found))
    return sorted(components, key=lambda c: (-len(c), c))


def hour_bucket(post):
    return int(post.timestamp.timestamp()) // 3600


def shuffle_authors(posts, seed):
    """Shuffle account labels within UTC hours, retaining each hour's counts."""
    rng = random.Random(seed)
    groups = defaultdict(list)
    for index, post in enumerate(posts):
        groups[hour_bucket(post)].append(index)
    shuffled = list(posts)
    for indices in groups.values():
        authors = [posts[i].account_id for i in indices]
        rng.shuffle(authors)
        for index, author in zip(indices, authors):
            shuffled[index] = replace(posts[index], account_id=author)
    return shuffled


def null_comparison(posts, window_seconds=60, min_objects=3, signal="url", repeats=31, seed=100,
                    *, comparison_limit=2000000):
    """A descriptive randomization comparison, not a probability of manipulation."""
    if repeats < 1:
        raise ValueError("repeats must be positive")
    observed = len(score_pairs(shared_evidence(posts, window_seconds, signal,
                                              comparison_limit=comparison_limit), min_objects))
    counts = []
    for index in range(repeats):
        shuffled = shuffle_authors(posts, seed + index)
        counts.append(len(score_pairs(shared_evidence(shuffled, window_seconds, signal,
                                                     comparison_limit=comparison_limit), min_objects)))
    return {"observed_edges": observed, "shuffled_edge_counts": counts,
            "shuffled_mean": sum(counts) / len(counts), "repeats": repeats,
            "seed": seed, "window_seconds": window_seconds, "min_objects": min_objects,
            "signal": signal, "method": "Account labels shuffled within UTC-hour buckets"}


def evaluate_pairs(edges, truth):
    """Synthetic-only ground truth lives outside the detector's input table."""
    expected = {tuple(sorted(pair)) for pair in truth["coordinated_pairs"]}
    predicted = {(edge["a"], edge["b"]) for edge in edges}
    tp = len(expected & predicted)
    fp = len(predicted - expected)
    fn = len(expected - predicted)
    return {"true_positive_pairs": tp, "false_positive_pairs": fp, "false_negative_pairs": fn,
            "precision": tp / len(predicted) if predicted else None,
            "recall": tp / len(expected) if expected else None}
