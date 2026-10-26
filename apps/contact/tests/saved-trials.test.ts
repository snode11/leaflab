import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';

const sourcePath='outputs/experiment_studio/20261024/native-session.raw.json';
const sourceSha='74ca295c9b66714158f8980154912c7056666e286bfca349bb593f83e3a393eb';
async function api(){
 assert.ok(existsSync(new URL('../src/claim-test/saved-trials.ts',import.meta.url)),'The saved-trial client is missing');
 return import('../src/claim-test/saved-trials');
}
function fixture(){
 const raw=JSON.parse(readFileSync(new URL('../../../'+sourcePath,import.meta.url),'utf8'));
 const cases=['E01','E02'].map(id=>{
  const s=raw.sources.find((s:any)=>s.caseId===id),originals=raw.attempts.filter((a:any)=>a.sourceKey===s.key);
  const baseline=originals.find((a:any)=>a.kind==='baseline');
  const attempts=originals.map((a:any)=>({command:a.command,kind:a.kind,region:a.region,
   ...(a.baselineCommand?{baselineCommand:a.baselineCommand}:{}),
   role:a.kind==='baseline'?'original':id==='E01'?'crop':a.region[0]===0?(a.region[1]===0?'identity-control':'earlier-crop'):'crop',result:a.result}));
  return {id,alias:s.alias,reference:s.reference,original:{sha256:s.sha256,width:s.width,height:s.height,image_url:'/api/tomato-review/historical/'+s.alias+'.jpg'},baselineCommand:baseline.command,defaultComparison:'crop',comparisons:attempts.slice(1).map((a:any)=>({id:a.role,command:a.command})),attempts};
 });
 return {schema:'leaflab_saved_tomato_trials_v1',status:'complete',origin:'saved',live_inference:false,projection:false,class_order:['early_blight','late_blight','leaf_mold'],source:{path:sourcePath,bytes:5971429,sha256:sourceSha},cases};
}

test('Saved admission retains all six responses and sixty authentic capture bindings, without changing their origin',async()=>{
 const m=await api(),value=fixture(),before=JSON.stringify(value),v=await m.validateSavedTomatoTrials(value);
 assert.equal(v,value);assert.equal(JSON.stringify(value),before);
 assert.equal(v.origin,'saved');assert.equal(v.projection,false);assert.equal(v.live_inference,false);
 assert.deepEqual(v.cases.map(c=>c.id),['E01','E02']);
 assert.equal(v.cases.flatMap(c=>c.attempts).length,6);
 assert.equal(v.cases.flatMap(c=>c.attempts).flatMap(a=>a.result.demo_result.views).length,60);
 assert.equal(v.cases[0].attempts[1].result.demo_result.prediction.label,'early_blight');
 assert.deepEqual(v.cases[1].attempts[2].region,[180,180,440,400]);
 for(const c of v.cases)for(const a of c.attempts)assert.equal(a.result.origin,'live_inference','Retained native origin is not rewritten into fresh authority');
});

test('Saved admission refuses wrong sources, commands, roles, geometry, model, branches and captures',async()=>{
 const m=await api();
 const changes:Array<(v:any)=>void>=[
  v=>v.origin='live_inference',v=>v.projection=true,v=>v.source.sha256='0'.repeat(64),v=>v.source.bytes++,
  v=>v.class_order.reverse(),v=>v.cases[0].id='E99',v=>v.cases[0].original.image_url='https://example.invalid/image',
  v=>v.cases[1].attempts.pop(),v=>v.cases[1].attempts[2].role='identity-control',
  v=>v.cases[1].attempts[2].baselineCommand=v.cases[0].baselineCommand,
  v=>v.cases[1].attempts[2].region[2]++,v=>v.cases[1].comparisons[1].command=v.cases[0].attempts[1].command,
  v=>v.cases[0].attempts[0].result.demo_result.model.checkpoint_sha256='0'.repeat(64),
  v=>v.cases[0].attempts[0].result.demo_result.branches.overview_probabilities.reverse(),
  v=>v.cases[0].attempts[1].result.demo_result.views[0].bounds[2]++,
  v=>v.cases[0].attempts[1].result.demo_result.views[0].data_base64='',
  v=>v.cases[0].attempts[1].result.input.data_base64='AAAA',
  v=>v.cases[1].attempts[3].result.demo_result.views[0].rgb_sha256='0'.repeat(64),
 ];
 for(const change of changes){const v=fixture();change(v);await assert.rejects(()=>m.validateSavedTomatoTrials(v));}
});

test('Equivalent model/runtime object key order is not mistaken for a different native environment',async()=>{
 const m=await api(),v=fixture(),d=v.cases[0].attempts[0].result.demo_result;
 d.model=Object.fromEntries(Object.entries(d.model).reverse());
 d.runtime=Object.fromEntries(Object.entries(d.runtime).reverse());
 assert.equal(await m.validateSavedTomatoTrials(v),v);
});

test('Loader is one same-origin bounded GET with a linked deadline signal, never native execution',async()=>{
 const m=await api(),calls:Array<[string,RequestInit|undefined]>=[],controller=new AbortController();
 const value=await m.loadSavedTomatoTrials((async(path,init)=>{calls.push([String(path),init]);return new Response(JSON.stringify(fixture()),{headers:{'Content-Type':'application/json'}});}) as typeof fetch,controller.signal);
 assert.equal(calls.length,1);assert.equal(calls[0][0],'/api/tomato-review/saved-trials');
 assert.equal(calls[0][1]?.method,'GET');assert.equal(calls[0][1]?.credentials,'same-origin');
 assert.ok(calls[0][1]?.signal instanceof AbortSignal);assert.equal(calls[0][1]?.signal?.aborted,false);assert.equal(calls[0][1]?.body,undefined);
 assert.equal(value.cases.length,2);
});

test('Unavailable or oversized responses reject without live fallback or retry',async()=>{
 const m=await api();
 for(const response of [new Response('private diagnostic',{status:503}),new Response('{}',{headers:{'Content-Type':'application/json','Content-Length':String(9*1024**2)}}),new Response('x'.repeat(8*1024**2+1),{headers:{'Content-Type':'application/json'}}),new Response('{}',{headers:{'Content-Type':'text/html'}})]){
  let calls=0;
  await assert.rejects(()=>m.loadSavedTomatoTrials((async()=>{calls++;return response;}) as typeof fetch),/unavailable/i);
  assert.equal(calls,1);
 }
});

test('Abort remains cancellation rather than selecting another saved case',async()=>{
 const m=await api(),controller=new AbortController();controller.abort();let calls=0;
 await assert.rejects(()=>m.loadSavedTomatoTrials((async()=>{calls++;throw new DOMException('cancelled','AbortError');}) as typeof fetch,controller.signal),{name:'AbortError'});
 assert.equal(calls,0,'An already-aborted read must not even fetch');
});

test('Cancellation during a read cannot return a late admitted result',async()=>{
 const m=await api(),controller=new AbortController(),response=new Response(JSON.stringify(fixture()),{headers:{'Content-Type':'application/json'}});
 await assert.rejects(()=>m.loadSavedTomatoTrials((async()=>{queueMicrotask(()=>controller.abort());return response;}) as typeof fetch,controller.signal),{name:'AbortError'});
});
