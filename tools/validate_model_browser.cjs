/* Offline Chromium checks on the recorded model report. No inference or server. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

const demo = path.resolve(process.argv[2] || path.join(__dirname, '..', 'reports/Model_Narrative_Observatory.html'));
const html = fs.readFileSync(demo,'utf8');
const tag = /(<script id="observatory-data" type="application\/json">)([\s\S]+?)(<\/script>)/;
const payload = JSON.parse(html.match(tag)[2]);
const run = payload.narrative;

async function main() {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(),'model-review-'));
  const checks = [], requests = [], errors = [];
  let browser;
  try {
    browser = await chromium.launch({headless:true,executablePath:process.env.OBSERVATORY_CHROME});
    const context = await browser.newContext({offline:true,acceptDownloads:true,viewport:{width:1280,height:900}});
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    page.on('pageerror',e=>errors.push(e.message));
    page.on('request',r=>{if (/^https?:/.test(r.url())) requests.push(r.url());});
    const $ = id => page.locator('#'+id);
    const read = id => $(id).innerText();
    const enter = locator => locator.press('Enter');
    const download = async id => {
      const pending = page.waitForEvent('download');
      await enter($(id));
      return JSON.parse(fs.readFileSync(await (await pending).path(),'utf8'));
    };
    const restore = async history => {
      await $('ndRestore').setInputFiles({name:'review.json',mimeType:'application/json',
        buffer:Buffer.from(JSON.stringify(history))});
      await page.waitForFunction(()=>!document.getElementById('ndRestore').value);
      return read('ndMessage');
    };
    const layout = async () => {
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= window.innerWidth));
      assert.ok(await $('narrativeDesk').evaluate(d=>d.scrollWidth <= d.clientWidth));
    };

    await page.goto(pathToFileURL(demo).href);
    assert.equal(run.backend.name,'open-model');
    assert.equal(run.inference.mode,'replay');
    assert.equal(payload.narrative_baseline.backend.name,'open-en');
    assert.ok(await $('ndContent').isVisible(),await read('ndMessage'));
    const coverage = await read('ndCoverage');
    for (const term of ['open-model · experimental','open-en · baseline','Recorded replay',run.backend.model])
      assert.ok(coverage.includes(term),term);
    const provenance = JSON.parse(await $('ndProvenance').textContent());
    assert.deepEqual(provenance.backend,run.backend);
    assert.deepEqual(provenance.inference,run.inference);
    await layout();

    // Select a real saved occurrence by its properties, independent of post order.
    const evaluative = s => s.basis==='evaluative' && s.speaker_role==='author' && s.target_evidence &&
      ['support','opposition'].includes(s.label);
    const row = run.records.find(r=>r.timestamp && r.account_id && r.stances.some(evaluative));
    assert.ok(row,'A dated evaluative author position is needed in the recorded example');
    const stance = row.stances.find(evaluative);
    const account = payload.accounts.records.find(r=>r.post_id===row.post_id);
    const choose = async () => {
      await $('ndTarget').selectOption(stance.target_id);
      await enter($('ndTargetList').locator('button').filter({hasText:row.post_id}));
      assert.ok(await $('ndPostDetail').evaluate(d=>document.activeElement===d));
    };
    await page.setViewportSize({width:390,height:844});
    await choose();
    const block = $('ndPostDetail').locator('[data-annotation-id="'+stance.id+'"]');
    assert.match(await read('ndPostDetail'),/open-en · baseline/);
    assert.match(await block.innerText(),/Evidence basis · evaluative/);
    assert.equal(await block.locator('mark').textContent(),stance.target_evidence.text);
    assert.equal(await block.locator('blockquote').textContent(),stance.evidence.text);
    await layout();
    checks.push('Recorded model and grammar on one post, provenance, evidence basis and exact wording at desktop and mobile widths.');

    const editor = block.locator('details').filter({has:page.getByText('Review stance',{exact:true})});
    await $('ndReviewer').fill('Automated test');
    await enter(editor.locator('summary'));
    await editor.getByLabel('Corrected stance').selectOption('unclear');
    await enter(editor.getByRole('button',{name:'Save correction'}));
    assert.match(await block.innerText(),/Reviewed stance · correct → unclear/);
    const review = await download('ndExportReview');
    assert.equal(review.events[0].item,stance.id);
    const exported = await download('ndExportEvidence');
    assert.deepEqual(exported.analysis,run);
    assert.deepEqual(exported.narrative_baseline,payload.narrative_baseline);
    assert.deepEqual(exported.review,review);
    await page.evaluate(()=>localStorage.clear());
    await page.reload();
    assert.deepEqual((await download('ndExportReview')).events,[]);
    assert.match(await restore(review),/Restored compatible/);
    assert.match(await restore({...review,run_id:payload.narrative_baseline.run_id}),/Reassessment required/);
    assert.deepEqual(await download('ndExportReview'),review);
    await choose();
    assert.match(await block.innerText(),/Reviewed stance · correct → unclear/);
    await enter($('acDirectory').locator('button').filter({hasText:account.platform_namespace+' / '+account.source_account_id}));
    await enter($('acTabs').getByRole('button',{name:'Summary and positions'}));
    const line = $('acMain').getByRole('row').filter({hasText:row.post_id}).filter({hasText:stance.target});
    assert.ok((await line.allTextContents()).some(v=>v.includes(stance.label+' · evaluative')));
    await $('acBasis').selectOption('reviewed');
    assert.ok((await line.allTextContents()).some(v=>v.includes('unclear · reviewer')));
    checks.push('Keyboard correction, export with both original passes, restoration, stale run refusal and reviewed account timeline.');

    // Corrupt only disposable test copies, never the recorded model report.
    const fixture = async (name, edit) => {
      const data = structuredClone(payload);
      edit(data);
      const file = path.join(tmp,name+'.html');
      fs.writeFileSync(file,html.replace(tag,(_,start,raw,end)=>
        start+JSON.stringify(data).replaceAll('<','\\u003c')+end));
      await page.goto(pathToFileURL(file).href);
    };
    const hostile = '<img src=x onerror="window.injected=1">';
    await fixture('inert',data=>{
      data.narrative.backend.model=hostile;
      data.narrative.inference.mode='test_double';
      data.narrative.scope.status_counts={invalid_output:1,timeout:2,missing_dependency:3,abstained:4};
    });
    const summary = await read('ndCoverage');
    for (const term of [hostile,'Test double','invalid output 1','timeout 2','missing dependency 3','abstained 4'])
      assert.ok(summary.includes(term),term);
    assert.equal(await $('ndCoverage').locator('img').count(),0);
    await fixture('invalid',data=>{
      data.narrative.records.find(r=>r.post_id===row.post_id).stances.find(evaluative).target_evidence.end++;
    });
    assert.match(await read('ndMessage'),/Invalid target span/);
    assert.ok(!(await $('ndContent').isVisible()));
    checks.push('Test copies distinguish abstentions and runtime errors, keep hostile metadata inert and reject a corrupt model span.');
    assert.deepEqual(requests,[]);
    assert.deepEqual(errors,[]);
    const result = {status:'passed',engine:'Chromium '+browser.version()+' via Playwright',run_id:run.run_id,
      checks,automatic_http_requests:requests,javascript_errors:errors};
    if (process.argv[3]) fs.writeFileSync(process.argv[3],JSON.stringify(result,null,2)+'\n');
    console.log(JSON.stringify(result,null,2));
  } finally {
    await browser?.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
