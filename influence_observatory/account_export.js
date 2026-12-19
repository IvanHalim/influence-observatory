/* Compute a reproducible account view using the same analysis modules as the offline desk. */
'use strict';
const fs = require('node:fs');
const H = require('./account_history.js');
const E = require('./account_engagement.js');
const L = require('./account_layers.js');

function analyze(bundle, query = {}) {
  if (query == null || typeof query !== 'object' || Array.isArray(query)) throw Error('Expected an account query object.');
  const period = query.period || {}, history = H.history(bundle,period);
  const basis = query.basis || 'predicted';
  if (!['reviewed','predicted'].includes(basis)) throw Error('Unknown annotation basis.');
  const events = query.review ? H.reviewEvents(bundle,query.review) : [];
  const options = {basis,events:basis === 'reviewed' ? H.annotationEvents(events) : []};
  const actorKey = actor => Array.isArray(actor) ? H.key(...actor) : actor;
  const selected = actorKey(query.account) || null;
  const out = {schema_version:'account-view/1',run_id:bundle.run_id,source_run_id:bundle.source_run_id,
    dataset_fingerprint:bundle.dataset_fingerprint,scope:history.scope,narrative:bundle.narrative,basis,
    annotation_revision:H.fingerprint(options.events),reviewer_annotation_events:options.events,
    directory:history.directory,source_manifest:bundle.post_manifest,observation_manifest:bundle.observation_manifest,selected,
    limitations:'Counts and similarities describe the supplied evidence within the specified scope. Collection completeness is unknown.'};
  const scopes=[history], wanted=new Set(), contexts=new Set(), edgeSources=[];
  function includeProfile(p,h) {
    for (const r of [...h.records,...h.undated]) if (r.account_key===p.key) wanted.add(r.post_id);
    for (const group of p.groups) for (const id of group.post_ids) wanted.add(id);
  }
  if (selected) {
    out.profile=H.profile(bundle,history,selected,options);
    out.engagement=E.summary(bundle,history,selected);
    out.history=history.records.filter(r=>r.account_key===selected);
    out.undated=history.undated.filter(r=>r.account_key===selected);
    includeProfile(out.profile,history);
    if (query.experimental!==undefined) {
      const settings=typeof query.experimental==='object'?query.experimental:{enabled:query.experimental};
      out.contradictions=require('./account_contradictions.js').discover(bundle,history,selected,{...settings,...options});
    }
    if (query.compare) {
      const second=actorKey(query.compare.account) || selected;
      const other=query.compare.period ? H.history(bundle,query.compare.period) : history;
      scopes.push(other);
      if (other.directory.some(a=>a.key===second)) {
        out.other_profile=H.profile(bundle,other,second,options);
        out.other_engagement=E.summary(bundle,other,second);
        out.comparison=H.compare(out.profile,out.other_profile);
        includeProfile(out.other_profile,other);
        if (query.compare.layers) {
          const config=query.compare.layers===true ? {} : query.compare.layers;
          const resolve=(h,layer)=>L.run(bundle,h,{...config,layer,...options});
          out.comparison.layers=L.compare(bundle,history,selected,other,second,resolve);
          for (const edge of [...Object.values(out.comparison.layers.pair_edges),...Object.values(out.comparison.layers.neighbors)])
            if (edge) edgeSources.push(edge);
        }
      } else {
        out.other_profile=null;
        out.comparison={status:'unavailable',right:second,scope:other.scope,reason:'No observations for this account at the selected cutoff.'};
      }
    }
  }
  if (query.layer) {
    out.layer=L.run(bundle,history,{...query.layer,...options});
    for (const edge of out.layer.edges) edgeSources.push(edge);
  }
  for (const edge of edgeSources) for (const witness of edge.evidence || [])
    for (const id of witness.post_ids || []) wanted.add(id);
  for (const r of bundle.records) if (wanted.has(r.post_id)) {
    for (const ref of Object.values(r.analysis?.context?.linked_context || {}))
      if (!wanted.has(ref.post_id)) contexts.add(ref.post_id);
  }
  out.evidence={records:bundle.records.filter(r=>wanted.has(r.post_id) || contexts.has(r.post_id)),context_only_ids:[...contexts],
    observations:bundle.observations.filter(o=>scopes.some(h=>!h.scope.as_of || H.instant(o.observed_at)<=h.scope.as_of)),
    source_reference:'Look up original post rows by post_id and source hash in the imported report. Observation rows include raw fields, dates and eligibility flags.'};
  return out;
}
if (require.main === module) {
  try {
    const [reportPath, queryPath] = process.argv.slice(2);
    const source=JSON.parse(fs.readFileSync(reportPath || 0,'utf8'));
    const bundle=source.accounts || source;
    const query=queryPath?JSON.parse(fs.readFileSync(queryPath,'utf8')):(source.query ?? {});
    process.stdout.write(JSON.stringify(analyze(bundle,query))+'\n');
  } catch(e) { process.stderr.write(e.message+'\n'); process.exitCode=1; }
}
module.exports={analyze};
