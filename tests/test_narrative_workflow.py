"""Cross-layer checks for import, fixed-scope ranking and legacy compatibility."""
import json
from pathlib import Path
import tempfile
import unittest

from influence_observatory.ingest import import_dataset
from influence_observatory.narrative import analyze_narratives
from influence_observatory.priority import build_queue
from influence_observatory.report import build_import_payload, render_html


ROOT = Path(__file__).resolve().parents[1]


class ReviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def ingest(self, rows, **kwargs):
        path = Path(self.temp.name) / "source.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return import_dataset([path], **kwargs)

    def test_fixed_scope_queue_diversity_and_reproducibility(self):
        def row(pid, text, when="2026-01-01T10:00:00Z"):
            return dict(post_id=pid, account_id=pid, timestamp=when, language="en", text=text)
        records = [
            row("a", "I support the bus lane to improve the daily commute."),
            row("b", "I support the bus lane to improve the morning commute."),
            row("c", "I support the bus lane to improve the daily commute!"),
            row("d", "I am undecided about the parking fee.", ""),
            row("e", "I oppose the park closure."),
            {**row("f", "Un mensaje sobre el parque."), "language": "es"},
        ]
        result = self.ingest(records)
        run = analyze_narratives(result.records, result.manifest["dataset_fingerprint"])
        before = build_queue(run, seed=3)
        run["records"].reverse()
        self.assertEqual(before, build_queue(run, seed=3))
        families = {r["post_id"]: r["family_id"] for r in before["items"]}
        self.assertEqual(families["import:a"], families["import:b"])
        self.assertEqual(families["import:a"], families["import:c"])
        first_round = [families[k] for k in before["orders"]["priority"][:len(set(families.values()))]]
        self.assertEqual(len(set(first_round)), len(first_round))
        self.assertNotIn("import:d", before["orders"]["chronological"])
        self.assertIn("import:d", before["orders"]["coverage"])
        self.assertEqual(before["chronological_missing"], 1)
        self.assertEqual(next(r["score"] for r in before["items"] if r["post_id"] == "import:f"), 0)
        self.assertEqual(set(before["orders"]["random"]), set(families))
        self.assertNotEqual(before["orders"]["random"], build_queue(run, seed=4)["orders"]["random"])
        only_coverage = build_queue(run, weights=dict(ambiguity=0, attribution=0, coverage=5))
        self.assertEqual(only_coverage["orders"]["priority"], before["orders"]["coverage"])
        self.assertEqual(before["items"], build_queue(run)["items"])
        for weights in ({}, dict(ambiguity=0, attribution=0, coverage=0),
                        dict(ambiguity=-1, attribution=2, coverage=1), dict(ambiguity=True, attribution=2, coverage=1)):
            with self.assertRaises(ValueError):
                build_queue(run, weights=weights)

    def test_import_context_mapping_reference_and_unavailable_parent(self):
        rows = [{"id": "1", "body": "I support the park closure.", "author": "A"},
                {"id": "2", "body": "I oppose the park closure.", "parent": "1",
                 "quote": "I support the park closure.", "who": "Mira", "permalink": "https://example.org/2"},
                {"id": "3", "body": "Where is it?", "parent": "absent"}]
        result = self.ingest([{**r, "language": "en"} for r in rows], namespace="town", mapping={
            "post_id": "id", "account_id": "author", "text": "body", "reply_to": "parent",
            "quoted_text": "quote", "quoted_speaker": "who", "source_url": "permalink"})
        payload = build_import_payload(result)
        rec = {r["post_id"]: r for r in payload["narrative"]["records"]}
        self.assertEqual(rec["town:2"]["metadata"]["linked_context"]["reply_to"]["post_id"], "town:1")
        self.assertEqual(rec["town:2"]["context"]["quoted_text"], rows[1]["quote"])
        self.assertEqual(rec["town:2"]["source_url"], "https://example.org/2")
        self.assertNotIn("linked_context", rec["town:3"]["metadata"])
        self.assertEqual(payload["narrative"]["queue"]["orders"]["chronological"], [])
        self.assertEqual(result.records[1]["raw"]["parent"], "1")
        self.assertNotIn("linked_context", result.records[1]["metadata"])

    def test_unchanged_relationship_results_and_safe_report(self):
        result = import_dataset([ROOT / "data/park_policy.jsonl"])
        options = dict(run_references=False, methods=["normalized", "jaccard"])
        base = build_import_payload(result, include_narrative=False, **options)
        live = build_import_payload(result, **options)
        self.assertEqual({k: v for k, v in live.items() if k != "narrative"}, base)
        self.assertNotIn("function startNarrativeDesk", render_html(base))
        hostile = '</script><script>window.executed=true</script>'
        result = self.ingest([{"post_id": "x", "language": "en", "text": hostile}])
        full = render_html(build_import_payload(result))
        self.assertNotIn(hostile, full)
        self.assertNotIn("__OBSERVATORY_", full)
        self.assertIn("startNarrativeDesk(data);", full)

    def test_conflicts_and_unresolved_dates_cannot_supply_context_or_groups(self):
        rows = [
            {"post_id":"a","text":"I support the park closure."},
            {"post_id":"a","text":"I oppose the park closure."},
            {"post_id":"b","text":"I endorse the park closure.","timestamp":"2025-01-01T00:00:00Z","quote_of":"a"},
            {"post_id":"c","text":"I support the park closure."},
        ]
        result = self.ingest([{**r, "language":"en"} for r in rows], start="2025-01-01T00:00:00Z")
        run = build_import_payload(result)["narrative"]
        rec = {r["post_id"]: r for r in run["records"]}
        self.assertEqual(rec["import:a"]["analysis_status"], "conflicting_id")
        self.assertEqual(rec["import:c"]["analysis_status"], "outside_date_scope")
        self.assertNotIn("linked_context", rec["import:b"]["metadata"])
        self.assertFalse(run["groups"])
        self.assertEqual(run["queue"]["orders"]["chronological"], ["import:b"])

    def test_shared_post_types_do_not_inherit_the_original_author_position(self):
        packet = {"language":"en", "text":"I support the bus lane."}
        result = self.ingest([{**packet, "post_id":"x", "post_type":" SHARED "},
                              {**packet, "post_id":"y", "post_type":"original", "repost_of":"x"}])
        records = build_import_payload(result)["narrative"]["records"]
        self.assertEqual([r["post_type"] for r in records], ["repost", "repost"])
        for r in records:
            self.assertFalse(any(a["speaker_role"] == "author" and a["label"] == "support" for a in r["stances"]))
        self.assertIn("conflicting_post_type", records[1]["quality_flags"])
        self.assertEqual(result.records[1]["raw"]["post_type"], "original")

    def test_empty_scope_produces_usable_empty_views(self):
        result = self.ingest([])
        run = build_import_payload(result)["narrative"]
        self.assertEqual(run["scope"]["record_count"], 0)
        self.assertTrue(all(not ids for ids in run["queue"]["orders"].values()))


if __name__ == "__main__":
    unittest.main()
