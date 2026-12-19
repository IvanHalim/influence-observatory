/* Exercise the offline account report. npm ci; set OBSERVATORY_CHROME for installed Chromium. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const os=require('node:os'),{execFileSync}=require('node:child_process');
const {pathToFileURL}=require('node:url');
const {chromium}=require('playwright-core');

async function main() {
  const root=path.resolve(__dirname,'..'),file=path.resolve(process.argv[2]||path.join(root,'reports/Account_Observatory.html'));
  const options={headless:true}; if(process.env.OBSERVATORY_CHROME) options.executablePath=process.env.OBSERVATORY_CHROME;
  const browser=await chromium.launch(options),checks=[],errors=[],requests=[];
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),'account-review-browser-'));
  try {
    const context=await browser.newContext({viewport:{width:1380,height:1000},acceptDownloads:true});
    const page=await context.newPage(); page.setDefaultTimeout(5000);
    page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{/^https?:/.test(r.url())&&requests.push(r.url());});
    const $=id=>page.locator('#'+id),text=id=>$(id).innerText(),click=id=>$(id).click();
    const tab=name=>page.locator('#acTabs button[data-tab="'+name+'"]').click();
    async function selectAccount(id,ns='civic') {
      // Search by raw account identifier. Match the namespace exactly when selecting.
      await $('acSearch').fill(id);
      const target=page.locator('#acDirectory button').filter({hasText:ns+' / '+id}).first();
      const match=await page.locator('#acDirectory button').evaluateAll((bs,key)=>bs.findIndex(b=>b.dataset.key===key),JSON.stringify([ns,id]));
      if(match>=0) await page.locator('#acDirectory button').nth(match).click();else await target.click();
      assert.equal(await text('acAccountTitle'),ns+' / '+id);
    }
    async function period(start,end,asOf='') {
      await $('acFrom').fill(start);await $('acThrough').fill(end);await $('acCutoff').fill(asOf);await click('acApply');
      assert.ok(!(await $('acMessage').getAttribute('data-error')==='true'),await text('acMessage'));
    }
    let lastExport=0;
    async function getDownload(id) {
      // Chromium throttles bursts of automatic downloads even when driven by real button clicks.
      const pause=150-(Date.now()-lastExport);
      if(pause>0)await new Promise(resolve=>setTimeout(resolve,pause));
      lastExport=Date.now();
      const wait=page.waitForEvent('download');await click(id);const item=await wait;
      return JSON.parse(fs.readFileSync(await item.path(),'utf8'));
    }
    async function restore(value) {
      await $('acRestore').setInputFiles({name:'review.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(value))});
      await page.waitForFunction(()=>!document.getElementById('acRestore').value);
    }
    await page.goto(pathToFileURL(file).href);
    assert.ok(await $('acWorkspace').isVisible(),await text('acMessage'));
    await $('signal').selectOption('jaccard');
    await $('threshold').fill('1');
    assert.equal(await text('pairCount'),'24');
    await $('includeMaximum').uncheck();
    assert.equal(await text('pairCount'),'8');
    const scores=await page.evaluate(()=>currentEdges.flatMap(e=>e.evidence.map(postPair=>postPair.similarity)));
    assert.ok(scores.length && scores.every(score=>score>=70 && score<100));
    await click('reset');
    assert.equal(await $('includeMaximum').isChecked(),true);
    checks.push('Civic post explorer retains eight Jaccard account pairs at 70 ≤ score < 100 with one matching event.');
    assert.match(await text('acScope'),/Fictional/);
    assert.ok(!(await $('acNext').isDisabled()));await click('acNext');assert.match(await text('acDirCount'),/page 2/);await click('acPrev');
    await selectAccount('A');await period('2026-05-01','2026-05-08');await tab('history');
    assert.match(await text('acAccountCoverage'),/8 dated posts in period/);
    assert.match(await text('acMain'),/A01/);assert.match(await text('acMain'),/A08/);
    await $('acMain').getByRole('button',{name:/A01$/}).click();assert.match(await text('acEvidenceBody'),/support/i);
    await click('acClose');
    await selectAccount('A','other');assert.match(await text('acAccountCoverage'),/1 dated posts in period/);
    await selectAccount('solo');assert.match(await text('acMain'),/23:59:59/);assert.equal(await $('acMain').locator('script,img').count(),0);
    await selectAccount('F');await $('acMain').getByRole('button',{name:/F05$/}).click();
    await $('acEvidenceBody').getByRole('button',{name:/Inspect linked source/}).click();assert.match(await text('acEvidenceBody'),/OLD/);
    await click('acClose');assert.doesNotMatch(await text('acMain'),/civic:OLD/);
    await selectAccount('A');await period('2026-06-01','2026-06-05');assert.match(await text('acMain'),/No dated publications in this selected period/);
    await period('2026-05-01','2026-05-08','2026-05-06');await tab('observations');
    assert.match(await text('acMain'),/15/);assert.match(await text('acMain'),/2026-05-06/);assert.doesNotMatch(await text('acMain'),/2026-05-09/);
    await period('2026-05-01','2026-05-08');await tab('observations');
    await $('acMain').locator('summary').filter({hasText:'Individual source observations'}).click();
    assert.match(await text('acMain'),/may08/);
    const exported=await getDownload('acExport');assert.equal(exported.posts.length,8);
    assert.equal(exported.analysis_scope.end,'2026-05-08T23:59:59.999999Z');
    assert.ok(exported.observations.every(o=>o.observed_at.slice(0,10)<='2026-05-08'));
    await selectAccount('Q');assert.match(await text('acMain'),/Unknown event time/);
    await selectAccount('X');await tab('history');assert.match(await text('acMain'),/No publications supplied/);
    checks.push('History selection, namespace separation, pagination, UTC day boundaries, chronology, out-of-period context, boundary nodes, raw observation sources and measurement cutoff.');

    await selectAccount('A');await $('acReviewEditor').locator('summary').click();
    await $('acReviewer').fill('Fixture reviewer');await $('acNote').fill('<img src=x onerror=window.bad=1>');
    await $('acBookmark').check();await $('acPostStatus').selectOption('reviewed');await click('acSave');
    const saved=await getDownload('acExportReview');assert.equal(saved.events.length,1);assert.equal(saved.events[0].scope.end,'2026-05-08');
    await page.reload();assert.equal(await text('acAccountTitle'),'civic / A');assert.equal(await $('acNote').inputValue(),saved.events[0].value.note);
    await period('2026-05-01','2026-05-04');assert.equal(await $('acPostStatus').inputValue(),'unreviewed');
    await restore({...saved,run_id:'changed'});assert.match(await text('acMessage'),/Restore failed/);
    await restore({...saved,events:[{...saved.events[0],id:'f'.repeat(32)}]});assert.match(await text('acMessage'),/Conflicting histories/);
    await restore(saved);assert.match(await text('acMessage'),/0 compatible review events/);
    assert.equal(await page.evaluate(()=>window.bad),undefined);
    checks.push('Account review, bookmark, local reload, period binding, idempotent restore, conflict and stale-run refusal.');
    await period('2026-05-01','2026-05-08');await tab('profile');
    assert.match(await text('acMain'),/1 adjacent position changes across 8 observations/);
    await tab('compare');await $('acCompareAccount').selectOption(JSON.stringify(['civic','B']));
    assert.match(await text('acMain'),/7 adjacent position changes across 8 observations/);
    const compared=await getDownload('acExport');
    assert.equal(compared.comparison.left.sequence.map(s=>s.label==='support'?'S':'O').join(''),'SSSSOOOO');
    assert.equal(compared.comparison.right.sequence.map(s=>s.label==='support'?'S':'O').join(''),'SOSOSOSO');
    assert.equal(compared.comparison.result.overlap.topics.score,1);
    await $('acCompareAccount').selectOption(JSON.stringify(['civic','A']));await $('acComparePeriod').check();
    await $('acotherStart').fill('2026-05-05');await $('acotherEnd').fill('2026-05-08');
    await $('acMain').getByRole('button',{name:'Apply comparison period'}).click();
    assert.deepEqual((await getDownload('acExport')).comparison.right.sequence.map(s=>s.label),Array(4).fill('opposition'));
    await tab('observations');
    const received=(await getDownload('acExport')).engagement.received.measurements.find(m=>m.source_post_id==='A01');
    assert.equal(received.value,15);assert.equal(received.change,5);
    await selectAccount('F');const performed=(await getDownload('acExport')).engagement.performed;
    const repost=performed.actions.filter(a=>a.action==='repost' && a.observation_ids.includes('repost-f'));
    assert.equal(repost.length,1);assert.equal(repost[0].post_ids.length,1);
    checks.push('Shared profile/comparison evidence, 1 versus 7 transitions with equal counts, unequal period comparison, cutoff accounting and reconciled repost evidence.');
    await selectAccount('A');await tab('history');
    await $('acMain').getByRole('button',{name:/A01$/}).click();
    await $('acEvidenceBody').getByRole('button',{name:'Open source in narrative review desk'}).click();
    const stanceBlock=$('ndPostDetail').locator('.nd-block').filter({has:page.locator('strong',{hasText:'Stance · support'})}).first();
    const review=stanceBlock.locator('details').filter({has:page.locator('summary',{hasText:'Review stance'})}).first();
    await review.locator(':scope > summary').click();await review.getByLabel('Corrected stance').selectOption('opposition');
    await review.getByRole('button',{name:'Save correction',exact:true}).click();
    await $('acBasis').selectOption('reviewed');await tab('profile');
    const revised=await getDownload('acExport');assert.equal(revised.profile.sequence[0].label,'opposition');
    assert.ok(revised.reviewer_annotation_events.length);
    await $('acBasis').selectOption('predicted');assert.equal((await getDownload('acExport')).profile.sequence[0].label,'support');
    checks.push('Source navigation to v0.5 review, corrected stance propagation and reversible predicted-versus-reviewed basis.');
    await tab('layers');const result=async()=>(await getDownload('acExport')).layer;
    const pair=(layer,a,b)=>layer.edges.find(e=>e.source===JSON.stringify(['civic',a])&&e.target===JSON.stringify(['civic',b]));
    const content=await result();assert.ok(pair(content,'A','B'));
    await $('acSearch').fill('P');assert.equal((await result()).run_id,content.run_id);
    await selectAccount('P');await $('acLayer').selectOption('sharing');
    for (const r of ['object','domain','like_object','repost_author']) {
      await $('acRelation').selectOption(r);const x=await result();assert.equal(x.relation,r);
      if(r!=='repost_author')assert.ok(pair(x,'P','Q'));
    }
    await $('acLayer').selectOption('timing');
    async function gap(seconds) {
      const config=$('acMain').locator('details').filter({has:page.locator(':scope > summary',{hasText:'Analysis parameters'})}).first();
      await config.locator(':scope > summary').click();await $('acParamwindowSeconds').fill(String(seconds));
      await config.getByRole('button',{name:'Apply layer parameters'}).click();
    }
    await gap(119);assert.ok(!pair(await result(),'P','Q'));
    await gap(120);const timed=pair(await result(),'P','Q');assert.ok(timed.event_count>=3);
    assert.ok(timed.evidence.some(w=>w.gap_seconds===120));
    await selectAccount('A');await $('acLayer').selectOption('direct');await $('acSnapshot').selectOption(JSON.stringify(['civic','may08']));
    const direct=await result();assert.ok(pair(direct,'A','X'));assert.ok(!pair(direct,'A','B'));
    await $('acFocus').check();await $('acMain').locator('svg [role=button]').first().click();
    assert.match(await text('acEvidenceBody'),/observed follow/i);await click('acClose');
    await $('acLayer').selectOption('shared_following');const outgoing=pair(await result(),'A','B');
    assert.deepEqual(outgoing.intersection,[JSON.stringify(['civic','Y'])]);assert.equal(outgoing.score,1/3);
    const edgeRow=$('acMain').locator('tr').filter({has:page.getByRole('button',{name:'civic / B',exact:true})})
      .filter({has:page.getByRole('button',{name:'Inspect contributions'})}).first();
    await edgeRow.getByRole('button',{name:'Inspect contributions'}).click();assert.match(await text('acEvidenceBody'),/Shared neighbor · civic \/ Y/);
    await click('acClose');await $('acLayer').selectOption('shared_followers');
    assert.equal(pair(await result(),'A','B').score,2/3);
    checks.push('All behavioral and relationship layers, like-object overlap, P/Q timing boundary at 120 seconds, scope-preserving search, graph navigation and A/B directional overlap witnesses.');
    await tab('compare');await $('acComparePeriod').uncheck();await $('acCompareAccount').selectOption(JSON.stringify(['civic','B']));
    await page.evaluate(()=>{
      window.layerProgress=[];
      const main=document.getElementById('acMain');
      new MutationObserver(()=>{
        const progress=[...main.querySelectorAll('[role=status]')].map(n=>n.textContent).find(t=>t.startsWith('Comparing layer'));
        if(progress)window.layerProgress.push(progress);
      }).observe(main,{childList:true,subtree:true,characterData:true});
    });
    await $('acMain').locator('summary').filter({hasText:'Compare layer memberships'}).click();
    await $('acMain').getByText(/0.333 Jaccard/).waitFor();
    const progress=await page.evaluate(()=>[...new Set(window.layerProgress)]);
    assert.equal(progress.length,5);assert.match(progress[0],/1 of 5/);assert.match(progress[4],/5 of 5/);
    const both=await getDownload('acExport');assert.equal(both.comparison.layers.neighbors.shared_followers.score,2/3);
    assert.ok(both.evidence_records.some(r=>r.source_post_id==='B08' && r.raw && r.origins.length));
    await tab('layers');await $('acLayer').selectOption('timing');const layerFile=await getDownload('acExport');
    const witnessIds=layerFile.layer.edges.flatMap(e=>e.evidence.flatMap(w=>w.post_ids));
    assert.ok(witnessIds.length>0 && witnessIds.every(id=>layerFile.evidence_records.some(r=>r.post_id===id && r.raw && r.origins.length)));
    checks.push('Pair comparison memberships and snapshot overlap, measured counts, and raw source records for both compared accounts and every layer witness.');
    await selectAccount('C');await tab('contradictions');
    assert.match(await text('acPairDetail'),/Potentially incompatible/);assert.match(await text('acPairDetail'),/C01/);
    await $('acPairOutcome').selectOption('confirmed_textual_inconsistency');await $('acPairNote').fill('Compared the two dated statements.');
    await $('acPairDetail').getByRole('button',{name:'Save pair assessment'}).click();
    assert.match(await text('acMain'),/1 reviewer-confirmed textual inconsistencies/);
    const portable=await getDownload('acExportReview'), evt=portable.events.find(e=>e.kind==='contradiction');
    assert.ok(evt.comparison.left.evidence.text && evt.comparison.right.source_hash);
    await page.reload();assert.match(await text('acPairDetail'),/Reviewer outcome/);
    await page.evaluate(()=>{for(const k of Object.keys(localStorage))if(k.startsWith('observatory-account-review:')&&!k.endsWith(':view'))localStorage.removeItem(k);});
    await page.reload();assert.match(await text('acMain'),/0 reviewed/);
    await restore(portable);assert.match(await text('acMain'),/1 reviewer-confirmed/);
    const corrupt=JSON.parse(JSON.stringify(portable));corrupt.events.find(e=>e.kind==='contradiction').comparison.left.source_hash='forged';
    await restore(corrupt);assert.match(await text('acMessage'),/Restore failed/);
    await $('acPairDetail').getByRole('button',{name:/C01$/}).click();await $('acEvidenceBody').getByRole('button',{name:'Open source in narrative review desk'}).click();
    await review.locator(':scope > summary').click();await review.getByLabel('Corrected stance').selectOption('opposition');
    await review.getByRole('button',{name:'Save correction',exact:true}).click();
    await $('acBasis').selectOption('reviewed');
    assert.match(await text('acMain'),/Archived assessments/);assert.match(await text('acMain'),/0 reviewer-confirmed/);
    assert.match(await text('acPairDetail'),/Compatible/);
    await $('acBasis').selectOption('predicted');assert.match(await text('acMain'),/1 reviewer-confirmed/);
    for(const [account,relation] of [['E','Change or correction'],['K','Different scope'],['T','Different scope'],['F','Insufficient context']]){
      await selectAccount(account);assert.ok((await text('acPairDetail')).includes(relation));
    }
    await $('acExperimental').uncheck();assert.match(await text('acMain'),/Not evaluated/);
    assert.equal((await getDownload('acExport')).experimental_comparison.coverage,null);
    checks.push('Experimental assessed pairs, quoted-source abstention, changed position, differing conditions/times, full evidence, portable decisions, corrected-label recomputation, archived decisions and disabled state.');
    await selectAccount('A');await tab('layers');await $('acLayer').selectOption('direct');
    for(const width of [1380,390]){
      await page.setViewportSize({width,height:940});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Horizontal overflow at '+width);
      if(process.env.OBSERVATORY_SCREENSHOTS){
        fs.mkdirSync(process.env.OBSERVATORY_SCREENSHOTS,{recursive:true});
        await $('acMain').locator('svg').scrollIntoViewIfNeeded();
        await page.screenshot({path:path.join(process.env.OBSERVATORY_SCREENSHOTS,'accounts-'+width+'.png')});
      }
    }
    const postsOnly=path.join(temp,'posts-only.html');
    execFileSync(process.env.PYTHON || 'python3',['-m','influence_observatory','--accounts','--no-contradictions','--input',
      'data/account_demo/posts.jsonl','--namespace','civic','--methods','normalized','--skip-references','--out',postsOnly],{cwd:root,stdio:'pipe'});
    await page.goto(pathToFileURL(postsOnly).href);await period('2026-05-01','2026-05-08');await selectAccount('A');await tab('compare');
    await $('acCompareAccount').selectOption(JSON.stringify(['civic','B']));assert.match(await text('acMain'),/7 adjacent position changes/);
    await tab('layers');await $('acLayer').selectOption('sharing');assert.ok(pair(await result(),'P','Q'));
    await $('acLayer').selectOption('direct');await $('acMain').getByText(/Status · unavailable/).waitFor();
    await tab('contradictions');assert.ok(await $('acExperimental').isDisabled());assert.match(await text('acMain'),/Not evaluated/);
    checks.push('Desktop and mobile layout, posts-only account comparison and sharing, absent relationship snapshots and export-disabled experimental mode.');
    assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
    const output={status:'passed',browser:'Chromium '+browser.version(),checks,errors,automatic_http_requests:requests};
    if(process.argv[3])fs.writeFileSync(process.argv[3],JSON.stringify(output,null,2)+'\n');console.log(JSON.stringify(output,null,2));
  } finally {await browser.close();fs.rmSync(temp,{recursive:true,force:true});}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
