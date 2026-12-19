# Influence Observatory v0.5.0 validation

12 December 2026. Local working tree based on `b2eb14812efd3f6e2427ec15be8a1f2a264a1a1d`. Python 3.12.16 on arm64 macOS 13.4, Node 24.22.3, Playwright Core 1.62.1, Chrome 158.0.8127.109. The narrative backend is `civic-patterns` revision `0.5.0-r3`, codebook `civic-en/1`, schema `narrative/1`.

## Exercised workflow

| Check | Observed result |
| --- | --- |
| Before implementation | The first run on the default shell encountered two missing-Node errors. Putting the available Node binary on PATH produced 90/90 passing tests on the original working tree. |
| Final Python regression suite | All 110 tests passed, including the original 90. Cross-layer tests check that adding narrative analysis leaves the complete legacy report payload identical apart from the new field. |
| Clean-kernel narrative notebook | All 13 code cells executed sequentially with saved outputs in a fresh external Jupyter kernel. Notebook format 4.5 validated, nbclient 0.11.0 and nbformat 5.11.1. |
| Earlier lessons | The original 52-cell lesson passed in both project and standalone in-process Jupyter kernels. Regenerating it from the updated builder also passed in both modes. The 14-cell real-data notebook passed. These reruns used a temporary copy to preserve the historical notebooks and validation records. |
| CLI, original data and evidence | Imported all 12 park posts, generated full HTML, analysis JSON, raw import, quality JSON and eligible CSV. The group joining the habitat proposal and its paraphrase contains four posts. The quoting author's objection stays separate. |
| Offline Chromium | Ten multi-step scenarios passed on the shipped demo, including two-speaker attribution, source comparison, independent target/stance filters, sorting, weight changes, Unicode and CRLF offsets, manual corrections, malformed spans, history merge, conflicts, legacy restore and full exports. Desktop and mobile layouts were inspected. Zero JavaScript exceptions or automatic HTTP requests were observed. |
| Legacy relationship explorer | Eight Chromium checks passed, including Python/browser full-witness agreement across 96 settings, safe source display, mobile controls and CSV exports. |
| Legacy import desk | Six JSDOM interaction checks passed on a fresh Honduras report generated with the current CLI and `--skip-narrative`. They covered filtering, pagination, review status, persistence, restore, full-group export and the review-only state. |
| Release and wheel | All 94 manifest entries matched their SHA-256 digests. The 95-file archive reproduced a byte-identical HTML demo after extraction. The 110 tests passed again inside the extraction. A wheel built from the source distribution installed in a fresh virtual environment and its console entry point also reproduced the identical demo from outside the source tree. The source distribution contained all 94 allowlisted inputs. |
| Unlabeled real case | 2,000 source rows, 1,975 retained records. The narrative layer returned 1,952 unsupported-language records, 13 English abstentions and 10 conflicting IDs. Browser inspection exposed the unsupported cases and their review state. |

The [browser results](../../benchmarks/narrative_browser_validation.json), [notebook record](../../benchmarks/narrative_notebook_validation.json) and [evaluation outputs](../../benchmarks/narrative_evaluation.json) contain the underlying counts.

## Measured scope

The visible development fixture produced 15/15 intended speaker–target stances and 37/37 reconstructable evidence locations. The four authored frame examples produced the five intended function–speaker pairs. At budget six, the default queue surfaced five of six predefined context-sensitive cases. Chronological order surfaced two, legacy breadth two, seeded random four and coverage order three.

The external probe recovered zero of 116 independently annotated claim targets in the two held-out environmental topics. The other three claims lacked a compatible gold target. No target was emitted, so accuracy conditional on a prediction is undefined. We have no independent in-domain accuracy or analyst-time measurement. A blind packet and adjudication instructions accompany the study. [Evaluation design](../NARRATIVE_EVALUATION.md) · [External data card](../../data/target_probe/SOURCE.md)

Extraction, grouping and ranking ran on 32, 128 and 512 synthetic posts. On 512 posts the measured cold/warm times were 0.369/0.196 seconds, with 4.58/2.76 MB of incremental peak traced Python allocations. The warm cache supplied all 512 per-post results and the groups and queue matched exactly. These timings exclude browser rendering and import. The default 10,000-record guard is a capacity setting. End-to-end throughput at that size and optional sentence-transformer inference were not measured in this release.

## Reproduction

From the source tree after installing Python development extras, adding Node to PATH, and running `npm ci`:

```sh
python -m unittest discover -s tests -v
python tools/evaluate_narratives.py
python tools/build_narrative_notebook.py
python tools/validate_narrative_notebook.py --write-outputs
python -m influence_observatory --input data/park_policy.jsonl --namespace park --source-card data/park_policy_source.json --methods normalized jaccard --title "A proposed park closure · fictional policy debate" --out outputs/v05/Narrative_Observatory.html
cp outputs/v05/Narrative_Observatory.html reports/Narrative_Observatory.html
OBSERVATORY_CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" node tools/validate_narrative_browser.cjs reports/Narrative_Observatory.html benchmarks/narrative_browser_validation.json
python tools/package_release.py
python tools/validate_release.py --tests
```

Supply a local Chromium path via `OBSERVATORY_CHROME`, and make the npm packages discoverable to Node when invoking the browser suite outside the checkout. The notebook runner used the environment's Python on PATH and temporary writable Jupyter runtime/IPython directories with local kernel sockets enabled. The following commands exercised the earlier lessons and the legacy browser suite in an isolated source copy:

```sh
python tools/validate_notebook.py --kernel
python tools/validate_real_notebook.py
python tools/build_notebook.py
python tools/validate_notebook.py --kernel
OBSERVATORY_BROWSER_CONFIG=/private/tmp/observatory-chrome-v05.json python tools/validate_explorer.py
```

The legacy browser config contained `{"executable_path":"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}`.


## Package checks

The allowlisted source bundle is `dist/Influence_Observatory_v0.5.0.zip`. Use `python tools/validate_release.py --tests --browser` to verify its CRCs and SHA-256 hashes, regenerate the demo and exercise persisted and portable review state on a clean extraction. From a checkout with npm dependencies, set `NODE_PATH="$PWD/node_modules"` before invoking the extracted browser suite. The validator starts a new temporary directory for every run.

The distribution check ran `python -m build --no-isolation` on an extracted source tree with setuptools 84.2.1, wheel 0.48.0 and build 1.6.1 installed for that process. We installed the resulting wheel using `python -m pip install --no-index --no-deps` in a new environment, executed the documented park CLI from outside the extraction and compared the HTML bytes with `cmp`. This tests the packaged template and script resources as well as Python imports.

For the legacy DOM check, we built the Honduras case with both bundled JSONL files and `--preset zenodo --namespace honduras --source-card data/real_world/SOURCE.json --methods normalized jaccard tfidf --skip-narrative`, then ran `node tools/validate_review_dom.cjs /private/tmp/observatory-v05-real/real.html`. The historical v0.3/v0.4 reports and their original recorded measurements remain available.
