"""Test the public import/report contract and its shared offline analysis engine."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from influence_observatory.ingest import import_dataset
from influence_observatory.accounts import analyze_account_view
from influence_observatory.observations import import_observations
from influence_observatory.report import build_import_payload


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "data/account_demo"


class AccountHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = import_dataset([DEMO / "posts.jsonl"], namespace="civic", account_mode=True)
        obs = import_observations([DEMO / "observations.jsonl"], namespace="civic")
        cls.bundle = build_import_payload(cls.result, include_accounts=True, observations=obs,
                                          run_references=False, methods=["normalized"])["accounts"]

    def js(self, body):
        source = "const fs=require('node:fs'), A=require('./influence_observatory/account_history.js');\n"
        source += "const b=JSON.parse(fs.readFileSync(0,'utf8'));\n" + body
        result = subprocess.run(["node", "-e", source], input=json.dumps(self.bundle), text=True,
                                capture_output=True, cwd=ROOT, check=True)
        return json.loads(result.stdout)

    def test_calendar_scope_namespaces_and_inventory(self):
        values = self.js("""
          const h=A.history(b,{start:'2026-05-01',end:'2026-05-08'});
          const other=A.history(b,{start:'2030-01-01',end:'2030-01-02'});
          console.log(JSON.stringify({people:h.directory.filter(a=>a.id==='A'),empty:other.records.length,
            end:h.scope.end,dated:h.records.map(r=>r.source_post_id),undated:h.undated.map(r=>r.source_post_id),
            future:h.observations.filter(o=>A.instant(o.observed_at)>h.scope.as_of).length}));
        """)
        self.assertEqual(sorted(a["period_count"] for a in values["people"]), [1, 8])
        self.assertEqual(values["people"][0]["display_name"], values["people"][1]["display_name"])
        self.assertIn("U01", values["dated"])
        self.assertNotIn("OLD", values["dated"])
        self.assertEqual(values["undated"], ["UNKNOWN"])
        self.assertEqual(values["end"], "2026-05-08T23:59:59.999999Z")
        self.assertEqual((values["empty"], values["future"]), (0, 0))

    def test_explicit_offsets_and_microsecond_precision(self):
        bounds = self.js("""console.log(JSON.stringify([A.instant('2026-05-01T00:00:00.000001+07:00'),
                           A.instant('2026-05-01',true)]));""")
        self.assertEqual(bounds, ["2026-04-30T17:00:00.000001Z", "2026-05-01T23:59:59.999999Z"])

    def test_duplicate_platform_ids_and_link_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.jsonl"
            base = {"account_id":"a","post_id":"1","timestamp":"2026-01-01T01:00:00Z","language":"en","text":"First source"}
            rows = [base, {**base, "platform_namespace":"second","text":"Second source"},
                    {**base,"post_id":"2","reply_to":"1","text":"Reply in first namespace"}]
            path.write_text("".join(json.dumps(r)+"\n" for r in rows))
            result = import_dataset([path], account_mode=True)
            self.assertEqual(len(result.posts), 3)
            self.assertEqual(len({p.account_id for p in result.posts}), 2)
            run = build_import_payload(result, include_accounts=True, methods=["normalized"], run_references=False)["accounts"]
            reply = next(r for r in run["records"] if r["post_id"] == "import:2")
            self.assertEqual(reply["analysis"]["context"]["linked_context"]["reply_to"]["text"], "First source")

    def test_identical_distributions_keep_sequence_and_half_period_evidence(self):
        observed = self.js("""
          const results=[];
          for (const [start,end] of [['2026-05-01','2026-05-08'],['2026-05-01','2026-05-04'],['2026-05-05','2026-05-08']]) {
            const h=A.history(b,{start,end});
            results.push(['A','B'].map(name=>{
              const p=A.profile(b,h,A.key('civic',name));
              return {order:p.sequence.map(x=>x.label==='support'?'S':'O').join(''),changes:p.transitions[0].changes,
                evidence:p.sequence.map(s=>s.post_id),rate:p.rate.posts_per_calendar_day};
            }));
          }
          console.log(JSON.stringify(results));
        """)
        self.assertEqual([[p['order'] for p in pair] for pair in observed],
                         [['SSSSOOOO','SOSOSOSO'],['SSSS','SOSO'],['OOOO','SOSO']])
        self.assertEqual([p['changes'] for p in observed[0]], [1,7])
        self.assertEqual(observed[2][0]['evidence'], ['civic:A05','civic:A06','civic:A07','civic:A08'])
        self.assertEqual(observed[0][0]['rate'], 1)

    def test_annotation_revision_and_summary_invariance(self):
        observed = self.js("""
          const h=A.history(b,{start:'2026-05-01',end:'2026-05-08'}),k=A.key('civic','A');
          const raw=A.profile(b,h,k),item=raw.sequence[0];
          const events=[{id:'test-decision',kind:'stance',owner:item.post_id,item:item.id,action:'correct',value:'opposition'}];
          const reviewed=A.profile(b,h,k,{basis:'reviewed',events});
          const compare1=A.compare(raw,raw);
          raw.summary='Different presentation';
          console.log(JSON.stringify([raw.sequence[0].label,reviewed.sequence[0].label,reviewed.transitions[0].changes,
            JSON.stringify(compare1)===JSON.stringify(A.compare(raw,raw)),raw.annotation_revision!==reviewed.annotation_revision]));
        """)
        self.assertEqual(observed, ['support','opposition',2, True, True])

    def test_enabling_accounts_preserves_existing_narrative_reviews(self):
        path = ROOT / 'data/park_policy.jsonl'
        args = dict(methods=['normalized'], run_references=False)
        legacy = build_import_payload(import_dataset([path], namespace='park'), **args)
        workspace = build_import_payload(import_dataset([path], namespace='park',account_mode=True),
                                         include_accounts=True, **args)
        self.assertEqual(legacy['narrative']['run_id'],workspace['narrative']['run_id'])
        self.assertEqual(legacy['analyses'],workspace['analyses'])

    def test_portable_comparison_includes_layers_and_evidence_for_both_cutoffs(self):
        scope = {'start': '2026-05-01', 'end': '2026-05-08'}
        query = {'account': ['civic', 'A'], 'period': scope,
                 'compare': {'account': ['civic', 'B'], 'layers': True}}
        result = analyze_account_view(self.bundle, query)
        layers = result['comparison']['layers']
        self.assertEqual(set(layers['memberships']), {'content','sharing','timing','shared_following','shared_followers'})
        self.assertAlmostEqual(layers['neighbors']['shared_following']['score'], 1/3)
        self.assertAlmostEqual(layers['neighbors']['shared_followers']['score'], 2/3)
        self.assertIn('civic:B08', {r['post_id'] for r in result['evidence']['records']})
        query['compare']['period'] = {**scope, 'as_of': '2026-05-07'}
        earlier = analyze_account_view(self.bundle, query)
        self.assertIsNone(earlier['comparison']['layers']['neighbors']['shared_following']['score'])
