# English issue discovery and review · v0.6.3

**Use the experimental profile to find passages worth reading. Keep the civic profile as default.** The new grammar recovered 420 exact focal targets on 1,170 eligible encyclopedia claims. It missed the precision threshold. In an independent comment test neither profile recovered an exact topic with a directional author position on any of 1,914 judged pairs.

[Open the offline comparison](Open_Narrative_Observatory.html) · [Run the lesson](Discovering_English_Issues.ipynb) · [Check the evaluation](OPEN_EVALUATION.md) · [Read the plan and baseline](OPEN_PLAN.md)

## What changed

At clean commit `319c202159c9224236d104397ae04d4e6b2bb748`, the five-target `civic-patterns` registry passed 15/15 exposed stance examples and emitted no targets on 116 usable external records. Both results reproduced. This release retains that comparator at revision `0.5.0-r3`. The checkout was already at package version 0.6.2. This opt-in extension uses 0.6.3 and leaves [v0.7](ROADMAP.md) for the planned cross-community work.

The new `open-en` path uses a deterministic English clause grammar with open noun and action arguments. A registry cannot name a new proposal. Sentence similarity can find related posts but does not locate the speaker, argument and negation. A local grammar gave us exact source coordinates and an offline, CPU-only testable implementation without model installation. Its vocabulary of predicates limits recall.

1. Import text with explicit English metadata. Retain source IDs, raw rows, post type, quotes and linked context. Separate quotations and named speech before recognizing predicates. Treat instructions inside text as data. The grammar has no execution, file or network interface.
2. Extract a stance verb's object, a constrained “we should/must” action, a descriptive subject or the object of a public inquiry. Preserve the full qualifying passage and a separate nested target span. Normalize only the label. A speaker can support one object and oppose another. Missing speaker evidence, sarcasm markers and ambiguity can withhold a claim. No frame extraction or pronoun resolution is promised.
3. Validate source identity, half-open Unicode code-point slices, labels, speaker roles and claim links. Hash normalized targets for browsing. Group recurring propositions more narrowly by target, interpretation, voice, UTC day, source wording and context. Revalidate cached predictions, then bind identifiers to inputs and interpretation. A source slice establishes location only.
4. Embed both runs in one local HTML report. Retain original predictions and append reviewer events. Account timelines and statement comparisons can apply the reviewed stance layer. Incompatible histories require reassessment. Apparent opposition across dates can reflect a correction, new circumstances or changed views. No assertion about identity, affiliation, intent or coordination follows.

See [the codebook](NARRATIVE_CODEBOOK.md) and [schema and migration notes](OBSERVATION_SCHEMA.md#english-discovery-and-review-compatibility). There is no supplied-target mode. A categorical rule match has no probability interpretation.

## Walkthrough

Use [the ready-to-open report](Open_Narrative_Observatory.html) or rebuild it. The following commands work from the project root with Python 3.10+ and the Europe/London time-zone database.

```sh
python tools/build_open_case.py --out outputs/commons.html
python -m influence_observatory --input data/open_case/posts.jsonl data/open_case/context.jsonl --accounts --namespace hansard --assume-timezone Europe/London --source-card data/open_case/source.json --narrative-profile open-en --methods normalized jaccard tfidf --min-similarity 0 --title "English issue discovery · Commons debates and notices" --out outputs/issues.html
```

1. Choose **Narrative → Compare positions** and select **new clause 29**. The two Railways Bill paragraphs share an object. Lewis Cocking supports it. Ben Spencer describes what the clause would do. Compare their exact passages. No recurring claim joins them.
2. Under **Targets and claims**, choose **new clause 1**. Open Tom Collins's record. The civic result abstains. The open result marks opposition. Check the source link or the raw record for the debate title. The extracted label alone cannot disambiguate the many bills with a first clause.
3. Enter a reviewer name under **Review files**. In **Stance · opposition** expand **Review target**, enter `Sustainable Aviation Fuel Bill · new clause 1` and save. This is a reviewer clarification. Only the original phrase is verbatim. Inspect the history and the original claim, which remains independently reviewable.
4. **Export review history** and restore the JSON in a fresh copy of the matching report. Alternatively restore [the automated example](data/open_case/example_review.json) in a clean session. Open **Account**, choose **hansard / 5087**, then **Summary and positions**. Switch to reviewed annotations to see the correction. The full evidence export includes both machine runs, imported data and the event history.

The [selection and attribution record](data/open_case/SOURCE.md) separates the 21 initial records from a single follow-up paragraph selected after freeze to demonstrate a repeated target. The primary sample includes 15 Hansard paragraphs and six social notices. It informed development. The follow-up is outside the independent evaluation. All 22 are unlabeled. Two remain undated and reviewable.

| Observation on the 22 records | civic-patterns | open-en |
| --- | ---: | ---: |
| Records with a target | 0 | 11 |
| Distinct normalized targets | 0 | 14 |
| Claim occurrences | 0 | 15 |
| Partial / abstained | 0 / 22 | 11 / 11 |
| Recurring equivalent claims | 0 | 0 |

The open path found a named aviation bill, rail clauses and a policing inquiry without registering those topics. It recovered an issue in just one of six social notices. It missed a Finance Bill agenda and emitted broad subjects such as “many flights”. An agenda or ambiguous expression can lack a supported predicate. Every emitting record had unresolved text. No accuracy estimate comes from this example.

The [original UK example](UK_Parliament_Observatory.html) was rebuilt from 249 posts and 526 eligible observations. Its parliamentary profile, saved case readings and frozen MiniLM vectors remain separate. Browser checks exercised agenda evidence, framing, pair review, timing and graded similarities. No weights were downloaded or re-encoded.

## Evidence and decision

The [protocol](OPEN_PROTOCOL.md) and [stance supplement](OPEN_STANCE_PROTOCOL.md) preceded final runs. The comparison passes only English, plain text and opaque IDs into external inference. The IBM label describes a focal target. Debate Pro/Con is never used as speaker stance. VAST supplies comment–topic direction under a stricter joint discovery task. [Full counts, transformations, acquisition and licenses](OPEN_EVALUATION.md) · [Machine results](benchmarks/open_evaluation.json) · [Row audit](benchmarks/open_targets.jsonl)

| Evidence and unit | civic-patterns | open-en |
| --- | ---: | ---: |
| Known diagnostic, exact IBM targets | 0/116 | 50/116 |
| Reserved 28 IBM motions, emitting rows | 0/1,170 | 678/1,170 |
| Reserved exact string precision | undefined | 420/678 (61.9%) |
| Reserved exact recall | 0% | 420/1,170 (35.9%) |
| VAST exact topics, judged directional pairs | 0/1,914 | 55/1,914 |
| VAST exact topic and directional answers | 0/1,914 | 0/1,914 |
| Exposed challenges, correct speaker–target stance | 5/28 | 28/28 |
| Exposed equivalent pairs missed | 3/4 | 2/4 |
| Exposed false merges among negative pairs with both claims | 2/3 | 0/12 |

The held-out IBM comparison excludes 66 incompatible claims from 1,236. A paired bootstrap over motions estimates a 95% descriptive recall gain interval of 31.6–40.3 percentage points. All 2,716 returned target and passage fields reconstructed. Of 258 mismatches, 121 dropped a leading article and 94 were entirely disjoint from the reference. All count as errors. The strict grouping also missed a support/back paraphrase. Tiny development sets with different coverage cannot establish a general grouping advantage.

VAST contributes 786 distinct comments. The 924 support and 990 opposition pairs all lacked a matching directional answer. Both joint macro-F1 values are zero. Accuracy conditional on an answer is undefined. This result cannot assess stance given a supplied topic. With exact precision below 75% and no independent attribution or grouping study, the [adoption gates](OPEN_PROTOCOL.md#prospective-adoption-gate) fail even though coverage, recall gain and compute cost pass. These tests are now exposed to future changes.

## Practical limits and costs

Tested on Apple M1, eight CPU cores, 16 GiB RAM, arm64 macOS 13.4, Python 3.12.16. One worker processes one record at a time. No hosted calls, inference transport, GPU, model cache or weights are required. Use the standard library for inference. For Python on systems lacking zoneinfo data, install `tzdata` to rebuild this specific report. The bundled HTML is about 575 KiB. Plan for roughly 60 MiB of extracted project files, plus optional notebook and browser dependencies.

| One observed pass | Civic cold / warm | Open cold / warm | Open peak traced MiB cold / warm |
| --- | ---: | ---: | ---: |
| 512 development records, inference through grouping | 140 / 51 ms | 556 / 389 ms | 3.68 / 1.98 |
| 22-row import through saved HTML | 90 / 40 ms | 146 / 66 ms | 5.30 / 5.11 |

The second row includes both profiles on the open path and recomputes the civic comparison. Warm hits still require validation and regrouping. Python allocation tracing omits the populated cache and process overhead. Latencies exclude browser display and startup. Fresh interpreter plus grammar imports took a separate median 36.5 ms. These are single-machine observations. [End-to-end record](benchmarks/open_case_cost.json)

The importer defaults to 10,000 retained records (100,000 hard ceiling) and a million scanned rows. Oversized primary text above 20,000 code points is an import issue. Record limits stop the import explicitly. The open profile accepts at most 20,000 code points per source field, 20,000 total context characters by default, 64 target occurrences per row and 160 code points or 16 words per candidate. Additional reported-only markers can accompany those occurrences. The batch deadline is 30 seconds. Set `max_context_chars` up to 80,000 and `timeout_ms` up to 300,000 in the Python config. The deadline is cooperative between extraction steps. It cannot preempt a running expression and excludes regrouping, the civic comparator and report construction. Timed-out and unfinished rows carry an explicit reason. No truncation or fallback is used. Timing near the limit can vary. No resource failures occurred in the measured comparisons.

## Verification

Run from the source root. Use Node 18+ on PATH for account queries and tests. We used Node 24.22.3, Playwright Core 1.62.1 and Chrome 158.0.8127.110. For optional browser suites install the locked dependencies with `npm ci` and set `OBSERVATORY_CHROME` to a local Chrome executable. For the notebook install `.[notebook]`. Acquisition of external test files is separate from the offline commands.

```sh
python -m unittest discover -s tests -q
python tools/evaluate_narratives.py
python tools/evaluate_open.py --output outputs/open
python tools/build_open_case.py --measure outputs/open_case_cost.json
python tools/build_parliament_case.py --out outputs/parliament.html
python tools/validate_narrative_notebook.py --open-en --write-outputs
node tools/validate_open_browser.cjs Open_Narrative_Observatory.html
python tools/package_release.py
python tools/validate_release.py --tests --browser
```

The [baseline note](OPEN_PLAN.md) records the initial missing-Node errors. With Node on PATH all 143 original tests passed. Git warns about a synthetic attributes file during packaging tests. Python 3.15 also reported pre-existing SQLite resource warnings. The main verification used Python 3.12. All 168 tests passed, including controlled invalid output, missing-module and clock failures alongside real grammar runs. Full external reruns produced identical non-cost fields and byte-identical row audits. The [lesson](benchmarks/open_notebook_validation.json) executed all 12 code cells in a fresh local kernel. The sandbox initially blocked Jupyter's loopback socket. The external kernel ran with loopback access.

[Discovery](benchmarks/open_browser.json), [civic Narrative](benchmarks/narrative_browser_validation.json), [Account](benchmarks/account_browser_validation.json) and [Parliament](benchmarks/parliament_browser_validation.json) browser checks passed without automatic HTTP requests or JavaScript errors. These cover keyboard operation, 390-pixel layouts, duplicate restore, stale histories and source validation. The archive verifier checks manifest hashes, frozen code identities and byte-identical offline rebuilds. Browser event timestamps and IDs vary when a reviewer makes a new decision.

## Continuation

Two independent readers and adjudication are still needed. Start with the [blank pilot and adjudication format](OPEN_EVALUATION.md#blind-annotation-and-continuation) before collecting a fresh permissioned study across issues, threads, authors and time windows. Measure speaker attribution, evidence adequacy, grouping, longitudinal pair retrieval and analyst time separately. No independent human annotation or time savings are claimed. Keep this revision fixed for reproduction and reserve new data for future tuning.
