import test from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {ViewTable,Bench,ReadinessConsole} from '../src/LivePages.tsx';
import * as livePages from '../src/LivePages.tsx';
import {workingThumbnails,TomatoScores} from '../src/components.tsx';
import { LiveSession, requireResult, requireReadiness, ApiError, createApi,prepareImage } from '../src/live.ts';
import type {DemoResult,Task} from '../src/live.ts';

export const command = 'b'.repeat(32), sha = 'a'.repeat(64);
export const readiness = () => ({ schema: 'leaflab_demo_readiness_v1', default_task_id: 'tomato', tasks:
  ['tomato', 'flowers'].map(task_id => ({task_id, display_name: task_id, ready: true, status: 'available_unverified',
    reason: 'Metadata only', model_id: task_id + '-model', class_count: task_id === 'flowers' ? 102 : 3})) });
export function result(task:Task = 'flowers', id = command, hash = sha):DemoResult {
  const p = task === 'flowers' ? Array.from({length:102}, (_, i) => i === 0 ? .5 : .5 / 101) : [.6,.3,.1];
  const bytes = new Uint8Array(24); bytes.set([137,80,78,71,13,10,26,10]); bytes.set([73,72,68,82],12);
  new DataView(bytes.buffer).setUint32(16,224); new DataView(bytes.buffer).setUint32(20,224);
  return { schema:'leaflab_demo_prediction_v1', origin:'live_inference', request_id:id, task_id:task,
    input:{sha256:hash,width:640,height:480}, prediction:{class_id:0,label:task === 'flowers' ? 'class_0' : 'early_blight',display_name:null,probabilities:p},
    branches:task === 'flowers' ? {overview_probabilities:p,detail_probabilities:p,overview_logits:p.map(Math.log),detail_logits:p.map(Math.log),unavailable_reason:null}
      : {overview_probabilities:null,detail_probabilities:null,unavailable_reason:'Not exposed by this adapter.'},
    views:task === 'flowers' ? Array.from({length:10},(_,i)=>({id:id+':'+i,index:i,kind:i===0?'overview':'detail',
      bounds:i===0?[0,0,640,480]:[(i-1)%3*160,Math.floor((i-1)/3)*120,(i-1)%3*160+320,Math.floor((i-1)/3)*120+240],
      width:224,height:224,mime:'image/png',data_base64:btoa(String.fromCharCode(...bytes)),origin:'live_preprocessing',rgb_sha256:sha})) : [],
    model:{id:task+'-model',checkpoint_sha256:sha},runtime:{device:'cpu',dtype:'float32',threads:2,python:'3.11.15',torch:'2.11.0'},
    timing:{total_seconds:1.2,scope:'Synthetic test only'},execution:{student_forward_calls:1,teacher_forward_calls:0,controller_calls:0},
    uncertainty:{status:'not_calibrated',score_semantics:'uncalibrated_closed_set'},limitations:['Uncalibrated closed-set scores']};
}
const binding = {taskId:'flowers',commandId:command,inputSha256:sha,modelId:'flowers-model'} as const;
// Existing Flowers fixtures opt into Flowers; clean production sessions default Tomato.
function flowerSession(...args:ConstructorParameters<typeof LiveSession>){const session=new LiveSession(...args);session.setTask('flowers');return session;}
const image = {name:'synthetic.png',mime:'image/png',encoded:'eA==',sha256:sha,preview:'data:image/png;base64,eA==',bytes:1};
test('readiness retains Tomato metadata; session starts Tomato without inference', async () => {
  const calls:string[]=[]; const session = new LiveSession(async path => {calls.push(path);return readiness();});
  assert.equal(session.snapshot.task,'tomato'); await session.check();
  assert.equal(session.snapshot.readiness?.default_task_id,'tomato'); assert.deepEqual(calls,['/api/demo/readiness']);
  assert.equal(requireReadiness(readiness()).tasks.length,2);
});
test('canonical ten returned images and exact branches survive without rewriting', () => {
  const value = result(); assert.equal(requireResult(value,binding),value);
  assert.equal(value.views.length,10); assert.deepEqual(value.prediction.probabilities,value.branches.overview_probabilities);
});
test('identity, task, SHA, model, argmax, view identity and geometry fail closed', () => {
  for (const mutate of [(v:any)=>v.request_id='c'.repeat(32),(v:any)=>v.input.sha256='d'.repeat(64),
    (v:any)=>v.task_id='tomato',(v:any)=>v.model.id='other',(v:any)=>v.prediction.class_id=1,
    (v:any)=>v.views[1].id='other',(v:any)=>v.views[1].bounds[2]++,(v:any)=>v.views[1].width=225,
    (v:any)=>v.branches.detail_probabilities[0]=.6]) {
    const value=structuredClone(result()); mutate(value); assert.throws(()=>requireResult(value,binding));
  }
});
test('Tomato cannot acquire Flowers views or branch vectors', () => {
  const value = result('tomato'); const b={...binding,taskId:'tomato',modelId:'tomato-model'} as const;
  assert.equal(requireResult(value,b),value); value.views=result().views; assert.throws(()=>requireResult(value,b));
});
test('uncertain POST retries deliberately with same command, bytes, task and no automatic resend', async () => {
  const bodies:any[]=[]; let first=true;
  const session=flowerSession(async (path,body)=>{if(!body)return readiness(); bodies.push(body);
    if(first){first=false;throw new ApiError('Connection lost',undefined,true);}
    return {id:command,task_id:'flowers',status:'completed',result:result()};},()=>command);
  await session.check(); session.selectPrepared(image); await session.submit();
  assert.equal(session.snapshot.attempts[0].phase,'uncertain'); assert.equal(bodies.length,1);
  await session.retry(); assert.deepEqual(bodies[0],bodies[1]); assert.equal(session.current()?.phase,'completed');
  assert.deepEqual(Object.keys(bodies[0]).sort(),['command_id','data_base64','task_id']);
});
test('late result stays on its captured task/input while the pending selection changes', async () => {
  let release!:(v:any)=>void; const session=flowerSession(async(_p,body)=>body?new Promise(r=>release=r):readiness(),()=>command);
  await session.check(); session.selectPrepared(image); const pending=session.submit(); session.setTask('tomato');
  release({id:command,task_id:'flowers',status:'completed',result:result()}); await pending;
  assert.equal(session.current(),undefined); assert.equal(session.snapshot.attempts[0].result?.task_id,'flowers');
  assert.equal(session.snapshot.task,'tomato');
});
test('returning to a known active context restores its original task and bytes',async()=>{
  const session=flowerSession(async(_p,body)=>body?{id:command,task_id:'flowers',status:'running'}:readiness(),()=>command);
  await session.check();session.selectPrepared(image);await session.submit();session.setTask('tomato');session.selectPrepared({...image,sha256:'c'.repeat(64)});
  session.restoreAttempt(command);assert.equal(session.snapshot.task,'flowers');assert.equal(session.snapshot.image?.sha256,sha);assert.equal(session.current()?.command,command);
});
test('terminal failure gets a new command only on deliberate new attempt', async () => {
  let n=0; const bodies:any[]=[]; const session=flowerSession(async(_p,body)=>{
    if(!body)return readiness();bodies.push(body);return {id:body.command_id,task_id:'flowers',status:'failed',error:'Worker refused'};
  },()=>String(++n).repeat(32)); await session.check(); session.selectPrepared(image);await session.submit();await session.submit();
  assert.notEqual(bodies[0].command_id,bodies[1].command_id);
});
test('one known active worker blocks another submit; failed polling retains known ID', async () => {
  let n=0;const session=flowerSession(async(path,body)=>{if(path.endsWith('readiness'))return readiness();
    if(body){n++;return {id:command,task_id:'flowers',status:'running'};}throw new ApiError('Lost',undefined,true);},()=>command);
  await session.check();session.selectPrepared(image);await session.submit();await session.submit();assert.equal(n,1);
  await session.poll();assert.equal(session.snapshot.attempts[0].jobId,command);assert.equal(session.snapshot.attempts[0].phase,'interrupted');
});
test('API disallows non-local paths and retains same-origin transport without raw exceptions', async () => {
  let options:any;const api=createApi(async(_p,opts)=>{options=opts;return new Response('{}');});
  await api('/api/demo/readiness');assert.equal(options.credentials,'same-origin');
  await assert.rejects(()=>api('https://external.example/api/'));await assert.rejects(()=>api('/api/../private'));
  const bad=createApi(async()=>{throw Error('SECRET');});await assert.rejects(()=>bad('/api/demo/readiness'),e=>!String(e).includes('SECRET'));
});
test('completed Flowers View Table displays the ten exact returned bitmaps and the three fixed vectors',async()=>{
  const value=result();const session=flowerSession(async(_p,body)=>body?{id:command,task_id:'flowers',status:'completed',result:value}:readiness(),()=>command);
  await session.check();session.selectPrepared(image);await session.submit();
  const html=renderToStaticMarkup(createElement(ViewTable,{route:'/bench/jobs/'+command+'/views',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session,jobId:command}));
  assert.equal((html.match(/class="view-plate /g)||[]).length,10);
  assert.equal((html.match(/alt="Actual (overview|detail) input/g)||[]).length,10);
  assert.ok(html.includes(value.views[7].data_base64));assert.ok(html.includes('Pooled details'));assert.ok(html.includes('Final mixture'));
  assert.ok(html.includes('0.5000'));assert.ok(html.includes('not saliency or disease masks'));assert.ok(!html.includes('per-crop prediction'));
  assert.equal(session.snapshot.attempts[0].result,value);
});
test('completed Tomato Bench and View Table retain final-score-only absence',async()=>{
  const value=result('tomato');const session=flowerSession(async(_p,body)=>body?{id:command,task_id:'tomato',status:'completed',result:value}:readiness(),()=>command);
  await session.check();session.setTask('tomato');session.selectPrepared(image);await session.submit();
  const p={route:'/bench',query:new URLSearchParams('task=tomato'),navigate:()=>{},onReceipt:()=>{},session};
  const html=renderToStaticMarkup(createElement(Bench,p))+renderToStaticMarkup(createElement(ViewTable,{...p,jobId:command}));
  assert.match(html,/Not exposed by this adapter/);assert.ok(!html.includes('view-plate'));assert.ok(!html.includes('Inspect inputs'));
});
test('unknown retained-job recovery exposes returned inputs but never fabricates original bytes',async()=>{
  let calls=0;const session=flowerSession(async path=>{calls++;assert.equal(path,'/api/demo/jobs/'+command);return {id:command,task_id:'flowers',status:'completed',result:result()};});
  await session.recover(command);assert.equal(session.snapshot.image,undefined);assert.equal(calls,1);
  const html=renderToStaticMarkup(createElement(ViewTable,{route:'/bench/jobs/'+command+'/views',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session,jobId:command}));
  assert.match(html,/Original preview unavailable in this session/);assert.equal((html.match(/class="view-plate /g)||[]).length,10);
});
test('a lightweight older known job may recover its exact retained result without POST or new inference',async()=>{
  let calls=0;const session=flowerSession(async(path,body)=>{assert.equal(body,undefined);calls++;assert.equal(path,'/api/demo/jobs/'+command);return {id:command,task_id:'flowers',status:'completed',result:result()};});
  session.snapshot={...session.snapshot,attempts:[{command,task:'flowers',sha256:sha,phase:'completed',submitted:0,jobId:command}]};
  await session.recover(command);assert.equal(calls,1);assert.equal(session.snapshot.attempts.length,1);assert.equal(session.snapshot.attempts[0].result?.request_id,command);
});
test('working-strip thumbnails use held original and returned inputs only; stale input results are excluded',()=>{
  const v=result();const thumbs=workingThumbnails(image,v);assert.equal(thumbs.length,3);assert.equal(thumbs[0].src,image.preview);
  assert.equal(thumbs[1].src,'data:image/png;base64,'+v.views[1].data_base64);assert.match(thumbs[1].label,/returned detail/);
  assert.equal(workingThumbnails({...image,sha256:'f'.repeat(64)},v).length,1);
  assert.equal(workingThumbnails(undefined,undefined).length,0);
});
test('Readiness separates no known active job from the last completed actual task inference',async()=>{
  const session=flowerSession(async(_p,body)=>body?{id:command,task_id:'tomato',status:'completed',result:result('tomato')}:readiness(),()=>command);
  await session.check();session.setTask('tomato');session.selectPrepared(image);await session.submit();
  const html=renderToStaticMarkup(createElement(ReadinessConsole,{route:'/system',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session}));
  assert.match(html,/No known active job/);assert.match(html,/Last completed job/);assert.match(html,/Last actual inference in this page/);
  assert.ok(html.includes(command));assert.ok(!html.includes('No job is known to this page'));
  assert.ok(html.includes('Available to attempt'));assert.ok(html.includes('completed'));
});
test('confirmed known-job 404 is terminal unavailable, but only an explicit new attempt sends again',async()=>{
  let posts=0,ordinal=0;const session=flowerSession(async(path,body)=>{
    if(path.endsWith('readiness'))return readiness();
    if(body){posts++;return {id:body.command_id,task_id:'flowers',status:'running'};}
    throw new ApiError('Demo analysis not found.',404);
  },()=>ordinal++===0?command:'c'.repeat(32));
  await session.check();session.selectPrepared(image);await session.submit();await session.poll();
  assert.equal(session.current()?.phase,'unavailable');assert.equal(session.busy(),false);assert.equal(posts,1);
  await session.submit();assert.equal(posts,2);assert.equal(session.current()?.command,'c'.repeat(32));
});

// Composition-pass fixtures are generated bytes, never real image/model data.
const reattachFile=()=>new File([new Uint8Array([137,80,78,71,1,2,3,4])],'generated.png',{type:'image/png'});
test('ordinary same-session route consumers already retain the original above Bench and View Table',async()=>{
  const session=flowerSession(async(_p,body)=>body?{id:command,task_id:'flowers',status:'completed',result:result()}:readiness(),()=>command);
  await session.check();session.selectPrepared(image);await session.submit();
  assert.equal(session.snapshot.attempts[0].image,image);
  const pageProps={route:'/bench/jobs/'+command+'/views',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session};
  renderToStaticMarkup(createElement(ViewTable,{...pageProps,jobId:command}));
  assert.equal(session.snapshot.attempts[0].image,image);
});
test('recovering a known result-less entry preserves its exact held original rather than replacing it',async()=>{
  const session=flowerSession(async()=>({id:command,task_id:'flowers',status:'completed',result:result()}));
  session.snapshot={...session.snapshot,attempts:[{command,task:'flowers',sha256:sha,phase:'completed',submitted:0,jobId:command,image}]};
  await session.recover(command);assert.equal(session.snapshot.attempts[0].image,image);
});
test('recovery refuses a changed known input identity and does not overwrite the held original',async()=>{
  const session=flowerSession(async()=>({id:command,task_id:'flowers',status:'completed',result:result('flowers',command,'c'.repeat(64))}));
  session.snapshot={...session.snapshot,attempts:[{command,task:'flowers',sha256:sha,phase:'completed',submitted:0,jobId:command,image}]};
  await assert.rejects(()=>session.recover(command));assert.equal(session.snapshot.attempts[0].image,image);
});
test('previous completed original survives the next active attempt and pending upload cannot replace it',async()=>{
  let ordinal=0;const session=flowerSession(async(path,body)=>!body?readiness():{id:body.command_id,task_id:'flowers',status:body.command_id===command?'completed':'running',...(body.command_id===command?{result:result()}: {})},()=>ordinal++===0?command:'c'.repeat(32));
  await session.check();session.selectPrepared(image);await session.submit();
  session.selectPrepared({...image,name:'B.png',sha256:'c'.repeat(64)});await session.submit();
  session.selectPrepared({...image,name:'C.png',sha256:'d'.repeat(64)});
  assert.equal(session.snapshot.attempts.find(a=>a.command===command)?.image,image);
  assert.equal(session.snapshot.attempts.find(a=>a.command===command)?.result?.input.sha256,sha);
});
test('reattachment verifies exact bytes and restores only the chosen attempt without any API operation',async()=>{
  const file=reattachFile(),prepared=await prepareImage(file);let calls=0;
  const session=flowerSession(async(_p,body)=>{assert.equal(body,undefined);calls++;return {id:command,task_id:'flowers',status:'completed',result:result('flowers',command,prepared.sha256)};});
  await session.recover(command);session.focusAttempt(command);const before=session.snapshot.attempts[0].result;
  await session.reattachOriginal(command,file);
  assert.equal(calls,1);assert.equal(session.snapshot.attempts[0].image?.sha256,prepared.sha256);assert.equal(session.snapshot.image,undefined);
  assert.equal(session.snapshot.attempts[0].result,before);assert.equal(session.snapshot.task,'flowers');
});
test('wrong reattachment bytes leave the retained result and pending selection untouched',async()=>{
  const session=flowerSession(async()=>({id:command,task_id:'flowers',status:'completed',result:result()}));
  await session.recover(command);session.focusAttempt(command);session.selectPrepared(image);
  const before=session.snapshot.attempts[0].result;
  await assert.rejects(()=>session.reattachOriginal(command,reattachFile()),/match/i);
  assert.equal(session.snapshot.attempts[0].image,undefined);assert.equal(session.snapshot.image,image);assert.equal(session.snapshot.attempts[0].result,before);
});
test('reattachment completing after a task/context change cannot publish stale file resources',async()=>{
  const file=reattachFile(),prepared=await prepareImage(file);let release!:(v:ArrayBuffer)=>void;
  const session=flowerSession(async()=>({id:command,task_id:'flowers',status:'completed',result:result('flowers',command,prepared.sha256)}));
  await session.recover(command);session.focusAttempt(command);
  const delayed={name:file.name,type:file.type,size:file.size,arrayBuffer:()=>new Promise<ArrayBuffer>(r=>release=r)} as File;
  const pending=session.reattachOriginal(command,delayed);session.setTask('tomato');session.focusAttempt(undefined);release(await file.arrayBuffer());
  await assert.rejects(()=>pending,/changed|no longer/i);assert.equal(session.snapshot.attempts[0].image,undefined);assert.equal(session.snapshot.task,'tomato');
});
test('resource lifetime is bounded: only two heavy attempts plus one pending input, never a 16-photo gallery',async()=>{
  let ordinal=0;const session=flowerSession(async(path,body)=>!body?readiness():{id:body.command_id,task_id:'flowers',status:'completed',result:result('flowers',body.command_id)},()=>String(++ordinal).padStart(32,'0'));
  await session.check();for(let i=0;i<8;i++) {session.selectPrepared({...image,name:'generated-'+i});await session.submit();assert.ok(session.snapshot.attempts.filter(a=>a.image||a.result).length<=2);}
  assert.equal(session.snapshot.attempts.length,8);assert.equal(session.snapshot.attempts.at(-1)?.image?.name,'generated-7');
  assert.equal(session.snapshot.attempts.at(-2)?.image?.name,'generated-6');assert.equal(session.snapshot.attempts[0].image,undefined);
});
test('captured-only reload uses its returned overview as the work object, not an empty original panel',async()=>{
  const session=flowerSession(async()=>({id:command,task_id:'flowers',status:'completed',result:result()}));await session.recover(command);
  const html=renderToStaticMarkup(createElement(ViewTable,{route:'/bench/jobs/'+command+'/views',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session,jobId:command}));
  assert.match(html,/Captured overview/);assert.match(html,/Reattach original/);assert.ok(!html.includes('class="missing-original"'));
  assert.equal((html.match(/class="view-plate /g)||[]).length,10);assert.match(html,/Input details/);
});
test('view and class inspection survive the receipt round trip without modifying scientific output',async()=>{
  const session=flowerSession(async()=>({id:command,task_id:'flowers',status:'completed',result:result()}));await session.recover(command);
  const before=JSON.stringify(session.snapshot.attempts[0].result);session.setInspection(command,{viewIndex:5,classIndex:7});
  session.focusAttempt(command);session.focusAttempt(undefined);session.focusAttempt(command);
  const html=renderToStaticMarkup(createElement(ViewTable,{route:'/bench/jobs/'+command+'/views',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session,jobId:command}));
  assert.equal(session.snapshot.attempts[0].viewIndex,5);assert.equal(session.snapshot.attempts[0].classIndex,7);assert.equal(JSON.stringify(session.snapshot.attempts[0].result),before);
  assert.match(html,/Detail 05 · captured input/);assert.throws(()=>session.setInspection(command,{viewIndex:10}));
});
test('Bench leads with the bound result and keeps implementation identity plus full JSON behind deliberate inspection',()=>{
  const session=flowerSession(async()=>{throw Error('No API in presentation test');}),value=result(),before=JSON.stringify(value);
  session.snapshot={...session.snapshot,image,readiness:requireReadiness(readiness()),attempts:[{command,task:'flowers',sha256:sha,phase:'completed',submitted:0,result:value,image}]};
  const html=renderToStaticMarkup(createElement(Bench,{route:'/bench',query:new URLSearchParams('task=flowers'),navigate:()=>{},onReceipt:()=>{},session}));
  assert.match(html,/class="bench-result"/);assert.ok(html.indexOf('Class ranking')<html.indexOf('Model and request details'));
  assert.match(html,/<details class="bench-record-details"><summary>Model and request details<\/summary>[\s\S]*flowers-model[\s\S]*Download original result JSON/);
  assert.ok(html.indexOf('Inspect inputs')<html.indexOf('Model and request details'));assert.match(html,/Run specimen again/);
  assert.match(html,/Uncalibrated closed-set scores/);assert.equal(JSON.stringify(value),before);
});
test('completed live docket keeps rerun in the title actions and exact-vector access before technical details',()=>{
  for(const task of ['tomato','flowers'] as const){
    let calls=0;const session=new LiveSession(async()=>{calls++;throw Error('No presentation request');}),value=result(task),before=JSON.stringify(value);
    session.setTask(task);session.snapshot={...session.snapshot,image,readiness:requireReadiness(readiness()),attempts:[{command,task,sha256:sha,phase:'completed',submitted:0,result:value,image}]};
    const html=renderToStaticMarkup(createElement(Bench,{route:'/'+task+'/live/jobs/'+command,jobId:command,query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session}));
    const header=html.match(/<header class="observe-heading">([\s\S]*?)<\/header>/)?.[1]||'';
    assert.match(header,/class="header-run"/);assert.match(header,/Run again/);
    assert.match(html,/class="result-timing"[^>]*aria-label="Recorded execution total runtime/);
    assert.match(html,/class="live-announcement sr-only"/);
    if(task==='flowers')assert.ok(html.indexOf('All 102 classes')<html.indexOf('Model and request details'));
    assert.equal(JSON.stringify(value),before);assert.equal(calls,0);
  }
});
test('captured input caption separates the returned size from the provenance word',()=>{
  const session=flowerSession(async()=>{throw Error('No presentation request');}),value=result();
  session.snapshot={...session.snapshot,image,attempts:[{command,task:'flowers',sha256:sha,phase:'completed',submitted:0,result:value,image}]};
  const html=renderToStaticMarkup(createElement(Bench,{route:'/flowers/live',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session}));
  assert.match(html,/Nine details · returned 224px inputs, not attention/);assert.ok(!html.includes('returned224px'));
});
test('near-tied Tomato values retain canonical order/raw geometry and reserve the Highest slot in every lane',()=>{
  const value=result('tomato');value.prediction={...value.prediction,class_id:1,label:'late_blight',probabilities:[.4988,.5012,0]};
  const before=JSON.stringify(value),html=renderToStaticMarkup(createElement(TomatoScores,{result:value}));
  assert.equal((html.match(/class="highest-label"/g)||[]).length,3);assert.equal((html.match(/>Highest</g)||[]).length,1);
  assert.ok(html.indexOf('data-disease-lane="early_blight"')<html.indexOf('data-disease-lane="late_blight"'));
  assert.ok(html.indexOf('data-disease-lane="late_blight"')<html.indexOf('data-disease-lane="leaf_mold"'));
  assert.match(html,/class="disease-lane is-highest"[^>]*data-disease-lane="late_blight"/);
  assert.equal((html.match(/viewBox="0 0 300 12"/g)||[]).length,3);
  const bars=[...html.matchAll(/<rect width="([^"]+)" height="12" class="rail-value"/g)].map(match=>Number(match[1]));
  assert.deepEqual(bars,value.prediction.probabilities.map(probability=>probability*300));
  assert.ok(bars[0]<bars[1]);assert.match(html,/49.88%/);assert.match(html,/50.12%/);assert.equal(JSON.stringify(value),before);
});
test('Readiness places actual known attempt state before technical checks and never infers worker absence',()=>{
  const session=flowerSession(async()=>{throw Error('No API in presentation test');});
  session.snapshot={...session.snapshot,attempts:[{command,task:'tomato',sha256:sha,phase:'interrupted',submitted:0}]};
  const html=renderToStaticMarkup(createElement(ReadinessConsole,{route:'/system',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session}));
  assert.match(html,/Can this session run\?/);assert.match(html,/class="known-job-summary"/);
  assert.ok(html.indexOf('Known attempt')<html.indexOf('Technical details'));assert.match(html,/interrupted/);
  assert.match(html,/not active-job discovery/);assert.match(html,/Return to known specimen/);
});
test('task pending selections are separate, bounded and restore without navigation inference',()=>{
  const calls:string[]=[],session=new LiveSession(async path=>{calls.push(path);return readiness();});
  assert.equal(session.snapshot.task,'tomato');
  const tomato={...image,name:'tomato-test.png'},flower={...image,name:'flower-test.png',sha256:'c'.repeat(64)};
  session.selectPrepared(tomato);session.setTask('flowers');assert.equal(session.snapshot.image,undefined);
  session.selectPrepared(flower);session.setTask('tomato');assert.equal(session.snapshot.image,tomato);
  session.setTask('flowers');assert.equal(session.snapshot.image,flower);
  for(let i=0;i<20;i++)session.selectPrepared({...flower,name:'replacement-'+i});
  assert.equal(Object.keys(session.snapshot.pending??{}).length,2);assert.deepEqual(calls,[]);
});
test('Tomato bench has its own three canonical lanes, no captured shelf, and an honest result-only recovery',()=>{
  const session=new LiveSession(async()=>{throw Error('No navigation inference');}),value=result('tomato');
  session.snapshot={...session.snapshot,attempts:[{command,task:'tomato',sha256:sha,phase:'completed',submitted:0,result:value}]};
  session.setTask('flowers');session.selectPrepared({...image,name:'unrelated-flower.png',sha256:'c'.repeat(64)});
  const before=JSON.stringify(value),html=renderToStaticMarkup(createElement(Bench,{route:'/bench/jobs/'+command,query:new URLSearchParams('task=flowers'),navigate:()=>{},onReceipt:()=>{},session,jobId:command}));
  assert.match(html,/tomato-bench result-only/);assert.match(html,/Read the leaf/);assert.match(html,/Original not held in this session/);assert.match(html,/Reattach original/);
  assert.ok(!html.includes('unrelated-flower'));assert.ok(!html.includes('class="optical-stage"'));assert.ok(!html.includes('Inspect inputs'));
  assert.ok(html.indexOf('Early blight')<html.indexOf('Late blight'));assert.ok(html.indexOf('Late blight')<html.indexOf('Leaf mold'));
  assert.equal((html.match(/data-disease-lane=/g)||[]).length,3);assert.equal((html.match(/>Highest</g)||[]).length,1);
  assert.match(html,/0.6000|60.00%/);assert.equal(JSON.stringify(value),before);
});
test('Flowers bench contains its bound original and all ten actual inputs, but pending replacement has no borrowed score or crops',()=>{
  const session=flowerSession(async()=>{throw Error('No inference in layout test');}),value=result();
  session.snapshot={...session.snapshot,image,attempts:[{command,task:'flowers',sha256:sha,phase:'completed',submitted:0,result:value,image}]};
  const props={route:'/bench',query:new URLSearchParams('task=flowers'),navigate:()=>{},onReceipt:()=>{},session};
  const html=renderToStaticMarkup(createElement(Bench,props));assert.match(html,/flowers-bench/);assert.match(html,/flowers-capture/);
  assert.equal((html.match(/data-captured-index=/g)||[]).length,10);assert.equal((html.match(/<img/g)||[]).length,11);
  assert.match(html,/Captured overview/);assert.match(html,/Inspect inputs/);assert.match(html,/Open teaching evidence/);
  session.selectPrepared({...image,name:'replacement-B.png',sha256:'c'.repeat(64)});
  const pending=renderToStaticMarkup(createElement(Bench,props));assert.equal((pending.match(/data-captured-index=/g)||[]).length,0);
  assert.match(pending,/Captured inputs appear after a completed run/);assert.ok(!pending.includes('class_0'));
});
test('Tomato empty slots do not create numeric scores and failed known jobs do not borrow a pending result',()=>{
  const session=new LiveSession(async()=>{throw Error('No implicit request');});
  const props={route:'/bench',query:new URLSearchParams('task=tomato'),navigate:()=>{},onReceipt:()=>{},session};
  const empty=renderToStaticMarkup(createElement(Bench,props));assert.equal((empty.match(/data-disease-lane=/g)||[]).length,3);
  assert.match(empty,/has no healthy or unknown class/);assert.ok(!empty.includes('>Highest<'));assert.match(empty,/Open the outcome board/);
  session.snapshot={...session.snapshot,attempts:[{command,task:'tomato',sha256:sha,phase:'unavailable',submitted:0,error:'Expired synthetic job'}]};
  const failed=renderToStaticMarkup(createElement(Bench,{...props,route:'/bench/jobs/'+command,jobId:command}));assert.match(failed,/Expired synthetic job/);
  assert.ok(!failed.includes('>Highest<'));assert.match(failed,/Open Tomato/);assert.match(failed,/Open Flowers/);
});
test('dedicated Flowers inspector retains returned bounds with explicit Fit/native controls and row-wise keyboard targets',()=>{
  assert.equal(typeof livePages.capturedInputIndex,'function');
  assert.equal(livePages.capturedInputIndex(5,'Home'),4);assert.equal(livePages.capturedInputIndex(5,'End'),6);
  assert.equal(livePages.capturedInputIndex(0,'ArrowDown'),1);assert.equal(livePages.capturedInputIndex(9,'ArrowDown'),9);
  assert.equal(livePages.capturedInputIndex(5,'Tab'),undefined);
  const session=flowerSession(async()=>{throw Error('No model request');}),value=result();
  session.snapshot={...session.snapshot,attempts:[{command,task:'flowers',sha256:sha,phase:'completed',submitted:0,result:value,image,viewIndex:5}]};
  const page=renderToStaticMarkup(createElement(ViewTable,{route:'/bench/jobs/'+command+'/views',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},session,jobId:command}));
  assert.match(page,/Follow the view/);assert.match(page,/>Fit<\/button>/);assert.match(page,/>100%<\/button>/);
  assert.match(page,/viewBox="0 0 640 480"/);assert.match(page,/class="bounds-overlay" x="160" y="120" width="320" height="240"/);
  assert.match(page,/Detail 05 · captured input/);assert.match(page,/50.00%/);
});
