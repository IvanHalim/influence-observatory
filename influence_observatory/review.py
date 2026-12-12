"""Deterministic review groups; ranking is workload ordering, never an intent score."""

from collections import defaultdict
from .content import normalize_text
from .ingest import stable_hash


def review_groups(records):
    buckets = defaultdict(list)
    for r in records:
        # Empty text must not merge unrelated link-only records.
        normalized = normalize_text(r["text"])
        key = ("text", normalized) if normalized else ("post", r["post_id"])
        buckets[key].append(r)
    groups = []
    for key, members in buckets.items():
        members.sort(key=lambda r: (r["timestamp"] or "9999", r["post_id"]))
        accounts = sorted({r["account_id"] for r in members if r["account_id"]})
        times = sorted(r["timestamp"] for r in members if r["timestamp"])
        groups.append({"id": stable_hash(key), "post_ids": [r["post_id"] for r in members],
                       "representative": members[0]["text"], "post_count": len(members),
                       "account_count": len(accounts), "first": times[0] if times else None,
                       "last": times[-1] if times else None,
                       "review_only": sum(not r["analysis_eligible"] for r in members),
                       "reason": f"{len(members)} posts with the same normalized text across {len(accounts)} known accounts"})
    return sorted(groups, key=lambda g: (-g["account_count"], -g["post_count"], g["id"]))


def attach_import(payload, result):
    payload["ingestion"] = result.as_dict()
    payload["review"] = {"groups": review_groups(result.records),
                         "grouping": "NFKC, case and whitespace normalization only; not semantic or narrative clusters.",
                         "ranking": "Known account count, then post count, then stable group ID; not a suspicion score."}
    return payload
