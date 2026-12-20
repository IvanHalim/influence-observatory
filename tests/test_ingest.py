"""Real-data failures should be visible and should not manufacture relationships."""
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from influence_observatory.ingest import import_dataset, import_timestamp, file_hash, save_import
from influence_observatory.review import review_groups
from influence_observatory.report import build_import_payload, render_html
from influence_observatory.content import content_evidence

ROOT=Path(__file__).resolve().parents[1]


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def row(self, **kwargs):
        return dict(post_id='1',account_id='a',timestamp='2026-01-01T00:00:00Z',text=' Same text! ',url='',**kwargs)
    def write(self, rows, name='input.jsonl'):
        p=self.root/name;p.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8');return p
    def run_cli(self, path, *args):
        # No optional executables on PATH. Invoke Python by absolute path.
        return subprocess.run([sys.executable, '-m', 'influence_observatory', '--input', str(path),
                               '--out', str(self.root / 'report.html'), *args],
                              cwd=ROOT, env={**os.environ, 'PATH': str(self.root)}, capture_output=True, text=True)
    def test_malformed_header_and_unmapped_rows_give_cli_diagnostics(self):
        source = self.root / 'records.csv'
        source.write_text('"id,body\n1,hello\n', encoding='utf-8')
        failure = self.run_cli(source)
        self.assertEqual(failure.returncode, 2)
        self.assertIn('records.csv, near line 2: malformed CSV', failure.stderr)
        self.assertNotIn('Traceback', failure.stderr)
        source.write_text('id,body\n1,hello\n', encoding='utf-8')
        empty = self.run_cli(source, '--validate-only')
        self.assertEqual(empty.returncode, 0)
        self.assertIn('--mapping', empty.stderr)
        rejected = json.loads((self.root / 'report_data/import.json').read_bytes())['issues']
        self.assertEqual(rejected[0]['raw']['body'], 'hello')
        mapping = self.root / 'mapping.json'
        mapping.write_text('{"text":"body"}', encoding='utf-8')
        review = self.run_cli(source, '--mapping', str(mapping))
        self.assertIn('Review only', review.stderr)
        self.assertTrue((self.root / 'report.html').exists())
    def test_only_account_computation_requires_node(self):
        source = self.write([self.row(language='en')])
        built = self.run_cli(source, '--accounts')
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertIn('accounts', json.loads((self.root / 'report.json').read_bytes()))
        query = self.root / 'query.json'
        query.write_text('{}', encoding='utf-8')
        failed = self.run_cli(source, '--accounts', '--account-query', str(query))
        self.assertEqual(failed.returncode, 2)
        self.assertIn('Node.js', failed.stderr)
        self.assertFalse((self.root / 'report.account.json').exists())
    def test_missing_model_is_distinct_from_abstention(self):
        source = self.write([{**self.row(language='en'), 'text': 'I support the park closure.'}])
        missing = self.run_cli(source, '--narrative-profile', 'open-model', '--gguf', str(self.root / 'missing.gguf'))
        self.assertEqual(missing.returncode, 0)
        self.assertIn('--gguf', missing.stderr)
        run = json.loads((self.root / 'report.json').read_bytes())['narrative']
        self.assertEqual(run['scope']['status_counts'], {'missing_dependency': 1})
        self.assertFalse(run['records'][0]['stances'])
        replay = self.run_cli(source, '--narrative-profile', 'open-model', '--model-replay',
                              '--model-checkpoint', 'data/model_case/recorded.jsonl')
        self.assertIn('Missing replay entries', replay.stderr)
        self.assertEqual(json.loads((self.root / 'report.json').read_bytes())['narrative']['inference']['calls'], 0)
        semantic = self.run_cli(source, '--methods', 'semantic')
        self.assertEqual(semantic.returncode, 2)
        self.assertIn('--semantic-model', semantic.stderr)
    def test_raw_text_and_labels_preserved_but_labels_never_enter_detector(self):
        r=self.row(label='operation');result=import_dataset([self.write([r])])
        self.assertEqual(result.posts[0].text,' Same text! ')
        self.assertEqual(result.records[0]['raw'],r)
        self.assertNotIn('label',vars(result.posts[0]))
        self.assertEqual(result.manifest['counts']['analysis_eligible'],1)
    def test_repeated_text_is_not_duplicate_ingestion(self):
        a=self.row();b={**a,'post_id':'2','account_id':'b'}
        result=import_dataset([self.write([a,a,b])])
        self.assertEqual(len(result.posts),2)
        self.assertEqual(result.manifest['counts']['duplicate_rows'],1)
        self.assertEqual(len(result.records[0]['origins']),2)
        self.assertEqual(len(content_evidence(result.posts,'exact',100,0)['evidence']),1)
    def test_all_conflicting_versions_excluded_independent_of_order(self):
        a=self.row();b={**a,'text':'Different'}
        for rows in ([a,b],[b,a],[a,b,a]):
            result=import_dataset([self.write(rows)])
            self.assertEqual(result.posts,[])
            self.assertIn('conflicting_id',result.records[0]['quality_flags'])
            self.assertIn('raw',result.issues[-1])
    def test_missing_account_and_timestamp_retained_for_review(self):
        a={**self.row(),'account_id':''};b={**self.row(),'post_id':'2','timestamp':'bad'}
        result=import_dataset([self.write([a,b])],start='2026-01-01T00:00:00Z')
        self.assertEqual(len(result.records),2);self.assertEqual(result.posts,[])
        self.assertIn('time_filter_unresolved',result.records[1]['quality_flags'])
    def test_generated_ids_deterministic_and_explicit(self):
        a={**self.row(),'post_id':''};p=self.write([a])
        x,y=import_dataset([p]),import_dataset([p])
        self.assertEqual(x.posts,y.posts)
        self.assertIn('generated_id',x.records[0]['quality_flags'])
    def test_namespace_separates_platform_ids(self):
        p=self.write([self.row()])
        self.assertNotEqual(import_dataset([p],namespace='x').posts[0].post_id,import_dataset([p],namespace='y').posts[0].post_id)
    def test_timezone_must_be_explicit(self):
        p=self.write([{**self.row(),'timestamp':'2026-01-01T07:00:00'}])
        self.assertEqual(import_dataset([p]).posts,[])
        result=import_dataset([p],assume_timezone='Asia/Jakarta')
        self.assertEqual(result.posts[0].timestamp.hour,0)
        self.assertEqual(result.manifest['counts']['timezone_assumptions'],1)
    def test_dst_ambiguity_and_gap_not_guessed(self):
        for stamp in ('2026-11-01T01:30:00','2026-03-08T02:30:00'):
            with self.assertRaises(ValueError):import_timestamp(stamp,assume_timezone='America/New_York')
    def test_invalid_timezone_rejected(self):
        with self.assertRaises(ValueError):import_dataset([self.write([self.row()])],assume_timezone='Invented/Zone')
    def test_explicit_epoch_units(self):
        self.assertEqual(import_timestamp('1576857900000','epoch-ms')[0],import_timestamp('1576857900','epoch-s')[0])
        with self.assertRaises(ValueError):import_timestamp('nan','epoch-ms')
    def test_inclusive_date_and_language_filters(self):
        a=self.row(language='es');b={**a,'post_id':'2','timestamp':'2026-01-01T00:00:01Z'}
        c={**a,'post_id':'3','language':'en'}
        result=import_dataset([self.write([a,b,c])],start=a['timestamp'],end=a['timestamp'],languages=['ES'])
        self.assertEqual(len(result.posts),1);self.assertEqual(result.manifest['counts']['filtered_rows'],2)
    def test_limits_fail_without_partial_result(self):
        p=self.write([self.row(),{**self.row(),'post_id':'2'}])
        for kw in ({'max_records':1},{'max_scan_rows':1}):
            with self.assertRaisesRegex(ValueError,'limit exceeded'):import_dataset([p],**kw)
    def test_invalid_url_retains_raw_and_excludes_link(self):
        row={**self.row(),'url':'javascript:alert(1)'}
        result=import_dataset([self.write([row])])
        self.assertEqual(result.posts[0].url,'');self.assertEqual(result.records[0]['raw']['url'],row['url'])
        self.assertEqual(result.issues[0]['code'],'invalid_url')
    def test_malformed_jsonl_is_quarantined(self):
        p=self.write([self.row()]);p.write_text(p.read_text()+'not JSON\n[]\n{"x": NaN}\n')
        result=import_dataset([p]);self.assertEqual(len(result.posts),1)
        self.assertEqual(result.manifest['counts']['quarantined_rows'],3)
    def test_csv_mapping_multiline_and_bom(self):
        p=self.root/'source.csv'
        with p.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['id','author','date','body']);w.writerow(['99','a','2026-01-01T00:00:00Z','First\nSecond'])
        r=import_dataset([p],mapping={'post_id':'id','account_id':'author','timestamp':'date','text':'body'})
        self.assertEqual(r.posts[0].text,'First\nSecond')
        self.assertEqual(r.records[0]['origins'][0]['line'],3)
    def test_bad_csv_headers_fail_and_bad_rows_quarantine(self):
        p=self.root/'bad.csv';p.write_text('text,text\nx,y\n')
        with self.assertRaises(ValueError):import_dataset([p])
        p.write_text('post_id,account_id,timestamp,text\n1,a,2026-01-01T00:00:00Z\n')
        self.assertEqual(import_dataset([p]).manifest['counts']['quarantined_rows'],1)
    def test_unterminated_csv_quote_fails_explicitly(self):
        p=self.root/'bad.csv';p.write_text('post_id,text\n1,"unterminated\n')
        with self.assertRaisesRegex(ValueError,'malformed CSV'):import_dataset([p])
    def test_custom_source_card_requires_object(self):
        with self.assertRaisesRegex(ValueError,'source_card'):import_dataset([self.write([self.row()])],source_card=[])
    def test_fivethirtyeight_adapter_does_not_use_tweet_permalink_as_shared_link(self):
        p=self.write([{'tweet_id':'1','external_author_id':'a','publish_date':'01/02/2017 03:04','content':'hello world','article_url':'https://twitter.com/a/status/1','retweet':'1'}])
        r=import_dataset([p],preset='fivethirtyeight',assume_timezone='UTC')
        self.assertEqual(r.posts[0].timestamp.isoformat(),'2017-01-02T03:04:00+00:00')
        self.assertEqual(r.posts[0].url,'');self.assertEqual(r.records[0]['metadata']['post_type'],'repost')
    def test_source_fingerprint_changes_on_source_or_filters(self):
        p=self.write([self.row()]);a=import_dataset([p]);b=import_dataset([p],languages=['en'])
        self.assertNotEqual(a.manifest['dataset_fingerprint'],b.manifest['dataset_fingerprint'])
        p.write_text(p.read_text()+'\n');c=import_dataset([p]);self.assertNotEqual(a.manifest['dataset_fingerprint'],c.manifest['dataset_fingerprint'])
    def test_save_bundle_and_review_only_html(self):
        r=import_dataset([self.write([{**self.row(),'timestamp':''}])]);save_import(r,self.root/'out')
        self.assertEqual(json.loads((self.root/'out/import.json').read_text())['records'][0]['timestamp'],None)
        payload=build_import_payload(r);self.assertEqual(payload['posts'],[])
        output=render_html(payload);self.assertNotIn('__OBSERVATORY_',output);self.assertIn('Dataset review desk',output)
    def test_reference_skip_methods_and_injection_boundary(self):
        r=import_dataset([self.write([{**self.row(),'text':'</script><script>throw 1</script>'}])])
        p=build_import_payload(r,run_references=False,methods=['normalized'])
        self.assertIsNone(p['reference']);self.assertEqual(set(p['analyses']),{'normalized'})
        self.assertNotIn('</script><script>throw 1',render_html(p))
    def test_grouping_preserves_all_records_and_missing_accounts(self):
        rows=[self.row(),{**self.row(),'post_id':'2','account_id':'b','text':'same TEXT!'},
              {**self.row(),'post_id':'3','account_id':'','text':'Unrelated'}]
        groups=review_groups(import_dataset([self.write(rows)]).records)
        self.assertEqual(groups[0]['post_count'],2);self.assertEqual(groups[0]['account_count'],2)
        self.assertEqual(sum(g['post_count'] for g in groups),3)
    def test_cli_validation_only_does_not_run_comparisons(self):
        p=self.write([self.row()]);out=self.root/'report.html'
        proc=subprocess.run([sys.executable,'-m','influence_observatory','--input',str(p),'--validate-only','--comparison-limit','0','--out',str(out)],capture_output=True,text=True,cwd=ROOT)
        self.assertEqual(proc.returncode,0,proc.stderr);self.assertFalse(out.exists())
        self.assertTrue((self.root/'report_data/quality.json').exists())
    def test_review_restore_guards(self):
        script=ROOT/'influence_observatory/review.js'
        js="""const r=require(process.argv[1]);
        const s={schema_version:1,dataset_fingerprint:'abc',items:[{group_id:'g',status:'reviewed',bookmarked:true,note:'<script>not executable</script>'}]};
        if(r.validateSession(s,'abc',['g']).length!==1)throw Error('valid');
        for(const bad of [{...s,dataset_fingerprint:'other'},{...s,items:[...s.items,...s.items]},{...s,items:[{...s.items[0],status:'bot'}]}]){
         let failed=false;try{r.validateSession(bad,'abc',['g']);}catch(e){failed=true;}if(!failed)throw Error('accepted invalid');}
        """
        p=subprocess.run(['node','-e',js,str(script)],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr)


class RealFixtureTests(unittest.TestCase):
    def test_pinned_sources_and_observed_quality(self):
        root=ROOT/'data/real_world';card=json.loads((root/'SOURCE.json').read_text())
        for f in card['files']:self.assertEqual(file_hash(root/f['file']),f['sha256'])
        r=import_dataset([root/f['file'] for f in card['files']],preset='zenodo',namespace='honduras')
        self.assertEqual(r.manifest['counts']['scanned_rows'],2000)
        self.assertEqual(len(r.posts),1965)
        self.assertEqual(r.manifest['issue_counts'],{'conflicting_id':25})
        self.assertEqual(len(review_groups(r.records)),733)
        self.assertTrue(all('good' not in vars(p) for p in r.posts))


if __name__=='__main__':unittest.main()
