from collections import Counter
from dataclasses import replace
from datetime import timedelta
from itertools import combinations
from pathlib import Path
import json
import math
import random
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from influence_observatory.core import Post, parse_timestamp, evaluate_pairs
from influence_observatory.content import (normalize_text, tokenize, tfidf_vectors, similarity_score,
    content_evidence, relationship_pairs, distinct_matches, sensitivity_grid)
from influence_observatory.semantic import cached_vectors, unit_vector, SentenceEncoder, SemanticUnavailable
from influence_observatory.demo import make_content_demo
from influence_observatory.experiments import content_null, shuffle_in_blocks, benchmark_content
from influence_observatory.report import build_payload, render_html

BASE = parse_timestamp('2026-01-01T00:00:00Z')
ROOT = Path(__file__).resolve().parents[1]

def post(pid, author, seconds, text):
    return Post(pid, author, BASE+timedelta(seconds=seconds), text)


def event(left, right, score=100, delta=0):
    return {'a':'A','b':'B','event_a':left,'event_b':right,'post_a':left,'post_b':right,
            'time_a':0,'time_b':delta,'delta_seconds':delta,'similarity':score,'method':'jaccard'}


class SimilarityTests(unittest.TestCase):
    def test_exact_and_normalized_are_distinct(self):
        rows=[post('a','A',0,'Ｆｏｏ  BAR'),post('b','B',1,'foo bar')]
        self.assertFalse(content_evidence(rows,'exact')['evidence'])
        self.assertEqual(len(content_evidence(rows,'normalized')['evidence']),1)
        self.assertEqual(normalize_text('ＣＡＦÉ\n DÉJÀ'),'café déjà')

    def test_jaccard_by_hand(self):
        self.assertAlmostEqual(similarity_score({'a','b'},{'b','c'},'jaccard'),100/3)
        self.assertEqual(similarity_score(set(),set(),'jaccard'),0)
        self.assertEqual(tokenize('Café, HELLO_42!'),['café','hello','42'])

    def test_tfidf_by_hand(self):
        a,b,c=tfidf_vectors(['red red blue','blue green',''])
        idf=1+math.log(4/2);common=1+math.log(4/3)
        expected=common**2/math.sqrt(4*idf**2+common**2)/math.sqrt(idf**2+common**2)*100
        self.assertAlmostEqual(similarity_score(a,b,'tfidf'),expected)
        self.assertEqual(c,{})
        self.assertEqual(similarity_score(a,a,'tfidf'),100)

    def test_zero_threshold_keeps_nonoverlap_but_not_blank_text(self):
        rows=[post('a','A',0,'red'),post('b','B',1,'blue'),post('c','C',2,' ')]
        self.assertEqual(len(content_evidence(rows,'jaccard',0)['evidence']),1)
        self.assertEqual(content_evidence(rows,'jaccard',.001)['evidence'],[])

    def test_index_agrees_with_exhaustive_oracle(self):
        rng=random.Random(5)
        rows=[post(str(i),str(i%4),rng.randrange(300),' '.join(rng.sample(['a','b','c','d','e','f'],rng.randint(1,4)))) for i in range(30)]
        for method in ('exact','normalized','jaccard','tfidf'):
            prepared=([p.text for p in rows] if method=='exact' else [normalize_text(p.text) for p in rows] if method=='normalized' else
                      [set(tokenize(p.text)) for p in rows] if method=='jaccard' else tfidf_vectors([p.text for p in rows]))
            for threshold in (0,30,70,100):
                for window in (0,1,60,300):
                    expected={}
                    for i,j in combinations(range(len(rows)),2):
                        delta=abs((rows[i].timestamp-rows[j].timestamp).total_seconds())
                        if method == 'jaccard':
                            left, right = prepared[i], prepared[j]
                            score = 100 * len(left & right) / len(left | right)
                        else:
                            score=similarity_score(prepared[i],prepared[j],method)
                        if rows[i].account_id==rows[j].account_id or delta>window: continue
                        if method in ('exact','normalized') and score!=100:continue
                        if score>=threshold:expected[frozenset((rows[i].post_id,rows[j].post_id))]=score
                    actual=content_evidence(rows,method,threshold,window)['evidence']
                    found={frozenset((e['post_a'],e['post_b'])):e['similarity'] for e in actual}
                    self.assertEqual(set(expected),set(found),(method,threshold,window))
                    for k in expected:self.assertAlmostEqual(expected[k],found[k])

    def test_inverted_index_reduces_comparisons(self):
        rows=[post(str(i),str(i),0,f'unique{i}') for i in range(100)]
        self.assertEqual(content_evidence(rows,'jaccard',1)['comparisons'],0)
        self.assertEqual(content_evidence(rows,'jaccard',0)['comparisons'],4950)

    def test_author_changes_and_eviction_preserve_order_and_inclusive_limit(self):
        rows = [post(pid, author, t, 'Ｆｏｏ bar' if author == 'A' else 'foo BAR')
                for pid, author, t in [('a', 'A', 0), ('b', 'A', 0), ('c', 'B', 2),
                                       ('d', 'B', 3), ('e', 'B', 5), ('f', 'A', 5)]]
        for method, floor in [('jaccard', 0), ('jaccard', 100), ('normalized', 100), ('tfidf', 0)]:
            with self.subTest(method=method, floor=floor):
                result = content_evidence(reversed(rows), method, floor, 2, comparison_limit=4)
                self.assertEqual(result['comparisons'], 4)
                self.assertEqual([(e['post_a'], e['post_b']) for e in result['evidence']],
                                 [('a', 'c'), ('b', 'c'), ('f', 'd'), ('f', 'e')])
                with self.assertRaisesRegex(ValueError, f'{method} .*candidate 4 .*per-call limit of 3') as failure:
                    content_evidence(rows, method, floor, 2, comparison_limit=3)
                self.assertEqual('--min-similarity' in str(failure.exception), floor == 0)

    def test_fixed_reference_guard_identifies_independent_window(self):
        rows = [replace(post(str(i), str(i), i, 'foo'), url='https://example.org/') for i in range(2)]
        with self.assertRaisesRegex(ValueError, 'shared url .*300s.*per-call limit of 0.*--skip-references'):
            build_payload(rows, max_window_seconds=0, comparison_limit=0)


class TemporalAndEventTests(unittest.TestCase):
    def test_inclusive_window_and_period_boundaries(self):
        rows=[post('a','A',0,'red blue'),post('b','B',90*86400,'red blue')]
        ev=content_evidence(rows,'normalized',100,90*86400)['evidence']
        self.assertEqual(len(ev),1)
        self.assertEqual(content_evidence(rows,'normalized',100,90*86400-.001)['evidence'],[])
        self.assertEqual(len(relationship_pairs(ev,1,100,90*86400,rows[0].timestamp,rows[1].timestamp)),1)
        self.assertEqual(relationship_pairs(ev,1,100,90*86400,rows[0].timestamp+timedelta(microseconds=1)),[])

    def test_custom_gap_over_90_days(self):
        rows=[post('a','A',0,'red blue'),post('b','B',100*86400,'red blue')]
        self.assertEqual(content_evidence(rows,'normalized')['evidence'],[])
        self.assertEqual(len(content_evidence(rows,'normalized',100,100*86400)['evidence']),1)

    def test_alternative_witness_survives_narrower_dates(self):
        rows=[post('a1','A',0,'red'),post('b1','B',1,'red'),post('a2','A',100,'red'),post('b2','B',110,'red')]
        broad=content_evidence(rows,'normalized',100,120)['evidence']
        narrower=relationship_pairs(broad,1,100,20,BASE+timedelta(seconds=99))
        self.assertEqual(narrower[0]['evidence'][0]['post_a'],'a2')
        self.assertEqual(narrower[0]['evidence'][0]['post_b'],'b2')
        self.assertEqual(narrower,relationship_pairs(content_evidence(rows,'normalized',100,20,start=BASE+timedelta(seconds=99))['evidence'],1,100,20))

    def test_similarity_range_selects_eligible_witnesses_before_matching(self):
        perfect=event('source','copy',100)
        near=event('source','variant',99.99999)
        boundary=event('other','summary',75)
        source=[perfect,near,boundary]
        def witnesses(upper, include_upper=True):
            result=relationship_pairs(source,1,75,max_similarity=upper,include_maximum=include_upper)
            return set(e['post_b'] for edge in result for e in edge['evidence'])
        self.assertEqual(witnesses(100),{'copy','summary'})
        self.assertEqual(witnesses(100,False),{'variant','summary'})
        self.assertEqual(witnesses(99.99999),{'variant','summary'})
        self.assertEqual(witnesses(99.99999,False),{'summary'})
        self.assertEqual(witnesses(75),{'summary'})
        self.assertEqual(witnesses(75,False),set())
        for invalid in (74,101,float('nan'),True):
            with self.subTest(upper=invalid), self.assertRaises(ValueError):
                witnesses(invalid)
        with self.assertRaises(ValueError):
            witnesses(100,'false')

    def test_reposts_and_one_to_many_do_not_inflate(self):
        rows=[post(f'a{i}','A',i,'The same announcement') for i in range(10)]+[post(f'b{i}','B',i,'The same announcement') for i in range(10)]
        ev=content_evidence(rows,'jaccard',70)['evidence']
        self.assertEqual(len(ev),100)
        self.assertEqual(relationship_pairs(ev,1)[0]['matching_events'],1)
        self.assertEqual(relationship_pairs(ev,2),[])
        self.assertEqual(len(distinct_matches([event('a','b'),event('a','c')])),1)

    def test_augmenting_path_avoids_greedy_undercount(self):
        rows=[event('a','x',100),event('a','y',90),event('b','x',80)]
        self.assertEqual(len(distinct_matches(rows)),2)
        self.assertEqual(distinct_matches(rows),distinct_matches(list(reversed(rows))))

    def test_matching_against_exhaustive_subsets(self):
        rng=random.Random(9)
        for _ in range(30):
            rows=[event(a,b,rng.randrange(50,101)) for a in 'abc' for b in 'xyz' if rng.random()<.5]
            best=0
            for mask in range(1<<len(rows)):
                sub=[e for i,e in enumerate(rows) if mask>>i&1]
                if len({e['event_a'] for e in sub})==len({e['event_b'] for e in sub})==len(sub):best=max(best,len(sub))
            self.assertEqual(len(distinct_matches(rows)),best)

    def test_tfidf_scope_frozen_before_period_filtering(self):
        rows=[post('a','A',0,'red red'),post('b','B',100,'red blue'),post('c','C',110,'red green')]
        all_ev=content_evidence(rows,'tfidf',0,200)['evidence']
        cut=content_evidence(rows,'tfidf',0,200,start=rows[1].timestamp)['evidence']
        self.assertEqual(cut,[e for e in all_ev if min(e['time_a'],e['time_b'])>=rows[1].timestamp.timestamp()])

    def test_invalid_settings_and_explicit_guard(self):
        for val in (-1,float('nan'),float('inf'),True):
            with self.assertRaises(ValueError):content_evidence([],window_seconds=val)
        for val in (-1,101,float('nan'),True):
            with self.assertRaises(ValueError):content_evidence([],min_similarity=val)
        for val in (0,1.5,True):
            with self.assertRaises(ValueError):relationship_pairs([],min_events=val)
        with self.assertRaises(ValueError):content_evidence([],start='2026-02-01T00:00:00Z',end='2026-01-01T00:00:00Z')
        with self.assertRaises(ValueError):content_evidence([],method='stance')
        with self.assertRaises(ValueError):content_evidence([post('a','A',0,'red'),post('a','B',0,'red')])
        with self.assertRaisesRegex(ValueError,'Too many'):
            content_evidence([post('a','A',0,'red'),post('b','B',0,'red')],comparison_limit=0)


class SemanticTests(unittest.TestCase):
    def test_cache_hits_invalidation_and_duplicates(self):
        calls=[]
        def encode(rows):
            calls.append(rows);return [[3,4] for _ in rows]
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'cache.sqlite3'
            self.assertEqual(cached_vectors(['a','a','b'],encode,path,'model1'),[[.6,.8]]*3)
            cached_vectors(['a'],encode,path,'model1')
            self.assertEqual(len(calls),1)
            cached_vectors(['a'],encode,path,'model2')
            self.assertEqual(len(calls),2)
            self.assertEqual(calls[0],['a','b'])

    def test_invalid_embeddings_fail(self):
        for row in ([],[0,0],[float('nan'),1],[float('inf')]):
            with self.assertRaises(ValueError):unit_vector(row)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):cached_vectors(['a','b'],lambda x:[[1,0]],Path(d)/'cache','m')
            with self.assertRaises(ValueError):cached_vectors(['a','b'],lambda x:[[1,0],[1]],Path(d)/'cache','m')

    def test_optional_dependency_fails_explicitly_and_lexical_survives(self):
        with patch.dict('sys.modules',{'sentence_transformers':None}):
            with self.assertRaises(SemanticUnavailable):SentenceEncoder('example/model',revision='a'*40)
        self.assertEqual(content_evidence([],method='jaccard')['evidence'],[])
        with self.assertRaises(ValueError):content_evidence([],method='semantic')
        with self.assertRaises(ValueError):SentenceEncoder('example/model')
        with self.assertRaises(ValueError):SentenceEncoder('example/model',revision='main')

    def test_semantic_candidates_do_not_require_lexical_overlap(self):
        class Encoder:
            def encode(self,texts):return [[1,0],[.8,.6],[-1,0]]
        rows=[post('a','A',0,'feline'),post('b','B',1,'cat'),post('c','C',2,'unrelated')]
        ev=content_evidence(rows,'semantic',75,60,encoder=Encoder())['evidence']
        self.assertEqual(len(ev),1)
        self.assertEqual(ev[0]['similarity'],80)
        self.assertEqual(similarity_score([1,0],[-1,0],'semantic'),0)


class EvaluationAndExportTests(unittest.TestCase):
    def test_fixture_separation_and_counterexamples(self):
        posts,truth=make_content_demo()
        self.assertEqual((posts,truth),make_content_demo())
        self.assertEqual(set(posts[0].__dict__),{'post_id','account_id','timestamp','text','url'})
        self.assertEqual(len(truth['scenarios']),8)
        ev=content_evidence(posts,'jaccard',70,14*86400)['evidence']
        pairs=relationship_pairs(ev,3,70,14*86400)
        self.assertGreater(evaluate_pairs(pairs,truth)['false_positive_pairs'],0)
        self.assertNotIn(('repost_A','repost_B'),[(p['a'],p['b']) for p in pairs])

    def test_shuffle_preserves_block_counts_and_is_reproducible(self):
        posts,_=make_content_demo()
        changed=shuffle_in_blocks(posts,7)
        key=lambda p:(int(p.timestamp.timestamp())//(7*86400),p.account_id)
        self.assertEqual(Counter(map(key,posts)),Counter(map(key,changed)))
        self.assertEqual(changed,shuffle_in_blocks(posts,7))
        self.assertEqual([(p.post_id,p.text,p.timestamp) for p in posts],[(p.post_id,p.text,p.timestamp) for p in changed])
        self.assertEqual(content_null(posts,repeats=2),content_null(posts,repeats=2))

    def test_export_scope_and_safety(self):
        posts,_=make_content_demo()
        payload=build_payload(posts,repeats=1,minimum_similarity=0)
        self.assertEqual(payload['schema_version'],4)
        self.assertEqual(payload['scope']['minimum_similarity'],0)
        self.assertEqual(payload['scope']['max_window_seconds'],90*86400)
        self.assertNotIn('ground_truth',payload)
        self.assertNotIn('semantic',payload['analyses'])
        html=render_html(payload)
        self.assertNotIn('__OBSERVATORY_SCORER__',html)
        self.assertIn('Parameter sensitivity',html)
        with self.assertRaises(ValueError):build_payload([])

    def test_js_python_full_witness_parity(self):
        posts,_=make_content_demo()
        posts += [post('unicode1','😀',1,'library'),post('unicode2','\ue000',2,'library')]
        cases=[];expected=[]
        for method in ('url','exact','normalized','jaccard','tfidf'):
            ev=content_evidence(posts,method,0,100*86400)['evidence']
            for threshold in (0,50,70,100):
                for window in (0,60,14*86400,100*86400):
                    for minimum in (1,3):
                        cases.append([ev,minimum,threshold,window,None,None])
                        expected.append(relationship_pairs(ev,minimum,threshold,window))
            start=BASE+timedelta(days=50)
            cases.append([ev,1,70,14*86400,start.timestamp(),None])
            expected.append(relationship_pairs(ev,1,70,14*86400,start=start))
        # A near-perfect raw score may round to 100 in the readout. The upper
        # bound should select by the original score in both implementations.
        ev=[event('source','copy',100),event('source','variant',99.99999)]
        for upper,inclusive in ((100,True),(100,False),(99.99999,True),(99.99999,False)):
            cases.append([ev,1,70,60,None,None,upper,inclusive])
            expected.append(relationship_pairs(ev,1,70,60,max_similarity=upper,include_maximum=inclusive))
        script="const fs=require('fs'),o=require('./influence_observatory/relationships.js'); process.stdout.write(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(c=>o.relationships(...c))));"
        proc=subprocess.run(['node','-e',script],input=json.dumps(cases),capture_output=True,text=True,cwd=ROOT,check=True)
        self.assertEqual(json.loads(proc.stdout),expected)


if __name__=='__main__':unittest.main()
