"""Generate the lesson from the same transparent functions used by the package.

No notebook dependencies are required to build it. Run from any directory.
"""

import ast
import json
from pathlib import Path
import textwrap

ROOT = Path(__file__).resolve().parents[1]
cells = []


def markdown(text):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": textwrap.dedent(text).strip()+"\n"})


def code(text):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None,
                  "outputs": [], "source": textwrap.dedent(text).strip()+"\n"})


def definitions(module, *names):
    source = (ROOT / "influence_observatory" / f"{module}.py").read_text()
    lines = source.splitlines()
    found = {node.name: node for node in ast.parse(source).body
             if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    chunks = []
    for name in names:
        node = found[name]
        start = min([node.lineno] + [d.lineno for d in node.decorator_list])
        chunks.append("\n".join(lines[start-1:node.end_lineno]))
    return "\n\n".join(chunks)


markdown("""
# Build an Influence Observatory, step by step
### From social-media posts to an interactive evidence explorer

**The question:** when accounts share the same material, which repeated patterns
deserve closer inspection? We will build a transparent measurement, check its
failure cases, and turn it into an application.

This is a **working first project**, centered on coordinated sharing. It does not
claim to detect every influence campaign, infer political beliefs, identify a
sponsor, determine truth, or measure persuasion. The example accounts, town,
events and posts are fictional. Some of the coordinated sharing is explicitly
legitimate: community volunteers distributing notices.

**How to use this notebook:** Python 3.10 or later; select **Restart Kernel and Run
All**. The analysis uses only the standard library. Jupyter supplies the notebook
interface; rich tables and charts use its optional IPython display support. The default run uses no API keys, downloads, crawlers or paid services. Local sentence embeddings are an explicit optional extension in section 29. This notebook runs alone,
without the companion package. It writes only into `notebook_output/`.

You will implement the actual functions below, rather than merely call a hidden
library. The companion source package contains those same functions and a more
polished explorer. Read the explanations, run each cell, change the small examples,
and predict what should happen before looking at the output.
""")
markdown("""
## 1. Set up a small, reproducible environment

We use timezone-aware dates, immutable records, dictionaries and a queue. A seeded
random generator makes the teaching examples repeatable. The import list shows
every dependency; no machine-learning framework is needed for this baseline.
""")
code("""
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from itertools import combinations
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import csv
import html
import json
import math
import random
import re
import sys
import unicodedata

project = Path.cwd()
if project.name == 'notebooks' and (project.parent / 'influence_observatory').is_dir():
    project = project.parent
    sys.path.insert(0, str(project))
OUTPUT = project / 'notebook_output'
OUTPUT.mkdir(exist_ok=True)
print('Ready. Results will be written to', OUTPUT.resolve())
""")
markdown("""
The next two small helpers display tables and SVG bar charts. They are presentation
code, not part of the detector. Outside Jupyter they fall back to plain text.
""")
code("""
try:
    from IPython.display import HTML, SVG, display
except ImportError:
    HTML = SVG = display = None

def table(rows, limit=12):
    rows = list(rows)
    if not rows:
        print('No rows.')
        return
    columns = list(rows[0])
    body = '<table><thead><tr>' + ''.join('<th>'+html.escape(str(k))+'</th>' for k in columns) + '</tr></thead><tbody>'
    for row in rows[:limit]:
        body += '<tr>' + ''.join('<td>'+html.escape(str(row[k]))+'</td>' for k in columns) + '</tr>'
    body += '</tbody></table>'
    if display:
        display(HTML(body))
    else:
        for row in rows[:limit]:
            print(row)
    if len(rows) > limit:
        print(f'Showing {limit} of {len(rows)} rows.')

def bars(labels, values, title):
    maximum = max(values + [1])
    width = 620 / max(len(values), 1)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 250">',
             '<rect width="700" height="250" fill="#f4f7f1"/>',
             '<text x="30" y="25" font-size="16" fill="#173c33">'+html.escape(title)+'</text>']
    for i, (label, value) in enumerate(zip(labels, values)):
        x, height = 40 + i*width, 145*value/maximum
        parts.append(f'<rect x="{x}" y="{190-height}" width="{max(width-7,1)}" height="{height}" fill="#168778"/>')
        parts.append(f'<text x="{x+width/2}" y="{181-height}" text-anchor="middle" font-size="11">{value:g}</text>')
        parts.append(f'<text x="{x+width/2}" y="212" text-anchor="middle" font-size="10">{html.escape(str(label))}</text>')
    parts.append('</svg>')
    picture = ''.join(parts)
    if display:
        display(SVG(picture))
    else:
        print(title, list(zip(labels, values)))
    return picture
""")
markdown("""
## 2. Decide what an observation is

Each post has a stable ID, an account ID, a timestamp, text and an optional URL.
Our input deliberately contains **no coordination labels or political categories**.
IDs identify observations; they do not reveal who controls an account.

`frozen=True` makes a post immutable. Later, the randomization experiment will
create modified copies without overwriting the evidence.
""")
code(definitions("core", "Post", "parse_timestamp"))
code("""
example = Post('p1', 'account_A', parse_timestamp('2026-01-12T09:00:00+07:00'),
               'Here is the public library timetable.', 'https://example.org/library')
print(example)
assert example.timestamp.hour == 2  # 09:00 Jakarta is 02:00 UTC.
try:
    parse_timestamp('2026-01-12T09:00:00')
except ValueError as error:
    print('Ambiguous local time correctly rejected:', error)
""")
markdown("""
## 3. Define what counts as the same content

Two links may differ only in tracking parameters. We remove `utm_*`, `fbclid`,
`gclid` and fragments; retain paths and other query parameters; and sort query
parameters. This is a stated assumption, not a universal equivalence rule. We do
not follow redirects, fetch pages, merge HTTP with HTTPS, or resolve short links.

Text matching here is exact after Unicode normalization, case folding and
whitespace normalization. A paraphrase remains a different object. We exclude
very short texts to avoid matching generic greetings. The two signals are analyzed
separately so a link and its caption do not count as two independent events.
""")
code(definitions("core", "canonical_url", "content_key"))
code("""
variants = ['https://EXAMPLE.org/story?id=4&utm_source=a#comments',
            'https://example.org/story?utm_campaign=b&id=4',
            'https://example.org/story?id=5']
table([{'original': value, 'canonical': canonical_url(value)} for value in variants])
assert canonical_url(variants[0]) == canonical_url(variants[1])
assert canonical_url(variants[1]) != canonical_url(variants[2])
print('Exact text object:', content_key(example, 'text'))
""")
markdown("""
## 4. Build a dataset whose mechanisms we know

The generator below creates independent activity, busy digest accounts, a one-off
news burst, six synchronized example accounts, and four legitimate volunteer
accounts. Each group is fictional. `truth` is returned separately for evaluation
and is never passed to the detector.

The generator is intentionally simple so we can check correctness. Its clear
patterns are much easier than real-world data. A perfect result here will be a
unit of evidence about implementation, not proof of practical detection accuracy.
""")
code(definitions("demo", "make_demo"))
code("""
posts, truth = make_demo(seed=17)
table([{'posts': len(posts), 'accounts': len({p.account_id for p in posts}),
        'first_observed_UTC': posts[0].timestamp.isoformat(),
        'last_observed_UTC': posts[-1].timestamp.isoformat()}])
table([{'post': p.post_id, 'account': p.account_id, 'time': p.timestamp.isoformat(),
        'text': p.text} for p in posts[:5]])
assert all('example.org' in p.url for p in posts)
""")
markdown("""
## 5. Make the input reproducible with CSV

We save the exact input before analyzing it. The loader requires timezone offsets,
collapses identical duplicate post IDs, and refuses conflicting IDs or malformed
rows. Silent guesses can change graph structure, so failures have line numbers.

Extra columns are ignored. The five required columns are `post_id`, `account_id`,
`timestamp`, `text`, `url`; the URL may be empty for text-only observations. The
teaching importer caps input at 10,000 rows to bound interactive use.
""")
code(definitions("core", "save_posts", "load_posts"))
code("""
save_posts(posts, OUTPUT / 'demo_posts.csv')
loaded, quality = load_posts(OUTPUT / 'demo_posts.csv')
assert loaded == posts
print('Round trip passed:', quality)
(OUTPUT / 'demo_truth.json').write_text(json.dumps(truth, indent=2), encoding='utf-8')
""")
markdown("""
## 6. Inspect activity before looking for coordination

A burst may come from a common external event. Volume alone says nothing about
coordination. We first count posts by hour and account so later patterns have
context. All timestamps in the figures are UTC.
""")
code("""
activity = Counter(p.account_id for p in posts)
table([{'account': account, 'posts': count} for account, count in activity.most_common(8)])
hour_counts = Counter(p.timestamp.strftime('%d %H') for p in posts)
hours = sorted(hour_counts)
activity_svg = bars(hours[::3], [sum(hour_counts[h] for h in hours[i:i+3])
                               for i in range(0,len(hours),3)], 'Observed posts per three-hour block (UTC)')
(OUTPUT / 'activity.svg').write_text(activity_svg, encoding='utf-8')
""")
markdown("""
## 7. Build the evidence collector

For each content object, sort its posts by time. A queue retains only earlier posts
inside a window of $w$ seconds. When two different accounts match, preserve the
two source post IDs and their time difference.

Three details matter:

1. The boundary is **inclusive**: exactly 60 seconds qualifies for a 60-second window.
2. A pair is unordered: A–B and B–A describe the same relationship.
3. Reposting one URL repeatedly contributes **one distinct object**, not many votes.

We keep the closest witness for each pair/object. This makes the result compact
and allows a report precomputed at 300 seconds to be filtered exactly to smaller
windows. It does not preserve every possible matching post pair.
""")
code(definitions("core", "shared_evidence"))
code("""
base = parse_timestamp('2026-01-01T00:00:00Z')
tiny = [Post('a1','A',base,'The first example statement.', 'https://example.org/one'),
        Post('b1','B',base+timedelta(seconds=60),'A different caption for one.', 'https://example.org/one'),
        Post('a2','A',base+timedelta(seconds=1),'Repeated copy by the same author.', 'https://example.org/one')]
tiny_evidence = shared_evidence(tiny, 60)
table(tiny_evidence)
assert len(tiny_evidence) == 1
assert tiny_evidence[0]['delta_seconds'] == 59
assert shared_evidence(tiny[:2], 59) == []
assert len(shared_evidence(tiny[:2], 60)) == 1
""")
markdown(r"""
## 8. Turn evidence into a pair score

For accounts $a,b$, our score is the number of distinct objects they shared close
together:

$$S_w(a,b)=\left|\{o: \exists p_a,p_b \text{ sharing } o,\ |t_a-t_b|\leq w\}\right|.$$

An edge appears when $S_w(a,b)\geq k$. These are counts, **not probabilities**.
We start with $w=60$ seconds and $k=3$ objects as teaching settings, not validated
universal cutoffs. They can favor busy accounts; the randomization experiment later
addresses part of that concern.
""")
code(definitions("core", "score_pairs"))
code("""
all_evidence = shared_evidence(posts, window_seconds=300, signal='url')
edges = score_pairs(all_evidence, min_objects=3, window_seconds=60)
table([{k: e[k] for k in ('a','b','shared_objects')} for e in edges], limit=25)
assert len(edges) == 21
""")
markdown("""
## 9. Follow a result back to source posts

A score without a traceable witness is hard to audit. Choose a pair below, inspect
one shared object and compare the original posts. The timestamps establish a
coincidence in the dataset; they do not establish which account influenced another.
""")
code("""
chosen = edges[0]
witness = chosen['evidence'][0]
post_by_id = {p.post_id: p for p in posts}
print('Pair:', chosen['a'], chosen['b'], '| distinct objects:', chosen['shared_objects'])
print('Shared object:', witness['object'], '| closest difference:', witness['delta_seconds'], 'seconds')
table([{'post': p.post_id, 'account': p.account_id, 'time': p.timestamp.isoformat(),
        'original text': p.text, 'original URL': p.url}
       for p in (post_by_id[witness['post_a']], post_by_id[witness['post_b']])])
""")
markdown("""
## 10. Group a graph without inventing an organization

A connected component is a set of accounts connected by paths. It can contain a
chain A–B–C even when A and C never match. Components are convenient visual groups;
they are not evidence of common ownership or command. This simple depth-first
search builds them explicitly.
""")
code(definitions("core", "connected_components"))
code("""
components = connected_components(edges)
table([{'component': i+1, 'accounts': len(group), 'members': ', '.join(group)}
       for i,group in enumerate(components)])
assert sorted(map(len, components)) == [4, 6]
""")
markdown("""
## 11. Evaluate against separate synthetic labels

The positive label is *repeated synchronized sharing*, including the volunteers.
It is not *malicious actor*. Precision is the fraction of detected pairs labeled
positive; recall is the fraction of labeled positive pairs found. If nothing is
predicted, precision is undefined and reported as `None`.

This evaluation covers the entire generated pair universe, not only candidates
with a shared object. On a real dataset without credible labels, these metrics
would be unavailable; the graph alone cannot supply them.
""")
code(definitions("core", "evaluate_pairs"))
code("""
evaluation = evaluate_pairs(edges, truth)
table([evaluation])
volunteers = set(truth['groups']['legitimate_volunteers'])
volunteer_edges = [e for e in edges if {e['a'],e['b']} <= volunteers]
print('Legitimate volunteer pairs detected:', len(volunteer_edges))
print('Their inclusion is correct for the stated measurement; it is not evidence of deception.')
assert len(volunteer_edges) == 6
""")
markdown("""
## 12. Make the one-off news burst a counterexample

Fifteen independent accounts share a library announcement once. A detector that
flags any co-sharing pair will label many of them. Requiring repeated **distinct**
objects suppresses that particular failure. It still does not solve the general
problem of distinguishing ordinary activity from campaigns.
""")
code("""
sensitivity = []
for threshold in [1, 2, 3, 5, 8, 9]:
    found = score_pairs(all_evidence, threshold, 60)
    metrics = evaluate_pairs(found, truth)
    sensitivity.append({'minimum objects': threshold, 'detected pairs': len(found), **metrics})
table(sensitivity)
threshold_svg = bars([r['minimum objects'] for r in sensitivity],
                     [r['detected pairs'] for r in sensitivity],
                     'How an object threshold changes the selected network')
(OUTPUT / 'threshold_sensitivity.svg').write_text(threshold_svg, encoding='utf-8')
""")
markdown("""
The time window is another modeling choice. A wider window catches more matches
but also increases opportunities for coincidence. The same precomputed witnesses
can answer all the smaller-window queries without recomputing pair comparisons.
""")
code("""
window_sensitivity = []
for seconds in [0, 5, 15, 30, 60, 120, 300]:
    found = score_pairs(all_evidence, 3, seconds)
    window_sensitivity.append({'window seconds': seconds, 'detected pairs': len(found),
                               **evaluate_pairs(found, truth)})
table(window_sensitivity)
""")
markdown("""
## 13. Ask what survives a constrained shuffle

We shuffle author labels **within each UTC hour**. Every post keeps its original
time and content. Each account retains its number of posts in each hour, while
the association between that account and particular objects is disrupted.

This comparison assumes authors are exchangeable within a bucket. That assumption
can fail: languages, topics, publishing schedules and legitimate communities can
make some pairings more likely. Sparse buckets may barely change. The result is
a descriptive comparison against this particular shuffled world, not a calibrated
probability of deception or a sponsor-identification test.
""")
code(definitions("core", "hour_bucket", "shuffle_authors"))
code("""
shuffled = shuffle_authors(posts, seed=100)
before = Counter((hour_bucket(p), p.account_id) for p in posts)
after = Counter((hour_bucket(p), p.account_id) for p in shuffled)
assert before == after
assert [(p.post_id,p.timestamp,p.text,p.url) for p in posts] == [(p.post_id,p.timestamp,p.text,p.url) for p in shuffled]
print("Verified: hourly author counts and each post's content/time are retained.")
""")
code(definitions("core", "null_comparison"))
code("""
comparison = null_comparison(posts, repeats=31, seed=100)
table([{'observed pairs': comparison['observed_edges'],
        'mean shuffled pairs': round(comparison['shuffled_mean'], 3),
        'minimum shuffled': min(comparison['shuffled_edge_counts']),
        'maximum shuffled': max(comparison['shuffled_edge_counts']),
        'repetitions': comparison['repeats']}])
null_svg = bars(['Observed'] + [str(i+1) for i in range(10)],
                [comparison['observed_edges']] + comparison['shuffled_edge_counts'][:10],
                'Observed pairs and the first ten randomized repetitions')
(OUTPUT / 'randomization.svg').write_text(null_svg, encoding='utf-8')
""")
markdown("""
## 14. Compare a second signal without changing the question

The same pipeline can analyze exact normalized text. A match is stricter than
semantic similarity, but easier to inspect. Repeated text may be a standard notice
or quotation. In a later extension, compare an embedding-based method against
this baseline on a separately annotated dataset; do not silently redefine what
an edge means.
""")
code("""
text_evidence = shared_evidence(posts, 300, 'text')
text_edges = score_pairs(text_evidence, 3, 60)
table([{'signal': name, 'pairs': len(found), **evaluate_pairs(found, truth)}
       for name,found in [('shared links',edges),('exact text',text_edges)]])
""")
markdown("""
## 15. Repeat on fresh generator seeds

Keep the settings fixed and generate new observations. This checks stability under
the same simple mechanisms. These are new synthetic samples, **not independent
real-world validation**: the generator's assumptions are shared across seeds.
""")
code("""
replications = []
for seed in [43, 79, 113]:
    new_posts, new_truth = make_demo(seed)
    found = score_pairs(shared_evidence(new_posts, 60), 3)
    replications.append({'seed': seed, 'posts': len(new_posts), **evaluate_pairs(found, new_truth)})
table(replications)
""")
markdown("""
## 16. Switch to your own data

Set `OWN_CSV` to a path, then rerun this and the remaining cells. Earlier cells keep
their synthetic examples so they remain reproducible. The imported dataset is
analyzed with no labels. This notebook does not fetch platform data. Start with a
documented research export and record what it includes and omits.

Missing posts, timezone errors, URL shorteners and selective sampling can all
change which pairs you observe. First observed in the file does not mean the
original source of a claim.
""")
code("""
OWN_CSV = None  # Example: Path('my_posts.csv')
if OWN_CSV is None:
    analysis_posts = posts
    analysis_title = 'Harborbridge: fictional teaching dataset'
else:
    analysis_posts, input_quality = load_posts(OWN_CSV)
    analysis_title = Path(OWN_CSV).stem
    print('Imported:', input_quality)

analysis_evidence = shared_evidence(analysis_posts, 300, 'url')
analysis_edges = score_pairs(analysis_evidence, 3, 60)
print(analysis_title, '|', len(analysis_posts), 'posts |', len(analysis_edges), 'selected pairs')
""")
markdown("""
## 17. Build the application data contract

The browser needs the original posts and the compact witness table. It can filter
these witnesses by time window, regroup them by account pair, and let a reader
inspect the source posts. No network request is necessary.

We serialize dates explicitly. Before embedding JSON into HTML, escape `<`: a
post containing `</script>` must remain data rather than terminate the script
element. Rendering text with `textContent` provides the second boundary.
""")
code(r"""
app_data = {
    'title': analysis_title,
    'posts': [{'post_id':p.post_id,'account_id':p.account_id,'timestamp':p.timestamp.isoformat(),
               'text':p.text,'url':p.url} for p in analysis_posts],
    'evidence': analysis_evidence
}
app_json = json.dumps(app_data, ensure_ascii=True).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
(OUTPUT / 'analysis.json').write_text(json.dumps(app_data, indent=2), encoding='utf-8')
print('Application contract:', len(app_data['posts']), 'posts and', len(app_data['evidence']), 'witnesses')
""")
markdown("""
## 18. Add a small interactive interface

This is the actual application code, not a screenshot or a placeholder. The HTML
defines two controls, a pair selector and an evidence pane. JavaScript repeats
the same grouping operation as `score_pairs`, then writes the selected source
records to the page. Try following one change event from `render()` to `inspect()`.

The larger companion explorer adds a network drawing, charts and CSV export;
this small version keeps the application mechanics visible in one cell.
""")
code(r'''
app_template = r"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Notebook Influence Explorer</title>
<style>
body{font:16px/1.6 system-ui;max-width:960px;margin:35px auto;padding:0 20px;background:#f3f6ef;color:#193a33}
label{display:inline-block;margin:8px 15px 8px 0}input,select{font:inherit;padding:5px;max-width:100%}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:white;padding:22px;border:1px solid #d8e2d6;border-radius:10px}
.note{color:#5f726b;font-size:13px}h1{line-height:1.2}
</style>
<h1>Influence Observatory</h1><p id="title"></p>
<p class="note">Repeated co-sharing is an observation, not evidence of deception or common control.</p>
<label>Window in seconds <input id="window" type="number" min="0" max="300" value="60"></label>
<label>Minimum distinct links <input id="minimum" type="number" min="1" max="50" value="3"></label>
<p id="count"></p><label>Account pair <select id="pair"></select></label><pre id="evidence"></pre>
<script id="data" type="application/json">__DATA__</script>
<script>
const data=JSON.parse(document.getElementById('data').textContent);
const get=id=>document.getElementById(id);
const posts=new Map(data.posts.map(p=>[p.post_id,p]));
let edges=[];
function render(){
  const seconds=Number(get('window').value), minimum=Number(get('minimum').value);
  if(!Number.isFinite(seconds)||seconds<0||seconds>300||!Number.isInteger(minimum)||minimum<1||minimum>50){
    get('count').textContent='Use a window from 0–300 and an integer minimum from 1–50.';
    get('pair').innerHTML='';get('evidence').textContent='';return;
  }
  const pairs=new Map();
  for(const row of data.evidence){
    if(row.delta_seconds>seconds)continue;
    const key=JSON.stringify([row.a,row.b]);
    if(!pairs.has(key))pairs.set(key,[]);
    pairs.get(key).push(row);
  }
  edges=[...pairs.values()].filter(rows=>rows.length>=minimum).sort((a,b)=>b.length-a.length);
  get('pair').innerHTML='';
  edges.forEach((rows,index)=>{
    const option=document.createElement('option');option.value=index;
    option.textContent=rows[0].a+' ↔ '+rows[0].b+' · '+rows.length+' links';
    get('pair').appendChild(option);
  });
  get('count').textContent=edges.length+' pairs meet the selected settings.';inspect();
}
function inspect(){
  const rows=edges[Number(get('pair').value)];
  get('evidence').textContent=rows?rows.map(row=>{
    const a=posts.get(row.post_a),b=posts.get(row.post_b);
    return row.object+'\nDifference: '+row.delta_seconds+' seconds\n'+
      [a,b].map(p=>p.post_id+' | '+p.account_id+' | '+p.timestamp+'\n'+p.text).join('\n\n');
  }).join('\n\n────────────────────\n\n'):'No pairs selected.';
}
get('title').textContent=data.title;
get('window').addEventListener('input',render);get('minimum').addEventListener('input',render);
get('pair').addEventListener('change',inspect);render();
</script></html>"""
notebook_app = OUTPUT / 'Notebook_Explorer.html'
notebook_app.write_text(app_template.replace('__DATA__', app_json), encoding='utf-8')
print('Open this file in a browser:', notebook_app.resolve())
''')
markdown("""
## 19. Connect the lesson to the full project

The full explorer uses the same Python evidence collector and pair scorer. It
adds graph navigation, exact-text switching, source-post inspection, the reference
randomization experiment and selected-pair CSV export. This optional cross-check
runs only when the source package is beside the notebook.

From the extracted project directory you can also run:

```bash
python -m influence_observatory --demo --out outputs/report.html
python -m influence_observatory --csv posts.csv --out outputs/my_report.html
```
""")
code("""
if (project / 'influence_observatory' / 'core.py').exists():
    from influence_observatory.core import shared_evidence as package_evidence
    from influence_observatory.report import build_payload, save_report
    assert package_evidence(posts, 60) == shared_evidence(posts, 60)
    full_payload = build_payload(analysis_posts, analysis_title,
                                 truth if OWN_CSV is None else None, repeats=31)
    full_report = save_report(full_payload, OUTPUT / 'Full_Explorer.html')
    print('Package cross-check passed. Full explorer:', full_report.resolve())
else:
    print('Standalone notebook: the small explorer above is complete; the optional package cross-check was skipped.')
""")
markdown("""
## 20. Save a reproducible experiment record

The metrics below describe the default synthetic example, not a later custom CSV.
Keeping parameters, seeds and labels together prevents an attractive screenshot
from becoming the only record of an experiment.
""")
code("""
record = {'dataset': 'synthetic seed 17', 'window_seconds':60, 'minimum_objects':3,
          'signal':'url', 'evaluation':evaluation, 'randomization':comparison,
          'threshold_sensitivity':sensitivity, 'window_sensitivity':window_sensitivity,
          'fresh_synthetic_seeds':replications,
          'limitations':['Synthetic labels only', 'Coordination includes legitimate activity',
                         'No attribution, factuality determination or causal influence measurement']}
(OUTPUT / 'experiment.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
print('Completed: data → normalization → evidence → graph → evaluation → interactive app.')
print('Files:', ', '.join(p.name for p in sorted(OUTPUT.iterdir()) if p.is_file()))
""")
markdown(r"""
## 21. Four different questions: content, time, unusualness and intent

Version 0.3 extends the original lesson without replacing its link-sharing baseline.
A similarity score describes **content resemblance**. A time gap describes **temporal
proximity**. A randomization comparison describes a pattern relative to one chosen
null mechanism. **Deliberate coordination requires additional evidence**; none of
these quantities is a calibrated probability of intent.

The next sections implement the actual v0.3 algorithms here. They do not import a
finished detector. No network or model download is required by Run All.
""")
code("""
import hashlib
import importlib.metadata
import sqlite3
import time
from dataclasses import asdict

METHODS = ('url', 'text', 'exact', 'normalized', 'jaccard', 'tfidf', 'semantic')
""")
markdown(r"""
## 22. Exact, normalized and lexical representations

Exact matching compares the input strings as supplied. The CSV reader strips
outer whitespace at ingestion; it does not alter interior whitespace. Normalized
matching applies Unicode NFKC, case folding and whitespace collapse. Neither
infers meaning. The original `text` mode retains its minimum-length rule; the new
`normalized` mode accepts any nonblank text.

Word tokens use Unicode letter/number runs. This is transparent but not a full
multilingual tokenizer: compounds, morphology, CJK word segmentation and sarcasm
need special care. There is no stemming or hidden stopword list.
""")
code(definitions('content', 'normalize_text', '_tokens', 'tokenize', 'tfidf_vectors', 'similarity_score'))
code("""
assert normalize_text('Ｆｏｏ  BAR') == 'foo bar'
assert 'Ｆｏｏ  BAR' != 'foo bar'
print(tokenize('Café, public transport and river monitoring!'))
""")
markdown(r"""
## 23. Jaccard and TF–IDF, by hand

For token sets $A,B$, $J(A,B)=|A\cap B|/|A\cup B|$. For example,
$J(\{red,blue\},\{blue,green\})=1/3$. Repetition does not increase Jaccard.

TF–IDF preserves token counts: $w_{d,t}=tf_{d,t}[1+\log((1+N)/(1+df_t))]$.
Normalize each vector to unit L2 length, then take its dot product. This corpus
uses raw term frequency, smoothed IDF, no stopword removal and no sublinear TF.
A rare shared word can matter more than a ubiquitous one.

Scores measure content resemblance on a 0–100 scale. They are not confidence
percentages. A minimum of zero admits even zero-overlap lexical pairs. Both
ends of the similarity range are inclusive by default. You can exclude the upper
endpoint. Equality methods produce only 100-point matches, so excluding 100
leaves those views empty.
Empty lexical representations are excluded. TF–IDF is fitted on the full supplied
corpus and stays fixed while dates change, enabling exact precomputed filtering.
""")
code("""
a, b = {'red', 'blue'}, {'blue', 'green'}
assert math.isclose(similarity_score(a, b, 'jaccard'), 100/3)
vectors = tfidf_vectors(['red red blue', 'blue green', 'green'])
table([{'pair': '0–1', 'jaccard': similarity_score(a,b,'jaccard'),
        'tfidf': similarity_score(vectors[0],vectors[1],'tfidf')},
       {'pair': '0–0', 'jaccard':100, 'tfidf':similarity_score(vectors[0],vectors[0],'tfidf')}])
""")
markdown(r"""
## 24. Generate temporal candidates without unnecessary comparisons

Sort by time. Equality methods use content buckets. At a positive lexical
threshold, two texts must share a token, so an inverted token index is a complete
candidate generator. Evict old posts from each index as the inclusive time window
advances. Deduplicate candidates sharing several tokens before scoring.

A semantic paraphrase can have no shared tokens. Semantic and zero-threshold
lexical search therefore scan all cross-account candidates within the time window;
we do not apply a lossy lexical shortcut. Dense input still has a quadratic worst
case. An explicit comparison guard raises an error rather than silently dropping
matches. The limit counts cross-account candidates per collector call, including
each observed or shuffled reference run. Same-account pairs do not consume it.
The fixed references retain their own labeled windows, independently of the export
window. Raising an already positive lexical floor can reduce the number of saved
witnesses while leaving the candidate count unchanged. To reduce comparisons, try
a shorter period or gap. A burst of simultaneous posts still fits a zero gap.

Retain **all** qualifying witnesses, including repeated posts: a later date filter
might exclude the globally closest pair. Counting distinct events is a separate step.
Both posts must fall within the analysis period, inclusive of both endpoints.
""")
code(definitions('content', 'finite_number', 'period_bound', 'content_evidence'))
code("""
boundary = [Post('boundary-a','A',parse_timestamp('2026-01-01T00:00:00Z'),'same text'),
            Post('boundary-b','B',parse_timestamp('2026-04-01T00:00:00Z'),'same text')]
assert len(content_evidence(boundary,'normalized',100,90*86400)['evidence']) == 1
assert not content_evidence(boundary,'normalized',100,90*86400-1)['evidence']
sparse = [Post(str(i),str(i),boundary[0].timestamp,'unique'+str(i)) for i in range(100)]
assert content_evidence(sparse,'jaccard',1)['comparisons'] == 0
assert content_evidence(sparse,'jaccard',0)['comparisons'] == 4950
print('Inclusive 90-day boundary checked; token indexing avoids 4,950 unnecessary comparisons.')
""")
markdown(r"""
## 25. What is a distinct matching event?

For each account pair, normalize and hash content on each side (canonical URLs in
link mode). Construct a bipartite graph whose edges are qualifying post matches.
Count the maximum number of edges that share no left or right content key. Identical
reposts count once across the selected period; one post cannot manufacture ten events
by matching ten variants on the other side. SHA-256 keys keep exported records compact.

An augmenting path can replace a previous choice, avoiding greedy undercounting.
If A1 matches B1 and B2, while A2 only matches B1, selecting A1–B2 and A2–B1 gives
**two** events. This is maximum cardinality, not maximum total similarity. A deterministic
quality ordering picks representative witnesses; multiple maximum matchings can exist.

This is an operational definition, not a discovery of latent real-world events.
Slightly rewritten reposts can inflate counts; identical announcements on separate
dates are deliberately collapsed. Different methodological choices require reevaluation.
""")
code(definitions('content', 'event_rank', 'distinct_matches', 'relationship_pairs', 'sensitivity_grid'))
code("""
def toy_match(a,b,similarity):
    return dict(a='A',b='B',event_a=a,event_b=b,post_a=a,post_b=b,
                time_a=0,time_b=0,delta_seconds=0,similarity=similarity,method='jaccard')
toy = [toy_match('A1','B1',100),toy_match('A1','B2',90),toy_match('A2','B1',80)]
assert len(distinct_matches(toy)) == 2
band = relationship_pairs(toy, min_events=1, min_similarity=80, max_similarity=90)
assert sorted(row['similarity'] for row in band[0]['evidence']) == [80, 90]
assert relationship_pairs(toy[:1], min_events=1, max_similarity=100, include_maximum=False) == []
table(distinct_matches(toy))
""")
markdown(r"""
## 26. A multi-month fixture with plausible counterexamples

Keep the original 553-post baseline and add a compact 78-post, 22-account fixture
spanning about 100 days. It contains eight named mechanisms: exact duplication,
paraphrases, independent convergence, ordinary reposting, shared news, opposing
viewpoints, recurring delayed matches and legitimate volunteers. A 100-day boundary
pair illustrates the default 90-day export limit and custom wider exports.

The detector sees only post IDs, account IDs, timestamps, text and URLs. Separate
labels describe the generator's planted recurring relationships, including legitimate
volunteers. Labels are not available to candidate generation or scoring. High similarity
for unplanted news and opposing viewpoints is expected to create false positives
relative to that target, not evidence that the people are malicious.
""")
code(definitions('demo', 'make_content_demo'))
code("""
content_posts, content_truth = make_content_demo(17)
assert len(content_posts)==78 and len({p.account_id for p in content_posts})==22
save_posts(content_posts, OUTPUT/'content_posts.csv')
(OUTPUT/'content_truth.json').write_text(json.dumps(content_truth,indent=2))
table([{'scenario':name, **info} for name,info in content_truth['scenarios'].items()])
content_bundle = content_evidence(content_posts,'jaccard',0,90*86400)
content_pairs = relationship_pairs(content_bundle['evidence'],3,70,14*86400)
content_evaluation = evaluate_pairs(content_pairs,content_truth)
assert content_evaluation['false_positive_pairs'] > 0
print('At Jaccard 70 / 14 days / 3 events:',content_evaluation)
""")
markdown(r"""
## 27. Precision, recall, false positives, runtime and sensitivity

$precision=TP/(TP+FP)$ and $recall=TP/(TP+FN)$. Undefined denominators are reported
as `None`, not perfect accuracy. The false-positive rate uses all unplanted unordered
account pairs as negatives. Inspect explicit false-positive pairs and missed pairs,
not only an aggregate score. Ground-truth membership is never an analytical feature.

The same fixture is used for explanation and evaluation; it is **not a held-out
real-world benchmark**. Seeds change jitter and background noise, not the generator's
basic assumptions. Runtime varies by machine; candidate counts and results are the
reproducible quantities. Collection time is measured once per method, and filtering
is timed separately. High output density can dominate both Python and browser work.
""")
code(definitions('experiments', 'benchmark_content'))
code("""
content_results = benchmark_content(content_posts,content_truth)
default_rows = [r for r in content_results if r['similarity']==70 and r['window_seconds']==14*86400]
table([{k:r[k] for k in ['method','precision','recall','false_positive_pairs',
      'candidate_comparisons','collection_seconds']} for r in default_rows])
heat = sensitivity_grid(content_bundle['evidence'],[0,30,50,70,90,100],[60,86400,14*86400,90*86400],3)
heat_html = '<table><tr><th>Similarity / gap</th>'+''.join('<th>'+str(w/86400)+' days</th>' for w in [60,86400,14*86400,90*86400])+'</tr>'
for threshold in [0,30,50,70,90,100]:
    heat_html += '<tr><th>'+str(threshold)+'</th>'+''.join(
        '<td style="background:rgba(8,127,121,'+str(min(.5,.05+r['relationships']*.003))+');text-align:center">'+str(r['relationships'])+'</td>'
        for r in heat if r['similarity']==threshold)+'</tr>'
heat_html += '</table>'
if display: display(HTML(heat_html))
bars([r['method'] for r in default_rows],[r['false_positive_pairs'] for r in default_rows],
     'False-positive pairs against planted synthetic relationships')
(OUTPUT/'content_evaluation.json').write_text(json.dumps(content_results,indent=2))
""")
markdown(r"""
## 28. A long-window randomization comparison

The original hour shuffle remains available. A second, explicitly fixed reference
shuffles authors within 28-day UTC blocks, preserving author counts per block and
all post content/times. It breaks author/content assignments but can violate topic,
language and schedule structure. Choice of block width changes the question.

The plotted comparison is descriptive. It does not supply a coordination probability,
a multiple-testing-corrected significance claim, or a causal explanation. Re-running
many thresholds and choosing the most striking chart introduces selection effects.
""")
code(definitions('experiments','shuffle_in_blocks','content_null'))
code("""
content_comparison=content_null(content_posts,repeats=19,seed=100)
bars(['observed','shuffle mean'],[content_comparison['observed_edges'],content_comparison['shuffled_mean']],
     'Fixed Jaccard 70 / 14-day gap / 3-event reference')
replicated_content=[]
for seed in [17,43,91]:
    ps, labels=make_content_demo(seed)
    es=content_evidence(ps,'jaccard',70,14*86400)['evidence']
    replicated_content.append({'seed':seed,**evaluate_pairs(relationship_pairs(es,3,70,14*86400),labels)})
table(replicated_content)
""")
markdown(r"""
## 29. Optional local sentence embeddings and durable caching

A sentence encoder maps text to a dense vector. For unit vectors $u,v$, cosine
similarity is $u\cdot v$. We display $100\max(0,u\cdot v)$, clipping negative cosines
to zero. This is model-dependent resemblance, not a probability. Negation, quotation,
shared topic and opposing positions can still have high scores. Long text may be
truncated by the model, and language coverage must be checked for your dataset.

The implementation below loads `sentence-transformers` only when requested. It uses
CPU inference, rejects unpinned remote model names, disables remote model code, and
does not download by default. Cached unit vectors are keyed by normalized text,
model fingerprint and encoder-library version. Cache files contain derived representations
of supplied content and should be handled with the dataset's privacy requirements.

To run the optional cell, first install `sentence-transformers>=3,<6` and obtain a
model directory; set `SEMANTIC_MODEL` to its path. The lightweight notebook runs
unchanged when the extra and model are absent. A supplied model is optional validation,
not an invented proxy for embeddings.
""")
code(definitions('semantic','SemanticUnavailable','unit_vector','cached_vectors','SentenceEncoder'))
code("""
# Explicitly opt in by changing this value. No automatic download occurs.
SEMANTIC_MODEL = None  # e.g. '/absolute/path/to/all-MiniLM-L6-v2'
semantic_encoder = None
if SEMANTIC_MODEL is not None:
    semantic_encoder=SentenceEncoder(SEMANTIC_MODEL,OUTPUT/'embeddings.sqlite3')
    semantic_bundle=content_evidence(content_posts,'semantic',0,90*86400,encoder=semantic_encoder)
    semantic_rows=benchmark_content(content_posts,content_truth,methods=('semantic',),encoder=semantic_encoder)
    table([r for r in semantic_rows if r['similarity']==70 and r['window_seconds']==14*86400])
    print(semantic_encoder.metadata())
else:
    print('Semantic model intentionally not loaded. Exact and lexical methods are fully available.')
assert similarity_score(unit_vector([1,0]),unit_vector([.8,.6]),'semantic')==80
print('The hand-built vectors above illustrate cosine arithmetic, not a language model.')
""")
markdown(r"""
## 30. Export the full offline v0.3 explorer, independently

The following cell embeds the same HTML template and browser scorer as the package.
It contains every byte required to build the app without the repository. Python
precomputes evidence; JavaScript filters it and performs the same maximum matching.
The file makes no automatic external requests and ships no model weights.

The sample exports the full score range 0–100 and a 90-day maximum gap. Imported
larger datasets can choose a higher export floor or smaller maximum gap. Disabled
heatmap cells and explanatory scope text expose those limits. Narrower date ranges
filter both source posts without refitting TF–IDF. Model choice requires rebuilding.

To remove just the 100-point matches, leave the maximum at 100 and clear
**Include maximum score**. A pair scoring 99.99 still qualifies if it clears
the minimum. The app filters individual post pairs before counting distinct
matching events. Clicking
a heatmap cell applies its settings. Select a graph edge or pair, then move through
chronologically ordered evidence. CSV export records the active parameters and
source post IDs. Graph drawing is limited to 150 pairs; counts, table and export
retain all qualifying pairs. Search filters the table only.
""")
import sys
sys.path.insert(0, str(ROOT))
from influence_observatory import __version__
from influence_observatory.report import explorer_template
code("__version__ = " + repr(__version__) + "\n" + definitions('report','build_payload'))
code('FULL_EXPLORER_TEMPLATE = '+repr(explorer_template()))
code("""
content_payload=build_payload(content_posts,'Fictional content and temporal study',content_truth,19,
                              minimum_similarity=0,encoder=semantic_encoder)
encoded=json.dumps(content_payload,ensure_ascii=True).replace('<','\\\\u003c').replace('>','\\\\u003e').replace('&','\\\\u0026')
content_app=OUTPUT/'Notebook_Explorer_v03.html'
content_app.write_text(FULL_EXPLORER_TEMPLATE.replace('__OBSERVATORY_PAYLOAD__',encoded),encoding='utf-8')
assert '__OBSERVATORY_PAYLOAD__' not in content_app.read_text()
if (project/'influence_observatory'/'content.py').exists():
    from influence_observatory.content import content_evidence as package_content_evidence
    from influence_observatory.content import relationship_pairs as package_relationship_pairs
    assert package_content_evidence(content_posts,'jaccard',0)==content_evidence(content_posts,'jaccard',0)
    assert package_relationship_pairs(content_bundle['evidence'],3,70,14*86400)==content_pairs
    print('v0.3 package/notebook full-evidence parity passed.')
else:
    print('Standalone v0.3 implementations and full explorer completed without the package.')
(OUTPUT/'content_experiment.json').write_text(json.dumps({'evaluation':content_results,
    'randomization':content_comparison,'sensitivity':heat,'seeds':replicated_content},indent=2))
print('Open the full offline v0.3 explorer:',content_app.resolve())
""")
markdown("""
### Limits and research extensions

Synthetic scores must not be promoted to real-world detection accuracy. Before a
real study, document sampling and missingness, annotate independent events, split
train/development/evaluation material by time or event, and inspect news, quotation,
negation, multilingual and legitimate-organizer errors. Reassess candidate/runtime
limits with realistic volume and inspect sensitivity before selecting a threshold.

Advanced narrative extraction, stance detection, worldview mapping, Bayesian
coordination inference, advanced causal inference and cross-platform collection
remain future work. None is performed by v0.3.

Implementation reference for the optional model adapter:
[Sentence Transformers API](https://www.sbert.net/docs/package_reference/sentence_transformer/model.html).
""")

markdown("""
## Exercises and a useful next milestone

1. Add another independently popular link and predict how the threshold table changes.
2. Change only the synthetic timing noise. Explain the recall change at 5, 30 and 60 seconds.
3. Construct A–B and B–C matches without A–C. Explain why a connected component is not a clique.
4. Compare 15-minute and 3-hour shuffling buckets. Which assumptions change?
5. Create a bilingual annotated set of related and unrelated posts. Compare exact matching,
   a simple TF–IDF baseline, and multilingual embeddings using a held-out evaluation.
6. Add narrative summaries that cite source post IDs. Measure unsupported statements and
   annotation disagreements before introducing them into the evidence explorer.

The first real-data milestone should be **one documented dataset and one falsifiable
question**. Record collection coverage and missingness, include ordinary news bursts
and legitimate organizers as controls, and have a human review representative errors.

### Methodological references

These informed the problem framing; the teaching implementation is original and does
not claim to reproduce their full algorithms or validate their implementations.

- [QUT Coordination Network Toolkit](https://github.com/QUT-Digital-Observatory/coordination-network-toolkit)
  — Python tools for several kinds of co-sharing networks.
- [CooRTweet](https://github.com/nicolarighetti/CooRTweet)
  — R tools, walkthroughs and coordinated-network research examples.
- [Pacheco et al., Uncovering Coordinated Networks on Social Media](https://arxiv.org/abs/2001.05658)
  — a network-based research framing.

The original link-sharing baseline is preserved. Version 0.3 adds lexical and optional local embedding similarity plus temporal analysis. LLM summaries, live connectors and campaign attribution remain outside scope.
""")

for index, cell in enumerate(cells):
    cell["id"] = f"observatory-{index:03d}"
notebook = {"cells": cells, "metadata": {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.10"}}, "nbformat": 4, "nbformat_minor": 5}
destination = ROOT / "notebooks/Build_Influence_Observatory_Step_by_Step.ipynb"
destination.write_text(json.dumps(notebook, indent=1, ensure_ascii=False)+"\n", encoding="utf-8")
print(f"Wrote {destination.name}: {sum(c['cell_type']=='code' for c in cells)} code cells and {sum(c['cell_type']=='markdown' for c in cells)} explanation cells")
