/* Review sessions contain human annotations, not inferred labels. No network. */
(function(root){
 'use strict';
 function validateSession(value, fingerprint, groupIds){
  if(!value || value.schema_version!==1 || value.dataset_fingerprint!==fingerprint || !Array.isArray(value.items))throw new Error('Review file belongs to a different dataset or schema.');
  const allowed=new Set(groupIds),seen=new Set();
  if(value.items.length>allowed.size)throw new Error('Too many review entries.');
  for(const item of value.items){
   if(!item || !allowed.has(item.group_id)||seen.has(item.group_id)||!['unreviewed','reviewed','follow_up','dismissed'].includes(item.status)||typeof item.bookmarked!=='boolean'||typeof item.note!=='string'||item.note.length>10000)throw new Error('Invalid review entry.');
   seen.add(item.group_id);
  }
  return value.items.map(i=>({group_id:i.group_id,status:i.status,bookmarked:i.bookmarked,note:i.note}));
 }
 root.ObservatoryReview={validateSession};
 if(typeof module!=='undefined'&&module.exports)module.exports=root.ObservatoryReview;
})(typeof globalThis!=='undefined'?globalThis:this);

function startReviewDesk(){
 const ingestion=data.ingestion;
 if(!ingestion)return;
 const section=$('reviewDesk');section.hidden=false;$('reviewLink').hidden=false;
 document.querySelector('.stats .label').textContent='Analysis-eligible posts';
 document.querySelector('.stats small').textContent='Excludes review-only and quarantined records';
 const records=ingestion.records,groups=data.review.groups,byId=new Map(records.map(r=>[r.post_id,r]));
 const groupMap=new Map(groups.map(g=>[g.id,g])),fingerprint=ingestion.manifest.dataset_fingerprint;
 const storageKey='observatory-review-v1:'+fingerprint;
 let notes=new Map(),pageIndex=0,selected='',evidencePage=0,visible=[];
 function state(id){return notes.get(id)||{group_id:id,status:'unreviewed',bookmarked:false,note:''};}
 function notify(message){$('reviewMessage').textContent=message;}
 function session(){return {schema_version:1,dataset_fingerprint:fingerprint,items:[...notes.values()],
  view:{query:$('reviewSearch').value,language:$('reviewLanguage').value,eligibility:$('reviewEligibility').value,sort:$('reviewSort').value,status:$('reviewFilter').value},
  analysis_parameters:activeParams};}
 function save(){try{localStorage.setItem(storageKey,JSON.stringify(session()));notify('Review saved in this browser. Export a review file to keep a portable copy.');}catch(e){notify('Browser storage unavailable. Export your review file before closing.');}}
 try{const saved=localStorage.getItem(storageKey);if(saved)notes=new Map(ObservatoryReview.validateSession(JSON.parse(saved),fingerprint,groups.map(g=>g.id)).map(x=>[x.group_id,x]));}
 catch(e){notify('Stored review could not be loaded. You can restore a compatible exported review file.');}
 const counts=ingestion.manifest.counts;
 $('qualitySummary').textContent=`${counts.scanned_rows} rows scanned · ${counts.retained_records} retained · ${counts.analysis_eligible} ready for analysis · ${counts.review_only} review only · ${counts.duplicate_rows} duplicates collapsed · ${counts.quarantined_rows} rows quarantined · ${counts.filtered_rows} filtered out`;
 $('qualityDetails').textContent=JSON.stringify(ingestion.manifest,null,2);
 $('qualityIssues').textContent=ingestion.issues.length?JSON.stringify(ingestion.issues.slice(0,100),null,2)+(ingestion.issues.length>100?'\nShowing first 100 issues. Download full import for all.':''):'No row-level validation issues.';
 const card=ingestion.manifest.source_card;
 $('sourceAttribution').textContent=card.citation||'User-supplied dataset. Inspect provenance before interpreting results.';
 $('samplingLimits').textContent=Array.isArray(card.limits)?card.limits.join(' '):String(card.limits||'');
 $('groupingNote').textContent=data.review.grouping+' '+data.review.ranking+' Filters below affect the review queue only; analysis controls above govern account relationships.';
 $('reviewLanguage').innerHTML='<option value="">All languages</option>'+[...new Set(records.map(r=>r.language||'unknown'))].sort().map(l=>`<option value="${esc(l)}">${esc(l)}</option>`).join('');
 function matches(r){
  const query=$('reviewSearch').value.trim().toLocaleLowerCase(),language=$('reviewLanguage').value,eligible=$('reviewEligibility').value;
  return (!query||[r.text,r.account_id,r.source_post_id].join(' ').toLocaleLowerCase().includes(query))&&(!language||(r.language||'unknown')===language)&&(!eligible||(eligible==='ready')===r.analysis_eligible);
 }
 function draw(){
  const filter=$('reviewFilter').value;
  visible=groups.filter(g=>g.post_ids.some(id=>matches(byId.get(id)))&&(!filter||(filter==='bookmarked'?state(g.id).bookmarked:state(g.id).status===filter)));
  if($('reviewSort').value==='recent')visible.sort((a,b)=>(b.last||'').localeCompare(a.last||'')||a.id.localeCompare(b.id));
  if($('reviewSort').value==='unreviewed')visible.sort((a,b)=>(state(a.id).status!=='unreviewed')-(state(b.id).status!=='unreviewed')||b.account_count-a.account_count||b.post_count-a.post_count||a.id.localeCompare(b.id));
  pageIndex=Math.min(pageIndex,Math.max(0,Math.ceil(visible.length/25)-1));
  const shown=visible.slice(pageIndex*25,(pageIndex+1)*25);
  if(!visible.some(g=>g.id===selected)){selected=shown[0]?.id||'';evidencePage=0;}
  $('reviewCount').textContent=`${visible.length} groups · page ${pageIndex+1} of ${Math.max(1,Math.ceil(visible.length/25))}`;
  $('reviewQueue').innerHTML=shown.map(g=>`<button class="review-item ${g.id===selected?'chosen':''}" data-group="${g.id}" aria-pressed="${g.id===selected}"><strong>${g.account_count} accounts · ${g.post_count} posts${state(g.id).bookmarked?' · ★':''}</strong><span>${esc((g.representative||'(Link-only post)').slice(0,180))}</span><small>${esc(state(g.id).status.replace('_',' '))}${g.review_only?' · '+g.review_only+' review-only':''}</small></button>`).join('')||'<p>No groups match these review filters.</p>';
  $('reviewQueue').querySelectorAll('[data-group]').forEach(b=>b.onclick=()=>{selected=b.dataset.group;evidencePage=0;draw();});
  $('reviewPrev').disabled=pageIndex===0;$('reviewNext').disabled=(pageIndex+1)*25>=visible.length;
  drawDetail();
 }
 function drawDetail(){
  const g=groupMap.get(selected);$('reviewEditor').hidden=!g;
  if(!g){$('groupEvidence').textContent='Choose a group to inspect original records.';$('groupTitle').textContent='No group selected';return;}
  const s=state(g.id);$('reviewState').value=s.status;$('reviewBookmark').checked=s.bookmarked;$('reviewNote').value=s.note;
  $('groupTitle').textContent=g.reason;
  const matching=g.post_ids.map(id=>byId.get(id)).filter(matches);
  $('groupContext').textContent=`Showing ${matching.length} posts matching the queue filters out of ${g.post_count} in the full group. ${g.first||'Unknown start'} → ${g.last||'unknown end'}. Grouping does not establish agreement or intent.`;
  evidencePage=Math.min(evidencePage,Math.max(0,Math.ceil(matching.length/20)-1));
  $('groupEvidence').innerHTML=matching.slice(evidencePage*20,(evidencePage+1)*20).map(r=>`<article class="post"><div class="post-top"><strong>${esc(r.account_id||'Unknown account')}</strong><span>${esc(r.timestamp||'Unknown / invalid time')}</span></div><p>${esc(r.text||'(No text)')}</p><div class="id">${esc(r.source_post_id)} · ${esc(r.language||'unknown language')} · ${esc(r.metadata.post_type)}</div><p class="quality-flag">${r.analysis_eligible?'Eligible for account/time analysis':'Review only: excluded from account/time analysis'}${r.quality_flags.length?' · '+esc(r.quality_flags.join(', ')):''}</p><details><summary>Original record and provenance</summary><pre>${esc(JSON.stringify({raw:r.raw,metadata:r.metadata,origins:r.origins},null,2))}</pre></details></article>`).join('');
  $('evidencePaging').textContent=`Evidence page ${evidencePage+1} of ${Math.max(1,Math.ceil(matching.length/20))}`;
  $('groupPrev').disabled=evidencePage===0;$('groupNext').disabled=(evidencePage+1)*20>=matching.length;
 }
 function annotate(){if(!selected)return;notes.set(selected,{group_id:selected,status:$('reviewState').value,bookmarked:$('reviewBookmark').checked,note:$('reviewNote').value});save();}
 function download(value,name){const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)+'\n'],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 ['reviewSearch','reviewLanguage','reviewEligibility','reviewSort','reviewFilter'].forEach(id=>$(id).addEventListener('input',()=>{pageIndex=0;evidencePage=0;draw();}));
 $('reviewPrev').onclick=()=>{pageIndex--;draw();};$('reviewNext').onclick=()=>{pageIndex++;draw();};
 $('groupPrev').onclick=()=>{evidencePage--;drawDetail();};$('groupNext').onclick=()=>{evidencePage++;drawDetail();};
 $('reviewState').onchange=()=>{annotate();draw();};$('reviewBookmark').onchange=()=>{annotate();draw();};$('reviewNote').oninput=annotate;
 $('exportReview').onclick=()=>download({...session(),provenance:ingestion.manifest},'observatory_review.json');
 $('exportImport').onclick=()=>download(ingestion,'observatory_import.json');
 $('exportEvidence').onclick=()=>{const g=groupMap.get(selected);if(!g)return;download({...session(),export_scope:'Selected full normalized-text group, including posts hidden by review filters',provenance:ingestion.manifest,group:g,records:g.post_ids.map(id=>byId.get(id)),interpretation:'Human review evidence; no attribution or intent inferred.'},'observatory_evidence.json');};
 $('restoreReview').onchange=async event=>{
  const file=event.target.files[0];if(!file)return;
  try{
   if(file.size>10000000)throw new Error('Review file exceeds 10 MB.');
   const restored=JSON.parse(await file.text());
   const items=ObservatoryReview.validateSession(restored,fingerprint,groups.map(g=>g.id));
   const conflicts=items.filter(i=>{
    const previous=notes.get(i.group_id);
    return previous && (previous.status!==i.status || previous.note!==i.note || previous.bookmarked!==i.bookmarked);
   });
   if(conflicts.length && !window.confirm('This file has different notes or status for '+conflicts.length+' group(s) already reviewed here. Replace those entries with the versions from this file?')){
    notify('Restore cancelled. Your entries are still available.');return;
   }
   for(const item of items)notes.set(item.group_id,item);
   save();draw();notify('Restored '+items.length+' review entries and kept other groups. Saved filters are available in the file.');
  }
  catch(e){notify('Could not restore: '+e.message);}finally{event.target.value='';}
 };
 draw();
}
