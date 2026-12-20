"""Execute either narrative lesson in a fresh external Jupyter kernel."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import sys

from nbclient import NotebookClient
import nbformat

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks/Narrative_Intelligence_and_Review.ipynb"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-outputs", action="store_true")
    parser.add_argument("--open-en", action="store_true", help="Run the English discovery lesson")
    args = parser.parse_args()
    path = ROOT / "notebooks/Discovering_English_Issues.ipynb" if args.open_en else NOTEBOOK
    nb = nbformat.read(path, as_version=4)
    nbformat.validate(nb)
    for cell in nb.cells:
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None
    client = NotebookClient(nb, timeout=180, kernel_name="python3", record_timing=False,
                            resources={"metadata": {"path": str(path.parent)}})
    client.execute()
    nbformat.validate(nb)
    code = [c for c in nb.cells if c.cell_type == "code"]
    if any(not c.outputs or c.execution_count != i for i, c in enumerate(code, 1)):
        raise ValueError("Missing sequential kernel results")
    if args.write_outputs:
        nbformat.write(nb, path)
    report = {"outcome": "pass", "execution": "fresh external Jupyter Python kernel via nbclient",
              "code_cells": len(code), "schema": f"{nb.nbformat}.{nb.nbformat_minor}",
              "kernel_python": nb.metadata["language_info"]["version"],
              "runner_python": sys.version.split()[0], "nbclient": version("nbclient"),
              "nbformat": version("nbformat"), "outputs_saved": args.write_outputs}
    # The v0.6.5 model notebook result is part of the frozen study.
    output = ROOT / ("outputs/model_notebook_validation.json" if args.open_en
                     else "benchmarks/narrative_notebook_validation.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
