# v0.7.1 release checks · 20 December 2026

The starting point was the completed local [v0.7.0 tree](V07_VALIDATION_REPORT.md) over commit `4a62341d741996eb99c21b5beec6359871c6d353`. All 250 baseline tests passed. This update adds a CSV entry point, an overview and an offline wrapper around the existing visual workspace. The [v0.7 data contract](../DATASET_CONTRACT.md), legacy CLI defaults, recorded studies and Social Confluence collection boundary remain in place.

## First use

This was an internal walkthrough with deterministic fictional data. No independent user study was conducted.

1. From a clean Python environment outside the checkout, open a CSV with a path containing spaces, accented letters and Japanese characters. The installed command supplies the same private loopback address to the terminal and the browser. The test redirects the Python browser handoff to an isolated Chrome session. The no-path and module runs use `--no-open` and the printed address.
2. Drop a file, then try the built-in example in a fresh session. The [desktop](../images/overview-desktop.png) and [390-pixel](../images/overview-mobile.png) captures show 49 posts from 12 accounts across seven active days. The chart and three findings fit side by side at 1,360 pixels and stack on the narrow screen. The save action stays above the chart. Inspection found no clipped controls or overlapping labels in these captures.
3. Open the busiest day by keyboard, then check the repeated message and link. May 7 has 15 posts. Six posts repeat the highlighted announcement and nine share the highlighted link. The browser test pages through all three sets of original texts and compares them with the saved record IDs. The date list offers an alternative to the chart.
4. Download the HTML and separately export a narrative review. Stop the service, open the downloaded file with network access disabled and repeat the evidence checks. The embedded advanced workspace opens, restores the compatible review and returns to the overview.

## Checks and results

| Check | Observed result |
| --- | --- |
| [CSV adapter](../../tests/test_quick.py) and [report binding](../../tests/test_quick_workflow.py) | Aliases, ambiguous and ignored roles, duplicate headers, several separators, strict decoding, Unicode, embedded line breaks, timestamp precision, partial records and conflicting IDs passed. Identical effective mappings preserved compatible reviews. A changed account mapping changed the narrative run identity. |
| [Session tests](../../tests/test_local_app.py) | Different live servers obtained separate ports and keys. Wrong hosts, origins, tokens, paths and oversized requests were rejected. Cancellation, Ctrl+C, an unavailable browser and a simulated storage permission failure were exercised. |
| [Browser workflow](../../tools/validate_quick_browser.cjs) | File selection, drag and drop, a 20,000-character post, a hostile filename and text, column reassignment, time zone correction, cancellation, retry and refresh passed. No JavaScript errors or automatic off-machine HTTP requests were observed. |
| Scope and recomputation | The first 500 of 540 rows produced 250 repeated wordings. The fuller run used the same source digest and columns and found 270 across 540 rows. The run and narrative identities changed. The earlier download still showed its sample offline. The empty first 500 of a 501-row file offered a full retry that found the one usable post. |
| Dense input | For 450 simultaneous matching posts, the quick overview kept the group and disclosed the omitted comparison. The deeper attempt exceeded its budget, left the previous report downloadable and succeeded after selecting only the URL method. |
| Advanced regressions | The explorer matched Python across 192 scorer configurations. The review DOM checks passed. The release browser suites exercise accounts, Parliament, experimental English, recorded model replay, narratives, communities and the new overview. |
| Release | 279 unit and integration tests passed with loopback access. The source ZIP contains 264 hashed files and its [manifest](../../MANIFEST.json). The sdist contains 268 regular files and the wheel 53. The validator checks all members and historical hashes, reproduces five HTML reports byte for byte with network sockets blocked for their Python builders, and replays both community studies. |

A first packaging check detected a stale generated community report. Regenerating the report from the existing study fixed the discrepancy. The installed wheel ran with only pip and Influence Observatory in the environment, the environment's bin directory as its entire PATH, and no model weights. Node and Playwright ran in the separate test driver.

## Cost and coverage

The [measurement guide](../QUICK_MEASUREMENTS.md) and [three-trial results](../../benchmarks/quick_071.json) record timing stages, settings and coverage. Median launch to decoded result was 0.132 seconds for 49 rows and 0.221 seconds for the first 500 of 1,200 rows. This excludes rendering. In the larger case the advanced evidence included 125 distinct matched post pairs in quick mode and 900 after a deeper run. The added methods found 250 more pairs within the sample. Another 525 involved later rows. Match counts do not measure correctness.

## Reproduction and limits

Local checks used macOS 13.4 arm64, Apple M1, 16 GiB RAM, Python 3.12.16, Node 24.22.3, Chrome 158, Playwright Core 1.62.1 and jsdom 26.1.0. Packaging used build 1.6.1, setuptools 84.2.1 and wheel 0.48.0. See [development setup](../../CONTRIBUTING.md) for browser configuration and optional dependencies.

```sh
python3.12 tools/package_release.py
python3.12 -m build --no-isolation
python3.12 tools/validate_release.py --packages dist --tests --browser
node tools/validate_review_dom.cjs
python3.12 tools/validate_explorer.py --results explorer.json
python3.12 -m venv .venv-check
.venv-check/bin/python -m pip install --no-index dist/influence_observatory-0.7.1-py3-none-any.whl
OBSERVATORY_CLI="$PWD/.venv-check/bin/influence-observatory" node tools/validate_quick_browser.cjs
```

The local socket tests skip on hosts that prohibit loopback binding. Run in an environment that permits it for the full check. Browser tests used desktop Chrome and a narrow viewport. Other operating systems, a physical phone, system default-browser preferences, hosted CI and a real disk-full save dialog were outside this check. A browser controls the final download destination. Sessions retain only the most recent completed run in memory. Keep the original file, downloaded HTML and portable review exports. [Session and privacy details](../LOCAL_SESSION.md)
