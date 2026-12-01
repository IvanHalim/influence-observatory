# Influence Observatory v0.3

An offline, notebook-first lab for **content similarity and temporal relationships**
between social-media accounts. Discover patterns, inspect source posts, and communicate
uncertainty without prematurely attributing malicious intent.

Open **`Influence_Observatory.html`** for the ready-to-use sample. It includes locally
precomputed sentence embeddings; viewing it needs no Python, internet connection, API
key or model download. Start with **`Build_Influence_Observatory_Step_by_Step.ipynb`**
for the educational implementation: 52 executable cells and 35 explanation cells,
including the original baseline and the new algorithms. It runs without the package.

## What v0.3 includes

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

Python **3.10+**; core analysis has **zero third-party runtime dependencies**.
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
`--comparison-limit` defaults to 2,000,000 candidates per method and raises an explicit
error when exceeded. Exported evidence can be large; start with narrow dates/gaps and a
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
jupyter lab Build_Influence_Observatory_Step_by_Step.ipynb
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
`VALIDATION_REPORT.md` and `benchmarks/`, including the distinction between Jupyter
kernel-protocol execution and external socket transport.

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
| `influence_observatory/core.py` | Preserved original importer and link-sharing APIs |
| `influence_observatory/content.py` | Content scores, temporal candidates and distinct events |
| `influence_observatory/semantic.py` | Optional local encoder and SQLite cache |
| `influence_observatory/experiments.py` | Synthetic evaluation and block randomization |
| `influence_observatory/report.py` | Export bounds, provenance and safe JSON embedding |
| `influence_observatory/explorer.html`, `relationships.js` | Offline interface and browser scorer |
| `data/` | Both fictional datasets and their separate labels |
| `tools/`, `tests/`, `benchmarks/` | Reproduction scripts, checks and measured results |
| `DATA_CARD.md`, `ROADMAP.md`, `CHANGELOG.md` | Dataset assumptions and release scope |
| `IMPLEMENTATION_STATUS.md` | Recovery state, decisions and remaining work |

Advanced narrative extraction, stance detection, worldview mapping, Bayesian coordination
inference, advanced causal inference and cross-platform collection are **not implemented
in v0.3**. See `ROADMAP.md` for bounded next steps.

Methodological references: [QUT Coordination Network Toolkit](https://github.com/QUT-Digital-Observatory/coordination-network-toolkit),
[CooRTweet](https://github.com/nicolarighetti/CooRTweet),
[Pacheco et al.](https://arxiv.org/abs/2001.05658) and the
[Sentence Transformers API](https://www.sbert.net/docs/package_reference/sentence_transformer/model.html).
This teaching implementation does not claim to reproduce those research systems.
