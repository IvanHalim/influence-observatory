"""Measure local v0.7 report construction and the same study engine used by the UI."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


ROOT = Path(__file__).resolve().parents[1]
TRIALS = 3
PY_MEMORY = """import tracemalloc
tracemalloc.start()
from influence_observatory.__main__ import main
main()
print(tracemalloc.get_traced_memory()[1])
"""
NODE_MEMORY = """const run = process.argv[1];
require('./' + run);
console.error(process.resourceUsage().maxRSS);
"""


def workload(path):
    """Twelve weeks, six of twelve rotating groups, two updates per active account."""
    start = datetime(2025, 3, 1, tzinfo=timezone.utc)
    with path.open("w", encoding="utf-8", newline="\n") as out:
        for week in range(12):
            for offset in range(6):
                group = (week + offset) % 12
                for member in range(10):
                    for issue, text in enumerate(("I support the park closure.", "The board meets tomorrow.")):
                        stamp = start + timedelta(weeks=week, hours=offset, minutes=15*issue, seconds=member)
                        key = f"{week}-{group}-{issue}"
                        row = dict(post_id=f"{key}-{member}", account_id=str(10*group + member),
                                   timestamp=stamp.isoformat(), language="en",
                                   text=f"{text} District {group} bulletin {week}.",
                                   url=f"https://example.invalid/bulletin/{key}")
                        out.write(json.dumps(row) + "\n")


def invoke(command):
    start = perf_counter()
    completed = subprocess.run(command, cwd=ROOT, capture_output=True)
    seconds = perf_counter() - start
    if completed.returncode:
        raise RuntimeError(completed.stderr.decode())
    return completed, seconds


def measure(directory, large):
    html = directory / "report.html"
    report = html.with_suffix(".json")
    if large:
        workload(directory / "weekly.jsonl")
        source = ["--input", str(directory / "weekly.jsonl"), "--communities", "--namespace", "example"]
    else:
        source = ["--bundle", "data/community_demo/manifest.json"]
    options = [*source, "--methods", "normalized", "url", "--permutations", "19", "--out", str(html)]
    engine = ["influence_observatory/community_export.js", str(report)]
    timings = {"python": [], "node": []}
    previous = None
    for _ in range(TRIALS):
        _, elapsed = invoke([sys.executable, "-m", "influence_observatory", *options])
        timings["python"].append(elapsed)
        saved, elapsed = invoke(["node", *engine])
        timings["node"].append(elapsed)
        if previous is not None and previous != saved.stdout:
            raise ValueError("Study changed between benchmark trials")
        previous = saved.stdout

    study = json.loads(saved.stdout)
    payload = json.loads(report.read_bytes())
    reference = payload["community"]["reference"]
    if reference["status"] != "complete" or study["coverage"]["eligible"] != reference["eligible"]:
        raise ValueError("Study or reference is incomplete")
    if large and (reference["eligible"], reference["accounts"], len(study["snapshots"])) != (1440, 120, 12):
        raise ValueError("Weekly workload changed")
    sizes = dict(html=html.stat().st_size, report_json=report.stat().st_size, study_json=len(saved.stdout))

    # Separate processes keep the tracing cost and extra output out of timed trials.
    python, _ = invoke([sys.executable, "-c", PY_MEMORY, *options])
    node, _ = invoke(["node", "-e", NODE_MEMORY, *engine])
    if node.stdout != saved.stdout:
        raise ValueError("Memory run changed analytical results")
    snapshots = study["snapshots"]
    return dict(
        workload="rotating weekly groups" if large else "community teaching bundle",
        cli=["python", "-m", "influence_observatory", *[s.replace(str(directory), "scratch") for s in options]],
        export=["node", engine[0], "scratch/report.json"],
        records=len(payload["accounts"]["records"]), eligible=reference["eligible"], accounts=reference["accounts"],
        windows=len(snapshots), groups=sum(len(w["groups"]) for w in snapshots),
        edges=sum(len(g["edges"]) for w in snapshots for g in w["groups"]),
        candidate_comparisons={key: value["comparisons"] for key, value in payload["analyses"].items()},
        snapshot_witnesses=study["candidates"], settings=study["settings"], study_run_id=study["run_id"],
        reference=reference, bytes=sizes, elapsed_seconds=timings,
        median_seconds={key: median(samples) for key, samples in timings.items()},
        python_peak_traced_bytes=int(python.stdout.splitlines()[-1]),
        node_peak_rss_kib=int(node.stderr.splitlines()[-1]))


def benchmark():
    info = """const os = require('node:os');
    console.log(JSON.stringify({node:process.version, cpu:os.cpus()[0]?.model,
        logical_cpus:os.cpus().length, ram_bytes:os.totalmem()}));"""
    machine = json.loads(invoke(["node", "-e", info])[0].stdout)
    machine.update(python=platform.python_version(), platform=platform.platform(), architecture=platform.machine())
    with TemporaryDirectory() as folder:
        cases = [measure(Path(folder), large) for large in (False, True)]
    return dict(
        machine=machine, trials=TRIALS,
        timing="Wall seconds per fresh process including startup and file I/O, without browser rendering. "
               "Python builds the offline report and both references. Node exports all snapshots and occurrences.",
        memory="Separate executions. Python tracemalloc peak bytes from before CLI import through export, "
               "excluding native allocations. Node process.resourceUsage().maxRSS in KiB. Do not add these measures.",
        scope="CLI defaults except recorded options. No review links. Scratch paths are temporary. "
              "Window counts and edges include repeated activity across weeks. Reference counts pool the full import.",
        cases=cases)


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
