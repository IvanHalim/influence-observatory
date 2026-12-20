"""Exercise the same snapshot and claim engine in the browser report and Node."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from influence_observatory.bundle import load_bundle
from influence_observatory.content import relationship_pairs
from influence_observatory.ingest import import_dataset
from influence_observatory.report import build_import_payload

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "data/community_demo"
EXPECTED = json.loads((ROOT / "tests/fixtures/community_expected.json").read_text(encoding="utf-8"))


def study(body, payload):
    source = """
    const C=require('./influence_observatory/communities.js');
    const p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
    const A=p.accounts, N=A.narrative;
    const at='2026-07-02T00:00:00Z', reviewer='Fixture reader';
    const session=(...events)=>({format:'influence-observatory/narrative-review/1',
      analysis_schema:N.schema_version,run_id:N.run_id,dataset_fingerprint:A.dataset_fingerprint,events});
    const result=(()=>{""" + body + """})();
    console.log(JSON.stringify(result));"""
    process = subprocess.run(["node", "-e", source], cwd=ROOT, text=True, input=json.dumps(payload),
                             capture_output=True, timeout=30)
    if process.returncode:
        raise AssertionError(process.stderr)
    return json.loads(process.stdout)


class CommunityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, obs = load_bundle(DEMO / "manifest.json")
        cls.payload = build_import_payload(rows, include_accounts=True, observations=obs, run_references=False,
                                           methods=["normalized", "jaccard", "url"])
        cls.result = study("return C.analyze(p)", cls.payload)

    def test_expected_groups_and_observation_gaps(self):
        frames = self.result["snapshots"]
        self.assertEqual([["".join(json.loads(m)[1] for m in g["members"]) for g in w["groups"]]
                          for w in frames], EXPECTED["town_groups"])
        self.assertIn('["radio","A"]', frames[0]["isolates"])
        self.assertEqual(len(frames[3]["inactive"]), 9)
        self.assertEqual(frames[3]["coverage"]["eligible"], 0)
        self.assertEqual(len(frames[3]["coverage"]["declared_gaps"]), 1)
        self.assertEqual(self.result["coverage"]["missing_context"], 1)
        for w in frames:
            active = {a["account_key"]: a["posts"] for a in w["activity"]}
            self.assertEqual(len(w["inactive"]) + len(active), 9)
            self.assertEqual(sum(active.values()), w["coverage"]["eligible"])
            for g in w["groups"]:
                self.assertEqual(sum(active[m] for m in g["members"]), g["posts"])
                self.assertEqual(len(g["post_ids"]), g["posts"])
                for edge in g["edges"]:
                    self.assertTrue({edge["a"], edge["b"]}.issubset(g["members"]))
                    self.assertEqual(len(edge["evidence"]), edge["matching_events"])
        self.assertTrue(all("disappearance" in g["events"] for g in frames[2]["groups"]))
        self.assertTrue(all("emergence" in g["events"] for g in frames[4]["groups"]))

    def test_adjacent_overlaps_preserve_ties_and_thresholds(self):
        rows = self.result["lineage"]
        self.assertEqual(Counter(l["events"][0] for l in rows), {"split": 2, "merge": 2, "continuation": 4})
        for row in rows:
            self.assertEqual((row["shared"], len(row["members"])), (2, 2))
            event = row["events"][0]
            self.assertEqual(row["jaccard"], 1 if event == "continuation" else 0.5)
            self.assertEqual(row["parent_fraction"], 0.5 if event == "split" else 1)
            self.assertEqual(row["child_fraction"], 0.5 if event == "merge" else 1)
        self.assertEqual(study("""return [{overlap:0.5},{overlap:0.51},{shared:3}]
            .map(s=>C.analyze(p,s).lineage.length)""", self.payload), [8, 4, 0])

    def test_edges_agree_with_python_matching_oracle(self):
        for method in ("normalized", "jaccard", "url"):
            result = study("return C.analyze(p,{method:'" + method + "'})", self.payload)
            for w in result["snapshots"]:
                oracle = relationship_pairs(self.payload["analyses"][method]["evidence"], 2, 70, 3600,
                                            start=datetime.fromisoformat(w["start"]).replace(tzinfo=timezone.utc),
                                            end=datetime.fromisoformat(w["end"]+"T23:59:59.999999+00:00"))
                actual = [edge for g in w["groups"] for edge in g["edges"]]
                self.assertCountEqual([e["evidence"] for e in actual], [e["evidence"] for e in oracle])

    def test_partition_precedes_matching_with_microsecond_boundaries(self):
        rows = [{"post_id": str(i), "account_id": actor, "timestamp": timestamp, "text": "Same notice",
                 "language": "en"} for i, (actor, timestamp) in enumerate([
                     ("A", "2026-01-01T23:59:59.999999Z"), ("B", "2026-01-01T23:59:59Z"),
                     ("A", "2026-01-02T07:00:00+07:00"), ("B", "2026-01-02T00:00:01Z"),
                     ("C", "2026-01-03T00:00:00Z")])]
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / "rows.jsonl"
            src.write_text("".join(json.dumps(r)+"\n" for r in rows))
            payload = build_import_payload(import_dataset([src]), include_accounts=True, run_references=False,
                                           methods=["normalized"])
        result = study("return C.analyze(p,{days:1,minimum:1,end:'2026-01-02'})", payload)
        self.assertEqual(result["coverage"]["outside"], 1)
        self.assertEqual([w["coverage"]["eligible"] for w in result["snapshots"]], [2, 2])
        self.assertEqual([w["groups"][0]["edges"][0]["matching_events"] for w in result["snapshots"]], [1, 1])
        self.assertEqual(result["candidates"], 2)
        self.assertEqual(len(result["lineage"]), 1)

    def test_analytical_identity_and_cache_invalidation(self):
        values = study("""
        const original=C.analyze(p);
        p.community={settings:{platform:'town'}};
        const town=C.analyze(p);
        const again=C.analyze(p,{platform:''});
        const predicted=C.analyze(p,{platform:'',basis:'predicted'});
        p.analyses.normalized.evidence=[];
        const noEdges=C.analyze(p,{platform:''});
        return [original.run_id===again.run_id,original.run_id!==town.run_id,town.coverage.accounts,
          original.graph_id===predicted.graph_id,original.run_id!==predicted.run_id,
          original.graph_id!==noEdges.graph_id,noEdges.snapshots.every(w=>!w.groups.length)];
        """, self.payload)
        self.assertEqual(values, [True, True, 8, True, True, True, True])

    def test_explicit_proposition_review_retains_voice_and_opposition(self):
        approved, predicted, unlinked = study("""
        const base=C.analyze(p);
        let links=C.emptyLinks(p);
        const picks=base.occurrences.filter(o=>o.post_id.startsWith('town:park-') && o.voice!=='unknown');
        for(const o of picks) links=C.assign(links,o,'Close the park',reviewer,at);
        const reviewed=C.analyze(p,{},null,links);
        const auto=C.analyze(p,{basis:'predicted'},null,links);
        links=C.assign(links,picks[0],null,reviewer,at);
        return [reviewed,auto,C.analyze(p,{},null,links)];
        """, self.payload)
        items = [o for o in approved["occurrences"] if o["confirmed"]]
        self.assertEqual([o["voice"] for o in items], ["author", "author", "author", "reported"])
        self.assertEqual([o["label"] for o in items], ["support", "support", "opposition", "support"])
        self.assertEqual([o["snapshot"] for o in items], [0, 1, 2, 2])
        self.assertEqual(items[-1]["evidence"]["field"], "quoted_text")
        self.assertEqual(items[1]["relations"][0]["type"], "reply")
        self.assertEqual(items[2]["relations"], [])
        self.assertEqual(items[3]["relations"][0]["type"], "quote")
        self.assertTrue(all(o["voice"] != "author" for o in approved["occurrences"] if o["post_id"]=="town:notice"))
        self.assertEqual(approved["coverage"]["reviewed"], 4)
        self.assertEqual(approved["claims"], [{"name": "Close the park", "accounts": 4, "posts": 4,
                                               "occurrences": 4, "first": items[0]["timestamp"],
                                               "last": items[-1]["timestamp"]}])
        self.assertEqual(predicted["claims"], [])
        self.assertEqual(predicted["coverage"]["reviewed"], 0)
        self.assertEqual(unlinked["claims"][0]["first"], items[1]["timestamp"])
        self.assertEqual(unlinked["coverage"]["linked"], 3)

    def test_effective_corrections_and_rejection_invalidate_links(self):
        values = study("""
        const o=C.analyze(p).occurrences.find(v=>v.post_id==='town:park-1');
        const links=C.assign(C.emptyLinks(p),o,'Closure',reviewer,at);
        const e={id:'1',owner:o.post_id,item:o.id,kind:'stance',action:'correct',value:'opposition',reviewer,at};
        const base=C.analyze(p,{},session(),links);
        const wf=C.analyze(p,{},session({...e,kind:'workflow',action:'save',item:'',
          value:{bookmarked:true,note:'Check again',status:'reviewed'}}),links);
        const changes=[e,{...e,kind:'target',value:'Another park'},{...e,kind:'speaker',
          value:{speaker_role:'attributed',speaker:'Quoted source'}},{...e,action:'reject',value:null}];
        return [base.run_id===wf.run_id,...changes.map(change=>{
          const r=C.analyze(p,{},session(change),links);
          return [r.stale_links,r.claims.length,r.run_id!==base.run_id,r.graph_id===base.graph_id,r.coverage.rejected];
        })];
        """, self.payload)
        self.assertEqual(values, [True] + [[1, 0, True, True, 0]]*3 + [[1, 0, True, True, 1]])

    def test_manual_occurrence_requires_exact_review(self):
        values = study("""
        const r=A.records.find(r=>r.post_id==='town:park-5');
        const item='a'.repeat(32);
        const review=session({id:'manual',owner:r.post_id,kind:'manual',item,at,reviewer,action:'correct',
          value:{kind:'stance',label:'support',speaker:'author',speaker_role:'author',target:'Renovation',
            evidence:{field:'text',start:0,end:[...r.text].length,text:r.text}}});
        const o=C.analyze(p,{},review).occurrences.find(o=>o.id===item);
        const links=C.assign(C.emptyLinks(p),o,'Renovate the park',reviewer,at);
        const result=C.analyze(p,{},review,links);
        const failures=[()=>C.analyze(p,{},null,links),
          ()=>C.analyze(p,{},review,{...links,dataset_fingerprint:'wrong'}),
          ()=>C.analyze(p,{},review,{...links,run_id:'wrong'}),
          ()=>C.assign(links,o,'   ',reviewer,at),
          ()=>C.assign(links,o,'Name','',at)].map(run=>{try{run();return false}catch{return true}});
        return [result.claims[0].posts, result.claims[0].name,...failures];
        """, self.payload)
        self.assertEqual(values, [1, "Renovate the park"]+[True]*5)

    def test_reject_invalid_parameters_and_exhausted_budgets(self):
        values = study("""
        const fails=f=>{try{f();return false}catch{return true}};
        const args=[{method:'constructor'},{method:'semantic'},{days:0},{days:1.1},{overlap:1.1},
          {gap:-1},{score:29},{minimum:0},{basis:'hybrid'},{start:'2026-02-29'},
          {start:'2200-01-01'},{end:'2550-01-01'},{shared:0},{platform:4},{typo:1}];
        const failed=args.map(s=>fails(()=>C.analyze(p,s)));
        const layer=p.analyses.normalized;
        layer.max_window_seconds=60;
        failed.push(fails(()=>C.analyze(p,{gap:120})));
        layer.evidence=Array(200001).fill(layer.evidence.find(e=>e.delta_seconds<=60));
        failed.push(fails(()=>C.analyze(p,{gap:60})));
        return failed;
        """, self.payload)
        self.assertTrue(all(values), values)

    def test_source_context_is_namespaced_even_without_narrative(self):
        values = study("""
        A.narrative={};
        for(const row of A.records) row.analysis=null;
        const original=C.analyze(p);
        const relation=A.records.find(r=>r.post_id==='town:park-2').relations[0];
        relation.platform_namespace='absent';
        const missing=C.analyze(p);
        relation.platform_namespace='radio';
        const available=C.analyze(p,{platform:'town'});
        return [original.coverage.unavailable,original.occurrences.length,original.coverage.missing_context,
                missing.coverage.missing_context,available.coverage.missing_context];
        """, self.payload)
        self.assertEqual(values, [self.result["coverage"]["eligible"], 0, 1, 2, 1])

    def test_dense_repeats_cannot_manufacture_distinct_matches(self):
        values = study("""
        const layer=p.analyses.normalized, event=layer.evidence[0];
        layer.evidence=Array(2049).fill(event);
        const capped=C.analyze(p),single=C.analyze(p,{minimum:1});
        return [capped.candidates,capped.snapshots.every(w=>!w.groups.length),
                single.snapshots.flatMap(w=>w.groups).flatMap(g=>g.edges).map(e=>e.matching_events)];
        """, self.payload)
        self.assertEqual(values, [2049, True, [1]])
