"""Evaluate two offline profiles on fixed diagnostics. External files are optional, pin-checked inputs."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import platform
import random
import re
import sys
import time
import tracemalloc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from influence_observatory.ingest import file_hash, stable_hash
from influence_observatory.narrative import analyze_narratives
from tools.prepare_target_probe import TOPICS, UPSTREAM_SHA256

VAST_SHA256 = "32931d3390c5bf71fcfbb98e517ae38a11388d4258afbb5b0d612a6211335cec"
PROTOCOLS = {"OPEN_PROTOCOL.md": "07b1f6168c4081cb3996e65e89ad43a028be9859077347297bcab602feb2e5c3",
             "OPEN_STANCE_PROTOCOL.md": "641dc8a948f86adb837130d71bd5fe6533090c1688dd6367cb51304d671d2b24"}
PROFILES = ("civic", "open-en")
PROBE = ROOT / "data/target_probe/environment.jsonl"
CHALLENGE = ROOT / "data/open_review/challenges.json"
EXPOSED_POSTS = [ROOT / "data/park_policy.jsonl", ROOT / "data/open_case/posts.jsonl"]
KNOWN_SHA256 = "5b4281563376ab0fff552b56d3693a32dc7004f77cb7649009471935fffb21a4"
MISSING = "[abstain]"


def norm(text):
    return " ".join(text.casefold().split())


def tokens(text):
    return set(re.findall(r"\w+", text.casefold()))


def overlaps(text, exposed):
    candidate = tokens(text)
    return any(len(candidate & ref) >= .8 * len(candidate | ref) for ref in exposed)


def ratio(a, b):
    return a / b if b else None


def read_csv(path, digest):
    if file_hash(path) != digest:
        raise ValueError("Unexpected file digest. Use the pinned test data from OPEN_EVALUATION.md")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def projection(texts):
    """No source metadata, target, topic or answer keys reach inference."""
    return [{"post_id": f"r{i:05d}", "text": text, "language": "en"} for i, text in enumerate(texts)]


def predictions(inputs, profile):
    start = time.perf_counter()
    run = analyze_narratives(inputs, stable_hash(inputs), profile=profile)
    elapsed = time.perf_counter() - start
    by_id = {row["post_id"]: row for row in run["records"]}
    rows = [by_id[src["post_id"]] for src in inputs]
    count = 0
    for row, src in zip(rows, inputs):
        for kind in ("stances", "claims", "frames"):
            for item in row[kind]:
                for key in ("evidence", "target_evidence"):
                    if key == "target_evidence" and profile == "civic":
                        continue
                    span = item[key]
                    field = span["field"]
                    source = src["text"] if field == "text" else src["metadata"][field]
                    if not span["text"] or source[span["start"]:span["end"]] != span["text"]:
                        raise ValueError("Broken source span")
                    count += 1
    stats = {"backend": run["backend"], "config": run["config"], "schema": run["schema_version"],
             "input_hash": stable_hash(inputs), "run_id": run["run_id"], "prediction_hash": stable_hash(rows),
             "span_checks": count, "status": run["scope"]["status_counts"],
             "truncated": run["scope"]["truncated"], "seconds_uncached_with_input_hash": round(elapsed, 6),
             "utf8_input_bytes": len(json.dumps(inputs, ensure_ascii=False).encode())}
    return rows, stats


def held_out(path, exposed):
    """Yield aligned records for scoring, preserving the original zero-based CSV data row."""
    for index, r in enumerate(read_csv(path, UPSTREAM_SHA256)):
        if r["topicText"] in TOPICS:
            continue
        text = r["claims.claimCorrectedText"]
        item = {"index": index, "text": text, "topic_id": r["topicId"], "claim_target": None}
        if overlaps(text, exposed):
            item["excluded"] = "exposed_family"
        elif r["claims.Compatible"] != "yes":
            item["excluded"] = "incompatible"
        elif not r["claims.claimTarget.text"]:
            item["excluded"] = "missing"
        else:
            try:
                start, end = [float(r["claims.claimTarget.span." + boundary]) for boundary in ("start", "end")]
                if not (start.is_integer() and end.is_integer() and 0 <= start < end <= len(text)):
                    raise ValueError
                start, end = int(start), int(end)
                if text[start:end] != r["claims.claimTarget.text"]:
                    raise ValueError
                item["claim_target"] = {"text": text[start:end], "start": start, "end": end}
            except ValueError:
                item["excluded"] = "malformed"
        yield item


def score_target(ref, stances):
    labels = {norm(item["target"]) for item in stances}
    gold = tokens(ref["text"])
    best = max((2 * len(gold & words) / max(1, len(gold) + len(words))
                for words in map(tokens, labels)), default=0)
    spans = {(s["target_evidence"]["start"], s["target_evidence"]["end"])
             for s in stances if "target_evidence" in s}
    return {"gold": 1, "targets": len(labels), "emitted": int(bool(labels)),
            "exact": int(norm(ref["text"]) in labels), "token_f1": best, "spans": len(spans),
            "span_exact": int((ref["start"], ref["end"]) in spans)}


def summarize(counter, profile):
    n, hits = counter["gold"], counter["exact"]
    return {"gold": n, "emitted": counter["emitted"], "targets": counter["targets"], "exact": hits,
            "coverage": ratio(counter["emitted"], n), "precision": ratio(hits, counter["targets"]),
            "recall": ratio(hits, n), "among_emitted": ratio(hits, counter["emitted"]),
            "mean_best_token_f1": ratio(counter["token_f1"], n),
            "spans": counter["spans"] if profile == "open-en" else None,
            "span_exact": counter["span_exact"] if profile == "open-en" else None}


def paired_interval(results):
    old, new = [results[p]["by_motion"] for p in PROFILES]
    terms = [(new[k]["exact"] - old[k]["exact"], new[k]["gold"]) for k in sorted(old)]
    rng = random.Random(319)
    values = []
    for _ in range(2000):
        sample = rng.choices(terms, k=len(terms))
        values.append(sum(h for h, _ in sample) / sum(n for _, n in sample))
    values.sort()
    return [values[49], values[1949]]


def compare_targets(data, audit, final=False):
    eligible = [r for r in data if r["claim_target"]]
    inputs = projection(r["text"] for r in eligible)
    results = {"records": len(data), "eligible": len(eligible),
               "records_by_motion": Counter(r["topic_id"] for r in data),
               "excluded": Counter(r.get("excluded", "incompatible") for r in data if not r["claim_target"]),
               "duplicate_texts_beyond_first": len(eligible) - len({norm(r["text"]) for r in eligible})}
    for profile in PROFILES:
        rows, stats = predictions(inputs, profile)
        motions = defaultdict(Counter)
        total = Counter()
        for r, row in zip(eligible, rows):
            ref = r["claim_target"]
            if r["text"][ref["start"]:ref["end"]] != ref["text"]:
                raise ValueError("Reference span mismatch")
            counts = score_target(ref, row["stances"])
            total.update(counts)
            motions[r["topic_id"]].update(counts)
            # The source is the pinned test CSV for final and bundled JSONL for diagnostic.
            key = ("test:" if final else "known:") + str(r["index"])
            entry = audit.setdefault(key, {"id": row["post_id"], "motion": r["topic_id"],
                                            "gold": [ref["start"], ref["end"]]})
            if profile == "civic":
                entry[profile] = sorted({norm(s["target"]) for s in row["stances"]})
            else:
                entry[profile] = sorted({(s["target_evidence"]["start"], s["target_evidence"]["end"], s["target"])
                                         for s in row["stances"]})
        results[profile] = {**stats, "overall": summarize(total, profile),
                            "by_motion": {k: summarize(v, profile) for k, v in sorted(motions.items())}}
    if final:
        results["recall_gain_interval_95"] = paired_interval(results)
    return results


def classification(pairs):
    confusion = defaultdict(Counter)
    predicted = Counter()
    for ref, pred in pairs:
        confusion[ref][pred] += 1
        predicted[pred] += 1
    classes = {}
    for label, counts in sorted(confusion.items()):
        tp, n = counts[label], counts.total()
        classes[label] = {"n": n, "precision": ratio(tp, predicted[label]), "recall": tp / n,
                          "f1": 2 * tp / (n + predicted[label])}
    n = len(pairs)
    answered = n - predicted[MISSING]
    correct = sum(x == y for x, y in pairs)
    return {"n": n, "answered": answered, "correct": correct, "coverage": ratio(answered, n),
            "conditional_accuracy": ratio(correct, answered), "confusion": confusion, "classes": classes,
            "macro_f1": ratio(sum(c["f1"] for c in classes.values()), len(classes))}


def challenge_inputs(examples):
    return [{"language": "en", "timestamp": "2026-05-01T10:00:00Z", "account_id": "first", **item}
            for item in examples["inputs"]]


def challenge(examples, profile):
    records, stats = predictions(challenge_inputs(examples), profile)
    rows = {r["post_id"]: r for r in records}
    stance, speaker, extra, misses = [], [], [], []
    for pid, expected in examples["expected_determinate"].items():
        available = [s for s in rows[pid]["stances"] if s["label"] not in {"unclear", "no_explicit_author_stance"}]
        for name, target, label in expected:
            role = "author" if name == "author" else "attributed"
            same = [s for s in available if norm(s["target"]) == norm(target)]
            match = next((s for s in same if (s["speaker_role"], s["speaker"]) == (role, name)), None)
            if match:
                available.remove(match)
            value = match["label"] if match else MISSING
            stance.append((label, value))
            speaker.append((role, role if match else "wrong_voice" if same else MISSING))
            if value != label:
                misses.append([pid, name, target, label, value])
        extra.extend([pid, s["speaker"], s["target"], s["label"]] for s in available)

    groups = {k: set(r["group_ids"]) for k, r in rows.items()}
    def joined(pair):
        return bool(groups[pair[0]] & groups[pair[1]])
    both = [p for p in examples["different_claim"] if rows[p[0]]["claims"] and rows[p[1]]["claims"]]
    return {**stats, "stance": classification(stance), "speaker": classification(speaker),
            "extras": extra, "misses": misses, "positive_pairs": len(examples["same_claim"]),
            "missed_equivalents": [p for p in examples["same_claim"] if not joined(p)],
            "negative_pairs": len(examples["different_claim"]), "negative_both_extracted": len(both),
            "false_merges": [p for p in both if joined(p)]}


def vast_references(source, exposed):
    skipped = Counter()
    groups = defaultdict(list)
    for row in source:
        if row["type_idx"] not in {"1", "2"}:
            skipped["synthetic_or_copied"] += 1
        elif row["label"] not in {"0", "1"}:
            skipped["non_directional"] += 1
        elif not row["post"].strip() or not row["new_topic"].strip():
            skipped["missing"] += 1
        else:
            groups[row["post"], norm(row["new_topic"])].append(row)
    topics = defaultdict(list)
    for (text, target), labels in groups.items():
        if len({l["label"] for l in labels}) > 1:
            skipped["conflict"] += len(labels)
        elif overlaps(text, exposed):
            skipped["exposed_family"] += len(labels)
        else:
            if len(labels) > 1:
                skipped["duplicate_pair"] += len(labels) - 1
            row = labels[0]
            topics[text].append((target, "support" if row["label"] == "1" else "opposition",
                                 row["arc_id"], row["seen?"]))
    return topics, skipped


def compare_stances(topics, skipped):
    inputs = projection(topics)
    eligible = sum(map(len, topics.values()))
    results = {"records": eligible + skipped.total(), "eligible": eligible, "excluded": skipped,
               "texts": len(inputs), "topics": len({r[0] for refs in topics.values() for r in refs})}
    for profile in PROFILES:
        rows, stats = predictions(inputs, profile)
        pairs, articles, strata = [], defaultdict(Counter), defaultdict(list)
        exact = extras = 0
        for row, refs in zip(rows, topics.values()):
            found = defaultdict(set)
            targets = set()
            for s in row["stances"]:
                target = norm(s["target"])
                targets.add(target)
                if s["speaker_role"] == "author":
                    found[target].add(s["label"])
            answers = {t: next(iter(labels)) for t, labels in found.items()
                       if labels in ({"support"}, {"opposition"})}
            extras += len(answers.keys() - {r[0] for r in refs})
            for target, label, article, seen in refs:
                exact += target in targets
                guess = answers.get(target, MISSING)
                pairs.append((label, guess))
                strata[seen].append((label, guess))
                articles[article]["answered" if guess != MISSING else "abstained"] += 1
        # No usernames, posts or identifiers in the saved report.
        histogram = Counter((a["answered"], a["abstained"]) for a in articles.values())
        results[profile] = {**stats, **classification(pairs), "exact_topic": exact,
                            "other_directional_targets": extras, "articles": len(articles),
                            "by_seen": {k: classification(v) for k, v in strata.items()},
                            "article_histogram": [{"answered": a, "abstained": b, "articles": n}
                                                  for (a, b), n in sorted(histogram.items())]}
    return results


def costs(examples, profile):
    source = challenge_inputs(examples)
    inputs = [{**source[i % len(source)], "post_id": f"timed:{i:04d}"} for i in range(512)]
    cache, identity = {}, stable_hash(inputs)
    results = {"n": len(inputs), "input_hash": identity,
               "utf8_input_bytes": len(json.dumps(inputs, ensure_ascii=False).encode())}
    for stage in ("cold", "warm"):
        tracemalloc.start()
        start = time.perf_counter()
        run = analyze_narratives(inputs, identity, profile=profile, cache=cache)
        elapsed = time.perf_counter() - start
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        results[stage] = {"seconds": round(elapsed, 6), "peak_traced_bytes": peak,
                          "cache": run["cache_stats"], "status": run["scope"]["status_counts"],
                          "truncated": run["scope"]["truncated"],
                          "hash": stable_hash([run["records"], run["groups"]])}
    if results["cold"]["hash"] != results["warm"]["hash"]:
        raise ValueError("Cold and warm predictions differ")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ibm", type=Path, help="Pinned IBM Claim Stance test.csv")
    parser.add_argument("--vast", type=Path, help="Pinned VAST vast_test.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/open")
    args = parser.parse_args()
    for path, digest in PROTOCOLS.items():
        if file_hash(ROOT / path) != digest:
            raise ValueError("Protocol changed. Version a new evaluation explicitly.")
    if file_hash(PROBE) != KNOWN_SHA256:
        raise ValueError("Exposed probe changed. Cannot guarantee split isolation.")
    examples = json.loads(CHALLENGE.read_text(encoding="utf-8"))
    probe = [dict(json.loads(line), index=i) for i, line in enumerate(PROBE.read_text(encoding="utf-8").splitlines())]
    posts = [json.loads(line) for path in EXPOSED_POSTS for line in path.read_text(encoding="utf-8").splitlines()]
    exposed = [tokens(r["text"]) for r in probe + posts + examples["inputs"]]
    audit = {}
    report = {
        "protocol_sha256": PROTOCOLS,
        "source_sha256": {str(path.relative_to(ROOT)): file_hash(path) for path in [
            CHALLENGE, PROBE, *EXPOSED_POSTS, Path(__file__).resolve(), ROOT / "tools/prepare_target_probe.py",
            *(ROOT / "influence_observatory" / f for f in ("narrative.py", "open_english.py", "open_analysis.py"))]},
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "overlap_reference_texts": len(exposed),
        "cost": {p: costs(examples, p) for p in PROFILES},
        "development": {p: challenge(examples, p) for p in PROFILES},
        "diagnostic": compare_targets(probe, audit),
        "held_out": None, "stance_transfer": None,
    }
    if args.ibm:
        held = list(held_out(args.ibm, exposed))
        motions = {r["topic_id"] for r in held}
        if (len(held) != 1236 or len(motions) != 28 or
                motions & {r["topic_id"] for r in probe}):
            raise ValueError("IBM motion partition changed.")
        report["held_out"] = compare_targets(held, audit, final=True)
        report["held_out"]["upstream_sha256"] = UPSTREAM_SHA256
    if args.vast:
        report["stance_transfer"] = compare_stances(*vast_references(read_csv(args.vast, VAST_SHA256), exposed))
        report["stance_transfer"]["upstream_sha256"] = VAST_SHA256
    args.output.mkdir(parents=True, exist_ok=True)
    target_path = args.output / "open_targets.jsonl"
    with target_path.open("w", encoding="utf-8", newline="\n") as stream:
        for key, value in audit.items():
            stream.write(json.dumps({"source": key, **value}, ensure_ascii=False, separators=(",", ":")) + "\n")
    report["targets_sha256"] = file_hash(target_path)
    (args.output / "open_evaluation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote results and {len(audit)} target audit rows to {args.output}")
    for key in ("held_out", "stance_transfer"):
        if report[key] is None:
            print(f"Skipped {key}, optional test file omitted.")


if __name__ == "__main__":
    main()
