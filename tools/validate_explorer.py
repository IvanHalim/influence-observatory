"""Browser interaction checks; requires Playwright and an installed Chromium.

python tools/validate_explorer.py
Optional environment: OBSERVATORY_BROWSER_CONFIG points to a JSON object with
`executable_path` and `args` for an existing test browser. No network is used by
the exported app. Screenshots are optional and never placed in the project bundle.
"""

import argparse
import csv
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from influence_observatory.core import Post, parse_timestamp, score_pairs
from influence_observatory.demo import make_demo
from influence_observatory.report import build_payload, save_report


def main():
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    options = {"headless": True}
    if os.environ.get("OBSERVATORY_BROWSER_CONFIG"):
        options.update(json.loads(Path(os.environ["OBSERVATORY_BROWSER_CONFIG"]).read_text()))
    checks = []
    posts, truth = make_demo()
    payload = build_payload(posts, truth=truth, repeats=31)
    with tempfile.TemporaryDirectory(prefix="observatory_ui_") as temp, sync_playwright() as p:
        temp = Path(temp)
        report = save_report(payload, temp/"report.html")
        browser = p.chromium.launch(**options)
        context = browser.new_context(viewport={"width":1440,"height":1100}, accept_downloads=True)
        page = context.new_page()
        errors, remote_requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: remote_requests.append(request.url)
                if request.url.startswith(("http:","https:")) else None)
        page.goto(report.as_uri())
        assert page.locator("#postCount").inner_text() == "553"
        assert page.locator("#pairCount").inner_text() == "21"
        assert page.locator("#groupCount").inner_text() == "2"
        checks.append("default dataset metrics and components")

        # Compare actual browser-selected pairs to the Python scorer, not just counts.
        configurations = 0
        for signal in ("url", "text"):
            for window in (0,5,60,300):
                for minimum in (1,3,9):
                    page.evaluate("""([signal,seconds,minimum])=>{
                        document.getElementById('signal').value=signal;
                        document.getElementById('window').value=seconds;
                        document.getElementById('threshold').value=minimum;
                        document.getElementById('threshold').dispatchEvent(new Event('input'));
                    }""", [signal,window,minimum])
                    actual = page.evaluate("currentEdges.map(e=>[e.a,e.b,e.shared_objects])")
                    expected = [[e["a"],e["b"],e["shared_objects"]]
                                for e in score_pairs(payload["signals"][signal],minimum,window)]
                    assert actual == expected, (signal,window,minimum)
                    assert page.locator("#observedBaseline").inner_text()=="21"
                    configurations += 1
        checks.append(f"Python/JavaScript agreement across {configurations} settings; fixed reference unchanged")
        page.select_option("#signal","url")
        page.locator("#window").fill("60")
        page.locator("#threshold").fill("3")
        page.locator("#pairSearch").fill("acct_037")
        assert page.locator("#pairs button").count() == 3
        assert page.locator("#pairCount").inner_text() == "21"
        page.locator("#pairs button").first.click()
        assert "acct_037" in page.locator("#pairTitle").inner_text()
        page.select_option("#witness","2")
        selected = page.evaluate("currentEdges.find(e=>pairKey(e)===selectedKey).evidence[2]")
        evidence_text = page.locator("#evidence").inner_text()
        assert selected["post_a"] in evidence_text and selected["post_b"] in evidence_text
        checks.append("pair filtering, selection and source-post evidence")
        page.locator("#network [data-edge]").first.focus()
        page.keyboard.press("Enter")
        assert "acct_031" in page.locator("#pairTitle").inner_text()
        page.locator("#network [data-node]").first.focus()
        page.keyboard.press("Enter")
        assert page.locator("#pairSearch").input_value()
        checks.append("keyboard interaction on graph edges and nodes")

        with page.expect_download() as download:
            page.locator("#download").click()
        destination = temp/"pairs.csv"
        download.value.save_as(destination)
        with destination.open(newline="") as stream:
            exported = list(csv.DictReader(stream))
        assert len(exported)==21
        assert all(row["window_seconds"]=="60" for row in exported)
        assert all(row["source_post_ids"] for row in exported)
        checks.append("CSV exports all selected pairs and evidence IDs")
        page.locator("#threshold").fill("12")
        assert page.locator("#pairCount").inner_text()=="0"
        assert page.locator("#download").is_disabled()
        assert "No pair selected" in page.locator("#pairTitle").inner_text()
        checks.append("empty results and disabled export")
        page.locator("#csvHelp").click()
        assert page.locator("#csvDialog").is_visible()
        page.keyboard.press("Escape")
        assert not page.locator("#csvDialog").is_visible()
        checks.append("CSV instructions dialog and keyboard dismissal")

        page.goto(report.as_uri())
        if args.screenshots:
            args.screenshots.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=str(args.screenshots/"desktop.png"),full_page=True)
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        assert page.locator("#signal").is_visible()
        page.select_option("#signal","text")
        assert page.locator("#pairCount").inner_text()=="21"
        if args.screenshots:
            page.screenshot(path=str(args.screenshots/"mobile.png"),full_page=True)
        checks.append("390px mobile layout without horizontal overflow; controls remain functional")

        # Imported hostile text is rendered as text, including in evidence and titles.
        malicious=[]
        stamp=parse_timestamp("2026-01-01T00:00:00Z")
        for index in range(3):
            for account in ['<img src=x onerror="window.__xss__=1">','B']:
                malicious.append(Post(str(len(malicious)),account,stamp,
                    '</script><script>window.__xss__=1</script>',f'https://example.org/{index}'))
        hostile=save_report(build_payload(malicious,title='<img src=x onerror="window.__xss__=1">',repeats=1),temp/"hostile.html")
        page.goto(hostile.as_uri())
        assert page.evaluate("typeof window.__xss__") == "undefined"
        assert page.locator("#evidence img").count()==0
        assert "</script>" in page.locator("#evidence").inner_text()
        assert "IMPORTED DATA" in page.locator("#dataBadge").inner_text()
        checks.append("imported text remains inert; imported mode has no synthetic labels")

        lesson_app=ROOT/"notebook_output"/"Notebook_Explorer.html"
        if lesson_app.exists():
            page.goto(lesson_app.as_uri())
            assert "21 pairs" in page.locator("#count").inner_text()
            page.locator("#minimum").fill("9")
            assert "0 pairs" in page.locator("#count").inner_text()
            page.locator("#window").fill("999")
            assert "Use a window" in page.locator("#count").inner_text()
            checks.append("notebook-built standalone application and input validation")
        assert not errors, errors
        assert not remote_requests, remote_requests
        checks.append("no JavaScript errors or automatic HTTP requests")
        browser.close()
    result={"status":"passed", "engine":"Chromium via Playwright", "checks":checks,
            "scorer_configurations":configurations, "viewports":[[1440,1100],[390,844]],
            "javascript_errors":errors, "automatic_http_requests":remote_requests}
    (ROOT/"benchmarks"/"browser_validation.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
