# Contributing and reproducing a problem

This is a maintainer-led research and teaching project. The repository history does not establish independent adoption, backup maintainers or a support schedule. Check that you can share any proposed material and keep private records out of bug reports.

## Development checks

Use [Python 3.12](docs/SETUP.md) from the source root, preferably in a fresh environment. The basic tests below need only core Python. On Windows install the package for timezone support.

```sh
python -m unittest tests.test_analysis tests.test_ingest.RealFixtureTests tests.test_narrative
python -m influence_observatory --demo --out outputs/demo.html
```

For the complete suite put Git and Node 24 on PATH. Unit tests also invoke Node for account workflows and Python/JavaScript agreement. DOM tests use the locked npm dependencies.

```sh
python -m unittest discover -s tests -v
npm ci --ignore-scripts
npm run test:review
```

For packaging, browser or notebook work, install `python -m pip install ".[dev]"`. The [CI workflow](.github/workflows/ci.yml) separates core packaging from Node checks. Hosted results depend on a run in GitHub Actions.

* For changed reports, set `OBSERVATORY_CHROME` to a compatible Chrome executable or install Chromium with `npx playwright-core install chromium` after npm setup. Set `PYTHON` if the builders should use a different interpreter from `python3`. Run `npm run test:accounts`, `test:parliament`, `test:open`, `test:model`, `test:communities`, `test:quick` or `test:narrative` with the same npm prefix. The ZIP validator can run all seven.
* The quick suite needs a loopback port. Set `OBSERVATORY_CLI` to the absolute path of a wheel-installed console script to run it outside the checkout with only the virtual environment on its PATH. Otherwise the suite uses the source module. Run `node tools/validate_quick_browser.cjs docs/images` to refresh both screenshots from the fictional example. Inspect the layouts before packaging. The ZIP preserves PNG bytes.
* The Python explorer suite has its own [Playwright browser install](https://playwright.dev/python/docs/browsers). Run `python -m playwright install chromium` and `python tools/validate_explorer.py --results outputs/explorer.json` after creating `outputs/`. It also accepts `OBSERVATORY_BROWSER_CONFIG` pointing to a JSON file containing an `executable_path`.
* For the community lesson run `python tools/validate_community_notebook.py` with Node on PATH. Use `--write-outputs` when refreshing the example.
* For the English lesson run `python tools/validate_narrative_notebook.py --open-en` with a local Jupyter kernel. Run historical notebook builders, validators and evaluation scripts in a disposable source copy. Some rewrite tracked results. Keep frozen evidence with its original revision. [Protocols and evaluations](docs/README.md#evaluation-records) distinguish regression checks from new studies.

## Package a release locally

From a clean source tree, add intended new files explicitly in [MANIFEST.in](MANIFEST.in). Check their provenance, especially generated reports and notebook outputs. Build the wheel from the sdist with the default build command.

```sh
python tools/package_release.py
python -m build
python tools/validate_release.py --packages dist --tests --browser
```

Omit `--browser` without Chromium and `--tests` without Node. The basic validator extracts a fresh copy, verifies the [manifest](MANIFEST.json), checks historical evidence and compares five offline rebuilds byte for byte. Keep private sources, review histories, cache files, models and checkpoints outside distribution paths. Inspect `git status --short` before sharing. See [release evidence](docs/validation/V071_VALIDATION_REPORT.md) for the checks actually run.

## Report a failure

Include the commit or ZIP version, OS, architecture, Python, relevant optional runtimes, exact command, expected and observed behavior, and the smallest fictional input that reproduces the issue. Preserve field names, timezone offsets and relevant quotation boundaries. For performance reports include the method, score floor, gap, account distribution, candidate and evidence counts. Remove private paths, identifiers, notes and tokens from diagnostics. Avoid attaching real reports, checkpoints or browser exports.
