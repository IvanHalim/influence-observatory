"""Regression coverage for the two major December 2026 audit findings."""

from dataclasses import replace
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit
import zipfile

from influence_observatory.core import (
    Post, parse_timestamp, save_posts, shared_evidence, null_comparison,
)
from influence_observatory.experiments import content_null
from influence_observatory.report import build_payload
from tools.package_release import RELEASE_FILES, build_release, read_allowlist


ROOT = Path(__file__).resolve().parents[1]
BASE = parse_timestamp("2026-01-01T00:00:00Z")


def post(pid, account, seconds=0, text="alpha", url="https://example.org/one"):
    return Post(pid, account, BASE + timedelta(seconds=seconds), text, url)


class ComparisonBudgetTests(unittest.TestCase):
    def test_same_account_does_not_consume_legacy_budget(self):
        rows = [post(str(i), "A", text="A long repeated public service announcement.")
                for i in range(20)]
        for signal in ("url", "text"):
            with self.subTest(signal=signal):
                self.assertEqual(shared_evidence(rows, signal=signal, comparison_limit=0), [])
                with self.assertRaisesRegex(ValueError, "Too many"):
                    shared_evidence(rows + [replace(rows[0], post_id="B", account_id="B")],
                                    signal=signal, comparison_limit=0)

    def test_legacy_budget_validation_and_inclusive_limit(self):
        for invalid in (-1, True, 0.5, float("nan"), float("inf")):
            with self.subTest(limit=invalid), self.assertRaises(ValueError):
                shared_evidence([], comparison_limit=invalid)
        rows = [post("a", "A"), post("b", "B")]
        self.assertEqual(len(shared_evidence(rows, comparison_limit=1)), 1)

    def test_both_reference_observations_honor_budget(self):
        rows = [post("a", "A"), post("b", "B")]
        for reference in (null_comparison, content_null):
            with self.subTest(reference=reference.__name__):
                with self.assertRaisesRegex(ValueError, "Too many"):
                    reference(rows, repeats=1, comparison_limit=0)
                self.assertEqual(reference(rows, repeats=1, comparison_limit=1),
                                 reference(rows, repeats=1))

    def test_report_legacy_evidence_honors_budget_outside_export_window(self):
        # New zero-gap analyses have no candidates; the 300-second legacy path does.
        rows = [post("a", "A", 0), post("b", "B", 1)]
        with self.assertRaisesRegex(ValueError, "Too many within-window"):
            build_payload(rows, repeats=1, max_window_seconds=0, comparison_limit=0)
        self.assertTrue(build_payload(rows, repeats=1, max_window_seconds=0,
                                      comparison_limit=1)["signals"]["url"])

    def test_report_content_reference_honors_budget_outside_legacy_window(self):
        # Neither zero-gap analyses nor legacy (<=300s) paths see this candidate.
        rows = [post("a", "A", 0), post("b", "B", 301)]
        with self.assertRaisesRegex(ValueError, "Too many content"):
            build_payload(rows, repeats=1, max_window_seconds=0, comparison_limit=0)
        payload = build_payload(rows, repeats=1, max_window_seconds=0, comparison_limit=1)
        self.assertEqual(payload["signals"]["url"], [])
        self.assertEqual(payload["content_reference"]["window_seconds"], 14 * 86400)

    def test_reference_shuffles_honor_budget_even_when_observation_has_none(self):
        # Seed 100 reassigns authors so the two "alpha" posts become cross-account.
        rows = [post("a1", "A", 0), post("a2", "A", 1),
                post("b1", "B", 2, "beta", "https://example.org/two"),
                post("b2", "B", 3, "gamma", "https://example.org/three")]
        self.assertEqual(shared_evidence(rows, comparison_limit=0), [])
        for reference in (null_comparison, content_null):
            with self.subTest(reference=reference.__name__):
                with self.assertRaisesRegex(ValueError, "Too many"):
                    reference(rows, repeats=1, seed=100, comparison_limit=0)
                self.assertEqual(reference(rows, repeats=1, seed=100, comparison_limit=1),
                                 reference(rows, repeats=1, seed=100))
        # Also exercise forwarding from the complete report into the legacy shuffle.
        with self.assertRaisesRegex(ValueError, "Too many within-window"):
            build_payload(rows, repeats=1, max_window_seconds=0, comparison_limit=0)
        build_payload(rows, repeats=1, max_window_seconds=0, comparison_limit=1)

    def test_report_forwards_budget_to_content_shuffles(self):
        # Different URLs prevent any legacy candidates, including after shuffling.
        rows = [post("a1", "A", 0, "alpha", "https://example.org/1"),
                post("a2", "A", 1, "alpha", "https://example.org/2"),
                post("b1", "B", 2, "beta", "https://example.org/3"),
                post("b2", "B", 3, "gamma", "https://example.org/4")]
        with self.assertRaisesRegex(ValueError, "Too many content"):
            build_payload(rows, repeats=1, max_window_seconds=0, comparison_limit=0)
        build_payload(rows, repeats=1, max_window_seconds=0, comparison_limit=1)

    def test_audited_2001_post_cli_regression(self):
        rows = [post(str(i), "ONLY_ACCOUNT", text="Repeated public service announcement.")
                for i in range(2001)]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            save_posts(rows, path / "posts.csv")
            result = subprocess.run(
                [sys.executable, "-m", "influence_observatory", "--csv", str(path / "posts.csv"),
                 "--max-window-days", "0", "--comparison-limit", "3000000", "--permutations", "1",
                 "--out", str(path / "report.html")],
                cwd=ROOT, capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((path / "report.html").is_file())
            payload = json.loads((path / "report.json").read_text())
            self.assertEqual(len(payload["posts"]), 2001)
            self.assertTrue(all(not a["evidence"] for a in payload["analyses"].values()))
            self.assertEqual(payload["reference"]["observed_edges"], 0)
            self.assertEqual(payload["content_reference"]["observed_edges"], 0)


class ReleasePackagingTests(unittest.TestCase):
    def test_local_guide_and_notebook_links_resolve_in_release(self):
        members = set(RELEASE_FILES) | {"MANIFEST.json"}
        directories = {parent.as_posix() for name in members for parent in Path(name).parents}
        anchors = {}
        for name in RELEASE_FILES:
            path = ROOT / name
            if name.endswith(".ipynb"):
                cells = json.loads(path.read_bytes())["cells"]
                text = "\n".join("".join(c["source"]) for c in cells if c["cell_type"] == "markdown")
            elif name.endswith(".md") or name == "reports/Workspace_Guide.html":
                text = path.read_text(encoding="utf-8")
            else:
                continue
            for link in re.findall(r'(?:\]\(|href=")([^\s)"]+)', text):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                target = name
                if url.path:
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path)))
                with self.subTest(source=name, link=link):
                    self.assertIn(target, members | directories)
                    if not url.fragment or not target.endswith((".md", ".html")):
                        continue
                    if target not in anchors:
                        body = (ROOT / target).read_text(encoding="utf-8")
                        anchors[target] = set(re.findall(r"""\b(?:id|name)=["']([^"']+)["']""", body))
                        if target.endswith(".md"):
                            # Simple GitHub-style heading anchors used by these guides.
                            for heading in re.findall(r"^#{1,6} +(.+)$", body, re.MULTILINE):
                                anchors[target].add(re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-"))
                    self.assertIn(unquote(url.fragment), anchors[target])

    def make_project(self, root):
        for name in RELEASE_FILES:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("# approved source: " + name + "\r\n").encode())
        # Keep the actual tool and shared allowlist runnable after extraction.
        for name in ("tools/package_release.py", "MANIFEST.in"):
            (root / name).write_bytes((ROOT / name).read_bytes())

    def test_shared_allowlist_rejects_implicit_or_unsafe_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "MANIFEST.in"
            base = "global-exclude *\ninclude MANIFEST.in MANIFEST.json\n"
            for directive in ("recursive-include data *.json", "include data/*.csv",
                              "include ../records.json", "include /absolute", "include data/../../private",
                              "include MANIFEST.json", "include C:\\private", "include data//file"):
                with self.subTest(directive=directive), self.assertRaises(ValueError):
                    path.write_text(base + directive)
                    read_allowlist(path)
            path.write_text("include MANIFEST.in MANIFEST.json")
            with self.assertRaisesRegex(ValueError, "automatic"):
                read_allowlist(path)

    def test_archive_uses_explicit_list_and_excludes_runtime_and_arbitrary_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_project(root)
            # No ignore rules protect these files in this fixture.
            (root / ".gitignore").write_text("")
            for name in (".cache/observatory/embeddings.sqlite3", "models/local/weights.bin",
                         ".venv/lib/package.py", "custom-environment/pyvenv.cfg",
                         "custom-environment/lib/package.py", "private-data.csv", ".env",
                         "influence_observatory/local_settings.py", "benchmarks/private.json", ".DS_Store",
                         "data/private.csv", "data/open_case/private.jsonl", "data/model_case/checkpoint.json",
                         "reports/private.html", "data/model_case/model.gguf"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("MUST NOT SHIP")
            archive = build_release(root)
            with zipfile.ZipFile(archive) as bundle:
                expected = {"influence-observatory/" + name for name in (*RELEASE_FILES, "MANIFEST.json")}
                self.assertEqual(set(bundle.namelist()), expected)
                manifest = json.loads(bundle.read("influence-observatory/MANIFEST.json"))
                for entry in manifest["files"]:
                    data = bundle.read("influence-observatory/" + entry["path"])
                    self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"])
                    self.assertEqual(len(data), entry["bytes"])
                    if entry["path"].endswith(".png"):
                        self.assertEqual(data, (root / entry["path"]).read_bytes())
                    else:
                        self.assertNotIn(b"\r\n", data)
                    self.assertNotIn(b"MUST NOT SHIP", data)
            # Normalization belongs to the archive, not a destructive checkout edit.
            self.assertIn(b"\r\n", (root / "data/demo_posts.csv").read_bytes())

    def test_tracked_runtime_files_are_still_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_project(root)
            model = root / "models/local/weights.bin"
            model.parent.mkdir(parents=True)
            model.write_text("MUST NOT SHIP")
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "add", "-f", "models/local/weights.bin"], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=Release test",
                            "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
                            "commit", "-qm", "Synthetic packaging fixture"], check=True)
            with zipfile.ZipFile(build_release(root)) as bundle:
                self.assertFalse(any("/models/" in name for name in bundle.namelist()))

    def test_missing_required_file_fails_before_writing_manifest_or_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_project(root)
            (root / "README.md").unlink()
            with self.assertRaisesRegex(ValueError, "missing: README.md"):
                build_release(root)
            self.assertFalse((root / "MANIFEST.json").exists())
            self.assertFalse((root / "dist").exists())

    def test_symlinked_approved_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_project(root)
            private = root / "private.txt"
            private.write_text("MUST NOT SHIP")
            (root / "README.md").unlink()
            try:
                (root / "README.md").symlink_to(private)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"This system does not permit symlink creation: {exc}")
            with self.assertRaisesRegex(ValueError, "symlink: README.md"):
                build_release(root)

    def test_symlinked_parent_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_project(root)
            (root / "data").rename(root / "private-data")
            try:
                (root / "data").symlink_to(root / "private-data", target_is_directory=True)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"This system does not permit symlink creation: {exc}")
            with self.assertRaisesRegex(ValueError, "symlink: data/"):
                build_release(root)

    def test_generated_manifest_does_not_follow_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_project(root)
            private = root / "private.json"
            private.write_text("{}")
            try:
                (root / "MANIFEST.json").symlink_to(private)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"This system does not permit symlink creation: {exc}")
            with self.assertRaisesRegex(ValueError, "symlinks"):
                build_release(root)
            self.assertEqual(private.read_text(), "{}")

    def test_extracted_zip_repackages_without_git_and_preserves_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "source"
            self.make_project(root)
            (root / "MANIFEST.json").write_text(json.dumps({"base_commit": "a" * 40}))
            archive = build_release(root)
            original = archive.read_bytes()
            self.assertEqual(build_release(root).read_bytes(), original)
            with zipfile.ZipFile(archive) as bundle:
                bundle.extractall(Path(directory) / "extracted")
            extracted = Path(directory) / "extracted/influence-observatory"
            result = subprocess.run([sys.executable, "tools/package_release.py"], cwd=extracted,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            rebuilt = extracted / "dist" / archive.name
            self.assertEqual(rebuilt.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
