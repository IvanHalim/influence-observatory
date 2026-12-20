"""Integration checks across the actual CLI, released sources and Node replay."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEMO = "data/community_demo/manifest.json"


class CommunityWorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.html = self.folder / "review.html"
        self.payload = self.html.with_suffix(".json")

    def cli(self, *args, error=None):
        proc = subprocess.run([sys.executable, "-m", "influence_observatory", *args, "--out", self.html],
                              cwd=ROOT, text=True, capture_output=True, timeout=30)
        self.assertEqual(proc.returncode, 2 if error else 0, proc.stderr)
        if error:
            self.assertIn(error, proc.stderr)

    def replay(self, query=None, error=None):
        command = ["node", "influence_observatory/community_export.js", self.payload]
        if query is not None:
            path = self.folder / "query.json"
            path.write_text(json.dumps(query), encoding="utf-8")
            command.append(path)
        proc = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=30)
        self.assertEqual(proc.returncode, 2 if error else 0, proc.stderr)
        if error:
            self.assertIn(error, proc.stderr)
        else:
            return json.loads(proc.stdout)

    def test_validate_only_and_incompatible_flags(self):
        self.cli("--bundle", DEMO, "--validate-only")
        folder = self.folder / "review_data"
        self.assertFalse(self.html.exists())
        self.assertEqual(json.loads((folder / "capabilities.json").read_bytes())["counts"]["eligible"], 87)
        self.cli("--bundle", DEMO, "--mapping", "ignored", error="manifest")
        self.cli("--bundle", DEMO, "--community-gap", "86401", error="exceeds")
        self.cli("--bundle", DEMO, "--methods", "url", error="--community-method")
        self.cli("--bundle", DEMO, "--permutations", "100", error="99")

    def test_partial_interval_and_replay_identity(self):
        self.cli("--bundle", DEMO, "--start", "2026-05-08T05:00:00+05:00", "--end", "2026-05-21T23:59:59Z",
                 "--snapshot-days", "7", "--methods", "normalized", "--permutations", "3")
        data = json.loads(self.payload.read_bytes())
        study = self.replay()
        self.assertEqual(study["settings"]["start"], "2026-05-08")
        self.assertEqual([len(w["groups"]) for w in study["snapshots"]], [4, 3])
        self.assertEqual(study["claims"], [])
        self.assertEqual(data["community"]["reference"]["eligible"], study["coverage"]["eligible"])
        self.assertEqual(data["community"]["reference"]["contextual"]["valid"], 3)
        links = dict(format="influence-observatory/claim-links/1", dataset_fingerprint=study["dataset_fingerprint"],
                     run_id=study["narrative_run_id"], events=[])
        export = dict(format="influence-observatory/community-evidence/1", settings=study["settings"],
                      links=links, review=None, analysis=study)
        self.assertEqual(self.replay(export), study)
        changed = dict(study["settings"], days=14)
        self.replay(dict(export, settings=changed), error="Reassessment")
        self.assertEqual(len(self.replay(dict(settings=changed))["snapshots"]), 1)

    def test_ordinary_import_without_narratives_or_references(self):
        path = self.folder / "single.csv"
        path.write_text("post_id,account_id,timestamp,text\np,a,2026-05-01T00:00:00Z,</script>\n")
        self.cli("--input", path, "--communities", "--skip-narrative", "--skip-references")
        self.assertNotIn('"</script>"', self.html.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(self.payload.read_bytes())["community"]["reference"]["status"], "skipped")
        result = self.replay()
        self.assertEqual(result["coverage"]["unavailable"], 1)
        self.assertEqual(result["snapshots"][0]["isolates"], ['["import","a"]'])

    def test_review_only_preserves_unsupported_status(self):
        path = self.folder / "incomplete.jsonl"
        path.write_text('{"post_id":"x","text":"Still inspectable."}\n')
        self.cli("--input", path, "--communities")
        info = json.loads(self.payload.read_bytes())["community"]
        self.assertEqual(info["reference"]["status"], "unavailable")
        self.assertIsNone(info["reference"]["observed"])
        self.assertEqual(info["capabilities"]["counts"]["undated"], 1)
