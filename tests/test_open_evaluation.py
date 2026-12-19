"""Protocol invariants and arithmetic. No network or private test CSV required."""
import json
import tempfile
import unittest
from pathlib import Path

from tools import evaluate_open as evaluation


class TestOpenEvaluation(unittest.TestCase):
    def test_frozen_protocol_and_diagnostic(self):
        for path, digest in evaluation.PROTOCOLS.items():
            self.assertEqual(evaluation.file_hash(evaluation.ROOT / path), digest)
        self.assertEqual(evaluation.file_hash(evaluation.PROBE), evaluation.KNOWN_SHA256)
        with tempfile.TemporaryDirectory() as directory:
            bogus = Path(directory) / "test.csv"
            bogus.write_text("new,header\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                list(evaluation.held_out(bogus, []))

    def test_reference_changes_do_not_change_actual_inference(self):
        # A direct, real invocation for each backend. Gold is allowed only in scoring.
        text = "I support the bus lane."
        results = []
        for gold in ("bus lane", "lane"):
            start = text.index(gold)
            data = [{"text": text, "index": 7, "topic_id": gold,
                     "claim_target": {"start": start, "end": start + len(gold), "text": gold}}]
            results.append(evaluation.compare_targets(data, {}))
        self.assertEqual(evaluation.projection([text]), [{"post_id": "r00000", "text": text, "language": "en"}])
        for profile in evaluation.PROFILES:
            a, b = [r[profile] for r in results]
            self.assertEqual(a["prediction_hash"], b["prediction_hash"])
            self.assertEqual(a["input_hash"], b["input_hash"])
            self.assertEqual((a["overall"]["exact"], b["overall"]["exact"]), (1, 0))
            self.assertGreater(a["span_checks"], 0)

    def test_abstention_and_partial_matching(self):
        ref = {"text": "Flood Barriers", "start": 0, "end": 14}
        missing = evaluation.summarize(evaluation.score_target(ref, []), "civic")
        self.assertIsNone(missing["among_emitted"])
        self.assertIsNone(missing["precision"])
        self.assertIsNone(missing["span_exact"])
        self.assertEqual(missing["recall"], 0)
        predictions = [{"target": x} for x in ["flood", "flood   barriers", "Flood BARRIERS"]]
        score = evaluation.summarize(evaluation.score_target(ref, predictions), "civic")
        self.assertEqual(score["precision"], .5)
        self.assertEqual(score["recall"], 1)
        reduced = evaluation.score_target(ref, predictions[:1])
        self.assertAlmostEqual(reduced["token_f1"], 2 / 3)

    def test_distinct_annotation_types_and_overlaps(self):
        def row(**kwargs):
            return {"post": "I support a rail project.", "type_idx": "1", "new_topic": "Rail Project",
                    "label": "1", "arc_id": "7", "seen?": "0", **kwargs}
        cases = [row(), row(new_topic="rail  project"), row(type_idx="3"), row(type_idx="4"),
                 row(type_idx="2", label="2"), row(post="two"), row(post="two", label="0"),
                 row(post="Planning decisions affect local economies!")]
        exposed = [evaluation.tokens("Planning decisions affect local economies today.")]
        refs, excluded = evaluation.vast_references(cases, exposed)
        self.assertEqual(dict(refs), {"I support a rail project.": [("rail project", "support", "7", "0")]})
        self.assertEqual(excluded, {"synthetic_or_copied": 2, "non_directional": 1,
                                    "conflict": 2, "duplicate_pair": 1, "exposed_family": 1})

    def test_macro_includes_abstentions_and_absent_predictions(self):
        scores = evaluation.classification([("x", "x"), ("x", evaluation.MISSING), ("y", "x")])
        self.assertEqual(scores["conditional_accuracy"], .5)
        self.assertEqual(scores["macro_f1"], .25)
        self.assertIsNone(scores["classes"]["y"]["precision"])
        self.assertEqual(scores["classes"]["y"]["recall"], 0)
        self.assertEqual(scores["coverage"], 2 / 3)

    def test_only_unambiguous_author_direction_counts(self):
        source = [{"post": text, "type_idx": "1", "new_topic": "bus lane",
                   "label": "1", "arc_id": "1", "seen?": "0"}
                  for text in ("I support the bus lane.", "Ria says, “I support the bus lane.”",
                               "I support the bus lane. I oppose the bus lane.", "I support it.")]
        result = evaluation.compare_stances(*evaluation.vast_references(source, []))
        for profile in evaluation.PROFILES:
            self.assertEqual(result[profile]["correct"], 1)
            self.assertEqual(result[profile]["coverage"], .25)
            self.assertEqual(result[profile]["exact_topic"], 3)

    def test_bootstrap_resamples_whole_motions(self):
        def result(hits):
            return {"by_motion": {k: {"exact": h, "gold": n} for k, h, n in hits}}
        comparison = {"civic": result([("x", 0, 15), ("y", 0, 85)]),
                      "open-en": result([("x", 15, 15), ("y", 0, 85)])}
        self.assertEqual(evaluation.paired_interval(comparison), [0, 1])

    def test_challenges_are_separate_from_blind_posts(self):
        examples = json.loads(evaluation.CHALLENGE.read_text(encoding="utf-8"))
        posts = evaluation.challenge_inputs(examples)
        self.assertEqual(set(examples["expected_determinate"]), {r["post_id"] for r in posts})
        original = {r["text"] for r in posts}
        for line in evaluation.CHALLENGE.with_name("blind.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            self.assertFalse({"stances", "predictions", "claim_target", "label", "gold", "expected"} & row.keys())
            self.assertNotIn(row["text"], original)

    def test_release_audit_and_denominators(self):
        directory = evaluation.ROOT / "benchmarks"
        report = json.loads((directory / "open_evaluation.json").read_text(encoding="utf-8"))
        self.assertEqual(report["protocol_sha256"], evaluation.PROTOCOLS)
        audit = directory / "open_targets.jsonl"
        self.assertEqual(evaluation.file_hash(audit), report["targets_sha256"])
        entries = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len({e["source"] for e in entries}), len(entries))
        self.assertEqual(report["held_out"]["upstream_sha256"], evaluation.UPSTREAM_SHA256)
        self.assertEqual(report["stance_transfer"]["upstream_sha256"], evaluation.VAST_SHA256)
        known = set(report["diagnostic"]["records_by_motion"])
        final = set(report["held_out"]["records_by_motion"])
        self.assertEqual((len(known), len(final), known & final), (2, 28, set()))
        for name in ("diagnostic", "held_out", "stance_transfer"):
            section = report[name]
            self.assertEqual(section["records"], section["eligible"] + sum(section["excluded"].values()))
            self.assertEqual(section["open-en"]["input_hash"], section["civic"]["input_hash"])
            if name == "stance_transfer":
                self.assertEqual(section["open-en"]["n"], section["eligible"])
                continue
            prefix = "known:" if name == "diagnostic" else "test:"
            rows = [e for e in entries if e["source"].startswith(prefix)]
            self.assertEqual(len(rows), section["eligible"])
            self.assertEqual(sum(any(t[:2] == e["gold"] for t in e["open-en"]) for e in rows),
                             section["open-en"]["overall"]["span_exact"])
