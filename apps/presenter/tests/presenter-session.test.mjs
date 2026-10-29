import test from 'node:test';
import assert from 'node:assert/strict';
import {PresenterSession} from '../presenter-session.mjs';
const id='a'.repeat(32),nextId='b'.repeat(32);
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
const candidate=(marker='a')=>({image:{name:'synthetic-'+marker+'.jpg',mime:'image/jpeg',bytes:1,encoded:'eA==',sha256:marker.repeat(64),preview:'data:image/jpeg;base64,eA=='},width:800,height:400,source:null});
function completion(task,input,region,requestId=id){
 const result=task==='flowers'?{schema:'leaflab_flower_guide_v1',task_id:task,origin:'live_inference',request_id:requestId,input:{sha256:input.sha256,width:800,height:400},models:{A:{prediction:{class_id:0,probabilities:[.7,.2,.1]}},B:{prediction:{class_id:1,probabilities:[.1,.8,.1]}}}}:{schema:'leaflab_tomato_experiment_v1',origin:'live_inference',request_id:requestId,original:{sha256:input.sha256,width:800,height:400},region,input:{sha256:region?'c'.repeat(64):input.sha256,width:region?region[2]-region[0]:800,height:region?region[3]-region[1]:400,mime:'image/png',data_base64:'eA=='},demo_result:{prediction:{class_id:1,probabilities:[.1,.8,.1]}}};
 return {task,requestId,inputSha256:input.sha256,image:input,result,mode:'live_inference',phase:'completed'};
}
function harness(run){const calls=[],client={busy:false,request:null,async run(task,image,options){calls.push({task,image,options});return run?run(task,image,options):completion(task,image,options.region);},async recover(){calls.push({recover:true});return completion(this.request.task,this.request.image,this.request.region,this.request.id);}};return {calls,client,session:new PresenterSession({client,checkReady:async()=>({ready:true,reason:'Generated metadata only',modelLoaded:false})})};}
function select(session,task,value=candidate()){const token=session.beginSelection(task);assert.equal(session.acceptSelection(task,token,value),true);}

test('construction, readiness, candidate selection, draft edits and explicit saved replay never run a model',async()=>{
 const {session,calls}=harness();assert.equal(calls.length,0);await session.check('tomato');select(session,'tomato');session.setDraft([100,50,300,200]);session.setReplay('tomato',true);session.setReplay('tomato',false);assert.equal(calls.length,0);assert.equal(session.getSnapshot().tomato.original,null);
});
test('a real original run pins its exact image; a crop requires that current baseline and separately sends frozen bounds',async()=>{
 const {session,calls}=harness();await session.check('tomato');select(session,'tomato');session.setDraft([100,50,300,200]);await assert.rejects(()=>session.runCrop(),/whole photograph/i);await session.runOriginal();const base=session.getSnapshot().tomato.original;
 await session.runCrop();assert.equal(calls.length,2);assert.equal(calls[0].options.region,null);assert.deepEqual(calls[1].options.region,[100,50,300,200]);assert.equal(calls[1].image,base.capture.candidate.image);assert.equal(session.getSnapshot().tomato.original,base);assert.equal(session.isCurrent('tomato','crop'),true);
 session.setDraft([200,100,450,300]);assert.equal(session.isCurrent('tomato','crop'),false);assert.equal(session.getSnapshot().tomato.crop.result.region[0],100);
});
test('one serial owner across tasks blocks a second POST; stale completions are held against their captured photo',async()=>{
 const pending=deferred(),{session,calls}=harness(()=>pending.promise);await session.check('tomato');await session.check('flowers');select(session,'tomato');const original=session.getSnapshot().tomato.candidate;const work=session.runOriginal();
 select(session,'flowers',candidate('b'));await assert.rejects(()=>session.compareFlowers(),/request/i);select(session,'tomato',candidate('b'));pending.resolve(completion('tomato',original.image,null));await work;
 assert.equal(calls.length,1);assert.equal(session.getSnapshot().tomato.original.capture.candidate,original);assert.equal(session.isCurrent('tomato','original'),false);assert.equal(session.getSnapshot().flowers.pair,null);
});
test('a changed crop during inference is a draft, not a new inferred answer; old bounds cannot mutate',async()=>{
 const pending=deferred(),{session,client}=harness();await session.check('tomato');select(session,'tomato');await session.runOriginal();session.setDraft([100,50,300,200]);const original=client.run;client.run=()=>pending.promise;const work=session.runCrop();session.setDraft([150,80,350,230]);pending.resolve(completion('tomato',session.getSnapshot().tomato.candidate.image,[100,50,300,200]));await work;
 assert.equal(session.isCurrent('tomato','crop'),false);assert.deepEqual(session.getSnapshot().tomato.draft,[150,80,350,230]);assert.deepEqual(session.getSnapshot().tomato.crop.capture.region,[100,50,300,200]);client.run=original;
});
test('uncertainty keeps the captured operation and ID; recovery uses GET-only client recovery, even after task/input changes',async()=>{
 const {session,client,calls}=harness(async(task,image,options)=>{client.request={id,task,image,region:options.region,status:'uncertain'};client.busy=true;options.onStatus({id,task,status:'uncertain'});throw Object.assign(new Error('Uncertain synthetic transport'),{recoverable:true});});
 await session.check('tomato');select(session,'tomato');await assert.rejects(()=>session.runOriginal());assert.equal(session.getSnapshot().pending.requestId,id);select(session,'tomato',candidate('b'));await assert.rejects(()=>session.runOriginal());await session.recover();assert.equal(calls.filter(call=>!call.recover).length,1);assert.equal(calls.at(-1).recover,true);assert.equal(session.isCurrent('tomato','original'),false);assert.equal(session.getSnapshot().tomato.original.envelope.requestId,id);
});
test('failed new input intent cannot run old bytes, and failed inference never changes replay mode or discards prior success',async()=>{
 const {session,client,calls}=harness();await session.check('tomato');select(session,'tomato');await session.runOriginal();const old=session.getSnapshot().tomato.original;const token=session.beginSelection('tomato');session.failSelection('tomato',token);await assert.rejects(()=>session.runOriginal());assert.equal(calls.length,1);assert.equal(session.getSnapshot().tomato.original,old);
 select(session,'tomato');client.run=async()=>{throw new Error('Synthetic failure');};await assert.rejects(()=>session.runOriginal());assert.equal(session.getSnapshot().tomato.replay,false);assert.equal(session.getSnapshot().tomato.original,old);
});
test('selection races are per-task and a late decode cannot replace a newer photo or assume an own-photo reference',()=>{
 const {session}=harness(),first=session.beginSelection('tomato'),second=session.beginSelection('tomato');assert.equal(session.acceptSelection('tomato',first,candidate()),false);session.acceptSelection('flowers',session.beginSelection('flowers'),candidate('b'));assert.equal(session.acceptSelection('tomato',second,candidate('c')),true);assert.equal(session.getSnapshot().tomato.candidate.source,null);assert.equal(session.getSnapshot().flowers.candidate.image.sha256,'b'.repeat(64));
});
test('request/task/original/region/dimension mismatch refuses admission and preserves the prior completion',async()=>{
 const {session,client}=harness();await session.check('tomato');select(session,'tomato');await session.runOriginal();const old=session.getSnapshot().tomato.original;
 for(const mutate of [d=>d.task='flowers',d=>d.inputSha256='f'.repeat(64),d=>d.result.original.width=700,d=>d.result.region=[0,0,200,200],d=>d.result.request_id=nextId]){client.run=async(task,image,options)=>{const done=completion(task,image,options.region);mutate(done);return done;};await assert.rejects(()=>session.runOriginal());assert.equal(session.getSnapshot().tomato.original,old);}
});
test('Flowers comparison is exactly one paired call with identical submitted bytes, no region and no replay fallback',async()=>{
 const {session,calls}=harness();await session.check('flowers');select(session,'flowers',candidate('b'));await session.compareFlowers();assert.equal(calls.length,1);assert.equal(calls[0].task,'flowers');assert.equal(calls[0].options.region,undefined);assert.equal(session.isCurrent('flowers','pair'),true);assert.equal(session.getSnapshot().flowers.replay,false);
});

test('a post-adapter display-binding mismatch with a known ID remains recoverable rather than allowing a fresh request',async()=>{
 const {session,client,calls}=harness(async(task,image,options)=>{client.request={id,task,image,region:options.region,status:'completed'};options.onStatus({id,task,status:'completed'});const done=completion(task,image,options.region);done.result.original.width=700;return done;});await session.check('tomato');select(session,'tomato');await assert.rejects(()=>session.runOriginal());assert.equal(session.getSnapshot().pending?.requestId,id);await assert.rejects(()=>session.runOriginal());assert.equal(calls.length,1);await session.recover();assert.equal(session.getSnapshot().tomato.original.envelope.requestId,id);
});
