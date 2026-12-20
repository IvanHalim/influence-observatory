# Roadmap after v0.7.1

## Delivered

- v0.4 introduced CSV/JSONL adapters, source provenance, quality reports, a reviewed real-data example and portable review.
- v0.5 added English civic proposals, speaker and frame evidence, grouping, prioritization and correction history.
- v0.6 added imported account timelines, comparisons, observations, engagement accounting and network views. Case-specific Parliament analysis, experimental English discovery and optional local inference followed.
- v0.6.6 covers [maintenance and validation](validation/V066_VALIDATION_REPORT.md). It keeps imported multi-platform data, the civic default, existing score definitions and an offline workflow.
- v0.7 delivers [connected components over time](COMMUNITY_METHODS.md), explicit proposition links and a [descriptive contextual shuffle](REFERENCE_EVALUATION.md). The [rich contract](DATASET_CONTRACT.md) still needs a separate producer implementation.
- v0.7.1 adds a [local CSV overview](LOCAL_SESSION.md) that opens the same sources in the advanced workspace.

## Later research

This is a proposed research sequence. Each row is conditional on permissions, a written protocol, a frozen implementation and independent evaluation appropriate to the claim. No row commits a capability to a release.

| Possible work and question | Required data and permissions | Evaluation prerequisite | Reliability dependency |
| --- | --- | --- | --- |
| Review utility and alternative multi-link event definitions. Can reviewers recover evidence more accurately or quickly? | Consented reviewers, permitted raw URL arrays, source offsets and tasks | Blind adjudication, controlled comparison of time, recall and errors | Stable review restoration, row provenance and event definitions |
| English extraction, later multilingual inference, tuning or different architectures. Can coverage improve without misattributing views? | Licensed training data and disjoint, permissioned multilingual threads with native-speaker judgments | Lock prompts and code before fresh issue, author and time splits. Score exact discovery, supplied topics, grounding and abstentions separately | Current gates, versioned caches, local replay and speaker tests |
| Independent validation of community lineage. Which observed groups persist? | Comparable repeated snapshots, stable permitted IDs and missingness records | Known-change simulations, stability to gaps, independent temporal labels | Snapshot scope, UTC cutoffs and reproducible account keys |
| Claim continuity. How robust is observed order to missing sources and uncertain readings? | Time-complete, permissioned histories, shared-news controls and labeled claim links | Verify lineage and temporal ordering, test against ordinary diffusion | Audited target groups, source timing and attribution |
| Inferential validation of reference models. Does a pattern exceed a credible comparison? | Matched ordinary news, complete activity windows and independently labeled episodes with reuse rights | Prespecified nulls, held-out events, false positives and robustness to shared sources | Exact witnesses, comparison budgets and recorded assumptions |
| **v0.8 or later** Bayesian behavior and coordination models. How sensitive are estimates to sampling and priors? | Consented longitudinal samples, measured exposure and independent labels | Calibrate probabilities on held-out populations and audit prior sensitivity | Validated references, coverage logging and reproducible counts |
| **v0.8 or later** expressed worldview or ideology mapping. What themes are explicitly expressed? | Permission for sensitive analysis, consent where required and contextual annotations | Independent agreement, fairness and harm review. Separate quoted speech and private belief | Reliable speaker checks, review provenance and correction history |
| Separate study of campaign attribution, intent or suspicion scores. Could independent evidence support such judgments? | Authorized corroboration beyond posts, verified case records and counterexamples | Prespecified error costs, independent evidence review, calibration and oversight | Auditable evidence and measured false positives. Similarity alone is insufficient |
| Separate causal study. Did exposure affect later behavior? | Permitted exposure and outcome histories, comparison populations and confounders | Defensible identification strategy, negative controls and sensitivity analyses | Time precision, collection completeness and verified lineage |
| Live collection, scraping, scheduling or credentials. Can coverage be recorded lawfully and consistently? | Platform permission, scoped access, retention conditions and credential handling | Compare to known snapshots and test gaps, duplicates, deletion and revocation | Import adapters, hashes, conflict handling and private storage |
| Cross-platform identity resolution. Which permitted links can be verified? | Explicitly authorized identity links and consented positive and negative examples | Independent link audit with false-merge limits and withdrawal tests | Separate namespaces, stable IDs and original source records |
| Scaling and interfaces. When would indexed storage, server queries, distributed processing, vector search, cloud hosting or a UI redesign be justified? | Representative workloads, permitted hosting and storage, privacy and access requirements | Compare with exhaustive oracles, measure omissions, resource use, rendering and recovery | [Sizing guide](PERFORMANCE.md), deterministic matching, archive integrity and portable reviews |

Use existing imported snapshots while these prerequisites remain unmet. Retain exposed studies for regression only. [Current evidence](README.md#evaluation-records) records the limits of the implemented methods.
