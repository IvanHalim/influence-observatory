"""Deterministic post review orderings for one fixed narrative analysis run."""

from collections import Counter, defaultdict
import math
import re

from .content import normalize_text
from .ingest import stable_hash
from .review import review_groups


DEFAULT_WEIGHTS = {"ambiguity": 2, "attribution": 1, "coverage": 1}
DEFINITIONS = {
    "ambiguity": "1 for an unclear stance or abstention with a recognized target or share/reply context, 0.5 for other partial analysis, otherwise 0.",
    "attribution": "1 for multiple speakers or unattributed quoted speech, 0.5 for a quoted, reported, shared or reply context, otherwise 0.",
    "coverage": "Largest inverse square root of the number of content families sharing a predicted target, label and speaker role. Zero without such an annotation.",
}


def _content_families(records):
    """Anchor buckets used only to spread the review budget across wording."""
    exact, substitutions, result = {}, {}, {}
    for record in records:
        pid = record["post_id"]
        tokens = tuple(re.findall(r"\w+", normalize_text(record["text"])))
        # Preserve known differences in interpretation. Family membership is
        # purely a scheduling device and never combines evidence or reviews.
        readings = tuple(sorted({(s["target_id"], s["label"], s["speaker_role"])
                                 for s in record["stances"]}))
        key = (readings, tokens)
        if not tokens:
            result[pid] = pid
            continue
        if key in exact:
            result[pid] = exact[key]
            continue
        # Match at most one token substitution against an existing anchor.
        # Index only anchors to prevent transitive chains of substitutions.
        signatures = []
        if 6 <= len(tokens) <= 48:
            signatures = [(readings, i, tokens[:i] + tokens[i + 1:]) for i in range(len(tokens))]
        candidates = [substitutions[sig] for sig in signatures if sig in substitutions]
        family = min(candidates, default=pid)
        exact[key] = result[pid] = family
        if not candidates:
            for sig in signatures:
                substitutions.setdefault(sig, family)
    return result


def _interleave(items, scores):
    counts = Counter()
    rows = []
    for item in sorted(items, key=lambda r: (-scores[r["post_id"]], r["post_id"])):
        pid, family = item["post_id"], item["family_id"]
        rows.append((counts[family], -scores[pid], pid))
        counts[family] += 1
    return [pid for _, _, pid in sorted(rows)]


def build_queue(run, *, weights=None, seed=17):
    """Rank the supplied predictions. Browser filters project these orders."""
    weights = dict(DEFAULT_WEIGHTS if weights is None else weights)
    if set(weights) != set(DEFAULT_WEIGHTS) or any(
            type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 100
            for v in weights.values()) or not sum(weights.values()):
        raise ValueError("Supply all three review weights in [0, 100] with a positive sum")
    if type(seed) is not int:
        raise ValueError("The review seed must be an integer")
    records = sorted(run["records"], key=lambda r: r["post_id"])
    families = _content_families(records)
    tags, observed = {}, defaultdict(set)
    for r in records:
        pid = r["post_id"]
        tags[pid] = {(key, a["target_id"], a["label"], a["speaker_role"])
                     for key in ("stances", "frames") for a in r[key]
                     if a["target_id"] and a["label"] != "unclear"}
        for tag in tags[pid]:
            observed[tag].add(families[pid])

    items = []
    for r in records:
        pid = r["post_id"]
        status = r["analysis_status"]
        speakers = {(s["speaker"], s["speaker_role"]) for s in r["stances"] + r["frames"] + r["claims"]}
        unclear = any(s["label"] == "unclear" for s in r["stances"])
        unresolved_context = status == "abstained" and (r["topics"] or r["post_type"] in {"reply", "repost", "quote"})
        ambiguity = 1 if unclear or unresolved_context else 0.5 if status == "partial" else 0
        attribution = 0
        if len(speakers) > 1 or any(role == "unattributed" for _, role in speakers):
            attribution = 1
        elif r["post_type"] in {"repost", "quote", "reply"} or any(role == "attributed" for _, role in speakers):
            attribution = 0.5
        if status in {"unsupported_language", "conflicting_id", "outside_date_scope"}:
            ambiguity = attribution = 0
        frequency = min((len(observed[tag]) for tag in tags[pid]), default=0)
        coverage = 1 / math.sqrt(frequency) if frequency else 0
        components = {"ambiguity": ambiguity, "attribution": attribution, "coverage": coverage}
        score = sum(weights[k] * components[k] for k in DEFAULT_WEIGHTS) / sum(weights.values())
        reasons = [f"Analysis status {status}." + (" A stance is unclear." if unclear else "")]
        if attribution:
            reasons.append(f"{len(speakers)} speaker/role combinations in the extracted evidence; post type {r['post_type']}.")
        if frequency:
            reasons.append(f"The least repeated target/label/role occurs in {frequency} content family or families.")
        items.append({"post_id": pid, "family_id": families[pid], "components": components,
                      "score": score, "explanation": reasons})

    # Reuse the v0.4 baseline, including its normalized-text group tie-break.
    baseline = review_groups([{**r, "analysis_eligible": r.get("analysis_eligible", False)} for r in records])
    known_times = sorted((r["timestamp"], r["post_id"]) for r in records if r["timestamp"])
    orders = {"priority": _interleave(items, {r["post_id"]: r["score"] for r in items}),
              "coverage": _interleave(items, {r["post_id"]: r["components"]["coverage"] for r in items}),
              "chronological": [pid for _, pid in known_times],
              "random": sorted(families, key=lambda pid: (stable_hash([seed, pid]), pid)),
              "legacy": [pid for group in baseline for pid in group["post_ids"]]}
    return {"unit": "One retained post", "weights": weights, "definitions": DEFINITIONS.copy(), "seed": seed,
            "normalization": "Weighted mean of component values from 0 to 1.",
            "scope": "Fixed prediction snapshot. Filters project the existing order.",
            "diversity": "One post per wording family per round in priority and coverage order; score then post ID within a round.",
            "chronological_missing": len(records) - len(known_times), "items": items, "orders": orders}
