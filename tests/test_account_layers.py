"""Run the public offline engines under Node against source records with independent expectations."""
import json
from pathlib import Path
import subprocess
import unittest

from influence_observatory.accounts import account_bundle
from influence_observatory.ingest import import_dataset
from influence_observatory.observations import import_observations
from influence_observatory.narrative import analyze_narratives


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/account_demo"


class AccountLayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        posts = import_dataset([FIXTURE / "posts.jsonl"], namespace="civic", account_mode=True)
        narrative = analyze_narratives(posts.records, posts.manifest["dataset_fingerprint"])
        observations = import_observations([FIXTURE / "observations.jsonl"], namespace="civic")
        cls.bundle = account_bundle(posts, narrative, observations)

    def run_js(self, body, extra=""):
        code = """
            const fs = require('node:fs');
            const H = require('./influence_observatory/account_history.js');
            const E = require('./influence_observatory/account_engagement.js');
            const b = JSON.parse(fs.readFileSync(0, 'utf8'));
            const key = id => H.key('civic', id);
            const period = {start:'2026-05-01',end:'2026-05-08'};
            const h = H.history(b,period);
        """ + extra + "\n" + body
        run = subprocess.run(["node", "-e", code], input=json.dumps(self.bundle), text=True,
                             capture_output=True, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_received_measurement_cutoffs_and_account_net_decrease(self):
        data = self.run_js("""
            const early = E.summary(b,H.history(b,{...period,as_of:'2026-05-02'}),key('A'));
            const current = E.summary(b,h,key('A'));
            const late = E.summary(b,H.history(b,{...period,as_of:'2026-05-09'}),key('A'));
            const zero = E.summary(b,h,key('B'));
            console.log(JSON.stringify([early,current,late,zero]));
        """)
        self.assertEqual([d["received"]["measurements"][0]["value"] for d in data], [10, 15, 12, 0])
        self.assertEqual(data[1]["received"]["measurements"][0]["change"], 5)
        self.assertEqual(data[1]["account_metrics"][0]["change"], -3)
        self.assertEqual(data[1]["received"]["metrics"][0]["measured_posts"], 1)
        self.assertEqual(data[1]["received"]["metrics"][0]["period_posts"], 8)

    def test_action_time_and_repost_reconciliation(self):
        data = self.run_js("""
            const people=['P','Q','F'].map(id=>E.summary(b,h,key(id)).performed);
            console.log(JSON.stringify(people));
        """)
        self.assertEqual([(r["by_action"].get("like", 0), r["unknown_time_count"]) for r in data[:2]], [(2, 0), (2, 1)])
        reposts = [r for r in data[2]["actions"] if r["action"] == "repost"]
        self.assertEqual(len(reposts), 1)
        self.assertEqual(reposts[0]["post_ids"], ["civic:F04"])
        self.assertEqual(reposts[0]["observation_ids"], ["repost-f"])

    def test_missing_and_conflicting_latest_readings_do_not_fall_back(self):
        data = self.run_js("""
            const base = b.observations.find(o=>o.id==='count-a2');
            b.observations.push({...base,id:'other',observed_at:'2026-05-07T00:00:00Z',
              value:42,eligible:false,flags:['conflicting_id']});
            const conflict = E.summary(b,h,key('A')).received;
            b.observations.push({...base,id:'not-collected',observed_at:'2026-05-08T00:00:00Z',value:null});
            const missing = E.summary(b,h,key('A')).received;
            b.observations.push({...base,id:'before-post',observed_at:'2026-04-01T00:00:00Z',value:5000});
            const beforePost=E.summary(b,h,key('A')).received.before_publication;
            console.log(JSON.stringify([conflict,missing,beforePost]));
        """)
        self.assertEqual([r["measurements"][0]["status"] for r in data[:2]], ["conflict", "missing"])
        self.assertTrue(all(r["metrics"][0]["total"] is None for r in data[:2]))
        self.assertEqual(data[2], 1)

    def test_direct_and_derived_relations_exact_evidence(self):
        data = self.run_js("""
          const L=require('./influence_observatory/account_layers.js');
          const cfg={snapshot:key('may08'),threshold:0.2};
          const runs=['direct','shared_following','shared_followers'].map(layer=>L.run(b,h,{...cfg,layer}));
          const between=(run,a,c)=>run.edges.find(e=>e.source===key(a)&&e.target===key(c));
          console.log(JSON.stringify({out:between(runs[1],'A','B'),inc:between(runs[2],'A','B'),
            noAB:!between(runs[0],'A','B'),mutual:between(runs[0],'U','V').reciprocal,
            noLater:!L.snapshots(b,h).some(s=>s.id==='may10')}));
        """)
        self.assertEqual(data["out"]["score"], 1/3)
        self.assertEqual(data["inc"]["score"], 2/3)
        self.assertTrue(data["noAB"] and data["mutual"] and data["noLater"])
        self.assertEqual(data["out"]["intersection"], ['["civic","Y"]'])

    def test_behavioral_view_invariance_and_event_boundaries(self):
        data = self.run_js("""
          const L=require('./influence_observatory/account_layers.js');
          const clone={...b,run_id:'changed-follow-run',observations:b.observations.filter(o=>!['follow','list'].includes(o.kind))};
          const bare=H.history(clone,period);
          const equivalent = ['content','sharing','timing'].map(layer=>{
            const cfg={layer,threshold:0.1,min_events:2,window_seconds:120};
            return JSON.stringify(L.run(b,h,cfg)) === JSON.stringify(L.run(clone,bare,cfg));
          });
          const timing=seconds=>L.run(b,h,{layer:'timing',window_seconds:seconds,min_events:2});
          const pair=r=>r.edges.find(e=>e.source===key('P')&&e.target===key('Q'));
          const at=pair(timing(120));
          console.log(JSON.stringify({equivalent,short:!!pair(timing(119)),distinct:at.event_count,
            gaps:at.evidence.map(e=>e.gap_seconds),sameSchedule:timing(120).edges.some(e=>e.source===key('H')&&e.target===key('I'))}));
        """)
        self.assertEqual(data["equivalent"], [True, True, True])
        self.assertEqual(data["gaps"], [120]*3)
        self.assertEqual(data["distinct"], 3)
        self.assertFalse(data["short"] or data["sameSchedule"])

    def test_coarse_precision_and_positive_edge_budget(self):
        data = self.run_js("""
          const L=require('./influence_observatory/account_layers.js');
          const sample=h.records.find(r=>r.source_post_id==='P02');
          const changed={...b,records:b.records.map(p=>p.account_key===key('P')?{...p,timestamp_precision:'minute'}:p)};
          const timing=L.run(changed,H.history(changed,period),{layer:'timing',window_seconds:120});
          const dense={...b,observations:[],records:Array.from({length:725},(_,i)=>({...sample,
            post_id:'many:'+i,source_post_id:'many'+i,source_account_id:'many'+i,
            account_key:key('many'+i),canonical_url:'https://example.org/one'}))};
          const guarded=L.run(dense,H.history(dense,period),{layer:'sharing'});
          console.log(JSON.stringify([sample.timestamp_precision,timing.diagnostics.coarse_time_exclusions,
            timing.edges.some(e=>e.source===key('P')&&e.target===key('Q')),
            guarded.status,guarded.edges.length,guarded.population.length]));
        """)
        self.assertEqual(data[0], "second")
        self.assertGreaterEqual(data[1], 3)
        self.assertEqual(data[2:], [False, "limited", 0, 725])

    def test_comparison_distinguishes_sparse_or_empty_from_numeric_overlap(self):
        data = self.run_js("""
          const L=require('./influence_observatory/account_layers.js'), opts={layer:'shared_following',snapshot:key('may08')};
          const unknown=L.overlap(b,h,key('L'),key('A'),opts);
          const empty=L.overlap(b,h,key('solo'),key('B'),opts);
          const ok=L.overlap(b,h,key('A'),key('B'),opts);
          const stripped={...b,observations:b.observations.filter(r=>!(r.kind==='follow'&&r.snapshot_id==='may08'&&r.source_account_id==='A'&&r.target_account_id==='Y'))};
          const zero=L.overlap(stripped,H.history(stripped,period),key('A'),key('B'),opts);
          console.log(JSON.stringify([unknown.score,empty.score,ok.score,zero.score,zero.left_size,zero.right_size]));
        """)
        self.assertEqual(data, [None, None, 1/3, 0, 1, 2])

    def test_missing_snapshot_and_future_repost_author(self):
        data = self.run_js("""
          const L=require('./influence_observatory/account_layers.js');
          const onlyPosts={...b,observations:[],records:b.records.map(p=>p.source_post_id==='A01' ?
            {...p,timestamp:'2026-05-10T00:00:00Z'} : p)};
          const scope=H.history(onlyPosts,period);
          const pair=L.overlap(onlyPosts,scope,key('A'),key('B'),{snapshot:'absent'});
          const own=E.summary(onlyPosts,scope,key('F')).performed.actions;
          console.log(JSON.stringify([pair.score,pair.intersection,pair.evidence,
            own.find(a=>a.source_post_id==='F04').target_author_id]));
        """)
        self.assertEqual(data, [None, [], [], None])


if __name__ == "__main__":
    unittest.main()
