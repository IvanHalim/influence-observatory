# Influence Observatory v0.6

[Offline reports](reports/) · [Notebooks](notebooks/) · [Documentation](docs/) · [Project map](#project-map)

Open the [workspace guide](reports/Workspace_Guide.html) in a browser for a tour. Run terminal commands from the repository root. Jupyter can start a kernel in the root or in `notebooks/`.

## Read English positions with a local model · v0.6.5

Open [the offline model comparison](reports/Model_Narrative_Observatory.html) and choose **Narrative → Targets and claims → rent control**. Compare the two posts that call the policy a disaster and a necessity. Both name the same issue. The model reads opposite positions, while the grammar finds the target without assigning an author direction. Inspect **Evidence basis** and the exact passage before accepting either reading.

This is a **recorded replay** of 16 fictional development posts. It works without weights or a server. The [executed lesson](notebooks/Discovering_English_Issues.ipynb) separates examples from the [independent evaluation](docs/IMPROVEMENT_REPORT.md#local-model-results). The model remains opt-in. The default is still `civic`, and the rule-based `open-en` and `parliament-business` profiles remain available offline.

**Experimental result.** On 202 directional judgments, the model gave 43 exact-topic directional answers and got 36 right. That is 83.7% accuracy among answers and 17.8% correct coverage overall, below the 20% goal. The grammar answered none. Review the source before relying on any proposed position.

### Local model setup

For **new inference only**, use the pinned [Unsloth GGUF](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9) of [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) and [llama-cpp-python](https://llama-cpp-python.readthedocs.io/en/latest/). The following setup was tested on an Apple M1 with 16 GiB and Python 3.12. Use a native arm64 interpreter. Work from the repository root. Skip setup and download if the environment and weights already exist.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/metal llama-cpp-python==0.3.16
mkdir -p .cache/observatory
MODEL=.cache/observatory/Qwen3-4B-Instruct-2507-Q4_K_M.gguf
curl -fL -C - 'https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf' -o "$MODEL"
echo "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597  $MODEL" | shasum -a 256 -c -
```

The file is 2,497,281,120 bytes. On interruption, repeat the curl command to resume. The application checks the digest before loading. Nothing is fetched by inference, tests, notebook execution or the viewer.

### Run one analysis

Use the following command with the example or substitute your English CSV or JSONL. Include `post_id`, `text`, `language`, and, for the account timeline, `account_id` and a dated `timestamp`. Use a separate private checkpoint for each study.

```sh
.venv/bin/python -m influence_observatory --input data/model_case/posts.jsonl --namespace pilot --accounts --narrative-profile open-model --gguf .cache/observatory/Qwen3-4B-Instruct-2507-Q4_K_M.gguf --model-checkpoint outputs/my-pilot.jsonl --out outputs/my-pilot.html
```

Open the generated HTML locally. Repeating the command reuses matching entries, including first failures. To read only existing predictions, replace `--gguf PATH` with `--model-replay`. Use a new checkpoint to make another attempt. Keep reports, import folders and checkpoints private when working with sensitive text. An unavailable runtime produces an explicit failure status. It never switches to grammar predictions.

* **Offline demonstration** — `python tools/build_model_case.py --out outputs/replay.html` checks the bundled recording and reconstructs all readings.
* **Fresh paired evaluation** — use the [one-command study](MODEL_PROTOCOL.md#reproduction) after obtaining the three external data files. Keep its private directory for rescoring. The [published aggregates](benchmarks/model_evaluation.json) omit individual posts.
* **Supplied-target diagnostic** — use `session.classify(source, target)` in the notebook's optional live cell. The supplied topic is isolated from discovery and is never used to improve the displayed discovery results.

## Discover English issues outside the civic catalogue · v0.6.4

Open [the offline English comparison](reports/Open_Narrative_Observatory.html) and choose **Narrative → Compare positions → new clause 29**. Read one member's endorsement next to another member's description of the same proposal. Under **Targets and claims**, select **new clause 1**, open the Tom Collins record and compare the two extractions with the original. The [walkthrough](docs/IMPROVEMENT_REPORT.md#walkthrough) shows how to correct the target and restore a portable review.

For your own English CSV or JSONL, supply `post_id`, `text` and a `language` such as `en`. Add `account_id` and an offset-aware `timestamp` for dated account comparisons. Include `quoted_text`, `quoted_speaker`, post type and reply/repost references where available. Missing language is unsupported. Missing time stays outside the dated analysis. [Input and review contract](docs/OBSERVATION_SCHEMA.md#english-discovery-and-review-compatibility)

```sh
python -m influence_observatory --input my_posts.jsonl --accounts --narrative-profile open-en --methods normalized jaccard --out outputs/issues.html
python tools/build_open_case.py --out outputs/commons.html
python tools/evaluate_open.py --output outputs/open
```

Use Python 3.10+ from the project root. Report generation needs no model, hosted service or API key. For the Commons rebuild use a system time-zone database or install `tzdata` if Europe/London is unavailable. The standard installation includes tzdata on Windows. The HTML and imported sources stay local. Share reports and review exports only with people permitted to read the underlying material.

**Keep the civic baseline for the original workflow.** Omitting the profile or selecting `--narrative-profile civic` uses the original five-proposal extractor. The experimental `open-en` report includes both passes. It found 420 of 1,170 independently marked IBM targets across 28 reserved motions. Its 61.9% exact precision fell below the promotion threshold. Neither backend found an exact topic together with an author direction on the 1,914 eligible VAST pairs. Use the new path for candidate discovery and inspect every interpretation.

The [fresh social post test](OPEN_EVALUATION.md#ez-stance-social-posts) recovered 122 of 2,663 annotated topics with `open-en`. Neither profile recovered a topic together with the author's direction on any of 1,721 directional pairs. This update also keeps reviewed quotations out of author position changes and prevents workflow notes from changing account analysis IDs.

[Executed lesson](notebooks/Discovering_English_Issues.ipynb) · [Results and reproduction](OPEN_EVALUATION.md) · [Design, costs and limitations](docs/IMPROVEMENT_REPORT.md)

```sh
python -m pip install ".[notebook]"
jupyter lab notebooks/Discovering_English_Issues.ipynb
python tools/validate_narrative_notebook.py --open-en
```

## Existing account and Parliament examples

Open [UK_Parliament_Observatory.html](reports/UK_Parliament_Observatory.html) for a real, offline example of the **Account**, **Narrative** and **Influence** workspaces together. The tour uses 249 public posts from six Bluesky and Mastodon accounts over 1–11 December 2026. Compare the two chambers, inspect which words support an education committee’s proposed remedy, and see two feeds announce the same research briefing 6.951 seconds apart. [Case walkthrough and rebuild command](docs/UK_PARLIAMENT_CASE_STUDY.md) · [Dataset and collection limits](data/parliament_bluesky/SOURCE.md)

The [offline workspace guide](reports/Workspace_Guide.html) walks through the fictional demo, including account histories, post similarity filters, engagement, network evidence and portable reviews.

Open [Account_Observatory.html](reports/Account_Observatory.html) to explore a fictional civic archive offline. Select account **civic / A**, set May 1–8, 2026, and compare it with **civic / B**. Each published four supporting and four opposing statements about the park closure. Their dated evidence shows one and seven changes respectively.

Use **Explore** in the top navigation, then choose **Jaccard · word overlap** or **TF–IDF · weighted word overlap** for graded post comparisons. To hide only perfect scores, leave **Maximum similarity** at **100** and clear **Include maximum score**. Set **Minimum matching events** to **1** to see account pairs supported by a single post match. Both score bounds apply before the explorer chooses distinct events.

### Build an account workspace

```sh
python -m influence_observatory --accounts --input data/account_demo/posts.jsonl --observations data/account_demo/observations.jsonl --namespace civic --source-card data/account_demo/source.json --methods normalized jaccard tfidf --min-similarity 0 --title "Civic notice archive · fictional account histories" --out outputs/accounts.html
python -m pip install ".[notebook]"
jupyter lab notebooks/Account_Histories_Communities_and_Review.ipynb
```

Open the HTML directly. The adjacent JSON contains the normalized observations, source provenance and analysis inputs. Browser viewing and Python report construction work locally. Running the account notebook or computing account-view JSON from Python also requires Node.js 18 or later on PATH. `--observations` is optional. A posts-only import still supports history, summary, comparison and behavioral analysis where source evidence exists. A canonical `platform_namespace` identifies a row's platform, and the CLI namespace supplies the default. `display_name` is presentation metadata. The platform and original account ID form the key.

Date controls select inclusive UTC publication boundaries. A calendar end date includes its last microsecond. The directory distinguishes all supplied posts, dated posts in the selection and undated inventory. Completeness of the underlying collection is unknown. Follow edges use dated snapshots. Likes with unknown event time stay in an observation-time listing. Cumulative post metrics use one compatible measurement per post and metric definition at the selected cutoff. A decline between two readings remains a negative net change. Liked, quoted and reposted material retain their source attribution.

The workspace can use original predictions or the current v0.5 reviewer corrections. Search and pagination select displayed rows. Changing period, cutoff, annotation basis, network projection or analytical parameters recomputes the relevant view. A restored review must match its source and schema. Historical reports retain their own review histories.

### Export a reproducible account view

Save this query as `query.json`. Use `--account-query query.json` with the report command above, or run the included Node script on an existing JSON report.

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

The Python equivalent is `influence_observatory.accounts.analyze_account_view(report["accounts"], query)`. For reviewed values, set `basis` to `reviewed` and supply the compatible v0.5 session envelope under `review`. Use `--no-contradictions` to disable the experimental statement-pair workflow for a report.

The [observation contract](docs/OBSERVATION_SCHEMA.md) specifies inputs, coverage and conflict handling. The [executed account notebook](notebooks/Account_Histories_Communities_and_Review.ipynb), [evaluation](docs/ACCOUNT_EVALUATION.md) and [release validation](docs/validation/V06_VALIDATION_REPORT.md) contain worked examples, comparison limits and measured results.

## Narrative review introduced in v0.5

Open [Narrative_Observatory.html](reports/Narrative_Observatory.html) for an offline review of a fictional park closure. Select **Claims and narratives** to read the recurring proposal, then **Compare framing** to see the source passages side by side. In **Review queue**, open the quotation to see Mira's support and the author's objection to the same closure. Save a correction, reload the report and use **Export review history** to take it to another browser.

The local Python baseline recognizes explicit English statements about park closure, bus lanes, transit fare increases, longer library hours and parking fees. Each stance belongs to a speaker and target. Each frame cites the wording that presents a problem, cause, evaluation or remedy. Out-of-scope text, unresolved quotations and uncertain positions carry a status and reason. No keys, downloads or network calls are needed for this path.

### Run the v0.5 workflow

From an extracted source release or checkout, with Python 3.10+:

```sh
python -m influence_observatory --input data/park_policy.jsonl --namespace park --source-card data/park_policy_source.json --methods normalized jaccard --title "A proposed park closure · fictional policy debate" --out outputs/park.html
python -m pip install ".[notebook]"
jupyter lab notebooks/Narrative_Intelligence_and_Review.ipynb
```

Open `outputs/park.html`. Its sibling `park.json` contains the complete imported sources, predictions, run identity and queue. The directory `park_data/` holds the import, quality summary and normalized detector CSV. Browser edits live in local storage and portable review exports. The executed [notebook](notebooks/Narrative_Intelligence_and_Review.ipynb) walks through the analysis and its failure cases.

For your own CSV or JSONL, supply `--input` and a source `language` column. Optional context fields include `post_type`, `reply_to`, `repost_of`, `quote_of`, `quoted_text`, `quoted_speaker`, `parent_text`, `parent_speaker` and `source_url`. The canonical preset reads these names directly. Other presets support explicit `--mapping`. Links to retained, conflict-free records in the same namespace are available as context. Unknown timestamps stay outside chronological statistics. To limit the actual analysis scope, rebuild with `--start` and `--end`. To build only the earlier import and relationship views, use `--skip-narrative`.

### How to read the results

- A topic collects discussion of an issue. Within it, the baseline compares full propositions and a small grammar of explicitly supported proposals and their stated goals. Two different wordings of a recurring proposal and goal can become a candidate narrative. The representative label quotes one occurrence. Other repeated propositions can become claim groups. Singletons remain inspectable.
- Stance and frame spans use Unicode code points, starting at zero and excluding the end. Open a record to inspect the source field, speaker, target, post type and source location. Comparison and timeline counts describe this import. First observed means the earliest dated evidence supplied.
- One queue entry represents one retained post. Priority is a weighted mean of ambiguity, attribution complexity and coverage, with default weights 2, 1 and 1. Coverage gives less common target/label/role combinations more weight. The queue considers one post per wording family per round. Punctuation/case variants and up to one word substitution in 6–48-word posts with matching stance readings can share a family. Ranking families have no effect on narrative groups or evidence counts.
- A reviewer can change weights in the report or pass a JSON object such as `{"ambiguity":2,"attribution":1,"coverage":1}` via `--review-weights FILE`. Chronological, coverage, seeded random (`--seed`) and legacy breadth orders are available. Filters select from a fixed analysis run. Each post keeps its own review history, including repeated posts.
- Counts, analysis filters and priority components use original predictions. Reviewer decisions are displayed alongside those predictions. A portable history binds corrections to the dataset fingerprint, analysis schema and run ID. A change to source content, context, extraction revision, codebook, grouping rules or scope requires a fresh review on the new run. Keep the original report with its portable history. The legacy normalized-text review desk retains its separate session format.
- The external target probe checked 116 independently annotated targets outside this five-proposal catalog. The baseline recovered zero. Speaker stance, narrative grouping, frame functions and queue usefulness have fictional functional checks and still lack independent in-domain validation. See the [codebook](docs/NARRATIVE_CODEBOOK.md), [evaluation protocol and results](docs/NARRATIVE_EVALUATION.md) and [release validation](docs/validation/V05_VALIDATION_REPORT.md).

Earlier studies remain available in [the synthetic explorer](reports/Influence_Observatory.html), [the Honduras review desk](reports/Real_World_Observatory.html) and their respective notebooks.

## The v0.4 real-data study and review workflow

Start with **`reports/Real_World_Observatory.html`** for a ready-to-open real-data report,
and **`notebooks/Real_World_Integration_and_Review.ipynb`** for the 14-cell executable case study.
Both use the bundled 2,000-row, attributed Honduras research-data extract. The
original synthetic explorer and build-from-scratch notebook remain available.

- CSV/JSONL adapters: canonical fields, FiveThirtyEight, and Zenodo Honduras/UAE.
- Custom field mapping, explicit timestamp formats/timezones, inclusive date and
  language filters, streaming source reads and explicit size guards.
- Original records, row locations, file hashes, import configuration and source card.
- Quality reports; incomplete records remain review-only, conflicting IDs exclude
  all versions, and duplicate ingestion is distinct from repeated posting.
- A paginated review queue grouped by normalized identical text, with search,
  language/eligibility/status filters and transparent account-count/recent ordering.
- Human review notes, bookmarks, statuses, local persistence, portable restore,
  and full-group evidence export with source records and analysis settings.
- Paginated account-pair tables; optional method selection and reference experiments.

**The historical Honduras report contains source and similarity evidence.**
A review ranking is not a suspicion score. The case study is a biased convenience
extract, not a validated detection benchmark. See [REAL_WORLD_DATA.md](docs/REAL_WORLD_DATA.md)
for source attribution, schema, observed conflicts, selection bias and reproducibility.
The historical checks and environment limits for v0.4 are in [V04_VALIDATION_REPORT.md](docs/validation/V04_VALIDATION_REPORT.md);
earlier validation records remain historical v0.3 evidence.

### Run the real-data case study

```bash
python -m pip install -e ".[notebook]"
jupyter lab notebooks/Real_World_Integration_and_Review.ipynb
```

Or build a report with Python 3.10+:

```bash
python -m influence_observatory --input data/real_world/honduras-bad-anonymized.jsonl data/real_world/honduras-good-anonymized.jsonl --preset zenodo --namespace honduras --source-card data/real_world/SOURCE.json --methods normalized jaccard tfidf --out outputs/real.html
```

The flexible `--input` route defaults to scores ≥70, gaps ≤1 day, and skips fixed
reference shuffles. `--references` opts into them. `--methods` selects which evidence
to precompute. The original `--csv` route and demos retain their previous defaults.
The case study skips the expensive interactive heatmap above 500 eligible posts;
the notebook still runs an explicit sensitivity table. The table shows 100 pairs per
page, the graph 150 pairs, and CSV exports **all** qualifying pairs including the
minimum-event setting. The review queue shows 25 groups per page and 20 source records
per evidence page. Singleton groups remain accessible.

### Import your own data

```bash
# Validate first. Writes my_study_data/import.json, quality.json and posts.csv.
python -m influence_observatory --input my_posts.jsonl --validate-only --out outputs/my_study.html
# Explicitly map other column names with a JSON file, e.g. {"text":"body"}.
python -m influence_observatory --input my_posts.csv --mapping mapping.json --out outputs/my_study.html
# Naive FiveThirtyEight dates require an explicit, documented assumption:
python -m influence_observatory --input IRAhandle_tweets_1.csv --preset fivethirtyeight --assume-timezone UTC --start 2016-11-01T00:00:00Z --end 2016-11-02T00:00:00Z --out outputs/ira.html
```

Missing timestamps/accounts are not fabricated. Review-only records are retained even
when an unknown timestamp prevents resolving a requested date filter. Their flags
explain this. Source labels remain raw metadata and never enter detector `Post` objects.
The Zenodo adapter preserves URL-list metadata but does not automatically perform
multi-link extraction. Use text methods for the bundled sample. A tweet permalink is
kept as provenance rather than misclassified as a shared article URL.

Limits: 1,000,000 scanned rows and 10,000 retained records by default; exceeding a limit
fails explicitly. Narrow filters or explicitly raise `--max-scan-rows` / `--max-records`.
The supported retained cap is 100,000 for ingestion, **not** a browser or dense-analysis
performance promise. Source hashing reads the entire file for provenance. Files must
fit the machine's disk/storage constraints; selected records and issues use memory.
On Windows, the small `tzdata` dependency supplies IANA timezone definitions.

The browser review filters are separate from graph analysis filters. Notes are keyed
by dataset fingerprint and normalized-text group ID; they are not labels applied by
the detector. Newly generated reports merge restored entries with existing groups. Replacing a differing entry in the legacy desk requires confirmation. Save a portable review JSON before
moving reports or browsers. HTML/JSON/evidence exports contain original source data.

### Validate v0.4

```bash
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v
python tools/validate_notebook.py --kernel --write-outputs
python tools/validate_real_notebook.py --write-outputs
python tools/reproduce_real_case.py
# Optional DOM interaction tests (Node.js 18+; no browser needed):
npm ci
npm run test:review
# Optional real Chromium suite for the legacy explorer:
python -m playwright install chromium
python tools/validate_explorer.py
python tools/package_release.py
```

The notebook validation helpers use Jupyter's in-process kernel protocol, appropriate
when local sockets are unavailable. Normal JupyterLab Run All works on an unrestricted
local machine. Core runtime analysis has no ML dependency; sentence embeddings remain
an optional extra. The release includes the two earlier major audit fixes.

## Preserved v0.3 analysis capabilities

- Preserved link-sharing and normalized-text baseline APIs and original fixture.
- Exact text, normalized text, Jaccard, TF–IDF and optional local sentence embeddings.
- Independent inclusive analysis dates, maximum posting gap and minimum event count.
- Minute-to-90-day presets, custom seconds and wider Python exports within dataset scope.
- Account graph, pair search, side-by-side source posts, scores, timestamps and time gaps.
- Chronological evidence navigation and a clickable similarity-versus-gap heatmap.
- Parameterized CSV export and fixed, clearly labeled randomization comparisons.
- Fictional paraphrases, shared news, reposts, opposing viewpoints and recurring patterns.
- Separate labels, reproducible evaluations, runtime records and failure examples.

**Similarity is not certainty of coordination.** Identical text can be a quotation,
ordinary repost or shared announcement. Similarity does not establish agreement;
opposing positions can be highly similar. Graph components are not inferred organizations.
The app does not infer intent, deception, sponsors, truth or causal influence.

## Quick start

Python **3.10+**; core analysis uses the standard library; Windows timezone support uses `tzdata`.
From the project folder, installation is optional:

```bash
python -m influence_observatory --demo --min-similarity 0 --out outputs/report.html
python -m influence_observatory --csv my_posts.csv --out outputs/my_report.html
# Preserve the original link-sharing dataset:
python -m influence_observatory --legacy-demo --out outputs/legacy.html
```

Or install with `python -m pip install .` and use the `influence-observatory` command.
Each command writes the HTML and analysis JSON. Demo commands also save posts and
separate labels alongside the report. `--title`, `--seed` and `--permutations` customize
its title, fictional generator seed and fixed reference repetitions.

The normal CLI export floor is **30**, to reduce dense lexical comparisons. Use
`--min-similarity 0` for the full 0–100 range, as in the shipped sample. Lower scores
are visibly unavailable in restricted exports; the app never silently treats missing
precomputed evidence as no relationships. Equality methods have only matches scoring
100, so their similarity slider is disabled.

`--max-window-days 90` is the default export limit. For a dataset spanning 120 days,
`--max-window-days 120` enables wider custom gaps. The actual maximum is capped by
the dataset's observed span. Narrowing the analysis period filters **both** posts;
changing the gap does not change that period. Zero allows simultaneous posts.

## What counts as an event?

The legacy API counts distinct shared objects, preserving v0.1 behavior. The new
content API counts a **maximum one-to-one matching of distinct content on each side**
of an account pair. Text is normalized for event identity; link mode uses canonical URLs.
Repeating identical content 100 times contributes one event across the selected period.
A single piece of content cannot contribute several events by matching multiple variants.

Maximum matching avoids greedy undercounting and makes relationship counts monotone
when relaxing score/gap thresholds. The selected matching is deterministic, but it is
not a maximum-total-similarity matching; equally sized matchings can have different
representative witnesses. Those witnesses are presented chronologically by the later
post time. All eligible witnesses are retained in the exported analysis before counting.

This is an operational definition, **not a recovered set of independent real-world
events**. Reworded reposts can still inflate counts; identical recurring announcements
on different dates are intentionally collapsed. The UI explains this tradeoff.

## Similarity definitions

| Method | Representation and score |
| --- | --- |
| `url` | Canonical HTTP(S) link equality; original behavior |
| `text` | Original NFKC/case/whitespace equality with ≥20 characters and ≥3 whitespace words |
| `exact` | Nonblank input-string equality; CSV ingestion trims outer whitespace |
| `normalized` | NFKC, case folding and whitespace collapse; no minimum length |
| `jaccard` | 100 × intersection / union of Unicode word-token sets |
| `tfidf` | Raw term frequency × smoothed IDF, L2 normalization, 100 × cosine |
| `semantic` | Optional local sentence vectors; 100 × max(0, cosine) |

TF–IDF uses `idf(t) = 1 + log((1+N)/(1+df(t)))`, fitted to the **full supplied corpus**.
Its weights remain fixed when the exported date controls change. To refit IDF on a
subset, supply that subset to a new Python analysis. Empty lexical vectors are excluded.
No stemming, stopword list, language inference, translation or stance detection is hidden
in the scorer. The tokenizer is not a full multilingual segmentation system.

Equality buckets and time-evicted inverted token indexes avoid unnecessary comparisons.
Positive lexical thresholds require shared tokens. Semantic candidates cannot safely
use that shortcut, so all cross-account pairs within the gap are scored. Zero-threshold
lexical search also needs all temporal candidates. Dense cases remain quadratic.
`--comparison-limit` defaults to 2,000,000 cross-account candidates per collector call
and raises an explicit error when exceeded. The same limit applies to new analyses,
legacy evidence, and every observed/shuffled reference run; it is not a combined total
across the report. Same-account pairs do not consume the budget. The fixed references
retain their labeled windows even when the export window is narrower, so a reference
may still require a larger explicit budget. Exported evidence can be large; start with narrow dates/gaps and a
positive lexical floor. The graph displays at most 150 pairs; counts, table and CSV
include all qualifying pairs. Table search does not alter the analysis or export.

## Optional local semantics

```bash
python -m pip install '.[semantic]'
python -m influence_observatory --demo --min-similarity 0 \
  --semantic-model /path/to/local/sentence-model --out outputs/semantic.html
```

Model weights are **not bundled** with the project. They are unnecessary for viewing
the shipped HTML or running exact/lexical analysis. Missing extras/models produce an
explicit message; the app never substitutes lexical scores and labels them semantic.

A Hub model ID requires an immutable 40-character revision. Downloads require the
explicit `--allow-model-download` flag; subsequent inference can use local cached files:

```bash
python -m influence_observatory --demo --semantic-model sentence-transformers/all-MiniLM-L6-v2 \
  --model-revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 \
  --allow-model-download --out outputs/semantic.html
```

This is the public model revision used for release validation. Local CPU inference uses
no paid service and disables remote model code. SQLite caching deduplicates text and
keys vectors by normalized text plus model-file/revision fingerprint and encoder-library
version. Set `--embedding-cache` to choose its location. Keep caches with the dataset's
privacy requirements. A corrupted cache raises an error rather than silently changing
models; remove/rebuild that cache if necessary.

The English sample model is not evidence of multilingual accuracy. Embeddings can
conflate topic, agreement and negation, and model token limits can truncate long posts.
Inspect model metadata, language coverage and representative failures before use.

## CSV contract

```csv
post_id,account_id,timestamp,text,url
p001,account_A,2026-01-12T09:00:00+07:00,The library timetable is available.,https://example.org/timetable
p002,account_B,2026-01-14T02:00:00Z,Readers can inspect the new library schedule.,
```

- UTF-8 (optional BOM); unique required headers in any order; normal quoted CSV fields.
- Nonempty IDs, at most 200 characters; explicit timezone offsets or `Z`; analysis uses UTC.
- One HTTP(S) URL per post, optionally blank; no embedded credentials. Text or URL is required.
- Identical duplicate IDs collapse; conflicting IDs and malformed rows fail with line numbers.
- Extra columns are ignored. Labels belong in a separate evaluation file.
- At most 10,000 CSV rows, 20,000 text characters and 4,000 URL characters per row.

Reports embed all supplied posts. Sharing an HTML/JSON file shares that data. The
exported app makes no automatic network requests; clicking a source URL opens it
explicitly in a new tab. The importer and script embedding treat supplied text as data.

## Notebook and validation

```bash
python -m pip install '.[notebook]'
jupyter lab notebooks/Build_Influence_Observatory_Step_by_Step.ipynb
```

Choose Restart Kernel and Run All. The notebook implements normalization, sparse
vectors, candidates, maximum matching, randomization, evaluation and caching in its
cells. It embeds the complete HTML/JavaScript template and builds its own offline v0.3
explorer. Outputs stay in `notebook_output/`. Optional semantics is off by default.

```bash
python -m unittest discover -s tests -v
python tools/reproduce_experiments.py
python tools/validate_notebook.py --write-outputs
# Jupyter execute_request/IOPub protocol, in fresh processes, without local sockets:
python tools/validate_notebook.py --write-outputs --kernel
# Optional external Jupyter IPC transport, when local sockets are permitted:
python tools/validate_notebook.py --kernel-transport
# Real model integration (semantic extra and local model needed):
python tools/validate_semantic.py --model /path/to/local/model
# Optional local browser automation:
python -m pip install playwright
python -m playwright install chromium
python tools/validate_explorer.py
```

The tests include independent exhaustive lexical oracles, exhaustive small bipartite
matching checks, inclusive boundaries, score floors, cache/fallbacks and Python/JavaScript
full-witness agreement. That parity check requires Node.js on `PATH`; it is a development
tool only. `tools/build_notebook.py` rebuilds cells from source definitions to prevent
implementation drift; revalidate afterward because it resets saved outputs.

Release validation details and environment limitations are recorded in
`docs/validation/VALIDATION_REPORT.md` and `benchmarks/`, including the distinction between Jupyter
kernel-protocol execution and external socket transport.

To build a source ZIP, run `python tools/package_release.py`. Its explicit
`RELEASE_FILES` list includes only approved project files; new source files must be
added there deliberately. Unlisted files, including caches, local model weights and
virtual environments, are excluded regardless of Git tracking or ignore settings.
Missing required files or symlinked source paths stop packaging. Manifest hashes
cover the LF-normalized UTF-8 bytes inside the archive. The command also works from
an extracted source ZIP without Git metadata. See `docs/validation/FIX_NOTES.md` for the two major
audit fixes and their validation results.

## Synthetic evaluation, not demonstrated real-world accuracy

Default seed 17, score ≥70, gap ≤14 days, ≥3 events; target: four generator-planted
recurring relationships, including legitimate volunteers:

| Method | True positives | False positives | Missed | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exact | 2 | 1 | 2 | 0.667 | 0.500 |
| Normalized | 2 | 1 | 2 | 0.667 | 0.500 |
| Jaccard | 3 | 2 | 1 | 0.600 | 0.750 |
| TF–IDF | 3 | 3 | 1 | 0.500 | 0.750 |
| Local MiniLM embeddings | 4 | 10 | 0 | 0.286 | 1.000 |

These are fixture checks, not a model ranking or a recommended operational threshold.
The semantic model retrieves paraphrases but adds topic-related false positives. The
release records 240 lightweight configurations across three seeds, separate semantic
results, false-positive identities, threshold/time sensitivity and wall-clock runtime.
The original 553-post benchmark and its 21 labeled pairs remain available unchanged.

The UI's fixed content reference shuffles authors within 28-day UTC blocks. The original
hour-shuffle API remains available. Both preserve block-level activity counts and the
timed content stream. Exchangeability can fail for topic specialization, language,
schedules and shared news. No p-value, intent probability or causal inference is claimed.

## Project map

| Path | Purpose |
| --- | --- |
| [`reports/`](reports/) | Seven self-contained HTML examples and the workspace guide |
| [`notebooks/`](notebooks/) | Five executable lessons, starting with [the step-by-step build](notebooks/Build_Influence_Observatory_Step_by_Step.ipynb) |
| [`docs/`](docs/) | Data guides, schemas, evaluation reports and [release instructions](docs/UPDATE_INSTRUCTIONS.md) |
| [`docs/validation/`](docs/validation/) | Historical validation reports and audit notes |
| [`data/`](data/) | Input examples, annotations, source records and recorded model responses |
| [`benchmarks/`](benchmarks/) | Saved measurements and validation results |
| [`tools/`](tools/), [`tests/`](tests/) | Build, evaluation and packaging scripts, plus regression tests |
| `outputs/`, `notebook_output/`, `dist/` | Local analysis results, notebook output and release ZIPs, all ignored by Git |

The four `*_PROTOCOL.md` files and [English evaluation](OPEN_EVALUATION.md) stay at the root to preserve the paths and links in the frozen studies.

### Python package and browser interface

| Path | Purpose |
| --- | --- |
| `influence_observatory/narrative.py`, `priority.py` | Source-grounded predictions, grouping, run identity and post ranking |
| `influence_observatory/narrative_desk.html`, `narrative_desk.js` | Narrative overview, comparison, reviewer decisions and restoration |
| `influence_observatory/core.py` | Preserved original importer and link-sharing APIs |
| `influence_observatory/content.py` | Content scores, temporal candidates and distinct events |
| `influence_observatory/semantic.py` | Optional local encoder and SQLite cache |
| `influence_observatory/experiments.py` | Synthetic evaluation and block randomization |
| `influence_observatory/report.py` | Export bounds, provenance and safe JSON embedding |
| `influence_observatory/explorer.html`, `relationships.js` | Offline interface and browser scorer |
| `influence_observatory/local_model.py`, `model_worker.py`, `model_grounding.py` | Optional local inference and evidence checks |

[Data card](docs/DATA_CARD.md) · [Roadmap](docs/ROADMAP.md) · [Implementation status](docs/IMPLEMENTATION_STATUS.md) · [Changelog](CHANGELOG.md)

Advanced narrative extraction, stance detection, worldview mapping, Bayesian coordination
inference, advanced causal inference and cross-platform collection are **not implemented
in v0.3**. See `docs/ROADMAP.md` for bounded next steps.

Methodological references: [QUT Coordination Network Toolkit](https://github.com/QUT-Digital-Observatory/coordination-network-toolkit),
[CooRTweet](https://github.com/nicolarighetti/CooRTweet),
[Pacheco et al.](https://arxiv.org/abs/2001.05658) and the
[Sentence Transformers API](https://www.sbert.net/docs/package_reference/sentence_transformer/model.html).
This teaching implementation does not claim to reproduce those research systems.
