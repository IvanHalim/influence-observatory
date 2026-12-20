"""Rebuild the fictional reviewed walkthrough or the unlabeled parliamentary case."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from influence_observatory.bundle import capabilities, load_bundle
from influence_observatory.ingest import file_hash, import_dataset
from influence_observatory.observations import import_observations
from influence_observatory.report import attach_community, build_import_payload, save_report


def build(parliament=False):
    if parliament:
        folder = ROOT / "data/parliament_bluesky"
        card = json.loads((folder / "source.json").read_bytes())
        for path in ("posts.jsonl", "observations.jsonl", "provenance.json"):
            if file_hash(folder / path) != card["files"][path]["sha256"]:
                raise ValueError(f"Frozen parliamentary source changed at {path}")
        records = import_dataset([folder / "posts.jsonl"], namespace="bluesky",
                                 source_card=card, account_mode=True)
        observations = import_observations([folder / "observations.jsonl"], namespace="bluesky")
        profile, method = "parliament-business", "url"
        title = "Parliamentary notices · public archive sample"
    else:
        folder = ROOT / "data/community_demo"
        records, observations = load_bundle(folder / "manifest.json")
        profile, method = "civic", "normalized"
        title = "Harbour notices · fictional teaching archive"
    payload = build_import_payload(records, title, include_accounts=True, observations=observations,
                                   methods=["normalized", "url", "jaccard"], minimum_similarity=70,
                                   max_window_seconds=86400, run_references=False, narrative_profile=profile)
    attach_community(payload, records, capabilities(records, observations), method=method)
    if not parliament:
        links = json.loads((folder / "claim_links.json").read_bytes())
        if (links["dataset_fingerprint"] != records.manifest["dataset_fingerprint"] or
                links["run_id"] != payload["narrative"]["run_id"]):
            raise ValueError("Recheck the teaching annotations against this import and extraction.")
        payload["community"]["links"] = links
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parliament", action="store_true", help="Use the frozen real case without claim assignments")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--json", type=Path, help="Save the source payload for Node replay")
    parser.add_argument("--study", type=Path, help="Also save analytical results and capabilities (requires Node 18+)")
    args = parser.parse_args()
    out = args.out or ROOT / ("outputs/Parliament_Communities.html" if args.parliament
                               else "reports/Community_Observatory.html")
    payload = build(args.parliament)
    save_report(payload, out)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, ensure_ascii=True) + "\n", encoding="utf-8")
    if args.study:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as work:
            report = Path(work) / "report.json"
            report.write_text(json.dumps(payload), encoding="utf-8")
            run = subprocess.check_output(["node", str(ROOT / "influence_observatory/community_export.js"), str(report)])
        saved = {k: payload["community"][k] for k in ("reference", "capabilities")}
        saved["analysis"] = json.loads(run)
        args.study.parent.mkdir(parents=True, exist_ok=True)
        args.study.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Saved {out} · {len(payload['posts'])} eligible posts · {payload['community']['reference']['status']} reference")


if __name__ == "__main__":
    main()
