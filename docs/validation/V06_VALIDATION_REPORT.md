# Influence Observatory v0.6 validation

## v0.6.1 post similarity range

All 136 unit tests passed. The relationship explorer's Chromium suite compared Python and browser results across 192 combinations of method, score bounds and time windows. It exercised inclusive and exclusive endpoints, decimal ceilings, invalid bounds, equality-only methods, near-perfect score display, heatmap cells, Reset and CSV export. It also checked that dropping a perfect match lets eligible evidence for the same accounts take its place before distinct events are counted. The 52-code-cell teaching notebook passed in project and standalone modes.

All four shipped HTML files passed an offline Chromium check using Jaccard, a minimum score of 70, a maximum score of 100 and at least one matching event. Switching off **Include maximum score** reduced qualifying account pairs from 24 to 8 in the civic demo, 6 to 3 in the narrative demo, 6 to 2 in the original synthetic demo, and 20,535 to 41 in the Honduras report. All surviving post witnesses scored below 100. Reset and keyboard controls worked in each file. No JavaScript exceptions or automatic HTTP requests were observed.

The civic demo now includes normalized, Jaccard and TF–IDF evidence at a precomputation floor of zero. The other three demos retain their original analytical payloads. The [README](../../README.md) gives the current build command. Run `python tools/validate_explorer.py --results outputs/relationship_browser_validation.json` with the browser configuration described below to repeat the range tests. Run `python tools/validate_release.py --tests --browser` to verify the v0.6.1 archive and the account workspace on a clean extraction.

## Original v0.6.0 validation


12 December 2026. The baseline was the local v0.5 working tree. Validation used Python 3.12.16, Node.js 24.22.3, Playwright Core 1.62.1 and Chrome 158.0.8127.109 on arm64 macOS. The account workspace reuses the local English `civic-patterns` backend at `0.5.0-r3`, codebook `civic-en/1`. The experimental comparison grammar is `0.6.0/2`.

## Functional results

| Check | Observed result |
| --- | --- |
| Existing workflows | All 110 tests passed before the first increment. All 135 tests passed after implementation. Ten legacy narrative Chromium scenarios passed on a freshly built park report. Identical source data yields the same v0.5 narrative run ID with the account workspace enabled. |
| Fictional import | The source card and 73 publications with two platform namespaces were retained. The optional file contributed 47 observations. The May 1–8 scope contained 71 dated publications and seven boundary accounts. An undated publication and an April parent remained separately inspectable. A June selection contained zero publications. |
| Profiles and comparison | The A and B fixtures each yielded four supporting and four opposing statements. The 16 dated evidence spans reconstructed. A changed direction once and B changed seven times. Both halves of the interval, a second account and posts-only input were exercised. |
| Received and performed engagement | A01 had 10, 15 and 12 likes at successive cutoffs. Each summary used one measured post out of eight. A zero on B01 survived export. A repost supplied as a publication and an interaction yielded one action. Actors supplied by a separate list stayed separate from cumulative counts. |
| Clustering and relationships | With the evaluation settings the three behavioral layers returned 48 content edges, 18 object-sharing edges and one timing edge. P/Q shared three distinct objects at 120 seconds, zero at 119 seconds and two after holding out one paired event. Removing follows and adding boundary-only follows produced identical behavioral outputs. Outgoing A/B neighbor overlap was 1/3, incoming overlap 2/3. The direct edges, witnesses, snapshot eligibility and partial/unknown lists were checked independently. |
| Experimental review | All five predefined example pairs were retrieved. One contained opposing attributed assertions about a fixed proposition. Four others yielded a correction, different scope/time or insufficient context. Equal coarse timestamps alone abstained. Reversing inputs, limiting retrieval and changing a source annotation exercised ordering, search coverage and stale-pair handling. |
| Notebook | A fresh external Jupyter kernel ran all 12 code cells sequentially and retained their outputs. The notebook used nbformat 5.11.1 and nbclient 0.11.0. See the [execution record](../../benchmarks/account_notebook_validation.json). |

The [checkpoint record](V06_CHECKPOINTS.md) describes the staged acceptance tests. The [evaluation](../ACCOUNT_EVALUATION.md) and [machine-readable results](../../benchmarks/account_evaluation.json) contain source IDs, eligibility rules, time cutoffs, exact parameter values, workload diagnostics and sensitivity checks.

## Performance and evidence limits

The account evaluation timed 72 posts across 12 accounts and 288 posts across 48 accounts. For the latter, content, sharing and timing took 17.619, 3.542 and 3.365 ms respectively on their first measured runs. Peak RSS for that Node process was 84,400 KiB. The timings exclude Python import, JS runtime startup, JSON transfer, rendering and user interaction. A separate dense sharing fixture with 710 accounts required 251,695 pair updates. It returned `limited` at the 250,000 budget and emitted no partial edges. The benchmark records annotation-cache reuse. Ingestion ceilings have not been validated as end-to-end interactive capacities.

The unlabeled Honduras slice contained 96 posts by 56 accounts. It produced 123 lexical content edges, 111 sharing edges and zero timed edges under the evaluation settings, with no supplied follow data. It contributed no supported English position readings. Independent accuracy for real account-history contradictions and the substantive meaning of real-world groups remain unmeasured. The experimental review queue can generate many unresolved comparisons about a recurring target. The [annotation protocol](../ACCOUNT_ANNOTATION.md) accompanies eight new blind pairs. The historical notebooks and their saved results are preserved. This release did not benchmark optional model inference or validate statistical significance.

## Reproduction

Run the commands in the project root with Python, Node.js 18 or later and the project's notebook extras installed. Regenerating the HTML uses only the Python application. Exact browser checks require `npm ci` and a local Chromium executable. Set `OBSERVATORY_CHROME` to its path and set `NODE_PATH` to the checkout's `node_modules` directory for the extracted-package browser check.

```sh
python -m unittest discover -s tests -q
python tools/evaluate_accounts.py
python tools/build_account_notebook.py
python tools/validate_account_notebook.py --write-outputs
python -m influence_observatory --accounts --input data/account_demo/posts.jsonl --observations data/account_demo/observations.jsonl --namespace civic --source-card data/account_demo/source.json --methods normalized --title 'Civic notice archive · fictional account histories' --out outputs/account/Account_Observatory.html
cp outputs/account/Account_Observatory.html reports/Account_Observatory.html
node tools/validate_account_browser.cjs reports/Account_Observatory.html benchmarks/account_browser_validation.json
python tools/package_release.py
python tools/validate_release.py --tests --browser
```

For the legacy browser check, generate a park-policy report with `--input data/park_policy.jsonl --namespace park --source-card data/park_policy_source.json --methods normalized jaccard` and run `node tools/validate_narrative_browser.cjs` with the HTML file path. For a portable account-view export, use the JSON query and CLI example in the [README](../../README.md).

## Interface and distribution checks

All eight multi-step scenarios passed on the ready-to-open HTML in Chromium. They exercised filtering and pagination, period and cutoff changes, distinct sharing relations, directed and derived edge witnesses, five-step comparison progress, notes/bookmarks and source navigation. A portable experimental decision survived reload/restore. A forged source hash failed validation. A changed source reading created a new comparison, preserved the original prediction and archived the earlier reviewer decision. The posts-only report still supported history, comparison and sharing. At desktop (1,380 pixels) and mobile (390 pixels) widths, the evidence table remained accessible. The browser recorded zero JavaScript exceptions and zero automatic HTTP requests. [Browser results](../../benchmarks/account_browser_validation.json)

A wheel built from a source distribution installed with `python -m pip install --no-index --no-deps` in a new virtual environment. Its 31 members included 14 Python modules and the 12 declared HTML/JS assets. From a directory outside the checkout, its installed CLI reproduced the 618,955-byte demo exactly and exported both accounts, their layer comparisons, the experimental C01/C02 result and P/Q's three timing witnesses. The build used `python -m build --no-isolation` on a temporary allowlisted source tree.

The release ZIP contains 127 SHA-256-verified entries plus their manifest. The validator checked archive membership, sizes, CRCs and every digest before extracting into a fresh directory. The extracted CLI produced a byte-identical demo, all 135 tests passed again and all eight browser scenarios passed against the rebuilt file. The source distribution included all 128 release members and eight generated packaging metadata files.
