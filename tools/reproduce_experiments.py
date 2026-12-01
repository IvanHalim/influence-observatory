"""Regenerate lightweight synthetic results. No labels are passed to detectors."""
import json
from pathlib import Path
import platform
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from influence_observatory.core import shared_evidence, score_pairs, evaluate_pairs, null_comparison, save_posts
from influence_observatory.content import content_evidence, relationship_pairs, sensitivity_grid
from influence_observatory.demo import make_demo, make_content_demo
from influence_observatory.experiments import benchmark_content, content_null


def main():
    old,old_truth=make_demo()
    posts,truth=make_content_demo()
    records=[]
    for seed in (17,43,91):
        ps,labels=make_content_demo(seed)
        records.append({'seed':seed,'results':benchmark_content(ps,labels)})
    ev=content_evidence(posts,'jaccard',0)['evidence']
    result={'version':'0.3.0','python':platform.python_version(),'platform':platform.platform(),
            'dataset':{'posts':len(posts),'accounts':len({p.account_id for p in posts}),'seed':17},
            'target':truth['target'],'results_by_seed':records,
            'sensitivity':sensitivity_grid(ev,[0,30,50,70,90,100],[60,3600,86400,7*86400,14*86400,30*86400,90*86400]),
            'randomization':content_null(posts,repeats=31),
            'runtime_note':'Seconds are observed wall-clock timings and vary by environment. Counts and selected pairs are deterministic.',
            'interpretation':'Synthetic fixtures only; neither real-world accuracy nor intent probabilities.'}
    (ROOT/'benchmarks/content_evaluation.json').write_text(json.dumps(result,indent=2)+'\n')
    (ROOT/'benchmarks/reference_analysis.json').write_text(json.dumps({
        'version':'0.3.0','preserved_fixture':'v0.1 seed 17',
        'evaluation':evaluate_pairs(score_pairs(shared_evidence(old),3),old_truth),
        'randomization':null_comparison(old,repeats=31)},indent=2)+'\n')
    for name,ps,labels in [('demo',old,old_truth),('content_demo',posts,truth)]:
        save_posts(ps,ROOT/f'data/{name}_posts.csv')
        (ROOT/f'data/{name}_truth.json').write_text(json.dumps(labels,indent=2)+'\n')
    summary=[{k:r[k] for k in ['method','precision','recall','true_positive_pairs','false_positive_pairs','false_negative_pairs','collection_seconds']}
             for r in records[0]['results'] if r['similarity']==70 and r['window_seconds']==14*86400]
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
