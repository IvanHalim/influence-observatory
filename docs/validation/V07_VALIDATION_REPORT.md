# v0.7.0 release checks · 20 December 2026

The starting checkout was the completed local [v0.6.6 maintenance tree](V066_VALIDATION_REPORT.md) over commit `4a62341d741996eb99c21b5beec6359871c6d353`. All 218 existing tests passed before implementation. The [design note](../COMMUNITY_METHODS.md) records the baseline and method decisions. The [reference protocol](../REFERENCE_EVALUATION.md#protocol-fixed-before-held-out-execution) separates development examples from 96 synthetic datasets.

## Evidence and limits

| Question | Observed result |
| --- | --- |
| Can a current producer export be consumed? | The [unmodified pinned Social Confluence demo](../../benchmarks/producer_07.json) passed all three import routes, 53 posts and 16 accounts. None supplied language. Four windows replayed with no stance occurrences. The [rich manifest](../DATASET_CONTRACT.md) remains a consumer implementation and a companion producer specification. |
| Does the teaching record match known memberships? | [Saved source capabilities and study](../../benchmarks/harbour_study.json) match the [separate expectations](../../tests/fixtures/community_expected.json). Five snapshots contain 3, 4, 3, 0 and 2 components. Eight adjacent links comprise four continuations, two split branches and two merge branches. No link crosses the gap. |
| Can a reviewer inspect and change readings? | The [four teaching assignments](../../data/community_demo/claim_links.json) cover two supporting authors, one opposing author and one reported voice. Chrome matched the saved Node study and Python comparison. Workflow notes preserved identity. Correcting a position invalidated a link. Export and restore reproduced the corrected analysis. A foreign history was rejected. |
| What changed in the comparison? | Mean absolute discrepancies for ordinary shared news fell from 3.81 pairs under the legacy shuffle to 2.32 under constrained exchanges. For common schedules they rose from 4.06 to 4.41. High-volume results were unchanged. Mean planted excess fell from 5.72 to 1.99 in narrow synchronization. All 16 sparse contextual cases were uninformative. [Protocol and per-scenario results](../REFERENCE_EVALUATION.md) include every draw and degeneracy. |
| Does it work on documented public data? | The [parliamentary replay](../../benchmarks/parliament_study.json) shows the same two Library feeds sharing 46 then 31 briefing URLs. Only 22 of 249 posts can move in the contextual reference. The [case](../COMMUNITY_WALKTHROUGH.md#parliamentary-notices) has no independent labels or new manual proposition links. |
| Did narrative extraction improve? | No new extractor was trained or evaluated here. The [earlier model study](../IMPROVEMENT_REPORT.md#local-model-results) answered 43/202 joint directional questions and got 36 right, or 17.8% correct coverage. Its 83.7% conditional accuracy describes those 43 answers only. The [v0.6.6 exposed regression](EXTRACTION_066.md) still found no qualifying social direction. |

These are descriptive comparisons on selected data. Shared publication feeds, boundary choices, unknown completeness and sparse activity limit what can be inferred. Community membership gives no evidence of permanent affiliation by itself. No inference of coordination probability, identity across platforms, ideology, intent or causal influence is supported.

## Cost

Apple M1, eight logical CPUs, 16 GiB RAM, macOS 13.4 arm64, Python 3.12.16 and Node 24.22.3. The [benchmark](../../benchmarks/community_cost.json) records three fresh-process trials per stage, including file access. Times are medians in seconds. The Python stage imports and builds an unannotated HTML report with normalized and URL evidence and 19 draws per model. Node computes and exports the complete study. Browser rendering is outside this measurement.

| Workload | Retained / eligible | Accounts / windows | Normalized / URL candidates | Reference comparisons | Python / Node seconds | Python peak bytes | Node peak KiB | HTML bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Harbour | 88 / 87 | 9 / 5 | 72 / 0 | 2,808 | 0.091 / 0.035 | 14,361,268 | 55,504 | 742,076 |
| Rotating bulletins | 1,440 / 1,440 | 120 / 12 | 6,480 / 6,480 | 252,720 | 1.114 / 0.132 | 128,227,884 | 149,840 | 11,607,221 |

Separate runs measure Python peak traced allocations including CLI import, excluding native memory, and Node maximum process resident set size. The measures are not additive. The larger workload has 72 snapshot groups and 3,240 supported snapshot edges. Exact caching does not remove quadratic costs for dense inputs. See [study limits](../COMMUNITY_METHODS.md#bounds) and [reference limits](../REFERENCE_EVALUATION.md#reading-an-exported-comparison).

## Reproduction

Use the [development environment](../../CONTRIBUTING.md#development-checks) from the source root. The local run used the locked JavaScript modules, Chrome 158.0.8127.110 via `OBSERVATORY_CHROME` and a matching Python Playwright executable configuration. Only the optional producer check needs a sibling repository and its dependencies. New generated files below use a scratch folder.

```sh
mkdir -p outputs
python3.12 -m unittest discover -s tests -q
python3.12 tools/check_social_export.py ../social-confluence > outputs/producer.json
python3.12 tools/evaluate_contextual.py > outputs/reference.json
python3.12 tools/benchmark_communities.py > outputs/cost.json
python3.12 tools/build_community_case.py --out outputs/harbour.html --study outputs/harbour_study.json
python3.12 tools/build_community_case.py --parliament --out outputs/real.html --study outputs/parliament_study.json
python3.12 tools/validate_community_notebook.py --write-outputs
node tools/validate_review_dom.cjs
python3.12 tools/validate_explorer.py --results outputs/explorer.json
python3.12 tools/package_release.py
python3.12 -m build --no-isolation
python3.12 tools/validate_release.py --packages dist --tests --browser
```

- **250 tests passed**, including interval boundaries, matching parity, unknown metadata, source fidelity, conflicting IDs, explicit relations, stale reviews, divergent runs and budget refusals. The separate DOM checks passed. The original explorer matched the Python scorer on 192 configurations.
- **Six Chromium suites passed** on freshly extracted workspaces. Community checks included keyboard operation, source navigation, complete JSON comparison, review edits, restore, 390 and 1,330 pixel viewports, zero script exceptions and no automatic HTTP requests.
- **16 notebook code cells executed** in order with outputs using a fresh external Jupyter kernel and Node. See the [kernel record](../../benchmarks/community_notebook_validation.json). The lesson needs no remote data, credentials or model weights.
- **Package checks passed** with build 1.6.1, setuptools 84.2.1 and wheel 0.48.0. The ZIP contains 245 hashed files plus its generated manifest. The sdist contains 249 regular files and the wheel 46. The validator checks every member, historical hashes and five byte-identical HTML rebuilds with network sockets blocked for Python builders. It also regenerates both study artifacts with Node. A new virtual environment installed the wheel with `--no-index` and ran the demo, account import and community bundle outside the checkout.

Checks describe this local environment. Hosted CI, other operating systems, live collection and production deployment were outside the run. The release contains the [application](../../influence_observatory), [guides](../README.md), [example inputs](../../data/community_demo), [tests](../../tests), [reproduction tools](../../tools), [offline report](../../reports/Community_Observatory.html) and [executed notebook](../../notebooks/Communities_Claims_and_Context.ipynb). The [manifest](../../MANIFEST.json) gives the complete inventory.
