# Independent social text check for English discovery

Frozen on 19 December 2026 after checking the paper, schema, split counts and
file hashes, before running either extractor on EZ-STANCE. This supplements the
[original evaluation](OPEN_PROTOCOL.md) and [VAST comparison](OPEN_STANCE_PROTOCOL.md).
Keep both profiles as shipped in `66cca08`, with stock settings and fresh runs.
Do not tune on these data or change the adoption gates. Earlier IBM and VAST
results are replications on exposed data.

## Sample and separation

Use the entire **unprompted noun-phrase test split of subtask A** in
[Zhao and Caragea, ACL 2024](https://aclanthology.org/2024.acl-long.838/).
The authors asked one reader to propose targets and three to judge stance by
majority vote. Noun phrases are closer to our issue labels than constructed
claim sentences. Exclude claim, mixed, prompted and domain splits. Neither
training nor validation is used. Archive SHA-256
`4683d124c8c8dde1b1282c3f534efa6c0b92e22335a8821249ef1d63cb26455b`.
Member `subtaskA/noun_phrase/raw_test_all_onecol.csv` SHA-256
`c7a3ab039ec9084c4233deb3e7085b4f59c230e7f4c8d7b36b5b6ea5e2034e86`.

* Key each pair by unchanged, upstream-preprocessed `Text` and casefolded,
  whitespace-collapsed `Target 1`. Drop blanks. Reject unknown stance codes.
  Exclude every row of a contradictory key, then exclude overlap with earlier
  texts, then retain the first row of each identical judgment. Count exclusions.
  Use the original protocol's word-set Jaccard threshold of 0.8 against all
  IBM corrected test claims, VAST test comments, park, development challenges,
  blind pilot, English case including its supplement, civic account demo and
  Parliament posts. This does not detect all paraphrases.
* Infer once per distinct eligible text in first surviving pair order, using
  only that text, an opaque sequential ID and English metadata. Neither raw
  tweets, topics, keywords, split flags nor labels enter the extractor. Do not
  persist examples, identifiers or row-level results. Check all source slices
  against the provided text. Retain failures and abstentions in denominators.

## Outcomes

1. Across all eligible pairs, including `NONE`, count exact reference topics
   recovered in any voice, distinct emitted topics per text summed over texts,
   text coverage, pair recall and matches per emission. Count references that
   occur as contiguous normalized substrings of the input as a diagnostic.
   A nonmatch may be a reasonable extra topic. Labels are neither exhaustive
   nor character offsets. No inference about span or speaker accuracy follows.
2. On directional pairs only, map `FAVOR` to support and `AGAINST` to opposition.
   `NONE` need not express explicit neutrality. Count an answer only when the
   exact topic has author stances and they agree on one directional label.
   Report exact topics, joint answers, correct answers, confusion with abstentions,
   coverage, conditional accuracy, per-class precision, recall and F1 and macro
   F1 over represented reference classes. Undefined ratios are null. Count
   directional answers on `NONE` and on unjudged topics separately.

Report descriptive counts without an IID interval since tweets can support
multiple judgments and authors may recur. This joint task with no topic supplied
is different from the authors' supplied-topic classification experiment.
