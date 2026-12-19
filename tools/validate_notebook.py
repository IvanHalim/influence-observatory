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
NOTEBOOK = ROOT / "notebooks/Build_Influence_Observatory_Step_by_Step.ipynb"


def worker(mode, write_outputs, inprocess=False):
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output

    sys.path.insert(0, str(Path.cwd()))
    notebook = json.loads(NOTEBOOK.read_text())
    manager = client = None
    if inprocess:
        from ipykernel.inprocess.manager import InProcessKernelManager
        manager = InProcessKernelManager()
        manager.start_kernel()
        client = manager.client()
        client.start_channels()
        shell = manager.kernel.shell
    else:
        shell = InteractiveShell.instance()
    code_count = 0
    text_log = []
    for index, cell in enumerate(notebook["cells"]):
        if cell["cell_type"] != "code":
            continue
        if inprocess:
            import nbformat
            message_id = client.execute(cell["source"], store_history=True)
            collected = []
            while True:
                message = client.get_iopub_msg(timeout=180)
                if message.get("parent_header", {}).get("msg_id") not in (None, message_id):
                    continue
                kind, content = message["msg_type"], message["content"]
                if kind == "error":
                    raise RuntimeError(f"Cell {index+1} failed: {content}")
                if kind == "status" and content["execution_state"] == "idle":
                    break
                if kind in {"stream", "display_data", "execute_result"}:
                    collected.append(dict(nbformat.v4.output_from_msg(message)))
            code_count += 1
            cell["execution_count"], cell["outputs"] = code_count, collected
            text_log.extend(o["text"] for o in collected if o["output_type"] == "stream")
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
    assert expected in "\n".join(text_log), f"Missing expected path: {expected}; output tail: {text_log[-6:]}"
    assert (Path.cwd()/"notebook_output"/"Notebook_Explorer.html").exists()
    assert shell.user_ns["evaluation"]["true_positive_pairs"] == 21
    assert shell.user_ns["content_evaluation"]["false_positive_pairs"] > 0
    assert (Path.cwd()/"notebook_output"/"Notebook_Explorer_v03.html").exists()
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
    if manager:
        client.stop_channels()
        manager.shutdown_kernel()
    return {"mode":mode, "status":"passed", "code_cells":code_count,
            "explanation_cells":sum(c["cell_type"]=="markdown" for c in notebook["cells"]),
            "svg_outputs":sum("image/svg+xml" in o.get("data",{}) for c in notebook["cells"]
                              for o in c.get("outputs",[])),
            "schema_validation":schema, "python_version":sys.version.split()[0],
            "execution":("Fresh process with Jupyter InProcessKernelManager; execute_request/IOPub messages; no socket transport" if inprocess
                         else "Fresh IPython process; no Jupyter server or kernel-transport test")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-outputs", action="store_true")
    parser.add_argument("--kernel", action="store_true", help="Use Jupyter's in-process kernel protocol in fresh worker processes (no sockets required)")
    parser.add_argument("--kernel-transport", action="store_true", help="Additionally test external Jupyter kernel IPC transport (environment must permit local sockets)")
    parser.add_argument("--worker", choices=("project","standalone"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.worker,args.write_outputs,args.kernel)))
        return
    records=[]
    with tempfile.TemporaryDirectory(prefix="observatory_standalone_") as directory:
        for mode,cwd in (("project",ROOT),("standalone",Path(directory))):
            command=[sys.executable,str(Path(__file__).resolve()),"--worker",mode]
            if args.kernel:
                command.append("--kernel")
            if mode=="project" and args.write_outputs:
                command.append("--write-outputs")
            result=subprocess.run(command,cwd=cwd,capture_output=True,text=True,timeout=120)
            if result.returncode:
                raise RuntimeError(f"{mode}: {result.stdout}\n{result.stderr}")
            records.append(json.loads(result.stdout))
            print(f"{mode}: {records[-1]['code_cells']} code cells passed.",flush=True)
        if args.kernel_transport:
            import nbformat
            from nbclient import NotebookClient
            from jupyter_client import KernelManager
            from jupyter_client.kernelspec import KernelSpecManager
            kernels = Path(directory)/"kernels"
            spec_dir = kernels/"observatory-validation"
            spec_dir.mkdir(parents=True)
            (spec_dir/"kernel.json").write_text(json.dumps({
                "argv":[sys.executable,"-m","ipykernel_launcher","-f","{connection_file}"],
                "display_name":"Observatory validation", "language":"python"}))
            for mode,cwd in (("project",ROOT),("standalone",Path(directory))):
                notebook = nbformat.read(NOTEBOOK, as_version=4)
                km = KernelManager(kernel_name="observatory-validation", transport="ipc",
                                   ip=str(Path(directory)/f"{mode}-kernel"),
                                   kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(kernels)]))
                client = NotebookClient(notebook, km=km, timeout=180, resources={"metadata":{"path":str(cwd)}})
                client.execute(cwd=str(cwd))
                outputs = "\n".join(str(o.get("text", "")) for c in notebook.cells for o in c.get("outputs",[]))
                assert ("v0.3 package/notebook full-evidence parity passed" if mode=="project" else "Standalone v0.3 implementations") in outputs
                nbformat.validate(notebook)
                if mode=="project" and args.write_outputs:
                    nbformat.write(notebook, NOTEBOOK)
                records.append({"mode":mode,"status":"passed","execution":"Fresh Jupyter kernel via nbclient",
                                "code_cells":sum(c.cell_type=="code" for c in notebook.cells),
                                "schema_validation":"passed","python_version":sys.version.split()[0]})
                print(f"{mode}: real Jupyter kernel passed.",flush=True)
    destination=ROOT/"benchmarks"/"notebook_validation.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(records,indent=2)+"\n")


if __name__ == "__main__":
    main()
