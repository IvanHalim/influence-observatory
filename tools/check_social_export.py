"""Optional compatibility smoke test. Uses a local producer Git object and its demo only."""

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from influence_observatory.bundle import capabilities, load_bundle
from influence_observatory.core import load_posts
from influence_observatory.ingest import file_hash, import_dataset

PIN = "2d5f6c8027417a2017f101685eee083a3ae3ed64"


def check(repo):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        archive = subprocess.check_output(["git", "-C", str(repo), "archive", "--format=tar", PIN])
        subprocess.run(["tar", "-xf", "-"], cwd=root, input=archive, check=True)
        command = [sys.executable, "-m", "social_confluence", "--database", "scratch.db", "--archive", "raw"]
        for action in (["demo"], ["export", "--output", "out"]):
            subprocess.run(command + action, cwd=root, check=True, stdout=subprocess.DEVNULL)
        sidecar = root / "out/export_manifest.json"
        csv = root / "out/observatory_posts.csv"
        result, observations = load_bundle(sidecar)
        strict, _ = load_posts(csv)
        ordinary = import_dataset([csv], account_mode=True)
        support = capabilities(result, observations)
        counts = support["counts"]
        ids = {p.post_id for p in strict}
        if (len(ids) != 53 or counts["accounts"] != 16 or result.issues or ordinary.issues
                or {p.post_id for p in result.posts} != ids
                or {r["source_post_id"] for r in ordinary.records if r["analysis_eligible"]} != ids
                or [r["raw"] for r in result.records] != [r["raw"] for r in ordinary.records]):
            raise ValueError("Pinned demo export and the three consumer paths disagree")
        subprocess.run([sys.executable, "-m", "influence_observatory", "--bundle", str(sidecar),
                        "--out", str(root / "report.html")], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        if support != json.loads((root / "report_data/capabilities.json").read_text(encoding="utf-8")):
            raise ValueError("CLI capability summary differs from imported records")
        replay = None
        if shutil.which("node"):
            study = json.loads(subprocess.check_output(
                ["node", "influence_observatory/community_export.js", str(root / "report.json")], cwd=ROOT))
            replay = {key: study["coverage"][key] for key in ["eligible", "accounts", "unsupported"]}
            if replay != dict(eligible=53, accounts=16, unsupported=53) or study["occurrences"]:
                raise ValueError("Replay lost posts or inferred language-specific claims without language data")
            replay.update(snapshots=len(study["snapshots"]), occurrences=len(study["occurrences"]))
        return dict(producer="Social Confluence synthetic demo", commit=PIN,
                    files={f.name: file_hash(f) for f in [sidecar, csv]}, sidecar=result.manifest["bundle_manifest"],
                    eligible=dict(strict_csv=len(strict), ordinary_input=len(ordinary.posts), bundle=len(result.posts)),
                    platforms=dict(Counter(r["platform_namespace"] for r in result.records)),
                    accounts=counts["accounts"], missing_language=counts["missing_language"],
                    cli_capabilities_match=True, node_replay=replay)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="Existing local Social Confluence checkout")
    print(json.dumps(check(parser.parse_args().repository), indent=2))
