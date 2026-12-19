# English model study · v0.6.5

## Decision

Fix this protocol, the prompts, model and settings before inspecting any final
predictions. The [16 authored examples](data/model_case/posts.jsonl) and
[15 diagnostic requests](data/model_case/diagnostic.json) are exposed
pilot material. Some texts recur. Compare the corrected `open-en` grammar (0.6.5-r1) and
`open-model` on identical inputs. The [v0.6.4 measurements](OPEN_EVALUATION.md)
belong to commit `b1279e553cddcf43bfbe4ed852ae64f87552f653`. The old IBM,
VAST and EZ-STANCE test sets have already informed development.

Require **all three** on at least 200 independent-label directional pairs.

* At least 20% of all eligible pairs have the exact topic and correct author direction.
* At least 80% of answered exact-topic pairs have the correct direction.
* Joint correct coverage exceeds that of the corrected grammar on the same pairs.

Missing evidence fails the corresponding criterion. These are engineering
targets. They do not establish production suitability or extra-target precision.
Keep the civic default. Treat the sample as exposed after this study.

## Locked sample

Use the previously unscored subtask A **validation** member
`subtaskA/noun_phrase/raw_val_all_onecol.csv` from the
[EZ-STANCE archive](https://github.com/chenyez/EZ-STANCE/tree/b53dc64ce29622dd845c933972fdfbc17a0210ba).
SHA-256 is `914c4427313fc6b09fea259c356bf00841e241287a597d922a070ba498cafc31`.
[Zhao and Caragea, ACL 2024, §§3.2–3.3](https://aclanthology.org/2024.acl-long.838.pdf)
describe one reader proposing noun phrases and three providing stance labels
by majority vote. Use the authors' preprocessed `Text` unchanged. Use the
unique mapping from `Keywords` to subtask B noun-phrase test folders for
domain reporting only. No subtask B judgments enter scoring.

1. Apply [the earlier filters](OPEN_EZ_PROTOCOL.md) to all 2,354 rows. Drop
   blanks, exclude contradictory judgments, reject texts with casefolded
   word-set Jaccard similarity ≥0.8 to exposed texts, and retain the first
   duplicate judgment per exact text and normalized target. The earlier 4,756
   comparison rows plus 2,663 exposed EZ test rows, 16 pilot posts and 15 diagnostic texts form
   the overlap screen. One row overlaps.
2. Exclude 830 `NONE` judgments from directional scoring. This label need not
   express neutrality. Remove whole texts sharing any normalized topic with
   the exposed EZ test split (nine directional pairs). Normalize only by
   casefolding and collapsing whitespace. Map `FAVOR` to support and
   `AGAINST` to opposition.
3. Order whole texts by ascending `stable_hash(["model-065", text])`.
   Skip texts sharing a normalized topic with a selected text or passing the
   same near-duplicate threshold (four pairs). Stop after the first whole
   text reaching 200 directional pairs, leaving 1,308 outside the sample.
   Retain all directional targets per selected text. The fixed sample has
   202 judgments (115 support and 87 opposition) on 135 texts, 62 collection
   keywords and eight domains. The evaluator verifies the sample hash before
   running. No label balancing or filtering on model performance.

Topics, authors and event families can recur across splits despite these
filters. Author and thread separation cannot be verified. The model's
pretraining exposure to these public data is unknown.

## Inference and budget

Use [Qwen3-4B-Instruct-2507 Q4_K_M](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9),
SHA-256 `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`,
with llama-cpp-python 0.3.16 and greedy decoding. The two prompts and structured
schemas live in [the local worker](influence_observatory/model_worker.py).
On 20 December 2026 we selected revision `stance-en/2`, combined prompt,
template and output grammar SHA-256
`8c0144a09199ff6bafd2bb60cebe7d7d341f3620286c4028d06ce91fba4b434a`.
The initial 16-post pilot missed the parent-dependent reply. Revision 2
resolved it and preserved the descriptive topic. A longer third prompt
missed that descriptive topic, increased prompt cost and still reversed
the scooter example. We retained revision 2 and added a validation guard
against bare agreement without context in the supplied-target operation.
No study predictions were available when making this decision.
Freeze their identity, source hashes and model configuration in `run.json`
before either discovery run. Up to 4,096 tokens per context including output,
4,000 input characters per field and 2,000 context characters. At most eight
readings and 320 output tokens for discovery or 24 tokens for supplied
stance. No retries. Allow 45 seconds per call, 500 calls and 2,400 seconds
for the model session. The study requests 337 calls. Reuse the original
checkpoint including failures on resumption. Retain all budget failures.

* Complete both discovery runs before supplying any targets. Pass only the
  unchanged processed text, sequential ID and English declaration. No keywords,
  reference topics, labels, original tweet, other metadata or added context.
* Then invoke the model's supplied-target diagnostic once per pair, adding
  only the original `Target 1` string. The grammar has no such operation.
  Never use supplied answers to change discovery predictions.

## Scoring and uncertainty

* Count distinct normalized targets per text across all voices. Report emitted
  texts / 135, exact topic hits / 202, unjudged extra targets, statuses,
  errors and reconstructed evidence fields. Count an absent mention separately.
  Missing extra-target judgments preclude precision estimates.
* For joint and supplied outcomes count a direction only if **all** author
  stances for the exact topic agree on support or opposition. Every other
  outcome, including timeout or invalid output, counts as an abstention. Use
  202 for coverage, correct coverage and the full confusion matrix. Report
  class metrics and mean class F1 including abstentions in recall. Conditional
  accuracy uses answered pairs only. Undefined ratios are null.
* Score the frozen discovery outputs again allowing one leading English
  article (`a`, `an`, `the`) to differ. Match exact first, then only unique
  one-to-one leftover variants. Also report best casefolded word-set F1 per
  pair, zero on absence. These are lexical diagnostics. They cannot establish
  semantic equivalence or change the decision.
* Count errors per failed text and affected pair. Among remaining misses
  distinguish no token overlap, partial overlap (possible boundary mismatch),
  stance abstention and reversed direction. Automatic grounding flags can
  detect some speaker, evidence or inference failures. Wrong senses,
  paraphrases, speaker correctness and unsupported readings in accepted
  output require independent review. Use the [blind worksheet](OPEN_EVALUATION.md#blind-annotation-and-continuation)
  with separate readers and adjudication. No human study is implied.
* Report per-domain totals and 95% descriptive percentile intervals over
  2,000 paired bootstrap samples of whole collection keywords, seed 650.
  Keep all targets and texts of each drawn keyword together. Omit draws
  without answers only for conditional accuracy. Keywords can share domains,
  so these intervals cannot establish transfer to new populations.

## Reproduction

Follow [the acquisition instructions](OPEN_EVALUATION.md#ez-stance-social-posts)
for the ZIP and [two overlap files](OPEN_EVALUATION.md#reproduce). Use a
private directory. The authors provide research access without an explicit
redistribution license in their repository. Publish only aggregate
`model_evaluation.json`, never the study inputs, checkpoint or predictions.

```sh
python tools/evaluate_model.py --run --model /path/to/Qwen3-4B-Instruct-2507-Q4_K_M.gguf --archive /tmp/EZ-STANCE.zip --ibm /tmp/claim-stance-test.csv --vast /tmp/vast_test.csv --output outputs/private-study
python tools/evaluate_model.py --score --output outputs/private-study
```

For selection alone replace `--run --model FILE` with `--prepare`. Resume an
interrupted study with `--run --model FILE --output outputs/private-study`.
The offline `--score` pass reconstructs the result from the saved inputs,
manifest and predictions without invoking either extractor. It checks against
the saved result when present. Reuse the pinned revision for a replay.
