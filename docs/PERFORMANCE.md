# Sizing a content comparison · v0.6.6

Start with a short, representative period. Check the import with `--validate-only`, then try one method such as `--methods jaccard --min-similarity 70 --max-window-days 1`. In the report JSON, inspect `analyses.jaccard.comparisons` and the length of `analyses.jaccard.evidence`. Try opening the HTML and inspecting witnesses before expanding the dates or methods. A high count of retained witnesses increases export size and browser work even when there are few distinct events.

## What the guard counts

The default budget is **2,000,000 cross-account candidate pairs per collector call**. Candidate 2,000,001 ends the analysis with an error, even if no scores qualified. Check the reported method, gap and limit. The import bundle may already exist. No partial evidence report is returned.

* Each selected method gets its own budget. Equality methods check matching keys. Jaccard and TF–IDF at a positive floor check posts sharing at least one token. Increasing an already positive floor can reduce retained evidence without reducing candidate counts. A zero floor or semantic comparison considers all eligible cross-account posts within the inclusive gap.
* With references enabled, the legacy 300-second URL and text collectors each get their own budget. The observed and each shuffled run also count separately for the 60-second URL and 14-day Jaccard references. These windows are independent of `--max-window-days`. Imports via `--input` omit references by default. Use `--skip-references` if these studies are unnecessary on other paths.
* Narrow `--start` and `--end` on imports, shorten the gap or select methods suited to the question. A zero gap still includes simultaneous posts. Document any scope change. A new import can change TF–IDF weights, while filtering an existing export keeps its corpus weights.

Common words, identical keys or crowded time windows can still produce **quadratic** workloads. With 2,001 simultaneous posts from distinct accounts sharing a token, there are 2,001,000 candidates. The ingestion limit gives no assurance of usable analysis or browser performance. [Account layers](OBSERVATION_SCHEMA.md) have separate limits.

## Measured examples

These synthetic workloads isolate Jaccard collection. Accounts receive equal numbers of posts in round-robin order. Sparse notices share vocabulary only with one neighbor. Dense notices share seven words and cycle through 20 templates. The zero-floor test uses the first 500 dense notices. The last test puts one author's notices at one instant.

| Workload | Posts / accounts | Span / gap (s) | Floor | Candidates | Witnesses / matched events | Collection ms before → after | Peak MiB before → after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sparse | 4,000 / 100 | 239,940 / 86,400 | 70 | 2,000 | 2,000 / 2,000 | 24.8 → 21.6 | 4.42 → 4.30 |
| Dense | 1,000 / 25 | 3,996 / 3,996 | 70 | 480,000 | 20,000 / 200 | 387.4 → 230.8 | 12.04 → 11.95 |
| Zero floor | 500 / 25 | 1,996 / 1,996 | 0 | 120,000 | 120,000 / 1,200 | 149.2 → 89.8 | 60.36 → 60.32 |
| One author | 2,001 / 1 | 0 / 0 | 70 | 0 | 0 / 0 | 166.6 → 11.8 | 5.01 → 4.57 |

On an Apple M1 MacBook Air with 16 GB, macOS 13.4 and Python 3.12.16, the table compares `4a62341` with v0.6.6. Times are medians of five wall-clock runs on a shared machine with other work in progress. Expect variation. Peak memory is the maximum Python allocation total traced by `tracemalloc` during one separate collector call, including returned evidence. It excludes input generation, process overhead and subsequent filtering. The [measurements](../benchmarks/content_performance.json) include separate matching times at one minimum event, using the same floor and window. Import, randomization, [model inference](IMPROVEMENT_REPORT.md#measured-run), serialization and browser interaction are outside this measurement.

Profiling found repeated normalization on sparse input and 480,000 similarity calls on dense input. Jaccard now reuses normalized text and computes union size from the two set sizes and intersection size. The collector also skips candidate construction in windows containing only the current author, reuses deque order for exhaustive comparisons and avoids sorting two accounts per witness. Candidate counts and hashes of all ordered witnesses and matched pairs agreed across versions in every row.

## Reproduce

Run from the repository root. The historical comparison requires Git history and a POSIX shell. For a release ZIP, run only the current benchmark command.

```sh
baseline=$(mktemp -d)
git archive 4a62341 influence_observatory | tar -xf - -C "$baseline"
mkdir "$baseline/tools"
cp tools/benchmark_content.py "$baseline/tools/"
PYTHONHASHSEED=0 python "$baseline/tools/benchmark_content.py"
PYTHONHASHSEED=0 python tools/benchmark_content.py
```

The [benchmark](../tools/benchmark_content.py) follows the collection and filtering stages of [the synthetic experiments](../influence_observatory/experiments.py). To check exhaustive matching, Python/JavaScript parity and reference budgets with Node on PATH, run `python -m unittest tests.test_content tests.test_analysis tests.test_audit_fixes.ComparisonBudgetTests`.
