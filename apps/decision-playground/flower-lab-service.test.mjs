import test from 'node:test';
import assert from 'node:assert/strict';
import {createClient, checkedReceipt, MODEL_PINS} from './flower-lab-service.mjs';

const source={id:'flowers-74',image:{sha256:'a'.repeat(64)}};
const request={case_id:source.id,kind:'original',bounds:null};
const vector=Array(102).fill(0);vector[1]=1;
const receipt=(id='1'.repeat(32),status='completed')=>({id,request,source_sha256:source.image.sha256,input_sha256:'b'.repeat(64),rgb_sha256:'c'.repeat(64),dimensions:[667,500],status,
 result:status==='completed'?{request_id:id,input:{sha256:'b'.repeat(64),width:667,height:500},execution:{teacher_forward_calls:0,student_forward_calls:2},models:Object.fromEntries(['A','B'].map(a=>[a,{model:MODEL_PINS[a],prediction:{class_id:1,probabilities:vector},branches:{overview_probabilities:vector,detail_probabilities:vector},views:Array.from({length:10},(_,index)=>({index,rgb_sha256:String(index).repeat(64),bounds:[0,0,667,500],width:224,height:224,mime:'image/png',data_base64:'YWJj'}))}]))}:undefined});
function harness(rows=[],{receiptFor=row=>row,ready=true,remaining=25,...capacity}={}){let saved=null,posts=0;const events=[];const fetcher=async(path,options={})=>{let body;if(path==='/workshop/state')body={cases:[source],rows,ready:{ready},remaining,...capacity};
 else if(path.startsWith('/workshop/jobs/')){const row=rows.find(x=>x.id===path.split('/').at(-1));if(!row)return {ok:false,status:404,json:async()=>({error:'missing'})};body=receiptFor(row);}
 else if(path==='/workshop/jobs'){posts++;const {command_id,...req}=JSON.parse(options.body);const row={...receipt(command_id),request:req};rows.push(row);body=row;}
 else throw new Error(path);return {ok:true,status:200,json:async()=>structuredClone(body)};};
 const client=createClient({fetcher,storage:{getItem:()=>saved,setItem:(_,x)=>saved=x},onChange:x=>events.push(x),pause:async()=>{}});return {client,events,posts:()=>posts,saved:()=>saved};}

test('rejects a response for different source, checkpoint, request or incomplete scores',()=>{assert.equal(checkedReceipt(receipt(),source,request).id,'1'.repeat(32));
 for(const mutate of [r=>r.source_sha256='d'.repeat(64),r=>r.result.models.B.model={...MODEL_PINS.B,id:'wrong'},r=>r.request={...request,kind:'crop'},r=>r.result.models.A.prediction={class_id:1,probabilities:[1]}]){const r=structuredClone(receipt());mutate(r);assert.throws(()=>checkedReceipt(r,source,request));}});
test('loading and executing an exact stored request never submits a model',async()=>{const h=harness([receipt()]);await h.client.refresh();await h.client.read(receipt().id);const result=await h.client.run([request],source);assert.equal(h.posts(),0);assert.equal(result.reused.length,1);assert.equal(h.client.pending,null);});
test('a saved Load that disappears on refresh never becomes an inference submission',async()=>{
 const rows=[receipt()],h=harness(rows);await h.client.refresh();rows.pop();
 const error=await h.client.run([request],source,{loadOnly:true}).then(()=>null,error=>error);
 assert.equal(h.posts(),0,'The user selected Load, so POST must be unreachable');
 assert.match(error?.message||'',/saved.*unavailable or changed.*no model/i);
 assert.equal(h.client.pending,null);
});
test('saved Load rejects a replacement owner or changed input bytes after refresh',async()=>{
 for(const replace of [()=>receipt('2'.repeat(32)),()=>changedInput(receipt())]){
  const rows=[receipt()],h=harness(rows);await h.client.refresh();rows[0]=replace();
  await assert.rejects(h.client.run([request],source,{loadOnly:true}),/saved.*unavailable or changed.*no model/i);
  assert.equal(h.posts(),0);assert.equal(h.client.records.size,0);
 }
});
function changedInput(row){const changed=structuredClone(row);changed.input_sha256=changed.result.input.sha256='d'.repeat(64);return changed;}
test('saved Load rejects a receipt whose verified bytes changed after the refreshed snapshot',async()=>{
 const h=harness([receipt()],{receiptFor:changedInput});await h.client.refresh();
 await assert.rejects(h.client.run([request],source,{loadOnly:true}),/saved.*unavailable or changed.*no model/i);
 assert.equal(h.posts(),0);assert.equal(h.client.records.size,0);assert.equal(h.client.pending,null);
});
test('saved Load does not announce success if its owner disappears during receipt verification',async()=>{
 const rows=[receipt()],h=harness(rows,{receiptFor:row=>{rows.pop();return row;}});
 await h.client.refresh();
 await assert.rejects(h.client.run([request],source,{loadOnly:true}),/saved.*unavailable or changed.*no model/i);
 assert.equal(h.posts(),0);assert.equal(h.client.pending,null);
});
test('an unchanged saved Load works even with no inference runtime or allowance',async()=>{
 const h=harness([receipt()],{ready:false,remaining:0});await h.client.refresh();
 const result=await h.client.run([request],source,{loadOnly:true});
 assert.deepEqual(result.reused,[receipt().id]);assert.deepEqual(result.computed,[]);
 assert.equal(h.posts(),0);assert.equal(h.client.pending,null);
});
test('explicit new request is submitted once and terminal receipt retained',async()=>{const h=harness();await h.client.refresh();await h.client.run([request],source);assert.equal(h.posts(),1);assert.equal(h.client.records.size,1);assert.equal(h.client.pending,null);});
test('uncapped local service can run a new input and still reuses exact completed inputs',async()=>{
 const h=harness([],{remaining:null,limit:null,used:160,run_policy:'local_unlimited'});
 await h.client.refresh();await h.client.run([request],source);
 assert.equal(h.posts(),1);assert.equal(h.client.records.size,1);
 await h.client.run([request],source);assert.equal(h.posts(),1);
});
test('lost admission response retains ID and prevents another run',async()=>{let posts=0;const h=harness();const c=createClient({fetcher:async(p,o)=>{if(o?.method==='POST'){posts++;throw new Error('connection lost');}return {ok:true,status:200,json:async()=>({cases:[source],rows:[],ready:{ready:true},remaining:25})};},storage:{getItem:()=>null,setItem(){}},pause:async()=>{}});await assert.rejects(()=>c.run([request],source),/connection lost/);assert.match(c.pending,/^[a-f0-9]{32}$/);await assert.rejects(()=>c.run([request],source),/recover/i);assert.equal(posts,1);});
test('global unresolved job and failed exact request prevent new work',async()=>{for(const row of [receipt('2'.repeat(32),'running'),receipt('2'.repeat(32),'failed')]){const h=harness([row]);await assert.rejects(()=>h.client.run([request],source));assert.equal(h.posts(),0);}});
test('changed source or insufficient allowance fails before submission',async()=>{for(const state of [{cases:[{...source,image:{sha256:'e'.repeat(64)}}],rows:[],remaining:25,ready:{ready:true}},{cases:[source],rows:[],remaining:0,ready:{ready:true}}]){let posts=0;const c=createClient({fetcher:async(p,o)=>{if(o?.method==='POST')posts++;return {ok:true,json:async()=>state};},storage:{getItem:()=>null,setItem(){}}});await assert.rejects(()=>c.run([request],source));assert.equal(posts,0);}});
test('recovery cannot clear the accepted ID using a receipt returned for another ID',async()=>{const original='1'.repeat(32),wrong=receipt('2'.repeat(32));const c=createClient({storage:{getItem:()=>original,setItem(){}},fetcher:async path=>({ok:true,json:async()=>path==='/workshop/state'?{cases:[source],rows:[receipt(original,'running')],remaining:24,ready:{ready:true}}:wrong})});await assert.rejects(()=>c.recover(),/request ID/);assert.equal(c.pending,original);});
test('completed receipt requires real identity fields, captures, branches and a consistent winning class',()=>{for(const mutate of [r=>{delete r.input_sha256;delete r.result.input.sha256;},r=>r.result.models.A.views.forEach(v=>delete v.rgb_sha256),r=>r.result.models.B.prediction.class_id=100,r=>r.result.models.A.branches.detail_probabilities=[],r=>r.result.models.A.views[1].bounds=[0,0,900,900],r=>r.result.models.A.views[2].data_base64='']){const r=structuredClone(receipt());mutate(r);assert.throws(()=>checkedReceipt(r,source,request));}});

test('verified terminal Tomato ownership releases only the Flower Lab pending guard',async()=>{
 for(const status of ['completed','failed']){
  const id='a'.repeat(32),row={id,status,request:{case_id:'tomato'}},requests=[],writes=[];
  const snapshot={cases:[source],rows:[],tomato_rows:[row],remaining:23,used:105,ready:{ready:true}};
  const before=structuredClone(snapshot);
  const client=createClient({storage:{getItem:()=>id,setItem:(_,value)=>writes.push(value)},
   fetcher:async(path,options={})=>{requests.push({path,method:options.method||'GET'});assert.equal(path,'/workshop/state');return {ok:true,json:async()=>snapshot};}});
  await client.recover();
  assert.equal(client.pending,null);assert.equal(writes.at(-1),'');
  assert.equal(client.records.size,0,'Do not reinterpret a Tomato receipt as a Flower result');
  assert.ok(requests.every(r=>r.method==='GET'));assert.deepEqual(snapshot,before);
 }
});

test('unresolved Tomato ownership still blocks without retry, and another active owner remains protected',async()=>{
 const id='a'.repeat(32),next='b'.repeat(32);
 for(const status of ['queued','running','admission_uncertain','custody_failed']){
  const client=createClient({storage:{getItem:()=>id,setItem(){}},fetcher:async path=>{
   assert.equal(path,'/workshop/state');return {ok:true,json:async()=>({cases:[source],rows:[],tomato_rows:[{id,status}],remaining:23,ready:{ready:true}})};}});
  await assert.rejects(()=>client.recover(),/original Tomato tool/i);assert.equal(client.pending,id);
 }
 const snapshot={cases:[source],rows:[{...receipt(next,'running')}],tomato_rows:[{id,status:'completed'}],remaining:23,ready:{ready:true}};
 const client=createClient({storage:{getItem:()=>id,setItem(){}},fetcher:async path=>{
  assert.equal(path,'/workshop/state');return {ok:true,json:async()=>snapshot};}});
 await client.recover();assert.equal(client.pending,next);
});
