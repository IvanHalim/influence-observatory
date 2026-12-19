# Influence Observatory v0.3 validation report

Date: **2026-12-02** (Asia/Jakarta). Source base: `6c19639`.
The repository originally contained v0.1.0. All release changes are local; no push,
GitHub release, pull request or deployment was performed.

## Verified behavior

| Area | Result and evidence |
| --- | --- |
| Original regressions | All 28 original unit tests preserved and passing |
| Expanded suite | 50 tests pass, including 22 new analytical/integration tests |
| Numerical correctness | Hand-computed Jaccard/TF–IDF checks; exhaustive lexical candidate oracle across 64 settings |
| Distinct-event counting | Random small graphs checked against exhaustive subset enumeration; augmenting-path counterexample and duplicate repost cases |
| Temporal correctness | Inclusive zero/90-day boundaries, custom 100-day gap, both-post date filtering, retained alternative witnesses and fixed-corpus IDF |
| Python/JavaScript agreement | Full evidence equality across 165 configurations, including Unicode account IDs and narrowed periods |
| Standalone notebook | 52 code cells execute successfully in project and empty standalone directories; 35 explanatory cells; nbformat schema valid |
| Jupyter execution | Fresh processes using the actual `InProcessKernelManager`, `execute_request` and IOPub messages; captured text and rich outputs |
| Optional semantics | Real pinned MiniLM CPU inference, nonlexical paraphrase retrieval, finite/unit vectors, offline load and cache hit validation |
| HTML interactions | All seven methods, heatmap clicks, graph mouse/keyboard access, date/gap/minimum controls, chronological evidence, pair search, empty states, CSV action and both fixed references |
| Mobile layout | 390px iframe tested; inner document width equals scroll width (375px after scrollbar); method and heatmap controls work |
| Imported text safety | Closing-script strings and hostile account/title text remain inert; no injected image/script elements in evidence |
| Distribution | Wheel/sdist builds and isolated wheel import/CLI checks; packaged templates and scorer included |
| Release integrity | Source ZIP checked against its SHA-256 manifest; caches, virtualenvs and model weights excluded |

The clean validation environment contains IPython/Jupyter validation dependencies but
no sentence-transformers or torch. The optional model is validated in a separate
semantic environment. Runtime versions and detailed records are in `benchmarks/`.
Node.js is used only for the cross-language scorer test.

## Synthetic results and reproducibility

The original fixture still finds its 21 labeled pairs at a 60-second gap and three
shared URLs. The new fixture has 78 posts, 22 accounts and eight scenarios across
approximately 100 days. The evaluator receives generator labels separately.

At score 70, 14-day maximum gap and three events, seed 17 yields:

| Method | TP | FP | FN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exact | 2 | 1 | 2 | 0.667 | 0.500 |
| Normalized | 2 | 1 | 2 | 0.667 | 0.500 |
| Jaccard | 3 | 2 | 1 | 0.600 | 0.750 |
| TF–IDF | 3 | 3 | 1 | 0.500 | 0.750 |
| MiniLM semantic | 4 | 10 | 0 | 0.286 | 1.000 |

`tools/reproduce_experiments.py` regenerates 240 lightweight configurations across
seeds 17, 43 and 91, a sensitivity grid and a 31-repeat fixed content reference.
It records false-positive identities, missed pairs, scenario outcomes, false-positive
rates and separately measured collection/filter runtimes. Counts are deterministic;
wall-clock timing varies with the machine and load.

`tools/validate_semantic.py` records 20 semantic configurations. The public model is
`sentence-transformers/all-MiniLM-L6-v2`, revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. Its local files were fingerprinted, and the
actual inference/cache validation ran with offline model settings. On the initial
validation run, model loading took about 6.1 seconds, cold encoding plus evidence
collection about 2.25 seconds, and a warm run about 0.058 seconds. The warm run was
checked with an encoder stub that raises on any new encoding call: none occurred.
These are local observations, not speed guarantees.

The semantic method improves recall on this constructed paraphrase fixture while
also matching independently similar topics and opposing viewpoints. No result is a
claim of demonstrated real-world accuracy, a probability of coordination or a causal
finding. The randomization checks are descriptive and depend on block exchangeability.

## Fixes found during validation

- Added nonzero transparent SVG bounds so vertical graph edges support reliable
  keyboard focus and pointer targeting; verified both interactions afterward.
- Preserved every qualifying post-pair witness before event aggregation so narrowing
  dates cannot discard a valid later match simply because a closer earlier match exists.
- Used maximum-cardinality matching to avoid greedy event undercounting and nonmonotone
  counts when thresholds are relaxed.
- Kept TF–IDF fitted to the full exported corpus so date filtering does not pretend to
  reproduce scores from a different IDF fit.
- Validated cache cardinality, finite values and dimensions instead of accepting invalid
  encoder output; optional semantic failure never silently relabels lexical scores.

## Verification limits

- This host denies local socket creation. External Jupyter TCP and IPC kernel launch
  attempts therefore failed before execution. No permissions were changed. Every
  notebook cell was executed through fresh IPython processes and Jupyter's supported
  in-process kernel protocol; external transport is **not claimed as tested**. The
  optional `--kernel-transport` check is available on ordinary local systems.
- Browser interaction was tested through the environment's supported managed Chrome
  interface. The updated standalone Playwright script was syntax-checked but was not
  launched here. The 165-configuration scorer parity check did run under Node.
- CSV export action and UI success were verified, but downloaded bytes were not retrieved
  through the managed browser. The local Playwright suite contains CSV-content checks.
- Offline self-containment is verified by inline assets and source inspection. A full
  intercepted-network run is not claimed. Source links intentionally open on a click.
- No physical phone, real-world annotated corpus, multilingual quality study or large-scale
  production load test was performed. Model weights are not bundled with the release.

## Reproduce

```bash
python -m pip install '.[dev]'
python -m unittest discover -s tests -v
python tools/reproduce_experiments.py
python tools/validate_notebook.py --write-outputs --kernel
python -m build
```

See the README for the separately optional real-model and local browser checks.
`docs/IMPLEMENTATION_STATUS.md` records completion and recovery instructions.
