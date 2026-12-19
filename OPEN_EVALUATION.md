# English discovery evaluation, v0.6.4

**Historical study.** Use commit `b1279e553cddcf43bfbe4ed852ae64f87552f653`
to reproduce these exact results and source hashes. The v0.6.5 grammar has
different attribution rules. The old EZ-STANCE evaluator deliberately refuses
changed inference code. See the [new protocol](MODEL_PROTOCOL.md) and
[model results](docs/IMPROVEMENT_REPORT.md#local-model-results) for the new comparison.

See the [original protocol](OPEN_PROTOCOL.md), [stance supplement](OPEN_STANCE_PROTOCOL.md),
[measured results](benchmarks/open_evaluation.json) and
[IBM row audit](benchmarks/open_targets.jsonl). The [social post check](#ez-stance-social-posts)
adds a separate frozen protocol and independent test. The hashes in the reports bind the
protocol, implementation, runner, development inputs and test files to this release.

**Keep open-en opt-in.** It recovered exact targets on 420 of 1,170 eligible
claims from 28 reserved motions. Precision fell short of the prespecified 75%
threshold. On independently judged newspaper comments, neither profile found a
directional author position on an exact reference topic. Independent attribution
and grouping judgments are still absent.

## Focal target recovery

| IBM Claim Stance slice | Profile | Emitting rows | Exact matches | Precision | Recall | Mean best token F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Two known motions | civic-patterns | 0/116 | 0 | undefined | 0% | 0 |
| Two known motions | open-en | 76/116 | 50 | 65.8% | 43.1% | 0.584 |
| 28 reserved motions | civic-patterns | 0/1,170 | 0 | undefined | 0% | 0 |
| 28 reserved motions | open-en | 678/1,170 | 420 | 61.9% | 35.9% | 0.469 |

Three of 119 known rows and 66 of 1,236 reserved rows lacked compatible gold
targets. All remaining spans validated. No additional rows were excluded by
the overlap screen. Two normalized duplicate rows beyond their first occurrence
were retained within the reserved slice. Open-en emitted one distinct target on
each emitting row, so precision also equals exact matches per emitting row.
Its exact boundary hits were 50/116 and 420/1,170. The civic profile does not
record target-specific boundaries. Matching a single focal label can penalize
legitimate other issues.

On the reserved motions, open-en coverage was 57.9%. Of 1,170 eligible inputs,
666 were analyzed, 12 partial and 492 abstentions. All 2,716 returned passage
and target fields reconstructed, counting repeated fields separately. This only
checks locations. Exact recall varied from 1/14 on motion 644 to 8/10 on 662.
Resampling whole motions gave a descriptive 95% interval of +31.6 to +40.3
percentage points for the recall gain. The 28 motions can share subject matter.
The interval does not estimate transfer to social posts.

**Error inspection after scoring.** Among the 258 nonmatching predictions,
121 differed only by removal of a leading English article (test:82 loses
“The” from “The one-child policy”). Another 94 were disjoint from the marked
target. In test:5, “conclusive link” is the grammatical subject but the marked
issue is “video game usage”. Of the rest, 34 contained too much text, three
were otherwise shorter and six crossed a boundary. These are descriptive
categories. All 258 remain errors. In test:20 an unsupported predicate leads
to abstention. By contrast the subject in test:0 matches the marked issue.

## Joint topic and directional stance

The VAST test file has 3,006 rows. Exclude 999 synthetic pairs, 45 other
non-directional labels, 38 repeated pairs and 10 rows with conflicting
directional references. There were no further missing or overlap exclusions.
The remaining 1,914 pairs cover 786 distinct comments and 752 normalized topic
strings. Each comment can contribute multiple pairs. For **each** backend the
joint confusion matrix is identical.

| Human direction | Predicted support | Predicted opposition | No matching answer | Recall | Precision |
| --- | ---: | ---: | ---: | ---: | --- |
| Support | 0 | 0 | 924 | 0 | undefined |
| Opposition | 0 | 0 | 990 | 0 | undefined |

Both directional coverage and macro F1 were zero. Conditional accuracy is
undefined. All article IDs had zero answered pairs. The open profile matched
55 topic strings compared with zero for civic-patterns. On inspection, 54 of
these matches carried no explicit author stance and one was unclear. The only
open directional answer lay outside the scored topics. This stringent diagnostic
penalizes paraphrased topics and indirect positions. Neither overall stance
accuracy with a supplied topic nor attribution quality is established.

## EZ-STANCE social posts

The previously unavailable [official dataset](https://github.com/chenyez/EZ-STANCE/tree/b53dc64ce29622dd845c933972fdfbc17a0210ba)
downloaded successfully on 19 December 2026. [Zhao and Caragea, ACL 2024, §§3.2–3.3](https://aclanthology.org/2024.acl-long.838.pdf)
describe the noun-phrase annotation procedure. One reader identified topics.
Three readers supplied stance judgments, resolved by majority vote, with
reported Krippendorff’s α of 0.63. Subtask A separates texts and targets
across train, validation and test. Only the unprompted noun-phrase test file
was scored. The authors release the data for research. We found no explicit
redistribution license in their repository. Only [aggregate results and hashes](benchmarks/ez_stance.json)
are included here.

We fixed the [scoring protocol](OPEN_EZ_PROTOCOL.md) after inspecting
documentation, headers and aggregate counts, before inference. We used
the authors' preprocessed `Text` unchanged, including their removal of emoji,
social markers and other characters. Offsets refer to that input. We passed
neither the original tweet nor the target to either grammar. The 4,756 earlier
reference rows yielded no overlaps at the 0.8 word-set threshold. There were
no blanks, conflicting keys or duplicate pairs. All 2,663 judgments survived
across 1,561 texts and 2,609 distinct normalized targets. In 2,606 pairs
the normalized topic occurred as a substring, a much weaker condition than
identifying it as a target.

| Measure | civic-patterns | open-en |
| --- | ---: | ---: |
| Texts with at least one target | 0/1,561 | 561/1,561 (35.9%) |
| Exact topics among distinct emissions per text | undefined | 122/679 (18.0%) |
| Exact topics across all judgments | 0/2,663 | 122/2,663 (4.6%) |
| Exact topics on directional pairs | 0/1,721 | 88/1,721 |
| Exact topics with author direction | 0/1,721 | 0/1,721 |
| Correct joint answers | 0 | 0 |
| Directional answers on NONE / on unjudged topics | 0 / 0 | 0 / 1 |

The 957 support and 764 opposition judgments all fell into the abstention
column for both profiles. Each class has zero recall and F1. Macro F1 is
zero. Class precision and conditional accuracy are undefined. The 942
`NONE` pairs contribute only to topic recovery and the separate count above.
The reference topics are not exhaustive. We cannot establish how many of the
557 unmatched emissions were genuinely unrelated. A single text can contribute
multiple judgments, so the counts are descriptive.

Open-en returned 97 analyzed, 443 partial and 1,021 claim-abstaining texts.
In 21 of those abstentions a topic was visible but a claim was withheld.
All 2,694 evidence fields reconstructed. Both profiles finished without a
failure or truncation. The absence of a joint answer neither measures stance
with a supplied topic nor establishes speaker accuracy. This sample is now
exposed to future development.

To rerun, first obtain the two pinned CSV files [below](#reproduce) for the
overlap check. Download the authors' archive into a private working directory.
The evaluator checks the archive and member hashes, reads one member in memory
and saves aggregate statistics. No training, prompt construction or network
inference is involved.

```sh
curl -fLsS --retry 2 'https://drive.usercontent.google.com/download?id=1WxysM2VwjcZkHnCDMe7P9bwA8VW7IU01&export=download&confirm=t' -o /tmp/EZ-STANCE.zip
python tools/evaluate_ez_stance.py --archive /tmp/EZ-STANCE.zip --ibm /tmp/claim-stance-test.csv --vast /tmp/vast_test.csv --output outputs/ez_stance.json
```

## Cost and reliability checks

Python 3.12.16 on arm64 macOS 13.4, one process, standard library only.
Repetition of the 27 challenges with unique IDs gave 512 records and 81,541
UTF-8 bytes as JSON. One empty-cache and one populated-cache pass included
extraction or cache reads, validation and grouping. All 512 warm lookups hit.
The records and claim groups hashed identically within each profile.

| Profile | Cold s | Warm s | Cold peak bytes | Warm peak bytes |
| --- | ---: | ---: | ---: | ---: |
| civic-patterns | 0.140 | 0.051 | 1,910,712 | 1,001,050 |
| open-en | 0.556 | 0.389 | 3,860,667 | 2,081,222 |

These are traced Python allocations, excluding existing objects such as the
warm cache. They omit interpreter startup, file I/O, the review queue and report
rendering. As a separate startup check, median wall time over seven fresh
subprocess calls to `python -c 'pass'` was 11.3 ms and 36.5 ms importing
`influence_observatory.narrative`, `open_english` and `open_analysis` together.
No model weights, external service or inference transport was involved.
There were no invalid outputs, timeouts or truncations. The open profile marked
459 of 786 comments partial and abstained on 323. The JSON tracks these states
separately from resource failures. A second full run reproduced all fields
except timing and allocation measurements, including the audit hash.

## Reproduce

From the checkout or source ZIP, use Python 3.10+ and the standard library.
The first command reruns the authored tests, cache experiment and known
environmental probe offline. It leaves omitted studies as JSON null. Output goes
to a separate directory so a local subset cannot overwrite the release evidence.

```sh
python tools/evaluate_open.py --output outputs/open
python -m unittest discover -s tests -p test_open_evaluation.py
```

For the original IBM and VAST comparison, obtain the two public test files, preserving the
downloaded bytes. Review the source terms below. A writable temporary directory
can replace `/tmp`. Only the two acquisition commands require network access.

```sh
curl -fLsS https://huggingface.co/datasets/ibm-research/claim_stance/resolve/ec4e2c2ec3e0c70087c67a28a7bce58b682b8109/test.csv -o /tmp/claim-stance-test.csv
curl -fLsS https://raw.githubusercontent.com/emilyallaway/zero-shot-stance/e7c4775182b184730f350995f8260579c9e066fe/data/VAST/vast_test.csv -o /tmp/vast_test.csv
python tools/evaluate_open.py --ibm /tmp/claim-stance-test.csv --vast /tmp/vast_test.csv --output outputs/open
```

Compare `targets_sha256`, `prediction_hash`, confusion counts and cost result hashes.
Elapsed times and allocation peaks vary. Rerunning the frozen release checks
reproduction. Any subsequent rule tuning using these results exposes both tests.

To reproduce the post-hoc IBM error categories, run this from the project root
after obtaining the pinned claim file. No external service reads the data.

```python
import csv, json
from collections import Counter
from tools.evaluate_open import norm

with open("/tmp/claim-stance-test.csv", encoding="utf-8-sig", newline="") as f:
    claims = list(csv.DictReader(f))
errors = Counter()
with open("benchmarks/open_targets.jsonl", encoding="utf-8") as f:
    for entry in map(json.loads, f):
        if not entry["source"].startswith("test:") or not entry["open-en"]:
            continue
        row = claims[int(entry["source"].split(":")[1])]
        gold = norm(row["claims.claimTarget.text"])
        a, b = entry["gold"]
        [(i, j, label)] = entry["open-en"]  # one candidate on each emitting row
        if gold == label:
            continue
        if j <= a or b <= i:
            errors["disjoint"] += 1
        elif a <= i and j <= b:
            article = gold in {"a " + label, "an " + label, "the " + label}
            errors["article" if article else "short"] += 1
        elif i <= a and b <= j:
            errors["long"] += 1
        else:
            errors["cross"] += 1
print(errors)
```

## Authored stress cases

The [new challenges](data/open_review/challenges.json) use repeated fictional
authors and dates on purpose. Each post defaults to account `first`, 1 May 2026
at 10:00 UTC and language `en`. Explicit fields override those defaults.
The first 14 posts vary one flood-barrier statement. The rest exercise school
meals, a subsidy, a café tax, reported speech, ambiguous responses and the
familiar bus lane. Expectations are visible to developers. A social repost,
a pronoun without context and a sarcastic remark have no expected determinate
speaker positions.

For each expected occurrence, match the target label, speaker name and role
once. `unclear` and `no_explicit_author_stance` provide no determinate answer.
Treat explicit rejection of support in b01 as opposition under this coding
convention. Unmatched determinate answers are listed separately. The speaker
matrix requires the right named voice on that target. A missing target counts
as abstention, so it is an end-to-end result. Each grouping pair here has one
intended claim per side. A false merge requires both claims to have been
extracted, while a missing extraction on an equivalent pair counts as a miss.

| Development outcome | civic-patterns | open-en |
| --- | ---: | ---: |
| Correct speaker–target stance | 5/28 | 28/28 |
| Correct named third-party readings | 0/5 | 5/5 |
| Extra determinate answers | 0 | 0 |
| Missed equivalent pairs | 3/4 | 2/4 |
| False merges among negatives with both claims found | 2/3 | 0/12 |

The civic baseline groups repetitions across authors and days by design. Under
this stricter definition two bus-lane pairs merge incorrectly. The experimental
profile separates them, but splits a support/back paraphrase and a quotation
versus a direct report about Mina. The 28 judgments reuse closely related texts.
One expected explicit neutrality and two conditions do not establish class-level
reliability. The profiles' coverage differs substantially even among the 12
negative pairs. The pre-existing [park fixture result](benchmarks/civic_baseline_319c.json)
remains a separate regression record.

## Source compatibility and transformation

**IBM Claim Stance.** Bar-Haim, Bhattacharya, Dinuzzo, Saha and Slonim (2017)
annotated corrected encyclopedia claims. Their [study](https://aclanthology.org/E17-1024/)
and [pinned card](https://huggingface.co/datasets/ibm-research/claim_stance/blob/ec4e2c2ec3e0c70087c67a28a7bce58b682b8109/README.md)
distinguish the claim's sentiment target from the motion, its polarity and the
relation between them. Only the focal target supports our comparison. Neither
claim sentiment nor motion stance identifies the passage author's own stance.
The [existing extract](data/target_probe/SOURCE.md) and the modified
`open_targets.jsonl` share Wikipedia contributors' and IBM's (2014) copyright
and [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) terms per
the licensing section, which is more restrictive than the metadata badge.

The audit omits passages and adds algorithm outputs. A `known:i` row indexes
the bundled environmental JSONL and `test:i` indexes the pinned test CSV. Both
indices start at 0, excluding headers. Each includes a sequential inference ID
within that slice, motion ID, gold boundaries, unique civic target labels and
open triples `[start,end,normalized_label]`. Slice `text` or
`claims.claimCorrectedText` by Unicode code points with the end excluded.
A label's boundaries are scored independently of string equality. The two
known motions are excluded before scoring the other 28, including when a known
row lacked a target annotation.

**VAST.** Allaway and McKeown (2020) judged stance in *New York Times* Room
for Debate comments. Consult the [paper, especially §3 and appendix A](https://emilyallaway.github.io/papers/allaway2020zeroshotstance.pdf)
and [pinned data dictionary](https://github.com/emilyallaway/zero-shot-stance/blob/e7c4775182b184730f350995f8260579c9e066fe/data/README.md).
The authors publish test data for research. No explicit redistribution license
was located there. No source comments, usernames or VAST row labels are bundled.
Save only aggregates and file/run hashes. Types 1 and 2 have direct stance
judgments for an initially proposed or corrected topic. Type 3 labels can be
inherited from another topic. Type 4 pairs are synthetic. A neutral comment need
not contain explicit neutrality. See the supplement for exact eligibility and
matching. A joint hit requires both the exact topic and the correct author
direction. The article histogram counts how many articles share the indicated
answered and abstained pair counts. The `by_seen` strata are upstream zero-shot
(0) and few-shot (1) flags. Neither profile trains on these data.

Both studies use identical ordered inputs for both profiles, passing verbatim
text, opaque IDs and declared English. Metadata and labels enter eligibility and
scoring only. The 179 exposed strings used for overlap screening are the bundled
119-claim diagnostic, 12 park fixtures, 27 development challenges and 21 real
case records. This token-set screen can miss paraphrases. Word-order variants
with identical tokens can be excluded. Both files were acquired on
19 December 2026. Only documentation and schema/count checks preceded the final
run on these slices. They belong to published datasets and conclusions are
limited to the stated units and splits.

The [EZ-STANCE follow-up](#ez-stance-social-posts) extends the evidence to
social posts. We also considered [target–stance extraction on Reddit](https://github.com/zgrtgy/llm-tse).
It provides a curated target inventory and thread context under CC BY-NC-SA 4.0.
Its predefined labels do not establish open passage boundaries. We did not
score or redistribute that dataset. Neither source supplies full speaker,
passage and pair judgments.

## Blind annotation and continuation

Give two readers separate copies of [the 12-item fictional packet](data/open_review/blind.jsonl)
and these instructions only. Do not give readers the tool, reports, development
expectations or each other's answers. The packet is a pilot for testing the
instructions. Its authored cases do not meet the gate for representative
independent evaluation. All judgments remain outstanding.

1. Read the whole post, supplied context and any linked reply. Mark every explicit
   target, the speaker and the shortest passage retaining the predicate,
   quotation scope, date, condition, corrections and negation. Label `author`,
   `attributed` with the name or `unattributed`. Do not infer a position from
   sharing. Record `support`, `opposition`, `mixed_conditional`,
   `explicit_neutrality`, `no_explicit_author_stance` or `unclear`.
   Preserve uncertainty and explain unresolved references.
2. Record each span as `{field,start,end,text}` with a zero-based Unicode
   code-point start and exclusive end. Keep the verbatim source separate from
   a paraphrase of the proposition. Record whether the passage alone supports
   that reading, needs supplied context or leaves it unresolved. Record posts
   with no extractable target explicitly.
3. Compare pairs x01–x03, x03–x05, x02–x06, x04–x07, x04–x11, x09–x10 and
   x11–x12. Judge target identity separately from full speaker-, time- and
   condition-specific claim equivalence. For each use same, different or unknown
   and cite both passages. A possible change calls for context review.
4. Save one JSON object per line using the blank shapes below. Replace nulls,
   use unique occurrence IDs and keep independent files unchanged. A third reader
   adjudicates after both finish, preserving disagreements, references to the
   originals and an explanation. Use the same decision format for unresolved
   items. These templates are empty, with no presupposed outcomes.

```json
{"reviewer":null,"utc":null,"post_id":null,"status":null,"occurrences":[{"id":null,"target_span":null,"passage_span":null,"speaker_role":null,"speaker":null,"stance":null,"proposition":null,"support_assessment":null,"context_used":[],"reason":null}]}
{"reviewer":null,"utc":null,"post_ids":[],"occurrence_ids":[],"target_relation":null,"claim_relation":null,"evidence":[],"reason":null}
{"adjudicator":null,"utc":null,"source_ids":[],"review_files_and_line_numbers":[],"disagreements":[],"decision":null,"reason":null}
```

For a promotion study, collect fresh permissioned English posts spanning the
prespecified issue, occurrence, quotation and pair counts. Keep entire accounts,
event windows, threads and duplicate families separate from development. Include
unretrieved pairs. Lock the code and sample before annotation and publish
agreement, exclusions and uncertainty by issue before reassessing adoption.
