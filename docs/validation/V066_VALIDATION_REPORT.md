# v0.6.6 release validation · 20 December 2026

Base `4a62341d741996eb99c21b5beec6359871c6d353`, macOS 13.4 arm64, Apple M1 with 16 GiB. Python 3.12.16, Node 24.22.3, npm 11.6.2, jsdom 26.1.0, playwright-core 1.62.1, Chrome 158.0.8127.110. The initial checkout had one modified Finder file. It was removed from the index and left on disk. A clean `git archive 4a62341` passed all 206 baseline tests.

## Findings

| Concern | Change and evidence | Remaining limit |
| --- | --- | --- |
| Entry point and requirements | [Quickstart](../../README.md), [setup](../SETUP.md), [workflow guide](../WORKFLOWS.md) and one [index](../README.md). Malformed headers now identify the file and line. Empty imports, absent runtimes and mismatched journals give guidance. | Mapping and meaningful source metadata still matter. |
| Extraction | [Exposed regression](EXTRACTION_066.md) with the same exact scorer. IBM 420/1,170 → 426/1,170, precision 420/678 → 426/686. [Historical model](../IMPROVEMENT_REPORT.md#local-model-results) remains separate. | Zero qualifying grammar directions on VAST and both social samples. No new held-out evidence, independent attribution study or reviewer time measurement. |
| Dense comparisons | [Benchmarks and commands](../PERFORMANCE.md). Dense Jaccard median 387.4 → 230.8 ms, sparse 24.8 → 21.6 ms. Ordered witness and event hashes matched. | Worst case quadratic. Browser memory and inference are outside those timings. |
| Privacy and analyst work | Explicit [source allowlist](../../MANIFEST.in), isolated local outputs, original records and separate [review histories](../OBSERVATION_SCHEMA.md#review-compatibility-in-v066). | Files still carry identifying material. Preserve original reports when revising the grammar. |
| Maintenance and adoption | [Contribution and build instructions](../../CONTRIBUTING.md), [local checks](../../.github/workflows/ci.yml) and narrow generated-report attributes. | No adoption, support or continuity claim. |

## Reproduction and results

Commands use the stated versions on PATH. Run them from a fresh source directory with the [test prerequisites](../../CONTRIBUTING.md). For validation we used separate build, notebook, model and core environments. JavaScript dependencies were installed in a temporary copy of the two npm manifests with `npm ci --offline --ignore-scripts --no-fund --no-audit` and a populated npm cache. `NODE_PATH` pointed at that copy's `node_modules`. The normal online installation is `npm ci --ignore-scripts`.

```sh
python -m unittest tests.test_analysis tests.test_ingest.RealFixtureTests tests.test_narrative
python -m unittest discover -s tests -v
node tools/validate_review_dom.cjs
python tools/validate_narrative_notebook.py --open-en
export OBSERVATORY_CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
mkdir -p outputs
printf '{"executable_path":"%s"}\n' "$OBSERVATORY_CHROME" > outputs/browser-config.json
OBSERVATORY_BROWSER_CONFIG=outputs/browser-config.json python tools/validate_explorer.py --results outputs/explorer.json
python tools/package_release.py
python -m build --no-isolation
python tools/validate_release.py --packages dist --tests --browser
```

- **Passed** 44 selected core tests and 218 full tests with no skips, including exhaustive scoring, Node parity, malformed inputs, missing Node and model dependencies, incompatible histories and local links. The full suite also ran from the extracted archive. The 2,001-account simultaneous fixture in the [sizing guide](../PERFORMANCE.md) stopped at candidate 2,000,001 with exit 2 using `python -m influence_observatory --input guard.csv --methods jaccard --out outputs/guard.html`. Only import artifacts were written.
- **Passed** six DOM checks, five offline Chromium suites and the Python Playwright 1.66.1 explorer suite (192 settings). Tested source inspection, author versus quote, corrections, export, fresh restore, duplicate and stale decisions, reviewed account projections and small screens. No automatic HTTP requests or JavaScript errors were reported. Compared to the base, civic and Parliament payloads changed only in version. The model's grammar comparison changed while the model and account run IDs remained compatible. The Commons grammar run and dependent account run changed.
- **Passed** 18 English notebook cells in a fresh external kernel (nbclient 0.11.0, nbformat 5.11.1). In a scratch copy, `python tools/build_notebook.py` then `python tools/validate_notebook.py --kernel` also ran 52 regenerated cells each in project and standalone in-process kernels. The original teaching notebook was preserved. [Extraction commands, timings and denominators](EXTRACTION_066.md) cover the separate regression runs.
- **Passed** ZIP CRC, 210 manifest entries, 211 ZIP files, 214 sdist files and 40 wheel files with build 1.6.1, setuptools 84.2.1 and wheel 0.48.0. Four reports rebuilt byte-identically with Python network access blocked. Verified required source bytes and metadata, historical evidence, new protocol and source hashes. No private evaluation files, weights, environments, OS files or caches shipped. The only bundled model journal is the fictional replay.

### Clean installation

With `ROOT` set to the absolute source directory, use a new empty working directory. Copy the [CSV](../../README.md#import-posts), [JSONL](../WORKFLOWS.md#import-and-check) and [query](../WORKFLOWS.md#account-queries) examples there.

```sh
python3.12 -m venv core
export PATH="$PWD/core/bin:/usr/bin:/bin"
python -m pip install --no-index "$ROOT"/dist/*.whl
python -m pip check
python3 -m influence_observatory --demo --out outputs/demo.html
python3 -m influence_observatory --input posts.csv --accounts --out outputs/study.html
python3 -m influence_observatory --input posts.jsonl --validate-only --out outputs/check.html
python3 -m influence_observatory --input posts.jsonl --accounts --out outputs/river.html
influence-observatory --input "$ROOT/data/park_policy.jsonl" --accounts --out outputs/park.html
python3 -m influence_observatory --input "$ROOT/data/model_case/posts.jsonl" --namespace pilot --accounts --narrative-profile open-model --model-replay --model-checkpoint "$ROOT/data/model_case/recorded.jsonl" --out outputs/replay.html
```

**Passed** outside the checkout without Node, notebooks, Playwright, model extras or weights. The demo contained 78 posts, both imports produced identical dated posts with opposite civic readings, validation wrote no HTML, the park report contained 12 posts and replay reused all 16 entries with zero calls. After restoring Node, the [account export](../WORKFLOWS.md#account-queries) matched `--account-query query.json` as parsed JSON, including one versus seven changes. Python 3.15.2 also passed the demo and CSV commands from source.

### Fresh local model and limits

**Passed** the [macOS install and pilot commands](../SETUP.md#local-model-setup) with llama-cpp-python 0.3.16, both in the existing environment and with a clean Metal wheel install from an extracted ZIP. Verified the local 2,497,281,120-byte file against the pinned digest. Two independent 16-call runs took 28.87 and 36.06 seconds of recorded call time. Each returned 12 analyzed posts, two abstentions and two rejections (wrong speaker and unsupported inference). The primary run ID matched the recording and replay of the fresh journal. These are fictional development checks.

**Initial blockers resolved.** The sandbox blocked package access, Metal execution and local kernel sockets. Rerunning the affected setup and checks with the required local access succeeded. The blocked model run recorded 16 missing dependencies. A new journal was used for each live attempt.

**Not run or unavailable.** No weight download, fresh sentence encoding, new external model study, untouched generalization test, independent annotation, other historical lesson reruns or hosted CI. Linux, Windows, Intel Macs, other browser engines and minimum runtime versions were not tested in this release. Explicit LF output addresses a potential Windows byte mismatch, with native Windows verification outstanding. Nothing was published.
