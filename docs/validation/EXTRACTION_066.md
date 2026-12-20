# English grammar regression · v0.6.6

**Keep civic as default.** The experimental `open-en` rules recover a few more
descriptive subjects. Joint discovery and author stance remain weak. These
[measurements](../../benchmarks/open_regression_066.json) compare fresh grammar
runs at `4a62341` (0.6.5-r1) and 0.6.6-r1 on **exposed** data. They provide no
held-out estimate of generalization.

## What changed

* In the [development probe](../../data/target_probe/SOURCE.md), row 38
  included “produces a net” in the subject because the grammar treated
  “decrease” as a verb. Rows 12, 13, 15, 27, 30 and 51 lacked a recognized
  predicate. The rules now recognize produce, emit and consume, and keep
  negated auxiliaries such as “does not” outside the subject. The full
  observation remains in evidence with no explicit author stance.
* A pasted “I support ferries” previously counted as the author's view when
  its parent ended in a period. For whole clauses matching quoted, parent
  or linked text apart from normalization and terminal `.!?`, withhold
  first-person attribution. A separately expressed position remains
  reviewable. Validation also rejects author claims whose evidence overlaps
  inline quotation marks or their contents. A marker for absent author
  stance may still point to a quote. Correct offsets establish location only.
* The new grammar identity invalidates earlier `open-en` caches and histories.
  Keep reviews with their original reports and reassess on a new run. The
  [current walkthrough](../../data/open_case/example_review_066.json) and
  [earlier history](../../data/open_case/example_review_065.json) remain
  separate. Civic, model prompts, model grounding and review schema are unchanged.

## Development

| Unit | v0.6.5 | v0.6.6 |
| --- | ---: | ---: |
| Authored speaker, target and stance judgments, 27 posts | 28/28 | 28/28 |
| Equivalent pairs missed / false merges with both claims | 2/4 · 0/12 | 2/4 · 0/12 |
| Two IBM motions, exact targets / eligible | 50/116 | 57/116 |
| Exact / emitted targets | 50/76 | 57/82 |

## Exposed regression

One uncached run per revision, Python 3.12.16 on arm64 macOS 13.4. Seconds
include input hashing, analysis and grouping, excluding acquisition, sample
selection, scoring and rendering. Timings describe these runs only.

| Previously inspected sample | Exact targets before → after | Directional answers and correct answers, both runs | Seconds before → after |
| --- | ---: | ---: | ---: |
| IBM 28 motions | 420 → 426 / 1,170 | No author judgments | 0.130 → 0.125 |
| VAST, 786 comments | 55 → 55 / 1,914 | 0/1,914 | 0.252 → 0.253 |
| EZ-STANCE test, 1,561 texts | 122 → 122 / 2,663 | 0/1,721 | 0.335 → 0.260 |
| EZ-STANCE validation sample, 135 texts | 13 → 13 / 202 | 0/202 | 0.026 → 0.023 |

IBM precision rose from 420/678 (61.9%) to 426/686 (62.1%), below the 75%
gate. Eight abstentions became six hits and two mismatches. The remaining
484 abstentions and 260 mismatches count as misses. We discarded a trial
rule for keeping articles before capitalized words. Capitalization alone
cannot establish a name boundary and that rule lost exact matches in all
three comment and social comparisons. Article handling and scoring stayed
unchanged.

Among directional pairs, 55 VAST and 88 EZ test topics matched exactly
without a qualifying direction. In the validation sample 170 targets had no
token overlap, 19 had partial overlap and 13 had no direction on a matched
topic. All three samples have zero answer and correct coverage, zero reversed
answers and undefined conditional accuracy. No grammar run truncated a record
or reported invalid output or runtime failure.

## Historical model comparison

The [v0.6.5 study](../../MODEL_PROTOCOL.md) on the same 202 validation pairs
found 45 exact topics, 43 directional answers and 36 correct (83.7% among
answers, 17.8% overall). Seven answers reversed direction. On 135 texts,
39 evidence rejections, 17 speaker rejections and one malformed response
affected 81 pairs. The [separate supplied-topic diagnostic](../../benchmarks/model_evaluation.json)
answered 157/202 and got 129 correct. No new model study ran here. The
lesson replays fictional predictions. Possible pretraining exposure, recurring
topics and absent independent speaker review limit conclusions.

## Reproduce

In each checkout use private copies of the [pinned files](../../OPEN_EVALUATION.md#reproduce)
and [social archive](../../OPEN_EVALUATION.md#ez-stance-social-posts). Keep
the audit outside Git. The old EZ runner intentionally rejects changed
code, so call its same input checks and scorers directly for regression.
The IBM key `held_out` refers to the original split.

```sh
python tools/evaluate_open.py --ibm /tmp/claim-stance-test.csv --vast /tmp/vast_test.csv --output outputs/regression
python - <<'PY'
from pathlib import Path
from tools import evaluate_ez_stance as ez, evaluate_model as model, evaluate_open as base
archive, ibm, vast = map(Path, ['/tmp/EZ-STANCE.zip', '/tmp/claim-stance-test.csv', '/tmp/vast_test.csv'])
topics, excluded = ez.references(ez.test_rows(archive), ez.previous_texts(ibm, vast))
assert not excluded and len(topics) == 1561
sample, meta = model.prepare(archive, ibm, vast)
rows, stats = base.predictions(base.projection(topics), 'open-en')
print(stats, ez.score(rows, topics))
rows, stats = base.predictions(model.inputs(sample), 'open-en')
print(stats, model.discovery(sample, rows)[0])
PY
python -m unittest tests.test_open_english tests.test_open_workflow tests.test_open_evaluation tests.test_ez_stance tests.test_model_grounding tests.test_model_workflow tests.test_model_evaluation tests.test_local_model -q
```

All 66 focused tests passed with Node on PATH. In a temporary source copy,
`python tools/validate_narrative_notebook.py --open-en --write-outputs`
passed all 18 cells after allowing local Jupyter kernel sockets. The earlier
validation file remained byte-identical. Repeating the check in the checkout
without `--write-outputs` also passed. The updated validator saves its summary
to `outputs/model_notebook_validation.json`. No weights were loaded.
