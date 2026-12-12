"""Optional observation contracts, missing measurements, provenance and conflicts."""
import json
from pathlib import Path
import tempfile
import unittest

from influence_observatory.observations import import_observations


class ObservationImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.common = {"id": "r", "observed_at": "2026-05-01T12:00:00+07:00"}
        self.edge = {**self.common, "kind": "follow", "source_account_id": "A", "target_account_id": "X", "snapshot_id": "wave"}
        self.count = {**self.common, "kind": "post_metric", "post_id": "p", "metric": "likes", "definition": "public likes", "value": 0}
        self.action = {**self.common, "kind": "interaction", "actor_id": "A", "action": "like", "object_id": "p"}

    def load(self, *rows, **options):
        path = self.root / "observations.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        return import_observations([path], namespace="civic", **options)

    def test_csv_dates_and_namespaces(self):
        path = self.root / "edges.csv"
        path.write_text("id,kind,namespace,snapshot_id,source_account_id,target_account_id,observed_at\n"
                        "e1,follow,town1,wave,A,X,2026-05-01T12:00:00+07:00\n"
                        "e1,follow,town2,wave,A,Y,2026-05-01T05:00:00Z\n")
        result = import_observations([path])
        self.assertEqual(result["counts"]["eligible"], 2)
        self.assertEqual([(r["namespace"], r["source_account_id"], r["target_account_id"]) for r in result["records"]],
                         [("town1", "A", "X"), ("town2", "A", "Y")])
        self.assertEqual(result["records"][0]["observed_at"], "2026-05-01T05:00:00+00:00")
        self.assertEqual(result["records"][0]["origins"][0]["line"], 2)
        self.assertEqual(len(result["sources"][0]["sha256"]), 64)
        self.assertNotEqual(result["fingerprint"], import_observations([])["fingerprint"])

    def test_same_id_repeated_and_conflicting_variants(self):
        result = self.load(self.edge, self.edge, {**self.edge, "target_account_id": "Y"})
        self.assertEqual(result["counts"]["duplicate_rows"], 1)
        self.assertEqual(result["counts"]["eligible"], 0)
        self.assertEqual(len(result["records"][0]["origins"]), 2)
        self.assertTrue(all("conflicting_id" in r["flags"] for r in result["records"]))
        invalid = self.load(self.edge, {**self.edge, "observed_at": "missing"})
        self.assertEqual(invalid["counts"]["eligible"], 0)

    def test_same_instant_conflicts_different_definitions_and_decreases(self):
        rows = [self.count, {**self.count, "id": "conflict", "value": 2},
                {**self.count, "id": "alt", "value": 4, "definition": "archive likes"},
                {**self.count, "id": "later", "value": 1, "observed_at": "2026-05-03T00:00:00Z"},
                {**self.count, "id": "decrease", "value": 0, "observed_at": "2026-05-04T00:00:00Z"},
                {**self.count, "id": "missing", "value": None, "observed_at": "2026-05-05T00:00:00Z"}]
        result = self.load(*rows)
        self.assertEqual([r["eligible"] for r in result["records"]], [False, False, True, True, True, True])
        self.assertEqual(result["records"][0]["flags"], ["measurement_conflict"])
        self.assertEqual(result["records"][-2]["value"], 0)
        self.assertIsNone(result["records"][-1]["value"])
        self.assertFalse(any(r["kind"] == "interaction" for r in result["records"]))

    def test_snapshot_alignment_and_list_coverage(self):
        declaration = {**self.common, "kind": "list", "id": "list", "account_id": "A", "direction": "following",
                       "scope": "public accounts", "coverage": "partial", "snapshot_id": "wave"}
        result = self.load(self.edge, declaration, {**self.edge, "id": "late", "observed_at": "2026-06-01T00:00:00Z"})
        self.assertTrue(all("snapshot_time_conflict" in r["flags"] for r in result["records"]))
        result = self.load(self.edge, declaration, {**declaration, "id": "other", "coverage": "complete"})
        self.assertEqual([r["eligible"] for r in result["records"]], [True, False, False])
        empty = self.load({**declaration, "coverage": "complete"})
        self.assertEqual(empty["counts"]["by_kind"], {"list": 1})

    def test_event_identity_conflicts_unknown_time_and_later_collection(self):
        result = self.load(self.action, {**self.action, "id": "other", "actor_id": "B"})
        self.assertTrue(all(r["occurred_at"] is None for r in result["records"]))
        self.assertEqual(result["counts"]["eligible"], 2)
        result = self.load({**self.action, "event_id": "e"}, {**self.action, "id": "later", "event_id": "e",
                           "observed_at": "2026-05-12T00:00:00Z"}, {**self.action, "id": "bad", "event_id": "e", "actor_id": "B"})
        self.assertTrue(all("event_identity_conflict" in r["flags"] for r in result["records"]))

    def test_invalid_rows_and_resource_limits(self):
        rows = [{**self.count, "id": str(i), "value": n} for i, n in enumerate([-1, 2.5, True, "1e3", 2**53])]
        rows += [{**self.action, "occurred_at": "2026-06-01T00:00:00Z"}, {**self.action, "source_post_id": "p"},
                 {**self.edge, "observed_at": "2026-05-01"}, {**self.edge, "source_account_id": ["A", "B"]}]
        result = self.load(*rows)
        self.assertFalse(result["records"])
        self.assertEqual(len(result["issues"]), len(rows))
        with self.assertRaisesRegex(ValueError, "row budget"):
            self.load(self.edge, self.count, max_rows=1)
        with self.assertRaisesRegex(ValueError, "byte budget"):
            self.load(self.count, max_source_bytes=5)


if __name__ == "__main__":
    unittest.main()
