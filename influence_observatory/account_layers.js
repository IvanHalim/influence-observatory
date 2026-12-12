/* Deterministic behavioral and snapshot projections for offline reports and Node. */
const AccountLayers = (() => {
  const H = typeof AccountHistory === 'undefined' ? require('./account_history.js') : AccountHistory;
  const E = typeof AccountEngagement === 'undefined' ? require('./account_engagement.js') : AccountEngagement;
  const tuple = (...xs) => JSON.stringify(xs);
  const relations = ['direct','shared_following','shared_followers'];
  const limits = {feature_refs:150000, candidate_updates:250000, witness_refs:180000};
  const stop = new Set('a an and are as at be by for from i in is it of on or that the this to we with'.split(' '));
  const uniq = values => [...new Set(values)].sort(H.byText);
  const coarse = value => !['second','seconds','millisecond','milliseconds','microsecond','microseconds','subsecond','exact'].includes(String(value || '').toLowerCase());

  function snapshots(bundle,h) {
    const entries = new Map();
    for (const o of h.observations) if (o.kind === 'follow' || o.kind === 'list') {
      const key = H.key(o.namespace,o.snapshot_id);
      entries.set(key,{key,id:o.snapshot_id,namespace:o.namespace,observed_at:H.instant(o.observed_at)});
    }
    return [...entries.values()].sort((a,b)=>H.byText(b.observed_at,a.observed_at)||H.byText(a.key,b.key));
  }

  function config(options) {
    const layer=options.layer || 'content';
    if (!['content','sharing','timing',...relations].includes(layer)) throw Error('Unknown account layer');
    const relation=layer==='sharing' ? options.relation || 'object' : layer;
    if (layer==='sharing' && !['object','domain','repost_author','like_object'].includes(relation)) throw Error('Unknown sharing relation');
    const c={layer,relation,threshold:options.threshold ?? 0.25,min_support:options.min_support ?? 1,
      min_events:options.min_events ?? 2,window_seconds:options.window_seconds ?? 300,
      snapshot:relations.includes(layer) ? options.snapshot || null : null,
      basis:layer==='content' ? options.basis || 'predicted' : 'source evidence'};
    if (!Number.isFinite(c.threshold)||c.threshold<0||c.threshold>1) throw Error('Threshold must be in [0,1]');
    if (![c.min_support,c.min_events].every(n=>Number.isInteger(n)&&n>=1&&n<=100000)) throw Error('Support and events must be in 1..100000');
    if (!Number.isFinite(c.window_seconds)||c.window_seconds<0||c.window_seconds>90*86400) throw Error('Timing window must be in 0..90 days');
    return c;
  }

  class Capacity extends Error {}
  function charge(out,name,n) {
    const d=out.diagnostics;
    d[name]+=n;
    if (d[name]>limits[name]) throw new Capacity('Layer exceeded '+name+' budget of '+limits[name]+'. Narrow the period or population. No partial edges exported.');
  }

  function connect(out) {
    if (out.layer==='direct') return;
    const adjacent=new Map();
    for (const {source,target} of out.edges) {
      if (!adjacent.has(source)) adjacent.set(source,[]);
      if (!adjacent.has(target)) adjacent.set(target,[]);
      adjacent.get(source).push(target); adjacent.get(target).push(source);
    }
    const seen=new Set(), owners=new Map();
    for (const a of out.population) {
      if (seen.has(a)) continue;
      if (!adjacent.has(a)) {out.unassigned.push(a);continue;}
      const members=[], todo=[a]; seen.add(a);
      while(todo.length) {
        const current=todo.pop(); members.push(current);
        for(const other of adjacent.get(current)) if(!seen.has(other)) {seen.add(other);todo.push(other);}
      }
      members.sort(H.byText);
      const group={id:out.run_id+'/'+H.fingerprint(members),members,label:'',representative:null};
      out.groups.push(group);
      for(const member of members) owners.set(member,group);
    }
    // Cite one actual edge, using its strongest shared feature. A component's
    // other members can be linked indirectly through different evidence.
    for(const edge of out.edges) {
      const group=owners.get(edge.source);
      if(group.representative && group.representative.score>=edge.score) continue;
      const best=edge.evidence.reduce((a,b)=>(a.weight||0)>=(b.weight||0)?a:b);
      group.representative={source:edge.source,target:edge.target,score:edge.score,feature:best.feature,
        post_ids:best.post_ids,observation_ids:best.observation_ids};
      group.label=out.layer.replaceAll('_',' ')+' · '+(out.feature_labels?.[best.feature] || best.feature);
    }
  }

  function projected(out,features,support,opts={}) {
    const users=new Map(), weights=new Map(), norms=new Map(), candidates=new Map();
    for (const [account,items] of features) {
      if ((support.get(account)?.size || 0)<out.config.min_support || !items.size) continue;
      norms.set(account,0);
      for (const id of items.keys()) {
        if (!users.has(id)) users.set(id,[]);
        users.get(id).push(account);
      }
    }
    const d=out.diagnostics;
    d.eligible_accounts=norms.size; d.feature_count=users.size;
    out.account_features=out.population.map(account=>{
      const items=features.get(account), observations=support.get(account)?.size || 0;
      return {account,eligible:norms.has(account),support:observations,distinct_features:items?.size || 0,
        features:items ? [...items].sort((a,b)=>H.byText(a[0],b[0])).map(([feature,witnesses])=>({feature,source_count:witnesses.length})) : []};
    });
    d.popular_features=[...users].map(([feature,ids])=>({feature,accounts:ids.length}))
      .sort((a,b)=>b.accounts-a.accounts||H.byText(a.feature,b.feature)).slice(0,8);
    if (!norms.size) {out.status='unavailable';out.reason='No observed feature sets meet the support and coverage requirements.';return;}
    for (const [id,accounts] of users) {
      const weight=opts.plain ? 1 : (1+Math.log((norms.size+1)/(accounts.length+1))) *
        (out.layer==='content' && id.startsWith('topic · ') ? 4 : out.layer==='content' && id.startsWith('claim group · ') ? 2 : 1);
      weights.set(id,weight);
      for (const a of accounts) norms.set(a,norms.get(a)+weight);
      accounts.sort(H.byText);
      charge(out,'candidate_updates',accounts.length*(accounts.length-1)/2);
      for (let i=0;i<accounts.length;i++) for(let j=i+1;j<accounts.length;j++) {
        const source=accounts[i],target=accounts[j];
        const key=tuple(source,target);
        if(!candidates.has(key)) candidates.set(key,{source,target,shared:[],common:0});
        const c=candidates.get(key); c.shared.push(id); c.common+=weight;
      }
    }
    d.candidate_pairs=candidates.size;
    for (const c of candidates.values()) {
      const {source,target}=c, left=features.get(source),right=features.get(target);
      if (opts.coverage && opts.coverage.get(source).scope!==opts.coverage.get(target).scope) {
        d.incompatible_scope_pairs++; continue;
      }
      let score=c.common/(norms.get(source)+norms.get(target)-c.common);
      let evidence=[];
      c.shared.sort(H.byText);
      if (out.layer==='timing') {
        for (const id of c.shared) {
          const witness=closest(left.get(id),right.get(id),out.config.window_seconds,out);
          if(witness) evidence.push({feature:id,...witness});
        }
        score=evidence.length/Math.min(left.size,right.size);
        if(evidence.length<out.config.min_events) continue;
      }
      if(score<out.config.threshold) continue;
      const edge={source,target,score:Math.min(1,score),directed:false,left_size:left.size,right_size:right.size,evidence};
      if(out.layer==='timing') {
        edge.event_count=evidence.length;
        charge(out,'witness_refs',evidence.reduce((n,w)=>n+w.post_ids.length+w.observation_ids.length,0));
      } else {
        if(opts.coverage) {
          edge.coverage_left=opts.coverage.get(source);edge.coverage_right=opts.coverage.get(target);
          edge.intersection=c.shared.slice();
        }
        for(const id of c.shared) {
          const a=left.get(id),b=right.get(id);
          charge(out,'witness_refs',a.concat(b).reduce((n,r)=>n+r.post_ids.length+r.observation_ids.length,0));
          evidence.push({feature:id,weight:weights.get(id),accounts_with_feature:users.get(id).length,
            left_count:a.length,right_count:b.length,
            post_ids:uniq(a.concat(b).flatMap(w=>w.post_ids)),observation_ids:uniq(a.concat(b).flatMap(w=>w.observation_ids)),
            ...(opts.coverage ? {neighbor:id} : {})});
        }
      }
      out.edges.push(edge);
    }
  }

  function closest(a,b,windowSeconds,out) {
    let i=0,j=0,best=null;
    while(i<a.length && j<b.length) {
      charge(out,'candidate_updates',1);
      const l=a[i],r=b[j], x=l.occurred_at,y=r.occurred_at;
      const gap=Math.abs((Date.parse(x)-Date.parse(y))*1000 + Number(x.slice(-4,-1))-Number(y.slice(-4,-1)));
      if(gap<=windowSeconds*1e6 && (!best || gap<best.gap_us)) {
        best={gap_us:gap,gap_seconds:gap/1e6,left_at:x,right_at:y,
          left_post_ids:l.post_ids,right_post_ids:r.post_ids,
          post_ids:uniq([...l.post_ids,...r.post_ids]),observation_ids:uniq([...l.observation_ids,...r.observation_ids])};
      }
      if(x<=y) i++; else j++;
    }
    return best;
  }

  function store(out) {
    const features=new Map(),support=new Map();
    function add(account,id,ref) {
      if (!account || !id) return;
      charge(out,'feature_refs',1);
      if(!features.has(account)) {features.set(account,new Map());support.set(account,new Set());}
      const map=features.get(account);
      if(!map.has(id)) map.set(id,[]);
      map.get(id).push(ref);
      support.get(account).add(ref.identity);
    }
    return {features,support,add};
  }

  function behavioral(bundle,h,out,options) {
    const c=out.config, {features,support,add}=store(out);
    const population=new Set(h.records.map(p=>p.account_key));
    out.population=[...population].sort(H.byText);
    const annotations=c.layer==='content' ? H.inputs(bundle,h,options) : null;
    if(annotations) out.feature_labels=Object.fromEntries([...annotations.groups].map(([id,g])=>['claim group · '+id,g.label]));
    const obsSources=new Set();
    const postById=new Map(h.records.map(p=>[p.post_id,p]));
    for (const p of h.records) {
      const when=H.instant(p.timestamp), ref={identity:p.post_id,post_ids:[p.post_id],observation_ids:[],occurred_at:when};
      if (c.layer==='content') {
        const a=annotations.values.get(p.post_id);
        const tokens=new Set((p.text.toLowerCase().normalize('NFKC').match(/[\p{L}\p{N}]+/gu)||[])
          .filter(w=>w.length>1 && !stop.has(w)));
        for (const w of tokens) add(p.account_key,'word · '+(p.language||'und')+' · '+w,ref);
        for (const t of new Set(a.topics)) add(p.account_key,'topic · '+t,ref);
        for (const gid of new Set(a.group_ids)) if(annotations.groups.has(gid)) add(p.account_key,'claim group · '+gid,ref);
      } else if (c.relation==='domain' && p.domain) {
        add(p.account_key,'domain · '+p.domain,ref);
      } else if (['object','timing'].includes(c.relation) && p.canonical_url) {
        const repost=(p.analysis?.post_type||p.metadata.post_type)==='repost';
        if (c.layer==='timing' && repost && p.metadata.repost_of) continue;
        if (c.layer==='timing' && coarse(p.timestamp_precision)) {out.diagnostics.coarse_time_exclusions++;continue;}
        add(p.account_key,'URL · '+p.canonical_url,ref);
      }
    }
    if(['object','timing','repost_author','like_object'].includes(c.relation)) {
      const events=E.actions(bundle,h);
      for (const a of events.actions) {
        if ((c.relation==='like_object') !== (a.action==='like')) continue;
        if (c.relation==='timing' && !a.occurred_at) continue;
        if (c.relation==='timing' && (a.precisions.some(coarse) || a.post_ids.some(id=>coarse(postById.get(id)?.timestamp_precision)))) {
          out.diagnostics.coarse_time_exclusions++;continue;
        }
        const value=c.relation==='repost_author' ? a.target_author_id : a.object_id;
        if (!value) continue;
        if(!a.occurred_at) out.diagnostics.unknown_event_time_observations++;
        population.add(a.actor_key);
        a.observation_ids.forEach(id=>obsSources.add(tuple(a.namespace,id)));
        const id=(c.relation==='repost_author'?'reposted author · ':'object · ')+H.key(a.namespace,value);
        add(a.actor_key,id,{identity:a.evidence_id,post_ids:a.post_ids,observation_ids:a.observation_ids,
          occurred_at:a.occurred_at,observation_times:a.observation_times});
      }
    }
    if(c.layer==='timing') for(const map of features.values()) for(const rows of map.values()) {
      rows.sort((a,b)=>H.byText(a.occurred_at,b.occurred_at)||H.byText(a.identity,b.identity));
    }
    out.population=[...population].sort(H.byText);
    const deps=h.observations.filter(o=>obsSources.has(tuple(o.namespace,o.id))).map(o=>o.content_hash).sort();
    out.run_id='layer/'+H.fingerprint([bundle.algorithm_revision,bundle.source_run_id,h.scope,c,
      h.records.map(r=>[r.post_id,r.source_hash]),annotations?.revision||'',deps]);
    out.diagnostics.definition=c.layer==='content' ? 'Weighted Jaccard over account feature sets: source word types by language, observed topics (4×), recurring claim-group assignments (2×).':
      c.layer==='timing' ? 'One closest in-window posting/repost pair per distinct shared object; fraction of the smaller object set. Repeated posts about one object count once.':
      'Weighted Jaccard of distinct observed '+c.relation+' features. Reposting another author is a directed action; the overlap compares actors with shared destinations.';
    out.diagnostics.normalization=c.layer==='timing'?'Distinct witness objects / smaller account object count.':
      'Each shared feature weighted by 1 + log((eligible accounts + 1)/(accounts with feature + 1)). Fit within this period and layer.';
    projected(out,features,support);
  }

  function relationship(bundle,h,out,pair=null) {
    const c=out.config, available=snapshots(bundle,h);
    const selected=c.snapshot ? available.find(s=>s.key===c.snapshot) : available[0];
    out.snapshot=selected || null;
    if(!selected) {out.status='unavailable';out.reason='No selected snapshot was observed by the cutoff.';return;}
    const rows=h.observations.filter(o=>o.namespace===selected.namespace && o.snapshot_id===selected.id && ['follow','list'].includes(o.kind));
    const pairs=new Map(),decl=new Map(),pop=new Set();
    for(const o of rows) {
      if(o.kind==='list') {
        const k=H.key(o.namespace,o.account_id);
        pop.add(k); decl.set(tuple(k,o.direction),{account_key:k,direction:o.direction,status:o.coverage,scope:o.scope,
          observed_at:H.instant(o.observed_at),snapshot_id:o.snapshot_id,observation_id:o.id});
        continue;
      }
      const source=H.key(o.namespace,o.source_account_id),target=H.key(o.namespace,o.target_account_id);
      pop.add(source);pop.add(target);
      const k=tuple(source,target);
      if(!pairs.has(k)) pairs.set(k,{source,target,ids:[]});
      pairs.get(k).ids.push(o.id);
    }
    out.population=[...pop].sort(H.byText);
    out.run_id='layer/'+H.fingerprint([bundle.algorithm_revision,bundle.dataset_fingerprint,h.scope,c,selected,rows.map(r=>r.content_hash).sort()]);
    out.diagnostics.definition=c.layer==='direct' ? 'Each directed source -> target edge was observed at this snapshot.':
      'Jaccard intersection / union of distinct observed neighbors in the named direction. Only same-snapshot, same-scope complete or partial declarations are compared.';
    out.diagnostics.normalization=c.layer==='direct'?'Unique directed endpoints; no similarity score.':'Unweighted Jaccard. Empty, unavailable and unknown lists receive no score.';
    out.coverage=[...decl.values()];
    if(c.layer==='direct') {
      for(const p of pairs.values()) {
        charge(out,'witness_refs',p.ids.length);
        out.edges.push({source:p.source,target:p.target,directed:true,score:null,
          reciprocal:p.source!==p.target && pairs.has(tuple(p.target,p.source)),evidence:[{feature:'observed follow',
          post_ids:[],observation_ids:uniq(p.ids),snapshot_id:selected.id,observed_at:selected.observed_at}]});
      }
      out.diagnostics.eligible_accounts=pop.size;
      return;
    }
    const direction=c.layer==='shared_following'?'following':'followers';
    const {features,support,add}=store(out),coverage=new Map();
    for (const d of decl.values()) if(d.direction===direction && ['complete','partial'].includes(d.status)) coverage.set(d.account_key,d);
    for (const p of pairs.values()) {
      const [owner,neighbor]=direction==='following'?[p.source,p.target]:[p.target,p.source];
      if((pair ? pair.includes(owner) : coverage.has(owner))) add(owner,neighbor,{identity:neighbor,post_ids:[],observation_ids:uniq(p.ids)});
    }
    if(pair) {
      const [source,target]=pair, left=features.get(source) || new Map(),right=features.get(target) || new Map();
      const intersection=[...left.keys()].filter(k=>right.has(k)).sort(H.byText);
      const a=decl.get(tuple(source,direction)), b=decl.get(tuple(target,direction));
      let reason=null;
      if(!coverage.has(source)||!coverage.has(target)) reason='Unknown or unavailable list coverage.';
      else if(a.scope!==b.scope) reason='List scopes differ.';
      else if(Math.min(left.size,right.size)<c.min_support) reason='Empty or insufficiently observed list.';
      out.pair={source,target,direction,score:reason ? null : intersection.length/(left.size+right.size-intersection.length),
        reason,coverage_left:a || {status:'unknown'},coverage_right:b || {status:'unknown'},
        left_size:left.size,right_size:right.size,intersection,
        evidence:intersection.map(n=>({feature:n,neighbor:n,post_ids:[],
          observation_ids:uniq([...left.get(n)[0].observation_ids,...right.get(n)[0].observation_ids])}))};
      return;
    }
    projected(out,features,support,{coverage,plain:true});
  }

  function overlap(bundle,h,source,target,options={}) {
    const layer=options.layer || 'shared_following';
    if(!['shared_following','shared_followers'].includes(layer)) throw Error('Choose a neighbor projection for overlap.');
    const namespace=JSON.parse(source)[0];
    const unavailable=reason=>({source,target,score:null,reason,snapshot:null,left_size:null,right_size:null,intersection:[],evidence:[]});
    if(namespace!==JSON.parse(target)[0]) return unavailable('Endpoints belong to different namespaces.');
    const snapshot=snapshots(bundle,h).find(s=>s.namespace===namespace && (!options.snapshot || s.key===options.snapshot || s.id===options.snapshot));
    if(!snapshot) return unavailable('No aligned snapshot for these endpoints.');
    const c=config({...options,layer,snapshot:snapshot.key}), out={config:c,layer,diagnostics:{feature_refs:0}};
    relationship(bundle,h,out,[source,target]);
    return out.pair ? {...out.pair,snapshot:out.snapshot,run_id:out.run_id} : unavailable(out.reason);
  }

  function run(bundle,h,options={}) {
    const c=config(options);
    const out={schema_version:'account-layer/1',run_id:'layer/'+H.fingerprint([bundle.source_run_id,h.scope,c]),
      layer:c.layer,relation:c.relation,config:c,scope:h.scope,status:'ready',reason:null,population:[],
      groups:[],unassigned:[],edges:[],diagnostics:{limits:{...limits},feature_refs:0,candidate_updates:0,
        candidate_pairs:0,witness_refs:0,eligible_accounts:0,coarse_time_exclusions:0,unknown_event_time_observations:0,incompatible_scope_pairs:0,
        algorithm:'Connected components of threshold-qualified positive edges; isolates unassigned. Direct follows are unclustered.'}};
    try {
      if(relations.includes(c.layer)) relationship(bundle,h,out);
      else behavioral(bundle,h,out,options);
      out.edges.sort((a,b)=>H.byText(a.source,b.source)||H.byText(a.target,b.target));
      connect(out);
    } catch(error) {
      if(!(error instanceof Capacity)) throw error;
      out.status='limited';out.reason=error.message;out.edges=[];out.groups=[];out.unassigned=[...out.population];
    }
    return out;
  }
  function* comparisonSteps(bundle,history,account,other,key,resolve) {
    const same=other.scope.start===history.scope.start && other.scope.end===history.scope.end && other.scope.as_of===history.scope.as_of;
    const memberships={},pair_edges={},neighbors={};
    const projections=['content','sharing','timing','shared_following','shared_followers'];
    for(const [i,layer] of projections.entries()) {
      yield {layer,index:i+1,total:projections.length};
      const left=resolve(history,layer),right=same?left:resolve(other,layer);
      const item=(r,k)=>({run_id:r.run_id,status:r.status,reason:r.reason,scope:r.scope,
        config:r.config,snapshot:r.snapshot || null,group:r.groups.find(g=>g.members.includes(k)) || null});
      memberships[layer]={left:item(left,account),right:item(right,key)};
      if(same && account!==key)pair_edges[layer]=left.edges.find(e=>[e.source,e.target].includes(key) && [e.source,e.target].includes(account)) || null;
      if(!['shared_following','shared_followers'].includes(layer))continue;
      const sameSnapshot=left.snapshot && right.snapshot && left.snapshot.key===right.snapshot.key;
      neighbors[layer]=sameSnapshot && account!==key ? overlap(bundle,history,account,key,{layer,snapshot:left.snapshot.key}) :
        {score:null,reason:account===key?'Choose two distinct accounts.':'Two aligned snapshots are required.',
          left_snapshot:left.snapshot,right_snapshot:right.snapshot};
    }
    return {memberships,pair_edges,neighbors};
  }
  function compare(bundle,history,account,other,key,resolve) {
    const steps=comparisonSteps(bundle,history,account,other,key,resolve);
    let step=steps.next();
    while(!step.done)step=steps.next();
    return step.value;
  }
  return {run,snapshots,overlap,compare,comparisonSteps};
})();
if(typeof module!=='undefined' && module.exports) module.exports=AccountLayers;
