import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/api.mjs',import.meta.url);
const mod=existsSync(url)?await import(url):{};
test('requests are same-origin JSON with no arbitrary URL support',async()=>{
  assert.equal(typeof mod.createClient,'function');
  let captured;
  const api=mod.createClient(async(path,opts)=>{captured={path,opts};return {ok:true,json:async()=>({id:'x'})};});
  assert.deepEqual(await api('/api/cases',{method:'POST',body:{title:'Case'}}),{id:'x'});
  assert.equal(captured.opts.credentials,'same-origin');
  assert.deepEqual(JSON.parse(captured.opts.body),{title:'Case'});
  await assert.rejects(()=>api('https://example.org/api/cases'),/local/);
});
test('HTTP failures surface safe API messages rather than successful empty records',async()=>{
  assert.equal(typeof mod.createClient,'function');
  const api=mod.createClient(async()=>({ok:false,status:413,json:async()=>({error:'Image exceeds limit'})}));
  await assert.rejects(()=>api('/api/cases'),/Image exceeds limit/);
});
test('connection loss explains relaunch without pretending jobs were cancelled',async()=>{
  assert.equal(typeof mod.createClient,'function');
  const api=mod.createClient(async()=>{throw new TypeError('Failed to fetch');});
  await assert.rejects(()=>api('/api/jobs'),/reopen LeafLab/i);
});
test('HTTP rejection exposes its status without treating connection loss as a rejection',async()=>{
  const api=mod.createClient(async()=>({ok:false,status:409,json:async()=>({error:'Busy'})}));
  await assert.rejects(api('/api/workbench/runs',{method:'POST',body:{}}),e=>e.status===409&&e.message==='Busy');
});
test('backup upload streams a framed file to only the fixed local import route',async()=>{
  assert.equal(typeof mod.uploadBackup,'function');
  const blob=new Blob(['generated fixture'],{type:'application/zip'});let observed;
  const result=await mod.uploadBackup(blob,async(path,options)=>{
    observed={path,options};return {ok:true,json:async()=>({id:'verified'})};
  });
  assert.equal(result.id,'verified');
  assert.equal(observed.path,'/api/backups/import');
  assert.equal(observed.options.body,blob);
  assert.equal(observed.options.headers['Content-Type'],'application/octet-stream');
  assert.equal(observed.options.credentials,'same-origin');
});
