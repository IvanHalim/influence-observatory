/* Shared browser and Node implementation. Only publication-time content evidence
   enters the graph. A review can change a reading, never an edge. */
const CommunityStudy = (() => {
  'use strict';
  const node = typeof module !== 'undefined' && module.exports;
  const H = node ? require('./account_history.js') : AccountHistory;
  const R = node ? require('./relationships.js') : Observatory;
  const {key,byText,instant,fingerprint} = H;
  const revision = 'communities/1', dayMS = 86400000, cache = new WeakMap();
  const limits = {snapshots:120,cells:250000,posts:20000,witnesses:200000,events:50000};
  const methods = ['exact','normalized','url','text','jaccard','tfidf','semantic'];
  const date = ms => new Date(ms).toISOString().slice(0,10);
  const day = time => instant(time).slice(0,10);
  const nonempty = s => typeof s==='string' && !!s.trim();

  function parameters(payload, requested) {
    if (!requested || typeof requested!=='object' || Array.isArray(requested)) throw Error('Invalid community settings.');
    const {accounts,scope,analyses} = payload;
    if (accounts?.schema_version!=='account-history/1') throw Error('Account data required for community analysis.');
    const manifest = accounts.post_manifest || {};
    const period = manifest.period || manifest.config || {};
    const defaults = {
      start:period.start ? day(period.start) : date(scope.start*1000),
      end:period.end ? day(period.end) : date(scope.end*1000),
      days:7,method:'normalized',gap:3600,minimum:2,score:Math.max(70,scope.minimum_similarity),
      overlap:0.25,shared:1,platform:'',basis:'reviewed'
    };
    for (const k of Object.keys(requested)) {
      if (!Object.hasOwn(defaults,k)) throw Error('Unknown community setting '+k);
    }
    const s = {...defaults,...payload.community?.settings,...requested};
    for (const value of [s.start,s.end]) {
      if (typeof value!=='string' || !/^\d{4}-\d{2}-\d{2}$/.test(value) || day(value)!==value)
        throw Error('Choose valid UTC calendar dates.');
    }
    if (s.end<s.start) throw Error('Start is after end.');
    if (!Number.isInteger(s.days) || s.days<1 || s.days>3660 ||
        !Number.isSafeInteger(s.shared) || s.shared<1 || !Number.isSafeInteger(s.minimum) || s.minimum<1 ||
        !Number.isFinite(s.overlap) || s.overlap<0 || s.overlap>1 ||
        typeof s.platform!=='string' || !['reviewed','predicted'].includes(s.basis))
      throw Error('Check the width, minimum counts, overlap, platform and review basis.');
    if (!methods.includes(s.method) || !Array.isArray(analyses?.[s.method]?.evidence) || !scope.complete_within_bounds)
      throw Error('No complete content evidence for this method. Choose a precomputed layer.');
    const layer = analyses[s.method];
    // A small import can have a shorter total span than the requested gap.
    if (!Number.isFinite(s.gap) || s.gap<0 || Math.min(s.gap,scope.end-scope.start)>layer.max_window_seconds ||
        !Number.isFinite(s.score) || s.score<layer.minimum_similarity || s.score>100)
      throw Error('Score or gap is outside the exported content bounds.');
    return s;
  }

  // Partition *before* matching. Taking a subset of a full-period matching
  // would lose repeated content which can qualify in more than one window.
  function partition(payload,s) {
    const start = Date.parse(s.start), end = Date.parse(s.end), width = dayMS*s.days;
    const count = 1+Math.floor((end-start)/width);
    if (count>limits.snapshots) throw Error('Snapshot limit of '+limits.snapshots+' exceeded. Increase the window width.');
    const windows = Array.from({length:count},(_,index)=>({
      index,start:date(start+index*width),end:date(Math.min(end,start+(index+1)*width-dayMS)),
      records:[],witnesses:[],excluded:0
    }));
    const actors = new Set(), byPost = new Map();
    let excluded = 0, outside = 0, candidates = 0;
    for (const r of payload.accounts.records) {
      if (s.platform && s.platform!==r.platform_namespace) continue;
      const time = instant(r.timestamp);
      const w = time && windows[Math.floor((Date.parse(time.slice(0,10))-start)/width)];
      if (!r.analysis_eligible || !time || !r.account_key) {
        excluded++;
        if (w && day(time)<=s.end) w.excluded++;
        continue;
      }
      if (!w || time.slice(0,10)>s.end) { outside++; continue; }
      if (r.account_key!==key(r.platform_namespace,r.source_account_id) || byPost.has(r.post_id))
        throw Error('Invalid or duplicate source identifier.');
      actors.add(r.account_key);
      byPost.set(r.post_id,w);
      w.records.push({r,time});
      if (byPost.size>limits.posts || actors.size*count>limits.cells)
        throw Error('Community budget exceeded. Narrow the dates or platform, or increase the snapshot width.');
    }
    for (const w of windows) w.records.sort((a,b)=>byText(a.time,b.time)||byText(a.r.post_id,b.r.post_id));
    for (const e of payload.analyses[s.method].evidence) {
      const w = byPost.get(e.post_a);
      if (!w || w!==byPost.get(e.post_b) || e.similarity<s.score || e.delta_seconds>s.gap) continue;
      if (++candidates>limits.witnesses) throw Error('Community witness limit exceeded. Reduce the gap or narrow the period.');
      w.witnesses.push(e);
    }
    return {windows,actors:[...actors].sort(byText),eligible:byPost.size,excluded,outside,candidates};
  }

  function components(w,actors,s,graph_id) {
    const ids = new Map(), posts = new Map(), neighbors = new Map();
    for (const {r} of w.records) {
      ids.set(r.post_id,r.account_key);
      if (!posts.has(r.account_key)) posts.set(r.account_key,[]);
      posts.get(r.account_key).push(r.post_id);
    }
    const edges = R.relationships(w.witnesses,s.minimum,s.score,s.gap);
    for (const edge of edges) {
      // The legacy single-platform collector uses bare account IDs.
      edge.a = ids.get(edge.evidence[0].post_a);
      edge.b = ids.get(edge.evidence[0].post_b);
      for (const [a,b] of [[edge.a,edge.b],[edge.b,edge.a]]) {
        if (!neighbors.has(a)) neighbors.set(a,[]);
        neighbors.get(a).push(b);
      }
    }
    const membership = new Map(), groups = [], isolates = [], inactive = [], activity = [];
    for (const a of actors) {
      if (!posts.has(a)) { inactive.push(a); continue; }
      activity.push({account_key:a,posts:posts.get(a).length});
      if (!neighbors.has(a)) { isolates.push(a); continue; }
      if (membership.has(a)) continue;
      const members = [a], group = {members,edges:[],incoming:[],outgoing:[],events:[]};
      membership.set(a,group);
      for (const member of members) {
        for (const b of neighbors.get(member)) {
          if (membership.has(b)) continue;
          membership.set(b,group);
          members.push(b);
        }
      }
      members.sort(byText);
      const post_ids = members.flatMap(k=>posts.get(k));
      Object.assign(group,{id:'w'+(w.index+1)+'-'+fingerprint([graph_id,w.index,members]),
        size:members.length,posts:post_ids.length,post_ids});
      groups.push(group);
    }
    for (const edge of edges) membership.get(edge.a).edges.push(edge);
    const snapshot = {index:w.index,start:w.start,end:w.end,groups,isolates,inactive,activity};
    return {snapshot,membership};
  }

  // Each shared member supports at most one adjacent group pair. Counting them
  // directly avoids a Cartesian product and retains every qualifying tie.
  function lineage(frames,s) {
    const rows = [];
    for (let i=1;i<frames.length;i++) {
      const previous = frames[i-1], next = frames[i], links = [];
      for (const p of previous.snapshot.groups) {
        const overlap = new Map();
        for (const m of p.members) {
          const c = next.membership.get(m);
          if (!c) continue;
          if (!overlap.has(c)) overlap.set(c,[]);
          overlap.get(c).push(m);
        }
        for (const [c,members] of overlap) {
          const shared = members.length, jaccard = shared/(p.size+c.size-shared);
          if (shared<s.shared || jaccard<s.overlap) continue;
          p.outgoing.push(c.id);
          c.incoming.push(p.id);
          links.push({p,c,members,shared,jaccard});
        }
        if (!p.outgoing.length) p.events.push('disappearance');
      }
      for (const c of next.snapshot.groups) if (!c.incoming.length) c.events.push('emergence');
      for (const {p,c,members,shared,jaccard} of links) {
        const events = [];
        if (p.outgoing.length>1) events.push('split');
        if (c.incoming.length>1) events.push('merge');
        if (!events.length) events.push('continuation');
        for (const g of [p,c]) for (const e of events) if (!g.events.includes(e)) g.events.push(e);
        rows.push({parent:p.id,child:c.id,members,shared,jaccard,
          parent_fraction:shared/p.size,child_fraction:shared/c.size,events});
      }
    }
    return rows;
  }

  // Keep the cache key sensitive to witness edits without building one very
  // large JSON string for dense imports. Compact checksums are local to this
  // view. File integrity and source binding still use the import digests.
  function witnessKey(rows) {
    const fields = e=>[e.a,e.b,e.event_a,e.event_b,e.post_a,e.post_b,e.time_a,e.time_b,e.similarity,e.delta_seconds];
    if (rows.length<=1024) return rows.map(fields);
    const chunks = [];
    for (let i=0;i<rows.length;i+=1024) chunks.push(fingerprint(rows.slice(i,i+1024).map(fields)));
    return chunks;
  }

  function graph(payload,s,data) {
    const {basis,...parameters} = s;
    const graph_id = fingerprint([revision,payload.accounts.dataset_fingerprint,parameters,
      s.method==='semantic' ? payload.semantic : null,
      data.windows.map(w=>[w.records.map(({r,time})=>[r.post_id,r.account_key,time]),witnessKey(w.witnesses)])]);
    const last = cache.get(payload);
    if (last?.graph_id===graph_id) return last;
    const frames = data.windows.map(w=>components(w,data.actors,s,graph_id));
    const result = {graph_id,frames,lineage:lineage(frames,s)};
    cache.set(payload,result);
    return result;
  }

  function emptyLinks(payload) {
    return {format:'influence-observatory/claim-links/1',dataset_fingerprint:payload.accounts.dataset_fingerprint,
      run_id:payload.accounts.narrative?.run_id || null,events:[]};
  }

  function validateLink(e) {
    if (!e || !nonempty(e.post_id) || !nonempty(e.item) || typeof e.signature!=='string' ||
        !/^[0-9a-f]{16}$/.test(e.signature) || !nonempty(e.reviewer) || typeof e.at!=='string' ||
        !e.at.includes('T') || !instant(e.at) || (e.claim!==null &&
          (!nonempty(e.claim) || e.claim!==e.claim.trim() || e.claim.length>500)))
      throw Error('Invalid claim assignment. Supply a reviewer and a proposition of up to 500 characters.');
  }
  function assign(links,occurrence,claim,reviewer,at=new Date().toISOString()) {
    const event = {post_id:occurrence.post_id,item:occurrence.id,signature:occurrence.signature,
      claim:typeof claim==='string' ? claim.trim() : claim,reviewer,at};
    validateLink(event);
    if (links.events.length>=limits.events) throw Error('Claim assignment limit exceeded.');
    return {...links,events:[...links.events,event]};
  }

  function decisions(payload,review,links,basis) {
    const bundle = payload.accounts, expected = emptyLinks(payload);
    if (review?.events?.length>limits.events || links?.events?.length>limits.events)
      throw Error('Review event limit exceeded.');
    const annotations = review===null ? [] : H.annotationEvents(H.reviewEvents(bundle,review));
    const byRecord = new Map(), byItem = new Map(), linkedIds = new Map();
    if (links!==null) {
      if (links.format!==expected.format || links.dataset_fingerprint!==expected.dataset_fingerprint ||
          links.run_id!==expected.run_id || !Array.isArray(links.events))
        throw Error('Claim links belong to a different dataset, run or format.');
      const known = new Set();
      for (const r of bundle.records) for (const v of r.analysis?.stances || []) known.add(key(r.post_id,v.id));
      for (const e of annotations) {
        if (e.kind==='manual' && e.value?.kind==='stance') known.add(key(e.owner,e.item));
      }
      for (const event of links.events) {
        validateLink(event);
        const k = key(event.post_id,event.item);
        if (!known.has(k)) throw Error('Unknown claim occurrence. Restore its matching narrative review first.');
        if (basis==='reviewed') byItem.set(k,event);
      }
      for (const e of byItem.values()) if (e.claim) {
        if (!linkedIds.has(e.post_id)) linkedIds.set(e.post_id,new Set());
        linkedIds.get(e.post_id).add(e.item);
      }
    }
    if (basis==='reviewed') for (const e of annotations) {
      if (!byRecord.has(e.owner)) byRecord.set(e.owner,[]);
      byRecord.get(e.owner).push(e);
    }
    return {byRecord,byItem,linkedIds,revision:fingerprint(basis==='reviewed' ? [annotations,links?.events || []] : [])};
  }

  function missingContext(r,sources) {
    const a = r.analysis?.context || r.metadata || {}, linked = a.linked_context || {};
    const type = r.metadata?.post_type;
    const relations = r.relations || [];
    const present = id=>id!==r.post_id && sources.has(id);
    // Explicit relations can point into another namespace. Never resolve them
    // by bare post ID or require an in-scope publication for retained context.
    for (const [kind,field,supplied] of [['quote','quote_of',a.quoted_text],
        ['reply','reply_to',a.parent_text],['repost','repost_of',a.quoted_text]]) {
      if (supplied) continue;
      const targets = relations.filter(e=>e.type===kind);
      if (targets.length) {
        if (targets.some(e=>!present(e.platform_namespace+':'+e.post_id))) return true;
      } else if ((type===kind || a[field]) && !linked[field]?.text &&
                 !(a[field] && present(r.platform_namespace+':'+a[field]))) return true;
    }
    return false;
  }
  function voice(r,v) {
    if (v.speaker_role==='attributed') return 'reported';
    if (v.speaker_role!=='author' || v.label==='no_explicit_author_stance' ||
        v.evidence.field!=='text' || r.metadata?.post_type==='repost') return 'unknown';
    return 'author';
  }
  function coverage() {
    return {eligible:0,accounts:0,analyzed:0,partial:0,reviewed:0,abstained:0,rejected:0,
      missing_context:0,unsupported:0,failed:0,unavailable:0,linked:0,excluded:0};
  }
  function readings(bundle,w,frame,review,occurrences,sources) {
    const c = coverage(), stale = new Set();
    c.excluded = w.excluded;
    c.eligible = w.records.length;
    c.accounts = frame.snapshot.activity.length;
    for (const {r,time} of w.records) {
      const status = r.analysis?.analysis_status;
      if (['analyzed','partial','abstained'].includes(status)) c[status]++;
      else if (status==='unsupported_language') c.unsupported++;
      else if (status) c.failed++;
      else c.unavailable++;
      if (missingContext(r,sources)) c.missing_context++;
      const events = review.byRecord.get(r.post_id) || [];
      const latest = new Map(events.map(e=>[key(e.kind,e.item),e]));
      if ([...latest.values()].some(e=>e.action==='reject')) c.rejected++;
      const effective = H.effective(r,events,bundle.narrative?.schema_version==='narrative/2',
        bundle.narrative?.backend?.name==='open-model');
      let linked = false;
      const seen = new Set();
      for (const v of effective.stances.sort((a,b)=>byText(a.id,b.id))) {
        const {id,speaker,speaker_role,target,label,evidence} = v;
        if (seen.has(id)) throw Error('Ambiguous stance occurrence on '+r.post_id);
        seen.add(id);
        const signature = fingerprint([r.source_hash,r.post_id,id,speaker,speaker_role,target,label,evidence]);
        const assignment = review.byItem.get(key(r.post_id,id));
        const claim = assignment?.signature===signature ? assignment.claim : null;
        if (claim) linked = true;
        if (assignment?.claim && !claim) stale.add(key(r.post_id,id));
        occurrences.push({id,post_id:r.post_id,account_key:r.account_key,platform:r.platform_namespace,
          timestamp:time,snapshot:w.index,community:frame.membership.get(r.account_key)?.id || null,
          speaker,speaker_role,voice:voice(r,v),target,label,evidence,claim,confirmed:!!claim,signature,
          source_hash:r.source_hash,relations:r.relations || [],status:status || null});
      }
      for (const id of review.linkedIds.get(r.post_id) || [])
        if (!seen.has(id)) stale.add(key(r.post_id,id));
      if (events.length || linked) c.reviewed++;
      if (linked) c.linked++;
    }
    return {coverage:c,stale:stale.size};
  }

  function summarize(occurrences) {
    const claims = new Map();
    for (const o of occurrences) {
      if (!o.confirmed) continue;
      if (!claims.has(o.claim)) claims.set(o.claim,{name:o.claim,occurrences:0,first:o.timestamp,posts:new Set(),accounts:new Set()});
      const c = claims.get(o.claim);
      c.posts.add(o.post_id);
      c.accounts.add(o.account_key);
      c.occurrences++;
      c.last = o.timestamp;
    }
    return [...claims.values()].map(c=>({...c,posts:c.posts.size,accounts:c.accounts.size}));
  }
  function analyze(payload,settings={},review=null,links=null) {
    const s = parameters(payload,settings);
    const data = partition(payload,s);
    const {graph_id,frames,lineage} = graph(payload,s,data);
    const bundle = payload.accounts, annotations = decisions(payload,review,links,s.basis);
    const occurrences = [], snapshots = [], totals = coverage();
    const sources = new Set(bundle.records.filter(r=>r.text?.trim() &&
      !r.quality_flags.some(f=>f==='conflicting_id' || f==='time_filter_unresolved')).map(r=>r.post_id));
    const declared_gaps = (bundle.post_manifest?.gaps || []).map(g=>({gap:g,start:day(g.start),end:day(g.end)}));
    const gaps = period=>declared_gaps.filter(g=>g.start<=period.end && g.end>=period.start).map(g=>g.gap);
    let stale_links = 0;
    for (const w of data.windows) {
      const frame = frames[w.index];
      const {coverage:c,stale} = readings(bundle,w,frame,annotations,occurrences,sources);
      stale_links += stale;
      for (const k of Object.keys(totals)) totals[k] += c[k];
      c.declared_gaps = gaps(w);
      snapshots.push({...frame.snapshot,coverage:c});
    }
    Object.assign(totals,{accounts:data.actors.length,excluded:data.excluded,outside:data.outside,
      declared_gaps:gaps(s)});
    const run_id = fingerprint([graph_id,bundle.source_run_id,s.basis,annotations.revision]);
    return {schema_version:revision,run_id,graph_id,dataset_fingerprint:bundle.dataset_fingerprint,
      narrative_run_id:bundle.narrative?.run_id || null,review_revision:annotations.revision,settings:s,
      algorithm:{name:'Undirected connected components',seed:null,time:'Retrospective UTC publication dates, inclusive',
        weight:'Maximum one-to-one count of distinct content events within each snapshot',
        lineage:'Adjacent membership Jaccard, all qualifying overlaps retained'},
      candidates:data.candidates,coverage:totals,snapshots,lineage,occurrences,claims:summarize(occurrences),stale_links};
  }
  return {analyze,emptyLinks,assign,defaults:payload=>parameters(payload,{})};
})();
if (typeof module!=='undefined' && module.exports) module.exports = CommunityStudy;
