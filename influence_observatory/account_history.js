/* Time-bounded history for the account desk and the offline Node export. */
const AccountHistory = (() => {
  const key = (namespace, id) => JSON.stringify([namespace, id]);
  const byText = (a, b) => a < b ? -1 : a > b ? 1 : 0;
  function instant(value, endOfDay = false) {
    if (value == null || value === '') return null;
    const parts = /^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?(Z|[+-]\d{2}:\d{2}))?$/.exec(value);
    if (!parts) throw Error('Use a calendar date or an ISO timestamp with timezone and up to six fractional digits.');
    const day = parts[1], dayMS = Date.parse(day + 'T00:00:00Z');
    if (!Number.isFinite(dayMS) || new Date(dayMS).toISOString().slice(0,10) !== day) throw Error('Invalid calendar date.');
    const time = parts[2] || (endOfDay ? '23:59' : '00:00');
    const seconds = parts[3] || (!parts[2] && endOfDay ? '59' : '00');
    if (Number(time.slice(0,2)) > 23 || Number(time.slice(3)) > 59 || Number(seconds) > 59) throw Error('Invalid clock time.');
    const ms = Date.parse(day+'T'+time+':'+seconds+(parts[5] || 'Z'));
    if (!Number.isFinite(ms)) throw Error('Invalid UTC offset.');
    const fraction = (parts[4] || (!parts[2] && endOfDay ? '999999' : '')).padEnd(6,'0');
    return new Date(ms).toISOString().slice(0,19)+'.'+fraction+'Z';
  }
  function history(bundle, period = {}) {
    if (bundle?.schema_version !== 'account-history/1') throw Error('Unsupported account workspace schema.');
    const imported = bundle.post_manifest?.config || {};
    const start = instant(period.start || imported.start);
    const end = instant(period.end || imported.end, true);
    const as_of = instant(period.as_of || end, true);
    if (start && end && start > end) throw Error('Start is after end.');
    const scope = {start,end,as_of,timezone:'UTC', boundaries:'inclusive', coverage:'collection completeness unknown'};
    const accounts = new Map(), records = [], undated = [];
    function entry(ns,id) {
      if (!id) return null;
      const k = key(ns,id);
      if (!accounts.has(k)) accounts.set(k, {key:k,id,namespace:ns,display_name:'',post_count:0,dated_count:0,
        undated_count:0,period_count:0,first:null,last:null,boundary:true});
      return accounts.get(k);
    }
    let excluded = 0;
    for (const r of bundle.records) {
      if (!r.account_key || r.quality_flags.some(f => f === 'conflicting_id' || f === 'time_filter_unresolved')) { excluded++; continue; }
      const a = entry(r.platform_namespace,r.source_account_id);
      if (a.key !== r.account_key) throw Error('Invalid account key on '+r.post_id);
      a.post_count++; a.boundary = false;
      if (r.display_name) a.display_name = r.display_name;
      const date = instant(r.timestamp);
      if (!date) { a.undated_count++; undated.push(r); continue; }
      a.dated_count++;
      if (!a.first || date < a.first) a.first = date;
      if (!a.last || date > a.last) a.last = date;
      if ((!start || date >= start) && (!end || date <= end)) { records.push(r); a.period_count++; }
    }
    records.sort((a,b)=>byText(instant(a.timestamp),instant(b.timestamp)) || byText(a.post_id,b.post_id));
    const observations = bundle.observations.filter(r=>r.eligible && (!as_of || instant(r.observed_at)<=as_of));
    const endpoints = ['source_account_id','target_account_id','account_id','actor_id','target_author_id'];
    for (const r of observations) for (const field of endpoints) if (r[field]) entry(r.namespace,r[field]);
    for (const r of bundle.observations) if(r.kind==='account_metric' && r.flags?.includes('measurement_conflict') &&
      !r.flags.includes('conflicting_id') && (!as_of || instant(r.observed_at)<=as_of)) entry(r.namespace,r.account_id);
    const directory = [...accounts.values()].sort((a,b)=>byText(a.key,b.key));
    return {schema_version:'history/1',scope,directory,records,undated,observations,excluded_posts:excluded,
      issues:bundle.observation_manifest?.issues || [],dataset_fingerprint:bundle.dataset_fingerprint};
  }
  function canonical(value) {
    if (Array.isArray(value)) return '['+value.map(canonical).join(',')+']';
    if (value && typeof value === 'object') return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+canonical(value[k])).join(',')+'}';
    return JSON.stringify(value);
  }
  // Scoped compact checksums for derived views. Source and dataset hashes are SHA-256.
  function fingerprint(value) {
    const text=canonical(value); let h=2166136261, g=5381;
    for (let i=0;i<text.length;i++) { h=Math.imul(h^text.charCodeAt(i),16777619); g=Math.imul(g,33)^text.charCodeAt(i); }
    return [h,g].map(n=>(n>>>0).toString(16).padStart(8,'0')).join('');
  }
  const guards = {stance:new Set(['support','opposition','mixed_conditional','explicit_neutrality','unclear','no_explicit_author_stance']),
    frame:new Set(['problem','cause','remedy','evaluation'])};
  function validSpan(r,e) {
    if (!e || !['text','quoted_text'].includes(e.field)) return false;
    const original=e.field==='text'?r.text:r.analysis?.context?.quoted_text;
    return typeof original==='string' && Number.isInteger(e.start) && Number.isInteger(e.end) && e.start>=0 && e.end>e.start &&
      e.end<=[...original].length && [...original].slice(e.start,e.end).join('')===e.text;
  }
  function reviewEvents(bundle, session) {
    if (!session || session.format!=='influence-observatory/narrative-review/1' ||
        session.analysis_schema!==bundle.narrative.schema_version || session.run_id!==bundle.narrative.run_id ||
        session.dataset_fingerprint!==bundle.dataset_fingerprint || !Array.isArray(session.events))
      throw Error('Reassessment required. Narrative review belongs to a different source, analysis run or schema.');
    const records=new Map(bundle.records.map(r=>[r.post_id,r])),groups=new Set(bundle.groups.map(g=>g.id));
    const seen=new Set();
    for(const e of session.events) {
      if(!e || typeof e.id!=='string' || !e.id || seen.has(e.id) || typeof e.item!=='string' ||
         typeof e.reviewer!=='string' || !e.reviewer.trim() || !Number.isFinite(Date.parse(e.at)))
        throw Error('Invalid or repeated narrative event.');
      seen.add(e.id);
      const r=records.get(e.owner);
      if(e.kind==='label' ? !groups.has(e.owner) : !r) throw Error('Invalid narrative review owner.');
      const a=r?.analysis;
      if(e.kind==='workflow') {
        if(e.item!=='' || e.action!=='save' || !['unreviewed','reviewed','deferred'].includes(e.value?.status) ||
           typeof e.value.note!=='string' || typeof e.value.bookmarked!=='boolean') throw Error('Invalid workflow entry.');
        continue;
      }
      if(!['accept','reject','correct'].includes(e.action)) throw Error('Invalid review decision.');
      const v=e.value, isCorrection=e.action==='correct';
      if(!isCorrection && v!==null) throw Error('Unexpected review value.');
      if(e.kind==='manual') {
        if(!/^[a-f0-9]{32}$/.test(e.item) || e.action==='accept' ||
          (isCorrection && (!guards[v?.kind]?.has(v.label) || !validSpan(r,v.evidence) || !validVoice(v) ||
                             typeof v.target!=='string' || !v.target.trim()))) throw Error('Invalid manual evidence.');
        continue;
      }
      if(e.kind==='label' || e.kind==='assignment') {
        if(e.kind==='label' ? e.item!=='' : e.item?!a?.group_ids.includes(e.item):!isCorrection)
          throw Error('Unknown group assignment.');
        if(isCorrection && (typeof v!=='string' || !v.trim() || (e.kind==='assignment' && !groups.has(v))))
          throw Error('Invalid group correction.');
      } else {
        const candidates=e.kind==='stance'?a?.stances:e.kind==='frame'?a?.frames:
          (e.kind==='speaker'||e.kind==='target') && a?[...a.stances,...a.frames,...a.claims]:null;
        if(!candidates?.some(item=>item.id===e.item)) throw Error('Unknown original annotation.');
        if(isCorrection && (guards[e.kind]?!guards[e.kind].has(v):e.kind==='speaker'?!validVoice(v):
            typeof v!=='string'||!v.trim())) throw Error('Invalid corrected annotation.');
      }
    }
    return session.events;
  }
  // A review's notes, bookmarks and status do not change the account's annotations.
  function annotationEvents(events) {
    return events.filter(e=>e.kind!=='workflow');
  }
  function validVoice(v) {
    return v && typeof v.speaker==='string' && !!v.speaker.trim() && ['author','attributed','unattributed'].includes(v.speaker_role);
  }
  function effective(r, events = [], openEnglish = false, openModel = false) {
    const a = r.analysis;
    const decisions = new Map(events.map(e=>[key(e.kind,e.item),e]));
    const decision = (kind,id)=>decisions.get(key(kind,id));
    function annotation(kind, pred) {
      if (openEnglish) {
        const t=pred.target_evidence, e=pred.evidence;
        const mention = openModel && pred.basis==='contextual' && t===null ||
          validSpan(r,t) && t.field===e?.field && t.start>=e.start && t.end<=e.end;
        if (!mention || !validSpan(r,e) ||
            (openModel && !['explicit','evaluative','contextual'].includes(pred.basis)) ||
            (kind==='stance' && !guards.stance.has(pred.label)) || (kind==='claim' && pred.label!==e.text))
          throw Error('Invalid English reading or target evidence on '+r.post_id);
      }
      const label=decision(kind,pred.id), speaker=decision('speaker',pred.id), target=decision('target',pred.id);
      if ([label,speaker,target].some(d=>d?.action==='reject')) return null;
      const item={...pred};
      if (openModel && [label,speaker,target].some(d=>d?.action==='correct')) {
        item.original_basis=pred.basis;
        item.basis='reviewer';
      }
      if (label?.action==='correct' && guards[kind]?.has(label.value)) item.label=label.value;
      if (target?.action==='correct' && typeof target.value==='string') {
        item.target=target.value; item.target_id='reviewed:'+target.value;
        if (openEnglish) {
          item.original_target_evidence=item.target_evidence;
          delete item.target_evidence;
        }
      }
      if (speaker?.action==='correct') Object.assign(item,{speaker:speaker.value.speaker,speaker_role:speaker.value.speaker_role});
      if (!validSpan(r,item.evidence)) throw Error('Invalid source evidence on '+r.post_id);
      return item;
    }
    const output = {};
    for (const [kind,field] of [['claim','claims'],['stance','stances'],['frame','frames']])
      output[field]=(a?.[field] || []).map(item=>annotation(kind,item)).filter(Boolean);
    for (const e of decisions.values()) {
      if (e.kind!=='manual' || e.action!=='correct') continue;
      const v=e.value;
      if (!v || !guards[v.kind]?.has(v.label) || !validSpan(r,v.evidence)) throw Error('Invalid reviewed evidence for '+r.post_id);
      output[v.kind==='stance'?'stances':'frames'].push({...v,id:e.item,target_id:'reviewed:'+v.target});
    }
    const assigned=new Set(a?.group_ids || []);
    for (const e of decisions.values()) if (e.kind==='assignment') {
      if (e.action==='reject' || e.action==='correct') assigned.delete(e.item);
      if (e.action==='correct') assigned.add(e.value);
    }
    // In this profile the target index is derived from stance occurrences.
    const topics=openEnglish ? [...new Set(output.stances.map(s=>s.target))].sort(byText) : a?.topics || [];
    return {...output, group_ids:[...assigned], topics};
  }
  const prepared = new WeakMap();
  function inputs(bundle,h,opts={}) {
    const basis=opts.basis || 'predicted';
    if (!['predicted','reviewed'].includes(basis)) throw Error('Choose a predicted or reviewed basis.');
    const events=basis==='reviewed' ? (opts.events || []) : [];
    const identity=canonical(events), revision=fingerprint(events);
    const cached=prepared.get(h);
    if (cached?.basis===basis && cached.identity===identity) return cached;
    const byOwner=new Map(), labels=new Map(), groups=new Map(), values=new Map();
    for (const e of events) {
      if (!byOwner.has(e.owner)) byOwner.set(e.owner,[]);
      byOwner.get(e.owner).push(e);
      if (e.kind==='label') labels.set(e.owner,e);
    }
    const catalog=new Map((bundle.groups || []).map(g=>[g.id,g]));
    for (const r of h.records) {
      const a=effective(r,byOwner.get(r.post_id),bundle.narrative?.schema_version==='narrative/2',
        bundle.narrative?.backend?.name==='open-model');
      values.set(r.post_id,a);
      for (const id of a.group_ids) {
        if (!catalog.has(id)) continue;
        if (!groups.has(id)) groups.set(id,{id,post_ids:[],wordings:new Set(),label:null});
        const group=groups.get(id);
        group.post_ids.push(r.post_id);
        const claim=a.claims.find(c=>c.group_id===id);
        if (claim) {
          group.wordings.add(claim.label.normalize('NFKC').toLowerCase().replace(/[.!]+$/,''));
          if (!group.label) group.label=claim.label;
        }
      }
    }
    for (const [id,g] of groups) {
      const review=labels.get(id);
      if (g.post_ids.length<2 || review?.action==='reject') {groups.delete(id);continue;}
      g.label=review?.action==='correct'?review.value:g.label || 'Reviewer-assigned group';
      g.kind=catalog.get(id).kind==='candidate_narrative' && g.wordings.size>=2?'candidate_narrative':'claim_group';
      delete g.wordings;
    }
    const result={basis,revision,identity,values,groups}; prepared.set(h,result); return result;
  }
  function bins() {
    const counts=new Map();
    return {add(label,id) {
      if (!label) return;
      if (!counts.has(label)) counts.set(label,{label,count:0,ids:new Set()});
      const v=counts.get(label);v.count++;v.ids.add(id);
    }, rows() {
      return [...counts.values()].map(v=>({label:v.label,count:v.count,post_ids:[...v.ids]}))
        .sort((a,b)=>b.count-a.count || byText(a.label,b.label));
    }};
  }
  function profile(bundle,h,accountKey,opts={}) {
    const who=h.directory.find(a=>a.key===accountKey);
    if (!who) throw Error('Account is outside the available directory.');
    const data=inputs(bundle,h,opts), records=h.records.filter(r=>r.account_key===accountKey);
    const fields=['types','topics','claims','narratives','claim_groups','candidate_narratives','stances','reported','frames','sources','objects','timeline','texts'];
    const distributions=Object.fromEntries(fields.map(k=>[k,bins()]));
    const add=(k,label,id)=>distributions[k].add(label,id);
    const counts={posts:records.length,analyzed:0,partial:0,abstained:0,unsupported:0,unavailable:0,known_types:0,with_url:0};
    const sequence=[],typed=new Set(['original','quote','reply','repost']);
    for (const r of records) {
      const id=r.post_id, a=data.values.get(id), status=r.analysis?.analysis_status;
      const statusKey=status==='unsupported_language'?'unsupported':status;
      if (['analyzed','partial','abstained','unsupported'].includes(statusKey)) counts[statusKey]++;
      else counts.unavailable++;
      const type=typed.has(r.metadata.post_type)?r.metadata.post_type:'unknown';
      add('types',type,id); if(type!=='unknown') counts.known_types++;
      add('timeline',instant(r.timestamp).slice(0,10),id);
      add('texts',r.text.normalize('NFKC').toLowerCase().trim().replace(/\s+/g,' '),id);
      if(r.domain) { add('sources',r.domain,id); counts.with_url++; }
      if(r.canonical_url) add('objects',r.canonical_url,id);
      if(r.metadata.repost_of) add('objects',key(r.platform_namespace,r.metadata.repost_of),id);
      for(const topic of a.topics) add('topics',topic,id);
      for(const c of a.claims) add('claims',c.label,id);
      for(const gid of a.group_ids) {
        const g=data.groups.get(gid);
        if(g) { add('narratives',g.label,id); add(g.kind==='candidate_narrative'?'candidate_narratives':'claim_groups',g.label,id); }
      }
      for(const f of a.frames) add('frames',f.label+' · '+f.speaker_role,id);
      for(const s of a.stances) {
        const label=s.target+' · '+s.label;
        if (bundle.narrative?.schema_version==='narrative/2' && s.label==='no_explicit_author_stance') {
          add('reported',label,id);
        } else if(s.speaker_role==='author' && type!=='repost' && s.evidence.field==='text') {
          add('stances',label,id);
          sequence.push({...s,post_id:id,timestamp:r.timestamp,source_hash:r.source_hash,post_type:type});
        } else add('reported',label+' · '+s.speaker,id);
      }
    }
    const rows=Object.fromEntries(fields.map(k=>[k,distributions[k].rows()]));
    rows.timeline.sort((a,b)=>byText(a.label,b.label));
    const targetTimes=new Map();
    for(const s of sequence) {
      if(!['support','opposition'].includes(s.label)) continue;
      if(!targetTimes.has(s.target)) targetTimes.set(s.target,new Map());
      const times=targetTimes.get(s.target), t=instant(s.timestamp);
      if(!times.has(t)) times.set(t,new Set());
      times.get(t).add(s.label);
    }
    const transitions=[];
    for(const [target,times] of targetTimes) {
      let previous=null,changes=0,observations=0,ambiguous=0;
      for(const labels of times.values()) {
        if(labels.size!==1) {previous=null;ambiguous++;continue;}
        const label=[...labels][0]; if(previous && previous!==label) changes++;
        previous=label; observations++;
      }
      transitions.push({target,changes,observations,ambiguous_same_time:ambiguous});
    }
    const first=records[0]?.timestamp || null,last=records.at(-1)?.timestamp || null;
    const day=s=>Date.parse(s.slice(0,10)+'T00:00:00Z');
    const days=h.scope.start && h.scope.end?(day(h.scope.end)-day(h.scope.start))/86400000+1:null;
    const descriptors=[];
    for(const kind of ['repost','original']) {
      const n=rows.types.find(r=>r.label===kind)?.count || 0;
      if(n>=2 && n/counts.known_types>0.5) descriptors.push({label:'Mostly '+kind+' among known types',numerator:n,denominator:counts.known_types});
    }
    const selectedIds=new Set(records.map(r=>r.post_id));
    const representatives=records.length?[records[0].post_id,...(records.length>1?[records.at(-1).post_id]:[])]:[];
    const description=[counts.posts+' dated posts in this period; '+who.undated_count+' undated in the inventory.'];
    if(rows.topics.length) description.push('Most frequent annotated topic: '+rows.topics[0].label+' ('+rows.topics[0].count+' posts).');
    for(const t of transitions) description.push(t.target+': '+t.changes+' observed change(s) across '+t.observations+' dated directional readings.');
    return {schema_version:'account-profile/1',key:accountKey,scope:h.scope,basis:data.basis,annotation_revision:data.revision,
      source_run_id:bundle.source_run_id,counts,...rows,first,last,available_posts:who.post_count,undated_count:who.undated_count,
      sequence,transitions,representatives,descriptors,
      rate:{days,posts_per_calendar_day:days?counts.posts/days:null},summary:description.join(' '),
      groups:[...data.groups.values()].filter(g=>g.post_ids.some(id=>selectedIds.has(id)))};
  }
  function compare(a,b) {
    if(a.source_run_id!==b.source_run_id || a.basis!==b.basis || a.annotation_revision!==b.annotation_revision)
      throw Error('Profiles require a common source run and annotation basis.');
    const overlap={};
    for(const k of ['topics','claims','sources','objects','frames']) {
      const left=new Map(a[k].map(v=>[v.label,v])),right=new Map(b[k].map(v=>[v.label,v]));
      const shared=[...left.keys()].filter(id=>right.has(id)).map(label=>({label,left:left.get(label),right:right.get(label)}));
      const union=new Set([...left.keys(),...right.keys()]).size;
      overlap[k]={metric:'set Jaccard',left_size:left.size,right_size:right.size,shared,union,
        score:left.size && right.size?shared.length/union:null};
    }
    return {schema_version:'account-comparison/1',left:a.key,right:b.key,overlap,positions:{left:a.sequence,right:b.sequence},
      coverage:{left:{posts:a.counts.posts,scope:a.scope},right:{posts:b.counts.posts,scope:b.scope}}};
  }
  return {key,byText,instant,history,canonical,fingerprint,validSpan,reviewEvents,annotationEvents,inputs,effective,profile,compare};
})();
if (typeof module !== 'undefined' && module.exports) module.exports = AccountHistory;
