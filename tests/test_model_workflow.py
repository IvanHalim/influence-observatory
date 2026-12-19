"""Model report contracts with an explicit transport double and real Node projections."""
import json
from pathlib import Path
import tempfile
import unittest

from influence_observatory.accounts import analyze_account_view
from influence_observatory.ingest import import_dataset
from influence_observatory.local_model import ModelSession
from influence_observatory.report import build_import_payload, render_html


def report(*examples):
    posts = [{"post_id": str(i), "account_id": "A", "language": "en",
              "timestamp": f"2026-04-0{i}T07:00:00Z", **source}
             for i, (source, _) in enumerate(examples, 1)]
    readings = iter(answer for _, answer in examples)
    with ModelSession(None, transport=lambda request: next(readings)) as session, tempfile.TemporaryDirectory() as folder:
        input_file = Path(folder) / "posts.jsonl"
        input_file.write_text("".join(json.dumps(p) + "\n" for p in posts), encoding="utf-8")
        data = import_dataset([input_file], account_mode=True)
        return build_import_payload(data, include_accounts=True, methods=["normalized"], run_references=False,
                                    narrative_profile="open-model", model_session=session)


def view(bundle, **options):
    return analyze_account_view(bundle, {"account": ["import", "A"], "experimental": True, **options})


class ModelReviewTests(unittest.TestCase):
    def test_original_and_contextual_target_evidence(self):
        payload = report(
            ({"text": "Rent control is a disaster for housing supply."},
             [["rent control", "opposition", "evaluative", "author", "text"]]),
            ({"text": "I agree with that.", "parent_text": "We need a four-day week."},
             [["four-day week", "support", "contextual", "author", "text"]]),
        )
        model, grammar = payload["narrative"], payload["narrative_baseline"]
        self.assertEqual(model["backend"]["name"], "open-model")
        self.assertEqual(model["inference"]["mode"], "test_double")
        self.assertEqual(grammar["backend"]["name"], "open-en")
        self.assertEqual(grammar["dataset_fingerprint"], model["dataset_fingerprint"])
        self.assertEqual(grammar["records"][0]["stances"][0]["label"], "no_explicit_author_stance")
        bundle = payload["accounts"]
        first, second = view(bundle)["profile"]["sequence"]
        self.assertEqual((first["basis"], first["target_evidence"]["text"]), ("evaluative", "Rent control"))
        self.assertEqual((second["basis"], second["target"]), ("contextual", "four-day week"))
        self.assertIsNone(second["target_evidence"])
        model_stance = bundle["records"][0]["analysis"]["stances"][0]
        model_stance["target_evidence"] = None
        with self.assertRaisesRegex(ValueError, "target evidence"):
            view(bundle)

    def test_quoted_correction_workflow_and_stale_review(self):
        bundle = report(
            ({"text": "I support the sales tax."}, [["sales tax", "support", "explicit", "author", "text"]]),
            ({"text": "Worth reading.", "quoted_text": "I support the sales tax.", "quoted_speaker": "Jo"},
             [["sales tax", "support", "explicit", "Jo", "quoted_text"]]),
        )["accounts"]
        first, quote = [r["analysis"]["stances"][0] for r in bundle["records"]]
        event = {"id": "1", "at": "2026-06-01T11:20:00Z", "reviewer": "Fixture", "kind": "stance",
                 "owner": "import:2", "item": quote["id"], "action": "correct", "value": "opposition"}
        speaker = {**event, "id": "2", "kind": "speaker", "value": {"speaker": "author", "speaker_role": "author"}}
        target = {**event, "id": "3", "kind": "target", "owner": "import:1", "item": first["id"],
                  "value": "city sales tax"}
        note = {**event, "id": "4", "kind": "workflow", "item": "", "action": "save",
                "value": {"note": "Check this passage", "status": "reviewed", "bookmarked": True}}
        session = {"format": "influence-observatory/narrative-review/1", "analysis_schema": "narrative/2",
                   "dataset_fingerprint": bundle["dataset_fingerprint"], "run_id": bundle["narrative"]["run_id"],
                   "events": [event, speaker]}
        reviewed = view(bundle, basis="reviewed", review=session)
        self.assertEqual(reviewed["profile"]["transitions"][0]["changes"], 0)
        self.assertEqual(reviewed["profile"]["reported"][0]["post_ids"], ["import:2"])
        self.assertEqual(reviewed["contradictions"]["pairs"][0]["relation"], "insufficient_context")
        self.assertEqual(reviewed, view(bundle, basis="reviewed", review={**session, "events": [event, speaker, note]}))
        corrected = view(bundle, basis="reviewed", review={**session, "events": [target]})
        stance, = corrected["profile"]["sequence"]
        self.assertEqual((stance["target"], stance["basis"]), ("city sales tax", "reviewer"))
        self.assertEqual(stance["original_target_evidence"], first["target_evidence"])
        self.assertEqual(first["target"], "sales tax")
        with self.assertRaisesRegex(ValueError, "Reassessment"):
            view(bundle, basis="reviewed", review={**session, "run_id": "other-model"})

    def test_shared_target_does_not_identify_a_motion(self):
        payload = report(*[
            ({"text": "I support new clause 1.", "parent_text": bill},
             [["new clause 1", "support", "explicit", "author", "text"]])
            for bill in ("Aviation Bill", "Railways Bill")])
        self.assertFalse(payload["narrative"]["groups"])
        pair, = view(payload["accounts"])["contradictions"]["pairs"]
        self.assertEqual(pair["relation"], "insufficient_context")

    def test_model_target_is_inert_in_html(self):
        target = "tax </script><script>window.injected=1</script>"
        payload = report(({"text": "I oppose " + target}, [[target, "opposition", "explicit", "author", "text"]]))
        self.assertEqual(payload["narrative"]["records"][0]["stances"][0]["target"], target)
        self.assertNotIn(target, render_html(payload))
