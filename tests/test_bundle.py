"""Bundle validation, source fidelity and the legacy producer bridge."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import json
import unittest

from influence_observatory.accounts import account_bundle, analyze_account_view
from influence_observatory.bundle import BRIDGE, SCHEMA, capabilities, load_bundle
from influence_observatory.ingest import file_hash, import_dataset
from influence_observatory.report import build_import_payload, render_html
from tools.build_community_fixture import build

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "data/community_demo"
POST = dict(platform_namespace="town", post_id="1", account_id="A", timestamp="2026-05-01T00:00:00Z",
            text="I support the park closure.")


class DatasetContractTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "manifest.json"

    def write(self, posts, observations=None, **scope):
        files = {}
        for key, rows in (("posts", posts), ("observations", observations)):
            if rows is None:
                continue
            path = self.root / (key + ".jsonl")
            path.write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows), encoding="utf-8")
            files[key] = dict(path=path.name, bytes=path.stat().st_size, sha256=file_hash(path))
        doc = dict(schema_version=SCHEMA, dataset_id="teaching", files=files)
        doc.update(scope)
        self.path.write_text(json.dumps(doc), encoding="utf-8")
        return doc

    def test_fixture_is_reproducible_and_oracle_is_separate(self):
        build(self.root)
        for name in ["manifest.json", "posts.jsonl", "observations.jsonl"]:
            self.assertEqual((DEMO / name).read_bytes(), (self.root / "data/community_demo" / name).read_bytes())
            self.assertNotIn("synchronized", (DEMO / name).read_text())
        oracle = "tests/fixtures/community_expected.json"
        self.assertEqual((ROOT / oracle).read_bytes(), (self.root / oracle).read_bytes())

    def test_rich_consumer_retains_sources_and_distinguishes_time_roles(self):
        result, obs = load_bundle(DEMO / "manifest.json")
        c = capabilities(result, obs)
        self.assertEqual(c["completeness"], "partial")
        self.assertEqual(len(c["gaps"]), 1)
        self.assertEqual([c["counts"][k] for k in ("retained", "eligible", "accounts", "undated",
                                                  "multi_link", "observations")], [88, 87, 9, 1, 1, 4])
        self.assertEqual(obs["counts"]["duplicate_rows"], 1)
        self.assertEqual(result.manifest["counts"]["duplicate_rows"], 1)
        self.assertEqual([o["line"] for o in result.records[0]["origins"]], [1, 89])
        by_id = {r["post_id"]: r for r in result.records}
        park, radio, notice = [by_id[k] for k in ["town:park-1", "radio:park-1", "town:notice"]]
        self.assertEqual(park["display_name"], radio["display_name"])
        self.assertNotEqual(park["account_id"], radio["account_id"])
        self.assertEqual(park["links"], park["raw"]["links"])
        self.assertEqual(park["url"], min(park["links"]))
        self.assertEqual(len({park["timestamp"], notice["timestamp"], notice["observed_at"],
                              notice["collected_at"], notice["relations"][0]["action_at"]}), 5)
        self.assertEqual(obs["records"][0]["value"], 9)
        self.assertEqual([r["action"] for r in obs["records"] if r["kind"] == "interaction"], ["like"])
        self.assertEqual(obs["records"][-1]["occurred_at"], "2026-05-18T02:00:00+00:00")
        quote = by_id["town:park-4"]
        self.assertEqual(quote["metadata"]["quoted_speaker"], "Resident A")
        self.assertNotIn("action_at", quote["relations"][0])
        self.assertNotIn("actor_id", quote["relations"][0])

    def test_absent_optional_evidence_qualifies_capabilities(self):
        self.write([POST])
        r, obs = load_bundle(self.path)
        c = capabilities(r, obs)
        self.assertEqual(c["completeness"], "unknown")
        self.assertEqual(c["redistribution"], "unknown")
        self.assertEqual(c["counts"]["missing_language"], 1)
        views = {v["name"]: v["status"] for v in c["views"]}
        self.assertEqual(views["Claim review"], "limited")
        for key in ("Explicit relations", "Follow snapshots", "Engagement", "Contextual reference"):
            self.assertEqual(views[key], "unavailable")
        ordinary = import_dataset([self.root / "posts.jsonl"])
        self.assertEqual(capabilities(ordinary)["counts"]["eligible"], 1)

    def test_account_actions_never_borrow_bundle_publication_time_or_guess_an_actor(self):
        repost = dict(type="repost", platform_namespace="town", post_id="1")
        base = dict(POST, account_id="B", timestamp="2026-05-01T00:02:00Z", observed_at="2026-05-01T00:10:00Z")
        explicit = dict(repost, actor_id="B", action_at="2026-05-01T00:01:32Z")
        self.write([POST, dict(base, post_id="2", relations=[explicit]),
                    dict(base, post_id="3", relations=[dict(repost, actor_id="B")]),
                    dict(base, post_id="4", relations=[repost]),
                    dict(base, post_id="5", relations=[dict(explicit, platform_namespace="radio")]),
                    dict(base, post_id="6", post_type="repost")])
        result, obs = load_bundle(self.path)
        query = {"account": ["town", "B"]}
        summary = analyze_account_view(account_bundle(result, observations=obs), query)["engagement"]["performed"]
        self.assertEqual((summary["known_time_count"], summary["unknown_time_count"]), (1, 1))
        first, second = summary["actions"]
        self.assertEqual(first["occurred_at"], "2026-05-01T00:01:32.000000Z")
        self.assertEqual(first["target_author_id"], "A")
        self.assertEqual(second["post_ids"], ["town:3"])
        self.assertIsNone(second["occurred_at"])
        self.assertEqual(second["observation_times"], ["2026-05-01T00:10:00.000000Z"])

    def test_selection_is_inclusive_and_bound_to_source_scope(self):
        self.write([POST, dict(POST, post_id="2", timestamp=None), dict(POST, post_id="3", language="fr")])
        r, _ = load_bundle(self.path, start=POST["timestamp"], end=POST["timestamp"])
        self.assertEqual(len(r.posts), 2)
        self.assertIn("time_filter_unresolved", r.records[1]["quality_flags"])
        selected, _ = load_bundle(self.path, languages=["FR"])
        self.assertEqual([p.post_id for p in selected.posts], ["town:3"])
        self.write([POST], query="Other coverage")
        other, _ = load_bundle(self.path)
        self.assertEqual(len({x.manifest["dataset_fingerprint"] for x in [r, selected, other]}), 3)
        with self.assertRaisesRegex(ValueError, "Scan limit"):
            load_bundle(DEMO / "manifest.json", max_scan_rows=10)
        with self.assertRaisesRegex(ValueError, "Selected-record"):
            load_bundle(DEMO / "manifest.json", max_records=5)

    def test_malformed_and_conflicting_rows_do_not_become_events(self):
        self.write(["{", dict(POST, platform_namespace=None), POST, dict(POST, text="other"),
                    dict(POST, post_id="2", timestamp="2026-05-01T00:00:00"), dict(POST, post_id="3", account_id=None),
                    dict(POST, post_id="4", observed_at="bad", links=["file:///private"],
                         relations=[{}, dict(type="reply", platform_namespace="town", post_id="3", action_at="12:00")])],
                   [dict(kind="post_metric", id="a", observed_at=POST["timestamp"], metric="likes", post_id="1",
                         definition="Visible likes", value=3)])
        r, obs = load_bundle(self.path)
        self.assertEqual([p.post_id for p in r.posts], ["town:4"])
        self.assertEqual(r.manifest["issue_counts"]["malformed_record"], 2)
        self.assertEqual(len(obs["issues"]), 1)
        self.assertEqual(r.records[0]["origins"][0]["line"], 3)
        self.assertIn("conflicting_id", r.records[0]["quality_flags"])
        self.assertEqual(set(r.records[-1]["quality_flags"]),
                         {"invalid_observed_at", "invalid_links", "invalid_relation", "invalid_action_at"})
        self.assertNotIn("action_at", r.records[-1]["relations"][0])

    def test_later_tombstone_removes_content_and_related_observations(self):
        self.write([POST, dict(platform_namespace="town", post_id="1", status="deleted"),
                    dict(POST, post_id="2", status="suppressed"), dict(POST, post_id="3", status="excluded")],
                   [dict(namespace="town", post_id="1", kind="post_metric", definition="private field")])
        r, obs = load_bundle(self.path)
        self.assertFalse(r.records)
        self.assertNotIn(POST["text"], json.dumps(r.as_dict()))
        self.assertNotIn("private field", json.dumps(obs))
        self.assertEqual(r.manifest["counts"]["excluded_rows"], 4)
        self.assertEqual(obs["counts"]["excluded_rows"], 1)

    def test_source_text_is_inert(self):
        attack = "</script><script>alert(42)</script>"
        self.write([dict(POST, text=attack)])
        r, _ = load_bundle(self.path)
        self.assertEqual(r.records[0]["text"], attack)
        self.assertNotIn(attack, render_html(build_import_payload(r, run_references=False)))

    def test_manifest_and_integrity_fail_closed(self):
        for bad in [dict(schema_version="observatory-dataset/99"), dict(completeness="all"),
                    dict(period={"start": "2026-01-01"}), dict(gaps=[{"start": "yesterday"}])]:
            self.write([POST], **bad)
            with self.assertRaises(ValueError):
                load_bundle(self.path)
        for key, value in [("bytes", 0), ("sha256", "0" * 64)]:
            doc = self.write([POST])
            doc["files"]["posts"][key] = value
            self.path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "mismatch"):
                load_bundle(self.path)

    def test_no_remote_absolute_or_escaping_paths(self):
        for path in ["../other.jsonl", str(self.root / "posts.jsonl"), "file:///tmp/post.jsonl",
                     "https://example.invalid/posts.jsonl", "folder\\..\\posts.jsonl", "./posts.jsonl"]:
            doc = self.write([POST])
            doc["files"]["posts"]["path"] = path
            self.path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "path"):
                load_bundle(self.path)
        doc = self.write([POST])
        try:
            (self.root / "link.jsonl").symlink_to(self.root / "posts.jsonl")
        except OSError:
            self.skipTest("Symbolic links unavailable")
        doc["files"]["posts"]["path"] = "link.jsonl"
        self.path.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "Symbolic links"):
            load_bundle(self.path)

    def test_sidecar_preserves_namespace_and_skips_without_assuming_coverage(self):
        path = self.root / "export_manifest.json"
        doc = dict(rows=2, skipped={"missing_author": 1}, posts_with_multiple_links=1)
        path.write_text(json.dumps(doc))
        with (self.root / "observatory_posts.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["post_id", "account_id", "timestamp", "text", "url"])
            for ns in ("reddit", "bluesky"):
                writer.writerow([ns + ":x:y", ns + ":z", POST["timestamp"], "a\nb", "https://example.org"])
        r, obs = load_bundle(path)
        c = capabilities(r, obs)
        self.assertEqual(c["format"], BRIDGE)
        self.assertEqual(c["completeness"], "unknown")
        self.assertEqual(c["exclusions"], ["missing_author: 1"])
        self.assertEqual(c["counts"]["accounts"], 2)
        self.assertEqual(r.records[0]["source_post_id"], "x:y")
        self.assertEqual(r.records[1]["origins"][0]["line"], 5)
        self.assertEqual(r.records[1]["raw"]["post_id"], "bluesky:x:y")
        path.write_text(json.dumps(dict(doc, rows=9)))
        with self.assertRaisesRegex(ValueError, "row count"):
            load_bundle(path)
