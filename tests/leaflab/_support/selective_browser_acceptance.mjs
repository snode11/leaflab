// Generated loopback rendered-page QA only. Never install a browser or enter ML.
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {mkdtemp,readFile} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawn,spawnSync} from 'node:child_process';
import {setTimeout as pause} from 'node:timers/promises';
const args=process.argv.slice(2),arg=k=>args[args.indexOf(k)+1];
const python=arg('--python'),worktree=arg('--worktree');
assert(python&&worktree);
const require=createRequire('/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/package.json');
const {chromium}=require('playwright');
const executable=[chromium.executablePath(),'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'].find(existsSync);
if(!executable)throw Error('No existing browser executable; install is forbidden.');
const evidence=await mkdtemp(join(tmpdir(),'leaflab-selective-acceptance-'));
const receipt=join(evidence,'bootstrap.json');
const env={...process.env,PYTHONDONTWRITEBYTECODE:'1',PYTHONPATH:`${worktree}/src:${worktree}/tests/leaflab/_support`};
const child=spawn(python,['-B',`${worktree}/tests/leaflab/_support/selective_qa_server.py`,'--receipt',receipt],{cwd:worktree,env,stdio:['ignore','pipe','pipe']});
let output='';child.stdout.on('data',d=>output+=d);child.stderr.on('data',d=>output+=d);
const exited=new Promise(resolve=>child.on('exit',code=>resolve(code)));
let browser;
try{
 let bootstrap;
 for(let i=0;i<100;i++){if(existsSync(receipt)){bootstrap=JSON.parse(await readFile(receipt,'utf8'));break;}if(child.exitCode!==null)throw Error(output);await pause(50);}
 assert(bootstrap,'fixture startup exceeded bound');
 browser=await chromium.launch({executablePath:executable,headless:true});
 const context=await browser.newContext({acceptDownloads:true});const origin=new URL(bootstrap.url).origin;
 await context.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
 const page=await context.newPage();let nativePosts=0;
 page.on('request',r=>{if(r.method()==='POST'&&/\/api\/(jobs|descriptions\/jobs|testbench\/runs)(\/|$)/.test(new URL(r.url()).pathname))nativePosts++;});
 await page.goto(bootstrap.url);await page.locator('[data-page="testbench"]').click();
 await page.locator('#bench-files').setInputFiles(bootstrap.image);
 const action=page.locator('[data-bench="selective"]');await action.waitFor();await action.waitFor({state:'visible'});
 await page.waitForFunction(()=>!document.querySelector('[data-bench="selective"]').disabled);
 await action.focus();await page.keyboard.press('Enter');
 await page.locator('.bench-selective').waitFor();
 assert.match(await page.locator('.bench-selective [role="status"]').textContent(),/unavailable/i);
 assert.equal(await page.locator('.bench-selective .bench-label').count(),0);
 assert.equal(await page.locator('.bench-selective [role="status"]').getAttribute('aria-live'),'polite');
 assert.equal(await page.evaluate(()=>document.activeElement.dataset.bench),'selective');
 const download=page.waitForEvent('download');await page.locator('[data-bench="export-selective"][data-id="json"]').click();
 await (await download).saveAs(join(evidence,'saved-check.json'));
 const exported=JSON.parse(await readFile(join(evidence,'saved-check.json'),'utf8'));
 assert.equal(exported.job.result.status,'unavailable');assert(!('predicted_label' in exported.job.result));
 await page.locator('[data-page="testbench-saved"]').click();await page.locator('[data-bench="open-selective"]').click();
 await page.locator('.bench-selective').waitFor();assert.match(await page.locator('.bench-selective').textContent(),/unavailable/i);
 for(const name of ['describe','inspector-reports','research','testbench','testbench-saved'])assert.equal(await page.locator(`[data-page="${name}"]`).count(),1,name);
 const restored=await page.evaluate(async()=>{
  const call=async(path,body)=>{const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(!r.ok)throw Error('generated backup operation failed');return r.json();};
  const b=await call('/api/backup',{});return call('/api/restore',{backup_id:b.id});
 });
 const checked=spawnSync(python,['-B',`${worktree}/tests/leaflab/_support/selective_qa_server.py`,'--verify-restore',restored.workspace],{cwd:worktree,env,encoding:'utf8'});
 assert.equal(checked.status,0,checked.stderr);assert.equal(nativePosts,0);
 await page.screenshot({path:join(evidence,'supported-leaf-check.png'),fullPage:true});
 console.log(`Rendered generated browser acceptance PASSED: unavailable/save/reopen/export/backup/restore/focus; native POSTs ${nativePosts}; evidence ${evidence}`);
}finally{
 if(browser)await browser.close();child.kill('SIGTERM');
 const code=await Promise.race([exited,pause(5000).then(()=>{child.kill('SIGKILL');return -1;})]);
 assert.equal(code,0,output);console.log(output.trim());
}
