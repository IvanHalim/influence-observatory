"""Build a source ZIP from an explicit release file list; no GitHub writes.

Only RELEASE_FILES are included, even when runtime files are tracked or unignored.
New source files must be added deliberately. Symlinks and missing files fail closed.
Manifest hashes describe the LF-normalized UTF-8 bytes stored in the source ZIP.
Git is optional: the extracted ZIP can be repackaged without repository metadata.
"""

import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.6.4"
RELEASE_FILES = (
    'IMPROVEMENT_REPORT.md',
    'OPEN_PLAN.md',
    'OPEN_PROTOCOL.md',
    'OPEN_STANCE_PROTOCOL.md',
    'OPEN_EZ_PROTOCOL.md',
    'OPEN_EVALUATION.md',
    'Discovering_English_Issues.ipynb',
    'Open_Narrative_Observatory.html',
    'influence_observatory/open_analysis.py',
    'influence_observatory/open_english.py',
    'tests/test_open_english.py',
    'tests/test_open_evaluation.py',
    'tests/test_ez_stance.py',
    'tests/test_open_workflow.py',
    'tools/build_open_case.py',
    'tools/prepare_open_case.py',
    'tools/evaluate_open.py',
    'tools/evaluate_ez_stance.py',
    'tools/validate_open_browser.cjs',
    'data/open_case/posts.jsonl',
    'data/open_case/context.jsonl',
    'data/open_case/source.json',
    'data/open_case/SOURCE.md',
    'data/open_case/example_review.json',
    'data/open_review/blind.jsonl',
    'data/open_review/challenges.json',
    'benchmarks/civic_baseline_319c.json',
    'benchmarks/open_evaluation.json',
    'benchmarks/ez_stance.json',
    'benchmarks/open_targets.jsonl',
    'benchmarks/open_case_cost.json',
    'benchmarks/open_browser.json',
    'benchmarks/open_notebook_validation.json',
    'UK_Parliament_Observatory.html',
    'UK_PARLIAMENT_CASE_STUDY.md',
    'data/parliament_bluesky/posts.jsonl',
    'data/parliament_bluesky/observations.jsonl',
    'data/parliament_bluesky/source.json',
    'data/parliament_bluesky/provenance.json',
    'data/parliament_bluesky/embeddings.json',
    'data/parliament_bluesky/SOURCE.md',
    'influence_observatory/parliament_business.py',
    'influence_observatory/parliament_readings.json',
    'influence_observatory/parliament_tour.html',
    'influence_observatory/parliament_tour.js',
    'tests/test_parliament_business.py',
    'tools/build_parliament_case.py',
    'tools/encode_parliament_case.py',
    'tools/validate_real_account_browser.cjs',
    'benchmarks/parliament_browser_validation.json',
    'Account_Observatory.html',
    'Workspace_Guide.html',
    'Account_Histories_Communities_and_Review.ipynb',
    'ACCOUNT_EVALUATION.md',
    'ACCOUNT_ANNOTATION.md',
    'OBSERVATION_SCHEMA.md',
    'V06_CHECKPOINTS.md',
    'V06_VALIDATION_REPORT.md',
    'benchmarks/account_evaluation.json',
    'benchmarks/account_browser_validation.json',
    'benchmarks/account_notebook_validation.json',
    'data/account_demo/posts.jsonl',
    'data/account_demo/observations.jsonl',
    'data/account_demo/source.json',
    'data/account_demo/expectations.json',
    'data/account_demo/blind_pairs.jsonl',
    'influence_observatory/accounts.py',
    'influence_observatory/observations.py',
    'influence_observatory/account_history.js',
    'influence_observatory/account_engagement.js',
    'influence_observatory/account_layers.js',
    'influence_observatory/account_contradictions.js',
    'influence_observatory/account_export.js',
    'influence_observatory/account_desk.js',
    'influence_observatory/account_desk.html',
    'tests/test_accounts.py',
    'tests/test_observations.py',
    'tests/test_account_layers.py',
    'tests/test_account_contradictions.py',
    'tools/build_account_notebook.py',
    'tools/validate_account_notebook.py',
    'tools/validate_account_browser.cjs',
    'tools/evaluate_accounts.py',
    'tools/evaluate_accounts.cjs',
    'Narrative_Observatory.html',
    'Narrative_Intelligence_and_Review.ipynb',
    'NARRATIVE_EVALUATION.md',
    'NARRATIVE_CODEBOOK.md',
    'V05_VALIDATION_REPORT.md',
    'benchmarks/narrative_evaluation.json',
    'benchmarks/narrative_browser_validation.json',
    'benchmarks/narrative_notebook_validation.json',
    'data/park_policy.jsonl',
    'data/park_policy_source.json',
    'data/narrative_blind_review.jsonl',
    'data/target_probe/SOURCE.md',
    'data/target_probe/environment.jsonl',
    'influence_observatory/narrative.py',
    'influence_observatory/priority.py',
    'influence_observatory/narrative_desk.js',
    'influence_observatory/narrative_desk.html',
    'tests/test_narrative.py',
    'tests/test_narrative_workflow.py',
    'tools/prepare_target_probe.py',
    'tools/evaluate_narratives.py',
    'tools/build_narrative_notebook.py',
    'tools/validate_narrative_notebook.py',
    'tools/validate_narrative_browser.cjs',
    'tools/validate_release.py',
    'Real_World_Integration_and_Review.ipynb',
    'Real_World_Observatory.html',
    'REAL_WORLD_DATA.md',
    'V04_VALIDATION_REPORT.md',
    'UPDATE_INSTRUCTIONS.md',
    'package.json',
    'package-lock.json',
    'benchmarks/real_case_study.json',
    'benchmarks/real_notebook_validation.json',
    'benchmarks/review_dom_validation.json',
    'benchmarks/v04_validation.json',
    'data/real_world/SOURCE.json',
    'data/real_world/UPSTREAM_README.txt',
    'data/real_world/honduras-bad-anonymized.jsonl',
    'data/real_world/honduras-good-anonymized.jsonl',
    'influence_observatory/ingest.py',
    'influence_observatory/review.py',
    'influence_observatory/review.js',
    'tests/test_ingest.py',
    'tools/build_real_world_notebook.py',
    'tools/fetch_real_sample.py',
    'tools/reproduce_real_case.py',
    'tools/validate_real_notebook.py',
    'tools/validate_review_dom.cjs',
    '.gitattributes',
    '.gitignore',
    'Build_Influence_Observatory_Step_by_Step.ipynb',
    'CHANGELOG.md',
    'DATA_CARD.md',
    'FIX_NOTES.md',
    'IMPLEMENTATION_STATUS.md',
    'Influence_Observatory.html',
    'MANIFEST.in',
    'README.md',
    'ROADMAP.md',
    'VALIDATION_REPORT.md',
    'benchmarks/audit_fix_validation.json',
    'benchmarks/browser_validation.json',
    'benchmarks/content_evaluation.json',
    'benchmarks/notebook_validation.json',
    'benchmarks/package_validation.json',
    'benchmarks/python_validation.json',
    'benchmarks/reference_analysis.json',
    'benchmarks/semantic_model.json',
    'benchmarks/semantic_validation.json',
    'data/content_demo_posts.csv',
    'data/content_demo_truth.json',
    'data/demo_posts.csv',
    'data/demo_truth.json',
    'influence_observatory/__init__.py',
    'influence_observatory/__main__.py',
    'influence_observatory/content.py',
    'influence_observatory/core.py',
    'influence_observatory/demo.py',
    'influence_observatory/experiments.py',
    'influence_observatory/explorer.html',
    'influence_observatory/relationships.js',
    'influence_observatory/report.py',
    'influence_observatory/semantic.py',
    'pyproject.toml',
    'tests/test_analysis.py',
    'tests/test_audit_fixes.py',
    'tests/test_content.py',
    'tools/build_notebook.py',
    'tools/package_release.py',
    'tools/reproduce_experiments.py',
    'tools/validate_explorer.py',
    'tools/validate_notebook.py',
    'tools/validate_semantic.py',
)


def source_base(root):
    if (root / ".git").exists():
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    previous = root / "MANIFEST.json"
    return json.loads(previous.read_text(encoding="utf-8")).get("base_commit") if previous.exists() else None


def release_contents(root):
    """Read only approved regular files, rejecting symlinked parent directories too."""
    contents = {}
    for name in RELEASE_FILES:
        path = root / name
        relative = Path(name)
        if any(root.joinpath(*relative.parts[:i]).is_symlink()
               for i in range(1, len(relative.parts) + 1)):
            raise ValueError(f"Release source must not be a symlink: {name}")
        if not path.is_file():
            raise ValueError(f"Required release source is missing: {name}")
        # This explicit list contains text sources only. Normalize checkout-specific
        # line endings so the archive and its checksums are portable across systems.
        contents[name] = path.read_text(encoding="utf-8").encode("utf-8")
    return contents


def build_release(root=ROOT):
    root = Path(root)
    contents = release_contents(root)
    manifest = {
        "version": VERSION,
        "base_commit": source_base(root),
        "hash_scope": "LF-normalized UTF-8 file bytes stored in this source ZIP",
        "files": [{"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                  for name, data in sorted(contents.items())],
    }
    encoded = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    (root / "MANIFEST.json").write_bytes(encoded)
    contents["MANIFEST.json"] = encoded
    destination = root / "dist" / f"Influence_Observatory_v{VERSION}.zip"
    destination.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, data in sorted(contents.items()):
            entry = zipfile.ZipInfo("influence-observatory/" + name, date_time=(2026, 12, 19, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            bundle.writestr(entry, data)
    with zipfile.ZipFile(destination) as bundle:
        if bundle.testzip() is not None:
            raise ValueError("Release ZIP failed its CRC check")
        for name, data in contents.items():
            if bundle.read("influence-observatory/" + name) != data:
                raise ValueError(f"Release ZIP contents differ: {name}")
    return destination


if __name__ == "__main__":
    destination = build_release()
    print(f"{destination}: {destination.stat().st_size:,} bytes; {len(RELEASE_FILES)+1} files; manifest verified")
