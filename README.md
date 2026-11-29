# Influence Observatory

A notebook-first project for learning how to analyze coordinated sharing on social
media. Build a detector you can inspect, evaluate it on explicit examples, and turn
it into an interactive evidence explorer.

**Start with `Build_Influence_Observatory_Step_by_Step.ipynb`.** It contains the
actual implementations, explanations, small examples, exercises and captured
outputs. It also builds its own working HTML application. It runs independently
of the source package.

Open `Influence_Observatory.html` in a browser to explore the finished sample
application without installing anything. It is a self-contained, offline file.

## What version 0.1 does

- Loads a CSV and validates IDs, URLs and explicit timestamp offsets.
- Measures repeated co-sharing of links or exact normalized text.
- Retains source post IDs for every account-pair/object match.
- Shows an undirected network, pair list, source-post evidence and activity chart.
- Lets you adjust the time window, object threshold and sharing signal.
- Compares a fixed reference result with authors shuffled within UTC-hour buckets.
- Exports all pairs meeting the selected settings to CSV.
- Includes a reproducible fictional dataset and separate evaluation labels.

The demo deliberately includes legitimate volunteer coordination and an ordinary
one-off announcement. Scores describe observed sharing, not deception, sponsorship,
affiliation, factual accuracy or causal influence. There is no trained LLM,
embedding model, live social-media connector or campaign attribution module in v0.1.

## Run the notebook

Python 3.10 or newer. The analysis has **no third-party runtime dependencies**.
Jupyter is needed only for the notebook interface:

```bash
python -m pip install jupyterlab
jupyter lab Build_Influence_Observatory_Step_by_Step.ipynb
```

Choose **Restart Kernel and Run All**, then work through the explanations. All
generated notebook files stay in `notebook_output/`. The notebook does not require
an API key or internet access after Jupyter is installed. Rich outputs use IPython;
the computational functions themselves use the standard library.

## Build an explorer from Python

From this extracted project folder, no package installation is required:

```bash
python -m influence_observatory --demo --out outputs/report.html
```

Then open `outputs/report.html`. The same command saves an analysis JSON and the
demo CSV/labels alongside it. For your own data:

```bash
python -m influence_observatory --csv my_posts.csv --out outputs/my_report.html
```

Optional arguments: `--title "Study name"`, `--permutations 31`, and `--seed 17`
(the last controls only generated demo data). Reports embed the supplied posts, so
sharing the HTML also shares its embedded dataset. No data is uploaded by the app.

## CSV contract

Required headers, in any order:

```csv
post_id,account_id,timestamp,text,url
p001,account_A,2026-01-12T09:00:00+07:00,The library timetable is available.,https://example.org/timetable
p002,account_B,2026-01-12T02:00:25Z,Sharing the new timetable.,https://example.org/timetable?utm_source=example
```

- UTF-8 or UTF-8 with a byte-order mark; normal quoted CSV fields are supported.
- IDs must be nonempty and at most 200 characters.
- Timestamps must include `Z` or an explicit offset; analysis uses UTC.
- `url` can be empty. A post must contain text, a URL, or both.
- URL values must be absolute HTTP(S) links without embedded credentials.
- One URL per row. Do not fabricate extra post IDs to split a multi-link post;
  extend the schema and scorer together if multiple URLs are needed.
- Identical duplicate IDs collapse; conflicting duplicates fail with a line number.
- Extra columns are ignored; malformed rows fail explicitly.
- The teaching importer accepts at most 10,000 rows and caps dense comparisons.
  This is not a streaming or large-scale production system.

Text matching is exact after Unicode/case/whitespace normalization and excludes
texts shorter than 20 characters or three whitespace-separated words. It is not
semantic similarity or a universal multilingual tokenizer.

## Learning sequence

1. Define observations and normalize timestamps/content.
2. Generate and inspect fictional data; round-trip it through CSV.
3. Build a sliding-window evidence collector.
4. Count distinct shared objects and construct graph components.
5. Inspect the actual posts behind a selected pair.
6. Evaluate against separate generator labels and vary the thresholds.
7. Build and examine an author-label randomization comparison.
8. Compare link and exact-text signals; repeat with fresh generator seeds.
9. Import your own data, export an application contract, and build an HTML explorer.

## Measurement and evaluation

At 60 seconds and a minimum of three distinct links, the default synthetic dataset
contains 553 posts from 44 accounts. The detector finds the 21 labeled synchronized
pairs, including six pairs within the legitimate volunteer group. This is a check
against a deliberately easy generator, not a real-world accuracy estimate.

The shuffle preserves each author's hourly posting count and the global timed
content stream. It breaks account-to-content assignments within each hour. This
comparison has an exchangeability assumption; topic specialization, languages,
syndication and ordinary organized activity can violate it. No p-value, intent
probability or multiple-testing-adjusted significance is claimed.

The full explorer precomputes closest witnesses up to 300 seconds. Changing a
control filters these exact witnesses, so it agrees with rerunning the Python
scorer at a smaller window. The randomization chart is clearly labeled as a fixed
60-second / three-link reference and does not update with controls. If there are
over 150 qualifying pairs, the graph shows the top 150; the table and export retain
all selected pairs. Pair-list search does not change the analysis or export.

## Tests and reproducibility

```bash
python -m unittest discover -s tests -v
python tools/validate_notebook.py --write-outputs
```

The notebook validator executes every cell in fresh IPython processes, both in
the project and in an empty working directory. This checks standalone execution
and output capture, not a Jupyter server or kernel connection. If `nbformat` is
installed, it also validates the notebook schema. Results are in `benchmarks/`.

`tools/validate_explorer.py` additionally exercises the finished interface with
Playwright and Chromium, including Python/JavaScript scorer agreement, source
evidence, CSV downloads, empty states, mobile layout and inert imported text. It
requires Playwright and its browser, which are development tools only.

`tools/build_notebook.py` reconstructs the lesson with functions extracted from
the package source. It resets saved outputs; rerun the validator afterward.

## Files

| Path | Purpose |
| --- | --- |
| `Build_Influence_Observatory_Step_by_Step.ipynb` | Standalone guided lesson |
| `Influence_Observatory.html` | Ready-to-open interactive sample |
| `influence_observatory/core.py` | Data validation, evidence collection, scoring, experiments |
| `influence_observatory/demo.py` | Fictional data and separate generator labels |
| `influence_observatory/report.py` | Exported report data contract and safe JSON embedding |
| `influence_observatory/explorer.html` | Full explorer's HTML/CSS/JavaScript template |
| `data/demo_posts.csv`, `data/demo_truth.json` | Reproducible inputs and evaluation labels |
| `tests/` | Boundary, input, counterexample and export checks |
| `benchmarks/` | Recorded validation and default results |
| `DATA_CARD.md` | Dataset construction and interpretation |
| `ROADMAP.md` | Bounded next steps toward real-data NLP research |

## References

- [QUT Coordination Network Toolkit](https://github.com/QUT-Digital-Observatory/coordination-network-toolkit)
- [CooRTweet](https://github.com/nicolarighetti/CooRTweet)
- [Pacheco et al., Uncovering Coordinated Networks on Social Media](https://arxiv.org/abs/2001.05658)

These are methodological references. This small teaching implementation is
original and does not claim to reproduce their full methods. Reviewed 2026-11-27.
