import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {createHash} from 'node:crypto';

const file=new URL('../workshop-protocols.mjs',import.meta.url);
async function helpers(){
 assert.ok(existsSync(file),'Pure Scan/Zoom protocol helpers are not implemented');
 return import(file);
}
const source=(width=300,height=300)=>({id:'reference-17',image:{sha256:'a'.repeat(64),width,height}});
const overlaps=(a,b)=>Math.max(a[0],b[0])<Math.min(a[2],b[2])&&Math.max(a[1],b[1])<Math.min(a[3],b[3]);

function contextReceipts(p){
 return p.requests.map((request,index)=>{
  const row=receipt(p,request,(index+1).toString(16).padStart(32,'0'));
  row.input_sha256=(index+1).toString(16).padStart(64,'0');
  const input={sha256:row.input_sha256,width:p.width,height:p.height};
  Object.assign(row.result,{request_id:row.id,input:{...input}});
  for(const arm of ['A','B'])Object.assign(row.result.models[arm],{request_id:row.id,input:{...input}});
  return row;
 });
}

test('context view maps three actual primary inputs and preserves the fourth auxiliary request',async()=>{
 const {createProtocol,contextExperimentView}=await helpers();
 assert.equal(typeof contextExperimentView,'function','Receipt-bound three-view context is missing');
 const p=createProtocol('duel',source(667,500),{bounds:[10,20,210,180]}),rows=contextReceipts(p);
 const before=structuredClone(rows),plan=JSON.stringify(p),v=contextExperimentView(p,rows);
 assert.deepEqual(v.views.map(x=>x.request.kind),['control','keep','cover']);
 assert.deepEqual(v.views.map(x=>x.row_id),[rows[1].id,rows[2].id,rows[3].id]);
 assert.deepEqual(v.views.map(x=>x.bounds),[[0,0,667,500],p.options.bounds,p.options.bounds]);
 assert.deepEqual(v.views.map(x=>[x.A.class_id,x.B.class_id]),[[2,9],[2,9],[2,9]]);
 assert.equal(v.completed,3);assert.equal(v.total,3);assert.equal(v.auxiliary.request.kind,'original');
 assert.equal(v.auxiliary.row_id,rows[0].id);
 assert.deepEqual(v.request_counts,{total:4,new:0,reused:4,recorded:0});
 assert.equal(JSON.stringify(p),plan);assert.deepEqual(rows,before);
 assert.throws(()=>v.views[1].bounds[0]=100);assert.throws(()=>v.request_counts.new=9);
});

test('missing or failed whole PNG never becomes a fake baseline or zero',async()=>{
 const {createProtocol,contextExperimentView}=await helpers();assert.equal(typeof contextExperimentView,'function');
 const p=createProtocol('duel',source(),{bounds:[10,20,70,90]}),rows=contextReceipts(p);
 const missing=contextExperimentView(p,rows.filter(r=>r.request.kind!=='control'));
 assert.equal(missing.views[0].status,'missing');assert.equal(missing.views[0].A,null);
 assert.equal(missing.views[1].A.delta_pp,null);assert.equal(missing.views[1].A.score,.75);
 rows[1].status='failed';rows[1].error='Generated failure';
 const later=structuredClone(rows[1]);later.id='f'.repeat(32);later.status='completed';
 const failed=contextExperimentView(p,[...rows,later]);
 assert.equal(failed.views[0].status,'failed');assert.equal(failed.views[0].row_id,rows[1].id);
 assert.equal(failed.views[0].B,null);assert.equal(failed.views[2].B.baseline_score,null);
 assert.deepEqual(failed.request_counts,{total:4,new:0,reused:3,recorded:1});
});

test('context rejects cross-source geometry or unequal A/B input identities without hiding the owner',async()=>{
 const {createProtocol,contextExperimentView}=await helpers();assert.equal(typeof contextExperimentView,'function');
 const p=createProtocol('duel',source(),{bounds:[10,20,70,90]});
 for(const mutate of [r=>r.source_sha256='b'.repeat(64),r=>r.request.bounds=[20,20,80,90],r=>r.request.case_id='other']){
  const rows=contextReceipts(p);mutate(rows[2]);const v=contextExperimentView(p,rows);
  assert.equal(v.views[1].status,'missing');assert.equal(v.views[1].A,null);
 }
 for(const mutate of [r=>r.dimensions=[299,300],r=>r.result.models.B.input.sha256='f'.repeat(64),
  r=>r.result.models.A.input.width=299,r=>r.result.request_id='f'.repeat(32),
  r=>delete r.input_sha256,r=>delete r.result.models.B]){
  const rows=contextReceipts(p);mutate(rows[2]);const v=contextExperimentView(p,rows);
  assert.equal(v.views[1].status,'invalid');assert.equal(v.views[1].row_id,rows[2].id);
  assert.equal(v.views[1].A,null);assert.equal(v.views[1].B,null);
 }
});

test('changed manual bounds reuse only source controls and retain the old completed context',async()=>{
 const {createProtocol,contextExperimentView}=await helpers();assert.equal(typeof contextExperimentView,'function');
 const p=createProtocol('duel',source(),{bounds:[10,20,70,90]}),rows=contextReceipts(p);
 const next=createProtocol('duel',source(),{bounds:[20,30,100,110]}),draft=contextExperimentView(next,rows);
 assert.equal(draft.completed,1);assert.deepEqual(draft.views.map(x=>x.status),['completed','missing','missing']);
 assert.deepEqual(draft.request_counts,{total:4,new:2,reused:2,recorded:0});
 assert.deepEqual(contextExperimentView(p,rows).views[1].bounds,[10,20,70,90]);
 assert.throws(()=>contextExperimentView(createProtocol('scan',source()),rows),/duel|Keep|context/i);
 assert.throws(()=>contextExperimentView(p,{}),/receipt|rows/i);
});

test('the original-byte auxiliary is counted explicitly even when all three primary views exist',async()=>{
 const {createProtocol,contextExperimentView}=await helpers();assert.equal(typeof contextExperimentView,'function');
 const p=createProtocol('duel',source(),{bounds:[10,20,70,90]}),rows=contextReceipts(p);
 const view=contextExperimentView(p,rows.slice(1));
 assert.equal(view.completed,3);assert.equal(view.auxiliary.status,'missing');
 assert.deepEqual(view.request_counts,{total:4,new:1,reused:3,recorded:0});
 assert.deepEqual(contextExperimentView(p,[]).request_counts,{total:4,new:4,reused:0,recorded:0});
});

test('scan partitions non-divisible oriented pixels exactly once into nine integer covers',async()=>{
 const {createProtocol}=await helpers(),p=createProtocol('scan',source(667,500));
 assert.equal(p.schema,'leaflab.workshop-protocol.v1');
 assert.equal(p.steps.length,9);assert.equal(p.requests.length,11);
 assert.deepEqual(p.requests.slice(0,2),[
  {case_id:'reference-17',kind:'original',bounds:null},{case_id:'reference-17',kind:'control',bounds:null}]);
 assert.deepEqual(p.steps.map(s=>s.id),Array.from({length:9},(_,i)=>`scan-r${Math.floor(i/3)+1}-c${i%3+1}`));
 assert.equal(p.steps.reduce((sum,s)=>sum+(s.bounds[2]-s.bounds[0])*(s.bounds[3]-s.bounds[1]),0),667*500);
 for(const [i,s] of p.steps.entries()){
  assert.ok(s.bounds.every(Number.isInteger));assert.equal(s.skipped,false);
  assert.deepEqual(s.request,{case_id:p.case_id,kind:'cover',bounds:s.bounds});
  assert.equal(s.area_fraction,(s.bounds[2]-s.bounds[0])*(s.bounds[3]-s.bounds[1])/(667*500));
  for(const prior of p.steps.slice(0,i))assert.equal(overlaps(prior.bounds,s.bounds),false);
 }
 assert.deepEqual(p.steps[0].bounds,[0,0,222,166]);
 assert.deepEqual(p.steps.at(-1).bounds,[444,333,667,500]);
});

test('portrait scan geometry follows source width and height, not a square display',async()=>{
 const p=(await helpers()).createProtocol('scan',source(108,1000));
 assert.equal(p.requests.length,11);
 assert.deepEqual(p.steps[0].bounds,[0,0,36,333]);
 assert.deepEqual(p.steps.at(-1).bounds,[72,666,108,1000]);
});

test('protected tiles have zero positive-area intersection; shared edges do not skip neighbours',async()=>{
 const {createProtocol}=await helpers(),protectedBounds=[0,0,100,100];
 const p=createProtocol('scan',source(),{protectedBounds});
 assert.equal(p.steps.filter(s=>s.skipped).length,1);
 assert.equal(p.steps[0].request,null);assert.equal(p.requests.length,10);
 assert.ok(p.steps.filter(s=>!s.skipped).every(s=>!overlaps(s.bounds,protectedBounds)));
 const straddled=createProtocol('scan',source(),{protectedBounds:[99,99,101,101]});
 assert.equal(straddled.steps.filter(s=>s.skipped).length,4);
});

test('all protected or undersized scans retain nine skipped cells but admit no controls or jobs',async()=>{
 const {createProtocol}=await helpers();
 for(const p of [createProtocol('scan',source(),{protectedBounds:[0,0,300,300]}),
  createProtocol('scan',source(64,48)),createProtocol('scan',source(95,300)),createProtocol('scan',source(300,95))]){
  assert.equal(p.steps.length,9);assert.deepEqual(p.requests,[]);
  assert.ok(p.steps.every(s=>s.skipped&&s.request===null));
 }
});

test('zoom uses control at full frame, nested clamped crops and actual rounded area',async()=>{
 const {createProtocol}=await helpers(),p=createProtocol('zoom',source(667,500),{focus:[1,0]});
 assert.equal(p.steps.length,5);assert.equal(p.requests.length,6);
 assert.deepEqual(p.steps[0].request,{case_id:p.case_id,kind:'control',bounds:null});
 assert.deepEqual(p.steps[0].bounds,[0,0,667,500]);assert.equal(p.steps[0].area_fraction,1);
 for(const [i,s] of p.steps.entries()){
  const [x,y,x2,y2]=s.bounds;
  assert.ok([x,y,x2,y2].every(Number.isInteger));
  assert.ok(x>=0&&y>=0&&x2<=667&&y2<=500&&x2-x>=32&&y2-y>=32);
  assert.equal(s.area_fraction,(x2-x)*(y2-y)/(667*500));
  if(i){const prev=p.steps[i-1].bounds;assert.ok(x>=prev[0]&&y>=prev[1]&&x2<=prev[2]&&y2<=prev[3]);}
 }
 assert.deepEqual(p.steps[1].bounds,[133,0,667,400]);
 assert.equal(p.steps[1].area_fraction,534*400/(667*500));
 assert.notEqual(p.steps[1].area_fraction,.8);
});

test('zoom clamps the minimum side and deduplicates identical actual bounds',async()=>{
 const {createProtocol}=await helpers(),p=createProtocol('zoom',source(64,48));
 assert.equal(p.steps.length,4);assert.equal(p.requests.length,5);
 assert.equal(new Set(p.steps.map(s=>JSON.stringify(s.bounds))).size,p.steps.length);
 assert.deepEqual(p.steps.at(-1).bounds,[16,8,48,40]);
 const minimum=createProtocol('zoom',source(32,32));
 assert.equal(minimum.steps.length,1);assert.deepEqual(minimum.requests.map(r=>r.kind),['original','control']);
 const tooSmall=createProtocol('zoom',source(31,48));
 assert.deepEqual(tooSmall.requests,[]);assert.ok(tooSmall.steps.every(s=>s.skipped));
});

test('invalid source identities, geometry, kinds, focus and protection are refused',async()=>{
 const {createProtocol}=await helpers();
 assert.throws(()=>createProtocol('attention',source()));
 for(const s of [null,source(0,300),source(1.5,300),source(10001,2000),
  {...source(),id:''},{...source(),image:{...source().image,sha256:'not-a-hash'}}])assert.throws(()=>createProtocol('scan',s));
 for(const focus of [null,[],[0],[0,1,1],[-.1,.5],[.5,1.01],[NaN,.5],['.5',.5]])
  assert.throws(()=>createProtocol('zoom',source(),{focus}));
 for(const protectedBounds of [[],[0,0,0,32],[-1,0,32,32],[0,0,301,32],[0,0,32.5,32],[false,0,32,32]])
  assert.throws(()=>createProtocol('scan',source(),{protectedBounds}));
 for(const options of [null,[],{unknown:true}])assert.throws(()=>createProtocol('scan',source(),options));
});

test('plans are deterministic independent copies and cannot mutate after creation',async()=>{
 const {createProtocol}=await helpers(),s=source(),options={protectedBounds:[0,0,100,100],focus:[.4,.6]};
 const a=createProtocol('scan',s,options),b=createProtocol('scan',structuredClone(s),structuredClone(options));
 assert.deepEqual(a,b);options.protectedBounds[0]=30;s.image.sha256='b'.repeat(64);
 assert.equal(a.source_sha256,'a'.repeat(64));assert.equal(a.options.protectedBounds[0],0);
 assert.throws(()=>a.requests.push({}));assert.throws(()=>a.steps[1].bounds[0]=5);
});

function prediction(winner,score,other=winner===2?9:2){
 const probabilities=Array(102).fill(0);probabilities[winner]=score;probabilities[other]=1-score;
 return {prediction:{class_id:winner,probabilities}};
}
function receipt(p,request,id,status='completed'){
 return {id,status,request:structuredClone(request),source_sha256:p.source_sha256,
  dimensions:request.kind==='crop'?[request.bounds[2]-request.bounds[0],request.bounds[3]-request.bounds[1]]:[p.width,p.height],
  result:{models:{A:prediction(2,.75),B:prediction(9,.625)}}};
}

test('actual per-arm control winners are tracked, not the changed winning score',async()=>{
 const {createProtocol,protocolView}=await helpers(),p=createProtocol('scan',source());
 const base=receipt(p,p.requests[1],'control'),changed=receipt(p,p.steps[0].request,'cover');
 changed.result.models={A:prediction(9,.75),B:prediction(2,.75)};
 const rows=[base,changed],before=structuredClone(rows),view=protocolView(p,rows),s=view.steps[0];
 assert.deepEqual(view.tracked,{A:{class_id:2,score:.75},B:{class_id:9,score:.625}});
 assert.deepEqual(s.A,{class_id:9,score:.75,tracked_class_id:2,tracked_score:.25,
  baseline_score:.75,delta_pp:-50,label_changed:true});
 assert.equal(s.B.tracked_class_id,9);assert.equal(s.B.tracked_score,.25);
 assert.equal(s.B.delta_pp,-37.5);assert.equal(s.B.label_changed,true);
 assert.equal(s.row_id,'cover');assert.equal(s.status,'completed');
 assert.equal(view.completed,1);assert.equal(view.total,9);assert.equal(view.failed,0);
 assert.deepEqual(view.domain,[-50,50]);assert.deepEqual(rows,before);
 assert.equal(view.firstChanges.A.id,s.id);assert.equal(view.firstChanges.B.row_id,'cover');
});

test('signed score changes, zero and empty maps use one symmetric domain without imputing missing cells',async()=>{
 const {createProtocol,protocolView}=await helpers(),p=createProtocol('scan',source());
 const base=receipt(p,p.requests[1],'control'),changed=receipt(p,p.steps[0].request,'cover');
 changed.result.models.A=prediction(2,.755);changed.result.models.B=prediction(9,.62);
 const view=protocolView(p,[base,changed]);
 assert.ok(Math.abs(view.steps[0].A.delta_pp-.5)<1e-9);
 assert.ok(Math.abs(view.steps[0].B.delta_pp+.5)<1e-9);
 assert.equal(view.steps[0].A.label_changed,false);assert.deepEqual(view.domain,[-1,1]);
 assert.equal(view.steps[1].A,null);assert.equal(view.steps[1].status,'missing');
 const unchanged=protocolView(p,[base,receipt(p,p.steps[0].request,'same')]);
 assert.equal(unchanged.steps[0].A.delta_pp,0);assert.deepEqual(unchanged.domain,[-1,1]);
 assert.deepEqual(unchanged.firstChanges,{A:null,B:null});
 assert.equal(protocolView(p,[]).domain,null);
});

test('missing controls do not invent baseline scores, label changes or zero deltas',async()=>{
 const {createProtocol,protocolView}=await helpers(),p=createProtocol('zoom',source());
 const r=receipt(p,p.steps[1].request,'crop'),view=protocolView(p,[r]);
 assert.equal(view.steps[1].status,'completed');assert.equal(view.steps[1].A.class_id,2);
 assert.equal(view.steps[1].A.baseline_score,null);assert.equal(view.steps[1].A.delta_pp,null);
 assert.equal(view.steps[1].A.label_changed,null);assert.equal(view.domain,null);
 assert.deepEqual(view.tracked,{A:null,B:null});assert.deepEqual(view.firstChanges,{A:null,B:null});
});

test('failed, unresolved, absent and deliberately skipped cells remain distinct with all attempts retained',async()=>{
 const {createProtocol,protocolView}=await helpers();
 const p=createProtocol('scan',source(),{protectedBounds:[0,0,100,100]});
 const statuses=['failed','queued','running','admission_uncertain','custody_failed'];
 const rows=statuses.map((status,i)=>receipt(p,p.steps[i+1].request,`attempt-${i}`,status));
 const before=structuredClone(rows),view=protocolView(p,rows);
 assert.equal(view.steps[0].status,'skipped');assert.equal(view.steps[0].row_id,null);
 assert.deepEqual(view.steps.slice(1,6).map(s=>s.status),statuses);
 assert.ok(view.steps.every(s=>s.A===null&&s.B===null));
 assert.equal(view.steps[6].status,'missing');assert.equal(view.steps[6].row_id,null);
 assert.equal(view.failed,2);assert.equal(view.completed,0);assert.equal(view.total,8);assert.equal(view.domain,null);
 assert.deepEqual(rows,before);
});

test('an accepted failed owner is not hidden by a later duplicate completed condition',async()=>{
 const {createProtocol,protocolView}=await helpers(),p=createProtocol('scan',source());
 const failed=receipt(p,p.steps[0].request,'first','failed');
 const later=receipt(p,p.steps[0].request,'later');
 const rows=[failed,later],view=protocolView(p,rows);
 assert.equal(view.steps[0].row_id,'first');assert.equal(view.steps[0].status,'failed');
 assert.equal(rows.length,2);assert.equal(view.steps[0].A,null);
});

test('source ID, exact hash, bounds and dimensions must match before measuring any actual row',async()=>{
 const {createProtocol,protocolView}=await helpers(),p=createProtocol('scan',source());
 const base=receipt(p,p.requests[1],'control'),r=receipt(p,p.steps[0].request,'cover');
 for(const mutate of [x=>x.source_sha256='b'.repeat(64),x=>x.request.case_id='other-source',
  x=>x.request.bounds=[1,0,100,100],x=>x.request.kind='crop']){
  const bad=structuredClone(r);mutate(bad);
  const step=protocolView(p,[base,bad]).steps[0];assert.equal(step.status,'missing');assert.equal(step.A,null);
 }
 const bad=structuredClone(r);bad.dimensions=[299,300];
 const view=protocolView(p,[base,bad]);assert.equal(view.steps[0].status,'invalid');assert.equal(view.steps[0].A,null);
 assert.equal(view.completed,0);assert.equal(view.domain,null);
 const wrongBase=structuredClone(base);wrongBase.source_sha256='c'.repeat(64);
 assert.equal(protocolView(p,[wrongBase,r]).steps[0].A.delta_pp,null);
});

test('malformed or incomplete actual vectors cannot become measurements',async()=>{
 const {createProtocol,protocolView}=await helpers(),p=createProtocol('scan',source());
 const base=receipt(p,p.requests[1],'control');
 for(const mutate of [r=>r.result.models.A.prediction.probabilities.pop(),
  r=>r.result.models.A.prediction.probabilities[0]=NaN,
  r=>r.result.models.A.prediction.probabilities[0]=-.1,
  r=>r.result.models.A.prediction.probabilities[0]=.5,
  r=>r.result.models.A.prediction.class_id=101,r=>delete r.result.models.B,
  r=>r.status='invented']){
  const r=receipt(p,p.steps[0].request,'bad');mutate(r);
  const step=protocolView(p,[base,r]).steps[0];
  assert.equal(step.status,'invalid');assert.equal(step.A,null);assert.equal(step.B,null);
 }
});

test('zoom reports only the first observed sampled label change, after any missing or failed steps',async()=>{
 const {createProtocol,protocolView}=await helpers(),p=createProtocol('zoom',source());
 const base=receipt(p,p.requests[1],'control');
 const failed=receipt(p,p.steps[1].request,'failed','failed');
 const changed=receipt(p,p.steps[3].request,'changed');changed.result.models.A=prediction(9,.75);
 const later=receipt(p,p.steps[4].request,'later');later.result.models.A=prediction(9,.8);
 const v=protocolView(p,[base,failed,changed,later]);
 assert.equal(v.firstChanges.A.id,p.steps[3].id);assert.equal(v.firstChanges.A.area_fraction,p.steps[3].area_fraction);
 assert.equal(v.firstChanges.B,null);assert.equal(v.steps[2].status,'missing');
 assert.equal(v.steps[0].row_id,'control');assert.equal(v.steps[0].A.delta_pp,0);
});

test('restoration reconstructs the complete frozen plan against current registered source identity',async()=>{
 const {createProtocol,restoreProtocol}=await helpers(),s=source(667,500);
 for(const kind of ['scan','zoom']){
  const plan=createProtocol(kind,s,{focus:[.1,.9],protectedBounds:[10,10,100,100]});
  const value=JSON.parse(JSON.stringify(plan)),restored=restoreProtocol(value,[s]);
  assert.deepEqual(restored,plan);assert.notEqual(restored,value);
  assert.throws(()=>restored.steps.pop());
 }
});

test('restore refuses changed hashes, source geometry, conditions, area, skip states or extra jobs',async()=>{
 const {createProtocol,restoreProtocol,protocolView}=await helpers(),s=source(),plan=createProtocol('scan',s);
 for(const mutate of [p=>p.schema='other',p=>p.case_id='other',
  p=>p.width=301,p=>p.options.focus=[2,0],p=>p.steps[0].bounds[0]=1,
  p=>p.steps[0].area_fraction=.8,p=>p.steps[0].skipped=true,p=>p.steps.reverse(),
  p=>p.requests[2].kind='crop',p=>p.requests.push({case_id:s.id,kind:'blur',bounds:null}),
  p=>p.extra='hidden']){
  const value=structuredClone(plan);mutate(value);
  assert.equal(restoreProtocol(value,[s]),null);assert.throws(()=>protocolView(value,[]));
 }
 assert.equal(restoreProtocol(plan,[]),null);
 assert.equal(restoreProtocol(plan,[{...s,image:{...s.image,sha256:'f'.repeat(64)}}]),null);
 assert.equal(restoreProtocol(plan,[s,s]),null);
 assert.equal(restoreProtocol(null,[s]),null);
 const changedHash=structuredClone(plan);changedHash.source_sha256='b'.repeat(64);
 assert.equal(restoreProtocol(changedHash,[s]),null);
 assert.equal(protocolView(changedHash,[receipt(plan,plan.steps[0].request,'old')]).completed,0);
});

test('actual reported winners remain authoritative for tied maximum scores',async()=>{
 const {createProtocol,protocolView}=await helpers(),p=createProtocol('scan',source());
 const base=receipt(p,p.requests[1],'control'),row=receipt(p,p.steps[0].request,'tied');
 row.result.models.A=prediction(9,.5);row.result.models.B=prediction(9,.5);
 const v=protocolView(p,[base,row]);
 assert.equal(v.steps[0].status,'completed');assert.equal(v.steps[0].A.class_id,9);
 assert.equal(v.steps[0].A.score,.5);assert.equal(v.steps[0].A.delta_pp,-25);
 assert.equal(v.steps[0].B.label_changed,false);
});

test('duel declares exactly complementary keep/remove steps with window area and closed options',async()=>{
 const {createProtocol}=await helpers(),s=source(),bounds=[10,20,70,90],p=createProtocol('duel',s,{bounds});
 assert.deepEqual(p.options,{bounds});
 assert.deepEqual(p.steps,[
  {id:'duel-keep',label:'Keep only this window',bounds,area_fraction:60*70/(300*300),skipped:false,
   request:{case_id:s.id,kind:'keep',bounds}},
  {id:'duel-cover',label:'Remove this window',bounds,area_fraction:60*70/(300*300),skipped:false,
   request:{case_id:s.id,kind:'cover',bounds}}]);
 assert.deepEqual(p.requests.map(r=>r.kind),['original','control','keep','cover']);
 assert.ok(p.requests.every(r=>r.case_id===s.id));
 bounds[0]=11;assert.equal(p.options.bounds[0],10);assert.equal(p.steps[0].bounds[0],10);
 assert.throws(()=>p.steps[0].request.bounds[0]=12);
});

test('duel refuses non-integer, out-of-source or sub32 bounds and every extra option',async()=>{
 const {createProtocol}=await helpers();
 for(const options of [undefined,null,{},[],{bounds:null},{bounds:[0,0,31,32]},
  {bounds:[0,0,32.5,32]},{bounds:[false,0,32,32]},{bounds:[-1,0,32,32]},
  {bounds:[0,0,301,32]},{bounds:[20,20,10,10]},
  {bounds:[0,0,32,32],focus:[.5,.5]},{bounds:[0,0,32,32],protectedBounds:null}])
  assert.throws(()=>createProtocol('duel',source(),options));
 const full=createProtocol('duel',source(),{bounds:[0,0,300,300]});
 assert.ok(full.steps.every(step=>step.area_fraction===1&&!step.skipped));
 assert.throws(()=>createProtocol('duel',source(31,48),{bounds:[0,0,31,48]}));
});

test('duel restores canonically and measures actual full-canvas vectors against each own control winner',async()=>{
 const {createProtocol,restoreProtocol,protocolView}=await helpers(),s=source(),p=createProtocol('duel',s,{bounds:[10,20,70,90]});
 assert.deepEqual(restoreProtocol(JSON.parse(JSON.stringify(p)),[s]),p);
 for(const change of [x=>x.source_sha256='b'.repeat(64),x=>x.options.bounds[0]=11,
  x=>x.steps[0].bounds[0]=11,x=>x.steps[0].request.kind='crop',x=>x.requests.reverse()]){
  const value=structuredClone(p);change(value);assert.equal(restoreProtocol(value,[s]),null);
 }
 const base=receipt(p,p.requests[1],'control'),keep=receipt(p,p.steps[0].request,'keep'),cover=receipt(p,p.steps[1].request,'cover');
 keep.result.models.A=prediction(9,.75);cover.result.models.B=prediction(2,.75);
 const v=protocolView(p,[base,keep,cover]);
 assert.equal(v.completed,2);assert.equal(v.total,2);assert.equal(v.steps[0].A.delta_pp,-50);
 assert.equal(v.steps[1].B.delta_pp,-37.5);assert.equal(v.steps[0].B.delta_pp,0);
 const cropped=structuredClone(keep);cropped.dimensions=[60,70];
 assert.equal(protocolView(p,[base,cropped]).steps[0].status,'invalid');
 const wrongHash=structuredClone(keep);wrongHash.source_sha256='c'.repeat(64);
 assert.equal(protocolView(p,[base,wrongHash]).steps[0].status,'missing');
 const failed=structuredClone(keep);failed.status='failed';
 assert.equal(protocolView(p,[base,failed]).steps[0].A,null);
});

test('pre-duel scan/zoom serialized bytes and option keys remain unchanged',async()=>{
 const {createProtocol,restoreProtocol}=await helpers();
 const pins=[
  ['scan',667,500,{},'5ec0cb899780fde5968fa6f5f0eed9f69d5f10faac83aeecb1d0e72203148115'],
  ['scan',300,300,{protectedBounds:[99,99,101,101],focus:[.4,.6]},'f508a27a3c8ec13ea625a8fb704a5709594ebd82a02696846e14c7d60883c2e3'],
  ['scan',64,48,{},'9afffd5c8552eeb29f92209079ba571763fed2d321c8369a42f6a35f8bb05bb8'],
  ['zoom',667,500,{focus:[1,0]},'a72520a6dec0b08a305fd387cc4b18c8968a082fe6ce5a169d18a4ea78afa2c6'],
  ['zoom',64,48,{},'b2d522f8ff38261905194f3387ab635f36302f6ac735ab7ed01634fb3928daca'],
  ['zoom',32,32,{},'c0abfc2c0810341d1ffdae0fad2d4db0dd0792bd6780ac04ac1b6ac727496a6b']];
 for(const [kind,w,h,options,digest] of pins){
  const s=source(w,h),p=createProtocol(kind,s,options),serialized=JSON.stringify(p);
  assert.deepEqual(Object.keys(p.options),['protectedBounds','focus']);
  assert.equal(createHash('sha256').update(serialized).digest('hex'),digest);
  assert.equal(JSON.stringify(restoreProtocol(JSON.parse(serialized),[s])),serialized);
 }
});
