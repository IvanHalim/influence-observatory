/* Presentation and review adapter. All analytical results come from CommunityStudy
   or from the fixed, complete Python comparison attached at import. */
function startCommunityDesk(report) {
  'use strict';
  const engine = CommunityStudy, controller = globalThis.ObservatoryNarrativeDesk;
  const config = report.community, cap = config.capabilities, initial = config.settings;
  const records = new Map(report.accounts.records.map(r=>[r.post_id,r]));
  const el = id=>document.getElementById('cm'+id), main=el('Main'), form=el('Form');
  const node = (tag,text,cls)=>{
    const v=document.createElement(tag);
    if (text!=null) v.textContent=text;
    if (cls) v.className=cls;
    return v;
  };
  const area = cls=>node('div',null,'cm-'+cls);
  const stack = (...children)=>{const d=area('stack');d.append(...children);return d;};
  const line = (...children)=>{const d=area('bar');d.append(...children);return d;};
  const note = text=>node('p',text,'cm-note');
  const warn = text=>node('p',text,'cm-warn');
  const title = text=>node('h3',text);
  const label = text=>node('span',text,'cm-accent');
  const message = text=>{el('Message').textContent=text;};
  const ask = (text,input)=>{const d=node('label',text);d.append(input);return d;};
  function action(text,handler,active) {
    const b=node('button',text);
    b.type='button';
    b.onclick=handler;
    if (active!==undefined) b.setAttribute('aria-pressed',String(active));
    return b;
  }
  function fold(text,...children) {
    const d=node('details'); d.append(node('summary',text),...children); return d;
  }
  function choices(id,entries,selected,fn) {
    const select=node('select');
    select.id='cm'+id;
    for(const [k,v] of entries) select.add(new Option(v,k));
    select.value=selected;
    select.onchange=()=>fn(select.value);
    return select;
  }
  function metrics(values) {
    const view=area('metrics');
    for(const [k,v] of Object.entries(values)) {
      const cell=node('div');
      cell.append(node('b',v??'Unknown'),node('small',k));view.append(cell);
    }
    return view;
  }
  function paged(rows,render,size=10) {
    const dest=area('list'), body=area('list'), foot=area('bar');
    let index=0;
    const go=()=>{fill();dest.scrollIntoView({block:'nearest'});};
    const back=action('Previous',()=>{index--;go();}), next=action('Next',()=>{index++;go();});
    const count=node('small');
    foot.append(back,count,next);
    dest.append(body);
    if(rows.length>size) dest.append(foot);
    function fill(){
      body.replaceChildren(...rows.slice(index*size,(index+1)*size).map((r,i)=>render(r,i+index*size)));
      count.textContent=(index*size+1)+'–'+Math.min(rows.length,(index+1)*size)+' of '+rows.length;
      back.disabled=!index;next.disabled=(index+1)*size>=rows.length;
    }
    fill();return dest;
  }
  const pct=n=>(n*100).toFixed(1)+'%';
  const human=value=>String(value??'unknown').replaceAll('_',' ');
  const stamp=value=>value?.replace(/\.000000Z$/,'Z').replace('T',' ') || 'unknown';
  const name=k=>JSON.parse(k).join(' / ');
  const account=k=>action(name(k),()=>globalThis.ObservatoryAccountDesk.openAccount(k,'history'));
  function source(id) {
    const r=records.get(id);
    if(!r) return note('Source outside the retained import · '+id);
    const d=stack(line(account(r.account_key),note(id+' · published '+stamp(r.timestamp))),
                  node('blockquote',r.text||r.url||'No text','cm-source'));
    if(r.metadata?.quoted_text)
      d.append(note('Quoted · '+(r.metadata.quoted_speaker||'speaker unknown')),node('blockquote',r.metadata.quoted_text,'cm-source'));
    const controls=line();
    if(controller) controls.append(action('Review passage',()=>controller.openPost(id)));
    d.append(note('Observed '+stamp(r.observed_at)+' · collected '+stamp(r.collected_at)+' · precision '+human(r.timestamp_precision)));
    if(!r.relations?.length) d.append(note('No explicit action record supplied here. See retained metadata for source references.'));
    for(const relation of r.relations||[]) {
      const target=relation.platform_namespace+':'+relation.post_id;
      const link=line(node('strong','Recorded '+human(relation.type)),note('Target '+target+' · actor '+(relation.actor_id||'unknown')+
        ' · action time '+stamp(relation.action_at)));
      if(controller && records.has(target)) link.append(action('Inspect target',()=>controller.openPost(target)));
      else if(!records.has(target)) link.append(note('Target outside retained records.'));
      d.append(link);
    }
    d.append(controls,fold('Source metadata and links',node('pre',JSON.stringify({
      language:r.language||null,origins:r.origins,links:r.links||[r.url].filter(Boolean),metadata:r.metadata,flags:r.quality_flags},null,2))));
    return d;
  }

  let current, view='Groups', windowIndex=0, group='', filter='', claim='', picks=[], restoring=false;
  let links=config.links || engine.emptyLinks(report);
  const review=()=>controller?.getReview() ?? null;
  const groups=new Map();
  const groupName=id=>groups.get(id)?.name||'Isolate';
  const identifier=o=>JSON.stringify([o.post_id,o.id]);
  const storageKey='observatory-claim-links:'+JSON.stringify([links.dataset_fingerprint,links.run_id]);
  // Preserve the longer compatible history for each stance. Never silently
  // overwrite diverging assignments from a different tab or analyst.
  function merge(a,b) {
    const index=new Map();
    for(const e of a.events) {
      const k=JSON.stringify([e.post_id,e.item]);
      if(!index.has(k)) index.set(k,[]);
      index.get(k).push(e);
    }
    const extra=[];
    for(const e of b.events) {
      const past=index.get(JSON.stringify([e.post_id,e.item]))?.shift();
      if(!past) extra.push(e);
      else if(AccountHistory.canonical(past)!==AccountHistory.canonical(e))
        throw Error('Divergent links for '+e.post_id+'. Inspect both exports before merging.');
    }
    return {...a,events:[...a.events,...extra]};
  }
  function populate(settings) {
    for(const control of form.elements) if(control.name) control.value=settings[control.name];
  }
  function apply(result) {
    current=result;
    groups.clear();
    for(const w of current.snapshots) w.groups.forEach((g,i)=>groups.set(g.id,
      {g,w,name:'W'+(w.index+1)+' G'+(i+1)}));
    if(!groups.has(group)) {
      windowIndex=0;
      group=current.snapshots[0].groups[0]?.id||'';
    }
    if(!groups.has(filter) && filter!=='isolates') filter='';
    if(!current.claims.some(v=>v.name===claim)) claim=current.claims[0]?.name||'';
    populate(current.settings);
    draw();
  }
  function change(settings) {
    try {
      const result=engine.analyze(report,settings,review(),links);
      message(''); apply(result);
      return true;
    } catch(error) {
      message(error.message+(current?' The previous study is still displayed.':'')); return false;
    }
  }
  function saveLinks(next,text) {
    links=next;
    try {
      localStorage.setItem(storageKey,JSON.stringify(links));
      message(text);
    } catch {message(text+' Browser storage unavailable. Export before closing.');}
  }
  function bind(o,value) {
    try {
      const reviewer=document.getElementById('ndReviewer')?.value.trim()||'local reviewer';
      let history=links, saved;
      try {saved=localStorage.getItem(storageKey);} catch { /* portable export */ }
      if(saved) {
        const remote=JSON.parse(saved);
        engine.analyze(report,current.settings,review(),remote);
        history=merge(history,remote);
      }
      const next=engine.assign(history,o,value,reviewer);
      const result=engine.analyze(report,current.settings,review(),next);
      saveLinks(next,value?'Assignment saved. Verify the attributed speaker and position.':'Assignment removed. Earlier decisions remain in history.');
      claim=value?.trim()||''; apply(result);
    } catch(error){message(error.message);}
  }
  function showWindow(index,id) {
    windowIndex=index;
    group=id??current.snapshots[index].groups[0]?.id??'';
    draw();
    el('Jump').focus({preventScroll:true});
  }

  // Draw adjacent qualifying overlaps behind native buttons. Limits apply
  // only to this illustration. Every group is also in the window selector.
  function map() {
    const scroll=area('scroll'), chart=area('map');
    const count=Math.min(5,current.snapshots.length),first=Math.min(Math.max(windowIndex-2,0),current.snapshots.length-count);
    const columns=current.snapshots.slice(first,first+count);
    const step=186, box=146, levels=Math.max(1,...columns.map(w=>Math.min(w.groups.length,6)));
    const height=68+levels*54, width=count*step-40;
    chart.style.minWidth=width+'px';chart.style.height=height+'px';
    const ns='http://www.w3.org/2000/svg', svg=document.createElementNS(ns,'svg');
    svg.setAttribute('viewBox','0 0 '+width+' '+height);svg.setAttribute('preserveAspectRatio','none');
    svg.setAttribute('aria-hidden','true');chart.append(svg);
    const pos=new Map();
    function place(b,x,y,cls) {
      b.className='cm-'+cls;
      Object.assign(b.style,{left:x/width*100+'%',top:y+'px',width:box/width*100+'%'});
      chart.append(b);
    }
    columns.forEach((w,i)=>{
      const x=i*step, k=w.index;
      const header=action('W'+(k+1)+' · '+w.start.slice(5),()=>showWindow(k),k===windowIndex);
      header.append(node('small',w.coverage.eligible+' posts · '+w.groups.length+' groups'));
      header.title=w.start+' through '+w.end;
      place(header,x,0,'window');
      if(!w.groups.length) place(action(w.coverage.declared_gaps.length?'Coverage gap':w.activity.length?'No edges':'No activity',()=>showWindow(k)),x,68,'gap');
      w.groups.slice(0,6).forEach((g,j)=>{
        const y=68+j*54;
        const b=action(groupName(g.id)+' · '+g.size+' members',()=>showWindow(k,g.id),group===g.id);
        b.title=g.events.join(' · ')||'No adjacent match';b.dataset.group=g.id;
        place(b,x,y,'group');pos.set(g.id,[x,y+19]);
      });
    });
    for(const row of current.lineage) {
      if(!pos.has(row.parent)||!pos.has(row.child)) continue;
      const [a,y]=pos.get(row.parent),[b,z]=pos.get(row.child),m=b-20;
      const path=document.createElementNS(ns,'path');
      path.setAttribute('d','M'+(a+box)+' '+y+' C'+m+' '+y+' '+m+' '+z+' '+b+' '+z);
      path.setAttribute('fill','none');path.setAttribute('stroke-width','3');
      path.setAttribute('stroke',[row.parent,row.child].includes(group)?'#087f79':'#a2bfb9');
      svg.append(path);
    }
    scroll.append(chart);
    requestAnimationFrame(()=>{if(scroll.isConnected)scroll.scrollLeft=(windowIndex-first)*step-(scroll.clientWidth-box)/2;});
    return scroll;
  }
  function groupsPanel() {
    const s=current.settings,w=current.snapshots[windowIndex],g=groups.get(group)?.g;
    const nav=area('grid');
    nav.append(ask('Snapshot',choices('Jump',current.snapshots.map(v=>[v.index,'W'+(v.index+1)+' · '+v.start+' to '+v.end]),w.index,k=>showWindow(+k))),
      ask('Connected component',choices('Group',w.groups.length?w.groups.map(v=>[v.id,groupName(v.id)+' · '+v.size+' members']):[['','No groups']],group,id=>showWindow(windowIndex,id))));
    main.append(title('Shared content over time'),note(s.start+' – '+s.end+' UTC · '+(s.platform||'All platforms')+
      ' · '+s.days+'-day windows · '+s.method+' · score ≥ '+s.score+' · gap ≤ '+s.gap+'s · ≥ '+s.minimum+' distinct events per edge.'),
      map(), note('Lines join adjacent groups with ≥ '+s.shared+' shared members and Jaccard ≥ '+s.overlap+
      '. Connected components describe retrospective publication patterns. A group ID belongs to one window only.'+
      (current.snapshots.length>5||current.snapshots.some(v=>v.groups.length>6)?' Preview shows up to five windows and six groups per window. Use the selectors or export for all.':'')),nav);
    const c=w.coverage;
    main.append(metrics({'Eligible posts':c.eligible,'Active accounts':c.accounts,'Isolates':w.isolates.length,
      'No posts in window':w.inactive.length,'Review only · dated':c.excluded}));
    for(const gap of c.declared_gaps) main.append(warn(gap.reason+' · '+gap.start+' – '+gap.end));
    const roster=[...w.activity,...w.inactive.map(account_key=>({account_key,posts:0}))],isolates=new Set(w.isolates);
    main.append(fold('Activity and coverage for all '+roster.length+' accounts in scope',
      note('No publication in this window can reflect a collection gap. A missing group does not show departure.'),
      paged(roster,a=>line(account(a.account_key),note(a.posts+' posts · '+(!a.posts?'no observed posts':isolates.has(a.account_key)?'isolate':'connected')))),
      node('pre',JSON.stringify(c,null,2))));
    if(!g) {
      main.append(warn(c.eligible?'No account pair meets both thresholds in this window.':'No eligible publications. Lineage stops here.')); return;
    }
    const columns=area('two');
    const totals=new Map(w.activity.map(a=>[a.account_key,a.posts]));
    const members=stack(title(groupName(group)+' · '+g.posts+' posts'),line(label(g.events.join(' / ')||'Boundary')),
      paged(g.members.map(k=>[k,totals.get(k)]),([k,n])=>line(account(k),note(n+' posts'))),
      action('View claims in this group',()=>{filter=group;view='Claims';draw();}));
    const history=stack(title('Adjacent groups'));
    const related=current.lineage.filter(r=>r.parent===group||r.child===group);
    if(!related.length) history.append(note('No adjacent membership overlap qualifies.'));
    else history.append(paged(related,r=>{
      const next=r.parent===group,id=next?r.child:r.parent;
      return stack(line(action((next?'Next · ':'Prior · ')+groupName(id),()=>showWindow(groups.get(id).w.index,id)),label(r.events.join(' / '))),
        note(r.shared+' shared · Jaccard '+r.jaccard.toFixed(3)+' · '+pct(r.parent_fraction)+' of parent · '+pct(r.child_fraction)+' of child'),
        fold('Shared members',paged(r.members,account)));
    },5));
    columns.append(members,history);columns.classList.add('cm-section');main.append(columns);
    main.append(fold('Supported edges and matched passages · '+g.edges.length,paged(g.edges,e=>
      fold(name(e.a)+' ↔ '+name(e.b)+' · '+e.matching_events+' distinct matches',paged(e.evidence,match=>{
        const pair=area('two');pair.append(source(match.post_a),source(match.post_b));
        return stack(note('Score '+match.similarity.toFixed(2)+' · '+match.delta_seconds+' seconds apart'),pair);
      },3)),6)),fold('All posts in this group · '+g.posts,paged(g.post_ids,source,5)));
  }

  function editor(o) {
    const box=node('input');
    box.maxLength=500;box.value=o.claim||'';box.placeholder='State a specific proposition';
    box.setAttribute('list','cmNames');
    const controls=line(action('Confirm link',()=>bind(o,box.value)));
    if(o.claim) controls.append(action('Remove link',()=>bind(o,null)));
    return fold(o.confirmed?'Edit or remove link':'Link a proposition',
      ask('Same wording here means the same proposition. Check context first.',box),controls);
  }
  function reading(o) {
    const d=stack(label(groupName(o.community)+' · '+stamp(o.timestamp)),node('strong',o.claim||'Unlinked reading'),
      node('blockquote',o.evidence.text,'cm-source'),line(node('b',human(o.label)),note(o.voice+(o.speaker===o.voice?'':' · '+o.speaker))),
      note('Target · '+o.target+' · '+name(o.account_key)),fold('Post and explicit relationships',source(o.post_id)));
    d.classList.add('cm-tile');
    return d;
  }
  function claimsPanel() {
    if(!report.narrative) {
      main.append(warn('No narrative run. Rebuild without --skip-narrative to inspect readings.'));
      return;
    }
    const c=current.coverage,reviewed=current.settings.basis==='reviewed';
    const filters=area('grid');
    const basis=choices('Basis',[['reviewed','Reviewed · recommended'],['predicted','Predicted · original']],current.settings.basis,
      basis=>{picks=[];change({...current.settings,basis});});
    const grouped=choices('Filter',[['','All groups and isolates'],['isolates','Isolates'],...[...groups].map(([k,v])=>[k,v.name+' · '+v.w.start])],
      filter,v=>{filter=v;picks=[];draw();});
    const propositions=choices('Claim',[['',reviewed?'All readings · includes unlinked':'No equivalence inferred'],
      ...current.claims.map(v=>[v.name,v.name])],claim,v=>{claim=v;picks=[];draw();});
    propositions.disabled=!reviewed;
    filters.append(ask('Evidence basis',basis),ask('Community',grouped),ask('Linked proposition',propositions));
    const names=node('datalist'); names.id='cmNames';
    for(const v of current.claims) names.append(new Option(v.name,v.name));
    const bounds=current.settings;
    main.append(title('Who expressed which position?'),filters,names,
      note(bounds.start+' – '+bounds.end+' UTC · '+(bounds.platform||'All platforms')+' · Change dates and platform in Study settings.'),
      metrics({'Eligible posts':c.eligible,'Analyzed':c.analyzed,'Partial':c.partial,'Abstained':c.abstained,
        'Unsupported':c.unsupported,'Failed':c.failed,'Missing context':c.missing_context,
        ...(reviewed?{'Reviewed':c.reviewed,'Rejection present':c.rejected,'Linked':c.linked}:{})}),
      note('Coverage spans this period and platform before claim and group filters. Review and context counts can overlap. '+
        (reviewed?'Only explicit proposition links enter a named timeline. Unlinked readings remain available for correction.':
          'Original predictions only. Corrections, rejections and equivalence decisions are excluded.')));
    if(config.links && reviewed) main.append(note('This fictional study starts with four teaching assignments. They provide no independent validation.'));
    if(current.stale_links) main.append(warn(current.stale_links+' earlier links no longer apply after corrections. Recheck the affected passages.'));
    const rows=current.occurrences.filter(o=>(!claim||o.claim===claim)&&
      (!filter||(filter==='isolates'?!o.community:filter===o.community)));
    const selected=groups.get(filter);
    const denominators=selected?[selected.g.posts,selected.g.size]:filter==='isolates'?
      [current.snapshots.reduce((n,w)=>{const keys=new Set(w.isolates);return n+w.activity.reduce((a,v)=>a+(keys.has(v.account_key)?v.posts:0),0);},0),
       new Set(current.snapshots.flatMap(w=>w.isolates)).size]:[c.eligible,c.accounts];
    const first=current.claims.find(v=>v.name===claim)?.first;
    main.append(title(claim||'Individual readings'),note(rows.length+' occurrences · '+new Set(rows.map(o=>o.post_id)).size+
      ' of '+denominators[0]+' posts · '+new Set(rows.map(o=>o.account_key)).size+' of '+denominators[1]+' active accounts in selection.'+
      (first?' First observed across the study period and platform at '+stamp(first)+'.':'')));
    if(!rows.length) {
      main.append(warn(!c.eligible?'No eligible posts here. Widen the study period.':
        'No matching passages. Clear the claim or community filter, or record a source-bound stance in Review claims below.'));
      return;
    }
    // Keep two independently selectable passages, preferring unlike positions
    // for the initial comparison of an explicitly linked proposition.
    const lookup=new Map(rows.map(o=>[identifier(o),o]));
    if(!lookup.has(picks[0])) picks[0]=identifier(rows[0]);
    if(!lookup.has(picks[1]) || picks[1]===picks[0]) {
      const a=lookup.get(picks[0]);
      const b=(claim&&rows.find(o=>o.label!==a.label && o.voice==='author')) || rows.find(o=>o!==a);
      picks[1]=b?identifier(b):'';
    }
    if(rows.length>1){
      const pair=area('two');pair.id='cmPair';
      for(const k of picks.slice(0,2)) pair.append(reading(lookup.get(k)));
      main.append(pair);
    }
    main.append(note('Observed order cannot identify an origin or establish transmission. Explicit replies, reposts and quotes show relations. Check the speaker before interpreting agreement.'),
      title('Observed order'),paged(rows,o=>{
        const row=stack(line(node('strong',stamp(o.timestamp)),label(groupName(o.community)),
          note(name(o.account_key)+' · '+o.post_id),...(o.claim&&o.timestamp===current.claims.find(v=>v.name===o.claim)?.first?[label('First observed')]:[])),
          node('p',o.evidence.text),line(node('strong',human(o.label)),note(o.voice+(o.speaker===o.voice?'':' · '+o.speaker)+' · '+(o.claim||'unlinked')+' · '+o.target)));
        row.classList.add('cm-row');
        const buttons=line();
        if(rows.length>1) ['Left','Right'].forEach((side,i)=>buttons.append(action(side,()=>{
          const k=identifier(o);
          if(picks[1-i]===k) picks.reverse(); else picks[i]=k;
          draw();el('Pair').scrollIntoView({block:'nearest'});
        },picks[i]===identifier(o))));
        buttons.append(action('Review passage',()=>controller.openPost(o.post_id)),fold('Source',source(o.post_id)));
        row.append(buttons);
        if(reviewed) row.append(editor(o));
        return row;
      },8));
  }

  function referencePanel() {
    const ref=config.reference,s=ref.settings;
    main.append(title('How many account pairs qualify?'),
      note('Fixed full-import comparison across all platforms and publication dates. Window, group and review filters do not resample it.'));
    if(ref.status!=='complete') {
      main.append(warn(human(ref.status)+' · '+ref.reason));return;
    }
    const chosen=current?.settings;
    main.append(metrics({'Observed pairs':ref.observed,'Eligible posts':ref.eligible,'Accounts':ref.accounts,
      'Unknown context':ref.unknown_context_posts,'Draws per model':s.repeats}),
      note(s.method+' · score ≥ '+s.min_similarity+' · gap ≤ '+s.window_seconds+'s · ≥ '+s.min_events+
        ' distinct matches across the full import · seed '+s.seed+'. Recomputed over all pairs in every draw.'));
    if(chosen && (chosen.method!==s.method||chosen.minimum!==s.min_events||chosen.gap!==s.window_seconds||
        chosen.score!==s.min_similarity||chosen.start!==initial.start||chosen.end!==initial.end||chosen.platform))
      main.append(warn('The active study uses different filters. Rebuild with matching import dates and community options for a new reference.'));
    const models=area('two');
    for(const model of [ref.contextual,ref.legacy]) {
      const card=stack(label(model===ref.contextual?'Contextual':'Legacy'),title(model.name),
        metrics({'Mean pairs':model.mean.toFixed(2),'Simulation SD':model.sd.toFixed(2),'Observed − mean':model.difference.toFixed(2)}),
        note(model.valid+' valid draws · '+model.effective+' distinct changed assignments · '+model.movable_posts+' movable posts in '+
             model.movable_strata+' of '+model.strata+' strata.'));
      if(model.degenerate) card.append(warn('Uninformative comparison. '+model.reason));
      card.append(fold('Pair counts by draw',note(model.counts.join(' · '))));
      card.classList.add('cm-tile');models.append(card);
    }
    main.append(models,note('Authors exchange places on fixed, timed posts within each block. Contextual blocks require a known platform, language and UTC hour, four posts and two authors. Others stay fixed. Account totals within blocks are preserved.'),
      note('Topics, common sources and schedules can still make authors nonexchangeable. The spread describes simulated assignments only. These differences cannot establish coordination, persuasion or intent.'),
      fold('Configuration and resource use',node('pre',JSON.stringify(ref,null,2))));
  }
  function draw() {
    main.replaceChildren();
    for(const key of ['Groups','Claims','Reference']) el(key).setAttribute('aria-pressed',String(view===key));
    el('Save').disabled=!current;
    const info={run_id:current?.run_id,graph_id:current?.graph_id,settings:current?.settings,algorithm:current?.algorithm,
                analysis_revision:current?.review_revision,links,narrative_events:review()?.events};
    el('History').textContent=JSON.stringify(info,null,2);
    if(view==='Reference') referencePanel();
    else if(!current) main.append(warn(report.posts.length?'Adjust Study settings to calculate a complete view.':'No eligible publications. Inspect the capability report and retained source records below.'));
    else if(view==='Claims') claimsPanel();
    else groupsPanel();
  }
  function showSettings(open) {
    form.hidden=!open;el('Settings').setAttribute('aria-expanded',String(open));
  }
  function init() {
    document.querySelector('.intro .eyebrow').textContent='Community investigation';
    document.querySelector('.intro h1').textContent='Claims across communities';
    document.querySelector('.intro p').textContent='Trace shared content across time, compare expressed positions and inspect the underlying posts.';
    const nav=node('a','Communities');nav.href='#communityDesk';
    document.querySelector('.nav').prepend(nav);
    const c=cap.counts;
    el('Scope').textContent=c.eligible+' eligible / '+c.retained+' retained posts · '+c.accounts+' accounts · coverage '+cap.completeness+
      ' · '+cap.gaps.length+' declared gap'+(cap.gaps.length===1?'':'s')+' · Inspect capabilities';
    const rows=area('two');
    for(const v of cap.views) rows.append(stack(node('b',v.name+' · '+v.status),note(v.detail)));
    el('Supply').append(note(cap.format+' · '+(cap.dataset_id||'Unspecified dataset')+' · '+(cap.redistribution||'Redistribution unknown')),rows,
      fold('Counts, exclusions and declared period',node('pre',JSON.stringify(cap,null,2))));
    for(const key of ['Groups','Claims','Reference']) el(key).onclick=()=>{view=key;draw();};
    form.elements.platform.add(new Option('All platforms',''));
    for(const p of [...new Set(report.accounts.records.map(r=>r.platform_namespace))].sort()) form.elements.platform.add(new Option(p,p));
    for(const m of Object.keys(report.analyses)) form.elements.method.add(new Option(m,m));
    el('Bounds').textContent='Dates inclusive in UTC. Windows do not overlap. Up to 120 snapshots, 250,000 account-window cells and 200,000 witnesses. Export floor '+
      report.scope.minimum_similarity+', gap up to '+report.scope.max_window_seconds+'s or the full time span. URL matching uses one primary URL. Reference settings stay fixed.';
    el('Settings').onclick=()=>showSettings(form.hidden);
    form.onsubmit=e=>{
      e.preventDefault();
      const s=Object.fromEntries(new FormData(form));
      for(const k of ['days','score','gap','minimum','shared','overlap']) s[k]=Number(s[k]);
      s.basis=current?.settings.basis||'reviewed';
      if(change(s)) showSettings(false);
    };
    el('Reset').onclick=()=>{if(change(initial)) showSettings(false);};
    populate(initial);
    if(!report.posts.length){
      el('Capability').open=true;el('Settings').disabled=true;el('Load').disabled=true;draw();return;
    }
    try {
      let saved;
      try {saved=localStorage.getItem(storageKey);} catch { /* export remains available */ }
      if(saved) {
        const incoming=JSON.parse(saved);
        engine.analyze(report,initial,review(),incoming);
        links=merge(links,incoming);
      }
      apply(engine.analyze(report,initial,review(),links));
    } catch(error) {
      message(error.message);showSettings(true);draw();
    }
  }
  document.addEventListener('observatory-narrative-review',()=>{
    if(restoring || !report.posts.length)return;
    const settings=current?.settings||initial;
    current=null;
    if(!change(settings)) draw();
  });
  el('Save').onclick=()=>{
    const evidence={format:'influence-observatory/community-evidence/1',settings:current.settings,
      analysis:current,links,review:review(),reference:config.reference,capabilities:cap,
      source_import:report.ingestion,observations:report.accounts.observations,
      narrative:report.narrative,selection:{view,group,claim,filter,picks},
      interpretation:'All windows, groups and candidates in study scope. Only confirmed links define equivalence. Observed order alone does not establish transmission. Source records cover the full import.'};
    const url=URL.createObjectURL(new Blob([JSON.stringify(evidence)+'\n'],{type:'application/json'}));
    const a=node('a');a.href=url;a.download='community-evidence.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  el('Load').onclick=()=>el('File').click();
  el('File').onchange=async event=>{
    const file=event.target.files[0];event.target.value='';
    if(!file)return;
    try {
      const v=JSON.parse(await file.text());
      if(v?.format!=='influence-observatory/community-evidence/1'||!v.links||!v.settings||(!controller&&v.review))
        throw Error('Choose a matching community evidence export.');
      // Recompute from this source, never display imported derived results.
      const replay=engine.analyze(report,v.settings,v.review,v.links);
      if(replay.run_id!==v.analysis?.run_id) throw Error('Study revision, settings or source changed. Reassessment required.');
      const next=merge(links,v.links);
      const session=v.review?controller.previewReview(v.review):review();
      engine.analyze(report,v.settings,session,next);
      restoring=true;
      if(v.review) controller.restoreReview(v.review);
      const result=engine.analyze(report,v.settings,review(),next);
      const selected=v.selection||{};
      if(['Groups','Claims','Reference'].includes(selected.view)) view=selected.view;
      claim=selected.claim;filter=selected.filter;group=selected.group;
      picks=Array.isArray(selected.picks)?selected.picks.slice(0,2):[];
      windowIndex=result.snapshots.find(w=>w.groups.some(g=>g.id===group))?.index||0;
      saveLinks(next,'Restored compatible histories and recomputed from local evidence.');apply(result);
    } catch(error){message('Restore failed. '+error.message);}
    finally{restoring=false;}
  };
  init();
}
