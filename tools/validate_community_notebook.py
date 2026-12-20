"""Validate and execute the community investigation in a fresh local kernel."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys

from nbclient import NotebookClient
import nbformat

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks/Communities_Claims_and_Context.ipynb"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-outputs", action="store_true", help="Save fresh cell results in the lesson")
    args = parser.parse_args()
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    nbformat.validate(notebook)
    code = [cell for cell in notebook.cells if cell.cell_type == "code"]
    for cell in code:
        cell.outputs = []
        cell.execution_count = None
    # Kernel timing can split consecutive prints into different stdout messages.
    NotebookClient(notebook, timeout=180, kernel_name="python3", record_timing=False, coalesce_streams=True,
                   resources={"metadata": {"path": str(NOTEBOOK.parent)}}).execute()
    nbformat.validate(notebook)
    if not code or any(not c.outputs or c.execution_count != i for i, c in enumerate(code, 1)):
        raise ValueError("Missing sequential kernel results")
    if args.write_outputs:
        nbformat.write(notebook, NOTEBOOK)
    report = {"outcome": "pass", "execution": "fresh external Jupyter Python kernel via nbclient",
              "code_cells": len(code), "schema": f"{notebook.nbformat}.{notebook.nbformat_minor}",
              "kernel_python": notebook.metadata["language_info"]["version"],
              "runner_python": sys.version.split()[0], "nbclient": version("nbclient"),
              "node": subprocess.check_output(["node", "--version"], text=True).strip(),
              "nbformat": version("nbformat"), "outputs_saved": args.write_outputs}
    output = ROOT / "benchmarks/community_notebook_validation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
