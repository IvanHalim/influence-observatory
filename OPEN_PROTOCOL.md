# English issue discovery evaluation protocol, revision 1

Frozen before evaluating the new grammar. No fitting on final examples. Keep the
old civic-patterns profile as comparator and default pending all promotion gates.
Run both on identical input records, stock settings and fresh caches. Pin code and
data identities in the results. No supplied target mode, fallback or network inference.

## Units and partitions

* Existing fictional park examples are exposed regression cases. New authored
  challenges are development tests, including direct, quoted and reported speech,
  conditions, negation, unknown references, multiple issues and near-miss pairs.
  Their expectations are visible to developers. They cannot establish independent accuracy.
* Re-evaluate all 119 rows of the known IBM environmental diagnostic separately.
  For a new comparison take **all remaining motions** in the same pinned IBM Claim
  Stance test CSV (see [source](data/target_probe/SOURCE.md)). Keep upstream order.
  Exclude any final text matching an exposed text exactly or with token-set Jaccard
  similarity ≥0.8 (Unicode casefolded word tokens). Keep repetition within the final
  set and report duplicate counts. Do not train on any IBM split. The holdout unit
  is a motion. No thread, author, event or time generalization claim. Freeze code
  before running final evaluation, including before inspecting final predictions.
  If results inform tuning, label those results exposed and reserve fresh data.
* For both IBM slices exclude incompatible claims, missing or malformed gold spans
  from scoring, reporting counts by reason. Compare against the single annotated
  focal target per compatible corrected claim. Use opaque sequential IDs, verbatim
  corrected text and English language only. Never pass motion, stance, label, gold
  target, gold offsets or topic-dependent context to inference. IBM Pro/Con concerns
  a motion. It cannot validate a speaker's position.
* Previously reviewed Parliament and new attributed real cases supply workflow,
  source integrity, coverage and error examples only. Preserve separate blank
  annotation packets for two independent readers and later adjudication.

## Measures

* Primary external outcome is micro exact target **string** precision and recall.
  Collapse whitespace and casefold only. Deduplicate emitted target labels within a
  record across voices. Count at most one true positive per record. Other emitted
  strings are misses relative to this one reference even if defensible alternative
  targets or paraphrases. Report emission coverage, exact hits per emitting record
  and token-set overlap (best F1 per record, zero on abstention). Check open target
  offsets against gold boundaries separately. Civic has no dedicated target offsets.
  List motion denominators and a 95% percentile interval from 2,000 paired resamples
  of *whole motions* with replacement, seed 319, for the final exact recall
  difference. This is descriptive variation over observed motions, sensitive to
  shared subject matter. No interval for two exposed motions. Undefined ratios are null.
* For authored challenges score explicit speaker–target occurrences with the
  expected speaker role/name and target text. Report stance confusion including
  abstention, class counts, precision/recall, macro F1 over represented reference
  classes and conditional correctness. Count extras and attribution errors.
  Compare claim groups on declared equivalent and distinct pairs, including
  opposite positions, dates, conditions and speakers. Report missed equivalents
  and false merges separately. Check every emitted span by exact code-point slicing.
  Successful reconstruction alone does not validate the interpretation.
* Measure wall time including extraction, validation and grouping on identical
  batches, cold then warm, with Python allocation peaks. Separate interpreter
  startup and I/O. Record environment, bytes, failures and incomplete rows.
  Compare outputs across runs. No optional weights or hosted service.
* No independent claim of attribution, grouping, evidence support, stance accuracy
  or reviewer utility from IBM or the development cases. An aligned source, if
  located, must have its own frozen mapping and split before testing.

## Prospective adoption gate

Require **all** of the following before replacing the default. On fresh motion-held-out
data require ≥50% target coverage, ≥75% exact precision, a positive lower interval
bound on recall gain and no systematic failures. On independently adjudicated English
posts spanning at least ten issues and 200 target occurrences require ≥90% speaker
accuracy, ≥80% stance macro F1 including abstentions, no attributed speech promoted
to author among at least 50 quoted cases, and ≤5% false merges on ≥100 negative pairs.
Require complete span reconstruction, zero invalid/time-limited rows on in-budget
evaluation data, and cold analysis of 512 short development records within 10 seconds
and 128 MiB peak traced Python allocations on the test host. Missing evidence fails
a gate. Keep experimental opt-in status even if selected demonstrations look promising.
