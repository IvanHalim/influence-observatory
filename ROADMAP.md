# A bounded next project stage

Version 0.1 is complete as a teaching prototype for coordinated sharing. The next
stage should answer one empirical question with one documented dataset.

## 1. Real-data replication

Choose an accessible research export and record coverage and collection limits.
Reproduce the baseline with legitimate organizers, ordinary news bursts and
high-volume publishers as controls. Have a reviewer annotate a sample without
seeing the model's scores. Report disagreement, sampling design and errors.

Deliverable: a second notebook with a reproducible analysis and an error review.

## 2. Indonesian–English narrative similarity

Create a small annotated set of related and unrelated posts. Split by event or
time so near-duplicate posts do not leak across evaluation partitions. Compare
exact matching, TF–IDF and multilingual embeddings on the same held-out pairs.
Distinguish agreement from quotation, criticism and rebuttal.

Deliverable: a measured similarity component with visible failure examples.

## 3. Evidence-linked summaries

Introduce an optional LLM only after the evidence contract is stable. Every
summary claim should cite post IDs. Separate quoted claims from verified facts.
Measure unsupported claims, omitted counterexamples, cost and latency against
human review; do not treat the model as the ground-truth annotator.

Deliverable: an optional summarizer with explicit inputs, prompts and evaluation.

## 4. Engineering depth

Add durable dataset versions, incremental processing, bounded-memory indexes,
profiling, reproducible experiment metadata and deployment only when dataset
size or user workflows justify them. This stage draws on backend engineering and
performance work without making the learning notebook dependent on a complex stack.

Campaign attribution and causal effects on beliefs require evidence and study
designs beyond a co-sharing graph. They are not automatic extensions of a higher
coordination score.
