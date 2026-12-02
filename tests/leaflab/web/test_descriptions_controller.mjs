import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/descriptions.mjs',import.meta.url);
const module=existsSync(url)?await import(url):{};
const image={image_id:'a'.repeat(32),origin:'user_upload',input_sha256:'b'.repeat(64),preview_sha256:'c'.repeat(64),media_type:'image/png',width:256,height:256};
const readiness={can_describe:true,status:'backend_accepted',worker_busy:false};
const job={id:'d'.repeat(32),command_id:'cmd-1',kind:'describe_upload',status:'completed',phase:'terminal',cancel_requested:false,request:{image_id:image.image_id},image,profile:{model_id:'Qwen'},created_at:'2026-10-05T12:00:00Z',finished_at:'2026-10-05T12:00:03Z',result:{text:' A blue square.\n'},error:null};
const photo={name:'one.png',type:'image/png',size:32};
function memory(){const values=new Map();return {getItem:key=>values.get(key)??null,setItem:(key,value)=>values.set(key,value),removeItem:key=>values.delete(key),values};}
function setup(api,{store=memory(),active=()=>true,copyText=async()=>{}}={}){
  assert.equal(typeof module.createDescriptions,'function');
  const main={innerHTML:'',classList:{add(){},remove(){}},addEventListener(){},querySelector(){return null;},querySelectorAll(){return [];}};
  let n=0;const notices=[];
  const w=module.createDescriptions({api,main,notice:(...args)=>notices.push(args),isActive:active,newId:()=>`cmd-${++n}`,readFile:async()=> 'AAAA',pendingStore:store,copyText});
  return {w,main,store,notices};
}
test('opening and importing never submits a description',async()=>{
  const calls=[];const {w}=setup(async(path,options)=>{calls.push([path,options]);return path.endsWith('/readiness')?{readiness}:{image};});
  await w.enter();await w.importFile(photo);
  assert.equal(w.state.selection.image_id,image.image_id);
  assert.equal(calls.filter(([path,options])=>path.endsWith('/jobs')&&options?.method==='POST').length,0);
  assert.deepEqual(Object.keys(calls[1][1].body).sort(),['command_id','data_base64']);
});
test('only Describe starts a job and a second click cannot duplicate it',async()=>{
  let release;const calls=[];const {w}=setup(async(path,options)=>{calls.push([path,options]);return new Promise(resolve=>release=resolve);});
  w.state.selection=image;w.state.readiness=readiness;
  const pending=w.describe();await assert.rejects(()=>w.describe(),/active|reconcile/i);
  release({job});await pending;
  assert.equal(calls.length,1);assert.deepEqual(calls[0][1].body,{command_id:'cmd-1',image_id:image.image_id});
});
test('lost POST response is reconciled through GET without resend',async()=>{
  const calls=[];const {w,store}=setup(async(path,options)=>{calls.push([path,options]);if(options?.method==='POST')throw Error('lost');return {job};});
  w.state.selection=image;w.state.readiness=readiness;await w.describe();
  assert.equal(calls.length,2);assert.match(calls[1][0],/jobs\/by-command\/cmd-1$/);
  assert.equal(w.state.job.id,job.id);assert.equal(store.values.size,0);
});
test('unknown command stays locked after absent lookup and survives reload without photo bytes',async()=>{
  const store=memory();const calls=[];
  const api=async(path,options)=>{calls.push([path,options]);throw Object.assign(Error('unconfirmed'),{status:options?.method==='POST'?undefined:404});};
  const first=setup(api,{store});first.w.state.selection=image;first.w.state.readiness=readiness;
  await assert.rejects(()=>first.w.describe(),/confirmed/i);
  assert.ok(first.w.state.pending);await assert.rejects(()=>first.w.importFile(photo),/reconcile/i);
  const saved=JSON.parse([...store.values.values()][0]);assert.deepEqual(saved,{version:1,kind:'job',command_id:'cmd-1'});
  const second=setup(api,{store});assert.ok(second.w.state.pending);
  const before=calls.length;await assert.rejects(()=>second.w.reconcile(),/confirmed|receipt/i);
  assert.equal(calls.length,before+1);assert.equal(calls.at(-1)[1]?.method??'GET','GET');
});
test('persistent storage failure refuses the POST before mutation',async()=>{
  let calls=0;const store=memory();store.setItem=()=>{throw Error('blocked');};
  const {w}=setup(async()=>{calls++;return {job};},{store});w.state.selection=image;w.state.readiness=readiness;
  await assert.rejects(()=>w.describe(),/browser|storage/i);assert.equal(calls,0);
});
test('late job response cannot replace an opened saved attempt',async()=>{
  let release;const newer={...job,id:'e'.repeat(32)};
  const {w}=setup(async(path,options)=>options?.method==='POST'?new Promise(resolve=>release=resolve):{job:newer});
  w.state.selection=image;w.state.readiness=readiness;const first=w.describe();
  await w.openSaved(newer.id);release({job});await first;
  assert.equal(w.state.job.id,newer.id);
});
test('departed page stays untouched and re-entry refreshes accepted job without rerun',async()=>{
  let release;const calls=[];
  const {w,main}=setup(async(path,options)=>{calls.push([path,options]);if(options?.method==='POST')return new Promise(resolve=>release=resolve);return path.endsWith('/readiness')?{readiness}:{job};});
  w.state.selection=image;w.state.readiness=readiness;const first=w.describe();w.leave();main.innerHTML='Other page';release({job});await first;
  assert.equal(main.innerHTML,'Other page');await w.enter();assert.equal(w.state.job.id,job.id);
  assert.equal(calls.filter(([,options])=>options?.method==='POST').length,1);
});
test('model missing blocks describe but saved opening and copy still work',async()=>{
  let copied;const calls=[];const {w}=setup(async(path,options)=>{calls.push([path,options]);return {job};},{copyText:async text=>{copied=text;}});
  w.state.selection=image;w.state.readiness={can_describe:false,status:'missing_assets'};
  await assert.rejects(()=>w.describe(),/unavailable|model/i);
  await w.openSaved(job.id);await w.copy();assert.equal(copied,job.result.text);
  assert.equal(calls.length,1);assert.equal(calls[0][1]?.method??'GET','GET');
});
test('copy fallback keeps the exact recorded text and no false success notice',async()=>{
  const {w,notices}=setup(async()=>({job}),{copyText:async()=>{throw Error('denied');}});w.state.job=job;
  await w.copy();assert.equal(w.state.copyFallback,true);assert.ok(!notices.some(([text])=>/copied/i.test(text)));
});
test('polling and cancellation show actual job state without another generation',async()=>{
  const calls=[];const stopping={...job,status:'running',phase:'stopping',cancel_requested:true,result:null};
  const {w}=setup(async(path,options)=>{calls.push([path,options]);return {job:stopping};});
  w.state.job={...job,status:'running',result:null};await w.cancel(job.id);
  assert.equal(w.state.job.status,'running');assert.equal(w.state.job.cancel_requested,true);
  assert.equal(calls.filter(([,options])=>options?.method==='POST').length,1);
  assert.ok(calls.every(([path])=>!path.endsWith('/jobs')));
});
test('more than one dropped photo refuses without importing',async()=>{
  let calls=0;const {w}=setup(async()=>{calls++;return {image};});
  await assert.rejects(()=>w.importFile([photo,photo]),/one photo/i);assert.equal(calls,0);
});
test('pending storage rejects unknown fields without submitting or discarding it',async()=>{
  const store=memory();store.setItem('leaflab.description.pending.v1',JSON.stringify({version:1,kind:'job',command_id:'cmd-1',extra:'unexpected'}));
  let calls=0;const {w}=setup(async()=>{calls++;return {job};},{store});
  assert.equal(w.state.pending.kind,'unknown');await assert.rejects(()=>w.describe(),/reconcile/i);
  assert.equal(calls,0);assert.equal(store.values.size,1);
});
test('opening another record still polls and releases the independently tracked active job',async()=>{
  let release;const running={...job,status:'running',result:null};const newer={...job,id:'e'.repeat(32)};
  const calls=[];const {w}=setup(async(path,options)=>{calls.push([path,options]);if(options?.method==='POST')return new Promise(resolve=>release=resolve);return path.endsWith(newer.id)?{job:newer}:path.endsWith('/readiness')?{readiness}:{job};});
  w.state.selection=image;w.state.readiness=readiness;
  const started=w.describe();await w.openSaved(newer.id);release({job:running});await started;
  await w.tick();assert.equal(w.state.job.id,newer.id);
  assert.ok(calls.some(([path])=>path.endsWith('/jobs/'+job.id)));
});
test('re-entering a saved attempt preserves a different active job until it finishes',async()=>{
  let running=true;
  const calls=[], saved={...job,id:'e'.repeat(32)};
  const {w}=setup(async(path,options)=>{
    calls.push([path,options]);
    if(path.endsWith('/readiness'))return {readiness:{...readiness,worker_busy:running}};
    if(path.endsWith('/import'))return {image};
    if(path.endsWith(saved.id))return {job:saved};
    return {job:running?{...job,status:'running',result:null}:job};
  });
  w.state.selection=image;w.state.readiness=readiness;
  await w.describe();await w.openSaved(saved.id);
  w.leave();await w.enter();
  const before=calls.length;
  await w.tick();
  assert.ok(calls.slice(before).some(([path])=>path.endsWith('/jobs/'+job.id)),
    'the running request must still be polled after page re-entry');
  assert.equal(w.state.job.id,saved.id);
  await assert.rejects(()=>w.importFile(photo),/active/i);
  running=false;await w.tick();
  assert.equal(w.state.job.id,saved.id,'completion must not replace the opened saved attempt');
  await w.importFile(photo);
  assert.equal(calls.filter(([path,options])=>path.endsWith('/jobs')&&options?.method==='POST').length,1,
    'navigation and polling must never resubmit the generation');
});
