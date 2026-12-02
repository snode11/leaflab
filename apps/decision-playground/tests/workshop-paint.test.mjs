import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {emptyMask,stroke,paintPlan} from '../workshop-paint-model.mjs';
import * as core from '../workshop-model.mjs';

async function view(){assert.ok(existsSync(new URL('../workshop-paint.mjs',import.meta.url)),'Pixel Reveal view is missing');return import('../workshop-paint.mjs');}
const names=Array.from({length:102},(_,i)=>`Flower ${i}`),source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};
const request=paintPlan(source,stroke(emptyMask(),[70,80],[170,140],12),'paint_keep').at(-1);
const prediction=(id,p)=>({class_id:id,probabilities:Array.from({length:102},(_,i)=>i===id?p:i===1-id?1-p:0)});
const models=(id,p)=>Object.fromEntries(['A','B'].map((a,i)=>[a,{model:{checkpoint_sha256:(i?'b':'c').repeat(64)},prediction:prediction(id,p)}]));
const row={id:'1'.repeat(32),status:'completed',request,source_sha256:source.image.sha256,result:{models:models(1,.8)}};
const control={...row,id:'2'.repeat(32),request:{case_id:source.id,kind:'control',bounds:null},result:{models:models(0,.6)}};

test('the drawing surface has native keyboard/undo/hold controls and one explicit run',async()=>{
 const m=await view(),html=m.paintMarkup();
 for(const label of ['Paint what the model can see','Keep painted','Hide painted','Undo','Hold original','Test painted view'])assert.ok(html.includes(label),label);
 assert.match(html,/<canvas[^>]+id="paint-canvas"[^>]+tabindex="0"/);
 assert.match(html,/aria-live="polite"/);assert.match(html,/Draft input/);
 assert.equal((html.match(/id="paint-run"/g)||[]).length,1);
 assert.match(html,/id="paint-scores"/);
});
test('result cards identify each model and track the same control class rather than subtracting winners',async()=>{
 const m=await view(),html=m.paintCards(row,control,names,request);
 assert.match(html,/Flower 1/);assert.match(html,/80\.00%/);assert.match(html,/60\.00%/);assert.match(html,/20\.00%/);
 assert.match(html,/-40\.00 pp/);assert.match(html,/Recorded painted input/);assert.match(html,/ORDINARY/);assert.match(html,/VIEW-MATCHED/);
 assert.doesNotMatch(html,/accuracy|corrected|diagnosed|attention map/i);
});
test('edited masks and opposite modes keep the prior result explicitly stale',async()=>{
 const m=await view();
 assert.match(m.paintCards(row,control,names,{...request,kind:'paint_hide'}),/Previous measured mask/);
 assert.match(m.paintCards(row,control,names,{...request,mask:'different'}),/Previous measured mask/);
 assert.match(m.paintCards({...row,status:'failed',error:'Native failed'},control,names,request),/Native failed/);
 assert.doesNotMatch(m.paintCards(null,control,names,request),/80\.00%/);
});
test('another source or checkpoint cannot supply a baseline and invalid scores cannot be displayed',async()=>{
 const m=await view();
 assert.match(m.paintCards(row,{...control,source_sha256:'d'.repeat(64)},names,request),/Control unavailable/);
 const changed=structuredClone(control);changed.result.models.A.model.checkpoint_sha256='f'.repeat(64);
 const html=m.paintCards(row,changed,names,request);assert.match(html,/Control unavailable/);
 const bad=structuredClone(row);bad.result.models.A.prediction.probabilities[2]=NaN;
 assert.throws(()=>m.paintCards(bad,control,names,request));
});
test('integration exposes a full-page tool and retains session drafts without inference on selection',async()=>{
 await view();const root=new URL('../',import.meta.url),html=readFileSync(new URL('workshop.html',root),'utf8'),main=readFileSync(new URL('workshop.mjs',root),'utf8');
 assert.match(html,/id="open-paint"/);assert.match(html,/<section id="paint-lab" data-lab-panel="paint"/);
 assert.match(html,/<a href="\/presenter\/">Tomato → Flowers<\/a>/);
 assert.match(main,/connectPaint/);assert.match(main,/paintDraft/);
});
test('preview labels distinguish a measured mask, a draft and a held original',async()=>{
 const m=await view();
 assert.equal(m.paintPreviewLabel(row,request,false),'Tested mask · response below');
 assert.equal(m.paintPreviewLabel(row,{...request,kind:'paint_hide'},false),'Draft input · no model answer');
 assert.equal(m.paintPreviewLabel(row,request,true),'Original · display only');
 assert.equal(m.paintPreviewLabel({...row,status:'running'},request,false),'Draft input · no model answer');
});
test('restoring a painted response keeps the underlying inspector on that same record',()=>{
 const source=readFileSync(new URL('../workshop-paint.mjs',import.meta.url),'utf8');
 const restore=source.split('function restoreRow(id)')[1].split('function open()')[0];
 assert.match(restore,/show\(row\)/);
});
test('preflight refuses new work without a runtime, while cached replay remains usable',()=>{
 const plans=[{case_id:'flowers-74',kind:'original',bounds:null}];
 assert.equal(core.planAvailability(plans,{rows:[],remaining:9,ready:{ready:false}}).allowed,false);
 assert.equal(core.planAvailability(plans,{rows:[],remaining:0,ready:{ready:true}}).allowed,false);
 assert.equal(core.planAvailability(plans,{rows:plans.map(request=>({request})),remaining:0,ready:{ready:false}}).allowed,true);
 assert.equal(core.planAvailability(plans,{rows:[],remaining:9,ready:{ready:true}}).allowed,true);
 const main=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8');
 assert.match(main,/planAvailability\(p,state\.server\)/);
});
test('unavailable runtime disables new paint tests and refuses a directly invoked handler',async()=>{
 const {connectPaint}=await view(),{paintSnapshot}=await import('../workshop-paint-model.mjs');
 const prior={document:globalThis.document,raf:globalThis.requestAnimationFrame};
 const nodes=new Map(),node=id=>{if(!nodes.has(id))nodes.set(id,{id,value:'',disabled:false,hidden:false,dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(id);};
 const mode=['paint_keep','paint_hide'].map(kind=>({...node(kind),dataset:{paintKind:kind}}));
 const root={open:false,dataset:{},querySelector:s=>node(s.slice(1)),querySelectorAll:s=>s==='[data-paint-kind]'?mode:[],showModal(){this.open=true;},addEventListener(){}};
 globalThis.document={querySelector:s=>s==='#paint-lab'?root:node('open-paint')};globalThis.requestAnimationFrame=()=>1;
 let calls=0;const state={server:{rows:[],remaining:64,ready:{ready:false}},records:new Map(),photo:{sha256:source.image.sha256},paintDraft:paintSnapshot(source,stroke(emptyMask(),[70,80],[170,140],12),'paint_keep',32)};
 try{
  const paint=connectPaint({state,current:()=>source,names:()=>[],photo:()=>({}),execute:async()=>{calls++;},recover(){},remember(){},show(){},inspect(){}});
  paint.open();assert.equal(node('paint-run').disabled,true);await node('paint-run').onclick();assert.equal(calls,0);
 }finally{globalThis.document=prior.document;globalThis.requestAnimationFrame=prior.raf;}
});
test('paint action getter follows exact local changes and never executes or persists on read',async()=>{
 const {connectPaint}=await view(),{paintSnapshot}=await import('../workshop-paint-model.mjs');
 const prior={document:globalThis.document,raf:globalThis.requestAnimationFrame};
 const nodes=new Map(),node=id=>{if(!nodes.has(id))nodes.set(id,{id,value:'',disabled:false,hidden:false,dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(id);};
 const modes=['paint_keep','paint_hide'].map(kind=>({...node(kind),dataset:{paintKind:kind}}));
 const root={open:false,dataset:{},querySelector:s=>node(s.slice(1)),querySelectorAll:s=>s==='[data-paint-kind]'?modes:[],showModal(){this.open=true;},addEventListener(){}};
 globalThis.document={querySelector:s=>s==='#paint-lab'?root:node('open-paint')};globalThis.requestAnimationFrame=()=>1;
 let calls=0,saves=0;const state={caseId:source.id,server:{rows:[],remaining:64,ready:{ready:true}},records:new Map(),photo:{sha256:source.image.sha256},paintDraft:paintSnapshot(source,stroke(emptyMask(),[70,80],[170,140],12),'paint_keep',32)};
 try{
  const paint=connectPaint({state,current:()=>source,names:()=>[],photo:()=>({}),execute:async()=>{calls++;},recover(){},remember(){saves++;},show(){},inspect(){}});
  assert.equal(typeof paint.getNextAction,'function');paint.open();
  const ready=paint.getNextAction(),before=saves;assert.equal(ready.phase,'ready');assert.match(ready.detail,/3 new/);
  assert.deepEqual(paint.getNextAction(),ready);assert.equal(saves,before);
  modes[1].onclick();const opposite=paint.getNextAction();assert.notEqual(opposite.stamp,ready.stamp);
  node('paint-clear').onclick();const empty=paint.getNextAction();assert.equal(empty.phase,'edit');assert.equal(empty.action.id,'paint-editor');
  assert.equal(calls,0);
 }finally{globalThis.document=prior.document;globalThis.requestAnimationFrame=prior.raf;}
});
test('paint original control states CPU cost or zero-input reuse without another model action',async()=>{
 const {connectPaint,paintMarkup}=await view(),{paintSnapshot}=await import('../workshop-paint-model.mjs');
 const previous={document:globalThis.document,raf:globalThis.requestAnimationFrame},nodes=new Map();
 const node=id=>{if(!nodes.has(id))nodes.set(id,{value:'',disabled:false,hidden:false,dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(id);};
 const root={open:false,dataset:{},querySelector:s=>node(s.slice(1)),querySelectorAll:()=>[],showModal(){this.open=true;},addEventListener(){}};
 globalThis.document={querySelector:s=>s==='#paint-lab'?root:node('open-paint')};globalThis.requestAnimationFrame=()=>1;
 const mask=stroke(emptyMask(),[70,80],[170,140],12),state={caseId:source.id,server:{rows:[],remaining:12,ready:{ready:true}},records:new Map(),photo:{sha256:source.image.sha256},paintDraft:paintSnapshot(source,mask,'paint_keep',32)};let executions=0;
 try{
  const paint=connectPaint({state,current:()=>source,names:()=>[],photo:()=>({}),execute:()=>executions++,recover(){},remember(){},show(){},inspect(){}});paint.open();
  assert.match(node('paint-cost').textContent,/3 new paired.*A17 \+ B17.*local CPU/);
  state.server.rows=paintPlan(source,mask,'paint_keep').map((request,i)=>({id:String(i+1).repeat(32),request,status:'completed',source_sha256:source.image.sha256}));paint.refresh();
  assert.match(node('paint-run').textContent,/Load completed/);assert.match(node('paint-cost').textContent,/0 new inputs.*no models run/i);
  state.pending='f'.repeat(32);paint.refresh();assert.equal(node('paint-recover').hidden,false);assert.equal(node('paint-run').disabled,true);assert.match(node('paint-cost').textContent,/existing request/i);
  assert.equal(executions,0);assert.match(paintMarkup(),/id="paint-run"[^>]*aria-describedby="paint-cost"/);
 }finally{globalThis.document=previous.document;globalThis.requestAnimationFrame=previous.raf;}
});
test('paint status tracks exact recorded masks and changed drafts across keyboard, mode and pointer edits',async()=>{
 const {connectPaint,paintMarkup}=await view();
 const previous={document:globalThis.document,raf:globalThis.requestAnimationFrame},nodes=new Map();
 const box=()=>({left:0,top:0,width:256,height:256});
 const node=id=>{if(!nodes.has(id))nodes.set(id,{value:'',disabled:false,hidden:false,dataset:{},style:{},textContent:'',parentElement:{getBoundingClientRect:box},getBoundingClientRect:box,setAttribute(){},setPointerCapture(){},focus(){},click(){this.onclick?.();}});return nodes.get(id);};
 const modes=['paint_keep','paint_hide'].map(kind=>({...node(kind),dataset:{paintKind:kind}}));
 const root={open:false,dataset:{},querySelector:s=>node(s.slice(1)),querySelectorAll:s=>s==='[data-paint-kind]'?modes:[],showModal(){this.open=true;},addEventListener(){}};
 globalThis.document={querySelector:s=>s==='#paint-lab'?root:node('open-paint')};globalThis.requestAnimationFrame=()=>1;
 node('paint-status').textContent=paintMarkup().match(/id="paint-status"[^>]*>([^<]+)/)[1];
 const mask=stroke(emptyMask(),[128,128],[128,128],16,true,source.image.width/source.image.height);
 const rows=paintPlan(source,mask,'paint_keep').map((request,i)=>({id:String(i+4).repeat(32),request,status:'completed',source_sha256:source.image.sha256,result:{models:models(i===2?1:0,.8)}}));
 const state={caseId:source.id,server:{rows,remaining:12,ready:{ready:true}},records:new Map(rows.map(r=>[r.id,r])),photo:{sha256:source.image.sha256}};let executions=0;
 try{
  const paint=connectPaint({state,current:()=>source,names:()=>names,photo:()=>({}),execute:()=>executions++,recover(){},remember(){},show(){},inspect(){}});paint.open();
  const canvas=node('paint-canvas'),press=(key,code=key,ctrlKey=false)=>canvas.onkeydown({key,code,ctrlKey,preventDefault(){}});
  press(' ','Space');
  assert.match(node('paint-run').textContent,/Load completed/);assert.match(node('paint-cost').textContent,/0 new inputs/);
  assert.match(node('paint-results').innerHTML,/Recorded painted input/);
  assert.match(node('paint-status').textContent,/Recorded response for this exact painted input/);
  press('ArrowRight');press(' ','Space');
  assert.match(node('paint-status').textContent,/Draft changed.*not this draft/);
  assert.match(node('paint-results').innerHTML,/Previous measured mask/);
  press('z','KeyZ',true);
  assert.match(node('paint-status').textContent,/Recorded response for this exact painted input/);
  modes[1].onclick();assert.match(node('paint-status').textContent,/Draft changed/);
  modes[0].onclick();assert.match(node('paint-status').textContent,/Recorded response for this exact painted input/);
  const pointer={button:0,pointerId:1,clientX:128,clientY:128};canvas.onpointerdown(pointer);canvas.onpointerup(pointer);
  assert.match(node('paint-status').textContent,/Recorded response for this exact painted input/);
  state.pending='f'.repeat(32);paint.refresh();assert.match(node('paint-status').textContent,/Recover the exact accepted request/);assert.equal(node('paint-recover').hidden,false);
  assert.equal(executions,0);
 }finally{globalThis.document=previous.document;globalThis.requestAnimationFrame=previous.raf;}
});
for(const scenario of ['fresh empty','cleared','full','failed','custody_failed'])test(`paint status separates ${scenario} selection from unrelated completed attempts`,async()=>{
 const {connectPaint}=await view(),{paintSnapshot}=await import('../workshop-paint-model.mjs');
 const previous={document:globalThis.document,raf:globalThis.requestAnimationFrame},nodes=new Map();
 const node=id=>{if(!nodes.has(id))nodes.set(id,{value:'',disabled:false,hidden:false,dataset:{},style:{},textContent:'',setAttribute(){},focus(){}});return nodes.get(id);};
 const root={open:false,dataset:{},querySelector:s=>node(s.slice(1)),querySelectorAll:()=>[],showModal(){this.open=true;},addEventListener(){}};
 globalThis.document={querySelector:s=>s==='#paint-lab'?root:node('open-paint')};globalThis.requestAnimationFrame=()=>1;
 const nextSource={id:'flowers-4',image:{sha256:'d'.repeat(64),width:667,height:500}};
 const mask=scenario==='fresh empty'?emptyMask():scenario==='full'?emptyMask().fill(1):stroke(emptyMask(),[128,128],[128,128],16);
 const blocked=['failed','custody_failed'].includes(scenario),rows=[row,control];
 if(blocked)rows.push(...paintPlan(nextSource,mask,'paint_keep').map((request,i)=>({id:String(i+4).repeat(32),request,status:i===2?scenario:'completed',source_sha256:nextSource.image.sha256,result:{models:models(0,.8)}})));
 const state={caseId:nextSource.id,server:{rows,remaining:12,ready:{ready:true}},records:new Map(rows.map(r=>[r.id,r])),photo:{sha256:nextSource.image.sha256},paintDraft:paintSnapshot(nextSource,mask,'paint_keep',32)};let executions=0;
 try{
  const paint=connectPaint({state,current:()=>nextSource,names:()=>names,photo:()=>({}),execute:()=>executions++,recover(){},remember(){},show(){},inspect(){}});paint.open();
  if(scenario==='cleared')node('paint-clear').onclick();
  if(blocked)assert.match(node('paint-status').textContent,/Inspect the recorded attempt; no automatic retry/);
  else{
   assert.match(node('paint-status').textContent,/Paint part of the photograph\. Empty or full selections are not submitted\./);
   assert.doesNotMatch(node('paint-status').textContent,/attempt|retry|fail/i);
   assert.match(node('paint-cost').textContent,/Paint part of the photo/);
  }
  assert.equal(node('paint-run').disabled,true);
  state.pending='f'.repeat(32);paint.refresh();
  assert.match(node('paint-status').textContent,/Recover the exact accepted request/);assert.equal(node('paint-recover').hidden,false);
  assert.equal(executions,0);
 }finally{globalThis.document=previous.document;globalThis.requestAnimationFrame=previous.raf;}
});
