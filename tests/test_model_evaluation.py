"""Synthetic scoring and run-control checks. No weights or external posts required."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import evaluate_model as study


def source(text, *pairs, keyword="transport"):
    return {"text": text, "domain": "planning", "keyword": keyword,
            "pairs": [list(pair) for pair in pairs], "other_judged": []}


def prediction(post, *readings, error=None):
    text = post["text"]
    utterance = {"field": "text", "start": 0, "end": len(text), "text": text}
    stances = []
    for target, label, role in readings:
        start = text.index(target)
        mention = {"field": "text", "start": start, "end": start + len(target), "text": target}
        stances.append({"target": target, "speaker_role": role, "label": label,
                        "evidence": utterance, "target_evidence": mention})
    return {**post, "analysis_status": "invalid_output" if error else "analyzed" if readings else "abstained",
            "inference": {"mode": "test_double", "error": error}, "stances": stances, "claims": []}


class ModelEvaluation(unittest.TestCase):
    def test_whole_text_selection_and_exclusions(self):
        def row(text, target, label="FAVOR"):
            return {"Text": text, "Target 1": target, "Stance 1": label, "Keywords": "rail"}
        rows = [row("the only eligible record", "North Line"), row("the only eligible record", "  north line "),
                row("the only eligible record", "South", "AGAINST"), row("different text", "shared"),
                row("different text", "other"), row("exposed text", "closed"), row("neutral", "test", "NONE")]
        sample, counts = study.select(rows, ["exposed text"], {"shared"}, {"rail": "travel"}, goal=1)
        self.assertEqual(len(sample), 1)
        self.assertEqual(sample[0]["pairs"], [["North Line", "support"], ["South", "opposition"]])
        self.assertEqual(counts, {"duplicate_pair": 1, "exposed_target_family": 2,
                                  "exposed_family": 1, "non_directional": 1})
        self.assertEqual(study.inputs(sample),
                         [{"text": "the only eligible record", "post_id": "r00000", "language": "en"}])

    def test_exact_article_and_supplied_remain_distinct(self):
        sample = [source("The ferry works. The toll hurts.", ("the ferry", "support"), ("toll", "opposition")),
                  source("Buses help.", ("Buses", "support"), keyword="roads")]
        a, b = study.inputs(sample)
        ferry = ("ferry", "support", "author")
        toll = ("toll", "opposition", "author")
        bus = ("Buses", "opposition", "author")
        preds = {
            "open-en": [prediction(a), prediction(b)],
            "open-model": [prediction(a, ferry, toll), prediction(b, bus)],
            "supplied": [prediction(a, ("The ferry", "support", "author")), prediction(a, toll),
                         prediction(b, error="invalid_evidence")],
        }
        result = study.score(sample, preds)
        model = result["open-model"]
        self.assertEqual(model["joint"]["correct_coverage"], 1 / 3)
        self.assertEqual(model["joint"]["conditional_accuracy"], .5)
        self.assertEqual(model["article_diagnostic"]["joint"]["correct"], 2)
        self.assertEqual(model["outcomes"], {"partial_token_overlap": 1, "wrong_direction": 1, "correct": 1})
        self.assertEqual(result["supplied"]["coverage"], 2 / 3)
        self.assertEqual(result["supplied"]["errors"]["invalid_evidence"], 1)
        self.assertEqual(result["joint_gain"], 1 / 3)
        self.assertEqual(result["by_domain"]["planning"]["pairs"], 3)
        self.assertEqual(result["keyword_bootstrap_95"]["joint_gain"], [0, .5])
        self.assertFalse(result["practical_target_met"])
        self.assertNotIn("ferry", json.dumps(result))
        self.assertNotIn("roads", json.dumps(result))
        self.assertEqual(study.equivalent_matches({"the boat", "a boat"}, {"boat"}), {})

    def test_conflict_errors_and_quoted_readings_stay_in_denominator(self):
        sample = [source("🚂 trains", ("trains", "support")), source("trains?", ("trains", "support")),
                  source("more trains", ("trains", "support"))]
        a, b, c = study.inputs(sample)
        rows = [prediction(a, ("trains", "support", "author"), ("trains", "opposition", "author")),
                prediction(b, ("trains", "support", "attributed")), prediction(c, error="timeout")]
        scores, _ = study.discovery(sample, rows)
        self.assertEqual(scores["fields"]["target_evidence"], 3)
        self.assertEqual(scores["joint"]["confusion"]["support"], {"[abstain]": 3})
        self.assertEqual(scores["outcomes"], {"stance_abstention": 2, "timeout": 1})
        self.assertIsNone(scores["joint"]["conditional_accuracy"])
        self.assertEqual(scores["joint"]["macro_f1"], 0)
        rows[0]["stances"][0]["target_evidence"]["start"] += 1
        with self.assertRaisesRegex(ValueError, "evidence"):
            study.discovery(sample, rows)

    def test_both_discoveries_finish_before_supplied_targets(self):
        sample = [source("I support rail.", ("rail", "support"), ("services", "opposition"))]
        calls = []

        def analyze(posts, fingerprint, profile, **kwargs):
            self.assertEqual(posts, [{"text": "I support rail.", "post_id": "r00000", "language": "en"}])
            calls.append(profile)
            return {"records": [prediction(posts[0])], "scope": {"truncated": False},
                    "backend": {}, "run_id": "test", "config": {}, "schema_version": "test"}

        class FakeSession:
            def classify(self, post, target):
                calls.append(target)
                return prediction(post)

            def stats(self):
                return {"mode": "test_double"}

        with patch.object(study, "analyze_narratives", analyze), redirect_stdout(io.StringIO()):
            raw = study.infer(sample, FakeSession())
        self.assertEqual(calls, ["open-en", "open-model", "rail", "services"])
        self.assertEqual(study.score(sample, raw["rows"])["supplied"]["n"], 2)

    def test_rescore_offline_detects_mismatched_predictions_and_inputs(self):
        sample = [source("Buses help.", ("Buses", "support"))]
        sources = study.inputs(sample)
        summary = {"sample_sha256": study.stable_hash(sample),
                   "discovery_input_sha256": study.stable_hash(sources)}
        protocol = {"MODEL_PROTOCOL.md": study.file_hash(study.ROOT / "MODEL_PROTOCOL.md")}
        lock = {"sample": summary, "protocol_sha256": protocol, "source_sha256": {}}
        rows = {key: [prediction(sources[0])] for key in (*study.PROFILES, "supplied")}
        data = {"rows": rows, "run_sha256": study.stable_hash(lock),
                "measurements": {}, "model_usage": {"mode": "test_double"}}
        with TemporaryDirectory() as temp, patch.object(study, "source_hashes", return_value={}), \
                patch.object(study, "SAMPLE_SHA256", study.stable_hash(sample)), \
                patch.object(study, "infer", side_effect=AssertionError("Unexpected inference")), \
                redirect_stdout(io.StringIO()):
            root = Path(temp)
            study.save_once(root / "sample.json", summary)
            study.save_once(root / "inputs.json", sample)
            study.save_once(root / "run.json", lock)
            study.save_once(root / "predictions.json", data)
            study.study(root, None)
            study.study(root, None)
            rows["open-model"][0]["inference"]["mode"] = "modified"
            (root / "predictions.json").write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Refusing"):
                study.study(root, None)
            (root / "inputs.json").write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "inputs"):
                study.study(root, None)

    def test_no_weight_fallback_or_checkpoint_overwrite(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "Model missing"):
                study.run_model(root, [], root / "missing", {})
            self.assertEqual(list(root.iterdir()), [])
            path = root / "first.json"
            study.save_once(path, {"status": "timeout"})
            study.save_once(path, {"status": "timeout"})
            with self.assertRaisesRegex(ValueError, "Refusing"):
                study.save_once(path, {"status": "ok"})
            self.assertEqual(json.loads(path.read_bytes()), {"status": "timeout"})
