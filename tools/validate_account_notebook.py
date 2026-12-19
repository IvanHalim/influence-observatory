"""Execute the complete account lesson in a fresh external Jupyter kernel."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-outputs", action="store_true")
    args = parser.parse_args()
    path = ROOT / "notebooks/Account_Histories_Communities_and_Review.ipynb"
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    client = NotebookClient(notebook, timeout=240, kernel_name="python3",
                            resources={"metadata": {"path": str(path.parent)}})
    client.execute()
    nbformat.validate(notebook)
    code = [cell for cell in notebook.cells if cell.cell_type == "code"]
    if any(cell.execution_count != i or not cell.outputs for i, cell in enumerate(code, 1)):
        raise RuntimeError("Expected sequential execution and recorded output for each code cell")
    if args.write_outputs:
        nbformat.write(notebook, path)
    record = {"status": "passed", "cells": len(code), "execution": "fresh external Jupyter kernel via nbclient",
              "outputs_saved": args.write_outputs, "python": notebook.metadata.language_info.version,
              "nbformat": version("nbformat"), "nbclient": version("nbclient")}
    (ROOT / "benchmarks/account_notebook_validation.json").write_text(json.dumps(record, indent=2) + "\n")
    print(record)


if __name__ == "__main__":
    main()
