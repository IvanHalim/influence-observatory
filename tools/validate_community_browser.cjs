/* Check the shipped offline report against the independent Node replay artifact. */
'use strict';
const {chromium}=require('playwright-core');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const root=path.resolve(__dirname,'..');
const url=pathToFileURL(path.resolve(process.argv[2]||path.join(root,'reports/Community_Observatory.html'))).href;
const expected=JSON.parse(fs.readFileSync(path.join(root,'benchmarks/harbour_study.json'),'utf8'));

async function main(){
  const browser=await chromium.launch({headless:true,executablePath:process.env.OBSERVATORY_CHROME||undefined});
  const errors=[],requests=[];
  async function open(width) {
    const page=await browser.newPage({viewport:{width,height:890},offline:true,acceptDownloads:true});
    page.setDefaultTimeout(5000);
    page.on('pageerror',e=>errors.push(e.message));
    page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url());});
    await page.goto(url);
    return page;
  }
  const button=(scope,name)=>scope.getByRole('button',{name,exact:true});
  const id=(p,k)=>p.locator('#cm'+k);
  const view=p=>id(p,'Main');
  async function download(p) {
    const wait=p.waitForEvent('download');
    await id(p,'Save').click();
    const item=await wait;
    return JSON.parse(fs.readFileSync(await item.path(),'utf8'));
  }
  async function restore(p,s,match){
    await id(p,'File').setInputFiles({name:'reviews.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(s))});
    await p.waitForFunction(pattern=>new RegExp(pattern).test(document.getElementById('cmMessage').innerText),match);
  }
  async function widthOK(p) {
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth), 'Page extends beyond viewport');
  }
  try {
    const p=await open(1330),m=view(p);
    assert.match(await id(p,'Scope').innerText(),/87 eligible \/ 88 retained/);
    const first=await download(p);
    for (const key of ['analysis','capabilities','reference']) assert.deepEqual(first[key],expected[key]);
    assert.equal(await m.locator('svg path').count(),expected.analysis.lineage.length);
    assert.equal(await m.locator('[data-group]').count(),12);
    assert.match(await m.innerText(),/SPLIT/i);
    await m.getByText('Supported edges and matched passages',{exact:false}).click();
    await m.locator('summary',{hasText:'distinct matches'}).first().click();
    assert.match(await m.innerText(),/town:note-001/);
    await id(p,'Jump').selectOption('1');
    assert.match(await m.innerText(),/merge/i);
    await button(m,'town / A').first().click();
    assert.match(await p.locator('#acAccountTitle').innerText(),/town \/ A/);
    await id(p,'Jump').selectOption('3');
    assert.match(await m.innerText(),/Simulated feed outage/);
    await id(p,'Settings').click();
    const form=id(p,'Form');
    await form.locator('[name=end]').fill('2031-01-01');
    await button(form,'Apply study').click();
    assert.match(await id(p,'Message').innerText(),/Snapshot limit/);
    await form.locator('[name=end]').fill('2026-05-14');
    await form.locator('[name=method]').selectOption('url');
    await form.locator('[name=platform]').selectOption('town');
    await button(form,'Apply study').click();
    assert.equal(await id(p,'Jump').locator('option').count(),2);
    await id(p,'Reference').click();
    assert.match(await m.innerText(),/different filters/);
    assert.ok((await m.innerText()).includes(expected.reference.contextual.mean.toFixed(2)));
    await id(p,'Settings').click(); await id(p,'Reset').click();
    await id(p,'Claims').focus(); await p.keyboard.press('Enter');
    assert.match(await m.innerText(),/4 of 87 posts/);
    assert.match(await id(p,'Pair').innerText(),/I oppose the park closure/);
    assert.match(await m.innerText(),/reported · Resident A/);
    await id(p,'Filter').selectOption(expected.analysis.snapshots[1].groups[2].id);
    assert.match(await m.innerText(),/1 occurrence/);
    await m.locator('summary',{hasText:'Source'}).first().click();
    assert.match(await m.innerText(),/Recorded reply/);
    await id(p,'Filter').selectOption('');
    await id(p,'Basis').selectOption('predicted');
    assert.equal(await id(p,'Claim').isDisabled(),true);
    await id(p,'Basis').selectOption('reviewed');
    await m.locator('summary',{hasText:'Edit or remove'}).first().click();
    await button(m,'Remove link').first().click();
    assert.equal((await download(p)).analysis.claims[0].posts,3);
    await id(p,'Claim').selectOption('');
    await m.locator('summary',{hasText:'Link a proposition'}).first().click();
    const input=m.locator('input:visible').first();
    await input.fill('Close the park');await button(m,'Confirm link').first().click();
    assert.match(await m.innerText(),/4 of 87 posts/);
    const relinked=await download(p);
    await button(m,'Review passage').first().click();
    const detail=p.locator('#ndPostDetail');
    assert.match(await detail.innerText(),/town:park-1/);
    await p.locator('#ndNote').fill('<script>throw Error("escaped")</script>');
    await button(detail,'Save post review').click();
    assert.equal((await download(p)).analysis.run_id,relinked.analysis.run_id);
    const stance=detail.locator('details').filter({has:p.locator('summary',{hasText:'Review stance'})}).first();
    await stance.locator('summary').first().click();
    await stance.getByLabel('Corrected stance').selectOption('mixed_conditional');
    await button(stance,'Save correction').click();
    const corrected=await download(p);
    assert.equal(corrected.analysis.stale_links,1);
    assert.equal(corrected.analysis.graph_id,first.analysis.graph_id);
    assert.notEqual(corrected.analysis.run_id,relinked.analysis.run_id);
    assert.equal(corrected.analysis.claims[0].posts,3);
    const mobile=await open(390);
    await widthOK(mobile);
    await restore(mobile,corrected,'Restored compatible');
    await widthOK(mobile);
    assert.deepEqual((await download(mobile)).analysis,corrected.analysis);
    await restore(mobile,{...first,links:{...first.links,dataset_fingerprint:'foreign'}},'Restore failed');
    assert.deepEqual((await download(mobile)).analysis,corrected.analysis);
    await id(mobile,'Reference').click();await widthOK(mobile);
    assert.deepEqual(requests,[]);assert.deepEqual(errors,[]);
    console.log('Community browser passed · saved output, keyboard, settings, gaps, source, attribution, correction, restore, 390/1330px, zero HTTP requests.');
  } finally {await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
