# Influence Observatory v0.4 validation

Date: 2 December 2026. Base: `b2eb14812efd3f6e2427ec15be8a1f2a264a1a1d`,
with both previously delivered major audit fixes carried forward.

## Scope

Implemented auditable CSV/JSONL integration, original-record/provenance retention,
quality reporting, review-only records, conservative conflict exclusion, a real-data
case study, human review and evidence export. Original similarity/event-counting
algorithms are preserved. No narrative/stance/neutrality classifier is included.

## Checks performed

- Automated Python suite: **90 tests pass** (original/audit tests plus 26 real-data
  integration, validation, provenance, review and CLI tests).
- Tests include timestamp units, timezone assumptions and DST ambiguity, malformed
  JSONL/CSV, multiline CSV, source-ID conflicts, repeated text vs duplicate ingestion,
  missing fields, exact filter boundaries, explicit limits, raw text preservation,
  source-label separation, source hashes, export escaping, and review restore guards.
- Original notebook: **52 code cells pass in project and standalone modes**, using
  fresh in-process Jupyter kernels. Shared implementation definitions remain checked
  by the original validator. Saved outputs included.
- Real-world notebook: **14 code cells pass**, with saved outputs and notebook schema
  validation, using a fresh in-process Jupyter kernel. It calls the tested package
  implementation and uses bundled source bytes without network access.
- The pinned 2,000-row source extract reproduces 1,975 inventory records, 25 additional
  conflicting rows, 10 review-only conflicting IDs, 1,965 eligible posts and 733 groups.
- At score >=70, gap <=1 day and >=3 distinct matching events, reproduced pairs:
  normalized 861, Jaccard 867, TF–IDF 879. These are not true-positive counts.
- Existing lightweight synthetic experiments reproduce their prior precision/recall
  values. Real-data source labels are not supplied to the detector.
- JSDOM interaction tests pass: real report initialization, quality display, filtering,
  pagination, notes/status/bookmark persistence, exports, full-group evidence scope,
  compatible restore, incompatible-file rejection, hostile text handling, graph
  parameter errors and review-only imports with no fabricated timestamps.

Detailed results: `benchmarks/real_case_study.json`, `real_notebook_validation.json`,
`review_dom_validation.json`, `notebook_validation.json`, and `v04_validation.json`.
Older v0.3 files remain as historical records and are not presented as new model runs.

- Wheel and source distribution built successfully. Installed the wheel into a clean
  virtual environment and executed the real-data CLI from outside the checkout;
  1,965 eligible records and all report assets were available without source imports.
- Both the preserved synthetic explorer and notebook-generated explorer initialize
  without JavaScript errors in the DOM harness.

- Extracted release validation: all 69 manifest-listed file hashes verified; all
  90 tests passed again from the extracted ZIP, and the 14-cell real-data notebook
  executed again using the extracted source/data. Git metadata and private/runtime
  exports are absent from the archive.

## Environment limits

- Full Chromium interaction and screenshots **could not be executed**: the configured
  system browser binary is absent and browser downloads are blocked. JSDOM verifies
  DOM behavior, not visual layout or browser-engine rendering. The existing Playwright
  suite remains available for local validation.
- External Jupyter TCP/socket transport is unavailable in this managed environment.
  All notebook code ran through actual in-process Jupyter execute-request/IOPub
  messages in fresh processes. This is distinct from testing local JupyterLab startup.
- Optional sentence-transformer model inference was **not rerun**. Existing optional
  semantic code and precomputed synthetic example were preserved; no Spanish semantic
  accuracy claim is made.
- No complete million-post corpus was processed. The integration case study uses
  documented prefixes; runtime and correctness results do not establish population
  detection accuracy or full-corpus scalability.

## Reproduce

```bash
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v
python tools/validate_notebook.py --kernel --write-outputs
python tools/validate_real_notebook.py --write-outputs
python tools/reproduce_real_case.py
npm ci
npm run test:review
python -m build
python tools/package_release.py
```

The release archive uses the explicit allowlist introduced in the audit fixes. New
files must be deliberately added. Source hashes cover the bytes actually in the ZIP.
No GitHub push or pull request was made.
