"""Independent scenario and boundary checks on the live offline pair workflow."""
from pathlib import Path
import json
import tempfile
import unittest

from influence_observatory.accounts import analyze_account_view
from influence_observatory.ingest import import_dataset
from influence_observatory.report import build_import_payload


ROOT = Path(__file__).resolve().parents[1]


class StatementPairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r=import_dataset([ROOT/'data/account_demo/posts.jsonl'], namespace='civic', account_mode=True)
        cls.b=build_import_payload(r,include_accounts=True,methods=['normalized'],run_references=False)['accounts']

    def query(self, actor, opts=True, basis='predicted', review=None):
        return analyze_account_view(self.b,{'account':['civic',actor],'experimental':opts,
          'period':{'start':'2026-05-01','end':'2026-05-08'},'basis':basis,'review':review})['contradictions']

    def test_fixed_reference_correction_scope_and_unattributed_control(self):
        for actor, expected in [('C','comparable_opposition'),('E','changed_or_corrected'),('K','different_scope'),('T','different_scope')]:
            result=self.query(actor)
            self.assertTrue(result['experimental'])
            self.assertEqual([p['relation'] for p in result['pairs']],[expected])
            pair=result['pairs'][0]
            self.assertLess(pair['left']['timestamp'],pair['right']['timestamp'])
            for side in [pair['left'],pair['right']]:
                source=next(r for r in self.b['records'] if r['post_id']==side['post_id'])
                e=side['evidence']
                self.assertEqual(source['text'][e['start']:e['end']],e['text'])
                self.assertEqual(side['source_hash'],source['source_hash'])
        self.assertFalse(any(p['relation']=='comparable_opposition' for p in self.query('F')['pairs']))
        self.assertFalse(any(p['relation']=='comparable_opposition' for p in self.query('B')['pairs']))

    def test_source_order_budget_disabled_and_empty(self):
        baseline=self.query('A')
        self.assertEqual(baseline['coverage']['possible_within_target'],28)
        reversed_bundle={**self.b, 'records':list(reversed(self.b['records']))}
        reverse=analyze_account_view(reversed_bundle,{'account':['civic','A'],'experimental':True,
          'period':{'start':'2026-05-01','end':'2026-05-08'}})['contradictions']
        self.assertEqual(reverse,baseline)
        limited=self.query('A',{'lookback':2,'max_pairs':3})
        self.assertEqual((limited['status'],limited['coverage']['evaluated'],limited['coverage']['over_budget']),('limited',3,10))
        self.assertEqual(limited['coverage']['outside_lookback'],15)
        self.assertEqual(self.query('C',False)['coverage'],None)
        disabled=analyze_account_view({**self.b,'experimental_enabled':False},{'account':['civic','C'],'experimental':True})
        self.assertEqual(disabled['contradictions']['status'],'disabled')
        self.assertEqual(self.query('radio')['pairs'],[])

    def test_matching_publication_times_need_precision_or_a_fixed_reference(self):
        cases = [
            ('day', '2026-05-02', '2026-05-02', '', 'insufficient_context', ['day', 'day']),
            ('minute', '2026-05-02T12:00Z', '2026-05-02T12:00:00Z', '', 'insufficient_context', ['minute', 'second']),
            ('second', '2026-05-02T12:00:00Z', '2026-05-02T19:00:00+07:00', '', 'comparable_opposition', ['second', 'second']),
            ('hearing', '2026-05-02', '2026-05-02', ' for the May 9 hearing', 'comparable_opposition', ['day', 'day']),
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'precision.jsonl'
            rows = []
            for actor, left, right, qualifier, _, _ in cases:
                for stance, stamp in [('support', left), ('oppose', right)]:
                    rows.append({'post_id':actor + stance, 'account_id':actor, 'timestamp':stamp,
                                 'language':'en', 'post_type':'original', 'text':f'I {stance} the park closure{qualifier}.'})
            path.write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
            result = import_dataset([path], namespace='civic', account_mode=True, assume_timezone='UTC')
            bundle = build_import_payload(result, include_accounts=True, methods=['normalized'], run_references=False)['accounts']
        for actor, _, _, _, expected, precisions in cases:
            with self.subTest(actor=actor):
                search = analyze_account_view(bundle, {'account':['civic',actor], 'experimental':True})['contradictions']
                self.assertEqual(search['maturity'], 'Experimental')
                pair, = search['pairs']
                self.assertEqual(pair['relation'], expected)
                self.assertEqual(sorted([pair['left']['timestamp_precision'], pair['right']['timestamp_precision']]), precisions)
                if expected == 'insufficient_context':
                    self.assertIn('precision', pair['reason'])

    def test_reviewed_stance_recomputes_relation_and_stale_id(self):
        pair=self.query('C')['pairs'][0]
        event={'id':'edit-1','at':'2026-06-01T12:00:00Z','reviewer':'analyst','kind':'stance','owner':pair['right']['post_id'],
               'item':pair['right']['annotation_id'],'action':'correct','value':'support'}
        session={'format':'influence-observatory/narrative-review/1','run_id':self.b['narrative']['run_id'],
                 'analysis_schema':self.b['narrative']['schema_version'],'dataset_fingerprint':self.b['dataset_fingerprint'],'events':[event]}
        reviewed=self.query('C',basis='reviewed',review=session)['pairs'][0]
        self.assertEqual(reviewed['relation'],'compatible')
        self.assertNotEqual(reviewed['id'],pair['id'])
        self.assertEqual(reviewed['right']['original_annotation']['label'],'opposition')
        with self.assertRaisesRegex(ValueError,'different source'):
            self.query('C',basis='reviewed',review={**session,'run_id':'wrong'})
