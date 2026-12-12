# Real-world dataset integration — v0.4

## Source and attribution

Cima, L., Mannocci, L., Avvenuti, M., Tesconi, M., & Cresci, S. (2024).
**Coordinated behavior in information operations on Twitter.** IEEE Access.
https://doi.org/10.1109/ACCESS.2024.3393482

Pinned dataset: https://zenodo.org/records/23318545 (v4, DOI 10.5281/zenodo.23318545).
Creators: University of Pisa and the Institute of Informatics and Telematics, CNR.
The record declares **Creative Commons Attribution 4.0 International**:
https://creativecommons.org/licenses/by/4.0/ . The upstream research-use notice and
liability disclaimer are reproduced verbatim in `data/real_world/UPSTREAM_README.txt`.
Retain attribution and that notice when redistributing the extract. No endorsement
by the creators is implied. Posts are provided as research data, not endorsed claims.

Retrieved 2 December 2026. `SOURCE.json` records URLs, file hashes and the selection.
Each JSONL file contains the first 1,000 complete upstream rows, preserving raw bytes.
**Modification: selection of a prefix only; no rewriting of included records.**
The hashes verify the included extracts, not the full upstream files. The explicit
fetch script streams the same prefixes and fails if their hashes no longer match.

## Why this source, and what it cannot establish

It contains real text, author IDs, timestamps and repost/quote/reply metadata. A
known-operation collection and a topic-related comparison collection exercise one
import path. The authors' `good` field is source membership, not independent evidence
that every post outside the operation is organic or every post inside is coordinated.
This release does not use it in similarity or review ranking.

The prefixes are **not representative, random, or complete temporal slices**. They
have different topic, author and date coverage. Fixed equal row counts do not make
them matched controls. Event prevalence, recall and general detection accuracy cannot
be estimated. This is an offline integration/quality/review case study, not a classifier
benchmark. A future research study should process complete source files, select a
prespecified contiguous period, document remaining coverage limits and obtain
independent annotations for the target being evaluated.

## Observed quality findings in these exact 2,000 rows

| Measure | Result |
| --- | ---: |
| Scanned rows | 2,000 |
| Retained source-ID records | 1,975 |
| Additional conflicting rows in issue ledger | 25 |
| Retained IDs with conflicts, review-only | 10 |
| Eligible posts | 1,965 |
| Normalized-text review groups | 733 |

All versions of those 10 conflicting IDs are excluded from analysis. The first is
retained in the inventory, and all additional conflicting raw rows remain in the
issue ledger. The notebook displays differences without speculating about their
origin. These are **conflicting IDs**, not duplicate-content posts. In this extract,
source times are on minute boundaries despite millisecond encoding.

## Internal representation

`Post` is the unchanged, minimal analysis type: post ID, account ID, UTC timestamp,
text, optional single shared URL. The importer keeps a richer record alongside it:
original source ID, language, relationship metadata, raw object, source row locations,
quality flags and analysis eligibility. This preserves backwards compatibility.

- Canonical CSV/JSONL uses the usual field names; mappings can rename them.
- Zenodo reads `tweetid`, `userid`, `tweet_time` (epoch milliseconds), `tweet_text`,
  `tweet_language`, and explicit reply/repost/quote identifiers.
- FiveThirtyEight reads `tweet_id`, `external_author_id`, `publish_date` (explicit
  `%m/%d/%Y %H:%M` format), `content`, language, retweet indicator and permalink.
  Caller-supplied timezone assumptions are recorded. No origin-based timezone guessing.
- JSONL must contain one object per line. CSV supports BOM and quoted multiline fields.
  CSV provenance uses the ending physical line of each record.
- Missing source IDs receive a stable raw-record hash, clearly flagged. That cannot
  establish identity across edits; supply trustworthy source IDs whenever available.
- IDs include the supplied namespace. Use one source/platform namespace per import.
- Identical raw records with the same ID collapse with all source locations retained.
  Differences in any raw field under the same ID are conservatively treated as
  conflicts. This may exclude changing metrics; no latest-version guess is made.
- Invalid times/accounts stay review-only. Invalid URLs are excluded from URL analysis
  with raw values retained. Empty/oversized content and malformed rows are quarantined.
- Date and language selection happens before ID resolution among retained records.
  Conflicts outside the selected subset are not investigated by that import.
- No stemming, translation, political classification or automatic narrative labeling.

## Review workflow and export semantics

The queue groups normalized identical text only (Unicode NFKC, casefold, whitespace).
Link-only posts stay separate. All retained records, including singletons and
review-only records, are accessible. Ranking is account count then post count, or
explicit recent/unreviewed ordering. It is not calibrated relevance or risk.

Record human observations, alternate explanations and follow-up needs in notes.
Bookmarks and statuses persist in local browser storage when available. Review JSON
is portable; restore validates the dataset fingerprint and group IDs before replacing
annotations. It does not silently apply saved graph settings. Source records, issues,
configuration and full-group evidence can be exported; counts in exported group evidence
include all group members, not just the currently visible filtered subset.

Review grouping spans the retained dataset, independent of graph time/gap thresholds.
Graph controls filter eligible comparisons; review text/language/status filters change
only the queue. Both contexts are included in exported review/evidence files.

## Performance and evaluation limits

Streaming import avoids loading the full raw corpus, but selected records/issues remain
in memory and full-file hashing adds I/O. The exporter is a bounded offline research
prototype, not a million-post browser application. Dense candidate sets can be quadratic;
explicit comparison budgets fail rather than returning silently incomplete evidence.
Above 500 eligible posts the interactive sensitivity grid is skipped. The notebook
computes a deliberate sensitivity table, and tables/evidence are paginated.

For the pinned extract, at similarity >=70, gap <=1 day and >=3 distinct events:
normalized equality produces 861 pairs, Jaccard 867, TF–IDF 879. These are **relationship
counts, not true positives**. The notebook reproduces these results and reports timing.
Optional semantic models were not run on this Spanish corpus; no multilingual accuracy
claim is made. Framing, stance, political-neutrality classification and automated
narrative intelligence remain future v0.5 work.
