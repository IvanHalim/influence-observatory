/* End-to-end test of real loopback workers, browser downloads and offline evidence.
   Set OBSERVATORY_CLI to exercise an installed console script outside the checkout. */
'use strict';
const {chromium}=require('playwright-core');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const {once}=require('node:events');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const root=path.join(__dirname,'..'),temp=fs.mkdtempSync(path.join(os.tmpdir(),'overview-'));
const example=fs.readFileSync(path.join(root,'influence_observatory/riverside.csv'));
const binary=process.env.OBSERVATORY_CLI,python=process.env.PYTHON||'python3';
const pictureDir=process.argv[2];
const errors=[],external=[],servers=new Set();
async function start(...args){
  // Route the installed command's browser handoff to this test's Chromium.
  // The picker and module runs exercise the no-auto-open path separately.
  const automatic=binary && args.length && process.platform!=='win32';
  if(automatic)fs.writeFileSync(path.join(temp,'handoff.py'),'import sys\nprint("Browser", sys.argv[1], flush=True)\n');
  const child=spawn(binary||python,[...(binary?[]:['-m','influence_observatory']),'analyze',...(automatic?[]:['--no-open']),...args],
    {cwd:binary?temp:root,stdio:['ignore','pipe','inherit'],env:{...process.env,
      ...(automatic?{BROWSER:'python handoff.py %s'}:{}),
      ...(binary?{PATH:path.dirname(binary),NODE_PATH:'',PYTHONPATH:''}:{})}});
  servers.add(child);
  const reader=createInterface({input:child.stdout});
  const handoff=automatic && new Promise(resolve=>reader.on('line',line=>{
    if(line.startsWith('Browser '))resolve(line.slice(8));
  }));
  const [first]=await Promise.race([once(reader,'line'),once(child,'exit').then(()=>[null])]);
  assert.match(first,/^Open http:\/\/127\.0\.0\.1:\d+\/.+\/$/);
  if(automatic){
    const wait=new Promise(resolve=>setTimeout(resolve,9000).unref());
    const target=await Promise.race([handoff,wait]);
    assert.ok(target && target===first.slice(5),'Installed command did not hand its local URL to the browser');
    return target;
  }
  return first.slice(5);
}
async function stop(){
  for(const server of servers){
    if(server.exitCode===null && server.signalCode===null){
      const exit=once(server,'exit');server.kill('SIGTERM');await exit;
    }
    servers.delete(server);
  }
}
const by=(scope,name)=>scope.getByRole('button',{name,exact:true});
const file=(name,content)=>({name,mimeType:'text/csv',buffer:Buffer.from(content)});
async function select(p,content,name,wait='#results'){
  const response=p.waitForResponse(r=>r.url().includes('/upload?'));
  await p.locator('#file').setInputFiles(file(name||'new file.csv',content));
  assert.ok((await response).ok());
  await p.locator(wait).waitFor();
}
async function download(page,locator){
  const wait=page.waitForEvent('download');await locator.click();
  const item=await wait;assert.equal(await item.failure(),null);
  const target=path.join(temp,item.suggestedFilename());await item.saveAs(target);return target;
}
async function visibleWidth(page){
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Horizontal page overflow');
}
async function newPage(browser,width,offline=false){
  const p=await browser.newPage({viewport:{width,height:width<500?844:930},acceptDownloads:true,offline});
  p.setDefaultTimeout(9000);
  p.on('pageerror',err=>errors.push(err.message));
  p.on('request',r=>{const url=new URL(r.url());if(['http:','https:'].includes(url.protocol) && url.hostname!=='127.0.0.1')external.push(url.hostname);});
  return p;
}
async function picture(p,tag){
  await visibleWidth(p);
  if(!pictureDir)return;
  await p.mouse.move(2,2);
  await p.evaluate(()=>document.fonts.ready);
  const height=await p.evaluate(()=>Math.ceil(document.body.getBoundingClientRect().height));
  await p.setViewportSize({width:p.viewportSize().width,height});
  await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  await visibleWidth(p);fs.mkdirSync(pictureDir,{recursive:true});
  await p.screenshot({path:path.join(pictureDir,'overview-'+tag+'.png'),animations:'disabled'});
}
async function assertRiverside(p){
  assert.deepEqual(await p.locator('#facts b').allTextContents(),['49','12','7']);
  assert.equal(await p.locator('#findings .highlight').count(),3);
  assert.deepEqual(await p.locator('.bar b').allTextContents(),['4','6','3','15','7','9','5']);
  await p.locator('.bar').nth(3).focus();await p.keyboard.press('Enter');
  await p.locator('#drawer[open]').waitFor();
  assert.match(await p.locator('#panel').innerText(),/of 15 posts/);await p.keyboard.press('Escape');
}
async function findings(p,data){
  const summary=data.summary,rows=JSON.parse(data.advanced.split('<script id="observatory-data" type="application/json">')[1].split('</script>')[0]).ingestion.records;
  const source=new Map(rows.map(r=>[r.post_id,r]));
  for(const [index,group] of [summary.days[3],summary.wording[0],summary.links[0]].entries()){
    await p.locator('.highlight').nth(index).click();
    const values=[];
    while(true){
      values.push(...await p.locator('#panel article').evaluateAll(rows=>rows.map(r=>r.querySelector('.passage').textContent)));
      const next=by(p,'Next');
      if(!await next.isVisible()||await next.isDisabled())break;
      await next.click();
    }
    assert.deepEqual(values,group.ids.map(id=>source.get(id).text));
    await p.keyboard.press('Escape');
  }
}
async function workspace(p){
  await p.locator('#advanced').click();
  const frame=p.frameLocator('#workspace');
  for(const key of ['#accountDesk','#narrativeDesk','#communityDesk','#reviewDesk','#analysis'])
    await frame.locator(key).waitFor();
  await frame.locator('#accountLink').click();
  await p.waitForFunction(()=>document.querySelector('#workspace').contentDocument?.getElementById('accountDesk')?.getBoundingClientRect().top<12);
  await frame.locator('#cmClaims').click();
  await frame.locator('#cmBasis').selectOption('predicted');
  await frame.locator('#threshold').fill('1');
  await frame.locator('#signal').selectOption('normalized');
  await frame.locator('#ndReviewTab').click();
  await frame.locator('#ndQueueList button').first().click();
  await frame.locator('#ndPostDetail').waitFor();
  return frame;
}
async function run(browser){
  const input=path.join(temp,'Riverside réunion – 試験.csv');
  fs.writeFileSync(input,example);
  const p=await newPage(browser,1360);
  await p.goto(await start(input));await p.locator('#results').waitFor();
  assert.equal(await p.locator('#fileTitle').innerText(),path.basename(input));
  await assertRiverside(p);await p.reload();await p.locator('#results').waitFor();
  assert.deepEqual(fs.readFileSync(input),example);
  await stop();
  const url=await start();
  await p.goto(url);
  await p.locator('#drop').evaluate(el=>{
    const dataTransfer=new DataTransfer();
    dataTransfer.items.add(new File(['body\n'+'🌷'.repeat(20000)+'\n'],'Long post.csv',{type:'text/csv'}));
    el.dispatchEvent(new DragEvent('drop',{bubbles:true,dataTransfer}));
  });
  await p.locator('#results').waitFor();await visibleWidth(p);
  await p.locator('.fact').first().click();
  assert.equal(await p.locator('.passage').textContent(),'🌷'.repeat(20000));
  await p.keyboard.press('Escape');await stop();
  await p.goto(await start());await p.locator('#example').click();await p.locator('#results').waitFor();
  await picture(p,'desktop');await assertRiverside(p);
  const phone=await newPage(browser,390);
  await phone.goto(p.url());await phone.locator('#results').waitFor();
  await picture(phone,'mobile');await assertRiverside(phone);
  const saved=await download(p,p.locator('#save'));
  const html=fs.readFileSync(saved,'utf8');
  assert.ok(!html.includes(new URL(p.url()).pathname.slice(1,-1)));
  const result=JSON.parse(html.split('<script id="overview-data" type="application/json">')[1].split('</script>')[0]).report;
  assert.equal(result.run.fictional,true);await findings(p,result);
  const frame=await workspace(p);
  await frame.locator('#ndNote').fill('Check the quotation. <img src=x onerror=alert(1)>');
  await by(frame.locator('#ndPostDetail'),'Save post review').click();
  const history=await download(p,frame.locator('#ndExportReview'));
  await p.locator('#back').click();await p.locator('#results').waitFor();
  await select(p,'text,body,username,author\nignored,"Fête 🌻\n<script>alert(3)</script>",Mira,Jo\nignored,Another notice,Lia,Zoe\n','<img onerror=alert(2)>.csv','#mapping');
  assert.match(await p.locator('#question').innerText(),/post text/);
  await p.locator('#mapping [name=text]').selectOption('body');
  await by(p,'Continue').click();await p.locator('#results').waitFor();
  assert.deepEqual(await p.locator('#facts b').allTextContents(),['2']);
  await p.locator('.fact').first().click();
  assert.ok((await p.locator('.passage').first().textContent()).includes('Fête 🌻\n<script>alert(3)</script>'));
  await p.keyboard.press('Escape');
  await select(p,'text\nOnly text\nOnly text\n','text.csv');
  assert.match(await p.locator('#findings').innerText(),/2 posts use/);
  assert.equal(await p.locator('.bar').count(),0);
  await select(p,'body,created_at\nFirst,2026-05-01T04:00\nSecond,2026-05-04T13:00\n','Clock.csv');
  assert.equal(await p.locator('.bar').count(),0);
  await by(p,'Set time zone').click();
  await p.locator('#drawer [name=timezone]').fill('Asia/Jakarta');
  await by(p,'Apply changes').click();await p.locator('.bar').first().waitFor();
  assert.match(await p.locator('#primary').innerText(),/Apr 30/);
  assert.equal(await p.locator('#facts .fact').count(),2);
  await select(p,'body\n','empty.csv','#mapping');
  assert.match(await p.locator('#mappingHelp').innerText(),/No data rows/);
  await select(p,'body,id\n'+',x\n'.repeat(500)+'A later post,y\n','late.csv','#mapping');
  assert.match(await p.locator('#mappingHelp').innerText(),/first 500 of 501/);
  await by(p,'Analyze all 501 rows').click();await p.locator('#results').waitFor();
  assert.match(await p.locator('#scope').innerText(),/All 501/);
  assert.deepEqual(await p.locator('#facts b').allTextContents(),['1']);
  await select(p,'body,display_name,quoted_text,quoted_text\nPost,Sam,one,two\n','context.csv');
  await by(p,'Check file').click();
  await p.locator('#panel [name=quoted_text]').selectOption('quoted_text (2)');
  await p.locator('#panel [name=account_id]').selectOption('display_name');
  assert.equal(await p.locator('#panel [name=display_name]').inputValue(),'');
  await by(p,'Apply changes').click();await p.locator('#results').waitFor();
  assert.deepEqual(await p.locator('#facts b').allTextContents(),['1','1']);
  assert.doesNotMatch(await p.locator('#notice').innerText(),/need a choice/);
  await select(p,'text\n'+'Market\n'.repeat(400000),'large.csv','#pending');
  await p.locator('#cancel:enabled').click();await p.locator('#recovery').waitFor();
  assert.match(await p.locator('#recoveryTitle').innerText(),/canceled/);
  const retry=p.waitForResponse(r=>r.url().includes('/run?'));
  await by(p,'Retry').click();assert.ok((await retry).ok());
  await p.reload();await p.locator('#results').waitFor();
  assert.match(await p.locator('#scope').innerText(),/500 of 400,000/);
  const rows=['id,body,username,date,language'];
  for(let i=0;i<540;i++)rows.push([i,'Message '+Math.floor(i/2),'A'+i%12,
    new Date(Date.UTC(2026,0,1,0,i*150)).toISOString(),'en'].join(','));
  await select(p,rows.join('\n'),'Six weeks.csv');
  assert.match(await p.locator('#scope').innerText(),/500 of 540/);
  const sampled=await download(p,p.locator('#save'));
  await p.locator('#advanced').click();await p.locator('#deeper').click();
  await by(p,'Analyze all 540 rows').click();
  await p.locator('#expertScope',{hasText:'Full run'}).waitFor();
  assert.match(await p.locator('#expertScope').innerText(),/All 540/);
  await frame.locator('#datasetTitle',{hasText:'540 data rows'}).waitFor();
  assert.equal(await frame.locator('#signal option[value=tfidf]').isDisabled(),false);
  await p.locator('#back').click();await p.locator('#results').waitFor();
  assert.equal(await p.locator('.fact b').first().textContent(),'540');
  const complete=await download(p,p.locator('#save'));assert.notEqual(complete,sampled);
  const value=f=>JSON.parse(fs.readFileSync(f,'utf8').split('<script id="overview-data" type="application/json">')[1].split('</script>')[0]).report;
  const a=value(sampled),b=value(complete);
  assert.equal(a.summary.ids.length,500);assert.equal(b.summary.ids.length,540);
  assert.equal(a.preview.source_sha256,b.preview.source_sha256);assert.deepEqual(a.preview.mapping,b.preview.mapping);
  assert.notEqual(a.run.id,b.run.id);assert.notEqual(a.run.analysis.narrative_run_id,b.run.analysis.narrative_run_id);
  assert.equal(a.summary.wording.length,250);assert.equal(b.summary.wording.length,270);
  const dense=Array.from({length:450},(_,i)=>'User'+i+',Hello,2026-01-01T00:00Z').join('\n');
  await select(p,'author,body,date\n'+dense,'Dense.csv');
  assert.match(await p.locator('#notice').innerText(),/Dense matches/);
  await p.locator('#advanced').click();await p.locator('#deeper').click();
  await by(p,'Analyze all 450 rows').click();await p.locator('#recovery').waitFor();
  assert.match(await p.locator('#reason').innerText(),/Too many pairs/);
  assert.equal(await p.locator('#results').isVisible(),false);
  const previous=value(await download(p,p.locator('#previous a')));
  assert.equal(previous.run.analysis.full,false);assert.equal(previous.summary.posts,450);
  await by(p,'Change settings').click();
  for(const method of ['normalized','tfidf','jaccard'])await p.locator('#panel input[value='+method+']').uncheck();
  await by(p,'Analyze all 450 rows').click();
  await p.locator('#expertScope',{hasText:'Full run · All 450'}).waitFor();
  await p.locator('#back').click();
  const recovered=value(await download(p,p.locator('#save')));
  assert.deepEqual(recovered.run.analysis.completed_methods,['url']);
  assert.equal(recovered.preview.source_sha256,previous.preview.source_sha256);
  await stop();
  const local=await newPage(browser,390,true);
  await local.goto(pathToFileURL(saved).href);await visibleWidth(local);
  await assertRiverside(local);await findings(local,result);
  const restored=await workspace(local);
  await restored.locator('#ndRestore').setInputFiles(history);
  await restored.locator('#ndMessage',{hasText:'Restored compatible'}).waitFor();
  assert.match(await restored.locator('#ndNote').inputValue(),/Check the quotation/);
  await local.locator('#back').click();await local.locator('#results').waitFor();
  await visibleWidth(local);
  await local.goto(pathToFileURL(sampled).href);assert.match(await local.locator('#scope').innerText(),/500 of 540/);
  assert.deepEqual(external,[]);assert.deepEqual(errors,[]);
  console.log('Quick browser passed · '+(binary?'installed CLI':'module')+', file and picker, progress, cancellation, time zone, hostile strings, evidence, 390/1360 px, offline review and 500 → 540 rows. Zero external requests.');
}
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.OBSERVATORY_CHROME||undefined});
 try{await run(browser);}finally{await stop();await browser.close();fs.rmSync(temp,{recursive:true,force:true});}
})().catch(error=>{console.error(error);process.exitCode=1;});
