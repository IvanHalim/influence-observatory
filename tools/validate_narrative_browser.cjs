/* Exercise the shipped offline report in Chromium. npm ci */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {pathToFileURL} = require('node:url');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright-core');

async function main() {
  const root = path.resolve(__dirname, '..');
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'observatory-narrative-ui-'));
  const demo = path.resolve(process.argv[2] || path.join(root,'reports/Narrative_Observatory.html'));
  const checks = [], errors = [], requests = [];
  const options = {headless:true};
  if (process.env.OBSERVATORY_CHROME) options.executablePath = process.env.OBSERVATORY_CHROME;
  const browser = await chromium.launch(options);
  const version = browser.version();
  try {
    const context = await browser.newContext({viewport:{width:1380,height:1000},acceptDownloads:true});
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => {if (/^https?:/.test(r.url())) requests.push(r.url());});
    const $ = id => page.locator('#'+id);
    const text = id => $(id).innerText();
    const click = id => $(id).click();
    const button = (loc,name) => loc.getByRole('button',{name,exact:true});
    const toggle = (loc, title) => loc.locator('summary').filter({hasText:title}).first().click();
    const ensureOpen = async details => {if (!(await details.evaluate(e=>e.open))) await details.locator(':scope > summary').click();};
    const runJson = () => page.evaluate(() => JSON.parse(document.getElementById('observatory-data').textContent).narrative);
    async function getDownload(id) {
      const wait = page.waitForEvent('download');
      await click(id);
      const file = await wait;
      return JSON.parse(fs.readFileSync(await file.path(),'utf8'));
    }
    async function restore(value) {
      await $('ndRestore').setInputFiles({name:'portable.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(value))});
      await page.waitForFunction(() => !document.getElementById('ndRestore').value);
    }
    const post = id => page.locator('#ndQueueList button').filter({has:page.locator('span',{hasText:id+' ·'})});
    const choose = async id => {await post(id).click(); assert.match(await text('ndPostDetail'), new RegExp(id));};
    const scope = page.locator('#narrativeDesk');
    await page.goto(pathToFileURL(demo).href);
    const run = await runJson();
    assert.equal(await $('ndContent').isVisible(),true,await text('ndMessage'));
    assert.match(await text('ndScope'),/Fictional fixture/);
    assert.match(await text('ndGroupDetail'),/First observed in this dataset/);
    assert.match(await text('ndGroupList'),/candidate narrative/);
    assert.equal(run.records.length,12);
    const id = suffix => run.records.find(r=>r.source_post_id===suffix).post_id;
    const group = run.groups[0];
    assert.equal((await $('ndGroupDetail').locator('button.nd-row').allTextContents()).length, group.post_count);
    const labelEditor = $('ndGroupDetail').locator('details').filter({has:page.getByText('Review label',{exact:true})});
    await ensureOpen(labelEditor);
    await labelEditor.getByLabel('Corrected label',{exact:true}).fill('Reviewer park access label');
    await button(labelEditor,'Save correction').click();
    assert.match(await text('ndGroupDetail'),/Reviewer park access label/);
    assert.match(await text('ndGroupList'),new RegExp(group.label.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')));
    await $('ndGroupDetail').getByRole('button').filter({hasText:id('p01')}).click();
    assert.ok(await $('ndReview').isVisible());
    checks.push('Fictional scope, full predicted group timeline, chronological evidence links and separate reviewer label.');

    await choose(id('p02'));
    assert.match(await text('ndPostDetail'),/Speaker · Mira \(attributed\)/);
    assert.match(await text('ndPostDetail'),/Stance · opposition/);
    await choose(id('p03'));
    assert.match(await text('ndPostDetail'),/no explicit author stance/);
    assert.match(await text('ndPostDetail'),/Speaker · Jules/);
    await choose(id('p04')); assert.match(await text('ndPostDetail'),/Frame · problem/);
    await choose(id('p05')); assert.match(await text('ndPostDetail'),/abstained/);
    await choose(id('p06')); assert.match(await text('ndPostDetail'),/Review assignment/);
    await choose(id('p07')); assert.match(await text('ndPostDetail'),/No supported annotation/);
    await choose(id('p10')); assert.match(await text('ndPostDetail'),/bus lane/i);
    checks.push('Original support, counter-quotation, opposing reported speakers, budget, sarcasm, paraphrase, bare share and multiple targets remain inspectable.');

    await click('ndCompareTab');
    const commonTopic = run.records.find(r=>r.post_id===id('p01')).topics[0];
    await $('ndCompareTopic').selectOption(commonTopic);
    await $('ndLeft').selectOption(id('p01'));
    await $('ndRight').selectOption(id('p04'));
    assert.match(await text('ndLeftEvidence'),/Frame · remedy/);
    assert.match(await text('ndRightEvidence'),/Frame · problem/);
    assert.ok((await text('ndRightEvidence')).includes('$45,000'));
    assert.equal(await $('ndRight').locator('option').evaluateAll((opts,pid)=>opts.some(o=>o.value===pid),id('p01')),false);
    checks.push('Two different posts in one topic show frame functions alongside supporting passages.');

    await click('ndReviewTab');
    const queueIds = () => $('ndQueueList').locator('button').evaluateAll(opts=>opts.map(o=>o.dataset.postId));
    assert.deepEqual(await queueIds(),run.queue.orders.priority);
    await ensureOpen($('ndFilters'));
    await $('ndFilterStance').selectOption('opposition');
    const opposed = run.records.filter(r=>r.stances.some(a=>a.label==='opposition')).map(r=>r.post_id);
    assert.deepEqual(await queueIds(),run.queue.orders.priority.filter(pid=>opposed.includes(pid)));
    const bus = run.records.find(r=>r.post_id===id('p10')).stances.find(s=>s.label==='support').target;
    await $('ndFilterTarget').selectOption(bus);
    assert.ok(!(await queueIds()).includes(id('p10')),'opposition to the park must not count as opposition to the bus lane');
    await click('ndClear');
    for (const k of ['coverage','chronological','random','legacy']) {
      await $('ndOrder').selectOption(k); assert.deepEqual(await queueIds(),run.queue.orders[k]);
    }
    await toggle($('ndReview'),'Review priority weights');
    for (const k of Object.keys(run.queue.weights)) await $('ndWeight'+k).fill('0');
    await click('ndApplyWeights'); assert.match(await text('ndMessage'),/positive value/);
    await $('ndWeightcoverage').fill('1'); await click('ndApplyWeights');
    assert.deepEqual(await queueIds(),run.queue.orders.coverage);
    await $('ndFilterStart').fill('2026-04-05'); await $('ndFilterEnd').fill('2026-04-05');
    assert.deepEqual((await queueIds()).sort(),[id('p09'),id('p10')].sort());
    await $('ndFilterSearch').fill('no such source');assert.match(await text('ndQueueList'),/No posts/);
    await click('ndClear');
    checks.push('Default order, four baseline orders, date/stance/search projections, weight validation and custom coverage-only parity.');

    await choose(id('p01')); const detail = $('ndPostDetail');
    await $('ndReviewer').fill('Reviewer A');
    const stanza = () => detail.locator('div.nd-block').filter({has:page.locator('strong',{hasText:'Stance · support'})}).first();
    const edit = async (section,title) => {const s=section.locator('details').filter({has:page.locator('summary',{hasText:title})}).first();await ensureOpen(s);return s;};
    let s=await edit(stanza(),'Review stance');
    await s.getByLabel('Corrected stance').selectOption('mixed_conditional');await button(s,'Save correction').click();
    assert.match(await text('ndPostDetail'),/Reviewed stance · correct → mixed_conditional/);
    assert.equal(await $('ndPostStatus').inputValue(),'reviewed');
    s=await edit(stanza(),'Review target');
    await s.getByLabel('Corrected target').fill('Temporary park closure');await button(s,'Save correction').click();
    s=await edit(stanza(),'Review speaker');
    await s.getByLabel('Corrected speaker',{exact:true}).fill('Mira');await s.getByLabel('Corrected speaker role').selectOption('attributed');
    await button(s,'Save correction').click();
    assert.match(await text('ndPostDetail'),/Mira \(attributed\)/);
    const frame=detail.locator('div.nd-block').filter({has:page.locator('strong',{hasText:'Frame · remedy'})});
    s=await edit(frame,'Review frame');await button(s,'Accept').click();
    s=await edit(frame,'Reviewed frame');await s.getByLabel('Corrected frame').selectOption('evaluation');
    await button(s,'Save correction').click();
    assert.match(await text('ndPostDetail'),/Reviewed frame · correct → evaluation/);
    s=await edit(frame,'Reviewed frame');await button(s,'Reject').click();
    s=await edit(detail,'Review assignment');await button(s,'Reject').click();
    await choose(id('p04'));s=await edit(detail,'Review assignment');
    await s.getByLabel('Corrected assignment').selectOption(group.id);await button(s,'Save correction').click();
    assert.match(await text('ndPostDetail'),/Reviewed assignment · correct/);
    await choose(id('p01'));
    await $('ndPostStatus').selectOption('deferred');await $('ndBookmark').check();
    const hostile='</textarea><img src=x onerror="window.narrativeExecuted=1">';
    await $('ndNote').fill(hostile);await button(detail,'Save post review').click();
    await $('ndReviewFilter').selectOption('deferred');assert.deepEqual(await queueIds(),[id('p01')]);
    await $('ndReviewFilter').selectOption('bookmarked');assert.deepEqual(await queueIds(),[id('p01')]);
    const session=await getDownload('ndExportReview');
    assert.ok(session.events.every(e=>e.at && e.reviewer));
    const merged=await getDownload('ndExportEvidence');assert.equal(merged.analysis.records.length,12);
    assert.equal(merged.source_import.records.length,12);
    assert.deepEqual(merged.review_view.weights,{ambiguity:0,attribution:0,coverage:1});
    assert.deepEqual(merged.review.events,session.events);assert.deepEqual(merged.analysis.groups,run.groups);
    checks.push('Accept/reject/correct, target and speaker-role edits, post assignment, deferred status, bookmark, inert notes and full-run export across filters.');

    await page.reload();await click('ndReviewTab');await choose(id('p01'));
    assert.equal(await $('ndNote').inputValue(),hostile);
    await page.evaluate(()=>localStorage.clear());await page.reload();await click('ndReviewTab');
    await choose(id('p02'));await $('ndNote').fill('A separate review');await button(detail,'Save post review').click();
    await restore(session);assert.match(await text('ndMessage'),/Restored compatible/);
    await restore(session);assert.match(await text('ndMessage'),/0 new events/);
    await choose(id('p01'));assert.equal(await $('ndNote').inputValue(),hostile);
    await choose(id('p02'));assert.equal(await $('ndNote').inputValue(),'A separate review');
    const before=await getDownload('ndExportReview');
    for (const key of ['dataset_fingerprint','run_id','analysis_schema','format']) {
      await restore({...session,[key]:'different'});assert.match(await text('ndMessage'),/Restore failed/);
    }
    const forged = JSON.parse(JSON.stringify(session));forged.events[0].id='other-event';
    await restore(forged);assert.match(await text('ndMessage'),/Divergent edits/);
    await restore({...session,events:[{...session.events[0],owner:'missing'}]});
    assert.match(await text('ndMessage'),/Invalid/);assert.deepEqual(await getDownload('ndExportReview'),before);
    assert.equal(await page.evaluate(()=>window.narrativeExecuted),undefined);
    checks.push('Reload persistence, portable disjoint merge, idempotent retry, schema/run/dataset/format/subject checks and atomic conflict refusal.');
    const legacyButtons = $('reviewQueue').locator('button[data-group]');
    const first = await legacyButtons.nth(0).getAttribute('data-group');
    const second = await legacyButtons.nth(1).getAttribute('data-group');
    await legacyButtons.nth(0).click(); await $('reviewNote').fill('Original first note');
    await legacyButtons.nth(1).click(); await $('reviewNote').fill('Independent second note');
    const legacy = await getDownload('exportReview');
    const incoming = {...legacy,items:[{...legacy.items.find(i=>i.group_id===first),note:'Incoming first note'}]};
    async function restoreLegacy(value) {
      await $('restoreReview').setInputFiles({name:'legacy.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(value))});
      await page.waitForFunction(()=>!document.getElementById('restoreReview').value);
    }
    let dialogCount = 0;
    page.once('dialog',async dialog=>{dialogCount++;assert.equal(dialog.type(),'confirm');await dialog.dismiss();});
    await restoreLegacy(incoming);assert.equal(dialogCount,1);assert.match(await text('reviewMessage'),/cancelled/);
    assert.deepEqual((await getDownload('exportReview')).items,legacy.items);
    page.once('dialog',async dialog=>{dialogCount++;await dialog.accept();});
    await restoreLegacy(incoming);assert.equal(dialogCount,2);
    const combined = await getDownload('exportReview');
    assert.equal(combined.items.find(i=>i.group_id===first).note,'Incoming first note');
    assert.equal(combined.items.find(i=>i.group_id===second).note,'Independent second note');
    await restoreLegacy({...legacy,dataset_fingerprint:'other'});assert.match(await text('reviewMessage'),/different dataset/);
    assert.deepEqual((await getDownload('ndExportReview')).events,before.events);
    checks.push('Legacy schema-v1 export and restore: a declined conflict preserves all entries, an accepted conflict preserves unrelated notes, and narrative history stays separate.');
    for (const width of [1380,390]) {
      await page.setViewportSize({width,height:930});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'layout overflow at '+width);
      await click('ndCompareTab');assert.ok(await $('ndLeftEvidence').isVisible());
      if(process.env.OBSERVATORY_SCREENSHOTS) {
        fs.mkdirSync(process.env.OBSERVATORY_SCREENSHOTS,{recursive:true});
        await scope.scrollIntoViewIfNeeded();
        await page.screenshot({path:path.join(process.env.OBSERVATORY_SCREENSHOTS,'desk-'+width+'.png')});
      }
    }
    checks.push('Desktop and mobile Chromium layout and responsive comparison controls.');

    // Import additional source bytes through the production CLI to cover states absent from the teaching fixture.
    const english='🌿 A\r\ncombining e\u0301 and '+hostile;
    const rows=[{post_id:'manual',text:english,language:'en',post_type:'reply'},
      {post_id:'es',text:'El proyecto',language:'es',timestamp:'2026-06-01T00:00:00Z'},
      ...Array.from({length:18},(_,i)=>({post_id:'extra'+i,text:'Local post '+i,language:'en',timestamp:'2026-06-02T00:00:00Z'}))];
    const input=path.join(temp,'posts.jsonl'), report=path.join(temp,'extra.html');
    fs.writeFileSync(input,rows.map(r=>JSON.stringify({account_id:'observer',...r})).join('\n')+'\n');
    execFileSync(process.env.PYTHON||'python3',['-m','influence_observatory','--input',input,'--namespace','test',
      '--methods','normalized','--out',report],{cwd:root,stdio:'pipe'});
    await page.goto(pathToFileURL(report).href);await click('ndReviewTab');assert.match(await text('ndQueueCount'),/page 1 of 2/);
    await click('ndNext');assert.match(await text('ndQueueCount'),/page 2 of 2/);
    await ensureOpen($('ndFilters'));await $('ndFilterAnalysis').selectOption('unsupported_language');
    assert.match(await text('ndPostDetail'),/explicit English/);
    await click('ndClear');await $('ndFilterSearch').fill('test:manual');
    await $('ndOrder').selectOption('chronological');assert.match(await text('ndQueueList'),/No posts/);
    await $('ndOrder').selectOption('priority');assert.match(await text('ndPostDetail'),/Missing timestamp/);
    assert.equal(await detail.locator('img').count(),0);
    const manual=detail.locator('details').filter({has:page.locator('summary',{hasText:'Add an evidence-grounded'})}).first();
    await ensureOpen(manual);
    await manual.getByLabel('Target',{exact:true}).fill('Policy');await manual.getByLabel('Speaker',{exact:true}).fill('A');
    await manual.getByLabel('Reviewer label').selectOption('unclear');
    await manual.getByLabel('Select the supporting passage').evaluate(e=>e.setSelectionRange(0,e.value.indexOf(' and')));
    await button(manual,'Save reviewer annotation').click();assert.match(await text('ndPostDetail'),/Reviewer stance · unclear/);
    const manualFile=await getDownload('ndExportReview'), event=manualFile.events.find(e=>e.kind==='manual');
    assert.equal(event.value.evidence.text,'🌿 A\r\ncombining e\u0301');
    assert.equal(event.value.evidence.end,[...event.value.evidence.text].length);
    assert.equal(await page.evaluate(()=>window.narrativeExecuted),undefined);
    checks.push('Production import, pagination, unsupported language, missing-date exclusion and manual Unicode/CRLF evidence with hostile source text.');
    const invalid=path.join(temp,'invalid.html');
    fs.writeFileSync(invalid,fs.readFileSync(demo,'utf8').replace(/(<script id="observatory-data" type="application\/json">)([\s\S]+?)(<\/script>)/,(_,open,raw,close)=>{
      const payload=JSON.parse(raw);payload.narrative.records[0].stances[0].evidence.end+=5;
      return open+JSON.stringify(payload).replaceAll('<','\\u003c')+close;
    }));
    await page.goto(pathToFileURL(invalid).href);
    assert.ok(!(await $('ndContent').isVisible()));assert.match(await text('ndMessage'),/Invalid annotation identifier or evidence span/);
    assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
    checks.push('Malformed prediction spans surface an explicit error; zero JavaScript exceptions or automatic HTTP requests.');
    const result={status:'passed',engine:'Chromium '+version+' via Playwright',checks,javascript_errors:errors,automatic_http_requests:requests};
    if(process.argv[3]) fs.writeFileSync(process.argv[3],JSON.stringify(result,null,2)+'\n');
    console.log(JSON.stringify(result,null,2));
  } finally {await browser.close();fs.rmSync(temp,{recursive:true,force:true});}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
