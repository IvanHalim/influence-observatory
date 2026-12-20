/* Offline account viewer. AccountHistory is the same analytical code used by the CLI. */
function startAccountDesk(report) {
  const bundle = report.accounts;
  if (!bundle) return;
  const el = id => document.getElementById(id);
  const engine = AccountHistory;
  el('accountDesk').hidden = false;
  if (el('accountLink')) el('accountLink').hidden = false;
  const message = (value, error = false) => {
    el('acMessage').textContent = value;
    el('acMessage').dataset.error = String(error);
  };
  const node = (tag, value, cls) => {
    const element = document.createElement(tag);
    if (value != null) element.textContent = value;
    if (cls) element.className = cls;
    return element;
  };
  const description = s => node('p',s,'ac-sub');
  const heading = s => node('h4',s);
  const human = s => String(s ?? 'Unknown').replaceAll('_',' ');
  const short = s => [...String(s || '(no text)')].slice(0,100).join('');
  const action = (title, handler, cls) => {
    const b = node('button',title,cls);
    b.type = 'button'; b.onclick = handler;
    return b;
  };
  function table(headers, rows, empty = 'No matching records.') {
    if (!rows.length) return description(empty);
    const box = node('div',null,'ac-table'), t = node('table',null,headers.length>3?'ac-wide':''), head = t.createTHead().insertRow();
    for (const text of headers) {const th = node('th',text); th.scope = 'col'; head.append(th);}
    const body = t.createTBody(), size=25;
    let index=0;
    function fill(){
      body.replaceChildren();
      for (const row of rows.slice(index*size,(index+1)*size)) {
        const tr = body.insertRow();
        for (const v of row) {
          const td = tr.insertCell();
          if (v instanceof Node) td.append(v);
          else td.textContent = v == null || v === '' ? 'Unknown' : String(v);
        }
      }
      if(rows.length>size){back.disabled=!index;forward.disabled=(index+1)*size>=rows.length;
        count.textContent='Page '+(index+1)+' of '+Math.ceil(rows.length/size)+' · '+rows.length+' rows';}
    }
    const count=description(''),back=action('Previous rows',()=>{index--;fill();}),forward=action('Next rows',()=>{index++;fill();});
    box.append(t); if(rows.length>size){const nav=node('div',null,'ac-actions');nav.append(back,count,forward);box.append(nav);}fill();
    return box;
  }
  function jsonDetail(title, value) {
    const d = node('details'); d.append(node('summary',title),node('pre',JSON.stringify(value,null,2))); return d;
  }
  function download(payload,name) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)+'\n'],{type:'application/json'}));
    const a = node('a'); a.href = url; a.download = name; a.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  const keyOf = (ns,id) => JSON.stringify([ns,id]);
  const eventFormat = 'influence-observatory/account-review/1';
  const states = ['unreviewed','reviewed','deferred'];
  const pages = 12;
  const storageKey = 'observatory-account-review:'+JSON.stringify([bundle.schema_version,bundle.dataset_fingerprint,bundle.run_id]);
  const viewKey = storageKey+':view';
  function localRead(key) {
    try {return localStorage.getItem(key);} catch {return null;}
  }
  const defaults = {start:'',end:'',as_of:'',selected:'',search:'',reviewFilter:'',tab:'history',basis:'predicted',page:0,
    compareKey:'',otherPeriod:false,otherStart:'',otherEnd:'',otherCutoff:'',
    layer:'content',relation:'object',snapshot:'',threshold:'',minSupport:'',minEvents:'',windowSeconds:'',
    focus:false,mutual:false,experimental:true,pairFilter:'all',maxPairs:'',lookback:''};
  let view = {...defaults}, history, accountMap, selectedPosts = [], current, events = [], last = new Map(), sourcePage = 0;
  let annotationRevision = 'predicted', narrativeEvents = [], basisAvailable = true;
  let generation = 0;
  let profileCache = new Map(),layerCache = new Map(),annotationCounts = new Map();
  const records = new Map(bundle.records.map(r=>[r.post_id,r]));
  const objectSource = new Map(bundle.records.map(r=>[keyOf(r.platform_namespace,r.source_post_id),r]));
  const observations = new Map(bundle.observations.map(o=>[keyOf(o.namespace,o.id),o]));
  const allAccountKeys = new Set(bundle.records.map(r=>r.account_key).filter(Boolean));
  for (const o of bundle.observations) {
    const unresolved=o.kind==='account_metric' && o.flags?.includes('measurement_conflict') && !o.flags.includes('conflicting_id');
    if (o.eligible || unresolved) for (const k of ['source_account_id','target_account_id','account_id','actor_id','target_author_id']) {
      if (o[k]) allAccountKeys.add(keyOf(o.namespace,o[k]));
    }
  }
  const rawImport = new Map((report.ingestion?.records || []).map(r=>[r.post_id,r]));
  const dateString = s => !s || /^\d{4}-\d{2}-\d{2}$/.test(s) && Number.isFinite(Date.parse(s));
  const accountScope = () => ({start:view.start,end:view.end,as_of:view.as_of,basis:view.basis,annotation_revision:annotationRevision});
  const subject = e => JSON.stringify([e.kind,e.key,e.scope.start,e.scope.end,e.scope.as_of,e.scope.basis,
    e.scope.annotation_revision,e.candidate_id || '',e.comparison?.run_id || '']);
  const latest = (key,kind = 'account',candidate_id = '',comparison = null) => last.get(subject({kind,key,candidate_id,comparison,scope:accountScope()}));
  const noteState = key => latest(key)?.value || {status:'unreviewed',note:'',bookmarked:false};
  function syncView() {
    try {localStorage.setItem(viewKey,JSON.stringify(view));} catch { /* The current tab still has its selection. */ }
  }
  function validReviewEvent(e) {
    if (!e || typeof e.id !== 'string' || !/^[a-f0-9]{32}$/.test(e.id) || typeof e.at !== 'string' ||
        !Number.isFinite(Date.parse(e.at)) || typeof e.reviewer !== 'string' || !e.reviewer.trim() || e.reviewer.length>120 ||
        !allAccountKeys.has(e.key) || !e.scope || !['predicted','reviewed'].includes(e.scope.basis) ||
        typeof e.scope.annotation_revision !== 'string') return false;
    for (const field of ['start','end','as_of']) if (typeof e.scope[field]!=='string' || !dateString(e.scope[field])) return false;
    if (e.scope.start && e.scope.end && e.scope.end<e.scope.start) return false;
    if (e.kind==='contradiction') {
      const c=e.comparison;
      if(typeof e.candidate_id!=='string' || !e.candidate_id || !c || c.id!==e.candidate_id ||
         typeof c.run_id!=='string' || !c.run_id || !Object.hasOwn(relationTitles,c.relation) ||
         !e.value || !Object.hasOwn(outcomeTitles,e.value.outcome) || typeof e.value.note!=='string' ||
         e.value.note.length>10000 || c.left?.post_id===c.right?.post_id)return false;
      return [c.left,c.right].every(side=>{
        const r=records.get(side?.post_id);
        return r && r.account_key===e.key && r.source_hash===side.source_hash && engine.validSpan(r,side.evidence);
      });
    }
    return e.kind === 'account' && !e.candidate_id && !!e.value && states.includes(e.value.status) &&
      typeof e.value.bookmarked === 'boolean' && typeof e.value.note === 'string' && e.value.note.length <= 10000;
  }
  function reviewFile(historyEvents = events) {
    return {format:eventFormat,schema_version:bundle.schema_version,run_id:bundle.run_id,
      dataset_fingerprint:bundle.dataset_fingerprint,events:historyEvents};
  }
  function validateReviewFile(value) {
    if (value?.format !== eventFormat || value.schema_version !== bundle.schema_version ||
        value.run_id !== bundle.run_id || value.dataset_fingerprint !== bundle.dataset_fingerprint)
      throw Error('The review format, dataset or analysis run differs. Open the original report for archived reviews.');
    if (!Array.isArray(value.events)) throw Error('Missing review event history.');
    const seen = new Set();
    for (const e of value.events) {
      if (!validReviewEvent(e) || seen.has(e.id)) throw Error('Invalid or duplicate review event.');
      seen.add(e.id);
    }
    return value.events;
  }
  function mergeReview(local,incoming) {
    const ids = new Map(local.map(e=>[e.id,e]));
    const group = historyEvents => {
      const grouped = new Map();
      for (const e of historyEvents) {
        const key = subject(e);
        if (!grouped.has(key)) grouped.set(key,[]);
        grouped.get(key).push(e.id);
      }
      return grouped;
    };
    const existing = group(local);
    for (const e of incoming) if (ids.has(e.id) && JSON.stringify(ids.get(e.id))!==JSON.stringify(e))
      throw Error('A review event has conflicting contents. No events were merged.');
    for (const [k,entry] of group(incoming)) {
      const prior = existing.get(k) || [];
      if (entry.slice(0,Math.min(entry.length,prior.length)).some((id,i)=>id!==prior[i]))
        throw Error('Conflicting histories for this selection. Both files can be kept for comparison.');
    }
    return local.concat(incoming.filter(e=>!ids.has(e.id)));
  }
  function setEvents(newEvents) {events = newEvents; last = new Map(events.map(e=>[subject(e),e]));}
  function persist(newEvents,notice) {
    const saved = localRead(storageKey);
    if (saved) newEvents = mergeReview(newEvents,validateReviewFile(JSON.parse(saved)));
    setEvents(newEvents);
    try {localStorage.setItem(storageKey,JSON.stringify(reviewFile()));message(notice);}
    catch {message('Browser storage unavailable. Export this tab’s account reviews before closing.',true);}
  }
  function saveEvent(kind,key,value,extra = {}) {
    const id = [...crypto.getRandomValues(new Uint8Array(16))].map(x=>x.toString(16).padStart(2,'0')).join('');
    const e = {id,kind,key,scope:accountScope(),at:new Date().toISOString(),
      reviewer:el('acReviewer').value.trim() || 'local reviewer',value,...extra};
    try {
      if (!validReviewEvent(e)) throw Error('Invalid review fields.');
      persist([...events,e],'Review saved for this account and analysis selection.');
      redraw();
    } catch (error) {message(error.message,true);}
  }
  function showEvidence(title,...elements) {
    const dest = el('acEvidenceBody');
    dest.replaceChildren(node('h3',title),...elements);
    if (!el('acEvidence').open) el('acEvidence').showModal();
  }
  el('acClose').onclick = () => el('acEvidence').close();
  function sourceDetails(r) {
    const result = [description([r.platform_namespace,r.source_account_id || 'Unknown account',r.timestamp || 'Missing publication time',
      human(r.metadata?.post_type || 'unknown')].join(' · ')),node('blockquote',r.text || '(No supplied text)')];
    const url = r.metadata?.source_url;
    if (url) {
      let safe;
      try {safe = new URL(url);} catch { /* Retained as raw metadata. */ }
      if (safe && ['http:','https:'].includes(safe.protocol) && !safe.username && !safe.password) {
        const link = node('a','Open original source');link.href=safe.href;link.target='_blank';link.rel='noopener noreferrer';result.push(link);
      }
    }
    const context = r.analysis?.context || r.metadata || {};
    for (const kind of ['parent_text','quoted_text']) {
      if (context[kind]) result.push(heading(human(kind)+' · context only'),node('blockquote',context[kind]));
    }
    for (const kind of ['reply_to','quote_of','repost_of']) {
      const ref = r.metadata?.[kind];
      if (!ref) continue;
      const linked = objectSource.get(keyOf(r.platform_namespace,ref));
      result.push(description(human(kind)+' · '+ref));
      if (linked) result.push(action('Inspect linked source (context only)',()=>openRecord(linked)));
    }
    result.push(jsonDetail('Raw record and source provenance',rawImport.get(r.post_id) || r));
    if (r.analysis && globalThis.ObservatoryNarrativeDesk)
      result.push(action('Open source in narrative review desk',()=>{
        el('acEvidence').close(); globalThis.ObservatoryNarrativeDesk.openPost(r.post_id);
      }));
    return result;
  }
  function openRecord(r) {showEvidence('Post '+r.post_id,...sourceDetails(r));}
  const postLink = r => action(r.post_id,()=>openRecord(r));
  const observationLink = o => action(o.id,()=>showEvidence('Observation '+o.id,
    description(o.kind+' · '+o.namespace+' · recorded '+(o.observed_at || 'at unknown time')),
    jsonDetail('Typed observation, original data and provenance',o)));
  function historyForView() {
    history = engine.history(bundle,{start:view.start || null,end:view.end || null,as_of:view.as_of || null});
    accountMap = new Map(history.directory.map(a=>[a.key,a]));
    annotationCounts=new Map();
    for(const r of history.records) if(r.analysis?.analysis_status==='analyzed' || r.analysis?.analysis_status==='partial')
      annotationCounts.set(r.account_key,(annotationCounts.get(r.account_key)||0)+1);
    if (!accountMap.has(view.selected)) view.selected = history.directory.find(a=>a.post_count>0)?.key || history.directory[0]?.key || '';
  }
  function refreshBasis() {
    const review = globalThis.ObservatoryNarrativeDesk?.getReview();
    const valid = !!review && review.run_id === bundle.narrative?.run_id &&
      review.analysis_schema === bundle.narrative?.schema_version && review.dataset_fingerprint === bundle.dataset_fingerprint;
    basisAvailable = view.basis === 'predicted' || valid;
    narrativeEvents = view.basis === 'reviewed' && valid ? engine.annotationEvents(review.events) : [];
    annotationRevision = view.basis === 'predicted' ? 'predicted' : 'reviewed/'+engine.fingerprint(narrativeEvents);
    profileCache.clear();
    layerCache.clear();
  }
  function profileFor(h,key) {
    const cacheKey = JSON.stringify([h.scope.start,h.scope.end,h.scope.as_of,key,view.basis,annotationRevision]);
    if (!profileCache.has(cacheKey)) {
      const result = engine.profile(bundle,h,key,{basis:view.basis,events:narrativeEvents});
      profileCache.set(cacheKey,result);
    }
    return profileCache.get(cacheKey);
  }
  function drawDirectory() {
    const filter = view.search.trim().toLocaleLowerCase(), status = view.reviewFilter;
    const filtered = history.directory.filter(a => {
      const s = noteState(a.key);
      return (!filter || [a.id,a.namespace,a.display_name].join(' ').toLocaleLowerCase().includes(filter)) &&
        (!status || (status==='bookmarked' ? s.bookmarked : s.status===status));
    });
    view.page = Math.min(Math.max(0,view.page),Math.max(0,Math.ceil(filtered.length/pages)-1));
    const part = filtered.slice(view.page*pages,(view.page+1)*pages), dest=el('acDirectory');
    dest.replaceChildren();
    el('acDirCount').textContent = filtered.length+' of '+history.directory.length+' accounts · page '+(view.page+1)+' of '+Math.max(1,Math.ceil(filtered.length/pages));
    el('acPrev').disabled = view.page===0; el('acNext').disabled = (view.page+1)*pages>=filtered.length;
    for (const a of part) {
      const s = noteState(a.key), b = action(a.namespace+' / '+a.id,()=>selectAccount(a.key),'ac-row');
      b.dataset.key = a.key; b.setAttribute('aria-pressed',String(view.selected===a.key));
      b.append(node('small',a.period_count+' dated posts in period · '+s.status+(s.bookmarked?' · bookmarked':'')+(a.boundary?' · observation only':'')),
        node('small',(annotationCounts.get(a.key)||0)+' with complete or partial content analysis'),
        node('small',a.first ? a.first.slice(0,10)+' — '+a.last.slice(0,10) : 'No dated publications'));
      dest.append(b);
    }
    if (!part.length) dest.append(description('No accounts match this directory filter.'));
  }
  function selectAccount(key) {
    if (!accountMap.has(key)) return;
    view.selected=key; sourcePage=0; redraw();
  }
  function renderHistory(dest) {
    const undated = history.undated.filter(r=>r.account_key===current.key);
    dest.append(heading('Publications in chronological order'));
    if (!selectedPosts.length) dest.append(description(current.post_count ?
      'No dated publications in this selected period. Collection coverage is unknown.' :
      'No publications supplied for this account. Imported observations can identify a boundary account.'));
    else {
      const pageSize=20;
      sourcePage=Math.min(sourcePage,Math.floor((selectedPosts.length-1)/pageSize));
      const rows=selectedPosts.slice(sourcePage*pageSize,(sourcePage+1)*pageSize);
      dest.append(table(['Published (UTC)','Post type','Source passage','Record'],rows.map(r=>[
        r.timestamp,human(r.metadata?.post_type || 'unknown'),short(r.text),postLink(r)])));
      if (selectedPosts.length>pageSize) {
        const pager=node('div',null,'ac-actions');
        const prev=action('Earlier posts',()=>{sourcePage--;redraw();}),next=action('Later posts',()=>{sourcePage++;redraw();});
        prev.disabled=sourcePage===0;next.disabled=(sourcePage+1)*pageSize>=selectedPosts.length;
        pager.append(prev,description('Page '+(sourcePage+1)+' of '+Math.ceil(selectedPosts.length/pageSize)),next);dest.append(pager);
      }
    }
    if (undated.length) {
      const d=node('details');d.append(node('summary',undated.length+' undated publications outside period statistics'),
        table(['Source passage','Record'],undated.map(r=>[short(r.text),postLink(r)])));dest.append(d);
    }
    const analyzed=selectedPosts.filter(r=>r.analysis);
    const counts=new Map();for(const r of analyzed){const k=r.analysis.analysis_status;counts.set(k,(counts.get(k)||0)+1);}
    dest.append(heading('Available content annotation'),description(analyzed.length+' of '+selectedPosts.length+
      ' dated posts have a narrative record. '+(bundle.narrative?.backend?.name || 'No backend')+' · '+
      [...counts].map(([k,c])=>human(k)+' '+c).join(' · ')));
  }
  function observationLinks(ids,namespace) {
    const wrap=node('span',null,'ac-actions');
    for(const id of ids || []) {
      const o=observations.get(keyOf(namespace,id));
      if(o)wrap.append(observationLink(o));else wrap.append(node('span',id));
    }
    return wrap;
  }
  function engagementTables(dest,g,namespace,compact=false) {
    const a=g.performed,rec=g.received;
    dest.append(heading('Performed actions'),description(a.actions.length+' reconciled actions · '+a.known_time_count+
      ' with event time · '+a.unknown_time_count+' with unknown event time · '+a.disputed.length+' disputed'),
      table(['Action','Object','Event time','Collection times','Source observations','Posts'],
        a.actions.map(x=>[x.action,x.object_id,x.occurred_at || 'Unknown event time',(x.observation_times || []).join(', '),
          observationLinks(x.observation_ids,namespace),sourceLinks(x.post_ids)]),'No qualifying performed actions in this scope.'));
    dest.append(heading('Engagement received by selected posts'),description('One latest compatible measurement per post, metric and definition at the cutoff. Actor-level records are separate.'),
      table(['Metric and definition','Measured / selected posts','Minimum','Median','Maximum','Sum across measured posts'],
        rec.metrics.map(m=>[m.metric+' · '+m.definition,m.measured_posts+' / '+m.period_posts,m.min,m.median,m.max,m.total]),
        'No received counts available for these posts.'));
    dest.append(table(['Post','Metric','Value','Change','Status','Measured (UTC)','Post age in days','Evidence'],
      rec.measurements.map(m=>[postLink(records.get(m.post_id)),m.metric+' · '+m.definition,m.value,m.change,m.status,m.observed_at,
        m.post_age_days?.toFixed(2),observationLinks(m.readings.flatMap(r=>r.observation_ids),namespace)]),'No dated post measurements.'));
    dest.append(heading('Dated account counts'),table(['Metric','Definition','Latest','Net change','First measurement','Latest measurement','Evidence'],
      g.account_metrics.map(m=>[m.metric,m.definition,m.value,m.change,m.first_at,m.observed_at,observationLinks(m.readings.flatMap(r=>r.observation_ids),namespace)]),
      'No account count snapshots supplied.'));
    if(!compact) dest.append(description(g.notes.join(' ')),jsonDetail('Measurement series, disputes and reconciliation witnesses',g));
  }
  function renderObservations(container) {
    engagementTables(container,AccountEngagement.summary(bundle,history,current.key),current.namespace);
    const dest=node('details');dest.append(node('summary','Individual source observations and list coverage'));container.append(dest);
    const ids = new Set(selectedPosts.map(r=>r.source_post_id));
    const rows=history.observations.filter(o=>o.namespace===current.namespace);
    const periods=history.scope;
    const inPeriod = date => !date || (!periods.start || Date.parse(date)>=Date.parse(periods.start)) &&
      (!periods.end || Date.parse(date)<=Date.parse(periods.end));
    const actions=rows.filter(o=>o.kind==='interaction' && o.actor_id===current.id && inPeriod(o.occurred_at));
    dest.append(heading('Performed actions'),description('One imported actor-to-object row. Unknown action times remain observation-only evidence. A repost publication may describe the same action.'),
      table(['Action','Object','Original author','Occurred','Observed','Observation'],actions.map(o=>[
        o.action,o.object_id,o.target_author_id,o.occurred_at || 'Unknown event time',o.observed_at,observationLink(o)]),'No matching actor-level actions supplied.'));
    const incoming=rows.filter(o=>o.kind==='interaction' && ids.has(o.object_id) && inPeriod(o.occurred_at));
    dest.append(heading('Incoming actor observations'),table(['Action','Actor','Object','Occurred','Observed','Observation'],
      incoming.map(o=>[o.action,o.actor_id,o.object_id,o.occurred_at,o.observed_at,observationLink(o)]),'No incoming actor-to-object observations supplied.'));
    const measured=rows.filter(o=>o.kind==='post_metric' && ids.has(o.post_id));
    dest.append(heading('Received engagement measurements'),description('Each row is a dated measurement on a post published in the selected period. Repeated counts can cover the same interactions.'),
      table(['Post','Metric','Definition','Value','Measured','Observation'],measured.map(o=>[
        o.post_id,o.metric,o.definition,o.value,o.observed_at,observationLink(o)]),'No compatible count measurements available at this cutoff.'));
    const counts=rows.filter(o=>o.kind==='account_metric' && o.account_id===current.id);
    dest.append(heading('Account count snapshots'),table(['Metric','Definition','Value','Measured','Observation'],
      counts.map(o=>[o.metric,o.definition,o.value,o.observed_at,observationLink(o)]),'No dated account counts supplied.'));
    const follows=rows.filter(o=>o.kind==='follow' && [o.source_account_id,o.target_account_id].includes(current.id));
    const lists=rows.filter(o=>o.kind==='list' && o.account_id===current.id);
    dest.append(heading('Dated relationship records'),description('These are source observations at individual snapshots. A snapshot supplies no follow start time.'),
      table(['Follower','Follows','Snapshot','Observed','Record'],follows.map(o=>[o.source_account_id,o.target_account_id,o.snapshot_id,o.observed_at,observationLink(o)]),
        'No direct-follow observations supplied. Absence leaves the relationship unknown.'),
      table(['List direction','Coverage','Declared scope','Snapshot','Observed','Record'],lists.map(o=>[o.direction,o.coverage,o.scope,o.snapshot_id,o.observed_at,observationLink(o)]),
        'List coverage unavailable.'));
  }
  function sourceLinks(ids) {
    const wrap=node('span',null,'ac-actions'), values=[...new Set(ids || [])];
    const found=values.map(id=>records.get(id)).filter(Boolean);
    for (const r of found.slice(0,3)) wrap.append(postLink(r));
    if (found.length>3) wrap.append(action('All '+found.length+' posts',()=>showEvidence('Contributing source posts',
      table(['Published (UTC)','Passage','Record'],found.map(r=>[r.timestamp,short(r.text),postLink(r)])))));
    if (!found.length) wrap.textContent='No post witness';
    return wrap;
  }
  function distributions(dest,profile) {
    const kinds={types:'Known and unknown publication types',topics:'Topics',claims:'Extracted propositions',narratives:'Recurring groups',
      stances:'Author stances by target',reported:'Reporting and attributed positions',frames:'Frame functions',sources:'Shared sources',
      objects:'Specific shared objects',texts:'Repeated material'};
    for (const [field,title] of Object.entries(kinds)) {
      if (bundle.narrative?.schema_version==='narrative/2' && field==='frames' && !profile.frames.length) {
        dest.append(description('This English discovery profile does not extract frames.'));
        continue;
      }
      const rows=profile[field];
      if (!Array.isArray(rows)) continue;
      const details=node('details');details.append(node('summary',title+' · '+rows.length),
        table(['Feature','Count','Contributing posts'],rows.map(r=>[r.label,r.count,sourceLinks(r.post_ids)]),
          'No supported observations in this selection.'));
      dest.append(details);
    }
  }
  function positionSequence(p) {
    const wrap=node('div');wrap.append(heading('Dated author positions by target'));
    for (const t of p.transitions || []) wrap.append(description(t.target+' · '+t.changes+' adjacent position changes across '+t.observations+' observations'));
    const rows=(p.sequence || []).map(s=>{
      const r=records.get(s.post_id), e=s.evidence;
      const src=e?.field==='text' ? r?.text : e?.field==='quoted_text' ? r?.analysis?.context?.quoted_text : null;
      const valid=typeof src==='string' && Number.isInteger(e?.start) && Number.isInteger(e?.end) &&
        e.start>=0 && e.end>e.start && e.end<=[...src].length && [...src].slice(e.start,e.end).join('')===e.text;
      if (!valid) throw Error('A sequence passage does not match source '+s.post_id);
      const position=human(s.label)+(s.basis?' · '+human(s.basis):'');
      return [s.timestamp,s.target,position,s.speaker || 'author',e.text,postLink(r)];
    });
    wrap.append(table(['Published (UTC)','Target','Position','Speaker','Source passage','Post'],rows,'No dated, attributable positions in this selection.'));
    return wrap;
  }
  function renderProfile(dest) {
    const p=profileFor(history,current.key);
    dest.append(heading('Period summary'),node('p',p.summary),description('Basis · '+human(view.basis)+
      '. Each distribution uses traced source observations. Multiple annotations can apply to one post.'),
      jsonDetail('Counts, coverage, denominators and analysis configuration',{counts:p.counts,scope:p.scope,
        definition:p.definitions,revision:bundle.algorithm_revision,codebook:bundle.narrative?.codebook_version}));
    dest.append(description('Observed publication span · '+(p.first||'undated')+' to '+(p.last||'undated')+
      ' · '+(p.rate.days ? (p.rate.posts_per_calendar_day.toFixed(2)+' posts per calendar day over '+p.rate.days+' days') :
      'Choose both date boundaries for a per-calendar-day rate.')));
    if (p.descriptors?.length) for (const d of p.descriptors) dest.append(description(d.label+' · '+d.numerator+' of '+d.denominator+' known-type posts in this period.'));
    dest.append(positionSequence(p),heading('Distributions and source contributions'));distributions(dest,p);
    if (p.timeline?.length) dest.append(jsonDetail('Dated activity and supporting records',p.timeline));
    if (p.representatives?.length) dest.append(heading('Representative evidence'),sourceLinks(p.representatives.map(r=>r.post_id || r)));
  }
  function labeled(title,input) {const label=node('label',title);label.append(input);return label;}
  function selectOptions(values,active) {
    const s=node('select');for(const [id,name] of values)s.append(new Option(name,id));
    if(values.some(([id])=>id===active))s.value=active;return s;
  }
  function compareData() {
    const other = view.otherPeriod ? engine.history(bundle,{start:view.otherStart,end:view.otherEnd,as_of:view.otherCutoff}) : history;
    const key = view.compareKey || history.directory.find(a=>a.key!==current.key && a.period_count)?.key || current.key;
    return {other,key,left:profileFor(history,current.key),
      right:other.directory.some(a=>a.key===key) ? profileFor(other,key) : null};
  }
  function nextPaint() {
    return new Promise(resolve=>{
      if(document.hidden || !window.requestAnimationFrame)setTimeout(resolve,0);
      else requestAnimationFrame(()=>setTimeout(resolve,0));
    });
  }
  async function comparisonLayers(other,key,progress) {
    const ticket=generation;
    const steps=AccountLayers.comparisonSteps(bundle,history,current.key,other,key,(h,layer)=>layerResult(h,layer,view.relation));
    let step=steps.next();
    while(!step.done){
      const {index,total,layer}=step.value;
      progress('Comparing layer '+index+' of '+total+' · '+layerNames[layer]);
      await nextPaint();
      if(ticket!==generation)throw Error('The account selection changed.');
      step=steps.next();
    }
    return step.value;
  }
  function renderCompare(dest) {
    const {other,key,left,right}=compareData(), second=accountMap.get(key);
    const select=selectOptions(history.directory.map(a=>[a.key,a.namespace+' / '+a.id]),key);select.id='acCompareAccount';
    select.onchange=()=>{view.compareKey=select.value;redraw();};
    const controls=node('div',null,'ac-controls'), period=node('input');period.type='checkbox';period.id='acComparePeriod';period.checked=view.otherPeriod;
    period.onchange=()=>{view.otherPeriod=period.checked;redraw();};
    const pl=node('label');pl.append(period,document.createTextNode(' Select a second period'));
    controls.append(labeled('Compare with account',select),pl); dest.append(controls);
    if(view.otherPeriod) {
      const inputs={};
      for(const [field,label] of [['otherStart','Second period from'],['otherEnd','Second period through'],['otherCutoff','Second measurement cutoff']]) {
        const input=node('input');input.type='date';input.value=view[field];input.id='ac'+field;inputs[field]=input;
        controls.append(labeled(label,input));
      }
      controls.append(action('Apply comparison period',()=>{
        if(inputs.otherStart.value && inputs.otherEnd.value && inputs.otherEnd.value<inputs.otherStart.value) return message('Invalid comparison period.',true);
        for(const [field,inp] of Object.entries(inputs))view[field]=inp.value;
        redraw();
      }));
    }
    if(!right) {dest.append(description('The second account has no available observations by its selected cutoff.'));return;}
    const comparisons=engine.compare(left,right);
    const pair=node('div',null,'ac-pair');
    for (const [a,p,h] of [[current,left,history],[second,right,other]]) {
      const card=node('article',null,'ac-card');
      card.append(node('h4',a ? a.namespace+' / '+a.id : key),description((h.scope.start || 'Earliest available')+
        ' through '+(h.scope.end || 'latest available')+' · measurement cutoff '+(h.scope.as_of || 'all supplied')),
        node('p',p.summary),positionSequence(p));
      distributions(card,p);
      const e=node('details');e.append(node('summary','Account and post engagement'),description('Snapshot and event scopes reflect this column’s selected period.'));
      engagementTables(e,AccountEngagement.summary(bundle,h,p.key),JSON.parse(p.key)[0],true);card.append(e);pair.append(card);
    }
    dest.append(pair,heading('Corresponding features'));
    for(const [name,row] of Object.entries(comparisons.overlap || {})) {
      const d=node('details');d.append(node('summary',human(name)+' overlap · '+(row.score==null?'unavailable':row.score.toFixed(3))),
        description(row.metric+' · '+row.shared.length+' shared of '+row.union+' unique values. Left size '+row.left_size+', right size '+row.right_size+'.'),
        table(['Shared feature','Left source posts','Right source posts'],row.shared.map(s=>[s.label,sourceLinks(s.left.post_ids),sourceLinks(s.right.post_ids)]),
          'No shared feature values with supporting observations.'));dest.append(d);
    }
    dest.append(jsonDetail('Coverage differences and comparable target evidence',comparisons));
    const layers=node('details');layers.append(node('summary','Compare layer memberships, timing and neighbors'));
    layers.ontoggle=async()=>{
      if(!layers.open || layers.children.length>1)return;
      const progress=description('Preparing comparison.');progress.setAttribute('role','status');layers.append(progress);
      try {
        const x=await comparisonLayers(other,key,text=>{progress.textContent=text;});
        progress.remove();
        layers.append(table(['Layer','Left group','Right group','Direct evidence'],Object.entries(x.memberships).map(([name,m])=>[
          layerNames[name],m.left.group?.label || (m.left.status==='ready'?'Unassigned':m.left.status),
          m.right.group?.label || (m.right.status==='ready'?'Unassigned':m.right.status),
          x.pair_edges[name]?action('Inspect direct evidence',()=>edgeEvidence(layerResult(history,name),x.pair_edges[name])):
            'No qualifying direct edge in a common period'
        ])));
        for(const [name,y] of Object.entries(x.neighbors))layers.append(heading(layerNames[name]),description(y.score==null?y.reason:
          y.score.toFixed(3)+' Jaccard · '+y.intersection.length+' shared · '+y.left_size+' and '+y.right_size+
          ' observed neighbors · '+y.snapshot.id+' at '+y.snapshot.observed_at),
          jsonDetail('Neighbor identities, source observations and list coverage',y));
        layers.append(jsonDetail('Run-scoped assignments for both selections',x.memberships));
      } catch(error){progress.textContent='Layer comparison unavailable. '+error.message;}
    };
    dest.append(layers);
  }
  const layerNames = {content:'Content',sharing:'Sharing',timing:'Timing',direct:'Direct follows',
    shared_following:'Shared following',shared_followers:'Shared followers'};
  const relNames = {object:'Specific shared object',domain:'Shared domain',repost_author:'Reposted author',like_object:'Liked object'};
  const networkLayer = layer => ['direct','shared_following','shared_followers'].includes(layer);
  const accountName = key => {
    if (!key) return 'Unknown account';
    try {const [ns,id]=JSON.parse(key);return ns+' / '+id;} catch {return String(key);}
  };
  const accountLink = key => action(accountName(key),()=>{
    if(!accountMap.has(key)) return message('This account is outside the selected observation scope.',true);
    view.selected=key;view.tab='history';view.search='';view.reviewFilter='';el('acSearch').value='';el('acReviewFilter').value='';
    view.page=Math.max(0,Math.floor(history.directory.findIndex(a=>a.key===key)/pages));sourcePage=0;
    if(el('acEvidence').open)el('acEvidence').close();redraw();
  });
  function layerResult(h=history,layer=view.layer,relation=view.relation) {
    const options={layer,basis:view.basis,events:narrativeEvents};
    if(layer==='sharing') options.relation=relation;
    if(networkLayer(layer) && view.snapshot) options.snapshot=view.snapshot;
    for(const [source,target] of [['threshold','threshold'],['minSupport','min_support'],['minEvents','min_events'],['windowSeconds','window_seconds']])
      if(view[source]!=='' && (layer==='timing' || !['min_events','window_seconds'].includes(target)))options[target]=Number(view[source]);
    const key=JSON.stringify([h.scope,layer,relation,options.snapshot,options.threshold,options.min_support,options.min_events,
      options.window_seconds,view.basis,annotationRevision]);
    if(layerCache.has(key))return layerCache.get(key);
    const result=AccountLayers.run(bundle,h,options);
    if(result.diagnostics.witness_refs<10000 && result.edges.length<2000){
      if(layerCache.size>=8)layerCache.delete(layerCache.keys().next().value);
      layerCache.set(key,result);
    }
    return result;
  }
  const edgeKey = e => JSON.stringify([e.source,e.target]);
  function edgeEvidence(result,edge) {
    const left=accountName(edge.source),right=accountName(edge.target),relation=edge.directed?' follows ':' ↔ ';
    const items=[description(layerNames[result.layer]+' · '+(edge.directed?'Observed directed connection':
      'Derived similarity '+Number(edge.score).toFixed(3))+' · run '+result.run_id)];
    if(edge.intersection)items.push(description('Shared neighbors '+edge.intersection.length+' · left set '+edge.left_size+' · right set '+edge.right_size));
    if(edge.reciprocal!=null)items.push(description(edge.reciprocal?'A separately observed reverse edge is present.':'No reverse edge in the selected observations.'));
    const ns=JSON.parse(edge.source)[0];
    items.push(table(['Contribution','Timing gap','Source posts','Source observations','Details'],(edge.evidence || []).map(w=>[
      w.neighbor?'Shared neighbor · '+accountName(w.neighbor):human(w.feature || result.layer),
      w.gap_seconds==null?'—':(w.left_at||'')+' → '+(w.right_at||'')+' · '+w.gap_seconds+' seconds',
      sourceLinks(w.post_ids),observationLinks(w.observation_ids,ns),jsonDetail('Raw contribution',w)])));
    items.push(jsonDetail('Edge, snapshot and coverage',edge));
    showEvidence(left+relation+right,...items);
  }
  function boundedGraph(result,edges) {
    const capNodes=18,capEdges=28,nodes=new Set(),drawn=[];
    if(view.focus && result.population.includes(current.key))nodes.add(current.key);
    for(const edge of edges) {
      const more=Number(!nodes.has(edge.source))+Number(!nodes.has(edge.target));
      if(nodes.size+more>capNodes)continue;
      nodes.add(edge.source);nodes.add(edge.target);drawn.push(edge);if(drawn.length>=capEdges)break;
    }
    const wrap=node('div');
    wrap.append(description('Graph · '+nodes.size+' displayed nodes and '+drawn.length+' of '+edges.length+
      ' matching edges. Display limits '+capNodes+' nodes and '+capEdges+' edges. The table and export retain the full supported evidence.'));
    if(!drawn.length)return wrap;
    const svgNS='http://www.w3.org/2000/svg';
    const svgEl=(tag,attrs) => {const n=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);return n;};
    const svg=svgEl('svg',{viewBox:'0 0 760 370',role:'group','aria-label':layerNames[result.layer]+' graph',class:'ac-graph'});
    const def=svgEl('defs',{}),marker=svgEl('marker',{id:'acDirection',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:6,markerHeight:6,orient:'auto'});
    marker.append(svgEl('path',{d:'M0 0 L10 5 L0 10 Z',fill:'#236f6b'}));def.append(marker);svg.append(def);
    const positions=new Map(), members=[...nodes].sort();
    for(const [i,key] of members.entries()){
      const angle=2*Math.PI*i/members.length-Math.PI/2;
      positions.set(key,[380+285*Math.cos(angle),185+132*Math.sin(angle)]);
    }
    for(const e of drawn){
      const [x,y]=positions.get(e.source),[xx,yy]=positions.get(e.target),dist=Math.hypot(xx-x,yy-y)||1;
      const dx=(xx-x)/dist,dy=(yy-y)/dist;
      const cx=(x+xx)/2+(e.reciprocal?dy*22:0),cy=(y+yy)/2-(e.reciprocal?dx*22:0);
      const d='M'+(x+dx*9)+' '+(y+dy*9)+' Q'+cx+' '+cy+' '+(xx-dx*12)+' '+(yy-dy*12);
      const path=svgEl('path',{d,fill:'none',stroke:e.directed?'#236f6b':'#91815e','stroke-width':e.directed?2:1.5+(e.score||0)*3});
      if(e.directed)path.setAttribute('marker-end','url(#acDirection)');svg.append(path);
      const hit=svgEl('path',{d,stroke:'transparent','stroke-width':12,fill:'none',tabindex:0,role:'button',
        'aria-label':'Inspect '+accountName(e.source)+(e.directed?' follows ':' with ')+accountName(e.target)});
      hit.onclick=()=>edgeEvidence(result,e);
      hit.onkeydown=ev=>{if(['Enter',' '].includes(ev.key)){ev.preventDefault();hit.onclick();}};svg.append(hit);
    }
    for(const k of members){
      const [x,y]=positions.get(k),g=svgEl('g',{tabindex:0,role:'button','aria-label':'Inspect '+accountName(k)});
      const c=svgEl('circle',{cx:x,cy:y,r:k===current.key?9:7,fill:k===current.key?'#b27636':'#205850'});
      const label=svgEl('text',{x,y:y-12,'text-anchor':'middle','font-size':11,fill:'#172e33'});
      label.textContent=[...accountName(k)].slice(0,20).join('');const title=svgEl('title',{});title.textContent=accountName(k);
      g.append(title,c,label);g.onclick=()=>accountLink(k).click();g.onkeydown=ev=>{if(['Enter',' '].includes(ev.key)){ev.preventDefault();g.onclick();}};svg.append(g);
    }
    wrap.append(svg);return wrap;
  }
  async function renderLayers(dest) {
    const ticket=generation;
    const controls=node('div',null,'ac-controls'),select=selectOptions(Object.entries(layerNames),view.layer);
    select.id='acLayer'; select.onchange=()=>{view.layer=select.value;redraw();};
    controls.append(labeled('Analysis layer',select));
    if(view.layer==='sharing'){
      const rel=selectOptions(Object.entries(relNames),view.relation);rel.id='acRelation';rel.onchange=()=>{view.relation=rel.value;redraw();};
      controls.append(labeled('Sharing evidence',rel));
    }
    if(networkLayer(view.layer)){
      const snapshots=AccountLayers.snapshots(bundle,history);
      const snapshot=selectOptions([['','Default compatible snapshot'],...snapshots.map(s=>[s.key,s.namespace+' / '+s.id+' · '+s.observed_at])],view.snapshot);
      snapshot.id='acSnapshot';snapshot.onchange=()=>{view.snapshot=snapshot.value;redraw();};
      controls.append(labeled('Snapshot',snapshot));
    }
    dest.append(controls);
    const config=node('details');config.append(node('summary','Analysis parameters'));
    const params=node('div',null,'ac-controls'),inputs={};
    for(const [k,title,step,placeholder] of [['threshold','Minimum similarity','any','0.25'],['minSupport','Minimum support','1','1'],
      ['minEvents','Distinct event minimum','1','2'],['windowSeconds','Event gap (seconds)','1','300']]) {
      if(view.layer!=='timing' && ['minEvents','windowSeconds'].includes(k))continue;
      if(view.layer==='direct')continue;
      const inp=node('input');inp.id='acParam'+k;inp.type='number';inp.step=step;inp.min=k==='minSupport' || k==='minEvents' ? '1':'0';
      if(k==='threshold')inp.max='1';inp.placeholder=placeholder;inp.value=view[k];inputs[k]=inp;params.append(labeled(title,inp));
    }
    if(Object.keys(inputs).length)params.append(action('Apply layer parameters',()=>{
      if(Object.values(inputs).some(inp=>!inp.checkValidity()))return message('Choose valid nonnegative thresholds and positive support counts.',true);
      for(const [k,inp] of Object.entries(inputs))view[k]=inp.value;
      redraw();
    }));
    config.append(params);dest.append(config);
    const progress=description('Computing '+layerNames[view.layer]+' relationships for the selected scope.');
    progress.setAttribute('role','status');dest.append(progress);
    await nextPaint();if(ticket!==generation)return;
    const result=layerResult();progress.remove();
    config.append(jsonDetail('Run, feature definitions and computation limits',{run_id:result.run_id,config:result.config,diagnostics:result.diagnostics}));
    dest.append(heading(layerNames[result.layer]+(result.layer==='direct'?' network':' relationships')),
      description('Status · '+result.status+' · '+result.population.length+' eligible or boundary accounts in the analysis population · analysis run '+result.run_id));
    if(result.reason)dest.append(description(result.reason));
    if(result.diagnostics.definition)dest.append(description(result.diagnostics.definition+' '+(result.diagnostics.normalization||'')));
    if(result.snapshot)dest.append(description('Snapshot · '+result.snapshot.namespace+' / '+result.snapshot.id+' · observed '+result.snapshot.observed_at));
    if(result.coverage?.length) {
      const d=node('details');d.append(node('summary','Snapshot list coverage'),
        table(['Account','Direction','Coverage','Scope','Observed','Declaration'],result.coverage.map(c=>[
          accountName(c.account_key),c.direction,c.status,c.scope,c.observed_at,observationLinks([c.observation_id],result.snapshot.namespace)])));
      dest.append(d);
    }
    const viewControls=node('div',null,'ac-controls');
    const checkbox=(id,title,field)=>{const l=node('label'),c=node('input');c.type='checkbox';c.id=id;c.checked=view[field];
      c.onchange=()=>{view[field]=c.checked;redraw();};l.append(c,document.createTextNode(' '+title));return l;};
    viewControls.append(checkbox('acFocus','Show selected account’s neighborhood','focus'));
    if(view.layer==='direct')viewControls.append(checkbox('acMutual','Observed reciprocal edges only','mutual'));
    dest.append(viewControls);
    const edges=result.edges.filter(e=>(!view.focus || [e.source,e.target].includes(current.key)) &&
      (view.layer!=='direct' || !view.mutual || e.reciprocal));
    if(networkLayer(view.layer))dest.append(boundedGraph(result,edges));
    const evidenceRows=edges.map(e=>[accountLink(e.source),e.directed?' → follows ':' ↔ similarity ',accountLink(e.target),
      e.score==null?'—':e.score.toFixed(3),action('Inspect contributions',()=>edgeEvidence(result,e))]);
    dest.append(table(['Source account','Relation','Target account','Similarity','Evidence'],evidenceRows,'No supported edges match this view.'));
    if(view.layer!=='direct') {
      const mine=(result.groups || []).filter(g=>g.members.includes(current.key));
      dest.append(heading('Membership in this layer'),description(mine.length?mine.map(g=>g.label+' · '+g.id).join(', '):
        'No group assignment for the selected account in this run.'));
      const relevant=view.focus?mine:result.groups;
      dest.append(table(['Group','Run-scoped ID','Member accounts'],(relevant || []).map(g=>{
        const links=node('div',null,'ac-actions');
        for(const k of g.members.slice(0,5))links.append(accountLink(k));
        if(g.members.length>5)links.append(action('All '+g.members.length+' members',()=>showEvidence(g.label,
          table(['Account'],g.members.map(k=>[accountLink(k)])))));
        return [g.label,g.id,links];
      }),'No qualifying groups.'),description('Membership follows qualifying paths. A group can contain members without a direct similarity edge.'));
    }
    if(result.diagnostics)dest.append(jsonDetail('Eligibility, snapshot coverage and diagnostics',result.diagnostics));
  }
  const relationTitles={comparable_opposition:'Potentially incompatible under comparable conditions',compatible:'Compatible',
    changed_or_corrected:'Change or correction',different_scope:'Different scope or time reference',insufficient_context:'Insufficient context'};
  const outcomeTitles={rejected:'Reject apparent inconsistency',uncertain:'Uncertain',changed_or_corrected:'Change or correction',
    confirmed_textual_inconsistency:'Confirm textual inconsistency in this comparison'};
  function discover() {
    const opts={basis:view.basis,events:narrativeEvents,enabled:view.experimental && bundle.experimental_enabled};
    if(view.maxPairs!=='')opts.max_pairs=Number(view.maxPairs);
    if(view.lookback!=='')opts.lookback=Number(view.lookback);
    return AccountContradictions.discover(bundle,history,current.key,opts);
  }
  function comparisonReference(result,pair) {
    const ref=s=>({post_id:s.post_id,source_hash:s.source_hash,annotation_id:s.annotation_id,target:s.target,label:s.label,
      speaker:s.speaker,speaker_role:s.speaker_role,timestamp:s.timestamp,evidence:s.evidence});
    return {id:pair.id,run_id:result.run_id,config:result.config,relation:pair.relation,reason:pair.reason,
      left:ref(pair.left),right:ref(pair.right)};
  }
  function pairDetail(result,pair,dest) {
    dest.replaceChildren();
    const comparison=comparisonReference(result,pair),prior=latest(current.key,'contradiction',pair.id,comparison);
    dest.append(heading(relationTitles[pair.relation] || human(pair.relation)),description('Experimental heuristic assessment · '+pair.reason));
    const pairBox=node('div',null,'ac-pair');
    for(const s of [pair.left,pair.right]){
      const r=records.get(s.post_id);
      if(!r || !engine.validSpan(r,s.evidence))throw Error('Textual comparison contains a malformed source span.');
      const c=node('article',null,'ac-card');
      c.append(node('strong',s.timestamp),description(s.target+' · '+human(s.label)+' · '+s.speaker+' ('+human(s.speaker_role)+')'),
        node('blockquote',s.evidence.text),description(s.evidence.field+' ['+s.evidence.start+', '+s.evidence.end+') · Unicode code points'),
        node('p',s.text || r.text),postLink(r));
      if(s.context && Object.keys(s.context).length)c.append(jsonDetail('Supplied context',s.context));
      pairBox.append(c);
    }
    dest.append(pairBox);
    if(prior)dest.append(heading('Reviewer outcome · '+outcomeTitles[prior.value.outcome]),description(prior.reviewer+' · '+prior.at),node('p',prior.value.note));
    const outcomes=selectOptions(Object.entries(outcomeTitles),prior?.value.outcome || 'uncertain');outcomes.id='acPairOutcome';
    const note=node('textarea');note.id='acPairNote';note.maxLength=10000;note.value=prior?.value.note || '';
    const reviewer=node('input');reviewer.maxLength=120;reviewer.value=el('acReviewer').value;reviewer.placeholder='local reviewer';
    dest.append(labeled('Human assessment for this pair',outcomes),labeled('Comparison note',note),labeled('Reviewer for this decision',reviewer),
      action('Save pair assessment',()=>{
        el('acReviewer').value=reviewer.value;
        saveEvent('contradiction',current.key,{outcome:outcomes.value,note:note.value},{candidate_id:pair.id,comparison});
      }));
  }
  let selectedComparison='';
  function renderContradictions(dest) {
    dest.append(heading('Experimental contradiction review'),description('Compares attributable statements within this account and period. Every result is a textual assessment with a limited search scope.'));
    const enabled=node('input');enabled.type='checkbox';enabled.id='acExperimental';enabled.checked=view.experimental && bundle.experimental_enabled;
    enabled.disabled=!bundle.experimental_enabled;enabled.onchange=()=>{view.experimental=enabled.checked;redraw();};
    const label=node('label');label.append(enabled,document.createTextNode(' Evaluate this selection'));dest.append(label);
    if(!bundle.experimental_enabled)dest.append(description('Disabled in the exported analysis configuration.'));
    const result=discover();
    if(result.status==='disabled' || !enabled.checked){dest.append(description('Not evaluated. The experimental search is disabled.'));return;}
    const config=node('details');config.append(node('summary','Search budget and coverage'));
    const controls=node('div',null,'ac-controls'),bounds={};
    for(const [key,title] of [['maxPairs','Maximum comparisons'],['lookback','Prior statements per target']]) {
      const input=node('input');input.type='number';input.min='1';input.step='1';input.value=view[key];
      input.placeholder=String(result.config?.[key==='maxPairs'?'max_pairs':'lookback'] ?? '');
      bounds[key]=input;controls.append(labeled(title,input));
    }
    controls.append(action('Apply search budget',()=>{
      if(Object.values(bounds).some(x=>!x.checkValidity()))return message('Use positive integer comparison limits.',true);
      const previous=[view.maxPairs,view.lookback];view.maxPairs=bounds.maxPairs.value;view.lookback=bounds.lookback.value;
      try {discover();}catch(error){[view.maxPairs,view.lookback]=previous;return message(error.message,true);}
      redraw();
    }));
    config.append(controls,jsonDetail('Retrieval scope, exclusions and configuration',{scope:result.scope,coverage:result.coverage,config:result.config,run_id:result.run_id}));
    dest.append(config);
    const pairs=result.pairs || [], currentDecisions=pairs.map(p=>latest(current.key,'contradiction',p.id,{run_id:result.run_id})).filter(Boolean);
    const past=[...last.values()].filter(e=>e.kind==='contradiction' && e.key===current.key && !currentDecisions.includes(e));
    dest.append(description('Search status · '+human(result.status)+' · '+pairs.length+' assessed pairs · '+
      pairs.filter(p=>p.relation==='comparable_opposition').length+' potentially incompatible candidates · '+
      currentDecisions.length+' reviewed · '+currentDecisions.filter(e=>e.value.outcome==='confirmed_textual_inconsistency').length+
      ' reviewer-confirmed textual inconsistencies in this selection.'));
    if(past.length)dest.append(jsonDetail('Archived assessments from other scopes or annotation revisions ('+past.length+')',past));
    if(result.coverage.analysis_unavailable)dest.append(description(
      result.coverage.analysis_unavailable+' posts lacked usable analysis. Check the narrative status for each source.'));
    if(!pairs.length){dest.append(description('No comparable pairs retrieved within this search.'));return;}
    const filter=selectOptions([['all','All assessed pairs'],['candidate','Potential incompatibilities'],['unreviewed','Unreviewed'],['reviewed','Reviewed']],view.pairFilter);
    filter.id='acPairFilter';filter.onchange=()=>{view.pairFilter=filter.value;redraw();};dest.append(labeled('Comparison filter',filter));
    const active=pairs.filter(p=>view.pairFilter==='all' || (view.pairFilter==='candidate' ? p.relation==='comparable_opposition' :
      (view.pairFilter==='reviewed')===!!latest(current.key,'contradiction',p.id,{run_id:result.run_id})));
    if(!active.some(p=>p.id===selectedComparison))selectedComparison=active[0]?.id || '';
    const detail=node('article');detail.id='acPairDetail';
    dest.append(table(['Earlier post','Later post','Target','Predicted relation','Decision'],
      active.map(p=>[p.left.post_id,p.right.post_id,p.target,relationTitles[p.relation],action('Inspect pair',()=>{
        selectedComparison=p.id;pairDetail(result,p,detail);
      })]),'No pairs match this review filter.'),detail);
    const selected=active.find(p=>p.id===selectedComparison);if(selected)pairDetail(result,selected,detail);
  }
  const tabs = {history:['History',renderHistory],profile:['Summary and positions',renderProfile],
    compare:['Compare',renderCompare],observations:['Actions and snapshots',renderObservations],layers:['Groups and networks',renderLayers],contradictions:['Experimental comparisons',renderContradictions]};
  function redraw() {
    const ticket=++generation;
    drawDirectory();
    current=accountMap.get(view.selected);selectedPosts=history.records.filter(r=>r.account_key===view.selected);
    el('acAccountTitle').textContent=current ? current.namespace+' / '+current.id : 'No account selected';
    el('acAccountCoverage').textContent=current ? current.period_count+' dated posts in period · '+current.post_count+
      ' retained publications across available history · '+current.undated_count+' undated. Collection coverage is unknown.' : '';
    el('acReviewEditor').hidden=!current;
    const dest=el('acMain');dest.replaceChildren();
    const nav=el('acTabs');nav.replaceChildren();
    if (!current) {dest.append(description('This import contains no account keys.'));syncView();return;}
    const status=noteState(current.key);
    el('acPostStatus').value=status.status;el('acNote').value=status.note;el('acBookmark').checked=status.bookmarked;
    if (!Object.hasOwn(tabs,view.tab)) view.tab='history';
    for (const [key,[title]] of Object.entries(tabs)) {
      const b=action(title,()=>{view.tab=key;redraw();});b.dataset.tab=key;
      b.setAttribute('aria-pressed',String(view.tab===key));nav.append(b);
    }
    if (!basisAvailable && ['profile','compare','layers','contradictions'].includes(view.tab))
      dest.append(description('Reviewed annotations are unavailable. Restore a matching narrative review or select original predictions.'));
    else {
      try {
        const job=tabs[view.tab][1](dest);
        if(job?.then)job.catch(error=>{if(ticket===generation)dest.append(description('The selected view is unavailable. '+error.message));});
      }
      catch (error) {dest.append(description('The selected view is unavailable. '+error.message));}
    }
    const s=history.scope;
    el('acPeriodScope').textContent='Selected period · '+(s.start || 'earliest available')+' through '+(s.end || 'latest available')+
      ' · '+(s.timezone || 'UTC')+' · measurement cutoff '+(s.as_of || 'all supplied observation dates')+'. Search only filters the directory.';
    syncView();
  }
  function applyPeriod(reset=false) {
    const previous = {...view};
    try {
      const start=reset?'':el('acFrom').value,end=reset?'':el('acThrough').value,asOf=reset?'':el('acCutoff').value;
      if (start && end && start>end) throw Error('The start date must precede or equal the end date.');
      Object.assign(view,{start,end,as_of:asOf,page:0});
      historyForView(); sourcePage=0;
      el('acFrom').value=start;el('acThrough').value=end;el('acCutoff').value=asOf;
      redraw(); message('Period updated.');
    } catch (err) {view=previous;message(err.message+' The previous selection is still displayed.',true);}
  }
  async function exportSelection() {
    const layer=view.tab==='layers' && basisAvailable ? layerResult() : null;
    const experimental=view.tab==='contradictions' && basisAvailable ? discover() : null;
    const selectedScopes=[{key:view.selected,h:history}];
    let comparison=null;
    const edgeSources=[];
    if(layer)for(const edge of layer.edges)edgeSources.push(edge);
    if(view.tab==='compare' && basisAvailable) {
      const c=compareData(),layers=c.right?await comparisonLayers(c.other,c.key,message):{memberships:{},pair_edges:{},neighbors:{}};
      selectedScopes.push({key:c.key,h:c.other});
      comparison={right_account:c.key,right_scope:c.other.scope,left:c.left,right:c.right,result:c.right?engine.compare(c.left,c.right):null,
        right_engagement:AccountEngagement.summary(bundle,c.other,c.key),layers};
      for(const e of Object.values(layers.pair_edges)) if(e)edgeSources.push(e);
      for(const e of Object.values(layers.neighbors)) if(e.evidence)edgeSources.push(e);
    }
    const postIds=new Set(),obsIds=new Set(),contextOnly=new Set();
    for(const {key,h} of selectedScopes) {
      const [ns,id]=JSON.parse(key || '["",""]'),objects=new Set();
      for(const r of [...h.records,...h.undated]) if(r.account_key===key){postIds.add(r.post_id);objects.add(r.source_post_id);}
      for(const o of bundle.observations) {
        if(o.namespace!==ns || h.scope.as_of && engine.instant(o.observed_at)>h.scope.as_of)continue;
        if([o.account_id,o.actor_id,o.target_author_id,o.source_account_id,o.target_account_id].includes(id) ||
           o.kind==='post_metric' && objects.has(o.post_id) || o.kind==='interaction' && objects.has(o.object_id))
          obsIds.add(keyOf(ns,o.id));
      }
    }
    if(layer?.snapshot)for(const o of history.observations) {
      if(o.namespace===layer.snapshot.namespace && o.snapshot_id===layer.snapshot.id)obsIds.add(keyOf(o.namespace,o.id));
    }
    for(const p of [current && basisAvailable ? profileFor(history,current.key) : null,comparison?.right]){
      for(const g of p?.groups || [])for(const id of g.post_ids)postIds.add(id);
    }
    for(const e of edgeSources)for(const w of e.evidence||[]) {
      for(const id of w.post_ids||[])postIds.add(id);
      const ns=JSON.parse(e.source)[0];
      for(const id of w.observation_ids||[])obsIds.add(keyOf(ns,id));
    }
    // A source object can live outside the selected period. Keep it outside its counts.
    for(const pid of postIds){
      const r=records.get(pid);
      if(!r)continue;
      for(const ref of ['reply_to','repost_of','quote_of']){
        const linked=objectSource.get(keyOf(r.platform_namespace,r.metadata?.[ref]));
        if(linked && !postIds.has(linked.post_id))contextOnly.add(linked.post_id);
      }
    }
    const selectedReviews=events.filter(e=>selectedScopes.some(v=>v.key===e.key));
    return {format:'influence-observatory/account-evidence/1',run_id:bundle.run_id,source_run_id:bundle.source_run_id,
      dataset_fingerprint:bundle.dataset_fingerprint,schema_version:bundle.schema_version,namespace:bundle.namespace,
      source_manifest:bundle.post_manifest,algorithm_revision:bundle.algorithm_revision,selected_account:current,analysis_scope:history.scope,
      selection:{...view},annotation_basis:view.basis,annotation_revision:annotationRevision,
      limitations:'Counts describe supplied records with unknown collection coverage. This export includes selected account histories, every displayed layer edge witness across all table pages, and linked context. Network graph caps and directory search affect display only.',
      posts:selectedPosts,undated_records_outside_statistics:history.undated.filter(r=>r.account_key===view.selected),
      evidence_records:[...postIds,...contextOnly].map(id=>({...records.get(id),raw:rawImport.get(id)?.raw})),
      context_only_ids:[...contextOnly],observations:bundle.observations.filter(o=>obsIds.has(keyOf(o.namespace,o.id))),
      observation_manifest:bundle.observation_manifest,review:reviewFile(selectedReviews),
      original_narrative_run:bundle.narrative,reviewer_annotation_events:narrativeEvents,
      profile:current && basisAvailable ? profileFor(history,current.key) : null,
      engagement:current ? AccountEngagement.summary(bundle,history,current.key) : null,layer,comparison,
      experimental_comparison:experimental};
  }
  try {
    const savedView=localRead(viewKey);
    if (savedView) {
      try {
        const v=JSON.parse(savedView);
        if (typeof v==='object') {
          for (const k of Object.keys(defaults)) if (typeof v[k]===typeof defaults[k]) view[k]=v[k];
          if (!['start','end','as_of'].every(k=>dateString(view[k])) || !Number.isSafeInteger(view.page)) view={...defaults};
        }
      } catch { /* Invalid navigation state has no effect on event history. */ }
    }
    historyForView();refreshBasis();
    const saved=localRead(storageKey);
    if (saved) {try {setEvents(validateReviewFile(JSON.parse(saved)));}catch (err) {message('Stored review history could not be loaded. '+err.message,true);}}
    el('acScope').textContent=(report.ingestion?.manifest?.source_card?.kind==='fictional'?'Fictional fixture · ':'')+
      (report.title || 'Imported dataset')+' · namespace '+bundle.namespace+' · '+bundle.records.length+' supplied post records';
    el('acScope').after(jsonDetail('Dataset sources, observation quality and configuration',
      {source_manifest:bundle.post_manifest,observations:bundle.observation_manifest,revision:bundle.algorithm_revision,narrative:bundle.narrative}));
    el('acSearch').value=view.search;el('acReviewFilter').value=view.reviewFilter;
    el('acFrom').value=view.start;el('acThrough').value=view.end;el('acCutoff').value=view.as_of;
    el('acBasis').value=view.basis;
    el('acBasis').onchange=()=>{view.basis=el('acBasis').value;refreshBasis();redraw();};
    document.addEventListener('observatory-narrative-review',()=>{refreshBasis();redraw();});
    el('acApply').onclick=()=>applyPeriod();el('acReset').onclick=()=>applyPeriod(true);
    globalThis.ObservatoryAccountDesk = {
      openAccount(key, tab, compareKey) {
        if (!allAccountKeys.has(key) || !['history','compare','observations'].includes(tab)) return false;
        if (tab==='compare' && !allAccountKeys.has(compareKey)) return false;
        Object.assign(view,{selected:key,tab,compareKey:compareKey||'',otherPeriod:false,search:'',reviewFilter:''});
        el('acSearch').value='';el('acReviewFilter').value='';
        applyPeriod(true);
        el('acAccountTitle').scrollIntoView({block:'start'});
        return true;
      }
    };
    el('acSearch').oninput=()=>{view.search=el('acSearch').value;view.page=0;redraw();};
    el('acReviewFilter').onchange=()=>{view.reviewFilter=el('acReviewFilter').value;view.page=0;redraw();};
    el('acPrev').onclick=()=>{view.page--;redraw();};el('acNext').onclick=()=>{view.page++;redraw();};
    el('acSave').onclick=()=>saveEvent('account',view.selected,{status:el('acPostStatus').value,
      note:el('acNote').value,bookmarked:el('acBookmark').checked});
    el('acExportReview').onclick=()=>download(reviewFile(),'account-reviews.json');
    el('acExport').onclick=async()=>{
      const ticket=generation;el('acExport').disabled=true;message('Preparing the selected evidence export.');
      try {
        await nextPaint();
        if(ticket!==generation)throw Error('The account selection changed.');
        download(await exportSelection(),'account-evidence.json');message('Selected evidence exported across all display pages.');
      } catch(error){message('Export failed. '+error.message,true);}
      finally{el('acExport').disabled=false;}
    };
    el('acRestore').onchange=async event=>{
      const input=event.target,file=input.files[0];if(!file)return;
      try {
        const incoming=validateReviewFile(JSON.parse(await file.text())),merged=mergeReview(events,incoming);
        persist(merged,'Restored '+(merged.length-events.length)+' compatible review events.');redraw();
      } catch (err) {message('Restore failed. '+err.message,true);}
      input.value='';
    };
    redraw();
  } catch (error) {
    el('acWorkspace').hidden=true;el('acExport').disabled=true;el('acExportReview').disabled=true;el('acRestore').disabled=true;
    message('The account workspace could not open this run. '+error.message,true);
  }
}
