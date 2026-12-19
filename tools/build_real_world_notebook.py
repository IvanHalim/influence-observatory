"""Build the v0.4 lesson. Analysis calls the tested package to prevent notebook drift."""
import json
from pathlib import Path
import textwrap

ROOT=Path(__file__).resolve().parents[1]
cells=[]
def md(text):cells.append({'cell_type':'markdown','metadata':{},'source':textwrap.dedent(text).strip()+'\n'})
def code(text):cells.append({'cell_type':'code','metadata':{},'source':textwrap.dedent(text).strip()+'\n','outputs':[],'execution_count':None})
md('''
# Influence Observatory v0.4 — Real data, validation and review

An executable research workflow: **original records → auditable import → quality checks → bounded analysis → human review**.

The goal is to investigate repeated content and temporal relationships, not to classify people as malicious. We use an attributed **2,000-row convenience extract** from Cima et al.'s Honduras information-operations dataset. It contains real Spanish-language posts and source metadata. This is an integration case study, **not a representative benchmark or demonstrated detection accuracy**.

Run this notebook from the extracted repository, with Python 3.10+ and `python -m pip install -e ".[notebook]"`. Select **Restart Kernel and Run All**. No downloads, API keys, model weights or paid services are needed. The companion package and bundled data are required. The original build-from-scratch synthetic notebook remains available separately.

Outputs go to `notebook_output/real_world/`. We use package implementations rather than maintaining a second, subtly different importer. Explanations and small controlled examples expose the important decisions before applying them to real records.
''')
md('''## 1. Establish the project and imports
The detector still uses lightweight Python. Jupyter provides the display layer. We deliberately keep file reading, metadata, similarity, and human interpretation separate.''')
code('''
from pathlib import Path
from collections import Counter
import csv
import json
import hashlib
import time
import sys

ROOT = Path.cwd()
if ROOT.name == "notebooks":
    ROOT = ROOT.parent
if not (ROOT / 'data' / 'real_world' / 'SOURCE.json').exists():
    raise RuntimeError('Run this notebook from the project root or its notebooks folder.')
sys.path.insert(0, str(ROOT))
from influence_observatory.ingest import import_dataset, import_timestamp, save_import, file_hash, PRESETS
from influence_observatory.content import content_evidence, relationship_pairs, normalize_text
from influence_observatory.review import review_groups
from influence_observatory.report import build_import_payload, save_report
from IPython.display import display, HTML
from html import escape

OUT = ROOT / 'notebook_output' / 'real_world'
OUT.mkdir(parents=True, exist_ok=True)
def table(rows, limit=10):
    rows=list(rows)[:limit]
    if not rows:
        print('No rows.'); return
    keys=list(rows[0])
    display(HTML('<table><thead><tr>'+''.join('<th>'+escape(str(k))+'</th>' for k in keys)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(r.get(k,'')))+'</td>' for k in keys)+'</tr>' for r in rows)+'</tbody></table>'))
print('Ready:', OUT)
''')
md('''## 2. Read provenance before reading patterns
The pinned source is [Zenodo record 23318545, version 4](https://zenodo.org/records/23318545), released under CC BY 4.0 with an accompanying research-use disclaimer. Attribution and the exact upstream README are bundled. The two extract files preserve the **first 1,000 complete JSONL rows of each upstream file** in original order and bytes.

This bounded download keeps the lesson reproducible offline. It is **not** a complete time window, a random sample, or a balanced population sample. Account histories and many potential matches are missing. For a substantive study, import the complete source files and select a documented time window; the importer supports that without changing analysis code. `tools/fetch_real_sample.py` can explicitly re-fetch and verify this exact extract; Run All never invokes it.''')
code('''
DATA = ROOT / 'data' / 'real_world'
card = json.loads((DATA / 'SOURCE.json').read_text(encoding='utf-8'))
for item in card['files']:
    assert file_hash(DATA / item['file']) == item['sha256'], 'Bundled source changed'
table([{'file': f['file'], 'rows': f['records'], 'bytes': f['bytes'], 'selection': f['selection']} for f in card['files']])
print(card['citation'])
print('Integrity: both extract checksums verified.')
''')
md('''## 3. Inspect the source schema
Raw labels such as `good` describe membership in the authors' source collections. They do not establish whether two posts are coordinated or whether an individual post is true. We retain these fields for provenance, but **never pass them to the detector**.

`tweet_time` is explicitly epoch milliseconds. `retweet_tweetid`, `quoted_tweet_tweetid`, and reply IDs are contextual relationships. The adapter preserves them; it does not turn a quotation into endorsement. Lists of URLs remain raw metadata in this release rather than silently treating the tweet's own permalink as a shared article.''')
code('''
paths = [DATA / item['file'] for item in card['files']]
raw_example = json.loads(paths[0].open(encoding='utf-8').readline())
table([{'source field': k, 'example': v} for k,v in raw_example.items()], limit=25)
table([{'internal field': k, 'source field': v} for k,v in PRESETS['zenodo'].items()],limit=15)
''')
md('''## 4. Import without erasing complexity
The adapter streams the input files, converts explicit time units to UTC, records file hashes and row locations, and preserves raw values. It removes only identical records sharing a source ID. It retains repeated content under different post IDs.

A missing time or account creates a review-only record. Invalid JSON/CSV rows and conflicts are recorded in an issue ledger. All versions of a conflicting ID are excluded from account/time analysis. Limits fail explicitly; the importer does not silently take the first N selected rows.''')
code('''
started = time.perf_counter()
result = import_dataset(paths, preset='zenodo', namespace='honduras', source_card=card)
import_seconds = time.perf_counter() - started
save_import(result, OUT / 'imported')
table([{'measure': k, 'value': v} for k,v in result.manifest['counts'].items()],limit=20)
print('Import seconds:', round(import_seconds, 3))
assert result.manifest['counts']['scanned_rows'] == 2000
assert len(result.records) == 1975 and len(result.posts) == 1965
assert result.manifest['issue_counts'] == {'conflicting_id': 25}
''')
md('''## 5. Investigate an actual data-quality failure
This extract contains 25 conflicting rows across 10 source IDs. The importer preserves the first version in the inventory as review-only and every additional version in the issue ledger. There are 1,975 retained inventory records and 1,965 eligible detector records. **These counts are reproducibility checks for these exact bytes, not assumptions about the whole source.**

We do not invent new post IDs to turn the conflicts into additional events. The differences may reflect source processing; this case study does not determine their cause.''')
code('''
conflicts = [i for i in result.issues if i['code'] == 'conflicting_id']
issue = conflicts[0]
first = next(r for r in result.records if r['source_post_id'] == issue['raw']['tweetid'])
differences = [{'field': k, 'first value': first['raw'].get(k), 'conflicting value': issue['raw'].get(k)}
               for k in sorted(set(first['raw']) | set(issue['raw'])) if first['raw'].get(k) != issue['raw'].get(k)]
table(differences, limit=20)
assert not first['analysis_eligible']
print('All conflicting versions stay outside the detector; inspect imported/import.json for the complete issue ledger.')
''')
md('''## 6. Separate duplicate ingestion from repeated posting
A repeated import of the same record is not a second post. Two different accounts publishing the same text are two observations. This controlled example verifies the distinction without contaminating the real dataset.''')
code('''
a = {'post_id':'a','account_id':'one','timestamp':'2026-01-01T00:00:00Z','text':'Community meeting on Friday','url':''}
b = {**a, 'post_id':'b','account_id':'two'}
controlled = OUT / 'duplicate_example.jsonl'
controlled.write_text(''.join(json.dumps(r)+'\\n' for r in [a,a,b]), encoding='utf-8')
dedup = import_dataset([controlled])
assert len(dedup.posts) == 2 and dedup.manifest['counts']['duplicate_rows'] == 1
assert len(content_evidence(dedup.posts, 'exact', 100, 0)['evidence']) == 1
print('Three input rows → two distinct posts → one exact-content witness.')
''')
md('''## 7. Do not guess dates or fabricate accounts
Unknown timestamps cannot be placed on a timeline. A naive timestamp can be converted only with an explicit timezone assumption, which is recorded in provenance. Ambiguous daylight-saving times are rejected. Unknown dates retained during a time-filtered import are clearly marked as having an unresolved time filter.''')
code('''
incomplete_path = OUT / 'incomplete_example.jsonl'
incomplete = [{**a,'post_id':'missing-time','timestamp':''}, {**a,'post_id':'missing-account','account_id':''},
              {**a,'post_id':'naive','timestamp':'2026-01-01T07:00:00'}]
incomplete_path.write_text(''.join(json.dumps(r)+'\\n' for r in incomplete), encoding='utf-8')
unresolved = import_dataset([incomplete_path])
assert len(unresolved.records) == 3 and not unresolved.posts
resolved = import_dataset([incomplete_path], assume_timezone='Asia/Jakarta')
assert len(resolved.posts) == 1 and resolved.posts[0].timestamp.hour == 0
table([{'post': r['source_post_id'], 'eligible': r['analysis_eligible'], 'flags': r['quality_flags']} for r in resolved.records])
''')
md('''## 8. Understand coverage and time resolution
The extract mixes original posts, replies and reposts, with uneven language/account coverage. Millisecond *encoding* does not imply millisecond *measurement precision*. Here the observed source times all lie on minute boundaries; interpreting second-scale differences would overstate precision.

These distributions describe this extract only. In particular, the two source-file prefixes cover different periods and are not matched controls.''')
code('''
table([{'language': k, 'retained': v} for k,v in result.manifest['languages'].items()])
print('Post types:', dict(Counter(r['metadata']['post_type'] for r in result.records)))
print('Known accounts:', len({r['account_id'] for r in result.records if r['account_id']}))
print('Eligible range:', result.posts[0].timestamp, 'to', result.posts[-1].timestamp)
assert all(int(r['raw']['tweet_time']) % 60000 == 0 for r in result.records)
print('Observed timestamp granularity: minute boundaries.')
''')
md('''## 9. Form a bounded question and run analysis
**Question:** Which account pairs in the extract share similar text within one day, and which relationships recur across distinct content?

We compare normalized equality, Jaccard and TF–IDF. The latter two have an export floor of 70/100. This is an illustrative setting, not a validated optimal threshold. Candidate limits prevent an accidental quadratic job from silently truncating results. TF–IDF weights are fitted to the eligible corpus; they stay fixed while exploring the report.

Reference shuffles are off for this case study. They would not repair biased sampling, and absence of a shuffle is displayed explicitly. Optional sentence embeddings remain supported, but an English-only model is not a justified default for these Spanish posts.''')
code('''
started = time.perf_counter()
payload = build_import_payload(result, 'Honduras · real-data integration case study',
    minimum_similarity=70, max_window_seconds=86400, run_references=False,
    methods=['normalized','jaccard','tfidf'], comparison_limit=2000000)
analysis_seconds = time.perf_counter() - started
measurements = []
for method,bundle in payload['analyses'].items():
    pairs = relationship_pairs(bundle['evidence'], min_events=3, min_similarity=70, window_seconds=86400)
    measurements.append({'method':method,'candidate comparisons':bundle['comparisons'],
                         'post-pair witnesses':len(bundle['evidence']),'pairs with 3+ events':len(pairs)})
table(measurements)
print('Analysis seconds:', round(analysis_seconds,3))
assert payload['reference'] is None and 'ground_truth' not in payload
''')
md('''## 10. Explore sensitivity without labeling it accuracy
Increasing a time gap or lowering a similarity threshold changes which evidence is eligible. Repeated near-identical retweets can dominate witness counts while contributing only one distinct-content event to an account pair. We reuse the full exported evidence; we do not refit TF–IDF for each row below.''')
code('''
sensitivity = []
for method,bundle in payload['analyses'].items():
    for threshold in (70,90,100):
        for gap in (3600,86400):
            sensitivity.append({'method':method,'similarity':threshold,'gap hours':gap/3600,
                'pairs (1+ events)':len(relationship_pairs(bundle['evidence'],1,threshold,gap)),
                'pairs (3+ events)':len(relationship_pairs(bundle['evidence'],3,threshold,gap))})
table(sensitivity,limit=18)
''')
md('''## 11. Build a manageable review queue
Grouping here means **identical normalized text**, not an inferred narrative or stance. Original wording stays available. The default queue sorts by distinct known account count, then post count, then stable group ID. It has no hidden risk score. Singletons remain accessible, and the interface offers recent-first and unreviewed-first orders.

The grouping includes review-only records. Language, text/account search, eligibility, and review-status filters affect the queue, independently of the graph's time and similarity controls.''')
code('''
groups = review_groups(result.records)
assert len(groups) == 733
assert sum(g['post_count'] for g in groups) == len(result.records)
table([{'accounts':g['account_count'],'posts':g['post_count'],'text':g['representative'][:160],
        'review only':g['review_only']} for g in groups[:8]])
print('Groups:',len(groups),'— includes singletons and incomplete/conflicting records.')
''')
md('''## 12. Inspect evidence before interpretation
For one repeated-text group, inspect source IDs, repost metadata, and timestamps. Reposting the same public statement is a plausible explanation for identical text. The group alone cannot establish deception, agreement, sponsorship, or deliberate coordination. Source membership labels must not be used to manufacture pair-level ground truth.''')
code('''
by_id = {r['post_id']:r for r in result.records}
example_group = groups[0]
example_members = [by_id[pid] for pid in example_group['post_ids']]
table([{'id':r['source_post_id'],'account':r['account_id'],'time':r['timestamp'],
        'type':r['metadata']['post_type'],'repost of':r['metadata'].get('repost_of','')} for r in example_members[:8]])
print('Observed:',example_group['reason'])
print('Original representative text:',example_group['representative'])
print('Interpretation: repeated source content; intent remains unestablished.')
''')
md('''## 13. Export an offline review workspace
Open the generated HTML in a browser. It includes source posts, quality issues, provenance, account relationships, and the review desk. Mark a group reviewed or follow-up, bookmark it, and add alternative explanations. Notes save locally when browser storage is available; export JSON for portable storage. Restore accepts only a matching dataset fingerprint and valid group IDs. It restores annotations, not analysis settings.

Exporting a group's evidence includes the full group, even if a review filter hides some members. Exported settings distinguish the review filters from the graph's analysis parameters. Sharing a report or evidence file shares the included source records. No external requests occur when viewing the report.''')
code('''
report = save_report(payload, OUT / 'Real_World_Observatory.html')
print('Open:',report)
print('Report bytes:',report.stat().st_size)
# This blank template is compatible with the browser restore workflow.
review_template = {'schema_version':1,'dataset_fingerprint':result.manifest['dataset_fingerprint'],
                  'items':[], 'analysis_parameters':payload['defaults']}
(OUT/'review_template.json').write_text(json.dumps(review_template,indent=2)+'\\n',encoding='utf-8')
''')
md('''## 14. Record reproducible results and honest limitations
The fixture checks prove import consistency and algorithm behavior, not real-world accuracy. A follow-up evaluation needs independent annotations of the specific target (e.g. related content vs coordinated activity), ordinary news and legitimate organizing examples, and held-out times/accounts/events. Annotator disagreement should be preserved.

A useful review study would measure the fraction of top-ranked groups judged relevant to a stated research question, with a prespecified random comparison sample. That is not the same as a probability of malicious intent. This release performs no political/neutral classification, framing analysis or automated narrative extraction; those remain v0.5 work.''')
code('''
summary = {'dataset_fingerprint':result.manifest['dataset_fingerprint'],
           'counts':result.manifest['counts'],'issue_counts':result.manifest['issue_counts'],
           'groups':len(groups),'methods':measurements,'sensitivity':sensitivity,
           'timing_seconds':{'import':import_seconds,'analysis':analysis_seconds},
           'accuracy_claim':'None: no independent pair/event labels and nonrepresentative extraction.'}
(OUT/'case_study_results.json').write_text(json.dumps(summary,indent=2)+'\\n',encoding='utf-8')
assert all('good' not in vars(p) for p in result.posts)
assert all(p.post_id not in {r['post_id'] for r in result.records if not r['analysis_eligible']} for p in result.posts)
print('Completed: sources verified; conflicts excluded; repeated posts preserved; evidence and review workspace exported.')
''')
md('''## 15. Apply the workflow to your own data

Canonical CSV/JSONL can use `post_id`, `account_id`, `timestamp`, `text`, and optional `url`/`language`. Supply a JSON mapping for other names, for example `{"text":"body","timestamp":"created_at"}`. The FiveThirtyEight adapter requires an explicit timezone assumption for naive dates. Never assume an offset solely because an account is in a particular country.

```bash
python -m influence_observatory --input my_posts.jsonl --mapping mapping.json --validate-only --out outputs/my_study.html
python -m influence_observatory --input my_posts.jsonl --mapping mapping.json --start 2026-01-01T00:00:00Z --end 2026-01-07T23:59:59Z --methods normalized jaccard tfidf --out outputs/my_study.html
```

Review `my_study_data/quality.json` and `import.json` before interpreting results. Dates are inclusive. For a larger source, scan the complete file and retain a contiguous, documented period; increase scan limits explicitly as needed. The default retained-record cap is 10,000, not a claim that the browser can comfortably display an arbitrarily dense 10,000-post graph. Narrow gaps or use a smaller complete period if evidence becomes too large.

**Exercises:** compare retained and quarantined records; change the time window; inspect a singleton rather than only the largest groups; compare ordinary reposting with repeated distinct-content relationships; annotate an independently selected set and record disagreements. Do not remove troublesome real-world rows just to improve an apparent score.
''')
for i,c in enumerate(cells):c['id']=f'real-world-{i:03d}'
nb={'cells':cells,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}},'nbformat':4,'nbformat_minor':5}
path=ROOT/'notebooks/Real_World_Integration_and_Review.ipynb';path.write_text(json.dumps(nb,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
print(f'{path.name}: {sum(c["cell_type"]=="code" for c in cells)} executable cells')
