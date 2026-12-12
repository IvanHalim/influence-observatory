# Account workspace implementation checkpoints

The release builds on the uncommitted v0.5 working tree. Before editing, all 110 existing tests passed on 12 December 2026 with the available Node executable on PATH.

| Stage | Design and checkpoint |
| --- | --- |
| 1. Source history | Use the existing importer, v0.5 source records and an optional typed observations file. Use a JSON tuple of platform and original ID for every account. Python packages the evidence. Browser and Node share an offline period-selection implementation with inclusive UTC microsecond boundaries. |
| 2. Summaries and comparisons | Derive profiles from selected evidence, a single corpus annotation vocabulary and the selected review revision. Keep ordered stance histories, source counts, performed actions and cumulative measurements separate. |
| 3. Grouping and network | Compute each layer independently. Use source-backed sparse edges and reproducible threshold components. Bind neighbor projections to one named snapshot. |
| 4. Experimental review | Retrieve comparable authored statements within a bounded time-ordered history. Expose exclusions, context, different conditions and explicit corrections. Preserve the human review history separately. |

The post period filters published records. Measurement cutoffs filter knowledge dates. Directory search and pagination only change the display.


**Stage 1 passed.** `python -m unittest discover -s tests -p test_observations.py -v` passed six import tests. The initial three account-history tests covered platform ID collisions, time offsets and microseconds. The actual CLI and Chromium viewer exercised 73 posts, 47 optional observations, 71 in-period posts, seven boundary nodes, one undated item, an out-of-period parent, a genuinely empty period and portable review restore. Source-card display and namespace identity were checked before adding summaries.

**Stage 2 passed.** Tests and the study reconstructed all 16 dated stances for the sequence comparison. Accounts A and B each published four statements of support and four of opposition, with one versus seven observed transitions. Selecting either half of the period preserved its separate evidence. A Chromium interaction exercised both comparisons, per-post measurements of 10 and 15, a net change of five, explicit zero, and the two representations of one repost. The profile and comparison use source annotations directly.

**Stage 3 passed.** At a 120-second window the P/Q pair had three distinct shared-object witnesses; at 119 seconds it had none. A/B shared-following Jaccard was 1/3 and shared-followers Jaccard was 2/3. Removing all follows and adding follow-only boundaries preserved behavioral populations, memberships, edges, scores and witnesses. The study also withheld one paired event and varied the content threshold. Chromium exercised all six views, all four sharing relations, source navigation from the graph, search invariance and annotation changes before experimental pairing was enabled.

**Stage 4 passed.** `python -m unittest discover -s tests -p test_account_contradictions.py -q` passed four experimental-retrieval tests. The default search matched all five designated fictional pair outcomes. A regression check distinguishes publication timestamps known to the day or minute from aligned second-precision records. The interface confirmed, saved and restored a source-bound C01/C02 decision. Correcting the original stance produced a compatible pair and kept the earlier decision in the archive. The disabled mode reports unevaluated coverage. The final eight multi-step Chromium scenarios include both posts-only and optional-observation reports.

Run `python tools/evaluate_accounts.py` for the independent fixture checks and `python tools/validate_release.py --tests --browser` for the extracted workflow. The [release validation](V06_VALIDATION_REPORT.md) records the notebook, distribution and browser checks.
