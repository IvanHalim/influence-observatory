"""Verify the source ZIP and rebuild four account workspaces offline in a clean directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from package_release import HISTORICAL, RELEASE_FILES, ROOT, VERSION


def verify_parliament_sources(root):
    directory = root / "data" / "parliament_bluesky"
    card = json.loads((directory / "source.json").read_bytes())
    required = {"posts.jsonl", "observations.jsonl", "provenance.json"}
    if set(card["files"]) != required:
        raise ValueError("Parliament source card differs from the expected input inventory")
    for name in required:
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != card["files"][name]["sha256"]:
            raise ValueError("Parliament source card hash mismatch for " + name)


def verify(archive, *, run_tests=False, browser=False):
    with tempfile.TemporaryDirectory(prefix="observatory-v06-release-") as tmp:
        temp = Path(tmp)
        root = temp / "influence-observatory"
        with zipfile.ZipFile(archive) as bundle:
            prefix = "influence-observatory/"
            expected = {prefix + name for name in (*RELEASE_FILES, "MANIFEST.json")}
            if len(bundle.namelist()) != len(expected) or set(bundle.namelist()) != expected or bundle.testzip():
                raise ValueError("Release members or CRC differ from the expected allowlist")
            manifest = json.loads(bundle.read(prefix + "MANIFEST.json"))
            entries = manifest["files"]
            if manifest["version"] != VERSION or len(entries) != len(RELEASE_FILES) or {e["path"] for e in entries} != set(RELEASE_FILES):
                raise ValueError("Release version or manifest entries differ from the allowlist")
            for entry in entries:
                raw = bundle.read(prefix + entry["path"])
                if len(raw) != entry["bytes"] or hashlib.sha256(raw).hexdigest() != entry["sha256"]:
                    raise ValueError("Release hash or size mismatch for " + entry["path"])
            bundle.extractall(temp)

        verify_parliament_sources(root)
        # Use the extracted package and fail if a Python builder opens a network socket.
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["PYTHON"] = sys.executable
        guard = temp / "offline-build"
        guard.mkdir()
        (guard / "sitecustomize.py").write_text(
            "import socket, sys\n"
            "def forbid_network(event, args):\n"
            "    if event == 'socket.__new__' and args[1] in (socket.AF_INET, socket.AF_INET6):\n"
            "        raise RuntimeError('Offline report build attempted a network socket')\n"
            "    if event in ('socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr'):\n"
            "        raise RuntimeError('Offline report build attempted a network lookup')\n"
            "sys.addaudithook(forbid_network)\n", encoding="utf-8")
        offline_env = {**env, "PYTHONPATH": str(guard)}
        demo = temp / "accounts.html"
        subprocess.run([sys.executable, "-m", "influence_observatory", "--accounts",
                        "--input", "data/account_demo/posts.jsonl", "--observations", "data/account_demo/observations.jsonl",
                        "--namespace", "civic", "--source-card", "data/account_demo/source.json", "--methods", "normalized", "jaccard", "tfidf", "--min-similarity", "0",
                        "--title", "Civic notice archive · fictional account histories", "--out", str(demo)],
                       cwd=root, env=offline_env, check=True)
        if demo.read_bytes() != (root / "reports/Account_Observatory.html").read_bytes():
            raise ValueError("Clean CLI output differs from the ready-to-open demo")
        report = json.loads(demo.with_suffix(".json").read_bytes())
        if len(report["accounts"]["records"]) != 73 or len(report["accounts"]["observations"]) != 47:
            raise ValueError("Missing expected civic demo source records")
        parliament = temp / "parliament.html"
        subprocess.run([sys.executable, "tools/build_parliament_case.py", "--out", str(parliament)],
                       cwd=root, env=offline_env, check=True)
        if parliament.read_bytes() != (root / "reports/UK_Parliament_Observatory.html").read_bytes():
            raise ValueError("Clean offline build differs from the ready-to-open Parliament report")
        english = temp / "discovery.html"
        subprocess.run([sys.executable, "tools/build_open_case.py", "--out", str(english)],
                       cwd=root, env=offline_env, check=True)
        if english.read_bytes() != (root / "reports/Open_Narrative_Observatory.html").read_bytes():
            raise ValueError("Clean offline build differs from the English discovery report")
        model = temp / "model.html"
        subprocess.run([sys.executable, "tools/build_model_case.py", "--out", str(model)],
                       cwd=root, env=offline_env, check=True, stdout=subprocess.DEVNULL)
        if model.read_bytes() != (root / "reports/Model_Narrative_Observatory.html").read_bytes():
            raise ValueError("Clean recorded replay differs from the ready-to-open model report")
        results = json.loads((root / "benchmarks/model_evaluation.json").read_bytes())
        for path, digest in {**results["protocol_sha256"], **results["source_sha256"]}.items():
            if path not in RELEASE_FILES or hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
                raise ValueError("The release differs from the evaluated revision of " + path)
        for path, digest in HISTORICAL.items():
            if hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
                raise ValueError("Historical evidence differs from b1279e5 for " + path)
        if run_tests:
            subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], cwd=root, env=env, check=True)
        if browser:
            if (ROOT / "node_modules").is_dir():
                env["NODE_PATH"] = os.pathsep.join(filter(None, (str(ROOT / "node_modules"), env.get("NODE_PATH"))))
            subprocess.run(["node", "tools/validate_account_browser.cjs", str(demo)], cwd=root, env=env, check=True)
            subprocess.run(["node", "tools/validate_real_account_browser.cjs", str(parliament)], cwd=root, env=env, check=True)
            subprocess.run(["node", "tools/validate_open_browser.cjs", str(english)], cwd=root, env=env, check=True)
            subprocess.run(["node", "tools/validate_model_browser.cjs", str(model)], cwd=root, env=env, check=True)
            subprocess.run(["node", "tools/validate_narrative_browser.cjs"], cwd=root, env=env, check=True)
        print(f"Verified {len(entries)} manifest entries, {len(expected)} archive files, Parliament source hashes "
              "and byte-identical offline builds of the civic, Parliament, English discovery and model workspaces.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?", default=ROOT / "dist" / f"Influence_Observatory_v{VERSION}.zip")
    parser.add_argument("--tests", action="store_true", help="Run the complete unittest suite from the extraction")
    parser.add_argument("--browser", action="store_true", help="Run five Chromium suites on the extracted workspaces")
    args = parser.parse_args()
    verify(args.archive, run_tests=args.tests, browser=args.browser)
