"""Execute the v0.5 notebook in a fresh external Jupyter kernel; optionally retain outputs."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import sys

from nbclient import NotebookClient
import nbformat

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "Narrative_Intelligence_and_Review.ipynb"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-outputs", action="store_true")
    args = parser.parse_args()
    nb = nbformat.read(NOTEBOOK, as_version=4)
    nbformat.validate(nb)
    client = NotebookClient(nb, timeout=180, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}})
    client.execute()
    nbformat.validate(nb)
    code = [c for c in nb.cells if c.cell_type == "code"]
    if any(not c.outputs or c.execution_count != i for i, c in enumerate(code, 1)):
        raise ValueError("Missing sequential kernel results")
    if args.write_outputs:
        nbformat.write(nb, NOTEBOOK)
    report = {"outcome": "pass", "execution": "fresh external Jupyter Python kernel via nbclient",
              "code_cells": len(code), "schema": f"{nb.nbformat}.{nb.nbformat_minor}",
              "kernel_python": nb.metadata["language_info"]["version"],
              "runner_python": sys.version.split()[0], "nbclient": version("nbclient"),
              "nbformat": version("nbformat"), "outputs_saved": args.write_outputs}
    (ROOT / "benchmarks/narrative_notebook_validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    main()
