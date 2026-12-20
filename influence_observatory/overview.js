/* The live application and the saved report use the same renderer. User values
   enter text nodes, option values and checked HTTP(S) links only. */
(() => {
  'use strict';
  const $ = id=>document.getElementById(id);
  const session=JSON.parse($('overview-data').textContent), offline=Boolean(session.report);
  const glyphs={
    folder:'M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M12 10v7 M8.5 13.5h7',
    download:'M12 3v12 M7 10l5 5 5-5 M4 16v4h16v-4',
    upload:'M12 16V3 M7 8l5-5 5 5 M4 16v4h16v-4',
    spark:'m10 3 2.4 6.7L19 12l-6.6 2.4L10 21l-2.4-6.6L1 12l6.6-2.3Z M19 2v6 M16 5h6',
    lock:'M6 10h12a1 1 0 0 1 1 1v9H5v-9a1 1 0 0 1 1-1Z M8 10V7a4 4 0 0 1 8 0v3 M12 14v2',
    options:'M4 7h6m4 0h6M4 17h10m4 0h2 M14 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M18 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
    arrow:'M3 12h17m-6-6 6 6-6 6',back:'M21 12H4m6-6-6 6 6 6',next:'m9 6 6 6-6 6',close:'M6 6l12 12M6 18 18 6',
    post:'M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-6 4V6a2 2 0 0 1 2-2Z M7 9h10 M7 13h7',
    accounts:'M15 21v-2a5 5 0 0 0-5-5H8a5 5 0 0 0-5 5v2 M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M17 4a3.5 3.5 0 0 1 0 7 M18 15q4 1 4 6',
    date:'M4 5h16v16H4z M4 10h16 M8 3v4 M16 3v4 M8 14h2m4 0h2M8 17h2',
    peak:'M4 20v-7 M10 20V8 M16 20V4 M22 20v-9',
    copy:'M9 9h11v12H9z M5 16H3V3h12v2',
    chain:'M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2 M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 1 0 7 7l2-2',
    external:'M14 3h7v7 M21 3 10 14 M11 5H4v15h15v-7'
  };
  function icon(key){
    const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),path=document.createElementNS(ns,'path');
    svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');svg.setAttribute('class','icon');
    path.setAttribute('d',glyphs[key]);svg.append(path);return svg;
  }
  document.querySelectorAll('[data-icon]').forEach(n=>n.append(icon(n.dataset.icon)));
  function make(tag,content,cls){
    const n=document.createElement(tag);
    if(cls)n.className=cls;
    if(content!=null)n.textContent=content;
    return n;
  }
  function box(cls,...items){const d=make('div',null,cls); d.append(...items);return d;}
  function button(text,fn,cls='link'){
    const b=make('button',text,cls);b.type='button';b.onclick=fn;return b;
  }
  function fold(label,...items){
    const d=make('details');d.append(make('summary',label),...items);return d;
  }
  const note=text=>make('p',text,'sub'), txt=(id,text)=>{$(id).textContent=text;};
  const raw=value=>make('pre',JSON.stringify(value,null,2));
  const num=n=>n.toLocaleString('en-US');
  const unit=(n,word)=>num(n)+' '+word+(n===1?'':'s');
  const date=(iso,opts={month:'short',day:'numeric'})=>new Date(iso).toLocaleDateString('en-US',{...opts,timeZone:'UTC'});
  const dayLabel=day=>date(day.date,{weekday:'long',month:'short',day:'numeric',year:'numeric'});
  const warning=text=>make('p',text,'warning');
  function dialog(title,...items){
    txt('panelTitle',title);$('panel').replaceChildren(...items);
    if(!$('drawer').open)$('drawer').showModal();
    $('drawer').scrollTop=0;$('close').focus({preventScroll:true});
  }
  $('close').onclick=()=>$('drawer').close();
  $('drawer').onclick=e=>{if(e.target===$('drawer') && e.clientX<$('drawer').getBoundingClientRect().left)$('drawer').close();};
  function download(value,file){
    const a=make('a'),url=URL.createObjectURL(new Blob([JSON.stringify(value)],{type:'application/json'}));
    a.href=url;a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(url),1500);
  }
  function safeLink(value,caption) {
    try {
      const url=new URL(value);
      if(!['https:','http:'].includes(url.protocol))return null;
      const a=make('a',caption,'source');a.href=url.href;a.target='_blank';a.rel='noopener noreferrer';
      a.append(icon('external'));return a;
    } catch {return null;}
  }
  let state=null,report=null,records=new Map(),advancedData=null,frameRun=null;
  let pending=false,timer,sequence=0;

  // Read only the JSON element from our generated HTML. The workspace itself
  // is instantiated lazily, with the original review and navigation scripts.
  function dataFrom(html){
    const marker='<script id="observatory-data" type="application/json">';
    const start=html.indexOf(marker)+marker.length;
    return JSON.parse(html.slice(start,html.indexOf('<'+'/script>',start)));
  }
  function post(id){
    const r=records.get(id),m=r.metadata,o=r.origins[0];
    const tag=r.source_account_id||r.account_id;
    const who=tag?(r.platform_namespace!=='import'?r.platform_namespace+' / ':'')+tag:'Account not supplied';
    const where=o.start_line && o.start_line!==o.line?'Lines '+o.start_line+'–'+o.line:'Line '+o.line;
    const card=make('article',null,'post');
    card.append(box('split',make('strong',who),note(where)));
    const details=[];
    if(r.timestamp)details.push(r.timestamp.replace('T',' ').replace('+00:00',' UTC'));
    if(m.post_type && m.post_type!=='unspecified')details.push(m.post_type);
    if(details.length)card.append(note(details.join(' · ')));
    if(r.text)card.append(make('p',r.text,'passage'));
    for(const [kind,speaker,text] of [['Quoted',m.quoted_speaker,m.quoted_text],['Parent',m.parent_speaker,m.parent_text]]){
      if(!text)continue;
      card.append(make('blockquote',kind+(speaker?' · '+speaker:'')+'\n'+text,'quote'));
    }
    if(r.url)card.append(make('p',r.url,'passage'));
    for(const a of [safeLink(m.source_url,'Original post'),safeLink(r.url,'Shared link')])if(a)card.append(a);
    card.append(fold('Source row',note(r.source_row_id?'Internal row key only. No post ID was supplied.':'Source post ID · '+r.source_post_id),
      note('CSV line numbers · '+r.origins.map(v=>v.line).join(', ')),raw(r.raw)));
    return card;
  }
  function examples(title,ids,explanation=''){
    const list=box(''),info=note(''),pageSize=5;
    let offset=0;
    const back=button('Previous',()=>{offset-=pageSize;fill();},'');
    const next=button('Next',()=>{offset+=pageSize;fill();},'');
    function fill(){
      info.textContent='Showing '+(offset+1)+'–'+Math.min(ids.length,offset+pageSize)+' of '+unit(ids.length,'post');
      list.replaceChildren(...ids.slice(offset,offset+pageSize).map(post));
      back.disabled=!offset;next.disabled=offset+pageSize>=ids.length;
      $('drawer').scrollTop=0;
    }
    const children=[info,list];
    if(explanation)children.unshift(note(explanation));
    if(ids.length>pageSize)children.push(box('actions',back,next));
    fill();dialog(title,box('stack',...children));
  }
  function dataRow(label,count,open){
    const b=button(null,open,'dataRow');b.append(make('span',label));
    if(count!=null)b.append(make('b',unit(count,'post')));
    b.append(icon('next'));return b;
  }
  function dayView(day){examples(dayLabel(day),day.ids,'Publication dates use UTC.');}
  function dateTable(days){
    const rows=box('');
    let start=0;
    const prev=button('Previous',()=>{start-=25;fill();}),next=button('Next',()=>{start+=25;fill();});
    function fill(){
      rows.replaceChildren(...days.slice(start,start+25).map(day=>dataRow(dayLabel(day),day.count,()=>dayView(day))));
      prev.disabled=start===0;next.disabled=start+25>=days.length;
      $('drawer').scrollTop=0;
    }
    fill();
    dialog('Posts by date',note('Days with recorded publications in UTC. Select a date to inspect its posts.'),rows,
      ...(days.length>25?[box('actions',prev,next)]:[]));
  }
  function fact(label,value,key,show){
    const f=button(null,show,'fact');
    f.append(box('factHead',icon(key),make('span',label)),make('b',num(value)));
    $('facts').append(f);
  }
  function highlight(key,heading,body,open){
    const b=button(null,open,'highlight');
    const symbol=make('span',null,'symbol');symbol.dataset.icon=key;symbol.append(icon(key));
    b.append(symbol,box('',make('strong',heading),make('small',body)),icon('next'));
    $('findings').append(b);
  }
  // Combine long date ranges into at most seven equal-width UTC intervals.
  // Empty intervals show zero supplied posts, never estimated activity.
  function chart(days){
    const first=Date.parse(days[0].date),last=Date.parse(days.at(-1).date),ms=86400000;
    const span=1+Math.round((last-first)/ms),width=Math.ceil(span/7);
    const bins=Array.from({length:Math.ceil(span/width)},(_,i)=>({
      first:first+i*width*ms,last:Math.min(last,first+((i+1)*width-1)*ms),ids:[]}));
    for(const d of days)bins[Math.floor((Date.parse(d.date)-first)/ms/width)].ids.push(...d.ids);
    const max=Math.max(...bins.map(b=>b.ids.length));
    const plot=box('chart');
    const acrossYears=new Date(first).getUTCFullYear()!==new Date(last).getUTCFullYear();
    const labels=width===1?{weekday:'short'}:width>=31?{month:'numeric',year:'2-digit'}:{month:'numeric',day:'numeric'};
    const long=d=>date(d,{month:'short',day:'numeric',year:'numeric'});
    for(const bin of bins){
      const range=long(bin.first)+(bin.first===bin.last?'':' – '+long(bin.last));
      const n=bin.ids.length;
      const b=button(null,()=>examples(range,bin.ids,'Publication dates use UTC.'),'bar'+(n===max?' peak':''));
      const bar=make('i');bar.style.height=(n/max*79)+'%';
      b.append(make('b',num(n)),bar,make('span',date(bin.first,labels)));
      b.title=range+' · '+unit(n,'post');b.setAttribute('aria-label',b.title);b.disabled=!n;plot.append(b);
    }
    const heading=width===1?'Posts by day':'Posts by period';
    const period=width===1?'':width+'-day groups starting on the dates shown. ';
    $('primary').append(box('split',make('h2',heading),button('View dates',()=>dateTable(days))),
      note((acrossYears?long(first):date(first))+' – '+long(last)+' · UTC'),plot,
      make('p',period+'Select a bar to read the posts.','chartCaption'));
  }
  function showFindings(s){
    const output=$('findings'),primary=$('primary'),facts=$('facts');
    facts.replaceChildren();output.replaceChildren();primary.replaceChildren();
    fact('Posts',s.posts,'post',()=>examples('Posts in the overview',s.ids));
    if(s.accounts)fact('Accounts',s.accounts,'accounts',()=>examples('Posts with accounts',
      s.ids.filter(id=>records.get(id).account_id),unit(s.accounts,'distinct account')+' in the supplied records.'));
    if(s.dated)fact('Active days',s.days.length,'date',()=>dateTable(s.days));
    if(s.days.length>1){
      chart(s.days);
      const peak=s.days.reduce((a,b)=>a.count>b.count?a:b);
      if(s.days.filter(d=>d.count===peak.count).length===1){
        highlight('peak',date(peak.date,{month:'long',day:'numeric',year:'numeric'})+' was the busiest day',
          num(peak.count)+' of '+unit(s.dated,'dated post')+' appeared that day.',()=>dayView(peak));
      }
    } else {
      primary.append(box('split',make('h2','A look at the posts'),button('View all',()=>examples('All posts',s.ids))));
      if(s.dated)primary.append(note('All dated posts fall on '+dayLabel(s.days[0])+' UTC.'));
      for(const id of s.ids.slice(0,3)){
        const r=records.get(id),t=r.text||r.url;
        primary.append(dataRow(t.length>95?t.slice(0,95)+'…':t,null,()=>examples('Source post',[id])));
      }
    }
    if(s.wording.length){
      const g=s.wording[0];
      highlight('copy',num(g.count)+' posts use the same wording','“'+g.value+'”',
        ()=>examples('Repeated wording',g.ids,(g.accounts?unit(g.accounts,'known account')+'. ':'')+
          'Matching ignores case and spacing. Repetition can include quotes and reposts.'));
    }
    if(s.links.length){
      const g=s.links[0];
      highlight('chain',num(g.count)+' posts share one link',g.value,
        ()=>examples('Repeated link',g.ids,'These links match after URL normalization. Each post below keeps its original link.'));
    }
    if(!output.childElementCount)output.append(box('stack',note('No clear patterns stood out in this overview.'),
      button('Read the posts',()=>examples('All posts',s.ids))));
  }
  function showNotice(s,p){
    const messages=[],amb=Object.keys(p.ambiguous);
    if(s.excluded)messages.push(unit(s.excluded,'row')+' excluded');
    if(s.duplicates)messages.push(unit(s.duplicates,'duplicate row')+' combined');
    if(!p.mapping.account_id && !p.mapping.timestamp)messages.push('Add accounts and publication times for a timeline and account comparisons');
    else {
      if(!p.mapping.account_id)messages.push('Add an account column to compare authors');
      else if(s.with_account<s.posts)messages.push(unit(s.posts-s.with_account,'post')+' without an account');
      if(!p.mapping.timestamp)messages.push('Add publication times to see activity by date');
      else if(s.undated)messages.push(unit(s.undated,'post')+' without a usable time');
    }
    if(amb.length)messages.push('Some columns need a choice');
    if(s.issues.some(v=>v.code==='invalid_url'))messages.push('Some links could not be read');
    if(Object.keys(report.run.analysis.omitted).length)messages.push('Dense matches limited advanced comparisons');
    const n=$('notice');n.hidden=!messages.length;n.replaceChildren();
    if(messages.length){
      const text=messages.join(' · ');
      n.append(make('span',text[0].toUpperCase()+text.slice(1)+'.'));
      if(!offline && s.needs_timezone)n.append(button('Set time zone',()=>optionsPanel('timezone')));
      n.append(button(offline?'Details':'Check file',()=>optionsPanel('file')));
    }
  }
  function tech(){
    const {run,summary,preview}=report;
    return fold('Analysis details',note('Review tools and separate review history exports are in the advanced workspace.'),
      button('Download analysis data',()=>download({run,preview,summary,analysis:advancedData},
        'observatory-'+run.id.slice(0,12)+'.json')),
      raw({run,settings:summary.settings,overview_id:summary.run_id}));
  }

  // Mapping is optional except when there is no unambiguous content signal.
  const labels={text:'Post text',account_id:'Account',timestamp:'Publication time',
    url:'Shared link',post_id:'Post ID',language:'Language',source_url:'Source link',platform_namespace:'Platform'};
  function field(label,control){
    const row=make('label',label);row.append(control);return row;
  }
  function select(name,entries,value){
    const n=make('select');n.name=name;
    for(const [k,v] of entries)n.add(new Option(v,k));
    if(value!=null)n.value=value;
    return n;
  }
  function check(label,name,on){
    const item=make('input');item.type='checkbox';item.name=name;item.checked=on;
    const row=make('label',null,'check');row.append(item,label);return row;
  }
  function previewTable(p){
    if(!p.headers.length)return make('pre',p.decoded_prefix||'No readable columns yet.');
    const table=make('table'),head=table.createTHead().insertRow(),body=table.createTBody();
    for(const h of p.headers)head.append(make('th',h));
    for(const cells of p.rows){
      const row=body.insertRow();
      for(const v of cells)row.insertCell().textContent=v;
    }
    const scroll=box('scroll',table);scroll.tabIndex=0;scroll.setAttribute('aria-label','CSV preview');
    return box('stack',note(unit(p.headers.length,'column')+' · Preview of up to five rows. Long cells are shortened.'),scroll);
  }
  function inputForm(p,current,correction=false,target=''){
    const form=make('form',null,'stack'),o=p.options,fields=box('grid');
    const candidates=p.headers.map((header,i)=>{
      const sample=p.rows.find(row=>row[i]?.trim())?.[i];
      return [header,header+(sample?' — '+sample.slice(0,52):'')];
    });
    const selectMap={},extra=box('grid'),reassigned=note('');
    reassigned.setAttribute('role','status');reassigned.hidden=true;
    const roles=new Set([...Object.keys(labels),...Object.keys(o.mapping),...Object.keys(p.ambiguous)]);
    const labelFor=role=>labels[role]||role.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase()).replace(/ id$/,' ID');
    for(const role of roles){
      const suggestions=p.ambiguous[role]||[];
      const list=[...candidates].sort(([a],[b])=>Number(suggestions.includes(b))-Number(suggestions.includes(a)));
      const control=select(role,[['','Do not use'],...list],p.mapping[role]||'');
      const row=field(labelFor(role),control);
      if(suggestions.length)row.append(note('Choose between '+suggestions.join(', ')+'.'));
      selectMap[role]=control;
      (role in labels?fields:extra).append(row);
      control.onchange=()=>{
        reassigned.hidden=true;
        if(!control.value)return;
        for(const [other,previous] of Object.entries(selectMap)){
          if(previous===control || previous.value!==control.value)continue;
          previous.value='';
          reassigned.textContent=control.value+' moved from '+labelFor(other)+' to '+labelFor(role)+'.';
          reassigned.hidden=false;
        }
      };
    }
    const format=select('date_format',[['iso','ISO · year-month-day'],['mdy','Month/day/year'],['dmy','Day/month/year'],
      ['epoch-s','Unix seconds'],['epoch-ms','Unix milliseconds']],o.date_format);
    const zone=make('input');zone.name='timezone';zone.value=o.timezone||'';zone.placeholder='e.g. Asia/Jakarta';
    zone.setAttribute('list','zones');zone.maxLength=96;
    const zones=make('datalist');zones.id='zones';
    const supported=Intl.supportedValuesOf?Intl.supportedValuesOf('timeZone'):['Asia/Jakarta','America/New_York','Europe/London'];
    for(const v of ['UTC',...supported])zones.append(new Option(v,v));
    const time=fold('Date format and time zone',box('grid',field('Date format',format),field('Set time zone',zone)),zones,
      note('Applies only where an offset is missing. Leave blank to skip those times. Dates without a clock start at local midnight. Activity uses UTC.'));
    const delimiter=select('delimiter',[['','Detect'],[',','Comma'],[';','Semicolon'],['\t','Tab'],['|','Vertical bar']],o.delimiter);
    const encoding=select('encoding',[['utf-8','UTF-8'],['utf-16','UTF-16 with BOM'],['cp1252','Windows-1252'],['latin-1','Latin-1']],o.encoding);
    const header=check('First row contains column names','header',o.header);
    const fileFormat=fold('Separator, encoding and headers',box('grid',field('Separator',delimiter),field('Encoding',encoding)),header,
      note('Changing these settings reads the file again and detects the columns afresh.'));
    const ambiguous=correction && p.ambiguous.text;
    if(ambiguous)form.append(selectMap.text.parentElement);
    form.append(previewTable(p));
    if(p.headers.length) {
      const columns=fold('Column choices',fields);
      columns.open=!ambiguous;
      form.append(columns);
      if(extra.childElementCount){
        const context=fold('Additional source columns',extra);
        context.open=!ambiguous && Object.keys(p.ambiguous).some(k=>!(k in labels));
        form.append(context);
      }
      form.append(reassigned);
    }
    form.append(time,fileFormat);
    if(correction && (!p.rows.length || /encoding|separator|header|quote|UTF/i.test(p.message)))fileFormat.open=true;
    if(target==='timezone'||/time zone/i.test(p.message)||(!correction && report?.summary.needs_timezone))time.open=true;
    if(!correction)form.append(note('Applying changes starts a new run. Save the current report and export any reviews you want to keep first.'));
    const submit=make('button',correction?'Continue':'Apply changes','primary');
    submit.type='submit';form.append(submit);
    if(p.offer_full){
      const all=make('button','Analyze all '+unit(p.total,'row'));
      all.name='full';all.type='submit';form.append(all);
    }
    form.onsubmit=e=>{
      e.preventDefault();
      const mapping={...o.mapping};
      for(const [role,control] of Object.entries(selectMap)){
        if(control.value || p.mapping[role] || role in o.mapping || p.ambiguous[role])mapping[role]=control.value;
      }
      const options={...current,delimiter:delimiter.value,encoding:encoding.value,header:header.firstChild.checked,
        date_format:format.value,timezone:zone.value.trim(),mapping};
      if(['header','encoding','delimiter'].some(k=>o[k]!==options[k]))delete options.mapping;
      if(e.submitter?.name==='full')options.full=true;
      submit.disabled=true;rerun(options);
    };
    return form;
  }
  function runOptions(){
    const a=report.run.analysis;
    const o={...report.preview.options};
    if(a.full)for(const k of ['full','methods','score','gap','profile','references','experiments'])o[k]=a[k];
    return o;
  }
  function pendingInput(s){
    const submitted=Object.entries(s.options).filter(([k])=>
      ['mapping','header','delimiter','encoding','timezone','date_format'].includes(k));
    // A failed worker can leave the *previous* preview attached. Preserve the
    // new choices, including intentional re-detection after a format change.
    return submitted.length?Object.fromEntries(submitted):(s.preview?.options||{});
  }
  function optionsPanel(target=''){
    const {preview:p,summary:s}=report;
    const parts=[button('Browse all '+unit(s.posts,'post'),()=>examples('Posts in this overview',s.ids),'')];
    const issues=box('stack');
    if(s.duplicates)issues.append(note(unit(s.duplicates,'identical duplicate row')+' combined by source ID. Other repeated posts remain separate.'));
    if(s.excluded)issues.append(note(unit(s.excluded,'row')+' excluded from overview counts. See Review imported data in the advanced workspace.'));
    if(!s.issues.length)issues.append(note('No import issues were recorded.'));
    for(const i of s.issues)issues.append(note(i.label+' · '+num(i.count)+' · CSV lines '+i.lines.join(', ')+(i.count>i.lines.length?'…':'')));
    const quality=fold('Import notes',issues);quality.open=target==='file' && s.issues.length>0;
    parts.push(quality);
    if(!offline){
      const input=fold('Preview and edit columns',inputForm(p,runOptions(),false,target));
      input.open=Boolean(target);parts.push(input);
    } else parts.push(fold('File preview and column choices',previewTable(p),raw(p.options)));
    parts.push(note('Repeated wording ignores case and spacing. Shared links are grouped by normalized URL. Paraphrases can be missed. Repetition alone cannot show agreement or coordination.'),tech());
    dialog('More options',box('stack',...parts));
    if(target==='timezone')$('panel').querySelector('[name=timezone]').focus();
  }
  function deeper(old){
    const cfg=old?.full?old:{methods:['normalized','url','jaccard','tfidf'],gap:1,score:70,profile:'civic',references:true};
    const p=state.preview,form=make('form',null,'stack');
    form.append(make('strong',p.filename),note('Reuse your CSV and column choices. A successful run replaces the current result. Save a copy and export any reviews you want to keep first.'));
    if(p.total>10000){
      form.append(warning('The full run accepts up to 10,000 data rows. Export a smaller CSV first. The existing report keeps its original scope.'));
      dialog('Run deeper analysis',form);return;
    }
    const methods=make('fieldset');methods.append(make('legend','Content comparisons'));
    for(const [key,label] of Object.entries({normalized:'Normalized wording',url:'Shared links',jaccard:'Shared vocabulary · Jaccard',tfidf:'Weighted vocabulary · TF–IDF',text:'Legacy text key',exact:'Exact text'})){
      const c=check(label,'methods',cfg.methods.includes(key));c.firstChild.value=key;methods.append(c);
    }
    const floor=make('input'),gap=make('input');
    for(const input of [floor,gap]){input.type='number';input.required=true;input.min=0;input.step='any';}
    floor.name='score';floor.max=100;floor.value=cfg.score;gap.name='gap';gap.max=3660;gap.value=cfg.gap;
    const profile=select('profile',[['civic','Civic proposals · English'],['open-en','Experimental English rules'],['none','Skip narrative analysis']],cfg.profile);
    form.append(methods,box('grid',field('Minimum score (0–100)',floor),field('Maximum gap in days',gap)),field('Reading profile',profile),
      box('',check('Compare with two author shuffles','references',cfg.references),check('Run additional historical experiments','experiments',cfg.experiments)),
      note('Up to 100,000 candidate pairs per comparison. References use 19 draws. Dense comparisons may need a shorter gap. Overview counts still use direct text, link and date summaries.'));
    const error=warning('');error.hidden=true;
    const submit=make('button','Analyze all '+unit(p.total,'row'),'primary');submit.type='submit';form.append(error,submit);
    form.onsubmit=e=>{
      e.preventDefault();
      const items=new FormData(form),methods=items.getAll('methods');
      if(!methods.length){error.hidden=false;error.textContent='Choose a comparison to run.';return;}
      submit.disabled=true;rerun({...pendingInput(state),full:true,methods,gap:gap.valueAsNumber,score:floor.valueAsNumber,
        profile:profile.value,references:items.has('references'),experiments:items.has('experiments')});
    };
    dialog('Run deeper analysis',form);
  }
  // A srcdoc fragment otherwise resolves against the parent page URL. Keep
  // navigation inside the embedded document without changing its review origin.
  $('workspace').onload=()=>{
    const frame=$('workspace').contentDocument;
    frame?.addEventListener('click',e=>{
      const anchor=e.target.closest('a[href^="#"]');
      if(!anchor)return;
      const dest=frame.getElementById(anchor.getAttribute('href').slice(1));
      e.preventDefault();
      if(dest){dest.tabIndex=-1;dest.focus({preventScroll:true});dest.scrollIntoView({block:'start'});}
    });
  };
  function switchView(){
    const active=location.hash==='#advanced' && report && !$('results').hidden;
    $('expert').hidden=!active;$('simple').hidden=active;
    if(active){
      if(frameRun!==report.run.id){
        $('workspace').srcdoc=report.advanced;frameRun=report.run.id;
      }
      $('back').focus();
    }
  }
  window.addEventListener('hashchange',switchView);
  function show(id){
    for(const key of ['start','pending','recovery','mapping','results'])$(key).hidden=key!==id;
    $('choose').hidden=offline || id==='start'||id==='pending';
    $('previous').hidden=true;
    $('offlineLabel').hidden=!offline;
    if(offline)txt('privacy','This report includes source data. Share it only with people authorized to see it.');
    switchView();
  }
  function ready(data,run){
    report=data;advancedData=dataFrom(data.advanced);
    if(frameRun && frameRun!==report.run.id){$('workspace').removeAttribute('srcdoc');frameRun=null;}
    records=new Map(advancedData.ingestion.records.map(r=>[r.post_id,r]));
    const {summary:s,preview:p}=data,a=data.run.analysis;
    const mode=a.full?'Full run':'Quick overview';
    txt('mode',mode);
    if(data.run.fictional)$('mode').append(make('span','Fictional example','tag'));
    document.title=p.filename+' · Influence Observatory';txt('fileTitle',p.filename);
    txt('scope',p.sampled?'First '+num(p.selected)+' of '+num(p.total)+' rows analyzed. Later rows are outside this overview.':
      data.run.scope+' checked. '+(s.posts===1?'One post is available to inspect.':'Select a result to read the original posts.'));
    $('scope').classList.toggle('sample',p.sampled);
    txt('expertScope',mode+' · '+data.run.scope+(p.sampled?' · sample':'')+
      (Object.keys(a.omitted).length?' · Skipped dense layers: '+Object.keys(a.omitted).join(', '):''));
    $('deeper').hidden=offline;$('deeper').onclick=()=>deeper(a);
    $('save').hidden=offline;
    if(!offline)$('save').href='save?run='+run;
    txt('saved','');
    $('save').onclick=()=>txt('saved','Check your browser’s downloads for the HTML report. Choose a new filename if prompted.');
    showNotice(s,p);showFindings(s);show('results');
  }
  function busy(s){
    txt('stage',s.state==='reading'?'Reading your file':'Analyzing posts');
    txt('pendingFile',s.filename);$('cancel').disabled=false;show('pending');
  }
  function recover(s){
    if(s.state==='mapping'){
      txt('mappingFile',s.filename);
      txt('question',s.preview.ambiguous.text?'Which column contains the post text?':'Check your file');
      txt('mappingHelp',s.message);
      $('mappingBody').replaceChildren(inputForm(s.preview,s.options,true));show('mapping');
    } else {
      const canceled=s.state==='canceled';
      txt('recoveryFile',s.filename);txt('recoveryTitle',canceled?'Analysis canceled':'Couldn’t complete the analysis');
      txt('reason',s.message);txt('diagnostic',s.detail||'');
      const buttons=$('recoveryButtons');buttons.replaceChildren();
      if(!s.message.startsWith('File unavailable') && !s.message.startsWith('The CSV exceeds'))
        buttons.append(button('Retry',()=>rerun(s.options),'primary'));
      if(s.preview && s.options.full)buttons.append(button('Change settings',()=>deeper(s.options),''));
      if(s.options.full)buttons.append(button('Run quick overview',()=>rerun(pendingInput(s)),''));
      buttons.append(button('Choose a CSV',pick,''));
      show('recovery');
    }
    if(s.run!=null){
      const saved=make('a','Save previous report');saved.href='save?run='+s.run;saved.download='';
      $('previous').hidden=false;$('previous').replaceChildren('The previous completed run is still available. ',saved);
    }
  }

  // Only poll during execution. A stale response cannot replace a newer job.
  async function request(route,body){
    const args=body===undefined?{}:{method:'POST',headers:{'X-Session':session.token},body};
    const response=await fetch(route,args);
    const value=await response.json();
    if(response.status===409 && route.startsWith('cancel?'))return request('status');
    if(!response.ok)throw Error(value.message);
    return value;
  }
  async function sync(route='status',body){
    const version=++sequence;
    clearTimeout(timer);$('alert').hidden=true;
    try {
      const s=await request(route,body);
      if(version!==sequence)return;
      state=s;
      if(['reading','analyzing'].includes(s.state)){
        busy(s);timer=setTimeout(()=>sync(),160);return;
      }
      if(s.state==='ready'){
        const data=await request('result?run='+s.run);
        if(version!==sequence)return;
        ready(data,s.run);
      }else if(s.state==='idle')show('start');
      else recover(s);
    }catch(error){
      if(version!==sequence)return;
      $('simple').hidden=false;$('expert').hidden=true;
      txt('alert',error instanceof TypeError?'The local app is unavailable. Check the terminal and reopen its address.':error.message);
      $('alert').append(' ',button('Refresh',()=>location.reload()));
      $('alert').hidden=false;$('cancel').disabled=true;
      if(!$('pending').hidden){$('pending').hidden=true;$('choose').hidden=false;}
      scrollTo(0,0);
    }finally{if(version===sequence)pending=false;}
  }
  function start(route,data,label){
    if(pending||['reading','analyzing'].includes(state?.state))return;
    pending=true;
    $('drawer').close();
    if(!data?.full && location.hash)history.replaceState(null,'',location.pathname);
    const separator=route.includes('?')?'&':'?';
    busy({state:'reading',filename:label});
    $('cancel').disabled=true;
    sync(route+separator+'job='+state.job,data instanceof File?data:data?JSON.stringify(data):'');
  }
  function rerun(options){start('run',options,state.filename);}
  function pick(){$('file').click();}
  function upload(file){
    if(!file)return;
    if(file.size>16*1024*1024){
      txt('alert','This CSV exceeds 16 MiB. Select a smaller file. No new analysis was started.');$('alert').hidden=false;return;
    }
    start('upload?name='+encodeURIComponent(file.name),file,file.name);
  }
  $('browse').onclick=$('choose').onclick=pick;
  $('file').onchange=e=>{upload(e.target.files[0]);e.target.value='';};
  $('example').onclick=()=>start('example',null,'Fictional market posts');
  $('cancel').onclick=()=>{$('cancel').disabled=true;sync('cancel?job='+state.job,'');};
  $('more').onclick=()=>optionsPanel();
  const drop=$('drop');
  drop.ondragover=e=>{e.preventDefault();drop.classList.add('over');};
  drop.ondragleave=()=>drop.classList.remove('over');
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');upload(e.dataTransfer.files[0]);};
  if(offline)ready(session.report,null);
  else sync();
})();
