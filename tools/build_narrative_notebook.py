"""Generate the v0.5 notebook source. Run validate_narrative_notebook.py to save real outputs."""
import json
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]
cells = []


def add(kind, content):
    cell = {"cell_type": kind, "id": f"narrative-{len(cells):02d}", "metadata": {},
            "source": dedent(content).strip().splitlines(keepends=True)}
    if kind == "code":
        cell.update(execution_count=None, outputs=[])
    cells.append(cell)


def md(content):
    add("markdown", content)


def code(content):
    add("code", content)


md("""
# Narrative intelligence and human review

**Who said what about the proposed park closure?** Two residents can use almost identical words while disagreeing about the policy. A bulletin can report both positions. This lesson traces those differences from an imported passage to its prediction, group and review record.

Run the cells in order from the extracted project in a Python 3.10+ Jupyter kernel. All inputs are local. The new baseline uses explicit English metadata and five civic proposal targets. The park posts are fictional. The external target judgments and unlabeled real-data case appear later. Outputs go to `notebook_output/narrative/`.
""")
md("""
## 1. Import the fictional meeting notices and comments

Each source has an original identifier, optional relationship metadata, language, and raw text. Importing the fixture preserves the raw object alongside a normalized UTC time. Repeated posting by different accounts produces distinct records. Contradictory raw versions of one ID enter the importer's conflict ledger. A missing timestamp can leave content available to read while excluding it from a dated series.
""")
code("""
from pathlib import Path
from collections import Counter
import json
import sys

root = Path.cwd()
if root.name == "notebooks":
    root = root.parent
if not (root / "data/park_policy.jsonl").is_file():
    raise RuntimeError("Start the kernel in the repository root or its notebooks folder.")
sys.path.insert(0, str(root))
from influence_observatory.ingest import import_dataset, save_import
from influence_observatory.narrative import analyze_narratives
from influence_observatory.priority import build_queue
from influence_observatory.report import build_import_payload, save_report
from tools.evaluate_narratives import queue_task, target_probe, real_case, frame_examples

out = root / "notebook_output/narrative"
out.mkdir(parents=True, exist_ok=True)
fixture = import_dataset([root / "data/park_policy.jsonl"], namespace="park",
                         source_card=json.loads((root / "data/park_policy_source.json").read_text(encoding="utf-8")))
print(fixture.manifest["counts"])
print("Source row:", fixture.records[1]["origins"])
print(fixture.records[1]["raw"]["text"])
""")
md("""
## 2. Build a reproducible analysis snapshot

The integrated report resolves supplied or unambiguous same-import context. It analyzes each original passage, then groups compatible claim occurrences over the selected corpus. The extractor splits quoted and reporting text, matches a bounded target catalogue and applies explicit position patterns within clauses. Unrecognized targets and ambiguous scope can produce an abstention. The rules and their revision travel with the predictions. Numeric review components later in the lesson describe review order.

The report also contains the project's existing normalized-text relationship evidence. Its scores use their original inputs and definitions. Compare the analysis run ID and the import fingerprint below. A different codebook, backend revision, analysis scope or evidence-bearing context needs a new analysis identity.
""")
code("""
cache = {}
payload = build_import_payload(fixture, "Fictional park policy workshop", run_references=False,
                               methods=["normalized"], narrative_cache=cache)
run = payload["narrative"]
records = {r["post_id"].split(":")[-1]: r for r in run["records"]}
print("Backend", run["backend"])
print("Targets", [v["target"] for v in run["target_catalog"].values()])
print("Run", run["run_id"], "dataset", run["dataset_fingerprint"])
for pid, r in records.items():
    print(pid, r["post_type"], r["analysis_status"], r["topics"])
""")
md("""
## 3. Attribute a position to a speaker and target

A *topic* can contain opposed accounts. A *claim* is a proposition in a passage. Retain attribution, modality, negation and limiting conditions. A *stance* records an explicit speaker's position toward a proposal or other named target. Reporting a person's advocacy leaves the author free to disagree, express no position, or make a separate claim.

Inspect a quotation and the surrounding response, followed by a report of two speakers. A correctly located passage still needs a reader to assess the interpretation. Preserve a reviewer's disagreement as an additional record.
""")
code("""
for pid in ("p02", "p03", "p08", "p10"):
    print("\\n" + pid, records[pid]["text"])
    for a in records[pid]["stances"]:
        e = a["evidence"]
        print(" ", a["speaker"], "→", a["target"], "→", a["label"],
              f'[{e["start"]},{e["end"]})', repr(e["text"]))
""")
md("""
Offsets count Unicode code points from zero and stop before the end index. Locate evidence in its named field. The curly quotes in p02 are part of the source, and other posts may contain emoji or combining marks. UTF-16 code units in JavaScript and UTF-8 bytes index these strings differently. Check the entire span collection and compare the units on an illustrative string.
""")
code("""
span_count = 0
for record in records.values():
    for layer in ("stances", "claims", "frames"):
        for a in record[layer]:
            e = a["evidence"]
            source = record["text"] if e["field"] == "text" else record["context"][e["field"]]
            assert source[e["start"]:e["end"]] == e["text"]
            span_count += 1
example = "🌳 Cafe\\u0301"
print(span_count, "evidence locations reconstructed")
print("Code points, UTF-16 units, UTF-8 bytes:", len(example),
      len(example.encode("utf-16-le")) // 2, len(example.encode("utf-8")))
""")
md("""
## 4. Distinguish a shared topic, a recurring proposition and a candidate narrative

Lexical similarity measures shared surface forms. Embedding similarity represents proximity within a learned vector space. Both can retrieve related material, including direct contradictions. Claim equivalence requires compatible targets, speaker roles, polarity, scope and qualifications.

Here a hash index collects whole propositions with matching normalized text and attribution. A narrow action/purpose grammar also recognizes first-person endorsements of a registered proposal followed by a short explicit goal. It groups a small set of verbs, such as “protect” and “safeguard”, and requires the same goal object, subject and speaker role. The park example preserves “wildlife habitat”. A qualifying condition can change the proposition and prevent a match. At least two posts and two wordings in that grammar are required for the richer candidate narrative. Repeated identical claims may form a claim group. An unrecognized paraphrase may be missed. The label comes from a representative source. Other propositions can remain unassigned.
""")
code("""
for group in run["groups"]:
    print(group["kind"], repr(group["label"]))
    print("  Records/accounts:", group["post_count"], group["account_count"])
    print("  First observed in this dataset:", group["first_observed"])
    print("  Last observed:", group["last_observed"], "undated:", group["undated_post_count"])
    print("  Dated counts:", group["timeline"], "members:", group["post_ids"])
print("Ungrouped:", [pid for pid, r in records.items() if not r["group_ids"]])
""")
md("""
## 5. Compare frame functions on the same issue

A *frame* describes an emphasis in the passage. The codebook distinguishes defining a problem, naming a cause, expressing a value judgment, and advocating a response. Frames can overlap. The baseline requires explicit wording and a recognized target. Many posts omit several functions.

In the park fixture an advocate presents closure as a remedy while a budget post emphasizes cost. Read the text before deciding whether to accept either annotation. Try the separate short examples of each function, including a quoted proposal explained by its speaker.
""")
code("""
for pid in ("p01", "p04"):
    r = records[pid]
    print(pid, r["topics"], r["text"])
    for a in r["frames"]:
        print(" ", a["speaker"], a["label"], repr(a["evidence"]["text"]))
print("Controlled codebook examples:")
for example in frame_examples():
    print(example["id"], example["observed"], "missing", example["missing"], "extra", example["extra"])
""")
md("""
## 6. Inspect deliberate uncertainty

An undecided speaker can explicitly say so. Silence about a proposed action, a passing mention of factual costs, and a share with no commentary need different treatment. Possible sarcasm can justify asking for context. An unsupported source language is recorded separately. Apply a counterfactual metadata change to see why identical text alone would be a bad cache key.
""")
code("""
for pid in ("p04", "p05", "p07", "p09"):
    r = records[pid]
    print(pid, r["analysis_status"], [s["label"] for s in r["stances"]], r["abstention_reason"] or "")
one = dict(fixture.records[0])
trial_cache = {}
for language in ("en", "en", "und"):
    item = dict(one, language=language)
    trial = analyze_narratives([item], "notebook-metadata-experiment", cache=trial_cache)
    print(language, trial["records"][0]["analysis_status"], trial["cache_stats"], trial["run_id"][:22])
""")
md("""
## 7. Reconstruct a priority score

The review unit is a post. The default score is the weighted mean of three components in [0,1]. Ambiguity comes from an unclear interpretation or unresolved context. Attribution marks multiple or uncertain voices and special post types. Coverage uses the largest inverse square root of the number of distinct wording families with a given predicted annotation. Repeating similar material does not increase its priority in proportion to volume.

The two high-level passes first sort family members by score, then interleave by within-family depth, breaking score ties by stable post ID. One substitution in a 6–48-token passage can share a family only when the predicted stance readings agree. The family governs scheduling; each post keeps separate evidence and review history. Scope is fixed at analysis time. Browser filters project its order and status changes determine what remains in the unreviewed view.
""")
code("""
queue = run["queue"]
ranked = queue["orders"]["priority"]
components = {i["post_id"]: i for i in queue["items"]}
item = components[ranked[0]]
weights = queue["weights"]
numerator = sum(weights[k] * item["components"][k] for k in weights)
worked = numerator / sum(weights.values())
print(queue["definitions"])
print(item["post_id"], item["components"], weights, "→", worked)
print(item["explanation"])
assert abs(item["score"] - worked) < 1e-12
print("First six IDs:", ranked[:6])
""")
md("""
## 8. Evaluate review order at a fixed budget

Set the simulated task *before inspecting outputs*. The fictional source design defines nine scenario families, six of which need special context handling. Some early posts are deliberately verbatim repeats. Count distinct scenarios and context-sensitive items inspected in the first three or six slots. Compare the same dataset using chronology, coverage, seeded random order and the legacy normalized-group order. Double only the ambiguity weight. These counts concern this constructed workload. There are no measured reviewer hours, adjudicated findings or prevalence estimates.
""")
code("""
utility = queue_task(run)
for ordering, budgets in utility["at_budget"].items():
    print(ordering, [(int(k), b["scenario_families"], b["context_sensitive"]) for k,b in budgets.items()])
print("Columns in each tuple: budget, distinct fixture scenarios, context-sensitive posts")
print("Top-six sensitivity:", utility["at_budget"]["priority_ambiguity4"]["6"]["posts"])
""")
md("""
## 9. Test transfer using independently annotated text

The IBM Claim Stance dataset includes corrected Wikipedia claims on topic-held-out motions. The release uses every test row for endangered species protection and wind power. Its target spans are independently annotated. Measure the fraction of usable gold mentions recovered by a predicted target string, ignoring case and repeated whitespace. A canonical label can still miss a semantically close surface form. The gold motion and target never enter the input. Pro/Con labels relate a claim to a debate motion and cannot substitute for the six speaker-specific stance labels in this codebook.

The sample has no compatible gold for frame functions, source speaker attributions, recurring narratives or review usefulness. The separate blind packet and codebook support future two-reader evaluation with disagreements preserved. Split future data by event, thread, author and time, keeping near-duplicates together to avoid flattering results from repeated material. [External data and license](../data/target_probe/SOURCE.md)
""")
code("""
external = target_probe()
print("External counts:", external["summary"])
print("Exact recovery:", external["exact_recovery"], "coverage:", external["emission_coverage"])
print("Correct among retained:", external["accuracy_among_emitted"])
for topic, counts in external["by_topic"].items():
    print(topic, counts)
""")
md("""
## 10. Inspect a real import without gold labels

The preserved Honduras prefixes contain 2,000 rows and multiple languages. Their upstream account groupings do not label particular positions, frames or coordination. Inspect the import counts, conflicts and analysis statuses. Unknown language remains unknown. The selection covers only prefixes of two source files. Even the first observed timestamp can move if the dataset changes. [Attribution and sampling](../docs/REAL_WORLD_DATA.md)
""")
code("""
case = real_case()
print("Source rows:", case["source_counts"]["scanned_rows"], "retained:", case["source_counts"]["retained_records"])
print("Reported languages:", case["source_languages"])
print("Analysis statuses:", case["status_counts"], "groups:", case["group_count"])
""")
md("""
## 11. Compare performance costs

The bundled benchmark runs 32, 128 and 512 synthetic records from a small repeated vocabulary. It times analysis and ranking together and measures incremental Python allocations using tracemalloc. It excludes process startup, disk import, browser rendering, and previously allocated cache contents. The warm call validates cached evidence, reconstructs groups and ranks the corpus again. Compare runs only under comparable hardware and input distributions. Stop or narrow the scope on an explicit limit error. The measured sizes do not establish a maximum safe browser size.
""")
code("""
benchmark = json.loads((root / "benchmarks/narrative_evaluation.json").read_text(encoding="utf-8"))
print(benchmark["environment"], "(saved benchmark measurements)")
for b in benchmark["synthetic_cost"]:
    print(b["records"], "cold/warm seconds:", b["cold"]["seconds"], b["warm"]["seconds"],
          "warm cache hits:", b["warm"]["cache"]["hits"], "cold peak bytes:", b["cold"]["peak_traced_bytes"])
""")
md("""
## 12. Save an offline report, evidence and a portable review example

Save the import with raw IDs, locations and file hashes. The full report JSON holds every selected prediction and its queue configuration. In the HTML, open **Review queue**, inspect the original text, and use **Compare framing** to read two source passages. Acceptance, rejection and correction events preserve the original predictions. The group counts summarize that prediction snapshot. Browser storage keeps progress locally, and the review export can move it between compatible copies.

This final example creates a clearly labeled *demonstration* workflow event deferring the sarcastic post for context. It contains no human gold label. Load the example via the report’s review-history import, or make and export your own decisions. A mismatched dataset, schema or analysis run requires a new review. Divergent histories on the same item need reconciliation.
""")
code("""
save_import(fixture, out / "source")
save_report(payload, out / "park.html")
def dump(name, value):
    (out / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8")
dump("park.json", payload)
portable = {"format":"influence-observatory/narrative-review/1", "analysis_schema":run["schema_version"],
            "run_id":run["run_id"], "dataset_fingerprint":run["dataset_fingerprint"],
            "aggregate_basis":"original predictions", "events":[{
                "id":"lesson-defer-p05", "at":"2026-04-06T10:00:00Z", "reviewer":"fictional notebook example",
                "kind":"workflow", "owner":records["p05"]["post_id"], "item":"", "action":"save",
                "value":{"status":"deferred", "bookmarked":True, "note":"The intended tone needs more context."}}]}
dump("lesson-review.json", portable)
loaded = json.loads((out / "park.json").read_text(encoding="utf-8"))
saved_review = json.loads((out / "lesson-review.json").read_text(encoding="utf-8"))
assert saved_review["run_id"] == loaded["narrative"]["run_id"]
print("Offline report, source import, full predictions and demonstration review:", sorted(p.name for p in out.iterdir()))
""")
md("""
The experiment recovers intended positions in tightly constrained fictional language. The external target probe tests its ability to carry that vocabulary beyond the demonstration. When the report has no target, examine the raw source and codebook, preserve uncertainty, and evaluate a revised extractor on a fresh held-out sample. [Evaluation protocol and limitations](../docs/NARRATIVE_EVALUATION.md) · [Annotation guide](../docs/NARRATIVE_CODEBOOK.md)
""")

notebook = {"nbformat": 4, "nbformat_minor": 5, "cells": cells,
            "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                         "language_info": {"name": "python"}}}
if __name__ == "__main__":
    path = ROOT / "notebooks/Narrative_Intelligence_and_Review.ipynb"
    path.write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(path.name)
