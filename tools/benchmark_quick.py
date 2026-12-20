"""Time two fictional CSV files through the real loopback application and compare evidence."""

import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from http.client import HTTPConnection
from io import StringIO
import json
import os
from pathlib import Path
import platform
import signal
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from influence_observatory import __version__


TRIALS = 3
POLL = 0.02


def bulletins():
    """Five local notices a day with an exact copy, an edit and an independent post."""
    notices = [
        "The north tram stops outside the museum at platform",
        "Please collect garden tools behind the greenhouse at shed",
        "New bakery volunteers can register by the market at stall",
        "Children can borrow a telescope from the library at counter",
        "Supplies for the school art fair are waiting in room",
        "Our morning ferry leaves from the west pier at berth",
        "Return reusable water bottles to the stadium at gate",
        "The bicycle repair workshop has spare helmets in locker",
        "Please park delivery vans for the concert in bay",
        "Handmade blankets for the animal shelter are in box",
    ]
    stream = StringIO()
    out = csv.writer(stream, lineterminator="\n")
    out.writerow(["id", "username", "created_at", "body", "link", "language"])
    start = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)
    for day in range(60):
        for slot in range(5):
            batch = day * 5 + slot
            text = f"{notices[batch % len(notices)]} {batch + 1}."
            variants = [text, text, text[:-1] + " today.", f"Diary {batch + 1}. A note from {1001+batch}."]
            for i, message in enumerate(variants):
                row = batch * 4 + i
                when = start + timedelta(days=day, hours=slot * 2, minutes=i * 3)
                url = f"https://example.invalid/notices/{batch}" if i < 2 else ""
                out.writerow([f"p{row}", f"reader{row % 60}", when.isoformat(), message, url, "en"])
    return stream.getvalue().encode("utf-8")


def request(base, route, body=None):
    with_body = body is not None
    headers = {"Origin": f"http://{base.netloc}", "X-Session": base.path.strip("/"),
               "Content-Type": "application/json"}
    conn = HTTPConnection("127.0.0.1", base.port, timeout=30)
    try:
        conn.request("POST" if with_body else "GET", base.path + route,
                     json.dumps(body) if with_body else None, headers)
        response = conn.getresponse()
        if not 200 <= response.status < 300:
            raise RuntimeError(f"Local request failed with HTTP {response.status}")
        return json.loads(response.read())
    finally:
        conn.close()


def retrieve(base, start, options=None):
    job = None
    if options is not None:
        previous = request(base, "status")
        job = request(base, "run?job=" + str(previous["job"]), options)["job"]
    while perf_counter() - start < 90:
        state = request(base, "status")
        if state["state"] == "ready" and (job is None or state["job"] == job):
            ready = perf_counter()
            result = request(base, "result?run=" + str(state["run"]))
            return result, ready - start, perf_counter() - start
        if state["state"] not in ("idle", "reading", "analyzing"):
            raise RuntimeError(f"Application returned {state['state']}: {state.get('message')}")
        sleep(POLL)
    raise TimeoutError("No completed analysis within 90 seconds")


def trial(path):
    command = [sys.executable, "-m", "influence_observatory", "analyze", str(path), "--no-open"]
    start = perf_counter()
    process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, text=True)
    try:
        prefix, _, url = process.stdout.readline().strip().partition(" ")
        base = urlsplit(url)
        if prefix != "Open" or base.scheme != "http" or base.hostname != "127.0.0.1" or not base.port:
            raise RuntimeError("Expected a loopback URL on startup")
        startup = perf_counter() - start
        first, ready, received = retrieve(base, start)
        repeat, _, quick = retrieve(base, perf_counter(), {"full": False})
        full, _, deeper = retrieve(base, perf_counter(), {"full": True})
        if repeat["summary"] != first["summary"] or first["run"]["id"] != repeat["run"]["id"]:
            raise ValueError("Repeated quick run changed its findings")
        timings = dict(url=startup, first_ready=ready, first_result=received,
                       quick_rerun=quick, deeper_rerun=deeper)
        return timings, compare(first, full)
    finally:
        if process.poll() is None:
            if os.name == "posix":
                process.send_signal(signal.SIGINT)
            else:
                process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        process.stdout.close()


def inspect(result):
    # Read the embedded data the existing visual workspace uses. Do not rescore.
    marker = '<script id="observatory-data" type="application/json">'
    report = json.loads(result["advanced"].split(marker, 1)[1].split("</script>", 1)[0])
    layers = report["analyses"]
    witnesses = {method: {tuple(sorted((e["post_a"], e["post_b"]))) for e in layer["evidence"]}
                 for method, layer in layers.items()}
    overview = result["summary"]
    run = report["overview"]
    if run != result["run"] or run["analysis"]["omitted"]:
        raise ValueError("Embedded workspace lost methods or has a different scope")
    stats = dict(run_id=run["id"], sampled=result["preview"]["sampled"], input_rows=result["preview"]["total"],
                 selected_rows=result["preview"]["selected"], posts=overview["posts"],
                 accounts=overview["accounts"], days=len(overview["days"]),
                 repeated_wordings=len(overview["wording"]), repeated_links=len(overview["links"]),
                 eligible=overview["eligible"], methods=list(layers), score=report["scope"]["minimum_similarity"],
                 max_gap_seconds=report["scope"]["max_window_seconds"],
                 candidates={k: v["comparisons"] for k, v in layers.items()},
                 post_pairs={k: len(v) for k, v in witnesses.items()},
                 reference=report["community"]["reference"]["status"],
                 candidate_limit=run["analysis"]["comparison_limit"])
    return stats, witnesses


def compare(first, full):
    quick, left = inspect(first)
    deeper, right = inspect(full)
    selected = set(first["summary"]["ids"])
    if (not selected <= set(full["summary"]["ids"]) or first["preview"]["mapping"] != full["preview"]["mapping"]
            or first["preview"]["source_sha256"] != full["preview"]["source_sha256"]):
        raise ValueError("Deeper run lost sample rows")

    def included(pair):
        return all(p in selected for p in pair)

    for method in ("normalized", "url"):
        if left[method] != {p for p in right[method] if included(p)}:
            raise ValueError(f"{method} evidence differs inside the same scope")
    quick_pairs = left["normalized"] | left["url"]
    all_pairs = right["normalized"] | right["url"] | right["jaccard"] | right["tfidf"]
    extra = all_pairs - quick_pairs
    return dict(quick=quick, deeper=deeper, quick_union=len(quick_pairs), deeper_union=len(all_pairs),
                extra_inside_quick_rows=sum(included(p) for p in extra),
                extra_outside_quick_rows=sum(not included(p) for p in extra))


def measure(path):
    data = path.read_bytes()
    times = []
    prior = None
    for _ in range(TRIALS):
        elapsed, observation = trial(path)
        if prior is not None and prior != observation:
            raise ValueError("Findings changed between trials")
        prior = observation
        times.append(elapsed)
    if path.read_bytes() != data:
        raise ValueError("Input changed during the benchmark")
    return dict(file=path.name, bytes=len(data), sha256=sha256(data).hexdigest(), observations=prior,
                seconds=times, median_seconds={k: median(t[k] for t in times) for k in times[0]})


def main():
    from influence_observatory.quick_report import example

    hardware = dict(system=platform.platform(), architecture=platform.machine(), cores=os.cpu_count(),
                    cpu=platform.processor(), python=platform.python_version())
    if sys.platform == "darwin":
        hardware["cpu"], ram = subprocess.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string", "hw.memsize"], text=True).strip().splitlines()
        hardware["ram_bytes"] = int(ram)
    with TemporaryDirectory() as tmp:
        raw, name = example()
        cases = []
        for source, payload in [(name, raw), ("Fictional notices – 60 days.csv", bulletins())]:
            path = Path(tmp) / source
            path.write_bytes(payload)
            cases.append(measure(path))
    print(json.dumps(dict(version=__version__, machine=hardware, trials=TRIALS, poll_seconds=POLL,
                          command="python -m influence_observatory analyze FILE --no-open",
                          stages="Seconds from launch to printed URL, first ready status and first decoded result. "
                                 "Rerun times start before requesting a new job and include result retrieval. "
                                 "All stages exclude browser rendering.", cases=cases), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
