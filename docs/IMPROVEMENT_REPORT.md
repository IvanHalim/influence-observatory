# Grounded English stance extraction · v0.6.5

> Historical measurements below use their original revisions. For the current
> English rules see the [v0.6.6 regression](validation/EXTRACTION_066.md).
> The linked workspaces use the current grammar and the original model recording.

**The model returned 36 correct exact-topic directions where the grammar returned zero. The release missed the practical coverage target.** The opt-in model supports passage review. Keep the civic profile as default.

[Open the model comparison](../reports/Model_Narrative_Observatory.html) · [Run the lesson](../notebooks/Discovering_English_Issues.ipynb) · [Set up local inference](SETUP.md#local-model-setup) · [Reproduce the study](../MODEL_PROTOCOL.md#reproduction)

## Local model results

The [locked protocol](../MODEL_PROTOCOL.md) compares the corrected grammar and local Qwen3 4B on the same previously unscored [EZ-STANCE](https://aclanthology.org/2024.acl-long.838/) validation texts. The unit of scoring is an independently labeled directional post–topic pair. There are 202 pairs, 135 distinct posts, 62 collection keywords and eight domains. Discovery received no reference topics. The separate diagnostic received one reference topic per call after both discovery runs finished. The old v0.6.4 tests remain exposed regression evidence.

| Outcome | Corrected open-en | open-model | Model with supplied topic |
| --- | ---: | ---: | ---: |
| Texts with a discovered target | 58/135 | 70/135 | — |
| Exact topics found, any voice | 13/202 (6.4%) | 45/202 (22.3%) | — |
| Directional answers on exact topics | 0 | 43 (21.3%) | 157 (77.7%) |
| Correct answers / all pairs | 0/202 | 36/202 (17.8%) | 129/202 (63.9%) |
| Correct / answered | undefined | 36/43 (83.7%) | 129/157 (82.2%) |
| Macro F1 including abstentions | 0 | 0.299 | 0.719 |

All 36 newly correct pairs were model-only improvements. Neither profile got the other 166 pairs right. The increase of 17.8 percentage points had a descriptive 95% interval of 12.2–24.3 points, resampling whole keywords 2,000 times. Conditional accuracy had a 71.4–94.1% interval. These intervals describe variation across this sample. Unknown author overlap, shared events and possible pretraining exposure limit generalization.

Two gates passed on the point estimates, positive paired gain and at least 80% accuracy on answers. Correct coverage required **41** of 202. The model was **five short**. The 43 attempts include seven errors. Supplying the target changes the task and its prompt. Its stronger result cannot count toward the joint gate. No scoring or extractor changes were made in response to final outcomes. Reserve fresh data for future tuning.

### Where answers were lost

| Task and reference | Predicted support | Predicted opposition | Abstained or failed |
| --- | ---: | ---: | ---: |
| Joint · support | 15 | 5 | 95 |
| Joint · opposition | 2 | 21 | 64 |
| Supplied · support | 65 | 25 | 25 |
| Supplied · opposition | 3 | 64 | 20 |

The grammar abstained on all 115 support and 87 opposition judgments. In model discovery, 51 pairs had no overlap with a returned target and 25 had partial word overlap, which can include boundary or paraphrase mismatches. Two matched topics had no author direction. Seven directions were reversed. The remaining 81 missed pairs came from rejected outputs.

The validator rejected 57/135 discovery responses. Evidence was absent or ambiguous on 39 texts (56 pairs), speaker checks failed on 17 (24 pairs), and one response failed structural validation (one pair). A single bad reading invalidates the whole response. Ten other texts had no resolved claim and 68 were analyzed. In the supplied operation 16 responses failed evidence checks and 26 failed speaker checks. No call timed out or exhausted its budget. Count rejected readings separately from verified semantic errors. Rejections can also include a defensible interpretation that a conservative check could not ground.

All 516 accepted discovery fields reconstructed for the model and all 274 for the grammar. The supplied check verified 628 fields with eight explicitly absent mention fields. The model emitted 131 distinct topics summed over texts, including 80 outside the available judgments. Annotation is incomplete, so extra-target precision is unknown. Mean best token F1 rose from 0.109 to 0.296. Allowing a single leading article difference yielded 46 topic matches and 37 correct joint answers instead of 45 and 36. The exact gate is unchanged. Target sense, broader equivalence, unsupported inferences and wrong speakers in accepted readings still require [blind independent judgments](../OPEN_EVALUATION.md#blind-annotation-and-continuation).

### Domain comparison

The grammar returned zero directional answers in every domain. Each result below shows correct / answered. Compare these counts with the full pair denominator.

| Domain | Texts | Pairs | Joint | Supplied |
| --- | ---: | ---: | ---: | ---: |
| Education and culture | 13 | 21 | 4/5 | 17/20 |
| Sports | 24 | 33 | 4/4 | 23/27 |
| World events | 13 | 22 | 6/6 | 13/15 |
| Consumption and entertainment | 24 | 37 | 5/6 | 23/28 |
| Rights | 15 | 25 | 4/6 | 17/19 |
| Environmental protection | 14 | 20 | 3/3 | 8/11 |
| COVID-19 | 20 | 26 | 3/5 | 16/22 |
| Politics | 12 | 18 | 7/8 | 12/15 |

### Measured run

On 20 December 2026, an Apple M1 with 16 GiB on macOS 13.4 ran Python 3.12.16, llama-cpp-python 0.3.16 with Metal enabled, four CPU threads and Qwen3-4B-Instruct-2507 Q4_K_M. The local weight file takes 2.50 GB. The full command took 661.5 seconds, excluding installation, download and sample preparation. Corrected grammar discovery took 0.023 seconds, model discovery 442.5 seconds and supplied stance 217.6 seconds. All 337 model calls were fresh, totaling 164,601 prompt tokens and 5,875 generated tokens. The command's reported maximum resident size was about 1.0 GiB. This process statistic does not measure total unified memory, GPU allocations or the memory required to run the model.

The [aggregate file](../benchmarks/model_evaluation.json) records input, source, configuration and output hashes, counts by domain, class metrics, errors and uncertainty. Offline rescoring from private inputs and predictions reproduced it. A second counting pass agreed on both confusion matrices and joint counts. The public package contains only aggregate external results. The retained [development replay](../data/model_case/recorded.jsonl) supports offline source inspection without exposing external posts.

## How to inspect an answer

1. Open [the model report](../reports/Model_Narrative_Observatory.html) offline. Select **Narrative → Targets and claims → rent control**. Read the full source, then compare the open-en baseline with the model. On m01 the model reads “a disaster for housing supply” as opposition. On m02 it reads “exactly what this city needs” as support. Both are evaluative. On m03 it preserves the explicit objection.
2. On m04 check that the target still says “new rent control policy”. The model called the basis evaluative despite the explicit verb. On m06 criticism applies to implementation. On m08 the two targets carry opposite directions. Check the entire passage for qualifications.
3. On m10 the names Ann and Jo conflict. Validation blocked the model's attribution. On m11 a sarcasm marker blocked the proposed reading. Both are flagged failures. The missing reference in m12 instead produced an empty answer. In m15 a supplied parent resolves the issue, with no invented mention span in the reply. The quoted m16 position belongs to Drew.
4. Enter a reviewer name. Correct or reject a stance, then export review history. Restore it on a fresh copy of the same report. Under **Account → Summary and positions** switch from predictions to reviewed annotations. The original evidence and model response remain available. A different model, input or grammar revision requires reassessment.

These cases were written for development. Another [diagnostic](../data/model_case/diagnostic.json) asked “Why ban scooters? They get us to work on time.” The selected model assigned opposition to scooters in discovery, yet supplied-target classification returned support. Opposition to the ban and opposition to its object are different. A proposed reading always needs source review.

## Implementation and cost controls

The model accepts a JSON projection of the post text, type and permitted context. Discovery makes one structured generation per eligible post. It can propose any supported target without a grammar candidate list. The worker has no action or tool interface. It escapes chat delimiters, constrains generation with a grammar, then passes the result through [grounding checks](../influence_observatory/model_grounding.py). The separate diagnostic adds exactly one supplied target and asks only for the author's stance and basis.

The validator reconstructs the full field or a unique passage and a unique nested target, using Unicode code points from the original. A context-only reply can omit the second span. It rejects malformed labels, ambiguous spans, conflicting attribution and unsupported readings. A failed occurrence withholds the response. Correct offsets do not establish interpretation. Target grouping uses a normalized label. Claim grouping also considers the actual passage, speaker, context and UTC day. Neither target identity nor an apparent change across time establishes personal beliefs or intent.

A separate local process runs the pinned model. At most 4,000 characters per field, 2,000 context characters and 4,096 tokens including the reserved generation are allowed. One call gets up to 45 seconds and 320 discovery tokens or 24 supplied tokens. The standard session stops at 500 calls or 2,400 seconds. There is no repair or fallback. Checkpoint entries bind the complete input, operation, model digest, prompt, grammar, schema and decoding. A resumed journal retains the first result, including failures. The active time budget counts earlier request durations. It does not charge time while the program is closed. A response is recorded only after the call returns. A hard interruption during a call can require that call again.

The second development run took 28.77 seconds across 16 calls on this machine. It returned 12 analyzed posts, two abstentions and two rejected responses. Rebuilding [the recorded example](../data/model_case/SOURCE.md) makes zero model calls. The first development run missed the contextual reply, and a longer prompt did not solve the scooter error. The study uses the second prompt and an additional check on ungrounded supplied-target agreement. All changes preceded access to the final outcomes.

# English issue discovery and review · v0.6.4

**Use the experimental profile to find passages worth reading. Keep the civic profile as default.** The new grammar recovered 420 exact focal targets on 1,170 eligible encyclopedia claims. It missed the precision threshold. In an independent comment test neither profile recovered an exact topic with a directional author position on any of 1,914 judged pairs.

[Open the offline comparison](../reports/Open_Narrative_Observatory.html) · [Run the lesson](../notebooks/Discovering_English_Issues.ipynb) · [Check the evaluation](../OPEN_EVALUATION.md) · [Read the plan and baseline](OPEN_PLAN.md)

## Reproduction and review fixes

On 19 December 2026 we extracted clean archives of the pre-change commit
`319c202` and merged commit `66cca08`. The former passed 143 tests and
reproduced the baseline apart from environment and cost measurements.
The latter passed 168 tests and four Chromium suites. Its 175-file v0.6.3
ZIP matched the previous archive byte for byte (SHA-256
`9f5e7abed96635581419b615560dc26661a83eef7f71f6c1d66ecaaa83d40bbc`).
Fresh downloads of IBM, VAST and three Hansard responses matched the pinned
hashes. The environmental probe, both English sample files and all 1,286 IBM
audit rows reproduced byte for byte. Only timings and memory peaks changed
in the full English evaluation. These runs replicate previously seen results.

The [additional social post test](../OPEN_EVALUATION.md#ez-stance-social-posts)
became possible when the EZ-STANCE archive downloaded successfully. We froze
a [separate protocol](../OPEN_EZ_PROTOCOL.md) before evaluation and kept the
inference code fixed. Open-en recovered 122 of 2,663 reference topics. Neither
profile recovered an exact topic together with an author direction on any of
1,721 directional pairs. Keep the tool for locating passages and check the
speaker and direction manually.

The v0.6.4 update corrects two issues after extraction. A reviewer can tag a
quote as the author's stance. That evidence now stays under reported speech
and cannot create an apparent reversal in the author's timeline. Adding a
workflow note, bookmark or status now leaves Node account and pair analysis
identifiers unchanged, as in the browser. The complete portable history still
retains those events. The saved correction remains compatible. The extractor
revision stays at `0.6.3-r1`.

## Original discovery implementation

At clean commit `319c202159c9224236d104397ae04d4e6b2bb748`, the five-target `civic-patterns` registry passed 15/15 exposed stance examples and emitted no targets on 116 usable external records. Both results reproduced. This release retains that comparator at revision `0.5.0-r3`. The checkout was already at package version 0.6.2. This opt-in extension uses 0.6.3 and leaves [v0.7](ROADMAP.md) for the planned cross-community work.

The new `open-en` path uses a deterministic English clause grammar with open noun and action arguments. A registry cannot name a new proposal. Sentence similarity can find related posts but does not locate the speaker, argument and negation. A local grammar gave us exact source coordinates and an offline, CPU-only testable implementation without model installation. Its vocabulary of predicates limits recall.

1. Import text with explicit English metadata. Retain source IDs, raw rows, post type, quotes and linked context. Separate quotations and named speech before recognizing predicates. Treat instructions inside text as data. The grammar has no execution, file or network interface.
2. Extract a stance verb's object, a constrained “we should/must” action, a descriptive subject or the object of a public inquiry. Preserve the full qualifying passage and a separate nested target span. Normalize only the label. A speaker can support one object and oppose another. Missing speaker evidence, sarcasm markers and ambiguity can withhold a claim. No frame extraction or pronoun resolution is promised.
3. Validate source identity, half-open Unicode code-point slices, labels, speaker roles and claim links. Hash normalized targets for browsing. Group recurring propositions more narrowly by target, interpretation, voice, UTC day, source wording and context. Revalidate cached predictions, then bind identifiers to inputs and interpretation. A source slice establishes location only.
4. Embed both runs in one local HTML report. Retain original predictions and append reviewer events. Account timelines and statement comparisons can apply the reviewed stance layer. Incompatible histories require reassessment. Apparent opposition across dates can reflect a correction, new circumstances or changed views. No assertion about identity, affiliation, intent or coordination follows.

See [the codebook](NARRATIVE_CODEBOOK.md) and [schema and migration notes](OBSERVATION_SCHEMA.md#english-discovery-and-review-compatibility). There is no supplied-target mode. A categorical rule match has no probability interpretation.

## Walkthrough

Use [the ready-to-open report](../reports/Open_Narrative_Observatory.html) or rebuild it. The following commands work from the project root with Python 3.10+ and the Europe/London time-zone database.

```sh
python tools/build_open_case.py --out outputs/commons.html
python -m influence_observatory --input data/open_case/posts.jsonl data/open_case/context.jsonl --accounts --namespace hansard --assume-timezone Europe/London --source-card data/open_case/source.json --narrative-profile open-en --methods normalized jaccard tfidf --min-similarity 0 --title "English issue discovery · Commons debates and notices" --out outputs/issues.html
```

1. Choose **Narrative → Compare positions** and select **new clause 29**. The two Railways Bill paragraphs share an object. Lewis Cocking supports it. Ben Spencer describes what the clause would do. Compare their exact passages. No recurring claim joins them.
2. Under **Targets and claims**, choose **new clause 1**. Open Tom Collins's record. The civic result abstains. The open result marks opposition. Check the source link or the raw record for the debate title. The extracted label alone cannot disambiguate the many bills with a first clause.
3. Enter a reviewer name under **Review files**. In **Stance · opposition** expand **Review target**, enter `Sustainable Aviation Fuel Bill · new clause 1` and save. This is a reviewer clarification. Only the original phrase is verbatim. Inspect the history and the original claim, which remains independently reviewable.
4. **Export review history** and restore the JSON in a fresh copy of the matching report. Alternatively restore [the current automated example](../data/open_case/example_review_066.json) in a clean session. Open **Account**, choose **hansard / 5087**, then **Summary and positions**. Switch to reviewed annotations to see the correction. The full evidence export includes both machine runs, imported data and the event history.

The [selection and attribution record](../data/open_case/SOURCE.md) separates the 21 initial records from a single follow-up paragraph selected after freeze to demonstrate a repeated target. The primary sample includes 15 Hansard paragraphs and six social notices. It informed development. The follow-up is outside the independent evaluation. All 22 are unlabeled. Two remain undated and reviewable.

| Observation on the 22 records | civic-patterns | open-en |
| --- | ---: | ---: |
| Records with a target | 0 | 11 |
| Distinct normalized targets | 0 | 14 |
| Claim occurrences | 0 | 15 |
| Partial / abstained | 0 / 22 | 11 / 11 |
| Recurring equivalent claims | 0 | 0 |

The open path found a named aviation bill, rail clauses and a policing inquiry without registering those topics. It recovered an issue in just one of six social notices. It missed a Finance Bill agenda and emitted broad subjects such as “many flights”. An agenda or ambiguous expression can lack a supported predicate. Every emitting record had unresolved text. No accuracy estimate comes from this example.

The [original UK example](../reports/UK_Parliament_Observatory.html) was rebuilt from 249 posts and 526 eligible observations. Its parliamentary profile, saved case readings and frozen MiniLM vectors remain separate. Browser checks exercised agenda evidence, framing, pair review, timing and graded similarities. No weights were downloaded or re-encoded.

## Evidence and decision

The [protocol](../OPEN_PROTOCOL.md) and [stance supplement](../OPEN_STANCE_PROTOCOL.md) preceded final runs. The comparison passes only English, plain text and opaque IDs into external inference. The IBM label describes a focal target. Debate Pro/Con is never used as speaker stance. VAST supplies comment–topic direction under a stricter joint discovery task. [Full counts, transformations, acquisition and licenses](../OPEN_EVALUATION.md) · [Machine results](../benchmarks/open_evaluation.json) · [Row audit](../benchmarks/open_targets.jsonl)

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

VAST contributes 786 distinct comments. The 924 support and 990 opposition pairs all lacked a matching directional answer. Both joint macro-F1 values are zero. Accuracy conditional on an answer is undefined. This result cannot assess stance given a supplied topic. With exact precision below 75% and no independent attribution or grouping study, the [adoption gates](../OPEN_PROTOCOL.md#prospective-adoption-gate) fail even though coverage, recall gain and compute cost pass. These tests are now exposed to future changes.

## Practical limits and costs

Tested on Apple M1, eight CPU cores, 16 GiB RAM, arm64 macOS 13.4, Python 3.12.16. One worker processes one record at a time. No hosted calls, inference transport, GPU, model cache or weights are required. Use the standard library for inference. For Python on systems lacking zoneinfo data, install `tzdata` to rebuild this specific report. The bundled HTML is about 575 KiB. Plan for roughly 60 MiB of extracted project files, plus optional notebook and browser dependencies.

| One observed pass | Civic cold / warm | Open cold / warm | Open peak traced MiB cold / warm |
| --- | ---: | ---: | ---: |
| 512 development records, inference through grouping | 140 / 51 ms | 556 / 389 ms | 3.68 / 1.98 |
| 22-row import through saved HTML | 85 / 38 ms | 106 / 64 ms | 5.31 / 5.11 |

The first row is from the original study. The v0.6.4 rebuild in the second row includes both profiles on the open path and recomputes the civic comparison. Warm hits still require validation and regrouping. Python allocation tracing omits the populated cache and process overhead. Latencies exclude browser display and startup. Fresh interpreter plus grammar imports took a separate median 36.5 ms. These are single-machine observations. [End-to-end record](../benchmarks/open_case_cost.json)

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
node tools/validate_open_browser.cjs reports/Open_Narrative_Observatory.html
python tools/package_release.py
python tools/validate_release.py --tests --browser
```

The [baseline note](OPEN_PLAN.md) records the initial missing-Node errors. With Node on PATH all 143 original tests passed. Git warns about a synthetic attributes file during packaging tests. Python 3.15 also reported pre-existing SQLite resource warnings. The main verification used Python 3.12. All 175 tests passed, including controlled invalid output, missing-module and clock failures, both review regressions and five social diagnostic tests. Full external reruns produced identical non-cost fields and byte-identical IBM row audits. The [updated lesson](../benchmarks/open_notebook_validation.json) executed all 13 code cells in a fresh local kernel. The sandbox initially blocked Jupyter's loopback socket. The external kernel ran with loopback access.

[Discovery](../benchmarks/open_browser.json), [civic Narrative](../benchmarks/narrative_browser_validation.json), [Account](../benchmarks/account_browser_validation.json) and [Parliament](../benchmarks/parliament_browser_validation.json) browser checks passed without automatic HTTP requests or JavaScript errors. These cover keyboard operation, 390-pixel layouts, duplicate restore, stale histories and source validation. The archive verifier checks manifest hashes, frozen code identities and byte-identical offline rebuilds. Browser event timestamps and IDs vary when a reviewer makes a new decision.

## Continuation

Two independent readers and adjudication are still needed. Start with the [blank pilot and adjudication format](../OPEN_EVALUATION.md#blind-annotation-and-continuation) before collecting a fresh permissioned study across issues, threads, authors and time windows. Measure speaker attribution, evidence adequacy, grouping, longitudinal pair retrieval and analyst time separately. No independent human annotation or time savings are claimed. Keep this revision fixed for reproduction and reserve new data for future tuning.
