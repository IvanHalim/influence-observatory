# v0.6.6 regression

The [English rerun](validation/EXTRACTION_066.md) reuses exposed study samples.
Only aggregates are added for external evaluations. The [new Commons example](../data/open_case/example_review_066.json)
is an automated review. The [performance fixtures](PERFORMANCE.md) are synthetic.

## Source notices

| Material | Provenance and notices to preserve |
| --- | --- |
| Parliament posts, Hansard, curated excerpts and derivatives in reports | Contains Parliamentary information licensed under the [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/). See the [six-account archive](../data/parliament_bluesky/SOURCE.md) and [Commons selection](../data/open_case/SOURCE.md). Treat platform metadata and third-party rights separately. |
| Honduras prefixes | University of Pisa and CNR, [record and CC BY 4.0 attribution](REAL_WORLD_DATA.md). Keep the [upstream research-use notice](../data/real_world/UPSTREAM_README.txt), selection description and authors. |
| IBM Claim Stance extract and [derived span audit](../benchmarks/open_targets.jsonl) | [Wikipedia contributors and IBM](../data/target_probe/SOURCE.md). Preserve the copyright section's CC BY-SA 3.0 terms despite the differing metadata badge. See [modifications and sources](../OPEN_EVALUATION.md). |
| VAST and EZ-STANCE | [Evaluation provenance](../OPEN_EVALUATION.md) and [model protocol](../MODEL_PROTOCOL.md). External posts, labels, private journals and predictions are excluded. Only permitted aggregates are intended for sharing. |
| Models and outputs | [Qwen](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) and [Unsloth GGUF](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF) list Apache-2.0. See also the [MiniLM card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). No weights are bundled. Frozen vectors and the [fictional recording](../data/model_case/SOURCE.md) retain their provenance. |

# v0.6.5 model study

The [development card](../data/model_case/SOURCE.md) describes the fictional
posts, diagnostic inputs and recorded local responses. [The model study](../MODEL_PROTOCOL.md)
uses a previously unscored validation partition with human stance labels.
The [published result](../benchmarks/model_evaluation.json) includes hashes,
aggregate counts and measured costs. Obtain the private study inputs separately.

# v0.6.4 evaluation supplement

The [EZ-STANCE evaluation](../OPEN_EVALUATION.md#ez-stance-social-posts) uses
the published noun-phrase test split for a joint topic and author-direction
check. The release includes [aggregate counts and hashes](../benchmarks/ez_stance.json).
The archive, tweets, per-row annotations and predictions stay outside the release.

# v0.6.3 additions

[Commons and social sample](../data/open_case/SOURCE.md) describes a 21-row primary
sample and a one-row follow-up for workflow demonstration. The
[automated correction](../data/open_case/example_review_065.json) is a test artifact.
[English evaluation](../OPEN_EVALUATION.md) describes the external judgments,
licensing and exact projections, including the derived IBM span audit under
CC BY-SA 3.0. No VAST comments or downloaded CSVs are bundled.
[Challenges](../data/open_review/challenges.json) and [blind pilot](../data/open_review/blind.jsonl)
are separate fictional materials. Neither constitutes independent human validation.

# Dataset cards

The v0.6 [civic archive](../data/account_demo/source.json) contains fictional publications and optional observations on two platforms. Its [scenario expectations](../data/account_demo/expectations.json) are separate from analysis inputs. The [review packet](../data/account_demo/blind_pairs.jsonl) is awaiting independent judgments. The [evaluation](ACCOUNT_EVALUATION.md) documents a small unlabeled slice of the earlier Honduras convenience extract.

The v0.5 park debate in `data/park_policy.jsonl` contains 12 authored English posts, including repeated texts and distinct reported voices. The [source card](../data/park_policy_source.json) identifies the fixture in the demo. Scenario expectations in the evaluation script are visible to developers. The [blind annotation packet](../data/narrative_blind_review.jsonl) is awaiting independent review.

The external target-identification probe contains corrected English Wikipedia claims and span annotations for two environmental debates. It retains the upstream topic split, source identifiers and attribution. Its license applies to the derived data in `data/target_probe`. The [probe data card](../data/target_probe/SOURCE.md) records the pinned revision, checksum, transformation and license. The [evaluation protocol](NARRATIVE_EVALUATION.md) distinguishes these data from the fictional fixture and unlabeled case study.

The v0.4 real-world source, selection, attribution, schema and observed issues are
in [REAL_WORLD_DATA.md](REAL_WORLD_DATA.md) and `data/real_world/SOURCE.json`.

The following card describes the preserved **fictional** fixtures only.

# Demo dataset card

**Version:** 0.1.0. **Generator:** `make_demo(seed=17)`.

Every account, event, message and town name is fictional. All links use the
reserved example domain `example.org`. The timestamps span 12–13 January 2026
in UTC. The dates are synthetic coordinates, not a claim about real events.

The default dataset has 553 posts and 44 accounts. It includes:

| Accounts | Generator mechanism | Evaluation role |
| --- | --- | --- |
| `acct_001`–`acct_030` | Independently sampled posts about shared topics | Negative controls |
| `acct_031`–`acct_036` | Eight distinct shared objects with synchronized timing | Positive coordinated-sharing examples |
| `acct_037`–`acct_040` | Six synchronized volunteer notices | Positive, explicitly legitimate coordination |
| `acct_041`–`acct_044` | Higher-volume independently timed digest posts | Activity-volume controls |
| `acct_001`–`acct_015` | Additionally share one common announcement rapidly | One-off burst counterexample |

Labels describe repeated synchronized sharing. They do not label accounts as bots,
malicious, deceptive, paid, authentic or inauthentic. The first positive group has
no assigned real-world motive or sponsor. All within-group unordered pairs in the
two positive groups form the 21 gold pairs. All other pairs are negative for this
synthetic target, including chance coincidences.

`demo_posts.csv` contains no labels. `demo_truth.json` contains them separately.
Only the evaluator reads them. No detector function receives the generator truth.

The examples are intentionally separable. Fresh seeds vary observation noise but
do not create an independent real-world benchmark. Perfect precision or recall
here must not be reported as general campaign-detection performance.

The real-data importer accepts user-supplied CSVs; it does not infer or invent
ground truth. Record source, collection method, coverage, missingness, timezone
handling and any annotation procedure when using a real dataset.

# Additional v0.3 content and temporal fixture

**Generator:** `make_content_demo(seed=17)`. **Files:** `content_demo_posts.csv` and
`content_demo_truth.json`. The original fixture above and `make_demo` are preserved.
The v0.3 fixture has **78 posts, 22 accounts, approximately 100 days**, with fictional
UTC dates from 1 January to 11 April 2026. Jitter uses a reproducible random seed.

| Scenario | Accounts | Generator-planted recurring relationship? |
| --- | --- | --- |
| Exact copies | `copy_A`, `copy_B` | Yes |
| Paraphrased material | `rewrite_A`, `rewrite_B` | Yes |
| Independent convergence | `reader_A`, `reader_B` | No |
| Ordinary repeated repost | `repost_A`, `repost_B` | No |
| Shared news bulletins | `news_A`, `news_B` | No |
| Opposing viewpoints | `debate_A`, `debate_B` | No |
| Recurring posts delayed about 12 days | `delayed_A`, `delayed_B` | Yes |
| Legitimate volunteers | `volunteer_A`, `volunteer_B` | Yes |
| Independent topic journals | `independent_0`–`independent_3` | No |
| Single identical posts about 100 days apart | `boundary_A`, `boundary_B` | No |

There are four event opportunities per scenario, about 28 days apart. Repost text
remains identical across all four; the event counter must collapse it. The other
scenarios vary the subject. The generator's paired examples are stored as
`similar_post_pairs` for educational inspection; they are not exhaustive labels for
all possible semantically related post pairs. They do not enter detection.

The relationship target contains exactly the four planted account pairs. All other
unordered account pairs are negative **for that generator target**, including content
that is independently similar. Account-pair precision/recall is therefore not a direct
measure of semantic relatedness or real-world coordination. A high semantic score for
opposing viewpoints is not an embedding bug by itself; treating it as agreement would
be an interpretation error.

The lexical evaluation covers seeds 17, 43 and 91. These change jitter and background
observations, not the scenario design. No held-out natural-language benchmark, human
annotation reliability estimate or real-world accuracy claim is provided. The optional
MiniLM run uses one pinned public English model and does not establish multilingual
performance. Its weights are not part of the release.

Report HTML may contain labels under a separate evaluation key for auditability;
scoring functions and browser filters receive only posts or source-evidence records.
The interface does not color accounts by generator truth or feed labels into scores.
