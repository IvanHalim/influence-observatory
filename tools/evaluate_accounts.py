"""Reproduce the account study from bundled source observations with Python and Node."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from influence_observatory.accounts import account_bundle
from influence_observatory.ingest import import_dataset
from influence_observatory.narrative import analyze_narratives
from influence_observatory.observations import import_observations
from influence_observatory.report import build_import_payload

DEMO = ROOT / "data/account_demo"
PERIOD = {"start": "2026-05-01", "end": "2026-05-08"}


def inputs():
    result = import_dataset([DEMO / "posts.jsonl"], namespace="civic", account_mode=True,
                            source_card=json.loads((DEMO / "source.json").read_text(encoding="utf-8")))
    observations = import_observations([DEMO / "observations.jsonl"], namespace="civic")
    return result, observations


def demo_payload():
    result, observations = inputs()
    return build_import_payload(result, title="Civic notice archive · fictional account histories",
                                run_references=False, methods=["normalized"],
                                include_accounts=True, observations=observations)


def node_request(bundle, mode, **options):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Install Node.js or put its executable on PATH to run the offline account study.")
    request = {"bundle": bundle, "mode": mode, "period": PERIOD, **options}
    process = subprocess.run([node, str(ROOT / "tools/evaluate_accounts.cjs")],
                             input=json.dumps(request, ensure_ascii=True), text=True,
                             capture_output=True, check=False)
    if process.returncode:
        raise RuntimeError(process.stderr.strip())
    return json.loads(process.stdout)


def real_bundle():
    """Fixed first 48 source rows from each of the two already pinned prefixes."""
    folder = ROOT / "data/real_world"
    with TemporaryDirectory() as directory:
        files = []
        for source in sorted(folder.glob("*.jsonl")):
            with source.open("rb") as stream:
                lines = [stream.readline() for _ in range(48)]
            path = Path(directory) / source.name
            path.write_bytes(b"".join(lines))
            files.append(path)
        corpus = import_dataset(files, preset="zenodo", namespace="honduras", account_mode=True,
                                source_card=json.loads((folder / "SOURCE.json").read_text(encoding="utf-8")))
        run = analyze_narratives(corpus.records, corpus.manifest["dataset_fingerprint"])
        bundle = account_bundle(corpus, run)
    return bundle


def workload(account_count, days=6, shared_object=False):
    """Generate dated synthetic posts; optionally give every actor one common object."""
    with TemporaryDirectory() as directory:
        path = Path(directory) / "load.jsonl"
        with path.open("w", encoding="utf-8") as stream:
            for actor in range(account_count):
                for day in range(1, days+1):
                    row = {"post_id": f"n{actor}-{day}", "account_id": f"n{actor}", "language": "en",
                           "post_type": "original", "timestamp": f"2026-05-{day:02d}T08:{actor%4:02d}:00Z",
                           "text": "I support the bus lane." if actor % 2 else "I oppose the bus lane.",
                           "url": f"https://workshop.example.org/bulletins/{0 if shared_object else actor%6}/{day}"}
                    stream.write(json.dumps(row) + "\n")
        imported = import_dataset([path], namespace="load", account_mode=True)
        analysis = analyze_narratives(imported.records, imported.manifest["dataset_fingerprint"])
        return account_bundle(imported, analysis)


def main():
    bundle = demo_payload()["accounts"]
    expected = json.loads((DEMO / "expectations.json").read_text(encoding="utf-8"))
    result = node_request(bundle, "evaluate", expected=expected)
    case = real_bundle()
    result["unlabeled_case"] = node_request(case, "case", period={})
    result["runtime"] = [node_request(workload(n), "cost") for n in (12, 48)]
    limited = node_request(workload(710, days=1, shared_object=True), "layer",
                           config={"layer": "sharing", "relation": "object"})
    assert limited["status"] == "limited" and not limited["edges"]
    result["dense_guard"] = {"accounts": 710, "records": 710, "status": limited["status"],
                             "reason": limited["reason"], "diagnostics": limited["diagnostics"],
                             "exported_edges": len(limited["edges"])}
    result["sources"] = {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(DEMO.glob("*")) if p.is_file()}
    result["environment"] = {"python": sys.version.split()[0], "platform": platform.platform(),
                             "node": subprocess.check_output(["node", "--version"], text=True).strip()}
    path = ROOT / "benchmarks/account_evaluation.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Saved", path.name)


if __name__ == "__main__":
    main()
