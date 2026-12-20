# Documentation

[Start with a CSV](../README.md#quick-start) · [Choose a profile](WORKFLOWS.md#choose-a-narrative-profile) · [Setup by workflow](SETUP.md) · [Apply or verify a ZIP](UPDATE_INSTRUCTIONS.md)

## Quick overview

[Columns and file limits](QUICK_INPUTS.md) · [Saving, privacy and recovery](LOCAL_SESSION.md) · [Measured speed and coverage](QUICK_MEASUREMENTS.md)

See the fictional Riverside market in the [desktop](images/overview-desktop.png) and [phone](images/overview-mobile.png) layouts. To inspect the posts yourself, run `influence-observatory analyze` and choose **Try an example**.

## Work with evidence

| Task | Guide | Example to open locally |
| --- | --- | --- |
| Investigate sharing groups and reviewed claims | [Walkthrough](COMMUNITY_WALKTHROUGH.md) · [Dataset contract](DATASET_CONTRACT.md) · [Methods](COMMUNITY_METHODS.md) | [Fictional harbour](../reports/Community_Observatory.html) |
| Compare words, links and post times | [Imports and matching rules](WORKFLOWS.md) · [Workload guide](PERFORMANCE.md) | [Fictional explorer](../reports/Influence_Observatory.html) |
| Inspect originals, missing data and conflicts | [Honduras extract and bias](REAL_WORLD_DATA.md) | [Review desk](../reports/Real_World_Observatory.html) |
| Follow a publication history or export a view | [Account queries](WORKFLOWS.md#account-queries) · [Observation schema](OBSERVATION_SCHEMA.md) | [Workspace tour](../reports/Workspace_Guide.html) · [Civic archive](../reports/Account_Observatory.html) |
| Inspect claims, frames and corrections | [Review steps](WORKFLOWS.md#review-and-restore) · [Codebook](NARRATIVE_CODEBOOK.md) | [Fictional park debate](../reports/Narrative_Observatory.html) |
| Compare an English description and endorsement | [Commons walkthrough](IMPROVEMENT_REPORT.md#walkthrough) · [Source selection](../data/open_case/SOURCE.md) | [English rules](../reports/Open_Narrative_Observatory.html) |
| Compare recorded readings with the grammar | [Replay](SETUP.md#replay-the-recorded-model) · [Inspect an answer](IMPROVEMENT_REPORT.md#how-to-inspect-an-answer) | [Fictional model pilot](../reports/Model_Narrative_Observatory.html) |
| Relate a briefing to dated posts on two platforms | [Parliament case study](UK_PARLIAMENT_CASE_STUDY.md) · [Snapshot limits](../data/parliament_bluesky/SOURCE.md) | [UK Parliament](../reports/UK_Parliament_Observatory.html) |

## Lessons

Use the [notebook setup](SETUP.md#notebooks). The first four lessons retain their historical implementations or outputs.

1. [Build the explorer](../notebooks/Build_Influence_Observatory_Step_by_Step.ipynb) covers normalization, scoring, matching and reference shuffles.
2. [Integrate real data](../notebooks/Real_World_Integration_and_Review.ipynb) investigates an attributed convenience sample.
3. [Review narratives](../notebooks/Narrative_Intelligence_and_Review.ipynb) traces civic readings to source spans.
4. [Compare account histories](../notebooks/Account_Histories_Communities_and_Review.ipynb) uses Node to compute views with the browser's analysis code.
5. [Discover English issues](../notebooks/Discovering_English_Issues.ipynb) separates v0.6.6 regression evidence from the historical model study.
6. [Communities, claims and context](../notebooks/Communities_Claims_and_Context.ipynb) reproduces the teaching study with the offline engine and tests when a constrained comparison fails.

## Evaluation records

For v0.7 see [verification and measurements](validation/V07_VALIDATION_REPORT.md), the [prespecified comparison](REFERENCE_EVALUATION.md) and the [unlabeled parliamentary case](COMMUNITY_WALKTHROUGH.md#parliamentary-notices).

Read the [data cards](DATA_CARD.md) before interpreting results. Demonstrations and developer-visible tests show how the software works. Previously inspected studies now provide regression evidence. For exact historical reproduction use the indicated revision, including its evaluator, frozen inputs and protocol. Keep private study directories outside the source tree.

| Evidence | What was measured | Reproduction and interpretation |
| --- | --- | --- |
| v0.6.6 exposed regression | Revised English grammar on previously seen data | [Before and after](validation/EXTRACTION_066.md) · [Aggregates](../benchmarks/open_regression_066.json). No new held-out partition. |
| v0.6.5 model discovery, `4a62341` | 45 exact topics, 43 directional answers, 36 correct on 202 pairs from 135 posts | [Protocol and commands](../MODEL_PROTOCOL.md#reproduction) · [Results](IMPROVEMENT_REPORT.md#local-model-results) · [Aggregates](../benchmarks/model_evaluation.json). Seven directions were wrong. |
| v0.6.5 supplied-topic diagnostic | 129 correct among 157 answers on 202 pairs | [Separate prompt and task](../MODEL_PROTOCOL.md). The reference topic was provided. Exclude these answers from discovery. |
| v0.6.4 grammar, `b1279e5` | IBM arguments, 420/1,170 targets recovered and 420/678 exact precision (61.9%). VAST, no exact-topic author direction on 1,914 eligible pairs. | [Plan](OPEN_PLAN.md) · [IBM protocol](../OPEN_PROTOCOL.md) · [VAST supplement](../OPEN_STANCE_PROTOCOL.md) · [Results and commands](../OPEN_EVALUATION.md). The UK demonstrations use different material. |
| v0.6.4 social posts, `b1279e5` | 122/2,663 annotated topics recovered, zero qualifying directional answers on 1,721 pairs | [EZ-STANCE protocol](../OPEN_EZ_PROTOCOL.md) · [Results](../OPEN_EVALUATION.md#ez-stance-social-posts). Conditional accuracy is undefined. |
| v0.6 accounts and v0.5 civic | Functional checks, exposed probes and proposed annotation tasks | [Account evaluation](ACCOUNT_EVALUATION.md) · [Annotation guide](ACCOUNT_ANNOTATION.md) · [Narrative evaluation](NARRATIVE_EVALUATION.md) |
| v0.3–0.4 similarity | Fictional reference relationships and descriptive examples | [Synthetic evaluation](../benchmarks/content_evaluation.json) · [Reference comparisons](../benchmarks/reference_analysis.json) · [Honduras study](../benchmarks/real_case_study.json) |

## Releases and maintenance

[Current validation](validation/V071_VALIDATION_REPORT.md) · [Changelog](../CHANGELOG.md) · [Historical implementation notes](IMPLEMENTATION_STATUS.md) · [Roadmap](ROADMAP.md) · [Contributing](../CONTRIBUTING.md) · [Source notices](DATA_CARD.md#source-notices)

Earlier validation records cover [v0.7.0](validation/V07_VALIDATION_REPORT.md), [v0.6.6](validation/V066_VALIDATION_REPORT.md), [v0.6](validation/V06_VALIDATION_REPORT.md), [v0.6 checkpoints](validation/V06_CHECKPOINTS.md), [v0.5](validation/V05_VALIDATION_REPORT.md), [v0.4](validation/V04_VALIDATION_REPORT.md), [audit fixes](validation/FIX_NOTES.md) and [v0.3](validation/VALIDATION_REPORT.md). The four historical protocols stay at the root to preserve study hashes and links.
