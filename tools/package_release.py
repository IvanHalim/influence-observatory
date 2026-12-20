"""Build a source ZIP from an explicit release file list; no GitHub writes.

The ZIP and Python source distribution share the allowlist in MANIFEST.in.
New source files must be added deliberately. Symlinks and missing files fail closed.
Manifest hashes describe the LF-normalized UTF-8 bytes stored in the source ZIP.
Git is optional: the extracted ZIP can be repackaged without repository metadata.
"""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.7.1"
SCREENSHOTS = {"docs/images/overview-desktop.png", "docs/images/overview-mobile.png"}
# Preserve original study outputs as the grammar evolves.
HISTORICAL = {
    # v0.6.4 (b1279e5)
    "benchmarks/ez_stance.json": "18cb614aa7a79ae76130b63afcd5db70c80890278f5dc64036e5cd5eaa29dcfe",
    "benchmarks/open_evaluation.json": "5fa5fc046bd2ec73b2a74d9287bef249fa836653af06fb04044904c30334d4f9",
    "benchmarks/open_targets.jsonl": "c9477d1cf07002f5cec0047fc32d28a0297ba48472d8f4477fd9ad4e0349c19f",
    "benchmarks/open_case_cost.json": "f58dccf82a5aa90e99baa0a5c84b995e63c5dcfade5659703d7af07c3963b906",
    "benchmarks/open_notebook_validation.json": "5f0ea8e162864f1a24f1d9af230797477f95f2db17c99fb64d42a715e1ce59bf",
    "benchmarks/open_browser.json": "767eb8c8590e38a73f64ec66c39c46ac074fce6c2ae5110bf1522d9e9c04c279",
    "data/open_case/example_review.json": "c833d7d3dbf2e2fe56720c9a97e6998adede6f004e3d6d151a738e869492b481",
    # v0.6.5 (4a62341)
    "benchmarks/model_evaluation.json": "3ee7c07bb53e0fcfc83e66caab9f24b55df405b70ecfc7c20cdcc417be94f79d",
    "benchmarks/model_browser.json": "8c863f5d4d85438f2a776ea10829bf7745610799dc4be4974aa570657343f5ab",
    "benchmarks/model_notebook_validation.json": "2912a961ea2651526dc8d64a64ed770fbafe238b7d6ea115386842aeff4a90fd",
    "data/open_case/example_review_065.json": "d4e5d682809a50449d8c2c4af5190f77dc75f1550531b93f68cece068919bd5a",
    "data/model_case/recorded.jsonl": "86cfec0f6c7b147464378b189369a9f462e2ca96d5e7fff18760694be4fb0b41",
}


def read_allowlist(path):
    """Accept only literal relative paths. Never expand wildcards in a user's checkout."""
    if path.is_symlink():
        raise ValueError("Release allowlist must not be a symlink")
    lines = [line.split() for line in path.read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    if not lines or lines[0] != ["global-exclude", "*"]:
        raise ValueError("MANIFEST.in must first disable automatic file discovery")
    files = set()
    for directive, *names in lines[1:]:
        if directive != "include" or not names:
            raise ValueError("Only explicit include entries are allowed in MANIFEST.in")
        for name in names:
            if name in files or any(part in {".", ".."} or not re.fullmatch(r"[a-zA-Z0-9._-]+", part)
                                    for part in name.split("/")):
                raise ValueError(f"Invalid or duplicate release path: {name}")
            files.add(name)
    if not {"MANIFEST.in", "MANIFEST.json"} <= files:
        raise ValueError("Both release manifests must be included")
    return tuple(sorted(files - {"MANIFEST.json"}))  # generated after hashing all other files


RELEASE_FILES = read_allowlist(ROOT / "MANIFEST.in")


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
        # PNG headers and compressed data must be preserved byte for byte.
        # All other allowed sources use portable LF endings.
        contents[name] = path.read_bytes() if name in SCREENSHOTS else path.read_text(encoding="utf-8").encode("utf-8")
    return contents


def build_release(root=ROOT):
    root = Path(root)
    destination = root / "dist" / f"Influence_Observatory_v{VERSION}.zip"
    if any(p.is_symlink() for p in (root / "MANIFEST.json", destination.parent, destination)):
        raise ValueError("Release destinations must not be symlinks")
    contents = release_contents(root)
    manifest = {
        "version": VERSION,
        "base_commit": source_base(root),
        "hash_scope": "Source ZIP bytes. LF-normalized UTF-8 for text and original bytes for PNG screenshots.",
        "files": [{"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                  for name, data in sorted(contents.items())],
    }
    encoded = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    (root / "MANIFEST.json").write_bytes(encoded)
    contents["MANIFEST.json"] = encoded
    destination.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, data in sorted(contents.items()):
            entry = zipfile.ZipInfo("influence-observatory/" + name, date_time=(2026, 12, 20, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.create_system = 3  # stable Unix attributes even on Windows
            entry.external_attr = 0o100644 << 16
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
