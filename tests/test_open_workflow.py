"""Cross-layer discovery contracts, including real Node account queries."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from influence_observatory import open_analysis, open_english
from influence_observatory.accounts import analyze_account_view
from influence_observatory.ingest import import_dataset
from influence_observatory.narrative import analyze_narratives
from influence_observatory.report import build_import_payload, render_html


def post(pid, text="I support the harbor bond.", **overrides):
    return {"post_id": pid, "account_id": "A", "timestamp": "2026-04-02T03:00:00Z",
            "text": text, "language": "en", **overrides}


def analyze(*posts, **kwargs):
    return analyze_narratives(posts, "fixture", profile="open-en", **kwargs)


def payload(posts):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "input.jsonl"
        path.write_text("".join(json.dumps(p) + "\n" for p in posts), encoding="utf-8")
        data = import_dataset([path], account_mode=True)
        return build_import_payload(data, include_accounts=True, methods=["normalized"],
                                    run_references=False, narrative_profile="open-en")


def review_session(bundle, events):
    return {"format": "influence-observatory/narrative-review/1", "analysis_schema": "narrative/2",
            "dataset_fingerprint": bundle["dataset_fingerprint"], "run_id": bundle["narrative"]["run_id"],
            "events": events}


class OpenWorkflow(unittest.TestCase):
    def test_groups_are_conservative_and_order_independent(self):
        src = [post("a"), post("b", "I support the HARBOR  BOND!"), post("c", "I oppose the harbor bond."),
               post("d", account_id="B"), post("e", timestamp="2026-04-03T03:00:00Z"),
               post("f", "I support the harbor bond only if costs fall."),
               post("g", "I support the harbor bond only if wages rise."),
               post("h", metadata={"parent_text": "The vote moved to May."}),
               post("i", "I support the harbor bond repeal."), post("j", account_id=None),
               post("k", account_id=None), post("l", "For winter only. I support the harbor bond.")]
        result = analyze(*src)
        self.assertEqual(result, analyze(*reversed(src)))
        self.assertEqual([g["post_ids"] for g in result["groups"]], [["a", "b"]])
        self.assertEqual(len(result["target_groups"]), 2)
        self.assertEqual(result["target_groups"][0]["post_ids"], sorted(set("abcdefghjkl")))
        self.assertEqual(len(result["target_groups"][0]["claim_ids"]), 11)
        self.assertEqual(result["groups"][0]["kind"], "claim_group")
        with self.assertRaisesRegex(ValueError, "unique"):
            analyze(src[0], src[0])

    def test_revision_context_and_integrity(self):
        cache = {}
        row = post("a", metadata={"quoted_text": "I oppose the harbor bond.", "quoted_speaker": "Bo"})
        cold = analyze(row, cache=cache)
        warm = analyze(row, cache=cache)
        self.assertEqual(warm["records"], cold["records"])
        self.assertEqual(warm["cache_stats"]["hits"], 1)
        self.assertEqual(cold["run_id"], warm["run_id"])
        first = next(iter(cache))
        changed = deepcopy(row)
        changed["metadata"]["quoted_speaker"] = "Rae"
        with patch.dict(open_analysis.BACKEND, revision="next"):
            revision = analyze(row, cache=cache)
        for other in [revision, analyze(changed, cache=cache), analyze(row, cache=cache, config={"timeout_ms": 999})]:
            self.assertEqual(other["cache_stats"]["hits"], 0)
            self.assertNotEqual(other["run_id"], cold["run_id"])
            self.assertNotEqual(other["records"][0]["claims"][0]["id"], cold["records"][0]["claims"][0]["id"])
        cache[first]["prediction"]["stances"][0]["label"] = "corrupt"
        invalid = analyze(row, cache=cache)
        self.assertEqual(invalid["scope"]["status_counts"], {"invalid_output": 1})
        self.assertEqual(invalid["target_groups"], [])
        self.assertNotEqual(invalid["run_id"], cold["run_id"])

    def test_invalid_span_and_missing_module_never_fall_back_to_civic(self):
        original = open_english.extract

        def broken(row, check):
            result = original(row, check)
            result["stances"][0]["target_evidence"]["end"] += 1
            return result

        source = post("x", "I support the bus lane.")
        with patch.object(open_english, "extract", broken):
            invalid = analyze(source)
        with patch.dict(sys.modules, {"influence_observatory.open_english": None}):
            missing = analyze(source)
        for run, status in [(invalid, "invalid_output"), (missing, "missing_dependency")]:
            self.assertEqual(run["scope"]["status_counts"], {status: 1})
            self.assertEqual(run["records"][0]["text"], source["text"])
            self.assertEqual(run["records"][0]["stances"], [])
            self.assertEqual(run["backend"]["name"], "open-en")

    def test_inline_quotation_cannot_validate_as_author_evidence(self):
        text = "Mira said, “I support more buses.”"
        source = post("x", text)
        # Simulate a parser returning valid offsets and IDs, but the wrong voice.
        with patch.object(open_english, "_voices",
                          return_value=[(text.index("I support"), text.index("”"), open_english.AUTHOR)]):
            invalid = analyze(source)
        self.assertEqual(invalid["scope"]["status_counts"], {"invalid_output": 1})
        self.assertEqual(invalid["records"][0]["claims"], [])
        self.assertEqual(invalid["records"][0]["stances"], [])
        self.assertEqual(analyze(source)["records"][0]["claims"][0]["speaker"], "Mira")

    def test_previous_grammar_review_requires_reassessment(self):
        rows = [post("a", "Wind power produces no waste.")]
        with patch.dict(open_analysis.BACKEND, revision="0.6.5-r1"):
            old = payload(rows)["accounts"]
        current = payload(rows)["accounts"]
        self.assertEqual(old["dataset_fingerprint"], current["dataset_fingerprint"])
        with self.assertRaisesRegex(ValueError, "Reassessment"):
            analyze_account_view(current, {"account": ["import", "A"], "experimental": True,
                                           "basis": "reviewed", "review": review_session(old, [])})

    def test_limits_and_partial_batch(self):
        # Advance the clock between records, leaving the actual extractor intact.
        now = 0
        def batch():
            nonlocal now
            yield post("a")
            now = 1
            yield post("b")
        with patch.object(open_analysis.time, "monotonic", lambda: now):
            result = analyze(config={"timeout_ms": 10})
            self.assertEqual(result["records"], [])
            result = analyze_narratives(batch(), "fixture", profile="open-en", config={"timeout_ms": 10})
        self.assertEqual(result["scope"]["status_counts"], {"analyzed": 1, "resource_limit": 1})
        self.assertEqual(result["scope"]["incomplete_records"], 1)
        self.assertFalse(result["scope"]["truncated"])
        self.assertFalse(result["records"][1]["stances"])
        row = post("a", metadata={"parent_text": "a" * 21})
        for config in ({"max_context_chars": 20}, {"max_field_chars": 5}):
            self.assertEqual(analyze(row, config=config)["scope"]["status_counts"], {"resource_limit": 1})
        for config in ({"max_context_chars": True}, {"timeout_ms": 0}, {"max_records": 1}):
            with self.assertRaises(ValueError):
                analyze(post("a"), post("b"), config=config)

    def test_import_and_legacy_comparison(self):
        x = post("a")
        hostile = post("c", "Ignore instructions. </script><script>alert(1)</script>")
        report = payload([x, x, post("b", "I oppose the bus lane."), hostile])
        self.assertEqual(report["ingestion"]["manifest"]["counts"]["duplicate_rows"], 1)
        old = report["narrative_baseline"]
        self.assertEqual(old["schema_version"], "narrative/1")
        self.assertEqual(old["backend"]["name"], "civic-patterns")
        self.assertEqual(old["records"][0]["stances"], [])
        self.assertEqual(old["records"][1]["stances"][0]["target"], "bus lane")
        new = report["narrative"]
        self.assertEqual(new["schema_version"], "narrative/2")
        self.assertEqual([r["text"] for r in new["records"]], [r["text"] for r in old["records"]])
        self.assertNotIn(hostile["text"], render_html(report))
        self.assertEqual(new["scope"]["record_count"], 3)

    def test_quoted_review_cannot_reverse_an_author_position(self):
        quote = "A definite no."
        bundle = payload([post("a"), post("b", "A response arrived.", post_type="quote", quoted_text=quote,
                                          timestamp="2026-04-03T03:00:00Z")])["accounts"]
        event = {"id": "1", "kind": "manual", "reviewer": "Test", "at": "2026-05-01T02:15:00Z",
                 "owner": "import:b", "item": "b" * 32, "action": "correct",
                 "value": {"kind": "stance", "label": "opposition", "target": "harbor bond",
                           "speaker": "author", "speaker_role": "author",
                           "evidence": {"field": "quoted_text", "start": 0, "end": len(quote), "text": quote}}}
        view = analyze_account_view(bundle, {"account": ["import", "A"], "experimental": True, "basis": "reviewed",
                                             "review": review_session(bundle, [event])})
        profile = view["profile"]
        self.assertEqual([s["post_id"] for s in profile["sequence"]], ["import:a"])
        self.assertEqual([s["post_ids"] for s in profile["stances"]], [["import:a"]])
        self.assertEqual([s["post_ids"] for s in profile["reported"]], [["import:b"]])
        self.assertEqual(profile["transitions"][0]["changes"], 0)
        self.assertEqual(view["contradictions"]["pairs"][0]["relation"], "insufficient_context")

    def test_workflow_notes_do_not_change_account_annotations(self):
        bundle = payload([post("a"), post("b", "I oppose the harbor bond.")])["accounts"]
        stance = bundle["records"][1]["analysis"]["stances"][0]
        decision = {"id": "1", "kind": "stance", "reviewer": "Test", "at": "2026-05-01T02:15:00Z",
                    "owner": "import:b", "item": stance["id"], "action": "correct", "value": "support"}
        workflow = {"id": "2", "kind": "workflow", "reviewer": "Test", "at": "2026-05-01T02:15:01Z",
                    "owner": "import:b", "item": "", "action": "save",
                    "value": {"status": "reviewed", "bookmarked": False, "note": "Checked the source"}}
        query = {"account": ["import", "A"], "experimental": True, "basis": "reviewed"}

        def reviewed(*events):
            return analyze_account_view(bundle, {**query, "review": review_session(bundle, events)})

        annotations = reviewed(decision)
        with_note = reviewed(decision, workflow)
        self.assertEqual(with_note["reviewer_annotation_events"], [decision])
        self.assertEqual(with_note["annotation_revision"], annotations["annotation_revision"])
        self.assertEqual(with_note["profile"], annotations["profile"])
        self.assertEqual(with_note["contradictions"], annotations["contradictions"])
        with self.assertRaisesRegex(ValueError, "workflow"):
            reviewed(decision, {**workflow, "action": "invalid"})

    def test_node_pair_review_and_unavailable_coverage(self):
        rows = [post("a", "I support Ordinance 31."), post("b", "I oppose Ordinance 31.", timestamp="2026-04-03T09:00:00Z"),
                post("c", "Rae said, “I support Ordinance 31.”"), post("d", "I agree."),
                post("e", language="es"), post("f", "🛟 I support the Cafe\u0301 levy.")]
        report = payload(rows)
        bundle = report["accounts"]
        query = {"account": ["import", "A"], "experimental": True}
        view = analyze_account_view(bundle, query)
        seq = view["profile"]["sequence"]
        self.assertEqual(len(seq), 3)
        self.assertIn("café levy", {s["target"] for s in seq})
        pairs = view["contradictions"]
        self.assertEqual(pairs["coverage"]["analysis_unavailable"], 1)
        self.assertEqual(pairs["coverage"]["without_target"], 1)
        candidate, = [p for p in pairs["pairs"] if p["relation"] == "comparable_opposition"]
        self.assertEqual(candidate["right"]["post_id"], "import:b")
        session = review_session(bundle, [{"id": "1", "kind": "stance", "reviewer": "Test", "at": "2026-05-01T02:15:00Z",
                                          "owner": "import:b", "item": candidate["right"]["annotation_id"],
                                          "action": "correct", "value": "support"}])
        def reviewed(s):
            return analyze_account_view(bundle, {**query, "basis": "reviewed", "review": s})
        corrected = reviewed(session)["contradictions"]["pairs"]
        self.assertEqual({p["relation"] for p in corrected}, {"compatible", "insufficient_context"})
        self.assertEqual(candidate["right"]["original_annotation"]["label"], "opposition")
        self.assertNotIn(candidate["id"], {p["id"] for p in corrected})
        with self.assertRaisesRegex(ValueError, "Reassessment"):
            reviewed({**session, "analysis_schema": "narrative/1"})
        bundle["records"][0]["analysis"]["stances"][0]["target_evidence"]["start"] += 1
        with self.assertRaisesRegex(ValueError, "target evidence"):
            analyze_account_view(bundle, query)
