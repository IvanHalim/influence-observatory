# Influence Observatory · v0.7.1

Open a CSV of posts on your computer. See when people posted, which messages repeated and which links they shared. Select a finding to read the original posts, then save an interactive report that works offline.

## Quick start

Install once from the extracted project folder. On macOS or Linux with Python 3.12, open a terminal in that folder and run the commands below. See [Windows setup](docs/SETUP.md#windows) for PowerShell.

```sh
python3.12 -m venv .venv-overview
source .venv-overview/bin/activate
python -m pip install .
```

With the environment active, replace the filename with the path to your CSV.

```sh
influence-observatory analyze "my_posts.csv"
```

Your browser opens a local page. Recognized columns work automatically. To choose or drop a file instead, run `influence-observatory analyze` and select a CSV or **Try an example**. The example uses fictional posts from Riverside market.

![Riverside market overview showing 49 posts, a daily activity chart and three findings with links to the posts](docs/images/overview-desktop.png)

[View the phone layout](docs/images/overview-mobile.png)

- **Read the evidence.** Select a bar or finding. Similar wording alone cannot establish agreement, coordination or intent.
- **Save report** downloads one HTML file with the overview, source evidence and advanced workspace. Find it in your browser's downloads. Keep it private. It includes source data.
- **Stop** with **Ctrl+C** in the terminal after saving. If the browser does not open, use the printed address. Add `--no-open` to open that address yourself. In a new terminal, reactivate the environment before running the command.

## Import posts

A UTF-8 CSV with a single `text` column is enough to check repeated wording. Add account IDs for attribution and publication times with offsets for the activity chart. You can save this fictional example as `posts.csv`.

```csv
post_id,account_id,timestamp,language,text
p1,river,2026-05-01T09:00:00+07:00,en,I support the park closure.
p2,hill,2026-05-01T02:05:00Z,en,I oppose the park closure.
```

Use **More options** to inspect the preview, correct a column or set a known time zone. Missing accounts and times stay unknown. The original file stays unchanged. See [supported columns, limits and corrections](docs/QUICK_INPUTS.md).

**Quick overview checks the first 500 data rows** or the whole file if smaller. It looks for matching wording and shared links. It can miss paraphrases and anything outside that selection. A file sorted by date can leave out entire weeks.

<a id="local-model-setup"></a>
<a id="project-map"></a>
<a id="choose-a-narrative-profile"></a>
## Go further

**Open advanced workspace** keeps your file, columns and current scope. Inspect account histories, communities and narrative readings there. In a live session, **Run deeper analysis** can compare all rows with additional methods, subject to the 10,000-row limit and comparison budgets. Save the current report and export review histories separately before switching runs.

- [Local sessions, downloads and privacy](docs/LOCAL_SESSION.md) · [Speed and missed matches](docs/QUICK_MEASUREMENTS.md)
- [Advanced CSV and JSONL workflows](docs/WORKFLOWS.md) · [Narrative profiles](docs/WORKFLOWS.md#choose-a-narrative-profile) · [Optional model setup](docs/SETUP.md#local-model-setup)
- [Social Confluence imports](docs/DATASET_CONTRACT.md) · [Community walkthrough](docs/COMMUNITY_WALKTHROUGH.md) · [Offline workspace guide](reports/Workspace_Guide.html)
- [Lessons and historical studies](docs/README.md) · [Release checks](docs/validation/V071_VALIDATION_REPORT.md) · [Contributing](CONTRIBUTING.md)
