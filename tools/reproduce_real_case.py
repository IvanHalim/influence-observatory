"""Reproduce the bounded real-data case study and ready-to-open report, offline."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from influence_observatory.ingest import file_hash, import_dataset
from influence_observatory.report import build_import_payload, save_report
from influence_observatory.content import relationship_pairs


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'reports/Real_World_Observatory.html')
    args=parser.parse_args()
    folder=ROOT/'data/real_world';card=json.loads((folder/'SOURCE.json').read_text(encoding='utf-8'))
    for f in card['files']:
        if file_hash(folder/f['file'])!=f['sha256']:raise ValueError('Source extract checksum mismatch: '+f['file'])
    start=time.perf_counter()
    result=import_dataset([folder/f['file'] for f in card['files']],preset='zenodo',namespace='honduras',source_card=card)
    imported=time.perf_counter()
    payload=build_import_payload(result,'Honduras · real-data integration case study',minimum_similarity=70,
        max_window_seconds=86400,run_references=False,methods=['normalized','jaccard','tfidf'])
    analyzed=time.perf_counter()
    summary={method:{'comparisons':bundle['comparisons'],'witnesses':len(bundle['evidence']),
                     'pairs_3_events':len(relationship_pairs(bundle['evidence'],3,70,86400))}
             for method,bundle in payload['analyses'].items()}
    expected={'normalized':{'comparisons':24510,'witnesses':24510,'pairs_3_events':861},
              'jaccard':{'comparisons':133252,'witnesses':24609,'pairs_3_events':867},
              'tfidf':{'comparisons':133252,'witnesses':24602,'pairs_3_events':879}}
    assert summary==expected,(summary,expected)
    assert result.manifest['counts']['analysis_eligible']==1965
    save_report(payload,args.out)
    record={'status':'passed','source':'https://zenodo.org/records/23318545','source_checksums':'verified',
            'dataset_fingerprint':result.manifest['dataset_fingerprint'],'counts':result.manifest['counts'],
            'groups':len(payload['review']['groups']),'methods':summary,
            'seconds':{'import':imported-start,'analysis':analyzed-imported},
            'interpretation':'Integration checks and relationship counts only; no detection accuracy claim.'}
    (ROOT/'benchmarks/real_case_study.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(record,indent=2))
    print('Report:',args.out)


if __name__=='__main__':main()
