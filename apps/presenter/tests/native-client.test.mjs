import test from 'node:test';
import assert from 'node:assert/strict';
import {NativeClient,prepareNativeImage,MODEL_PINS} from '../native-client.js';
import {PresenterSession} from '../presenter-session.mjs';
// Only generated contract bytes. This test never opens a photograph or model.
const makeImage=()=>prepareNativeImage(new File(['generated contract bytes'],'synthetic.jpg',{type:'image/jpeg'}));
function demo(id,hash,width=64,height=64){const p=[.2,.7,.1],raw=new Uint8Array(24);raw.set([137,80,78,71,13,10,26,10]);raw.set([73,72,68,82],12);new DataView(raw.buffer).setUint32(16,224);new DataView(raw.buffer).setUint32(20,224);return {schema:'leaflab_demo_prediction_v1',origin:'live_inference',task_id:'tomato',request_id:id,input:{sha256:hash,width,height},prediction:{class_id:1,label:'late_blight',display_name:'Late blight',probabilities:p},model:MODEL_PINS.tomato,runtime:{device:'cpu',dtype:'float32',threads:2,python:'generated',torch:'generated'},execution:{student_forward_calls:1,teacher_forward_calls:0,controller_calls:0},uncertainty:{status:'not_calibrated',score_semantics:'uncalibrated_closed_set'},timing:{total_seconds:.1},limitations:['Synthetic contract only.'],branches:{overview_probabilities:p,detail_probabilities:p,overview_logits:p.map(Math.log),detail_logits:p.map(Math.log),unavailable_reason:null},views:Array.from({length:10},(_,i)=>({id:id+':'+i,index:i,kind:i===0?'overview':'detail',origin:'live_preprocessing',width:224,height:224,mime:'image/png',rgb_sha256:'d'.repeat(64),data_base64:btoa(String.fromCharCode(...raw)),bounds:i===0?[0,0,width,height]:[(i-1)%3*width/4,Math.floor((i-1)/3)*height/4,((i-1)%3+2)*width/4,(Math.floor((i-1)/3)+2)*height/4]}))};}
function result(id,image){return {schema:'leaflab_tomato_experiment_v1',origin:'live_inference',request_id:id,original:{sha256:image.sha256,width:64,height:64},region:null,input:{sha256:image.sha256,width:64,height:64,mime:image.mime,data_base64:image.encoded},demo_result:demo(id,image.sha256)};}
const ready=()=>({schema:'leaflab_demo_readiness_v1',default_task_id:'tomato',tasks:[{task_id:'tomato',model_id:MODEL_PINS.tomato.id,class_count:3,ready:true,status:'available_unverified',reason:'Generated metadata only'}]});

test('native construction is inert; original sends exact bytes and region:null to the existing experiment endpoint',async()=>{
 const old=globalThis.fetch,calls=[],image=await makeImage();let id;
 globalThis.fetch=async(path,options)=>{calls.push({path,options});if(path.endsWith('/readiness'))return Response.json(ready());const body=JSON.parse(options.body);id=body.command_id;return Response.json({id,task_id:'tomato',status:'completed',result:result(id,image)});};
 try{const client=new NativeClient();assert.equal(calls.length,0);const done=await client.run('tomato',image,{region:null});assert.equal(done.result.input.sha256,image.sha256);assert.equal(calls.length,2);assert.equal(calls[1].path,'/api/demo/tomato-experiments');assert.deepEqual(JSON.parse(calls[1].options.body),{command_id:id,data_base64:image.encoded,region:null});assert.equal(calls[1].options.credentials,'same-origin');}finally{globalThis.fetch=old;}
});
test('invalid completed response retains uncertainty and recovers only the same ID with GET, never another POST',async()=>{
 const old=globalThis.fetch,image=await makeImage(),calls=[];let known;
 globalThis.fetch=async(path,options)=>{calls.push({path,method:options.method});if(path.endsWith('/readiness'))return Response.json(ready());if(options.method==='POST'){known=JSON.parse(options.body).command_id;const bad=result(known,image);bad.demo_result.model={...MODEL_PINS.tomato,checkpoint_sha256:'f'.repeat(64)};return Response.json({id:known,task_id:'tomato',status:'completed',result:bad});}return Response.json({id:known,task_id:'tomato',status:'completed',result:result(known,image)});};
 try{const client=new NativeClient();await assert.rejects(()=>client.run('tomato',image,{region:null}),error=>error.recoverable===true);assert.equal(client.busy,true);assert.equal(client.request.id,known);await assert.rejects(()=>client.run('tomato',image,{region:null}));const done=await client.recover();assert.equal(done.requestId,known);assert.equal(calls.filter(c=>c.method==='POST').length,1);assert.equal(calls.at(-1).path,'/api/demo/tomato-experiments/'+known);assert.equal(client.busy,false);}finally{globalThis.fetch=old;}
});
test('unknown network acceptance keeps the generated ID and previous completion; no implicit saved output is returned',async()=>{
 const old=globalThis.fetch,image=await makeImage(),client=new NativeClient();let posts=0;
 globalThis.fetch=async(path,options)=>{if(path.endsWith('/readiness'))return Response.json(ready());posts++;throw new Error('Untrusted transport text must not be displayed');};
 try{await assert.rejects(()=>client.run('tomato',image,{region:null}),error=>error.recoverable===true&&!error.message.includes('Untrusted'));assert.equal(client.request.id.length,32);assert.equal(client.lastCompleted,null);assert.equal(posts,1);assert.equal(client.busy,true);}finally{globalThis.fetch=old;}
});

for(const status of [401,404,429,500,503])test(`accepted POST retains ownership through HTTP ${status} status-read failure`,async()=>{
 const old=globalThis.fetch,image=await makeImage(),calls=[];let known,completed=false;
 globalThis.fetch=async(path,options)=>{calls.push({path,method:options.method});if(path.endsWith('/readiness'))return Response.json(ready());if(options.method==='POST'){known=JSON.parse(options.body).command_id;return Response.json({id:known,task_id:'tomato',status:'queued'});}return completed?Response.json({id:known,task_id:'tomato',status:'completed',result:result(known,image)}):Response.json({error:'Generated status-read failure'},{status});};
 try{
  const client=new NativeClient(),session=new PresenterSession({client,checkReady:async()=>({ready:true,reason:'Generated only'})});
  const version=session.beginSelection('tomato');session.acceptSelection('tomato',version,{image,width:64,height:64,source:null});await session.check('tomato');
  await assert.rejects(()=>session.runOriginal(),error=>error.recoverable===true);
  assert.equal(session.getSnapshot().pending.requestId,known);assert.equal(session.busy,true);assert.equal(session.canRun('tomato','original'),false);
  await assert.rejects(()=>session.runOriginal());completed=true;await session.recover();
  assert.equal(session.getSnapshot().tomato.original.envelope.requestId,known);assert.equal(session.getSnapshot().pending,null);assert.equal(session.busy,false);
  assert.equal(calls.filter(x=>x.method==='POST').length,1);assert.equal(calls.at(-1).path,'/api/demo/tomato-experiments/'+known);
 }finally{globalThis.fetch=old;}
});

test('a POST HTTP error is not proof that its captured command was never accepted',async()=>{
 const old=globalThis.fetch,image=await makeImage(),calls=[];let known;
 globalThis.fetch=async(path,options)=>{calls.push({path,method:options.method});if(path.endsWith('/readiness'))return Response.json(ready());if(options.method==='POST'){known=JSON.parse(options.body).command_id;return Response.json({error:'Generated acceptance response lost'},{status:500});}return Response.json({id:known,task_id:'tomato',status:'completed',result:result(known,image)});};
 try{const client=new NativeClient();await assert.rejects(()=>client.run('tomato',image,{region:null}),error=>error.recoverable===true);assert.equal(client.busy,true);assert.equal(client.request.id,known);const done=await client.recover();assert.equal(done.requestId,known);assert.equal(calls.filter(x=>x.method==='POST').length,1);assert.equal(client.busy,false);}finally{globalThis.fetch=old;}
});

test('only a validated terminal failed job releases accepted-request ownership',async()=>{
 const old=globalThis.fetch,image=await makeImage();let known;
 globalThis.fetch=async(path,options)=>{if(path.endsWith('/readiness'))return Response.json(ready());if(options.method==='POST'){known=JSON.parse(options.body).command_id;return Response.json({id:known,task_id:'tomato',status:'queued'});}return Response.json({id:known,task_id:'tomato',status:'failed'});};
 try{const client=new NativeClient();await assert.rejects(()=>client.run('tomato',image,{region:null}),error=>!error.recoverable);assert.equal(client.request.id,known);assert.equal(client.request.status,'failed');assert.equal(client.busy,false);}finally{globalThis.fetch=old;}
});
