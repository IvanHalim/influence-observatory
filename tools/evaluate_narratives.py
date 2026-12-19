"""Reproduce v0.5 diagnostics on the bundled public and fictional inputs, offline."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import platform
import sys
import time
import tracemalloc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from influence_observatory.ingest import file_hash, import_dataset, stable_hash
from influence_observatory.narrative import STANCE_LABELS, analyze_narratives
from influence_observatory.priority import build_queue
from influence_observatory.report import build_import_payload

# Development fixture expectations, written from the fictional scenario specification.
# These judgments are never supplied to the analyzer.
FIXTURE_STANCES = {
    "p01": [("author", "park closure", "support")],
    "p02": [("Mira", "park closure", "support"), ("author", "park closure", "opposition")],
    "p03": [("Mira", "park closure", "support"), ("Jules", "park closure", "opposition"),
            ("author", "park closure", "no_explicit_author_stance")],
    "p04": [("author", "park closure", "no_explicit_author_stance")],
    "p05": [("author", "park closure", "unclear")],
    "p06": [("author", "park closure", "support")],
    "p07": [],
    "p08": [("author", "park closure", "mixed_conditional")],
    "p09": [("author", "park closure", "explicit_neutrality")],
    "p10": [("author", "park closure", "opposition"), ("author", "bus lane", "support")],
    "p11": [("author", "park closure", "support")],
    "p12": [("author", "park closure", "support")],
}
HABITAT = {"p01", "p06", "p11", "p12"}
CONTEXT_SENSITIVE = {"p02", "p03", "p05", "p07", "p08", "p10"}


def short_id(pid):
    return pid.rsplit(":", 1)[-1]


def at_budget(order, budget):
    inspected = [short_id(pid) for pid in order[:budget]]
    families = {"habitat" if pid in HABITAT else pid for pid in inspected}
    return {"posts": inspected, "scenario_families": len(families),
            "context_sensitive": len(CONTEXT_SENSITIVE.intersection(inspected))}


def queue_task(run):
    default = build_queue(run, seed=17)
    orders = dict(default["orders"])
    weights = {**default["weights"], "ambiguity": 4}
    orders["priority_ambiguity4"] = build_queue(run, weights=weights, seed=17)["orders"]["priority"]
    return {"weights": default["weights"], "sensitivity_weights": weights, "seed": 17,
            "scenario_families_in_dataset": 9, "context_sensitive_in_dataset": len(CONTEXT_SENSITIVE),
            "at_budget": {k: {str(b): at_budget(order, b) for b in (3, 6)} for k, order in orders.items()}}


def fictional(run):
    confusion = defaultdict(Counter)
    misses = []
    extra = []
    matched = 0
    source_count = 0
    spans = 0
    for row in run["records"]:
        pid = short_id(row["post_id"])
        expected = {(s, t): label for s, t, label in FIXTURE_STANCES[pid]}
        observed = defaultdict(list)
        for a in row["stances"]:
            observed[a["speaker"], a["target"]].append(a["label"])
        for key, label in expected.items():
            values = observed.pop(key, [])
            prediction = values.pop(0) if values else "[missing]"
            source_count += 1
            confusion[label][prediction] += 1
            if label == prediction:
                matched += 1
            else:
                misses.append([pid, *key, label, prediction])
            extra.extend([pid, *key, x] for x in values)
        for key, labels in observed.items():
            extra.extend([pid, *key, x] for x in labels)
        for field in ("claims", "stances", "frames"):
            for annotation in row[field]:
                evidence = annotation["evidence"]
                source = row["text"] if evidence["field"] == "text" else row["context"][evidence["field"]]
                assert source[evidence["start"]:evidence["end"]] == evidence["text"]
                spans += 1

    retained = sum(count for pred in confusion.values() for label, count in pred.items()
                   if label not in {"[missing]", "unclear"})
    correct_retained = sum(confusion[label][label] for label in STANCE_LABELS if label != "unclear")
    class_scores = {}
    for label in STANCE_LABELS:
        tp = confusion[label][label]
        actual = sum(confusion[label].values())
        predicted = sum(c[label] for c in confusion.values()) + sum(row[-1] == label for row in extra)
        class_scores[label] = {"intended": actual, "predicted": predicted,
                               "precision": tp / predicted if predicted else None,
                               "recall": tp / actual if actual else None,
                               "f1": 2 * tp / (predicted + actual) if predicted + actual else None}
    group_members = [{short_id(pid) for pid in g["post_ids"]} for g in run["groups"]]
    habitat_group_ids = {g["id"] for g in run["groups"]
                         if any(short_id(p) in HABITAT for p in g["post_ids"])}
    opposed_claims = [a for r in run["records"] if short_id(r["post_id"]) == "p02"
                      for a in r["claims"] if a["speaker_role"] == "author" and a["stance"] == "opposition"]
    pair_checks = {
        "paraphrase_p01_p06_joined": any({"p01", "p06"} <= s for s in group_members),
        "condition_p08_kept_separate": not any("p08" in s and s & HABITAT for s in group_members),
        "p02_author_opposition_outside_habitat_group": bool(opposed_claims) and all(
            a.get("group_id") not in habitat_group_ids for a in opposed_claims),
    }
    return {"scope": "visible development fixture, intended readings only", "records": len(run["records"]),
            "intended_speaker_targets": source_count, "exact_stance_speaker_target_matches": matched,
            "verified_evidence_locations": spans, "stance_confusion": dict(confusion),
            "per_class": class_scores, "macro_f1": sum(s["f1"] for s in class_scores.values()) / len(class_scores),
            "retained_speaker_targets": retained, "retained_fraction": retained / source_count,
            "retained_correct_fraction": correct_retained / retained if retained else None,
            "retained_definition": "Expected speaker-target pairs with a located stance other than unclear",
            "missing_or_wrong": misses, "unexpected_occurrences": extra, "grouping_checks": pair_checks,
            "bare_share_emitted_direction": any(a["label"] in {"support", "opposition"} for r in run["records"]
                                                 if short_id(r["post_id"]) == "p07" for a in r["stances"]),
            "status_counts": run["scope"]["status_counts"]}


def target_probe():
    path = ROOT / "data/target_probe/environment.jsonl"
    digest = file_hash(path)
    if digest != "5b4281563376ab0fff552b56d3693a32dc7004f77cb7649009471935fffb21a4":
        raise ValueError("External probe differs from the frozen revision")
    rows = [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines()]
    # Construct deliberately sparse records. No hypothetical accounts, times, or gold context.
    inputs = [{"post_id": r["claim_id"], "text": r["text"], "language": "en"} for r in rows]
    result = analyze_narratives(inputs, stable_hash(inputs))
    predictions = {r["post_id"]: r for r in result["records"]}
    slices = defaultdict(Counter)
    def canonical(text):
        return " ".join(text.casefold().split())
    for r in rows:
        stats = slices[r["topic"]]
        stats["rows"] += 1
        ref = r["claim_target"]
        if not ref:
            stats["no_gold_span"] += 1
            continue
        assert r["text"][ref["start"]:ref["end"]] == ref["text"]
        targets = {canonical(a["target"]) for a in predictions[r["claim_id"]]["stances"]}
        stats["gold_targets"] += 1
        stats["emitted"] += bool(targets)
        stats["exact"] += canonical(ref["text"]) in targets
    totals = Counter()
    for stats in slices.values():
        totals.update(stats)
    return {"source": "data/target_probe/SOURCE.md", "sha256": digest, "summary": totals,
            "by_topic": dict(slices), "emission_coverage": totals["emitted"] / totals["gold_targets"],
            "exact_recovery": totals["exact"] / totals["gold_targets"],
            "accuracy_among_emitted": totals["exact"] / totals["emitted"] if totals["emitted"] else None,
            "analysis_status": result["scope"]["status_counts"]}


def frame_examples():
    # Constructed component-level checks; the codebook and these wordings are public.
    examples = [
        ("cost", "The park closure would cost the city money.", {"problem"}, "author"),
        ("cause", "The park closure is necessary because the nesting area is shrinking.", {"cause"}, "author"),
        ("judgment", "The parking fee is unfair.", {"evaluation"}, "author"),
        ("quoted_response", "Rae said, “I support the bus lane because riders need a reliable trip.”",
         {"cause", "remedy"}, "Rae"),
    ]
    source = [{"post_id": name, "text": text, "language": "en"} for name, text, _, _ in examples]
    run = analyze_narratives(source, stable_hash(source))
    records = {r["post_id"]: r for r in run["records"]}
    results = []
    for name, text, expected, speaker in examples:
        frames = records[name]["frames"]
        observed = {(f["label"], f["speaker"]) for f in frames}
        intended = {(f, speaker) for f in expected}
        results.append({"id": name, "intended": sorted(intended), "observed": sorted(observed),
                        "missing": sorted(intended-observed), "extra": sorted(observed-intended)})
    return results


def real_case():
    folder = ROOT / "data/real_world"
    case = import_dataset(sorted(folder.glob("*.jsonl")), preset="zenodo", namespace="honduras",
                          source_card=json.loads((folder / "SOURCE.json").read_text(encoding="utf-8")))
    run = analyze_narratives(case.records, case.manifest["dataset_fingerprint"])
    return {"dataset_fingerprint": case.manifest["dataset_fingerprint"], "source_counts": case.manifest["counts"],
            "source_languages": case.manifest["languages"], "status_counts": run["scope"]["status_counts"],
            "group_count": len(run["groups"]), "gold_labels": None}


def costs(source):
    measurements = []
    for n in (32, 128, 512):
        # New synthetic IDs represent repeated records from a deliberately small vocabulary.
        records = [{**source[i % len(source)], "post_id": f"bench:{i:04d}"} for i in range(n)]
        fingerprint = stable_hash(records)
        cache = {}
        row = {"records": n}
        cold = None
        for label in ("cold", "warm"):
            tracemalloc.start()
            start = time.perf_counter()
            run = analyze_narratives(records, fingerprint, cache=cache)
            queue = build_queue(run)
            elapsed = time.perf_counter() - start
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            row[label] = {"seconds": round(elapsed, 5), "peak_traced_bytes": peak, "cache": run["cache_stats"]}
            checksum = stable_hash([run["records"], run["groups"], queue])
            if cold is None:
                cold = checksum
            elif checksum != cold:
                raise AssertionError("Warm and cold results differ")
        measurements.append(row)
    return measurements


def main():
    path = ROOT / "data/park_policy.jsonl"
    data = import_dataset([path], namespace="park")
    run = build_import_payload(data, run_references=False, methods=["normalized"])["narrative"]
    report = {"protocol": "docs/NARRATIVE_EVALUATION.md", "fixture_sha256": file_hash(path),
              "backend": run["backend"], "codebook": run["codebook_version"],
              "environment": {"python": sys.version.split()[0], "platform": platform.platform()},
              "fictional_functional": fictional(run), "fictional_frame_examples": frame_examples(),
              "synthetic_review_task": queue_task(run),
              "external_target_probe": target_probe(), "unlabeled_honduras_case": real_case(),
              "synthetic_cost": costs(data.records)}
    dest = ROOT / "benchmarks/narrative_evaluation.json"
    dest.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {dest.name} from {len(data.records)} fictional posts and the two documented external sources.")


if __name__ == "__main__":
    main()
