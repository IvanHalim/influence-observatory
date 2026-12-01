"""Opt-in real model integration: python tools/validate_semantic.py --model /local/model.

Does not download. Use the semantic extra and a locally installed sentence model.
The caller controls model acquisition. This tool is deliberately separate from the
lightweight test suite so missing model weights cannot masquerade as a passed test.
"""
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from influence_observatory.semantic import SentenceEncoder
from influence_observatory.content import content_evidence, relationship_pairs
from influence_observatory.demo import make_content_demo
from influence_observatory.experiments import benchmark_content


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',required=True)
    args=parser.parse_args()
    posts,truth=make_content_demo()
    with tempfile.TemporaryDirectory() as temp:
        started=time.perf_counter()
        encoder=SentenceEncoder(args.model,Path(temp)/'embeddings.sqlite3')
        load_seconds=time.perf_counter()-started
        started=time.perf_counter()
        cold=content_evidence(posts,'semantic',0,90*86400,encoder=encoder)
        cold_seconds=time.perf_counter()-started
        encoder.encoder.encode=lambda *a,**k: (_ for _ in ()).throw(AssertionError('Warm cache unexpectedly encoded text'))
        started=time.perf_counter()
        warm=content_evidence(posts,'semantic',0,90*86400,encoder=encoder)
        warm_seconds=time.perf_counter()-started
        assert len(cold['evidence'])==len(warm['evidence'])
        assert all(abs(a['similarity']-b['similarity'])<1e-9 for a,b in zip(cold['evidence'],warm['evidence']))
        predicted=relationship_pairs(warm['evidence'],3,70,14*86400)
        assert ('rewrite_A','rewrite_B') in [(p['a'],p['b']) for p in predicted], 'Expected miniature paraphrase fixture was missed'
        results=benchmark_content(posts,truth,methods=('semantic',),encoder=encoder)
        record={'status':'passed','model':encoder.metadata(),'runtime':{key:importlib.metadata.version(key) for key in ['sentence-transformers','torch','transformers','numpy']},
                'model_load_seconds':load_seconds,'cold_encode_and_collect_seconds':cold_seconds,
                'warm_collect_seconds':warm_seconds,'warm_cache_no_encoder_calls':True,
                'scored_witnesses':len(warm['evidence']),'evaluation':results,
                'limitations':'Fictional fixture only; no real-world accuracy claim. No network/model download during this validation.'}
        (ROOT/'benchmarks'/'semantic_validation.json').write_text(json.dumps(record,indent=2)+'\n')
        print(json.dumps({k:v for k,v in record.items() if k!='evaluation'},indent=2))

if __name__=='__main__':main()
