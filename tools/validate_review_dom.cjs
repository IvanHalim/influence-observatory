/* Offline DOM regression tests. JSDOM checks behavior, not visual rendering. */
const fs=require('fs'),path=require('path'),assert=require('assert/strict');
const {JSDOM,VirtualConsole,ResourceLoader}=require('jsdom');
const root=path.resolve(__dirname,'..');
const checked=[];
class NoNetwork extends ResourceLoader{fetch(url){throw Error('Unexpected external request: '+url);}}
function load(file,payload=null){
 const errors=[],downloads=[];
 const vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(String(e)));vc.on('error',e=>errors.push(String(e)));
 let source=fs.readFileSync(file,'utf8');
 if(payload)source=source.replace(/(<script id="observatory-data" type="application\/json">)[\s\S]*?(<\/script>)/,(_,start,end)=>start+JSON.stringify(payload).replace(/</g,'\\u003c')+end);
 const dom=new JSDOM(source,{runScripts:'dangerously',url:'https://offline.invalid/report.html',resources:new NoNetwork(),virtualConsole:vc,
 beforeParse(w){w.confirm=()=>true;w.URL.createObjectURL=blob=>{downloads.push(blob);return 'blob:review';};w.URL.revokeObjectURL=()=>{};w.HTMLAnchorElement.prototype.click=function(){};}});
 const w=dom.window,d=w.document;
 function set(id,value,type='input'){d.getElementById(id).value=value;d.getElementById(id).dispatchEvent(new w.Event(type,{bubbles:true}));}
 function click(id){d.getElementById(id).click();}
 function text(id){return d.getElementById(id).textContent;}
 return {dom,w,d,errors,downloads,set,click,text};
}
async function main(){
 const file=process.argv[2]||path.join(root,'reports/Real_World_Observatory.html');
 const t=load(file),{w,d}=t;
 assert.equal(t.errors.length,0,t.errors.join('\n'));
 assert.equal(d.getElementById('reviewDesk').hidden,false);
 assert.match(t.text('qualitySummary'),/2000 rows scanned/);assert.match(t.text('qualitySummary'),/25 rows quarantined/);
 assert.equal(d.querySelectorAll('#reviewQueue button').length,25);
 assert.match(t.text('reviewCount'),/733 groups/);
 assert.match(t.text('referenceLabel'),/not run/);
 assert.equal(d.querySelector('#signal option[value=url]').disabled,true);
 checked.push('Real-data report initializes; quality counts, disabled methods and skipped references visible');
 const first=d.querySelector('#reviewQueue button').dataset.group;
 t.set('reviewNote','Checked source metadata; quotation is not endorsement.');
 t.set('reviewState','follow_up','change');
 d.getElementById('reviewBookmark').checked=true;d.getElementById('reviewBookmark').dispatchEvent(new w.Event('change'));
 const stored=JSON.parse(w.localStorage.getItem(w.localStorage.key(0)));
 assert.equal(stored.items[0].group_id,first);assert.equal(stored.items[0].status,'follow_up');assert.equal(stored.items[0].bookmarked,true);
 t.set('reviewFilter','bookmarked');assert.equal(d.querySelectorAll('#reviewQueue button').length,1);
 t.click('exportReview');t.click('exportEvidence');t.click('exportImport');assert.equal(t.downloads.length,3);
 const readBlob=blob=>new Promise((resolve,reject)=>{const r=new w.FileReader();r.onload=()=>resolve(JSON.parse(r.result));r.onerror=reject;r.readAsText(blob);});
 const evidence=await readBlob(t.downloads[1]);
 assert.equal(evidence.records.length,evidence.group.post_count);assert.equal(evidence.dataset_fingerprint,stored.dataset_fingerprint);
 assert(evidence.records[0].raw);assert(evidence.provenance.sources.length===2);
 checked.push('Notes, statuses and bookmarks persist; filtered queue and portable exports include provenance and full group evidence');
 const input=d.getElementById('restoreReview');
 async function restore(object){Object.defineProperty(input,'files',{configurable:true,value:[{size:100,text:async()=>JSON.stringify(object)}]});await input.onchange({target:input});}
 await restore({...stored,dataset_fingerprint:'wrong'});assert.match(t.text('reviewMessage'),/different dataset/);
 await restore({...stored,items:[{...stored.items[0],note:'</textarea><script>window.pwned=1</script>'}]});
 assert.equal(w.pwned,undefined);assert.match(d.getElementById('reviewNote').value,/<script>/);
 checked.push('Restore rejects wrong dataset; restored hostile notes stay plain text');
 t.set('reviewFilter','');t.set('reviewEligibility','review');assert.match(t.text('groupEvidence'),/Review only/);
 t.set('reviewEligibility','');t.set('reviewLanguage','es');assert(d.querySelectorAll('#reviewQueue button').length>0);
 t.set('reviewSearch','this-string-does-not-exist-1234567');assert.equal(d.querySelectorAll('#reviewQueue button').length,0);
 t.set('reviewSearch','');t.set('reviewLanguage','');t.click('reviewNext');assert.match(t.text('reviewCount'),/page 2/);
 t.set('reviewSort','recent');assert.equal(d.querySelectorAll('#reviewQueue button').length,25);
 checked.push('Search, language, review-only filter, queue pagination and ordering operate on real records');
 t.set('threshold','1');assert(Number(t.text('pairCount').replace(/,/g,''))>0);
 t.set('window','86401');assert.match(t.text('parameterError'),/Time gap/);assert.equal(t.text('pairCount'),'0');
 t.click('reset');assert.equal(t.text('parameterError'),'');
 checked.push('Existing graph and invalid-settings recovery still work on real data');
 assert.equal(t.errors.length,0,t.errors.join('\n'));t.dom.window.close();
 // The same HTML must handle incomplete imports, including hostile source strings.
 const record={post_id:'x',source_post_id:'x',account_id:'',timestamp:null,text:'</script><script>window.pwned=1</script>',url:'',language:'',metadata:{post_type:'unspecified'},raw:{text:'</script>'},origins:[],quality_flags:['missing_account','invalid_timestamp'],analysis_eligible:false};
 const empty={schema_version:4,version:'0.4.0',title:'Incomplete fixture',synthetic:false,posts:[],analyses:{},reference:null,content_reference:null,scope:{start:0,end:0,minimum_similarity:0,max_window_seconds:0},defaults:{method:'jaccard',similarity:70,window_seconds:0,min_events:3},semantic:{unavailable:'No eligible posts'},event_definition:'No temporal analysis available',
 ingestion:{manifest:{dataset_fingerprint:'edge-case',counts:{scanned_rows:1,retained_records:1,analysis_eligible:0,review_only:1,duplicate_rows:0,quarantined_rows:0,filtered_rows:0},source_card:{}},records:[record],issues:[]},
 review:{grouping:'Normalized text only',ranking:'Account count',groups:[{id:'g',post_ids:['x'],representative:record.text,post_count:1,account_count:0,first:null,last:null,review_only:1,reason:'One incomplete post'}]}};
 const e=load(file,empty);assert.equal(e.errors.length,0,e.errors.join('\n'));assert.equal(e.w.pwned,undefined);
 assert.match(e.text('qualitySummary'),/0 ready for analysis/);assert.match(e.text('groupEvidence'),/Review only/);
 assert.match(e.text('dates'),/No analysis-eligible/);e.dom.window.close();
 checked.push('Review-only dataset renders without fake dates; hostile source text is escaped');
 const result={status:'passed',engine:'JSDOM 26 (DOM behavior; not a visual browser)',checks:checked};
 fs.writeFileSync(path.join(root,'benchmarks','review_dom_validation.json'),JSON.stringify(result,null,2)+'\n');
 console.log(JSON.stringify(result,null,2));
}
main().catch(e=>{console.error(e);process.exitCode=1;});
