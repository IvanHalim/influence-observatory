# Contextual references and evaluation

## What changes if authors keep their local activity?

Use the complete eligible import selected at build time. The statistic is the number of unordered account pairs clearing the chosen distinct-event threshold, including across platforms. Recompute **every pair** in every assignment. No communities, selected pairs, claim links, reviewer judgements or generator labels enter. This statistic pools the study period. Two events in separate snapshots can qualify together. A report's later client filters do not change this experiment.

The default requires two distinct matching normalized texts, each within 3,600 seconds inclusive. The lexical or URL method, floor, minimum count, gap and import selection are fixed before the draws. Identical content counts once per side under the existing maximum matching rules. Equal timestamps are allowed, post IDs resolve witness ties and isolates contribute no edges. Pairs from all connected components contribute. Missing accounts or times and conflicted posts stay outside the import's activity set. Eligible posts without a usable signal for the selected method still contribute activity slots, just as in the legacy experiment.

* **Legacy 28-day shuffle** uses the original `experiments.shuffle_in_blocks` on UTC epoch blocks. Its author totals span platforms and contexts within each block. An assignment can put a platform account on another platform's timed text. This intentional legacy behavior can erase local schedules and specialization.
* **Contextual shuffle** permutes author labels among timed post slots within one platform namespace, exact supplied case-folded language and absolute UTC publication hour. Blocks start at the hour and exclude the next hour. Preserve the author multiset within each block, including high-volume authors, while changing who is paired with which content and second. Keep a block fixed below four posts or two authors. Four slots allow at least two events per account in a balanced pair within one block. This is a conservative implementation choice. Never merge thin blocks. Missing language or platform, undetermined language, the default `import` namespace and declared day-or-coarser or unknown time precision stay fixed. Explicit namespaces are treated as platforms. Ensure that mapping is meaningful and check timezone assumptions before interpreting a study.

In both families publication times, text, primary URL, number of posts, token weights and timed news bursts remain fixed. Neither family simulates a new message, relationship history or unobserved account. The second comparison asks whether a difference persists when activity through a burst, language and platform are held more closely. Exchanges are plausible for similarly exposed authors reacting independently in the same hour. Shared sources, thread structure, editorial roles, topical preferences, missing observations and sub-hour schedules can all make them implausible. Fixing such narrow strata can also preserve the very pattern under study.

[Pacheco et al.](https://arxiv.org/abs/2001.05658) motivate analyzing shared behavioral traces. [Winkler et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC4644991/) discuss restricted exchanges under dependence. Neither establishes that these accounts are exchangeable. [Phipson and Smyth](https://gksmyth.github.io/pubs/PermPValuesPreprint.pdf) explain limitations in finite permutation inference. This is descriptive sensitivity analysis only. There are no significance tests, coordination probabilities or causal interpretations.

## Reading an exported comparison

Each family uses Python's seeded shuffle with seed plus zero-based draw index, starting with the original sorted slots every time. The mean, population standard deviation across draws and observed minus mean use **all** valid draws, retaining ties and identity assignments with their sampled frequencies. Zero reference means require no ratio. Spread describes these simulations alone. Effective draws count distinct changed assignments, excluding duplicates and identity. Treat a comparison as uninformative if there is no movable stratum, fewer than two distinct changed assignments or a constant sampled statistic. A zero spread can result even with many mobile slots. Inspect the warning and movable count before reading a difference.

The run identifier binds dataset fingerprint, ordered analytical rows, contexts, model revision, thresholds, seed, repeats and budget. The collector assigns temporary unique IDs to post slots, including possible within-author matches. It computes scores once. Each new author assignment then filters self-pairs, orients witnesses and reruns the existing distinct-event matcher. Counts for repeated assignments are cached only within that run. `candidate_pairs` counts pre-floor candidates including same-author slots after indexing. `comparisons` charges the observed pass for these candidates and new assignments for cached witness visits. The upper bound charges all candidates for every pass. This deliberately conservative guard can refuse jobs whose actual counts would fit.

The limits are 5,000 posts, two million text and URL characters, 99 draws per family, 50,000 candidates per pass and two million total candidate slots or a lower requested comparison limit. Dense data can still require quadratic work. Over-budget jobs have status `limited` without partial distributions. Fewer than two eligible accounts or entirely missing source values give `unavailable`. Only `complete` comparisons have both distributions. Check degeneracy separately.

## Protocol fixed before held-out execution

Development uses handcrafted rows in `tests/test_contextual.py` with direct collector and legacy parity checks. The fictional teaching bundle, those tests, archived studies and the parliamentary import are outside the held-out experiment. The following generator families and metrics were fixed before running the final evaluation. They challenge modeling assumptions in controlled examples and do not estimate detection accuracy.

Use 16 independent synthetic datasets per family. Separate random roots **2039137609** for generation and **1210768318** for shuffle seeds were drawn independently for this protocol. Use one pseudorandom seed from each stream per dataset, in the order below. Import ordinary JSONL with opaque account IDs, no truth labels and no fitted parameters. Use normalized equality, floor 70, two distinct texts, inclusive one-hour gap, 19 draws per family and the default budget. Do not optimize thresholds or drop degenerate results.

1. Shared news uses six four-account audiences across two platforms and three languages in one hour. Randomly assign four copies of each of two local bulletins plus eight unique texts to four slots per account.
2. High volume is a control with one audience and hour. Four accounts have 12 slots each and 20 have two each. Shuffle six copies of each of six bulletins among these slots with unique filler. Both models should preserve the same imbalance here.
3. Common schedules use six four-account shifts recurring for two days. Each shift and day has five copies of a local update and 11 unique posts randomly assigned to four slots per account.
4. Synchronized sharing plants six distinct pairs among 24 authors in a common hour. Each pair publishes two distinct shared texts within seconds. Other slots are unique.
5. Narrow synchronization gives each planted pair a separate active hour, with two copies of each of two texts in its four slots. The constraints can preserve part of the planted pattern.
6. Sparse synchronization separates the same pairs' two texts into two hours per pair with only two slots each. The contextual comparator should flag immobility.

Summarize per family the mean observed count, mean simulated center and spread, mean signed difference, mean absolute difference and number of degenerate datasets. Smaller absolute discrepancies in ordinary scenarios indicate better agreement with the simulated background. A smaller signed excess on planted data shows lost contrast. Neither metric alone ranks the models. Preserve individual settings, seeds, counts, run IDs and effective draw totals. Do not retune against final results.

Run from the repository root with Python 3.12.

```sh
python3.12 -m unittest discover -s tests -p 'test_contextual.py' -v
python3.12 tools/evaluate_contextual.py > benchmarks/contextual_07.json
```

## Recorded outcomes

The first held-out run used Python 3.12.16. All six development tests passed. All 96 datasets produced both 19-draw distributions. The [saved draws and summaries](../benchmarks/contextual_07.json) include the SHA-256 digest of the protocol above, ending after the code block with a single LF.

Entries give means across 16 datasets. Each cell with two numbers lists legacy first and contextual second. SD is the mean of within-dataset simulation standard deviations. The final column counts uninformative datasets.

| Scenario | Observed | Center | SD | Observed − center | Absolute difference | Degenerate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Shared news | 7.88 | 4.21 / 7.66 | 1.87 / 3.05 | 3.66 / 0.22 | 3.81 / 2.32 | 0 / 0 |
| High volume | 7.63 | 7.30 / 7.30 | 2.75 / 2.75 | 0.33 / 0.33 | 1.42 / 1.42 | 0 / 0 |
| Common schedules | 14.50 | 12.31 / 15.02 | 3.21 / 3.93 | 2.19 / −0.52 | 4.06 / 4.41 | 0 / 0 |
| Synchronized | 6.00 | 0.06 / 0.06 | 0.19 / 0.19 | 5.94 / 5.94 | 5.94 / 5.94 | 5 / 5 |
| Narrow synchronization | 6.00 | 0.28 / 4.01 | 0.51 / 1.23 | 5.72 / 1.99 | 5.72 / 1.99 | 0 / 0 |
| Sparse synchronization | 6.00 | 0.27 / 6.00 | 0.51 / 0.00 | 5.73 / 0.00 | 5.73 / 0.00 | 0 / 16 |

The contextual shuffle reduced average absolute discrepancy for shared news. It reduced the absolute value of the **mean signed** discrepancy for common schedules, yet the **mean absolute** discrepancy worsened. Opposite errors can cancel in a signed average. High volume alone and synchronization within one large block yielded identical permutations in both models. Five synchronized datasets gave constant sampled counts in both models despite mobile assignments.

Narrowing the active audience cut the mean planted contrast from 5.72 to 1.99 pairs. In every sparse case the contextual count was fixed at six and the apparent agreement conveys no evidence. The scenarios illustrate the cost of conditioning on local activity. The background generators deliberately use exchangeable slots and the planted generators reuse exact texts. These simple workloads, small sample sizes and short simulations leave generalization to real behavior untested.

The final import checks also use the account workspace's source precision calculation to keep date-only values fixed, including dates parsed with an assumed timezone. Methods with no usable values report `unavailable`, including token comparisons on punctuation alone. `signal_posts` reports the number with a usable value. A replay after those input checks matched the saved evaluation byte for byte.

## Cost of building and exporting a study

Run `python3.12 tools/benchmark_communities.py > benchmarks/community_cost.json` with Node on the path. The [measurement file](../benchmarks/community_cost.json) records hardware, versions, exact arguments, three wall-time samples per stage, medians, sizes, candidate counts and both reference distributions. Scratch files are temporary. These runs use the default civic profile with no reviewer links. The teaching report produced separately with claim annotations can have a different size.

The bundled fixture has 87 eligible publications across five snapshots. A second deterministic JSONL workload rotates six of twelve ten-account groups through twelve weeks. Each active account posts two district updates per week for 1,440 posts and 6,480 within-window witnesses. Both runs use normalized text for groups and references, alongside URL evidence, with 19 draws per model. The importer and report builder run in a fresh Python process for each trial. A fresh Node process exports the full snapshot study and occurrences. Timings include startup and local file access. Browser rendering is outside this benchmark.

Separate executions measure Python's peak traced allocations from before CLI import through report export and Node's maximum resident set size in KiB. Python tracing excludes native allocations. These different measures cannot be added. The harness verifies identical Node exports across measured runs. Repeated groups and edges count once per snapshot in these workload totals. The full-import statistic instead counts each qualifying pair once. Larger bursts can still hit the resource caps.
