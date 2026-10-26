// Independent synthetic public-interface contracts. No server, browser or model.
import test from 'node:test';
import assert from 'node:assert/strict';
import {LiveSession,prepareImage,requireResult} from '../src/live';
import type {DemoResult,PreparedImage} from '../src/live';
import {parseRoute,routeScope,modeDestination,receiptContextPath} from '../src/navigation';
import {validateContactDetails,tomatoRecordReceipt,tomatoSelectors,tomatoRecords} from '../src/evidence/tomato';
import {detailFixture} from './tomato-fixture';

const command='a'.repeat(32),hash='b'.repeat(64);
const imageA:PreparedImage={name:'synthetic-A.png',mime:'image/png',encoded:'QQ==',sha256:hash,preview:'data:image/png;base64,QQ==',bytes:1};
const imageB:PreparedImage={...imageA,name:'synthetic-B.png',encoded:'Qg==',sha256:'c'.repeat(64),preview:'data:image/png;base64,Qg=='};
const readiness=()=>({schema:'leaflab_demo_readiness_v1',default_task_id:'tomato',tasks:(['tomato','flowers'] as const).map(task_id=>({
  task_id,display_name:task_id,ready:true,status:'available_unverified',reason:'Synthetic test metadata',
  model_id:task_id+'-model',class_count:task_id==='tomato'?3:102,
}))});
function tomato(id=command,sha=hash):DemoResult {
  return {schema:'leaflab_demo_prediction_v1',origin:'live_inference',request_id:id,task_id:'tomato',
    input:{sha256:sha,width:320,height:192},prediction:{class_id:0,label:'early_blight',display_name:'Early blight',probabilities:[.5,.5,0]},
    model:{id:'tomato-model',checkpoint_sha256:hash},runtime:{device:'cpu',dtype:'float32',threads:2,python:'synthetic',torch:'synthetic'},
    timing:{total_seconds:0,scope:'Synthetic contract only; no inference.'},views:[],
    branches:{overview_probabilities:null,detail_probabilities:null,unavailable_reason:'Not exposed by accepted Tomato adapter.'},
    execution:{student_forward_calls:1,teacher_forward_calls:0,controller_calls:0},
    uncertainty:{status:'not_calibrated',score_semantics:'uncalibrated_closed_set'},limitations:['Synthetic transport fixture, not empirical output.']};
}

test('C joint retained state now enters neutral study home while explicit Flowers stays explicit',()=>{
  const blank=parseRoute('');assert.equal(blank.route,'/');assert.equal(blank.kind,'home');assert.equal(blank.query.size,0);
  assert.equal(parseRoute('#/bench?task=flowers').route,'/flowers/live');
});
test('C joint clean session starts Tomato without making an API call',()=>{
  let calls=0;const session=new LiveSession(async()=>{calls++;throw Error('No implicit request');});
  assert.equal(session.snapshot.task,'tomato');assert.equal(calls,0);assert.equal(session.snapshot.attempts.length,0);
});
test('C joint pending originals are task-local and restored without any API call',()=>{
  let calls=0;const session=new LiveSession(async()=>{calls++;throw Error('Navigation cannot invoke API');});
  session.setTask('tomato');session.selectPrepared(imageA);session.setTask('flowers');
  assert.equal(session.snapshot.image,undefined,'Tomato pending original must not become a Flowers input');
  session.selectPrepared(imageB);session.setTask('tomato');assert.equal(session.snapshot.image,imageA);
  session.setTask('flowers');assert.equal(session.snapshot.image,imageB);assert.equal(calls,0);
});
test('C joint immutable content authority defeats a conflicting remembered tab or selector',()=>{
  const flowers=new URLSearchParams('task=flowers');
  assert.equal(routeScope('/bench/jobs/'+command,flowers,{jobTask:'tomato'},'flowers'),'tomato');
  assert.equal(routeScope('/bench/jobs/'+command,flowers,{},'flowers'),'unknown');
  assert.equal(routeScope('/cases/correction',new URLSearchParams('task=tomato'),{},'tomato'),'flowers');
  assert.equal(routeScope('/record/study%3Atomato_case',flowers,{},'flowers'),'tomato');
  assert.equal(routeScope('/atlas',new URLSearchParams('task=all'),{},'tomato'),'all');
  assert.equal(routeScope('/atlas/history',flowers,{recordTask:'historical'},'tomato'),'historical');
  assert.equal(modeDestination('tomato','Compare'),'/tomato/chapters/application-comparison/outcomes');
  assert.equal(modeDestination('flowers','Compare'),'/flowers/cases');
});
test('C joint direct receipts return to the bound task result or exact source record',()=>{
  assert.equal(receiptContextPath('job:'+command,new URLSearchParams(),'tomato'),'/tomato/live/jobs/'+command);
  assert.equal(receiptContextPath('job:'+command,new URLSearchParams(),'flowers'),'/flowers/live/jobs/'+command+'/inputs');
  const path=receiptContextPath('tomato-record:canonical-id',new URLSearchParams('outcome=qwen-only&source=PlantSeg'),'tomato_three_disease');
  const [route,search]=path.split('?');assert.equal(route,'/tomato/chapters/application-comparison/outcomes');
  const query=new URLSearchParams(search);assert.equal(query.get('record'),'canonical-id');
  assert.equal(query.get('outcome'),'qwen-only');assert.equal(query.get('source'),'PlantSeg');assert.equal(query.get('records'),'open');
});
test('C joint record lookup uses original ID, keeps scope and does not mutate the whole audit',()=>{
  // Reuse A's data-only fixture, not an owner test/aggregation helper. Python
  // independently checks the real service against every canonical CSV row.
  const value=validateContactDetails(detailFixture()),before=JSON.stringify(value),audit=value.tomato.audit!;
  const rows=tomatoRecords(audit,tomatoSelectors(new URLSearchParams('outcome=compact-only&disease=leaf_mold')));
  assert.equal(rows.length,5);assert.equal(audit.records.length,138);
  const row=rows[0],receipt=tomatoRecordReceipt(value,row.id)!;
  assert.equal(receipt.id,'tomato-record:'+row.id);assert.equal(receipt.origin,'saved');
  assert.equal(receipt.task,'tomato_three_disease');assert.match(receipt.population,/138 exposed development/);
  assert.equal(receipt.data,row);assert.equal(receipt.source,audit.source);
  assert.match(receipt.summary!,/Photographs are not included/);
  assert.equal(tomatoRecordReceipt(value,row.alias),null);assert.equal(tomatoRecordReceipt(value,'../private'),null);
  assert.equal(JSON.stringify(value),before);
});
test('C joint malformed false audit is not silently reclassified as an absent adapter',()=>{
  const raw=detailFixture() as any;raw.tomato.audit=null;raw.tomato.sources=[];
  assert.equal(validateContactDetails(raw),raw,'Explicit absent adapter preserves valid aggregate detail');
  raw.tomato.audit=false;
  assert.throws(()=>validateContactDetails(raw));
});
test('C joint late Tomato result never answers pending Flowers or starts a second worker',async()=>{
  const posts:Record<string,string>[]=[];let release!:(value:unknown)=>void;
  const session=new LiveSession(async(path,body)=>{
    if(path.endsWith('readiness'))return readiness();
    assert.ok(body);posts.push(body);return new Promise(resolve=>release=resolve);
  },()=>command);
  await session.check();session.setTask('tomato');session.selectPrepared(imageA);const pending=session.submit();
  session.setTask('flowers');session.selectPrepared(imageB);await session.submit();assert.equal(posts.length,1);
  const value=tomato(),before=JSON.stringify(value);
  release({id:command,task_id:'tomato',status:'completed',result:value});await pending;
  assert.equal(session.snapshot.task,'flowers');assert.equal(session.snapshot.image,imageB);assert.equal(session.current(),undefined);
  const saved=session.snapshot.attempts.find(a=>a.command===command)!;
  assert.equal(saved.task,'tomato');assert.equal(saved.image,imageA);assert.equal(saved.result,value);
  assert.equal(JSON.stringify(value),before);assert.deepEqual(Object.keys(posts[0]).sort(),['command_id','data_base64','task_id']);
  assert.equal(posts[0].data_base64,imageA.encoded);assert.equal(posts[0].task_id,'tomato');
});
test('C joint Tomato canonical tie and missing instrumentation stay fail-closed',()=>{
  const binding={taskId:'tomato',commandId:command,inputSha256:hash,modelId:'tomato-model'} as const;
  const value=tomato();assert.equal(requireResult(value,binding),value);
  assert.deepEqual(value.prediction.probabilities,[.5,.5,0]);assert.equal(value.prediction.class_id,0);
  for(const mutate of [
    (v:DemoResult)=>{v.prediction.class_id=1;v.prediction.label='late_blight';},
    (v:DemoResult)=>{v.task_id='flowers';},
    (v:DemoResult)=>{v.input.sha256='d'.repeat(64);},
    (v:DemoResult)=>{v.views=[{} as any];},
    (v:DemoResult)=>{v.branches.overview_probabilities=[.5,.5,0];},
    (v:DemoResult)=>{v.prediction.label='healthy';},
  ]){const bad=structuredClone(value);mutate(bad);assert.throws(()=>requireResult(bad,binding));}
});
test('C joint exact-byte Tomato reattachment is GET-only and never changes pending Flowers',async()=>{
  const file=new File([new Uint8Array([1,2,3,4])],'synthetic-only.png',{type:'image/png'}),prepared=await prepareImage(file);
  const calls:string[]=[];const value=tomato(command,prepared.sha256),before=JSON.stringify(value);
  const session=new LiveSession(async(path,body)=>{assert.equal(body,undefined);calls.push(path);return {id:command,task_id:'tomato',status:'completed',result:value};});
  session.setTask('flowers');session.selectPrepared(imageB);session.setTask('tomato');
  await session.recover(command);session.focusAttempt(command);
  await session.reattachOriginal(command,file);
  assert.deepEqual(calls,['/api/demo/jobs/'+command]);assert.equal(session.snapshot.task,'tomato');
  assert.equal(session.snapshot.attempts.find(a=>a.command===command)?.image?.sha256,prepared.sha256);
  assert.equal(JSON.stringify(value),before);
  await assert.rejects(()=>session.reattachOriginal(command,new File(['wrong'],'wrong.png',{type:'image/png'})),/match/i);
  assert.equal(calls.length,1);assert.equal(JSON.stringify(value),before);
  session.setTask('flowers');assert.equal(session.snapshot.image,imageB);
});
