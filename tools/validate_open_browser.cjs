/* npm ci && node tools/validate_open_browser.cjs [case.html [checks.json [example-review.json]]] */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright-core');

const reviewer = 'Automated walkthrough (example only)';
const json = value => JSON.stringify(value, null, 2) + '\n';
const root = path.resolve(__dirname,'..');
function build(folder, name, quotedSpeaker) {
  const rows = [
    {post_id:'a',account_id:'A',text:'I support the market levy.'},
    {post_id:'b',account_id:'A',text:'I oppose the market levy.'},
    {post_id:'c',account_id:'B',text:'I support the market levy.'},
    {post_id:'quote',account_id:'C',text:'I oppose the bus lane.',post_type:'quote',
      quoted_text:'🌿 I support the Cafe\u0301 grants.',quoted_speaker:quotedSpeaker},
    {post_id:'unknown',account_id:'D',text:'I support it.'},
    {post_id:'other',account_id:'E',language:'es',text:'<img src=x onerror="window.executed=1">'},
    {post_id:'large',account_id:'F',text:'A post with too many positions.',quoted_text:'I support the market levy. '.repeat(66)}
  ];
  const input = path.join(folder,'posts.jsonl'), out = path.join(folder,name+'.html');
  fs.writeFileSync(input,rows.map((r,i)=>JSON.stringify({language:'en',post_type:'original',
    timestamp:'2026-05-04T12:00:0'+i+'Z',...r})).join('\n')+'\n');
  execFileSync(process.env.PYTHON || 'python3', ['-m','influence_observatory','--input',input,
    '--narrative-profile','open-en','--accounts','--namespace','demo','--methods','normalized','--out',out],
    {cwd:root,stdio:'pipe'});
  return out;
}

async function main() {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(),'open-narrative-'));
  const checks = [], requests = [], errors = [];
  let browser;
  try {
    const demo = build(folder,'demo','Kira');
    const changed = build(folder,'changed','Ana');
    browser = await chromium.launch({headless:true,executablePath:process.env.OBSERVATORY_CHROME});
    const context = await browser.newContext({acceptDownloads:true,offline:true,viewport:{width:1300,height:900}});
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    page.on('pageerror',e => errors.push(e.message));
    page.on('request',r => {if (/^https?:/.test(r.url())) requests.push(r.url());});
    const $ = id => page.locator('#'+id);
    const text = id => $(id).innerText();
    const press = locator => locator.press('Enter');
    const button = (target,name) => target.getByRole('button',{name,exact:true});
    const targetRows = $('ndTargetList').locator('button');
    const postDetail = $('ndPostDetail');
    const checkLayout = async () => {
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),'Viewport overflow');
      assert.ok(await $('narrativeDesk').evaluate(d => d.scrollWidth <= d.clientWidth),'Desk overflow');
    };
    const capture = async (id, name) => {
      const dir = process.env.OBSERVATORY_SCREENSHOTS;
      if (!dir) return;
      fs.mkdirSync(dir,{recursive:true});
      await $(id).screenshot({path:path.join(dir,'open-'+name+'.png')});
    };
    const visit = async file => {
      await page.goto(pathToFileURL(path.resolve(file)).href);
      assert.ok(await $('ndContent').isVisible(),await text('ndMessage'));
      assert.match(await text('ndCoverage'),/open-en.*experimental/);
      assert.match(await text('ndCoverage'),/civic-patterns.*baseline/);
      return page.evaluate(() => JSON.parse(document.getElementById('observatory-data').textContent).narrative);
    };
    const download = async id => {
      const pending = page.waitForEvent('download');
      await press($(id));
      const file = await pending;
      return JSON.parse(fs.readFileSync(await file.path(),'utf8'));
    };
    const restore = async value => {
      await $('ndRestore').setInputFiles({name:'portable.json',mimeType:'application/json',buffer:Buffer.from(json(value))});
      await page.waitForFunction(() => !document.getElementById('ndRestore').value);
      return text('ndMessage');
    };
    const freshRestore = async review => {
      await page.evaluate(() => localStorage.clear());
      await page.reload();
      assert.deepEqual((await download('ndExportReview')).events,[]);
      assert.match(await restore(review),/Restored compatible/);
      assert.match(await restore(review),/0 new events/);
      assert.deepEqual(await download('ndExportReview'),review);
    };
    const annotate = async (item,kind,value) => {
      const block = postDetail.locator('[data-annotation-id="'+item.id+'"]');
      const editor = block.locator('details').filter({has:page.getByText('Review '+kind,{exact:true})});
      await $('ndReviewer').fill(reviewer);
      await press(editor.locator('summary'));
      const control = editor.getByLabel('Corrected '+kind);
      if (kind === 'stance') await control.selectOption(value);
      else await control.fill(value);
      await press(button(editor,'Save correction'));
      assert.ok((await block.innerText()).includes('Reviewed '+kind+' · correct → '+value));
      assert.ok(await block.locator('summary:focus').count(),'Keyboard focus should follow the saved decision');
    };

    const run = await visit(demo);
    const market = run.target_groups.find(g => g.target==='market levy');
    assert.equal(market.post_ids.length,3);
    assert.match(await text('ndCoverage'),/unsupported language 1/);
    assert.match(await text('ndCoverage'),/resource limit 1/);
    await checkLayout();
    await page.setViewportSize({width:390,height:844});
    await $('ndTarget').selectOption(run.target_groups.find(g => g.target==='bus lane').id);
    await $('ndTarget').focus();
    await page.keyboard.press('m');
    assert.equal(await $('ndTarget').inputValue(),market.id);
    assert.equal(await targetRows.count(),3);
    assert.match(await text('ndTargetList'),/opposition/);
    assert.match(await text('ndTargetList'),/support/);
    assert.ok(!run.groups.some(g => g.post_ids.includes('demo:a') && g.post_ids.includes('demo:b')));
    await checkLayout();
    await capture('narrativeDesk','small');
    await press($('ndFilters').locator('summary'));
    await $('ndFilterTarget').selectOption('market levy');
    await $('ndFilterStance').selectOption('opposition');
    assert.equal(await targetRows.count(),1);
    assert.match(await text('ndTargetList'),/demo:b/);
    await $('ndFilterAnalysis').selectOption('unsupported_language');
    assert.match(await text('ndTargetList'),/No matching target/);
    await press($('ndClear'));
    await press($('ndFilters').locator('summary'));
    await press($('ndCompareTab'));
    await $('ndLeft').selectOption('demo:a');
    await $('ndRight').selectOption('demo:b');
    assert.match(await text('ndLeftEvidence'),/Stance · support/);
    assert.match(await text('ndRightEvidence'),/Stance · opposition/);
    await checkLayout();
    await press($('ndOverviewTab'));
    await $('ndTarget').focus();
    await page.keyboard.press('Tab');
    assert.ok(await targetRows.first().evaluate(el => document.activeElement === el));
    await page.keyboard.press('Enter');
    assert.ok(await postDetail.evaluate(el => document.activeElement === el));
    assert.match(await text('ndPostDetail'),/civic-patterns.*baseline/);
    assert.match(await text('ndPostDetail'),/abstained/);
    await checkLayout();
    checks.push('Full-run coverage, filtered target groups and per-post baseline. Desktop layout at 1300 CSS pixels and keyboard navigation at 390 pixels.');

    const queuePost = id => $('ndQueueList').locator('[data-post-id="demo:'+id+'"]');
    await press(queuePost('quote'));
    assert.match(await text('ndPostDetail'),/Speaker · Kira \(attributed\)/);
    const quoted = run.records.find(r=>r.source_post_id==='quote').stances.find(s=>s.speaker==='Kira');
    assert.equal(quoted.target,'café grants');
    const highlight = postDetail.locator('[data-annotation-id="'+quoted.id+'"] mark');
    assert.equal(await highlight.textContent(),'Cafe\u0301 grants');
    assert.equal(quoted.target_evidence.start,[...'🌿 I support the '].length);
    assert.ok((await text('ndPostDetail')).includes('quoted_text ['+quoted.target_evidence.start+', '));
    await press(queuePost('large'));
    assert.match(await text('ndPostDetail'),/resource limit/);
    await press(queuePost('other'));
    assert.equal(await postDetail.locator('img').count(),0);
    await press(queuePost('b'));
    const original = run.records.find(r=>r.source_post_id==='b').stances[0];
    await annotate(original,'stance','unclear');
    await checkLayout();
    const review = await download('ndExportReview'), evidence = await download('ndExportEvidence');
    assert.equal(review.events[0].reviewer,reviewer);
    assert.equal(review.events[0].item,original.id);
    assert.deepEqual(evidence.review,review);
    assert.deepEqual(evidence.analysis,run);
    assert.equal(evidence.narrative_baseline.records.length,run.records.length);
    assert.equal(evidence.narrative_baseline.backend.name,'civic-patterns');
    await freshRestore(review);
    assert.match(await restore({...review,analysis_schema:'narrative/1'}),/Reassessment required/);
    assert.match(await restore({...review,events:[{...review.events[0],item:'stale-id'}]}),/Reassessment required/);
    assert.deepEqual(await download('ndExportReview'),review);
    checks.push('Exact quoted field, emoji and combining character offsets. Inert source text. Reviewed stance, original predictions, baseline, portable reload and stale annotation rejection.');

    await press($('acDirectory').locator('button').filter({hasText:'demo / A'}));
    await press(button($('acTabs'),'Summary and positions'));
    assert.match(await text('acMain'),/market levy.*opposition/s);
    await press(button($('acTabs'),'Experimental comparisons'));
    assert.match(await text('acPairDetail'),/market levy/);
    assert.match(await text('acPairDetail'),/Insufficient context/);
    await $('acBasis').selectOption('reviewed');
    await press(button($('acTabs'),'Summary and positions'));
    assert.match(await text('acMain'),/market levy.*unclear/s);
    await $('threshold').fill('1');
    await press($('pairs').locator('button').first());
    assert.match(await text('evidence'),/I support the market levy/);
    await checkLayout();
    checks.push('Account timeline and experimental pair evidence, original versus reviewed stance. Influence pair from matching text.');

    await visit(changed);
    assert.match(await restore(review),/Reassessment required/);
    assert.deepEqual((await download('ndExportReview')).events,[]);
    const malformed = path.join(folder,'bad.html');
    fs.writeFileSync(malformed,fs.readFileSync(demo,'utf8').replace(
      /(<script id="observatory-data" type="application\/json">)([\s\S]+?)(<\/script>)/,(_,open,raw,close)=>{
        const payload = JSON.parse(raw);
        payload.narrative.records.find(r=>r.stances.length).stances[0].target_evidence.end++;
        return open+JSON.stringify(payload).replaceAll('<','\\u003c')+close;
      }));
    await page.goto(pathToFileURL(malformed).href);
    assert.match(await text('ndMessage'),/Invalid target span/);
    assert.ok(!(await $('ndContent').isVisible()));
    checks.push('Changing quoted speaker invalidates restoration. Malformed source offsets stop the narrative desk.');

    // Deliberately scope a generic clause number to the bill named by its source.
    // This is a demonstration of a reviewer edit, never an independent label.
    let walkthrough;
    if (process.argv[2]) {
      await page.setViewportSize({width:1300,height:900});
      const example = await visit(process.argv[2]);
      const previous = JSON.parse(fs.readFileSync(path.join(root,'data/open_case/example_review_065.json'),'utf8'));
      assert.match(await restore(previous),/Reassessment required/);
      assert.deepEqual((await download('ndExportReview')).events,[]);
      checks.push('The previous grammar review cannot be applied to the revised Commons run.');
      const group = example.target_groups.find(g=>g.target==='new clause 29');
      assert.equal(group.post_ids.length,2);
      await press($('ndCompareTab'));
      await $('ndCompareTopic').selectOption(group.id);
      const readings = await text('ndCompare');
      for (const term of ['Lewis Cocking','Ben Spencer','no explicit author stance','Stance · support'])
        assert.ok(readings.includes(term),term);
      assert.deepEqual(example.groups,[]);
      await press($('ndOverviewTab'));
      checks.push('Two Railways Bill passages share a target. A description and an endorsement stay separate.');
      const id = 'hansard:12D5E956-1D21-450B-8DA1-9F7E32804365.6';
      const row = example.records.find(r=>r.post_id===id);
      const stance = row.stances.find(s=>s.target==='new clause 1' && s.label==='opposition');
      const correction = 'Sustainable Aviation Fuel Bill · new clause 1';
      await $('ndTarget').selectOption(stance.target_id);
      assert.match(await text('ndTargetList'),/Tom Collins/);
      await capture('narrativeDesk','case');
      const openExample = () => press(targetRows.filter({hasText:id}));
      await openExample();
      assert.ok((await text('ndPostDetail')).includes(stance.evidence.text));
      assert.match(await text('ndPostDetail'),/civic-patterns.*baseline/);
      await checkLayout();
      await capture('ndPostDetail','review');
      await annotate(stance,'target',correction);
      const exported = await download('ndExportReview');
      assert.equal(exported.events[0].item,stance.id);
      assert.equal(exported.events[0].reviewer,reviewer);
      assert.equal(exported.events[0].value,correction);
      await freshRestore(exported);
      await $('ndTarget').selectOption(stance.target_id);
      await openExample();
      assert.ok((await text('ndPostDetail')).includes(correction));
      await press($('acDirectory').locator('button').filter({hasText:'hansard / 5087'}));
      await press(button($('acTabs'),'Summary and positions'));
      assert.ok(!(await text('acMain')).includes(correction));
      await $('acBasis').selectOption('reviewed');
      assert.ok((await text('acMain')).includes(correction));
      if (process.argv[4]) {
        fs.writeFileSync(process.argv[4],json(exported));
      } else {
        const packaged = JSON.parse(fs.readFileSync(path.join(root,'data/open_case/example_review_066.json'),'utf8'));
        await freshRestore(packaged);
        assert.equal(packaged.events[0].item,stance.id);
        assert.equal(packaged.events[0].value,correction);
      }
      walkthrough = {run_id:example.run_id,post_id:id,original_target:stance.target,corrected_target:correction,reviewer};
      checks.push('Hansard source, side-by-side comparison, target correction, portable export and reload into a fresh history. Corrected target visible with reviewer decisions applied in the account timeline.');
    }
    assert.deepEqual(requests,[]);
    assert.deepEqual(errors,[]);
    const result = {status:'passed',engine:'Chromium '+browser.version()+' via Playwright',checks,walkthrough,automatic_http_requests:requests,javascript_errors:errors};
    if (process.argv[3]) fs.writeFileSync(process.argv[3],json(result));
    console.log(json(result));
  } finally {
    await browser?.close();
    fs.rmSync(folder,{force:true,recursive:true});
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
