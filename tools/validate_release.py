"""Verify the source ZIP and rebuild five offline workspaces in a clean directory."""
import argparse
from email.parser import BytesHeaderParser
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile

if __package__:
    from .package_release import HISTORICAL, RELEASE_FILES, ROOT, VERSION
else:
    from package_release import HISTORICAL, RELEASE_FILES, ROOT, VERSION


def verify_packages(directory, root):
    """Check Python distributions against the freshly verified source ZIP."""
    def check_members(kind, names, expected, read, metadata):
        if len(names) != len(expected) or set(names) != expected:
            raise ValueError(f"{kind} has missing, extra or duplicate members: {set(names) ^ expected}")
        headers = BytesHeaderParser().parsebytes(read(metadata))
        if headers["Name"] != "influence-observatory" or headers["Version"] != VERSION:
            raise ValueError(f"Unexpected {kind} metadata")
        for path in expected.intersection((*RELEASE_FILES, "MANIFEST.json")):
            data = read(path)
            if not path.endswith(".png"):
                data = data.replace(b"\r\n", b"\n")
            if data != (root / path).read_bytes():
                raise ValueError(f"{kind} differs from the source ZIP: {path}")
        print(f"Verified {kind} metadata and {len(names)} files.")

    # A source distribution includes three setuptools-generated files.
    sources = list(directory.glob(f"influence[-_]observatory-{VERSION}.tar.gz"))
    if len(sources) != 1:
        raise ValueError(f"Expected one v{VERSION} source distribution in {directory}")
    sdist = sources[0]
    prefix = sdist.name.removesuffix(".tar.gz") + "/"
    with tarfile.open(sdist) as bundle:
        members = [m for m in bundle if not m.isdir()]
        if any(not m.isfile() or not m.name.startswith(prefix) for m in members):
            raise ValueError("Unexpected source distribution member")
        expected = {*RELEASE_FILES, "MANIFEST.json", "PKG-INFO", "setup.cfg",
                    "influence_observatory.egg-info/SOURCES.txt"}
        check_members("sdist", [m.name.removeprefix(prefix) for m in members], expected,
                      lambda name: bundle.extractfile(prefix + name).read(), "PKG-INFO")

    # The wheel should contain only the runnable package and Python metadata.
    name = f"influence_observatory-{VERSION}"
    info = name + ".dist-info/"
    with zipfile.ZipFile(directory / (name + "-py3-none-any.whl")) as bundle:
        expected = {path for path in RELEASE_FILES if path.startswith("influence_observatory/")}
        expected.update(info + key for key in ("METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD"))
        check_members("wheel", bundle.namelist(), expected, bundle.read, info + "METADATA")


def verify_parliament_sources(root):
    directory = root / "data" / "parliament_bluesky"
    card = json.loads((directory / "source.json").read_bytes())
    required = {"posts.jsonl", "observations.jsonl", "provenance.json"}
    if set(card["files"]) != required:
        raise ValueError("Parliament source card differs from the expected input inventory")
    for name in required:
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != card["files"][name]["sha256"]:
            raise ValueError("Parliament source card hash mismatch for " + name)


def verify(archive, *, run_tests=False, browser=False, packages=None):
    with tempfile.TemporaryDirectory(prefix="observatory-v07-release-") as tmp:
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
        if packages is not None:
            verify_packages(packages, root)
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
        harbour = temp / "harbour.html"
        for case in ("harbour", "parliament"):
            saved = temp / (case + "_study.json")
            target = harbour if case == "harbour" else temp / "parliament_communities.html"
            command = [sys.executable, "tools/build_community_case.py", "--out", str(target)]
            if case == "parliament":
                command.append("--parliament")
            if run_tests or browser:
                command.extend(["--study", str(saved)])
            subprocess.run(command, cwd=root, env=offline_env, check=True)
            if case == "harbour" and target.read_bytes() != (root / "reports/Community_Observatory.html").read_bytes():
                raise ValueError("Clean offline community report differs from the shipped report")
            if (run_tests or browser) and saved.read_bytes() != (root / "benchmarks" / saved.name).read_bytes():
                raise ValueError("Saved community analysis differs from replay for " + case)
        for path, digest in HISTORICAL.items():
            if hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
                raise ValueError("Historical evidence changed: " + path)
        # The model study remains frozen at 4a62341. Only revised open-en and
        # CSV import sources use hashes from the v0.6.6 regression inventory.
        results = json.loads((root / "benchmarks/model_evaluation.json").read_bytes())
        regression = json.loads((root / "benchmarks/open_regression_066.json").read_bytes())
        hashes = {**results["protocol_sha256"], **results["source_sha256"]}
        changed = {"influence_observatory/open_analysis.py", "influence_observatory/open_english.py",
                   "influence_observatory/ingest.py"}
        if regression["baseline_source_changes"] != {path: hashes[path] for path in changed}:
            raise ValueError("Regression baseline differs from the frozen study")
        for path in changed:
            hashes[path] = regression["source_sha256"][path]
        for path, digest in (*hashes.items(), *regression["protocol_sha256"].items(),
                             *regression["source_sha256"].items()):
            if path not in RELEASE_FILES or hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
                raise ValueError("The release differs from the evaluated revision of " + path)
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
            subprocess.run(["node", "tools/validate_community_browser.cjs", str(harbour)], cwd=root, env=env, check=True)
            subprocess.run(["node", "tools/validate_quick_browser.cjs"], cwd=root, env=env, check=True)
        print(f"Verified {len(entries)} manifest entries, {len(expected)} archive files, Parliament source hashes "
              "and byte-identical offline builds of the civic, Parliament, English discovery, model and community workspaces.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?", default=ROOT / "dist" / f"Influence_Observatory_v{VERSION}.zip")
    parser.add_argument("--tests", action="store_true", help="Run the complete unittest suite from the extraction")
    parser.add_argument("--browser", action="store_true", help="Run seven Chromium suites on the extracted workspaces")
    parser.add_argument("--packages", type=Path, metavar="DIR", help="Check the sdist and wheel in DIR against the ZIP")
    args = parser.parse_args()
    verify(args.archive, run_tests=args.tests, browser=args.browser, packages=args.packages)
