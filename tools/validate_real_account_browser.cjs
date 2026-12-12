/* Validate the integrated account, narrative and post-pair views on an imported report.
   Usage: node tools/validate_real_account_browser.cjs REPORT.html [results.json] */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

// Reconstruct observed neighbor pairs independently of the report's projection engine.
function expectedProjection(rows, snapshot, layer, config) {
  const incoming = layer === 'shared_followers';
  const direction = incoming ? 'followers' : 'following';
  const source = rows.filter(o => o.namespace === snapshot.namespace && o.snapshot_id === snapshot.id);
  const declarations = new Map(), sets = new Map(), expected = new Map();
  for (const o of source.filter(o => o.kind === 'list' && o.direction === direction && ['complete','partial'].includes(o.coverage))) {
    const account = JSON.stringify([o.namespace,o.account_id]);
    declarations.set(account,o.scope);
    sets.set(account,new Set());
  }
  for (const o of source.filter(o=>o.kind === 'follow')) {
    const owner = JSON.stringify([o.namespace,incoming ? o.target_account_id : o.source_account_id]);
    sets.get(owner)?.add(JSON.stringify([o.namespace,incoming ? o.source_account_id : o.target_account_id]));
  }
  const owners = [...sets.keys()].sort();
  for (const [i,a] of owners.entries()) for (const b of owners.slice(i+1)) {
    const left=sets.get(a), right=sets.get(b);
    if (declarations.get(a)!==declarations.get(b) || Math.min(left.size,right.size)<config.min_support) continue;
    const shared=[...left].filter(k=>right.has(k)).sort();
    if (!shared.length) continue;
    const score=shared.length/(left.size+right.size-shared.length);
    if (score>=config.threshold) expected.set(JSON.stringify([a,b]),{shared,score});
  }
  return expected;
}

async function checkTour(page, byId, download, raw, byPost) {
  const tour=raw.case_study;
  const sources=ids=>ids.map(id=>({id,source_url:byPost.get(id).metadata.source_url}));
  await byId('tourChambers').click();
  const chambers=(await download('acExport')).comparison;
  assert.deepEqual([chambers.left.key,chambers.right.key],tour.chambers);
  await byId('tourReposts').click();
  const parliament=(await download('acExport')).engagement;
  assert.equal(parliament.account_key,tour.parliament);
  assert.ok(parliament.performed.by_action.repost>0);
  await byId('acTabs').locator('button[data-tab="contradictions"]').click();
  const experimental=(await download('acExport')).experimental_comparison;
  assert.ok(experimental.pairs.length);
  await byId('acMain').getByRole('button',{name:'Inspect pair',exact:true}).first().click();
  const firstPair=experimental.pairs[0], pairText=await byId('acPairDetail').innerText();
  for(const side of [firstPair.left,firstPair.right]) assert.ok(pairText.includes(side.post_id) && byPost.has(side.post_id));
  const relations={};
  for(const pair of experimental.pairs) relations[pair.relation]=(relations[pair.relation] || 0)+1;

  await byId('tourAgenda').click();
  const group=raw.narrative.groups.find(g=>g.id===tour.agenda_group);
  assert.equal(group.post_ids.length,2);
  for (const id of group.post_ids) assert.ok((await byId('ndGroupDetail').innerText()).includes(id));

  await byId('tourFrames').click();
  const reading=raw.narrative.records.find(r=>r.post_id===tour.early_years_post);
  const labels=new Set(reading.frames.map(f=>f.label));
  assert.ok(['problem','cause','remedy'].every(label=>labels.has(label)));
  const frameDetail=await byId('ndPostDetail').innerText();
  assert.ok(frameDetail.includes(reading.post_id));
  for(const frame of reading.frames) {
    const evidence=frame.evidence;
    const text=evidence.field==='quoted_text'?reading.context.quoted_text:reading.text;
    assert.equal([...text].slice(evidence.start,evidence.end).join(''),evidence.text);
    assert.ok(frameDetail.includes(evidence.text));
  }
  await byId('tourNarrative').click();
  const scrutiny=raw.narrative.groups.find(g=>g.id===tour.scrutiny_group);
  assert.equal(scrutiny.kind,'candidate_narrative');
  assert.equal(scrutiny.post_ids.length,2);
  const narrativeDetail=await byId('ndGroupDetail').innerText();
  for(const id of scrutiny.post_ids)assert.ok(narrativeDetail.includes(id));

  await byId('tourMirror').click();
  const shared=await page.evaluate(()=>{
    const edge=currentEdges.find(e=>pairKey(e)===selectedKey);
    return {pair:[edge.a,edge.b],witness:edge.evidence[document.getElementById('witness').selectedIndex]};
  });
  assert.deepEqual(shared.pair,tour.mirror_pair);
  const a=shared.witness.post_a,b=shared.witness.post_b;
  assert.ok([a,b].includes(tour.briefing_post));
  assert.ok((await byId('evidence').innerText()).includes(a) && (await byId('evidence').innerText()).includes(b));
  assert.equal(await byId('signal').inputValue(),'url');
  assert.ok(byPost.get(a).canonical_url && byPost.get(a).canonical_url===byPost.get(b).canonical_url);
  for (const [index,id] of [a,b].entries()) {
    const card=byId('evidence').locator('article').nth(index);
    assert.equal(await card.getByRole('link',{name:'Original post ↗'}).getAttribute('href'),byPost.get(id).metadata.source_url);
    assert.equal(await card.getByRole('link',{name:'Linked destination ↗'}).getAttribute('href'),byPost.get(id).url);
  }
  const seconds=Math.abs(Date.parse(byPost.get(a).timestamp)-Date.parse(byPost.get(b).timestamp))/1000;
  assert.ok(Math.abs(seconds-shared.witness.delta_seconds)<0.001);
  assert.ok(seconds<=60);

  await byId('window').fill(String(raw.analyses.url.max_window_seconds));
  const repost=await page.evaluate(()=>{
    const ids=new Set(data.accounts.records.filter(r=>r.metadata.post_type==='repost').map(r=>r.post_id));
    for(const edge of currentEdges) {
      const index=edge.evidence.findIndex(e=>ids.has(e.post_a) || ids.has(e.post_b));
      if(index<0)continue;
      const e=edge.evidence[index];
      return {pair:edge.a+' ↔ '+edge.b,index,id:ids.has(e.post_a)?e.post_a:e.post_b};
    }
  });
  assert.ok(repost,'The tour sample includes a source-cited repost of a shared destination');
  await byId('pairs').getByRole('button',{name:repost.pair,exact:true}).click();
  await byId('witness').selectOption(String(repost.index));
  const actionLink=byId('evidence').getByRole('link',{name:'Repost source ↗'});
  assert.equal(await actionLink.getAttribute('href'),byPost.get(repost.id).metadata.source_url);

  await byId('tourNear').click();
  assert.equal(await byId('signal').inputValue(),'jaccard');
  assert.equal(await byId('similarity').inputValue(),'45');
  assert.equal(await byId('maximumSimilarity').inputValue(),'100');
  assert.equal(await byId('includeMaximum').isChecked(),false);
  const near=await page.evaluate(()=>currentEdges.find(e=>pairKey(e)===selectedKey));
  assert.deepEqual([near.a,near.b],tour.mirror_pair);
  assert.equal(near.matching_events,tour.mirror_matches);
  assert.ok(near.evidence.length && near.evidence.every(e=>e.similarity>=45 && e.similarity<100));

  await page.setViewportSize({width:390,height:844});
  const screenshotDir=process.env.OBSERVATORY_SCREENSHOTS;
  if(screenshotDir)fs.mkdirSync(screenshotDir,{recursive:true});
  await byId('parliamentTour').scrollIntoViewIfNeeded();
  assert.ok(await byId('parliamentTour').evaluate(el=>el.scrollWidth<=el.clientWidth));
  if(screenshotDir)await byId('parliamentTour').screenshot({path:path.join(screenshotDir,'parliament-tour-390.png')});
  await byId('tourMirror').click();
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  const widths=await byId('evidence').locator('div.id').evaluateAll(ids=>ids.map(el=>[el.clientWidth,el.scrollWidth]));
  assert.equal(widths.length,2);
  assert.ok(widths.every(([width,scroll])=>width>0 && scroll<=width),'Both native post IDs should wrap inside their evidence cards');
  if(screenshotDir)await byId('evidence').screenshot({path:path.join(screenshotDir,'parliament-witness-390.png')});
  return {chambers:tour.chambers.map(k=>JSON.parse(k)[1]),chamber_posts:[chambers.left.counts.posts,chambers.right.counts.posts],
    performed_reposts:parliament.performed.by_action.repost,experimental_relations:relations,agenda:sources(group.post_ids),
    frames:{post:sources([reading.post_id])[0],labels:[...labels]},candidate_narrative:sources(scrutiny.post_ids),
    shared_briefing:sources([a,b]),shared_destination:byPost.get(a).url,linked_repost_source:sources([repost.id])[0],
    gap_seconds:seconds,graded_matches:near.matching_events,mobile_viewport:390,source_id_widths:widths};
}

async function main() {
  const [file, resultFile] = process.argv.slice(2);
  if (!file) throw Error('Supply a generated HTML report with account and narrative analysis.');
  const url = pathToFileURL(path.resolve(file)).href;
  const options = {headless: true};
  if (process.env.OBSERVATORY_CHROME) options.executablePath = process.env.OBSERVATORY_CHROME;
  const browser = await chromium.launch(options);
  const errors = [], requests = [];
  try {
    async function open() {
      const context = await browser.newContext({acceptDownloads:true});
      const page = await context.newPage();
      page.setDefaultTimeout(10000);
      page.on('pageerror', error => errors.push(error.message));
      page.on('request', request => {if (/^https?:/i.test(request.url())) requests.push(request.url());});
      await page.goto(url);
      return page;
    }
    let page = await open();
    const byId = id => page.locator('#'+id);
    const tab = name => byId('acTabs').locator('button[data-tab="'+name+'"]').click();
    async function download(id) {
      const pending = page.waitForEvent('download');
      await byId(id).click();
      return JSON.parse(fs.readFileSync(await (await pending).path(), 'utf8'));
    }
    async function restore(id, session) {
      await byId(id).setInputFiles({name:'review.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(session))});
      await page.waitForFunction(id => !document.getElementById(id).value, id);
    }
    async function selectAccount(key) {
      const [namespace, account] = JSON.parse(key);
      await byId('acSearch').fill(account);
      const rows = byId('acDirectory').getByRole('button');
      const index = await rows.evaluateAll((rows,key) => rows.findIndex(b => b.dataset.key===key), key);
      assert.ok(index>=0, 'Expected account in the searchable directory');
      await rows.nth(index).click();
      assert.equal(await byId('acAccountTitle').textContent(), namespace+' / '+account);
    }
    async function layerThreshold(value) {
      await byId('acMain').getByText('Analysis parameters',{exact:true}).click();
      await byId('acParamthreshold').fill(String(value));
      await byId('acMain').getByRole('button',{name:'Apply layer parameters'}).click();
    }

    assert.ok(await byId('acWorkspace').isVisible());
    assert.ok(await byId('ndContent').isVisible());
    assert.ok(await byId('analysis').isVisible());
    const raw = JSON.parse(await byId('observatory-data').textContent());
    const records = raw.accounts.records.filter(r => r.timestamp && r.account_key && !r.quality_flags.some(f=>['conflicting_id','time_filter_unresolved'].includes(f)));
    const authors = [...new Set(records.map(r=>r.account_key))];
    assert.ok(authors.length>=2, 'Two dated account histories are required');
    const byPost = new Map(records.map(r => [r.post_id,r]));
    const n = raw.narrative;
    const editableStance = a => a.speaker_role==='author' && a.label!=='unclear';
    const target = n.records.find(r => byPost.has(r.post_id) && r.post_type!=='repost' && r.stances.some(editableStance))
      || n.records.find(r=>byPost.has(r.post_id) && r.text.trim());
    assert.ok(target);
    const actor = byPost.get(target.post_id).account_key, second = authors.find(key=>key!==actor);
    const summary = {file:path.basename(file),source_fingerprint:raw.accounts.dataset_fingerprint,browser:browser.version(),
      supplied_posts:raw.accounts.records.length,dated_accounts:authors.length,observations:raw.accounts.observations.length};

    // Check the account/day filter and comparison against the imported post rows.
    await selectAccount(actor);
    const day = target.timestamp.slice(0,10);
    await byId('acFrom').fill(day); await byId('acThrough').fill(day); await byId('acApply').click();
    await tab('profile');
    const scoped = await download('acExport');
    const expected = records.filter(r=>r.account_key===actor && r.timestamp.slice(0,10)===day).map(r=>r.post_id).sort();
    assert.deepEqual(scoped.posts.map(r=>r.post_id).sort(),expected);
    assert.equal(scoped.profile.counts.posts,expected.length);
    assert.ok(scoped.evidence_records.some(r=>r.post_id===target.post_id && r.raw && r.origins.length));
    await byId('acReset').click();
    await tab('compare');
    await byId('acCompareAccount').selectOption(second);
    const compared=await download('acExport');
    assert.equal(compared.comparison.left.counts.posts,records.filter(r=>r.account_key===actor).length);
    assert.equal(compared.comparison.right.counts.posts,records.filter(r=>r.account_key===second).length);

    // Keep the publication day fixed while advancing the measurement cutoff.
    const observations = raw.accounts.observations.filter(o=>o.eligible);
    const owners = new Map(records.map(r=>[JSON.stringify([r.platform_namespace,r.source_post_id]),r]));
    const measuredPost = o=>owners.get(JSON.stringify([o.namespace,o.post_id]));
    const metrics = observations.filter(o=>o.kind==='post_metric' && o.value!=null && measuredPost(o) &&
      Date.parse(o.observed_at)>=Date.parse(measuredPost(o).timestamp));
    const laterDay = o=>o.observed_at.slice(0,10)>measuredPost(o).timestamp.slice(0,10);
    const metric = metrics.find(o=>laterDay(o) && o.value>0) || metrics.find(laterDay) || metrics[0];
    await tab('observations');
    if (metric) {
      const owner=measuredPost(metric), published=owner.timestamp.slice(0,10), observed=metric.observed_at.slice(0,10);
      await selectAccount(owner.account_key);
      await byId('acFrom').fill(published);await byId('acThrough').fill(published);await byId('acApply').click();
      const historical=await download('acExport');
      if (observed>published) assert.ok(!historical.observations.some(o=>o.id===metric.id && o.namespace===metric.namespace));
      await byId('acCutoff').fill(observed);await byId('acApply').click();
      summary.measurement={post:owner.post_id,publication_day:published,observation_day:observed,metric:metric.metric,
        source_url:owner.metadata?.source_url || null};
    }
    assert.ok(await byId('acMain').getByRole('heading',{name:'Performed actions',exact:true}).first().isVisible());
    const engagement=(await download('acExport')).engagement;
    if (metric) {
      const selected = engagement.received.measurements.find(m=>m.source_post_id===metric.post_id && m.metric===metric.metric && m.definition===metric.definition);
      assert.ok(selected && selected.readings.some(r=>r.observation_ids.includes(metric.id)), 'Measurement must cite its original observation');
      const readings=selected.readings, latest=readings[readings.length-1];
      assert.equal(selected.value,latest.value);
      if (latest.status==='measured') assert.ok(observations.some(o=>latest.observation_ids.includes(o.id) && o.value===selected.value));
      summary.measurement.value=selected.value;
    } else {
      assert.equal(engagement.received.measurements.filter(m=>m.value!=null).length,0);
    }
    summary.tested_received_measurement=Boolean(metric);

    await byId('acReset').click();
    const observedAction=observations.find(o=>o.kind==='interaction' && authors.includes(JSON.stringify([o.namespace,o.actor_id])));
    if (observedAction) {
      await selectAccount(JSON.stringify([observedAction.namespace,observedAction.actor_id]));
      const full=(await download('acExport')).engagement;
      const cited=full.performed.actions.concat(full.performed.disputed).find(a=>a.observation_ids.includes(observedAction.id));
      assert.ok(cited,'An imported action must resolve to an event or explicitly disputed record');
      summary.performed_action={actor:observedAction.actor_id,action:observedAction.action,observation_id:observedAction.id,
        observed_at:observedAction.observed_at,occurred_at:observedAction.occurred_at,by_action:full.performed.by_action};
    }
    // Inspect witnesses and compare projections with the observed neighbor sets.
    await tab('layers');
    summary.layers={};
    const snapshotSizes=new Map();
    for (const o of observations.filter(o=>o.kind==='follow')) {
      const key=JSON.stringify([o.namespace,o.snapshot_id]); snapshotSizes.set(key,(snapshotSizes.get(key)||0)+1);
    }
    const biggestSnapshot=[...snapshotSizes].sort((a,b)=>b[1]-a[1])[0]?.[0];
    for (const layer of ['content','sharing','timing','direct','shared_following','shared_followers']) {
      await byId('acLayer').selectOption(layer);
      const projection=layer==='shared_following' || layer==='shared_followers';
      if (biggestSnapshot && (layer==='direct' || projection)) await byId('acSnapshot').selectOption(biggestSnapshot);
      let result=(await download('acExport')).layer;
      assert.equal(result.layer,layer);
      if (projection && result.snapshot && result.status!=='limited') {
        if (!result.edges.length && expectedProjection(observations,result.snapshot,layer,{...result.config,threshold:0}).size) {
          await layerThreshold(0);
          result=(await download('acExport')).layer;
        }
        const expected=expectedProjection(observations,result.snapshot,layer,result.config);
        assert.equal(result.edges.length,expected.size);
        for(const edge of result.edges) {
          const actual=expected.get(JSON.stringify([edge.source,edge.target].sort()));
          assert.ok(actual);
          assert.deepEqual([...edge.intersection].sort(),actual.shared);
          assert.equal(edge.score,actual.score);
        }
      }
      summary.layers[layer]={status:result.status,edges:result.edges.length,threshold:result.config.threshold};
      if (!result.edges.length) continue;
      await byId('acMain').getByRole('button',{name:'Inspect contributions'}).first().click();
      assert.ok(await byId('acEvidence').isVisible());
      await byId('acClose').click();
      if (layer==='direct') for (const edge of result.edges) {
        const ids=edge.evidence.flatMap(w=>w.observation_ids);
        assert.ok(observations.some(o=>o.kind==='follow' && ids.includes(o.id) && o.snapshot_id===result.snapshot.id &&
          JSON.stringify([o.namespace,o.source_account_id])===edge.source && JSON.stringify([o.namespace,o.target_account_id])===edge.target));
      }
      if (projection) {
        const edge=result.edges[0];
        summary.layers[layer].example={source:JSON.parse(edge.source)[1],target:JSON.parse(edge.target)[1],
          shared:edge.intersection.length,left_size:edge.left_size,right_size:edge.right_size,score:edge.score,snapshot:result.snapshot.id};
      }
    }
    if (summary.layers.content.status==='ready' && !summary.layers.content.edges) {
      await byId('acLayer').selectOption('content');
      await layerThreshold(0.05);
      const result=(await download('acExport')).layer;
      summary.layers.content.lower_threshold={threshold:result.config.threshold,edges:result.edges.length};
      if(result.edges.length) {
        await byId('acMain').getByRole('button',{name:'Inspect contributions'}).first().click();
        assert.ok(await byId('acEvidence').isVisible());
        assert.ok(result.edges[0].evidence.some(w=>w.post_ids.some(id=>byPost.has(id))));
        await byId('acClose').click();
      }
      await layerThreshold(summary.layers.content.threshold);
    }
    await selectAccount(actor);
    await tab('contradictions');
    const experimental=(await download('acExport')).experimental_comparison;
    assert.ok(experimental.experimental);
    summary.experimental_pairs=experimental.pairs.length;
    if(await byId('acExperimental').isEnabled()) {
      await byId('acExperimental').uncheck();
      assert.equal((await download('acExport')).experimental_comparison.status,'disabled');
      await byId('acExperimental').check();
    }

    // Inspect an extracted group passage, a side-by-side reading and the review queue.
    await byId('ndOverviewTab').click();
    assert.equal(await byId('ndGroupList').locator('button').count(),n.groups.length);
    if(n.groups.length) {
      const group=n.groups[0],rep=group.representative;
      await byId('ndGroupList').locator('button').first().click();
      const shown=await byId('ndGroupDetail').textContent();
      assert.ok(shown.includes(rep.post_id) && shown.includes(rep.evidence.text));
      const record=n.records.find(r=>r.post_id===rep.post_id);
      const passage=rep.evidence.field==='quoted_text'?record.context.quoted_text:record.text;
      assert.equal([...passage].slice(rep.evidence.start,rep.evidence.end).join(''),rep.evidence.text);
      summary.representative_group={kind:group.kind,label:group.label,posts:group.post_count,representative:rep.post_id,
        source_url:record.source_url || byPost.get(rep.post_id)?.metadata.source_url || null};
    }
    await byId('ndCompareTab').click();
    assert.ok(await byId('ndLeftEvidence').isVisible());
    if(await byId('ndRight').locator('option').count()) {
      for(const side of ['Left','Right']) {
        const source=await byId('nd'+side).inputValue();
        if(source) assert.ok((await byId('nd'+side+'Evidence').textContent()).includes(n.records.find(r=>r.post_id===source).text));
      }
    }
    await byId('ndReviewTab').click();
    await byId('ndFilters').locator('summary').click();
    await byId('ndFilterSearch').fill(target.post_id);
    const buttons=byId('ndQueueList').locator('button');
    const at=await buttons.evaluateAll((buttons,id)=>buttons.findIndex(b=>b.dataset.postId===id),target.post_id);
    assert.ok(at>=0); await buttons.nth(at).click();
    const detail=byId('ndPostDetail');
    assert.ok((await detail.textContent()).includes(target.text));
    const stances=detail.locator('details').filter({has:page.locator('summary',{hasText:/^Review stance$/})});
    if (await stances.count()) {
      const editor=stances.nth(Math.max(0,target.stances.findIndex(editableStance)));
      await editor.locator(':scope > summary').click();
      await editor.getByLabel('Corrected stance').selectOption('unclear');
      await editor.getByRole('button',{name:'Save correction',exact:true}).click();
    } else {
      const editor=detail.locator('details').filter({has:page.locator('summary',{hasText:'Add an evidence-grounded reviewer annotation'})});
      await editor.locator(':scope > summary').click();
      await editor.getByLabel('Target',{exact:true}).fill('Passage selected in transient browser validation');
      await editor.getByLabel('Speaker',{exact:true}).fill('Uncertain');
      await editor.getByLabel('Speaker role').selectOption('unattributed');
      await editor.getByLabel('Reviewer label').selectOption('unclear');
      await editor.getByLabel('Select the supporting passage').evaluate(e=>e.setSelectionRange(0,e.value.length));
      await editor.getByRole('button',{name:'Save reviewer annotation'}).click();
    }
    const session=await download('ndExportReview');
    const decision=session.events.find(e=>e.owner===target.post_id && e.action==='correct');
    assert.ok(decision);
    assert.equal(decision.kind==='stance' ? decision.value : decision.value.label,'unclear');
    summary.narrative={groups:n.groups.length,predicted_claims:n.records.reduce((total,r)=>total+r.claims.length,0),review_mode:decision.kind};

    // Preserve the source and repeat the reviewed profile from the downloaded sessions.
    await byId('acBasis').selectOption('reviewed');await tab('profile');
    await byId('acReviewEditor').locator('summary').click();
    await byId('acNote').fill('Transient browser validation of source and review portability.');
    await byId('acBookmark').check();await byId('acSave').click();
    const accountSession=await download('acExportReview');
    await page.reload();
    assert.equal(await byId('acNote').inputValue(),accountSession.events[0].value.note);
    const reviewed=await download('acExport');
    assert.equal(reviewed.annotation_basis,'reviewed');
    assert.deepEqual(reviewed.reviewer_annotation_events,[decision]);
    if (decision.kind==='stance' && target.post_type!=='repost' && target.stances.some(s=>s.id===decision.item && editableStance(s))) {
      assert.ok(reviewed.profile.sequence.some(s=>s.post_id===target.post_id && s.id===decision.item && s.label==='unclear'));
    }
    await page.context().close();
    page=await open();
    await restore('ndRestore',session); await restore('acRestore',accountSession);
    await selectAccount(actor); await byId('acBasis').selectOption('reviewed');await tab('profile');
    const restored=await download('acExport');
    assert.deepEqual(restored.profile,reviewed.profile);
    assert.deepEqual(restored.review.events,accountSession.events);
    assert.deepEqual(restored.reviewer_annotation_events,[decision]);
    const original=await page.evaluate(id=>data.narrative.records.find(r=>r.post_id===id),target.post_id);
    assert.deepEqual(original,target);

    // Exercise the visible maximum-score control on a nonidentical pair.
    const method=['jaccard','tfidf'].find(m=>raw.analyses[m]?.evidence.some(e=>e.similarity>0 && e.similarity<100));
    assert.ok(method,'The demonstration needs a genuine, graded cross-account post match.');
    const bundle=raw.analyses[method];
    const strongest=bundle.evidence.reduce((score,e)=>e.similarity<100 ? Math.max(score,e.similarity) : score,0);
    const floor=Math.max(bundle.minimum_similarity,Math.min(70,Math.floor(strongest) || strongest));
    await byId('signal').selectOption(method);
    await byId('similarity').evaluate((input,score)=>{
      input.value=String(score);input.dispatchEvent(new Event('input',{bubbles:true}));
    },floor);
    await byId('threshold').fill('1');
    await byId('window').fill(String(bundle.max_window_seconds));
    await byId('maximumSimilarity').fill('100');
    await byId('includeMaximum').check();
    await byId('includeMaximum').uncheck();
    const result=await page.evaluate(()=>({pairs:currentEdges.length,example:currentEdges[0]?.evidence[0]}));
    assert.ok(result.pairs>0 && result.example.similarity>=floor && result.example.similarity<100);
    assert.ok(bundle.evidence.some(e=>e.post_a===result.example.post_a && e.post_b===result.example.post_b && e.similarity===result.example.similarity));
    await byId('pairs').locator('button').first().click();
    const visible=await byId('evidence').innerText();
    for(const id of [result.example.post_a,result.example.post_b]) assert.ok(visible.includes(id));
    const witness=[result.example.post_a,result.example.post_b];
    summary.nonperfect_post_pairs={method,floor,window_seconds:bundle.max_window_seconds,account_pairs:result.pairs,witness,
      source_urls:witness.map(id=>byPost.get(id)?.metadata.source_url || null),score:result.example.similarity};
    await byId('maximumSimilarity').fill(String(result.example.similarity));
    assert.ok(await page.evaluate(max=>currentEdges.every(edge=>edge.evidence.every(e=>e.similarity<max)),result.example.similarity));
    await byId('includeMaximum').check();
    assert.ok(await page.evaluate(max=>currentEdges.some(edge=>edge.evidence.some(e=>e.similarity===max)),result.example.similarity));
    if(raw.analyses.semantic) {
      const semantic=raw.analyses.semantic;
      const floor=Math.min(80,Math.floor(semantic.evidence.reduce((max,e)=>e.similarity<100 ? Math.max(max,e.similarity) : max,0)));
      assert.ok(floor>=semantic.minimum_similarity,'A graded semantic witness should be available at the export minimum');
      await byId('maximumSimilarity').fill('100');
      await byId('includeMaximum').uncheck();
      await byId('signal').selectOption('semantic');
      await byId('similarity').evaluate((input,value)=>{
        input.value=String(value);input.dispatchEvent(new Event('input',{bubbles:true}));
      },floor);
      await byId('window').fill(String(semantic.max_window_seconds));
      await byId('pairs').locator('button').first().click();
      const witness=await page.evaluate(()=>currentEdges.find(e=>pairKey(e)===selectedKey).evidence[0]);
      for(const id of [witness.post_a,witness.post_b]) assert.ok((await byId('evidence').innerText()).includes(id));
      assert.ok(witness.method==='semantic' && witness.similarity>=floor && witness.similarity<100);
      assert.ok(semantic.evidence.some(e=>e.post_a===witness.post_a && e.post_b===witness.post_b && e.similarity===witness.similarity));
      summary.semantic={model:raw.semantic.model,revision:raw.semantic.revision,minimum:floor,score:witness.similarity,
        witnesses:[witness.post_a,witness.post_b]};
    }
    summary.fixed_comparisons={};
    for (const [type,ref] of [['content',raw.content_reference],['legacy',raw.reference]]) {
      await byId('referenceType').selectOption(type);
      assert.equal(await byId('observedBaseline').textContent(),ref ? String(ref.observed_edges) : 'Not run');
      if(ref) {
        assert.equal(await byId('shuffledBaseline').textContent(),ref.shuffled_mean.toFixed(1));
        summary.fixed_comparisons[type]={observed:ref.observed_edges,shuffles:ref.shuffled_edge_counts.length};
      }
    }
    if(raw.case_study?.id==='uk-parliament') summary.guided_tour=await checkTour(page,byId,download,raw,byPost);
    assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
    const output={status:'passed',...summary,errors,automatic_http_requests:requests};
    if (resultFile) fs.writeFileSync(resultFile,JSON.stringify(output,null,2)+'\n');
    console.log(JSON.stringify(output,null,2));
  } finally {await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
