"""Generate the account workshop notebook; execute it with validate_account_notebook.py."""
from pathlib import Path
import json
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]
cells = []


def cell(kind, content):
    item = {"id": f"account-{len(cells):02d}", "cell_type": kind, "metadata": {},
            "source": dedent(content).strip().splitlines(keepends=True)}
    if kind == "code":
        item.update(execution_count=None, outputs=[])
    cells.append(item)


def md(content):
    cell("markdown", content)


def code(content):
    cell("code", content)


md("""
# Account histories, relationships and contextual review

Two accounts can publish the same number of supporting and opposing statements about a park closure while their histories tell different chronological stories. Two other accounts can share a series of bulletins two minutes apart without ever following one another. We will follow those source passages, publications and observations through the same offline analysis that powers the account workspace.

Start a Python 3.10+ Jupyter kernel in the extracted repository. Put Node.js on PATH for the analytical cells. The browser needs neither Python nor Node to view the saved report. The supplied civic accounts and events are fictional. All computations use local files. The real-data exercise uses a separately attributed convenience slice.
""")
md("""
## 1 · Import an archive with optional observations

Import posts through the established ingestion layer; it preserves raw values and source locations, deduplicates identical source rows, and quarantines conflicting IDs. A namespace and a source account ID jointly identify an account. Display names may coincide. The separate observation file records performed actions, received metrics, account measurements, directed follows, and list declarations. A post-only report omits that file. Study expectations are stored outside the analysis inputs.
""")
code("""
from pathlib import Path
import json
import sys
root = Path.cwd()
if root.name == "notebooks":
    root = root.parent
if not (root / "data/account_demo/posts.jsonl").is_file():
    raise RuntimeError("Run the kernel from the project root or its notebooks folder.")
sys.path.insert(0, str(root))
from tools.evaluate_accounts import demo_payload, node_request, real_bundle, PERIOD, inputs
from influence_observatory.report import save_report
from collections import Counter
payload = demo_payload()
bundle = payload["accounts"]
print("Source records:", len(bundle["records"]))
print("Optional observations by kind:", Counter(x["kind"] for x in bundle["observations"]))
print("Analysis revision:", bundle["algorithm_revision"])
print("Narrative provenance:", bundle["narrative"])
""")
md("""
## 2 · Select a time window and inspect available evidence

Use an inclusive calendar-day window in UTC. A May 8 end date includes the entire day down to supported timestamp precision. Distinguish a missing timestamp, an account with no observations in June, and a follow endpoint that has no authored post. Missing collection intervals leave activity unknown. Account creation and first *observed* publication have different meanings. A parent quoted outside the period can supply labeled context without becoming a new in-period publication.
""")
code("""
print(json.dumps(node_request(bundle, "history"), indent=2))
parent = next(r for r in bundle["records"] if r["source_post_id"] == "OLD")
reply = next(r for r in bundle["records"] if r["source_post_id"] == "F05")
print("Reply:", reply["timestamp"], reply["text"], "→", reply["metadata"]["reply_to"])
print("Context only:", parent["timestamp"], parent["text"])
""")
md("""
## 3 · Read distributions alongside sequences

A distribution counts positions by target, speaker and label. A sequence preserves event order. Compare two eight-post histories under the same UTC period, codebook, target catalogue and population. Compute adjacent changes on the ordered *attributable* support/opposition observations. Keep mixed or unclear readings separate in a general analysis. A change in observed wording alone cannot establish why it happened.

The period split below is predetermined. Account A moves from four supporting statements to four opposing statements. Account B alternates. Their whole-period histograms alone cannot distinguish the two.
""")
code("""
for account in ("A","B"):
    profile = node_request(bundle,"profile",account=account)
    seq = [(s["timestamp"][:10], s["label"], s["post_id"]) for s in profile["sequence"]]
    print(account, Counter(s[1] for s in seq), profile["transitions"])
    print("  first four / last four:", [s[1] for s in seq[:4]], [s[1] for s in seq[4:]])
    print("  evidence IDs:", [s[2] for s in seq])
""")
md("""
## 4 · Compare snapshots of the same account

The next account publishes on two topics during different periods. The values below are estimated on the selected records, with the source post identifiers carried alongside each distribution. A post can contribute to more than one annotation in a multilabel view. An unrecognized topic can leave a nonempty account with an empty content vector. Unequal account activity changes the amount of supporting evidence.

A deterministic summary reports quantities derived from original text, events and structured annotations. The summary wording is a presentation artifact. Editing its prose supplies no new input to the behavioral features.
""")
code("""
for left,right in [("2026-05-01","2026-05-04"),("2026-05-05","2026-05-08")]:
    s = node_request(bundle,"profile",account="S",period={"start":left,"end":right})
    print(left,right,s["summary"])
    for feature in ("topics","sources"):
        print(" ", feature, s[feature])
""")
md("""
## 5 · Separate publication, actions and measurements

A repost is an action from an actor to an object. A repost publication and an optional interaction with a matching source-post identifier can represent one action. A liked-item list can establish that a like was observed by collection time without supplying its event time. Do not place an undated like at the observation instant. A repost, like or quoted view alone cannot establish the actor's own position.

For received engagement, select the most recent compatible measurement for each post, metric and definition as of the cutoff. A01 has dated cumulative likes of 10, then 15, then 12. The later value gives a measured net change of five and then minus three. Observed incoming actor rows can overlap either measurement. Use counts of measured posts and measurement times when interpreting comparisons. Followers are dated measurements; exposure and audience reach remain unknown.
""")
code("""
for day in ("2026-05-02","2026-05-06","2026-05-09"):
    engagement = node_request(bundle,"engagement",account="A",period={**PERIOD,"as_of":day})
    print(day, engagement["received"]["metrics"])
p = node_request(bundle,"engagement",account="Q")
print("Q's performed actions, known and unknown times:", p["performed"]["known_time_count"],p["performed"]["unknown_time_count"])
f = node_request(bundle,"engagement",account="F")
print("F's performed actions:", f["performed"]["actions"])
""")
md("""
## 6 · Build separate content, sharing and timing views

A direct similarity edge is a computed relation. Membership in a connected component can also arise through an indirect path; the algorithm need not consider every pair of component members similar. Examine the complete configuration and contributing evidence, including where minimum support leaves an account unassigned. Candidate generation for these three projections uses eligible observed behavior without consulting follows.

The content representation combines source word types tagged by language, registered topics weighted 4×, and recurring claim groups weighted 2×. Distinct sharing objects or domains provide a separate set representation. For eligible accounts in this period, a feature appearing in d of N accounts receives weight 1 + log((N+1)/(d+1)), multiplied by its feature type weight. Weighted Jaccard divides the weight in the intersection by the weight in the union. Repeated notices provide witnesses while each distinct feature contributes once to the set score. For timing, the engine finds the closest pair per shared object inside the selected window, then divides the number of qualifying objects by the smaller account object-set size. The minimum-event requirement acts separately from that fraction. Incoming and outgoing follow sets use plain Jaccard on compatible same-snapshot declarations.

Accounts A and B discuss the same target with different sequences. P and Q publish links to the same three bulletins exactly 120 seconds apart. L shares those objects many hours later. D uses the same domain for different articles. A similar schedule for H and I supplies no matching object, and one widely shared timetable gives only one distinct event. Compare an object overlap edge to a broad-domain edge and inspect the actual witnesses.
""")
code("""
key = lambda account: json.dumps(["civic",account],separators=(",",":"))
def edge(layer, a, b):
    return next((e for e in layer["edges"] if
                 (e["source"] == key(a) and e["target"] == key(b)) or
                 (not e["directed"] and e["source"] == key(b) and e["target"] == key(a))), None)
def compute(layer, **config):
    return node_request(bundle,"layer",config={"layer":layer,"threshold":0.2,"min_support":1,**config})
for layer,cfg,pair in [("content",{},("A","B")),("sharing",{"relation":"object"},("P","Q")),
                       ("sharing",{"relation":"domain"},("P","D")),("timing",{"min_events":2,"window_seconds":120},("P","Q"))]:
    graph = compute(layer,**cfg)
    witness = edge(graph,*pair)
    print(layer,cfg,graph["status"],len(graph["edges"]),"edges;",len(graph["groups"]),"components")
    print("  Pair:",pair,"score:",witness["score"] if witness else None)
    if layer == "timing" and witness:
        print("  Supporting observations:", witness["evidence"])
""")
md("""
## 7 · Select a dated follow snapshot and its projection

A direct A→X edge records that A followed X in the imported snapshot. It says nothing about when the follow began. Shared following compares outgoing neighbor sets. Shared followers compares incoming sets. For complete compatible lists, Jaccard equals the size of the intersection divided by the size of the union. Empty or unavailable observations do not support perfect similarity. A shared high-popularity neighbor can create many descriptive pairwise overlaps.

The May 8 lists for A and B have outgoing sets {X,Y} and {Y,Z}. Their score is 1/3. Their incoming sets are {M,N} and {M,N,V}, giving 2/3. These calculations do not require A to follow B. U and V illustrate a separately observed reciprocal pair. Inspect direct and derived evidence and the selected date in each export.
""")
code("""
snapshot = json.dumps(["civic","may08"],separators=(",",":"))
for projection, names in [("direct",("A","X")),("shared_following",("A","B")),("shared_followers",("A","B"))]:
    graph = compute(projection,snapshot=snapshot)
    e = edge(graph,*names)
    print(projection,graph["config"],"pair",names,"→",e["score"] if e else None)
    if e: print("  Evidence:", e["evidence"])
""")
md("""
## 8 · Challenge a partition

Hold the behavioral population and period fixed. Withhold all follows, then add follow-only endpoints and compare the entire behavioral edge evidence and grouping sets. The study also drops a whole paired bulletin event, changes the minimum similarity threshold, and moves the time window a second to either side of a known boundary. Thresholds and event selection were fixed before running the study. Component stability here is descriptive. It cannot establish real-world coordination or estimate false positives on a different source.
""")
code("""
study = json.loads((root/"benchmarks/account_evaluation.json").read_text(encoding="utf-8"))
c = study["clusters"]
print("Follow-only perturbation:",c["independence"])
for name,obs in c["sensitivity"].items():
    print(name, "edges",obs["edges"],"components",obs["groups"],
          "co-membership similarity",obs.get("member_pair_jaccard"), "P/Q within gap",obs.get("PQ_edge"))
print("Paired event removed:",c["object_block_removed"]["sources_removed"])
""")
md("""
## 9 · Read a real archive without fictional truth labels

The next study keeps exactly the first 48 rows from each bundled Honduras prefix. Those rows were selected by input order. No full observation window or representative sample follows from the selection. Check which languages are supported and how much content is a repost. A lexical cluster on unsupported-language text can reflect repeated public strings, while unavailable English positions remain unavailable. The optional observation file is absent. A real-data edge count by itself supplies no estimate of which groups represent an organization.
""")
code("""
real = real_bundle()
case = node_request(real,"case",period={})
print("Rows/accounts:",case["dated"],case["accounts"],"types",case["types"])
print("Annotation availability:",case["annotation_statuses"])
print("Eligible groups/edges:")
for name,obs in case["layers"].items():
    print(name, obs["status"],obs["groups"],obs["edges"],obs["reason"] or "")
""")
md("""
## 10 · Understand bounded retrieval and cost

The benchmark runs the same Node modules on 12 and 48 synthetic accounts, with six dated posts each. All share the same small topic vocabulary, and objects repeat within subsets. Each measurement includes feature and candidate construction and component extraction. It excludes Python import, Node startup, JSON transfer and the browser. The returned process high-water RSS includes runtime overhead. Repeating an analysis can reuse prepared source annotations, while layer-specific work and output construction still take time.

A separate stress case shares a single object across 710 accounts. One such inverted-index list alone implies 710×709/2 candidate updates. Inspect the guard outcome and compare the supported example workloads. A configured count limit offers no throughput guarantee for dense data.
""")
code("""
for size in study["runtime"]:
    print(size["records"], "posts;",size["population"],"accounts;",size["process_max_rss_kib"],"KiB process peak")
    for name,calls in size["layer_calls"].items():
        print(" ",name,[x["milliseconds"] for x in calls],"ms; candidates",calls[0]["diagnostics"]["candidate_pairs"])
print(study["dense_guard"]["status"], study["dense_guard"]["reason"])
""")
md("""
## 11 · Experimental within-account comparison

The retrieval step looks for comparable passages on the same target in one selected history. The subsequent contextual assessment distinguishes a possible incompatibility from different conditions, corrections, compatible wording and missing context. Source times, attribution and both evidence spans stay visible. Review the vocabulary and bounds returned by the installed revision. An exhausted search budget or excluded speaker changes what the search can find.

Inspect five different accounts. The fixed hearing proposal has two opposed author assertions. A quotation only reports a position. Seasons and an explicit access condition can change what an assertion covers. A correction is an observed change in wording. The earlier narrative grammar sometimes leaves directions unclear for statements beginning with a correction or containing unfamiliar time phrases. Human review must preserve that uncertainty.
""")
code("""
for account in ["C","E","T","K","F"]:
    assessed = node_request(bundle,"contradictions",account=account)
    print(account,assessed["status"],"returned",len(assessed["pairs"]))
    for pair in assessed["pairs"][:2]:
        print(" ",pair["relation"],pair["reason"])
        for side in (pair["left"],pair["right"]):
            print("    ",side["post_id"],side["timestamp"],side["speaker"],repr(side["evidence"]["text"]))
print("C retrieval coverage:",node_request(bundle,"contradictions",account="C")["coverage"])
""")
md("""
## 12 · Revisit a judgment and export its evidence

Use a clearly labeled fictional reviewer decision to recalculate a profile with the reviewed basis. The original prediction and dated passage remain available in the unchanged report JSON. Note the annotation revision change. Pair outcomes and profile annotations have separate histories. A human decision about one pair cannot label its author or other pairs.

Open the saved report, select the May period, inspect C's experimental pair and record a note or outcome. Export the portable account review as well as the evidence snapshot. Restoring a review requires matching source/run/schema identity and detects divergent edits. The automated browser checks exercise this interaction. The notebook exports both the full source report and a structured example profile.
""")
code("""
selected = node_request(bundle,"profile",account="A")
reading = selected["sequence"][0]
decision = {"kind":"stance","owner":reading["post_id"],"item":reading["id"],"action":"correct","value":"unclear"}
reviewed = node_request(bundle,"profile",account="A",basis="reviewed",events=[decision])
print("Original reading:",reading["label"],"example reviewed reading:",reviewed["sequence"][0]["label"])
assert selected["annotation_revision"] != reviewed["annotation_revision"]
out = root/"notebook_output/accounts"
out.mkdir(parents=True,exist_ok=True)
save_report(payload,out/"accounts.html")
(out/"accounts.json").write_text(json.dumps(payload,ensure_ascii=False)+"\\n",encoding="utf-8")
(out/"example-profile.json").write_text(json.dumps({"kind":"fictional notebook example","decision":decision,
    "original":selected,"reviewed":reviewed},ensure_ascii=False,indent=2)+"\\n",encoding="utf-8")
print("Wrote:",sorted(p.name for p in out.iterdir()))
""")
md("""
The planted and perturbation checks in the benchmark concern a fictional archive. Independently annotated policy-inconsistency pairs use a simplified same-actor/same-day assumption and cannot adjudicate historical attribution or later circumstances in this workspace. The unlabeled Honduras case describes what was imported. The separate blind packet is ready for independent readers and adjudication. Treat human time, real-world grouping accuracy and contradiction prevalence as open empirical questions. [Evaluation design](../docs/ACCOUNT_EVALUATION.md) · [Annotation guide](../docs/ACCOUNT_ANNOTATION.md)
""")

notebook = {"nbformat":4,"nbformat_minor":5,"metadata":{
    "kernelspec":{"name":"python3","display_name":"Python 3","language":"python"},
    "language_info":{"name":"python"}},"cells":cells}
if __name__ == "__main__":
    path = ROOT / "notebooks/Account_Histories_Communities_and_Review.ipynb"
    path.write_text(json.dumps(notebook,indent=1,ensure_ascii=False)+"\n",encoding="utf-8")
    print(path.name)
