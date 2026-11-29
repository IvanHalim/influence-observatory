"""Execute every lesson cell in fresh project and standalone IPython processes.

This checks code execution and captured outputs, not Jupyter kernel transport.
Requires IPython (included with Jupyter). nbformat validation is used if present.
"""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "Build_Influence_Observatory_Step_by_Step.ipynb"


def worker(mode, write_outputs):
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output

    sys.path.insert(0, str(Path.cwd()))
    notebook = json.loads(NOTEBOOK.read_text())
    shell = InteractiveShell.instance()
    code_count = 0
    text_log = []
    for index, cell in enumerate(notebook["cells"]):
        if cell["cell_type"] != "code":
            continue
        with capture_output() as captured:
            result = shell.run_cell(cell["source"], store_history=True)
        error = result.error_before_exec or result.error_in_exec
        if error:
            raise RuntimeError(f"Cell {index+1} failed: {error}\n{captured.stdout}\n{captured.stderr}")
        code_count += 1
        cell["execution_count"] = code_count
        cell["outputs"] = []
        for name, value in (("stdout", captured.stdout), ("stderr", captured.stderr)):
            if value:
                cell["outputs"].append({"output_type":"stream", "name":name, "text":value})
                text_log.append(value)
        for output in captured.outputs:
            cell["outputs"].append({"output_type":"display_data", "data":output.data,
                                    "metadata":output.metadata})
    expected = "Package cross-check passed" if mode == "project" else "Standalone notebook:"
    assert expected in "\n".join(text_log), f"Missing expected path: {expected}"
    assert (Path.cwd()/"notebook_output"/"Notebook_Explorer.html").exists()
    assert shell.user_ns["evaluation"]["true_positive_pairs"] == 21
    # Verify the embedding boundary with hostile data without editing the lesson.
    app_source = shell.user_ns["app_template"]
    hostile = {"title":"</script><script>bad()</script>", "posts":[], "evidence":[]}
    encoded = json.dumps(hostile).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    assert "</script><script>bad()" not in app_source.replace("__DATA__", encoded)
    schema = "not installed"
    try:
        import nbformat
    except ImportError:
        pass
    else:
        nbformat.validate(nbformat.from_dict(notebook))
        schema = "passed"
    if write_outputs:
        NOTEBOOK.write_text(json.dumps(notebook, indent=1, ensure_ascii=False)+"\n")
    return {"mode":mode, "status":"passed", "code_cells":code_count,
            "explanation_cells":sum(c["cell_type"]=="markdown" for c in notebook["cells"]),
            "svg_outputs":sum("image/svg+xml" in o.get("data",{}) for c in notebook["cells"]
                              for o in c.get("outputs",[])),
            "schema_validation":schema, "python_version":sys.version.split()[0],
            "execution":"Fresh IPython process; no Jupyter server or kernel-transport test"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-outputs", action="store_true")
    parser.add_argument("--worker", choices=("project","standalone"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.worker,args.write_outputs)))
        return
    records=[]
    with tempfile.TemporaryDirectory(prefix="observatory_standalone_") as directory:
        for mode,cwd in (("project",ROOT),("standalone",Path(directory))):
            command=[sys.executable,str(Path(__file__).resolve()),"--worker",mode]
            if mode=="project" and args.write_outputs:
                command.append("--write-outputs")
            result=subprocess.run(command,cwd=cwd,capture_output=True,text=True,timeout=120)
            if result.returncode:
                raise RuntimeError(f"{mode}: {result.stdout}\n{result.stderr}")
            records.append(json.loads(result.stdout))
            print(f"{mode}: {records[-1]['code_cells']} code cells passed.",flush=True)
    destination=ROOT/"benchmarks"/"notebook_validation.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(records,indent=2)+"\n")


if __name__ == "__main__":
    main()
