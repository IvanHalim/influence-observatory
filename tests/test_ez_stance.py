"""Exercise the supplementary diagnostic without distributing the source archive."""
import json
from pathlib import Path
import tempfile
import unittest

from tools import evaluate_ez_stance as ez
from tools.package_release import HISTORICAL


def example(text, target="bus lane", label="FAVOR"):
    return {"Text": text, "Target 1": target, "Stance 1": label}


class TestSocialDiagnostic(unittest.TestCase):
    def test_bundled_aggregates_match_protocol_and_inputs(self):
        result = json.loads((ez.ROOT / "benchmarks/ez_stance.json").read_bytes())
        self.assertEqual(result["protocol_sha256"], ez.PROTOCOL)
        self.assertEqual(result["external_sha256"], {
            "archive": ez.ARCHIVE_SHA256, ez.MEMBER: ez.MEMBER_SHA256,
            "ibm": ez.base.UPSTREAM_SHA256, "vast": ez.base.VAST_SHA256})
        # The old hashes attest the previous checkout. Do not substitute new
        # grammar files for the code that produced the original scores.
        for name, digest in {**ez.PROTOCOL, **HISTORICAL}.items():
            self.assertEqual(ez.base.file_hash(ez.ROOT / name), digest)
        revised = {"influence_observatory/" + name + ".py" for name in
                   ("narrative", "open_analysis", "open_english")}
        for name, digest in result["source_sha256"].items():
            if name not in revised:
                self.assertEqual(ez.base.file_hash(ez.ROOT / name), digest)
        self.assertEqual(result["records"], 2663)
        self.assertEqual(result["records"], result["eligible"] + sum(result["excluded"].values()))
        self.assertEqual(result["eligible"], sum(result["labels"].values()))
        self.assertEqual(result["open-en"]["input_hash"], result["civic"]["input_hash"])
        for key in ez.base.PROFILES:
            profile = result[key]
            self.assertFalse(profile["truncated"])
            self.assertEqual(sum(profile["status"].values()), result["texts"])
            joint = profile["directional"]
            self.assertEqual(joint["n"], result["eligible"] - result["labels"]["NONE"])
            self.assertLessEqual(joint["answered"], joint["exact_topics"])
            self.assertLessEqual(joint["exact_topics"], profile["exact_topics"])

    def test_reject_unpinned_files(self):
        with tempfile.TemporaryDirectory() as directory:
            wrong = Path(directory) / "wrong.zip"
            wrong.write_bytes(b"not the original")
            with self.assertRaisesRegex(ValueError, "archive"):
                ez.test_rows(wrong)
            with self.assertRaisesRegex(ValueError, "digest"):
                list(ez.previous_texts(wrong, wrong))
        with self.assertRaisesRegex(ValueError, "label"):
            ez.references([example("x", label="unexpected")], [])

    def test_conflict_overlap_and_repeated_pairs(self):
        rows = [example("a"), example("a", " BUS   lane "), example("a", "extension", "NONE"),
                example("b"), example("b", label="NONE"), example(" "),
                example("A B C D E"), example("A B C D F"), example("A B C")]
        refs, excluded = ez.references(rows, ["a b c d"])
        self.assertEqual(dict(refs), {"a": {"bus lane": "support", "extension": None},
                                      "A B C": {"bus lane": "support"}})
        self.assertEqual(excluded, {"conflict": 2, "exposed_family": 2, "missing": 1, "duplicate_pair": 1})

    def test_repeated_target_voices_and_directional_denominators(self):
        refs, _ = ez.references([example("a"), example("a", "fee", "NONE"), example("b"),
                                 example("c", label="AGAINST"), example("d", label="AGAINST")], [])

        def stance(target="bus lane", label="support", role="author"):
            return {"target": target, "speaker_role": role, "label": label}

        rows = [{"stances": [stance(), stance(" BUS  lane"), stance("fee"), stance("other")]},
                {"stances": [stance(role="attributed")]},
                {"stances": [stance(), stance(label="opposition")]}, {"stances": [stance()]}]
        result = ez.score(rows, refs)
        self.assertEqual((result["exact_topics"], result["emitted_targets"]), (5, 6))
        self.assertEqual(result["matches_per_emission"], 5 / 6)
        self.assertEqual((result["directional_on_none"], result["directional_on_unjudged"]), (1, 1))
        joint = result["directional"]
        self.assertEqual((joint["n"], joint["answered"], joint["correct"]), (4, 2, 1))
        self.assertEqual(joint["macro_f1"], .25)
        self.assertEqual(joint["confusion"]["opposition"], {"[abstain]": 1, "support": 1})
        empty = ez.score([{"stances": []}] * len(refs), refs)
        self.assertIsNone(empty["matches_per_emission"])
        self.assertIsNone(empty["directional"]["conditional_accuracy"])

    def test_gold_does_not_enter_real_inference_or_aggregate_output(self):
        text = "I support the bus lane."
        for profile in ez.base.PROFILES:
            scores = []
            for target in ("bus lane", "unrelated"):
                refs, _ = ez.references([example(text, target)], [])
                predictions, stats = ez.base.predictions(ez.base.projection(refs), profile)
                scores.append((stats["prediction_hash"], ez.score(predictions, refs)))
            self.assertEqual(scores[0][0], scores[1][0])
            self.assertEqual([s["directional"]["correct"] for _, s in scores], [1, 0])
            self.assertNotIn(text, json.dumps(scores))
            self.assertNotIn("unrelated", json.dumps(scores))
