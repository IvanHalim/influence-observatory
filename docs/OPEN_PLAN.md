# English narrative discovery increment

## Starting point and decision

The clean working tree on 19 December 2026 is 319c202159c9224236d104397ae04d4e6b2bb748.
README describes the v0.6 series, package version 0.6.2. Use 0.6.3 for this
opt-in research increment. Leave the v0.7 cross-community work on the roadmap.

* Inspect the importer, local civic grammar, account projections, browser/Node
  readers and validation reports. Run the suite and lightweight evaluation on a
  clean archive. Keep the run separate from the historical release benchmarks.
* Add a deterministic, source-slicing grammar for explicit English predicates and
  issue subjects. Reuse eligibility, import, queue, report and account machinery.
  A topic dictionary cannot discover arbitrary objects. Embedding similarity alone
  does not locate who endorsed what. A generative model would add weights,
  hardware variance and another source of ungrounded spans. Prefer an auditable
  grammar with measurable misses and no downloads at inference.
* Index normalized target strings separately from full speaker- and scope-aware
  propositions. Require reconstructable spans. Bind cache and reviews to revision,
  config and full source context. Embed both passes for offline comparison.
* Follow [the frozen protocol](../OPEN_PROTOCOL.md) before inspecting held-out results.
  Keep exposed, authored, independent and unlabeled evidence separate. Use the
  existing backend unless every prospective adoption condition passes.
* Rebuild the Parliament case and a compact source-attributed example, exercise
  restoration, keyboard and narrow-screen review, run a fresh notebook kernel
  and test offline builds from the allowlisted source archive.

## Resource and collection plan

One CPU worker, one record at a time. Cap input at 10,000 records by default,
20,000 code points per field, bounded context, 64 target occurrences per record
and a cooperative deadline. Keep failed rows visible. Budget 10 s and 128 MiB
of traced allocations for a cold 512-record short-text evaluation. No paid calls,
weights or inference transport. Record actual environment and timing separately.

Before any predictions, select English Commons debate paragraphs containing
first-person support or opposition on 24 February and 15 October 2025 and
10 June 2026 in source order, up to six per date, preserving the full paragraph
and speaker. Include the first six English-labeled social posts from the bundled
Parliament sample in file order as an unenriched coverage check. Keep selection
limits, source availability, any deviations and exact transforms with the data.
This deliberately enriches for explicit positions. It cannot estimate accuracy
or the frequency of support in any wider population.

## Baseline

Ran in a separate tree produced by `git archive HEAD` on arm64 macOS 13.4.
`python3 -m unittest discover -s tests` with Homebrew Python 3.15.2 produced
22 errors in 143 tests, all tracing to missing Node on PATH. With Python 3.12.16
and Node 24.22.3 on PATH the same 143 tests passed. A repeat on 3.15.2 with Node also passed. On 3.15.2,
`python3 tools/evaluate_narratives.py` reproduced 15/15 exposed speaker-target
stance readings, 37 exact evidence slices and zero target emissions on the 116
eligible claims of the known two-motion diagnostic (119 total). See the
[separate baseline](../benchmarks/civic_baseline_319c.json). Independent longitudinal
pair accuracy and analyst time savings remain unknown.
