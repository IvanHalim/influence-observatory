# Quick overview performance and coverage

These are development checks on fictional files. They compare two choices in the same application. The counts describe how much content each setting exposes. They cannot establish how many matches are correct or meaningful.

## Reproduce the run

From the source root, run the [benchmark](../tools/benchmark_quick.py) with Python 3.12 and access to a loopback port. No browser, optional packages, model or external connection is needed.

```sh
python3.12 tools/benchmark_quick.py > quick-local.json
```

The script uses temporary files. It writes names, file hashes, hardware, observations and timings to standard output. See the [recorded results](../benchmarks/quick_071.json) for all trials.

## Local results

These are median seconds on an Apple M1 with eight logical CPUs, 16 GiB RAM, macOS 13.4 arm64 and Python 3.12.16. First result means the application supplied the analytical data and the driver decoded it. Browser load and drawing time are outside this measurement.

| Fictional input | Quick rows / total | Launch to URL | Launch to ready | Launch to first result | Quick rerun | Deeper rerun |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Riverside market | 49 / 49 | 0.050 | 0.129 | 0.132 | 0.081 | 0.080 |
| Local notices | 500 / 1,200 | 0.051 | 0.208 | 0.221 | 0.171 | 0.492 |

On the small fixture the rerun difference is smaller than the polling interval. The larger fixture took longer to rerun in depth. Scope, matching methods, reference computation and transfer size all change together. These times cannot isolate the cost of a single method.

| Input | Unique matched post pairs in quick workspace | In deeper workspace | Added within quick selection | Added using later rows |
| --- | ---: | ---: | ---: | ---: |
| Riverside market | 27 | 31 | 4 | 0 |
| Local notices | 125 | 900 | 250 | 525 |

For the [built-in market example](../influence_observatory/riverside.csv), both runs cover twelve accounts over seven days and report two repeated wordings and one repeated link. Three additional pairs involve a small edit to a market announcement in `p29`. The fourth links `p27` and `p28` by TF–IDF similarity. One author supports a park closure and the other opposes it. Similar wording can mask the opposite position.

The larger file covers 60 accounts. Its quick result captures 125 repeated wordings and 125 repeated links. Both describe the same pairs in this fixture. Expanding to all rows yields 300 of each. The two lexical methods each test 17,379 candidates and each find 900 qualifying pairs on this synthetic text. Of the 775 added pairs, 250 already had both posts in the quick sample. Another 525 need at least one post outside that sample.

## Procedure

For each fixture, start three fresh processes with `python -m influence_observatory analyze FILE --no-open`. The driver reads the printed loopback URL and checks status every 20 ms. It retrieves the same result JSON that the page requests. Each session then reruns Quick overview and requests deeper analysis on its retained file. Each rerun checks the current job before starting and waits for its own completed result. The benchmark rejects discrepant repeat summaries, source changes, unstable measurements of content counts and disagreement on equal-text or URL witnesses within the same scope.

Measure elapsed wall time from launch to the printed URL, first ready status and first decoded JSON. These three columns are cumulative. The two rerun times each begin before requesting another job and end after decoding its result. The measurement includes command import, background work and loopback transfer where applicable. It excludes drawing the page, user interaction, save dialogs and installation. The results describe local runs with ordinary OS caching. Startup, polling and scheduling can dominate small files.

The second fixture arranges 1,200 posts by publication time across 60 days and 60 fictional accounts. Each day contains five notices. For every notice, one account shares it verbatim with the same link, another adds the word “today” and a fourth posts an unrelated diary entry. All 1,200 posts have distinct IDs. No fields identify which rows are copies. Quick overview's first 500 rows cover 25 days, so later days are completely absent. File order can hide different material in a different dataset.

## How to compare evidence

The overview groups repeated text by normalization and shared links by canonical URL. Those counts can include posts without dates or accounts. The advanced workspace embedded in each result additionally records evidence pairs among dated posts from distinct accounts. For the comparison below, a pair means two source post IDs counted once even if several methods find them. It is neither an account relationship nor a finding about intent.

Both configurations use a score floor of 70 and a maximum time gap of one day. The quick comparison includes normalized equality and canonical URL matches within the sample. It allows 5,000 candidates per layer and skips references. The deeper comparison includes those methods across the file and adds token-set Jaccard and TF–IDF cosine. It permits 100,000 candidates per layer and requests the [fixed reference](REFERENCE_EVALUATION.md) with seed 17 and 19 draws per family. Both runs use the civic reading profile. Neither fixture exceeded a layer budget.

Inspect the additional pairs in two disjoint sets. When both posts already belonged to the quick scope, the difference reflects the extra matching methods. When either post was outside that scope, a larger selection was necessary to see the pair. Some such pairs also require a different method. The full corpus determines TF–IDF weights.

The benchmark reads the analytical data embedded by each actual run, before the advanced workspace applies its interactive filters. It does not use the few example rows shown on the landing screen to estimate coverage. Frequent boilerplate can also pass a lexical threshold. More matches by themselves do not establish better interpretation.
