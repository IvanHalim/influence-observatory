# From an import to a review

[Documentation index](README.md) · [Setup](SETUP.md) · [Observation and review contracts](OBSERVATION_SCHEMA.md)

For the local browser app, begin with [Quick overview](../README.md#quick-start). The commands below build separate study artifacts from CSV, JSONL and related files.

## Import and check

Start with the [two-row CSV](../README.md#import-posts). JSONL uses the same field names, one UTF-8 object per line. Save the equivalent records below as `posts.jsonl`.

```jsonl
{"post_id":"p1","account_id":"river","timestamp":"2026-05-01T09:00:00+07:00","language":"en","text":"I support the park closure."}
{"post_id":"p2","account_id":"hill","timestamp":"2026-05-01T02:05:00Z","language":"en","text":"I oppose the park closure."}
```

```sh
python3 -m influence_observatory --input posts.jsonl --validate-only --out outputs/check.html
python3 -m influence_observatory --input posts.jsonl --accounts --out outputs/river.html
```

Validation writes `outputs/check_data/` only. Check `quality.json`, raw records and issues in `import.json`, and normalized detector inputs in `posts.csv`. The report command also writes an HTML and a sibling analysis JSON. Each can contain source details. Use separate private locations for distinct studies. A failed comparison can leave a completed import and an older report at the same path.

* **Column names.** Use distinct nonempty headers. Map canonical keys to source column names with `--mapping mapping.json`. For fields named id, author, date, body and lang, use `{"post_id":"id","account_id":"author","timestamp":"date","text":"body","language":"lang"}`. The [presets](../influence_observatory/ingest.py) also support FiveThirtyEight and Zenodo Honduras/UAE. A post permalink belongs in `source_url`. Put one shared HTTP(S) link in `url`. List metadata does not trigger multi-link parsing.
* **Provenance.** Keep platform IDs stable across inputs. `--namespace` sets a default, and a canonical `platform_namespace` on a row overrides it. Account keys combine platform and ID. Display names cannot merge identities. Use `--source-card FILE` for an attribution JSON object. A byte-identical file hash alone says nothing about collection completeness.
* **Context.** Canonical fields include `reply_to`, `quote_of`, `repost_of`, `post_type`, `parent_text`, `parent_speaker`, `quoted_text` and `quoted_speaker`. Linked context uses unambiguous retained posts from the same namespace. Preserve the speaker and original wording. Reposting alone gives no evidence of endorsement.
* **Dates.** Give an explicit offset. Use `--timestamp-format epoch-s`, `epoch-ms` or a documented strptime format when needed. FiveThirtyEight defaults to month/day/year and hour/minute, Zenodo to epoch milliseconds. Never guess the zone of a naive local date. Ambiguous or nonexistent local times require explicit offsets. `--start` and `--end` are inclusive offset-aware bounds. Missing times remain flagged for review with unresolved date scope. Repeat `--language` to select source values, ignoring case.
* **Failures.** Quoting errors can stop a file. Wrong column counts, malformed JSONL, empty content, excessive lengths and invalid identifiers can quarantine rows. Text is limited to 20,000 characters and URLs to 4,000. Account IDs and namespaced post IDs have a 200-character limit. Invalid URLs remain in raw data. Repeated identical rows for one ID collapse with origins retained. Conflicting rows exclude every version of that ID from analysis.
* **Size.** The default limits are 1,000,000 scanned rows and 10,000 retained records. Exceeding either fails the import. Filter first. `--max-scan-rows` and `--max-records` change the limits explicitly. The 100,000 retained-record ceiling applies to ingestion alone. Source hashing reads the whole file. See [measured analysis costs](PERFORMANCE.md).

For the older fictional similarity explorer, run `python3 -m influence_observatory --demo --out outputs/demo.html`. Open the HTML in Chrome to inspect a pair, its timestamps and its scores. The example includes 78 posts and writes analysis JSON, a CSV of posts and fictional labels alongside the HTML.

The older `--csv` route requires all five unique headers `post_id,account_id,timestamp,text,url`, nonempty IDs, explicit zones and text or URL. It trims outer whitespace, rejects malformed rows and conflicts, and limits input to 10,000 rows. Use `--input` for flexible mapping, provenance, source review and account analysis.

## What counts as an event?

For each pair of accounts, the content explorer retains qualifying post pairs as witnesses. It counts a maximum one-to-one matching of distinct normalized texts on each side, or canonical URLs in link mode. An identical announcement repeated 100 times contributes one distinct item. A greedy choice could undercount valid matches. The matching is deterministic and maximizes count. Several sets of witnesses can have the same count and different total similarity. Rewording can still inflate the count.

Both posts must be in the chosen period. The maximum time gap is a separate inclusive constraint. A zero gap includes simultaneous posts. To inspect near matches, choose a graded method, set the minimum event count to one, leave the upper score at 100 and clear **Include maximum score**. The graph displays at most 150 pairs. Table search changes what is visible. CSV exports all qualifying pairs subject to the active analytical bounds.

| Method | Representation |
| --- | --- |
| `url` / `text` | Canonical link equality / normalized text equality with at least 20 characters and three whitespace-separated words |
| `exact` / `normalized` | Nonblank input equality / Unicode NFKC, case folding and collapsed whitespace |
| `jaccard` | 100 × intersection size divided by union size of Unicode word-token sets |
| `tfidf` | 100 × cosine of normalized raw term frequencies weighted by 1 + log((1 + N)/(1 + document frequency)) |
| `semantic` | 100 × nonnegative part of cosine similarity between [optional sentence vectors](SETUP.md#optional-sentence-embeddings) |

TF–IDF fits the full analysis corpus. In-browser dates do not refit it. Empty lexical vectors are excluded. Similarity provides no translation, language identification or stance score. For imports, the default export floor is 70 and maximum gap is one day. Demo and strict CSV defaults are 30 and 90 days. A lower exported floor, wider gap or different methods require rebuilding. `--references` opts imports into fixed author shuffles. Hourly and 28-day UTC blocks preserve different activity counts. Shared news, schedules and specialization can violate exchangeability. See the [reference results](../benchmarks/reference_analysis.json).

## Account queries

Generate the fictional account workspace from the project root. This command needs only core Python. The adjacent JSON includes source identifiers and observations.

```sh
python3 -m influence_observatory --accounts --input data/account_demo/posts.jsonl --observations data/account_demo/observations.jsonl --namespace civic --source-card data/account_demo/source.json --methods normalized jaccard tfidf --min-similarity 0 --title "Civic notice archive · fictional account histories" --out outputs/accounts.html
```

Open the report and compare civic accounts A and B on May 1–8, 2026 UTC. Both have four supporting and four opposing statements but different sequences. Inspect the cited posts before interpreting a change. Follow edges describe snapshots. Likes without an action time stay under observations. Cumulative metrics use compatible measurements at the selected cutoff. A decline remains a negative net change. [Observation requirements](OBSERVATION_SCHEMA.md)

Save the following as `query.json` for the equivalent programmatic comparison. **Node is required for this step**, including when called through Python.

```json
{
  "account": ["civic", "A"],
  "period": {"start": "2026-05-01", "end": "2026-05-08"},
  "basis": "predicted",
  "compare": {"account": ["civic", "B"], "layers": true},
  "layer": {"layer": "shared_following", "threshold": 0.2},
  "experimental": true
}
```

```sh
node influence_observatory/account_export.js outputs/accounts.json query.json > outputs/account-view.json
```

Alternatively add `--account-query query.json` to the report command for `outputs/accounts.account.json` or call `influence_observatory.accounts.analyze_account_view(report["accounts"], query)`. To use corrected values, set `basis` to `reviewed` and include the matching narrative session under `review`. Use `--no-contradictions` when generating a report to disable experimental statement comparisons.

## Review and restore

1. Open the [Commons demo](../reports/Open_Narrative_Observatory.html), choose **Narrative → Compare positions → new clause 29** and compare a description with an endorsement. Check source location, date, speaker and verbatim passage. Unicode offsets start at zero and exclude the end.
2. Under **Targets and claims** choose **new clause 1**. Check Tom Collins's source. In **Review files** enter a reviewer name. Clarify which bill the target refers to with **Review target**, then save. Look at the original prediction alongside the edit.
3. Use **Export review history** before leaving. Restore in a fresh copy of the same report, or try the [automated example](../data/open_case/example_review_066.json) in a clean session. Switch the account summary to reviewed values. The original narrative counts stay tied to predictions.
4. Preserve the report and export together. Source changes, different scope, context, extractor or schema can require reassessment. Never edit a run ID to force compatibility. The original normalized-text desk, narrative annotations and account pair reviews use separate histories.

Exported reviews can contain reviewer IDs, notes, corrections and excerpts. Full evidence exports include underlying source records. Browser storage, imported raw data, HTML, JSON, exports, model checkpoints and caches need the same access controls as the original study. Inspect before sharing. The tool does not upload them or anonymize them.

## Trace a claim across communities

Open the [offline community report](../reports/Community_Observatory.html) and follow [the five-week investigation](COMMUNITY_WALKTHROUGH.md). Inspect a split and merge, compare support, opposition and quotation, then check the same publication pattern against two author shuffles. To use your own posts, add `--communities` to a report built with `--input`. The [dataset contract](DATASET_CONTRACT.md) covers both the current Social Confluence CSV and the proposed richer export.

[Methods](COMMUNITY_METHODS.md) · [Held-out results](REFERENCE_EVALUATION.md) · [Executed lesson](../notebooks/Communities_Claims_and_Context.ipynb)

## Choose a narrative profile

The demo focuses on similarity. For imported records, use `--narrative-profile` to change the reading rules, or `--skip-narrative` to omit that step. A successfully written report can contain abstentions, unsupported languages and failed predictions. Read the status and inspect the speaker, target and passage together.

| Profile | Scope and purpose | Needs | Evidence and limitations |
| --- | --- | --- | --- |
| **`civic`** (default) | Explicit English positions on park closure, bus lanes, transit fare increases, longer library hours and parking fees | Core Python | Fictional functional checks. Other issues often receive no reading. |
| `open-en` (experimental) | English clause rules for finding topics and positions beyond the catalogue | Core Python | [Exposed regression](validation/EXTRACTION_066.md). Limited vocabulary and weak joint topic and direction coverage. |
| `open-model` (experimental) | English topic and speaker proposals from a pinned local model | Matching recording or [local model setup](SETUP.md#local-model-setup) | [Small historical study](IMPROVEMENT_REPORT.md#local-model-results). Grounding checks reject many answers. Accepted interpretations can still be wrong. |
| `parliament-business` | English UK bill and briefing notices from registered sources | Core Python and matching case records | [Case demonstration](UK_PARLIAMENT_CASE_STUDY.md) with curated readings and limited exceptions for missing language. |

## Interpret the evidence

A near match could be a quotation, a syndicated announcement or an argument against another post. Open both originals. Check whether the time difference is meaningful given the timestamp precision and whether the collection covers both accounts equally. A graph edge summarizes selected evidence. It cannot identify an organizer.

The historical [IBM study](../OPEN_EVALUATION.md#focal-target-recovery) tested target extraction on annotated arguments. The Commons walkthrough demonstrates review on different, unlabeled material. On the separate v0.6.5 model study, discovery gave 43 exact-topic directional answers across 202 pairs from 135 posts. It got 36 right. That means **17.8% correct coverage overall** and 83.7% accuracy among qualifying answers. Giving the model the reference topic changes the task. See the [study guide](README.md#evaluation-records) for the separate results and protocols.

For larger imports, start with a short period. The default import compares posts up to one day apart with a score floor of 70. Dense comparisons can still take quadratic time. The default two-million-candidate guard applies to each collector call, including individual reference runs. [Measured workloads](PERFORMANCE.md) explain why a file that imports successfully can still overwhelm analysis or a browser.

## Keep the evidence and your review together

Reports embed source text and identifiers. Treat HTML, JSON, import directories, review exports, model checkpoints and caches as sensitive. Local storage provides no anonymization. Share files only with readers permitted to see the material. Export reviews before moving a report or clearing browser storage. Keep the matching original HTML because a different input or extractor revision may require reassessment.

## Method background

The project is a teaching implementation. For related approaches see the [QUT Coordination Network Toolkit](https://github.com/QUT-Digital-Observatory/coordination-network-toolkit), [CooRTweet](https://github.com/nicolarighetti/CooRTweet), [Pacheco et al.](https://arxiv.org/abs/2001.05658) and [Sentence Transformers](https://www.sbert.net/docs/package_reference/sentence_transformer/model.html).
