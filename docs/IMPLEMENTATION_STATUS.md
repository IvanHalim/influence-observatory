# v0.7.1 local CSV overview

[Quick start](../README.md#quick-start) · [CSV preparation](QUICK_INPUTS.md) · [Scope and measurements](QUICK_MEASUREMENTS.md) · [Verification](validation/V071_VALIDATION_REPORT.md)

# v0.7 community investigation

Use the [walkthrough](COMMUNITY_WALKTHROUGH.md) to inspect a period, compare linked readings and export reviews. The [dataset contract](DATASET_CONTRACT.md) separates verified CSV support from the consumer-only rich example. See [reference results](REFERENCE_EVALUATION.md) and [verification](validation/V07_VALIDATION_REPORT.md).

# v0.6.6 maintenance

[Validation and limitations](validation/V066_VALIDATION_REPORT.md) · [Exposed regression](validation/EXTRACTION_066.md) · [Performance](PERFORMANCE.md)

Earlier entries describe the releases in which each workflow appeared.

# v0.6.5 local model

The [model workspace](../reports/Model_Narrative_Observatory.html) compares recorded
Qwen readings with the corrected grammar. The [study protocol](../MODEL_PROTOCOL.md)
keeps supplied-target classification separate from discovery. See
[results and limitations](IMPROVEMENT_REPORT.md#local-model-results).
The civic extractor stays the default.

# v0.6.4 English discovery

The [rerun](IMPROVEMENT_REPORT.md#reproduction-and-review-fixes) reproduced the
original evaluation and added an independent social text test. Quoted evidence
and workflow events now have consistent treatment in account views.

The [plan and starting results](OPEN_PLAN.md), [independent evaluation](../OPEN_EVALUATION.md)
and [implementation report](IMPROVEMENT_REPORT.md) cover the experimental `open-en` profile.
The [offline comparison](../reports/Open_Narrative_Observatory.html) includes a 22-record walkthrough.
This increment stays in the v0.6 series. The v0.7 and later research scope is unchanged.

# Influence Observatory v0.6

The [checkpoint record](validation/V06_CHECKPOINTS.md) tracks the four implemented increments. The [validation report](validation/V06_VALIDATION_REPORT.md) records release verification and evidence limits.

# Influence Observatory v0.5 implementation record

The release extends the working-tree v0.4 import, report and review implementation on base commit `b2eb14812efd3f6e2427ec15be8a1f2a264a1a1d`.

| Work sequence | Implementation decision |
| --- | --- |
| Inspect and establish baseline | Run the existing 90 tests, preserve the dirty checkout and historical artifacts. |
| Define evaluation | Freeze the annotation units, external probe, task budgets and baselines before reading measured results. |
| Analyze and group | Use a standard-library, versioned English grammar with explicit targets, speaker roles, source offsets and abstentions. Group compatible propositions by indexed signatures. |
| Review and export | Attach the narrative run to the existing import report. Retain legacy graph schema 4, prediction-only aggregates and independent browser correction histories. |
| Validate and package | Execute notebook, real-browser, archive and clean-extraction checks. Bundle an explicit file allowlist. |

Release evidence and remaining limits are in [V05_VALIDATION_REPORT.md](validation/V05_VALIDATION_REPORT.md).

## v0.4 historical record


Base: GitHub commit b2eb14812efd3f6e2427ec15be8a1f2a264a1a1d plus the user's
Influence_Observatory_Major_Fixes.zip (2 December 2026). Remote repository unchanged.

Implemented: real-world import/validation, raw provenance, review-only handling,
conflict exclusion, deterministic review grouping, human annotations and portable
exports, real-data source fixture, full case-study notebook and updated original lesson.

The original content/time algorithms remain unchanged. New code lives in ingest.py,
review.py, review.js, with report/CLI integration and additions to the existing HTML.

Final validation is recorded in docs/validation/V04_VALIDATION_REPORT.md and the v0.4 benchmark files.
Full Chromium and external Jupyter socket transport cannot run in this environment;
DOM interaction tests and fresh in-process Jupyter kernel runs are recorded separately.
Optional sentence-model inference was not rerun. Narrative/stance classification,
live collection and population-level detection accuracy are outside this release.
