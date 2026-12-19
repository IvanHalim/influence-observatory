/* Local study runner. Analytical values come from the same modules loaded by the offline report. */
const fs = require('node:fs');
const assert = require('node:assert/strict');
const historyAPI = require('../influence_observatory/account_history.js');

const civic = id => historyAPI.key('civic', id);

function historyChecks(bundle, period) {
  const h = historyAPI.history(bundle, period);
  const other = historyAPI.key('other','A');
  const fixtureA = h.records.filter(r => r.account_key === civic('A'));
  assert.equal(fixtureA.length, 8);
  assert.equal(h.records.filter(r=>r.account_key === other).length, 1);
  assert.equal(h.undated.filter(r=>r.source_post_id === 'UNKNOWN').length, 1);
  const june = historyAPI.history(bundle, {start:'2026-06-01',end:'2026-06-05'});
  assert.equal(june.records.length, 0);
  assert(h.records.some(r=>r.source_post_id === 'U01'));
  const observations = h.observations.filter(r=>r.kind === 'post_metric' && r.post_id === 'A01');
  assert.deepEqual(observations.map(r=>r.value).sort((a,b)=>a-b), [10,15]);
  const cutoff = historyAPI.history(bundle,{...period,as_of:'2026-05-02'});
  assert.equal(cutoff.observations.filter(r=>r.kind === 'post_metric' && r.post_id === 'A01').length,1);
  return {source_rows:bundle.records.length, retained_observations:bundle.observations.length,
    period_rows:h.records.length, undated:h.undated.length, directory:h.directory.length,
    boundary_nodes:h.directory.filter(a=>a.boundary).length, june_records:june.records.length,
    A_posts:fixtureA.map(r=>r.source_post_id), A01_measurements_available_at_period_end:observations.map(r=>r.value)};
}

function main(request) {
  const {bundle,period,mode} = request;
  if (mode === 'history') return historyChecks(bundle,period);
  if (mode === 'profiles') return {profiles:profileEvidence(bundle,period,request.expected),engagement:engagementEvidence(bundle,period)};
  if (mode === 'clusters') return clusterEvidence(bundle,period);
  if (mode === 'evaluate') return fullStudy(bundle, request);
  if (mode === 'cost') return costStudy(bundle,period);
  if (mode === 'case') return realCase(bundle);
  return notebookQuery(bundle,request);
}


function profileEvidence(bundle,period,expected) {
  const h = historyAPI.history(bundle,period);
  const first = historyAPI.history(bundle,{start:'2026-05-01',end:'2026-05-04'});
  const last = historyAPI.history(bundle,{start:'2026-05-05',end:'2026-05-08'});
  const sequences = {};
  for (const account of ['A','B']) {
    function selected(history) {
      const profile = historyAPI.profile(bundle,history,civic(account),{basis:'predicted',events:[]});
      return profile.sequence.filter(row=>row.target_id === 'park-closure');
    }
    const sequence = selected(h);
    const signed = seq => seq.map(r=>r.label === 'support' ? 'S' : r.label === 'opposition' ? 'O' : '?').join('');
    assert.equal(signed(sequence),expected.sequences[account]);
    const transitions = sequence.filter((r,i)=>i && r.label !== sequence[i-1].label).length;
    assert.equal(transitions,account === 'A' ? 1 : 7);
    assert.equal(historyAPI.profile(bundle,h,civic(account)).transitions[0].changes,transitions);
    const evidence = sequence.map(row=>{
      const post = h.records.find(r=>r.post_id === row.post_id);
      assert(post);
      const e = row.evidence;
      assert.equal([...post.text].slice(e.start,e.end).join(''),e.text);
      return post.source_post_id;
    });
    sequences[account] = {whole:signed(sequence),first_four:signed(selected(first)),last_four:signed(selected(last)),
      adjacent_changes:transitions,source_ids:evidence};
  }
  const s = history=>historyAPI.profile(bundle,history,civic('S'),{basis:'predicted',events:[]});
  const aa = historyAPI.profile(bundle,h,civic('A')), bb = historyAPI.profile(bundle,h,civic('B'));
  const comparison = historyAPI.compare(aa,bb);
  assert.deepEqual(historyAPI.compare({...aa,summary:'Different presentation'},bb),comparison);
  assert.equal(comparison.overlap.topics.score,1);
  assert.equal(comparison.overlap.sources.score,null);
  const corrected = historyAPI.profile(bundle,h,civic('A'),{basis:'reviewed',events:[{
    kind:'stance',owner:aa.sequence[0].post_id,item:aa.sequence[0].id,action:'correct',value:'unclear'
  }]});
  assert.equal(corrected.sequence[0].label,'unclear');
  assert.equal(historyAPI.profile(bundle,h,civic('A')).sequence[0].label,'support');
  return {sequences,common_topic_jaccard:comparison.overlap.topics.score,empty_source_jaccard:comparison.overlap.sources.score,
    summary_rewording_preserved_comparison:true,reviewed_first_position:corrected.sequence[0].label,
    changing_sources:{earlier:s(first).sources,later:s(last).sources},
    changing_topics:{earlier:s(first).topics,later:s(last).topics}};
}

function notebookQuery(bundle,request) {
  const h = historyAPI.history(bundle,request.period);
  if (request.mode === 'profile') return historyAPI.profile(bundle,h,civic(request.account),{basis:request.basis||'predicted',events:request.events||[]});
  if (request.mode === 'engagement') return require('../influence_observatory/account_engagement.js').summary(bundle,h,civic(request.account));
  if (request.mode === 'layer') return require('../influence_observatory/account_layers.js').run(bundle,h,request.config);
  if (request.mode === 'contradictions') return require('../influence_observatory/account_contradictions.js').discover(bundle,h,civic(request.account),request.config||{});
  throw Error('Unknown study request '+request.mode);
}

function engagementEvidence(bundle,period) {
  const engagement = require('../influence_observatory/account_engagement.js');
  const observed = (id,cutoff) => engagement.summary(bundle,historyAPI.history(bundle,{...period,as_of:cutoff}),civic(id));
  const series = ['2026-05-02','2026-05-06','2026-05-09'].map(day => {
    const info = observed('A',day);
    const m = info.received.measurements.find(r=>r.source_post_id==='A01' && r.metric==='likes');
    assert(m);
    return {cutoff:day,value:m.value,change_from_first:m.change,measured_at:m.observed_at,
      period_posts:info.received.period_posts,measured:info.received.metrics[0].measured_posts,
      incoming_observations:info.received.incoming_actions.length};
  });
  assert.deepEqual(series.map(r=>r.value),[10,15,12]);
  assert.equal(series[1].change_from_first,5);
  const zero = observed('B','2026-05-08').received.measurements.find(r=>r.source_post_id==='B01' && r.metric==='likes');
  assert.equal(zero.value,0);
  const single = observed('F','2026-05-08').performed.actions.filter(r=>r.action === 'repost');
  assert.equal(single.length,1);
  assert(single[0].post_ids.some(p=>p.endsWith(':F04')) && single[0].observation_ids.length === 1);
  const unknown = observed('Q','2026-05-08').performed;
  assert.equal(unknown.unknown_time_count,1);
  return {received_A01:series, measured_B01:zero.value, deduplicated_F_repost:single[0],
    Q_known_times:unknown.known_time_count,Q_unknown_times:unknown.unknown_time_count,
    A_follower_snapshots:observed('A','2026-05-08').account_metrics};
}

function realCase(bundle) {
  const h = historyAPI.history(bundle,{});
  const nonBoundary = h.directory.filter(a=>!a.boundary);
  const statuses = {}, types = {};
  for (const r of h.records) {
    statuses[r.analysis.analysis_status] = (statuses[r.analysis.analysis_status] || 0) + 1;
    types[r.metadata.post_type] = (types[r.metadata.post_type] || 0) + 1;
  }
  const prof = historyAPI.profile(bundle,h,nonBoundary[0].key);
  return {selection:'first 48 original rows of each of two bundled Honduras files in filename order',
    source_hashes:bundle.post_manifest.sources,source_records:bundle.records.length,dated:h.records.length,
    accounts:nonBoundary.length,annotation_statuses:statuses,types,
    optional_observation_count:bundle.observations.length,first_selected_profile:{
      dated:prof.counts.posts,attributed_supported_positions:prof.sequence.length},
    pair_labels:null, layers:caseLayers(bundle,h)};
}

function edgeFor(run,a,b) {
  return run.edges.find(e=>(e.source===civic(a) && e.target===civic(b)) ||
    (!e.directed && e.source===civic(b) && e.target===civic(a)));
}
function pairSet(run) {
  const out = new Set();
  for (const g of run.groups) for (let i=0;i<g.members.length;i++)
    for (let j=i+1;j<g.members.length;j++) out.add(JSON.stringify([g.members[i],g.members[j]].sort()));
  return out;
}
function jaccard(a,b) {
  const union = new Set([...a,...b]).size;
  return union ? [...a].filter(k=>b.has(k)).length/union : null;
}
const layerCases = {
  content:{layer:'content'},
  sharing:{layer:'sharing',relation:'object'},
  domains:{layer:'sharing',relation:'domain'},
  likes:{layer:'sharing',relation:'like_object'},
  timing:{layer:'timing',window_seconds:120,min_events:2},
  direct:{layer:'direct',snapshot:JSON.stringify(['civic','may08'])},
  following:{layer:'shared_following',snapshot:JSON.stringify(['civic','may08'])},
  followers:{layer:'shared_followers',snapshot:JSON.stringify(['civic','may08'])}
};
const layerOptions = opts=>({threshold:0.2,min_support:1,...opts});

function compact(run) {
  return {layer:run.layer,relation:run.relation,status:run.status,reason:run.reason,
    population:run.population.length,edges:run.edges.length,groups:run.groups.length,
    unassigned:run.unassigned.length,diagnostics:run.diagnostics};
}
function invariantView(run) {
  const members = run.groups.map(g=>[...g.members].sort()).sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)));
  return {population:[...run.population].sort(),edges:run.edges,groups:members,unassigned:[...run.unassigned].sort()};
}
function caseLayers(bundle,h) {
  const layers = require('../influence_observatory/account_layers.js');
  return Object.fromEntries(['content','sharing','timing','following'].map(name=>{
    const cfg = layerOptions(layerCases[name]);
    if (name==='following') delete cfg.snapshot;
    const result = compact(layers.run(bundle,h,cfg));
    const {popular_features:popular,...diagnostics} = result.diagnostics;
    return [name,{...result,diagnostics,popular_feature_account_counts:(popular||[]).map(f=>f.accounts)}];
  }));
}
function clusterEvidence(bundle,period) {
  const layers = require('../influence_observatory/account_layers.js');
  const h = historyAPI.history(bundle,period);
  const execute = (b,hist,options)=>layers.run(b,hist,layerOptions(options));
  const runs = Object.fromEntries(Object.entries(layerCases).map(([name,opts])=>[name,execute(bundle,h,opts)]));
  const edge = (name,a,b) => edgeFor(runs[name],a,b);
  assert(edge('content','A','B'));
  assert(edge('sharing','P','Q'));
  assert(edge('domains','P','D') && !edge('sharing','P','D'));
  assert(edge('timing','P','Q'));
  assert(!edge('timing','P','L') && !edge('timing','H','I'));
  assert(!edge('timing','N1','N2') && !edge('timing','N1','W'));
  assert(!edge('direct','P','Q') && !edge('direct','Q','P'));
  assert(edge('direct','A','X') && !edge('direct','X','A'));
  assert(edge('direct','U','V') && edge('direct','V','U'));
  assert.equal(edge('following','A','B').score,1/3);
  assert.equal(edge('followers','A','B').score,2/3);
  assert(edge('likes','P','Q'));
  const stripped = {...bundle,observations:bundle.observations.filter(o=>!['follow','list'].includes(o.kind))};
  const added = {...stripped,observations:[...stripped.observations,...['boundary-z1','boundary-z2'].map((actor,i)=>({
    ...bundle.observations.find(o=>o.kind==='follow'),id:'study-boundary-'+i,
    source_account_id:actor,target_account_id:'boundary-z3'}))]};
  const independence = {};
  for (const name of ['content','sharing','timing']) {
    const original = invariantView(runs[name]);
    for (const changed of [stripped,added]) {
      const copy = execute(changed,historyAPI.history(changed,period),layerCases[name]);
      assert.deepEqual(invariantView(copy),original);
    }
    independence[name] = 'identical population, evidence edges, scores, component members and unassigned keys';
  }
  const sensitivity = {};
  for (const threshold of [0.20,0.50,0.80]) {
    const run = execute(bundle,h,{...layerCases.content,threshold});
    sensitivity['topic_threshold_'+threshold] = {...compact(run),member_pair_jaccard:jaccard(pairSet(run),pairSet(runs.content))};
  }
  for (const window_seconds of [119,120,180]) {
    const run = execute(bundle,h,{...layerCases.timing,window_seconds});
    sensitivity['timing_seconds_'+window_seconds] = {...compact(run),PQ_edge:Boolean(edgeFor(run,'P','Q'))};
  }
  const ablated = {...bundle,records:bundle.records.filter(r=>!['P04','Q04'].includes(r.source_post_id))};
  const ah = historyAPI.history(ablated,period);
  const ablation = execute(ablated,ah,layerCases.timing);
  const sparse = {...bundle,observations:bundle.observations.filter(o=>['post_metric','account_metric'].includes(o.kind))};
  const sh = historyAPI.history(sparse,period);
  const countsOnly = execute(sparse,sh,{layer:'direct'});
  assert.equal(countsOnly.edges.length,0);
  const before = historyAPI.history(bundle,{...period,as_of:'2026-05-04'});
  const later = historyAPI.history(bundle,{...period,as_of:'2026-05-10'});
  const byDate = [
    execute(bundle,before,{layer:'shared_following',snapshot:civic('may04')}),
    execute(bundle,before,{layer:'shared_following',snapshot:civic('may08')}),
    execute(bundle,later,{layer:'shared_following',snapshot:civic('may10')})];
  assert.equal(byDate[1].status,'unavailable');
  assert(!edgeFor(byDate[0],'A','B') && !edgeFor(byDate[2],'A','B'));
  const noObs = {...bundle,observations:[]};
  const hh = historyAPI.history(noObs,period);
  assert.deepEqual(hh.records.map(r=>r.post_id), h.records.map(r=>r.post_id));
  const compared = (data,history)=>historyAPI.compare(...['A','B'].map(a=>historyAPI.profile(data,history,civic(a))));
  assert.deepEqual(compared(noObs,hh),compared(bundle,h));
  const witnesses = {topical_opposites:edge('content','A','B'),PQ_timing:edge('timing','P','Q'),
    PQ_like_objects:edge('likes','P','Q'),outgoing_AB:edge('following','A','B'),incoming_AB:edge('followers','A','B')};
  const memberships = Object.fromEntries(['content','sharing','timing'].map(name=>[
    name,runs[name].groups.find(g=>g.members.includes(civic('P')))?.members || []]));
  assert.equal(new Set(Object.values(memberships).map(a=>JSON.stringify(a))).size,3);
  return {runs:Object.fromEntries(Object.entries(runs).map(([k,v])=>[k,compact(v)])),
    snapshot_checks:byDate.map(g=>({snapshot:g.config.snapshot,status:g.status,AB_overlap:edgeFor(g,'A','B')?.score??null})),
    posts_only_history_and_comparison_match:true,
    planted:witnesses, P_component_memberships:memberships, independence, sensitivity,object_block_removed:{
      sources_removed:['P04','Q04'],remaining_PQ:edgeFor(ablation,'P','Q'),
      member_pair_jaccard:jaccard(pairSet(ablation),pairSet(runs.timing))},counts_only:compact(countsOnly)};
}

if (require.main === module) {
  const request = JSON.parse(fs.readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(main(request))+'\n');
}

function costStudy(bundle,period) {
  const layers = require('../influence_observatory/account_layers.js');
  const h = historyAPI.history(bundle,period);
  const results = {};
  for (const name of ['content','sharing','timing']) {
    const config = layerOptions(layerCases[name]);
    let cold = null;
    const calls = [];
    for (let i=0;i<2;i++) {
      const start = performance.now();
      const run = layers.run(bundle,h,config);
      calls.push({milliseconds:Number((performance.now()-start).toFixed(3)), ...compact(run)});
      if (cold) assert.deepEqual(invariantView(run),invariantView(cold));
      else cold=run;
    }
    results[name]=calls;
  }
  const reusedInputs = historyAPI.inputs(bundle,h) === historyAPI.inputs(bundle,h);
  return {records:h.records.length,population:h.directory.length,layer_calls:results,
    identical_results_on_repeat:true,reused_prepared_annotation_inputs:reusedInputs,
    process_max_rss_kib:process.resourceUsage().maxRSS,heap_used_at_finish_bytes:process.memoryUsage().heapUsed};
}

function experimentalEvidence(bundle,period) {
  const X = require('../influence_observatory/account_contradictions.js');
  const h = historyAPI.history(bundle,period);
  const assess = (b,history,id,config={})=>X.discover(b,history,civic(id),config);
  const ids = p => [p.left.post_id,p.right.post_id].map(id=>id.split(':').at(-1));
  const expectedPairs = {C:['C01','C02'],E:['E01','E02'],T:['T01','T02'],K:['K01','K02'],F:['F01','F02']};
  const intended = {C:'comparable_opposition',E:'changed_or_corrected',T:'different_scope',
                    K:'different_scope',F:'insufficient_context'};
  const examples = {};
  for (const [account,wanted] of Object.entries(expectedPairs)) {
    const output = assess(bundle,h,account);
    const match = output.pairs.find(p=>JSON.stringify(ids(p)) === JSON.stringify(wanted));
    for (const p of output.pairs) {
      for (const item of [p.left,p.right]) {
        const r = h.records.find(r=>r.post_id === item.post_id);
        assert(r && historyAPI.validSpan(r,item.evidence));
      }
      assert(historyAPI.instant(p.left.timestamp)<=historyAPI.instant(p.right.timestamp));
    }
    examples[account] = {source_ids:wanted,pair_retrieved:Boolean(match),relation:match?.relation||null,
      reason:match?.reason||null,queue_size:output.pairs.length,
      first_five:output.pairs.slice(0,5).map(p=>({ids:ids(p),relation:p.relation})),coverage:output.coverage};
  }
  assert.equal(examples.C.relation,'comparable_opposition');
  for (const [account,relation] of Object.entries(intended)) assert.equal(examples[account].relation,relation);
  const all = assess(bundle,h,'A');
  const limited = assess(bundle,h,'A',{max_pairs:1,lookback:1});
  assert(limited.pairs.length<=1);
  const disabled = assess(bundle,h,'C',{enabled:false});
  assert.equal(disabled.status,'disabled');
  assert.equal(disabled.coverage,null);
  const reversed = {...bundle,records:[...bundle.records].reverse()};
  const ordered = assess(bundle,h,'C');
  const again = assess(reversed,historyAPI.history(reversed,period),'C');
  assert.deepEqual(ordered.pairs,again.pairs);
  const target = h.records.find(r=>r.source_post_id==='C01');
  const event = {kind:'stance',owner:target.post_id,item:target.analysis.stances[0].id,action:'correct',value:'opposition'};
  const reviewed = assess(bundle,h,'C',{basis:'reviewed',events:[event]});
  assert(!reviewed.pairs.some(p=>p.relation === 'comparable_opposition'));
  const positive='comparable_opposition';
  const cases=Object.entries(examples);
  const expectedPositive=cases.filter(([account])=>intended[account]===positive);
  const predictedPositive=cases.filter(([,v])=>v.relation===positive);
  const tp=expectedPositive.filter(([,v])=>v.relation===positive).length;
  return {label:'Experimental',backend:ordered.backend,schema_version:ordered.schema_version,
    C_run_id:ordered.run_id,config:ordered.config,examples,controlled_positive_retrieval:{
      eligible:expectedPositive.length,retrieved:expectedPositive.filter(([,v])=>v.pair_retrieved).length},
    five_designated_pairs:{retrieved:cases.filter(([,v])=>v.pair_retrieved).length,
      assessment_matches:cases.filter(([k,v])=>intended[k]===v.relation).length,
      context_abstentions:cases.filter(([,v])=>v.relation==='insufficient_context').length,
      comparable_opposition:{true_positive:tp,false_positive:predictedPositive.length-tp,
        false_negative:expectedPositive.length-tp,precision:predictedPositive.length?tp/predictedPositive.length:null,
        recall:expectedPositive.length?tp/expectedPositive.length:null},
      interpretation:'Open fictional checks only; one intended positive. No independent human gold.'},
    reversed_source_input_same_pairs:true,prediction_and_reviewed_runs_differ:reviewed.run_id!==ordered.run_id,
    correction_changed_C_to:reviewed.pairs.map(p=>p.relation),disabled_status:disabled.status,
    A_workload:{cards:all.pairs.length,first_five:all.pairs.slice(0,5).map(p=>({ids:ids(p),relation:p.relation})),
      normal_coverage:all.coverage,small_budget_coverage:limited.coverage,small_budget_cards:limited.pairs.length}};
}
function fullStudy(bundle,request) {
  const {period,expected} = request;
  return {protocol:'docs/ACCOUNT_EVALUATION.md',algorithm_revision:bundle.algorithm_revision,
    narrative:bundle.narrative,period,source_run_id:bundle.source_run_id,
    history:historyChecks(bundle,period),profiles:profileEvidence(bundle,period,expected),
    engagement:engagementEvidence(bundle,period),clusters:clusterEvidence(bundle,period),
    experimental:experimentalEvidence(bundle,period)};
}
