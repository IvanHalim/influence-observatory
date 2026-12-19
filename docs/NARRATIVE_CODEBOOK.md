# Local model readings · open-model/1

`open-model` retains the six labels below and extends support and opposition
to grounded indirect evaluations. Ask which target the speaker values or
rejects. A stated benefit or harm can support a direction. A negative tone,
criticism of a delay, mention of another speaker's view or a shared post
alone cannot settle a policy position. Keep each target and speaker separate.

* **Explicit** covers direct endorsements, objections and demands. Preserve
  negation and qualifications. A conditional offer is `mixed_conditional`.
* **Evaluative** covers an expressed judgment or consequence. Calling a
  policy a disaster can support an opposition reading. The basis is itself
  a model prediction and may be wrong.
* **Contextual** requires reading the passage with supplied context. A
  reply can endorse a proposal identified only in its parent. Withhold the
  position if the reference or attribution cannot be resolved.

Descriptive mentions can use `no_explicit_author_stance`. Use `unclear` for
unresolved readings. Neither label yields a substantive claim. Explicit
neutrality requires evidence of neutrality. A rejected output is a processing
failure and is counted separately from abstention. See the [field guide](OBSERVATION_SCHEMA.md#local-model-additions-in-v065).

# English issue discovery addendum · open-en/1

Use the same stance vocabulary below for the open grammar. Use the new
[blind packet and adjudication instructions](../OPEN_EVALUATION.md#blind-annotation-and-continuation)
for this increment. The older civic procedure and its original packet remain available.

The `open-en` profile expresses a **target** as a normalized, locally recoverable
object or subject. A **claim** is the extractive passage for one speaker and target.
A **stance** is a separate reading of that occurrence. A multi-object sentence
may license more than one occurrence with the same passage. Shared target text
does not establish that references resolve to the same entity or motion.
Preserve the original clause, including qualifiers and the source context.

* “I support a rent ceiling” locates the object. “A rent ceiling would raise costs”
  locates the subject. Only the first has a directional author predicate.
* In this codebook a negated endorsement counts as opposition. Rejecting a claim
  of opposition does not establish endorsement. Readers can dispute either the
  chosen convention or its application. Conditions retain a mixed/conditional
  reading. A question, unresolved speaker or sarcasm marker can leave an unclear
  target occurrence with no claim.
* A named third-party position remains with its speaker. An additional
  `no_explicit_author_stance` marker on reported material is absence of an explicit
  author predicate in the analyzed text. Do not turn it into neutrality. Check
  the full post for responses that the grammar may have missed.
* The experimental grammar produces no frame predictions. Reviewer-added evidence
  and original predictions remain separately inspectable. See the
  [record and migration contract](OBSERVATION_SCHEMA.md#english-discovery-and-review-compatibility).

# Annotating expressed positions, frames and recurring claims

This release studies short English civic-policy passages. The production system is a bounded, hand-written baseline. Treat every output as a proposed reading to check against its cited text. The fictional park fixture is a development example. The separate market-hours and river-toll packet has no labels or pipeline predictions.

## Unit and evidence

Read the original post and the supplied context. Mark who speaks, their target, the proposition and its evidence. Use one occurrence per speaker, target and proposition. Keep negation, reported speech, qualifiers, modality, time and conditions. Cite an exact substring, field name, and half-open Unicode code-point offsets `[start, end)`. Preserve curly quotation marks, emoji and combining marks exactly. A normalization used for search cannot supply offsets. Two targets can require two rows. When quoted text lacks a speaker, record unknown speaker. A reply ID alone provides no parent wording.

## Decisions

| Construct | Question to answer | Example judgment |
| --- | --- | --- |
| Topic | What issue is discussed? | A park closure can be the topic of both a cost estimate and a petition. |
| Claim | What proposition does this speaker express or report? | Preserve “Closing the park **could** help habitat **in winter**.” |
| Candidate narrative | Do multiple, distinct records repeat a compatible account of an actor, cause, consequence or proposed response? | Cite representative claims for every part of the label. A repeated short position may justify a claim group. |
| Stance | Does this speaker take a position toward this specific proposal? | “Rae supports closure. I oppose it” names two speakers. |
| Frame | What function does a passage serve in presenting the issue? | A post can supply a remedy and leave its cause unstated. |
| Review priority | Which source should a reviewer read next for the stated task? | Check novel, ambiguous or attributed content within a finite budget. |

| Stance label | Decision rule |
| --- | --- |
| `support` | Explicit endorsement or advocacy toward the identified target. |
| `opposition` | Explicit objection, rejection or advocacy against the identified target. Preserve what a negation negates. |
| `mixed_conditional` | Expressed qualified, conditional or mixed position toward one target. Two different targets with opposite positions each receive their own row. |
| `explicit_neutrality` | The speaker explicitly states neutrality or indecision. A factual or calm tone supplies insufficient evidence. |
| `no_explicit_author_stance` | Reporting or sharing shows no author position toward the identified material. Quoted speakers may still have a position. For a bare link record the shared item or unknown target without inventing its contents. |
| `unclear` | Context or attribution prevents a defensible reading. Include uncertain sarcasm, pronoun references and rhetorical questions. |

| Frame function | Evidence needed | Example |
| --- | --- | --- |
| `problem` | An identified harm, burden or issue needing attention. | “The evening service gap leaves riders stranded.” |
| `cause` | An explicit attribution of responsibility or causal explanation. | “The gap arose because the last trip was cut.” |
| `evaluation` | An explicit judgment or value applied to the issue. | “That gap is unfair to late-shift workers.” |
| `remedy` | A response advocated or recommended by a speaker. | “Restore the last trip.” |

The four functions adapt Entman's distinctions to local passages. The model can emit a subset, and one passage can play multiple roles. Code an absence or uncertain function explicitly in manual review. Cost, fairness and safety can supply evidence for these functions, depending on what the speaker says. No issue-frame classifier is evaluated here. The Media Frames Corpus uses a different cross-issue labeling scheme on news. [Entman (1993)](https://fbaum.unc.edu/teaching/articles/J-Communication-1993-Entman.pdf) · [Card et al. (2015)](https://aclanthology.org/P15-2072/)

## Blind annotation procedure

1. Give two readers separate copies of `data/narrative_blind_review.jsonl` and this codebook. All 12 texts are newly authored fictional material with missing context marked. They share two issues and include candidate paraphrases and contrast cases. Do not show baseline results, queue order, the other reader's file or the park answers.
2. For each row fill `reviewer` with a local pseudonym and replace `annotations: null` with an array. Use an empty array for a reviewed, unannotatable row, accompanied by a `reason`. For each occurrence record `{speaker, target, claim, stance, frames, evidence, uncertainty}`. Each evidence entry contains its source field, start, end and exact text. Attach frame-specific evidence when it differs. Readers can propose missing occurrences. Keep annotation timestamp and the codebook revision with each returned file.
3. For all 15 unordered within-issue pairs in each issue, record left/right IDs, speaker and claim spans, relation (equivalent proposition, opposed proposition, shared topic only, insufficient context), and the cited reason. Preserve conditions and restrict judgments to what both speakers express. Propose a group label only when its full description follows from the cited occurrences.
4. A third reader reconciles independently completed sheets. Keep both originals. Publish disagreement counts, adjudication notes, and unsupported/unclear cases. Freeze issue-level splits and evaluation scripts before measuring predictions against this material. A twelve-post exercise can detect errors; it offers little precision about other domains. To assess practical priority, separately randomize reviewers to queues, fix time/budget and blind assessors to ranking. The released simulation counts scenario coverage only.

Li et al. motivate extracting the target with its stance. The distinction between public expression and population attitudes matters even when a position is clear in the text. [Li, Garg and Caragea (2023)](https://aclanthology.org/2023.acl-long.560/) · [Joseph et al. (2021)](https://aclanthology.org/2021.emnlp-main.27/)
