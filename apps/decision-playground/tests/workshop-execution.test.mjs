import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {sessionSnapshot} from '../workshop-model.mjs';

test('the original execution receipt is plain status text with its real recovery control retained',()=>{
 const css=readFileSync(new URL('../workshop.css',import.meta.url),'utf8'),html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8');
 const style=css.match(/\.execution-receipt\{([^}]*)\}/)?.[1]||'';
 assert.match(style,/border:0(?:;|$)/);assert.match(style,/background:transparent(?:;|$)/);assert.match(style,/border-radius:0(?:;|$)/);
 assert.doesNotMatch(css,/\.execution-receipt[^{}]*\{[^}]*cursor:pointer/);
 assert.match(html,/<section id="workshop-execution-receipt"[^>]*role="status"/);
 assert.match(html,/<button id="run-receipt-recover"[^>]*>Recover existing request<\/button>/);
 const receipt=html.match(/<section id="workshop-execution-receipt"[\s\S]*?<\/section>/)?.[0]||'';
 assert.equal((receipt.match(/<button /g)||[]).length,1,'Status has only the original recovery button, never a Run proxy');
});
test('Bench reuses one plain gesture and cost note beside its original controls',()=>{
 const html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8'),source=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8');
 assert.equal((html.match(/id="plan-note"/g)||[]).length,1);
 assert.ok(html.indexOf('id="plan-note"')<html.indexOf('id="photo-stage"'));
 assert.match(html,/<button[^>]*id="test"[^>]*aria-describedby="plan-note"/);
 const update=source.split('function updateActions()')[1].split('async function switchLab')[0];
 assert.match(update,/Drag to draw/);assert.match(update,/local CPU/);assert.match(update,/0 new inputs/);assert.match(update,/no models run/i);
});

async function load(){assert.ok(existsSync(new URL('../workshop-execution.mjs',import.meta.url)),'Serial declared-plan runner is not implemented');return import('../workshop-execution.mjs');}
const p=[{case_id:'photo',kind:'original',bounds:null},{case_id:'photo',kind:'control',bounds:null},{case_id:'photo',kind:'cover',bounds:[0,0,40,40]}];
const guideSource={id:'photo',image:{sha256:'a'.repeat(64),width:300,height:240}};
const guideState=()=>({caseId:'photo',photo:{sha256:'a'.repeat(64)},server:{rows:[],remaining:12,limit:128,ready:{ready:true}},records:new Map(),selected:null});
function guideRows(requests=p){return requests.map((request,i)=>({id:(i+1).toString(16).padStart(32,'0'),request:structuredClone(request),source_sha256:guideSource.image.sha256,status:'completed'}));}
test('workshop guide provides closed Run controls and exact model cost for every editing tool',async()=>{
 const {workshopNextAction}=await load();assert.equal(typeof workshopNextAction,'function','Read-only workshop action facts missing');
 for(const [tool,id] of Object.entries({bench:'bench-region',paint:'paint-run',tiles:'tiles-run',scan:'experiment-run',zoom:'experiment-run',duel:'experiment-run',compare:'compare-run'})){
  const value=workshopNextAction(guideState(),guideSource,tool,{plans:p,runEnabled:true,editing:true});
  assert.equal(value.phase,'ready');assert.equal(value.action.kind,'control');assert.equal(value.action.id,id);
  assert.match(value.detail,/A17 \+ B17/);assert.match(value.detail,/3 new/);assert.ok(value.stamp);
 }
});
test('missing edits name the actual drawing painting arranging or experiment interaction',async()=>{
 const {workshopNextAction}=await load();assert.equal(typeof workshopNextAction,'function');
 for(const [tool,verb,id] of [['bench',/draw/i,'bench-editor'],['paint',/paint/i,'paint-editor'],['tiles',/drag|swap/i,'tiles-editor'],['duel',/draw|rectangle/i,'experiment-editor'],['zoom',/click|focal/i,'experiment-editor'],['scan',/protect|grid/i,'experiment-editor']]){
  const value=workshopNextAction(guideState(),guideSource,tool,{plans:null});
  assert.equal(value.phase,'edit');assert.equal(value.action.kind,'focus');assert.equal(value.action.id,id);
  assert.match(value.detail,verb);assert.match(value.detail,/no model/i);
 }
});
test('cached Load and exactly displayed completion are not confused with an older input',async()=>{
 const {workshopNextAction}=await load();assert.equal(typeof workshopNextAction,'function');
 const state=guideState();state.server.rows=guideRows();
 const cached=workshopNextAction(state,guideSource,'paint',{plans:p,runEnabled:true});
 assert.equal(cached.phase,'ready');assert.match(cached.title,/Load/);assert.match(cached.detail,/0 new|no models?/i);
 const exact=workshopNextAction(state,guideSource,'paint',{plans:p,current:state.server.rows.at(-1),displayed:true});
 assert.equal(exact.phase,'complete');assert.deepEqual(exact.action,{kind:'tool',id:'compare',label:'Optional: Compare changes'});
 const old={...state.server.rows.at(-1),request:{...p.at(-1),bounds:[10,10,80,80]}};
 assert.equal(workshopNextAction(state,guideSource,'paint',{plans:p,current:old,displayed:true,runEnabled:true}).phase,'ready');
 state.server.rows[0].status='failed';
 assert.equal(workshopNextAction(state,guideSource,'paint',{plans:p,current:old,displayed:true}).phase,'blocked');
});
test('preparation queue processing loading and recovery never offer fresh Run',async()=>{
 const {workshopNextAction}=await load();assert.equal(typeof workshopNextAction,'function');
 for(const [status,title] of [['running',/Processing/],['queued',/Queued/],[null,/Preparing/]]){
  const state=guideState();state.busy=true;state.pending=status?'1'.repeat(32):null;
  if(status)state.server.rows=[{...guideRows()[0],id:state.pending,status}];
  const value=workshopNextAction(state,guideSource,'paint',{plans:p});
  assert.equal(value.phase,'waiting');assert.equal(value.action,null);assert.match(value.title,title);
 }
 const loading=workshopNextAction({...guideState(),hydrating:true},guideSource,'tiles',{plans:p});
 assert.equal(loading.phase,'waiting');assert.equal(loading.action,null);
 for(const tool of ['bench','reel','paint','tiles','duel','compare']){
  const state=guideState();state.pending='1'.repeat(32);
  const value=workshopNextAction(state,guideSource,tool,{plans:p,recoverAvailable:true});
  assert.equal(value.phase,'recover');
  assert.equal(value.action?.id??null,({paint:'paint-recover',tiles:'tiles-recover',duel:'experiment-recover',compare:'compare-recover'})[tool]??null);
 }
});
test('guide inspection and what-if state are model free and bind exact selection in the stamp',async()=>{
 const {workshopNextAction}=await load();assert.equal(typeof workshopNextAction,'function');
 const state=guideState(),row=guideRows().at(-1);
 for(const mode of ['classes','branches']){
  const value=workshopNextAction(state,guideSource,'compare',{current:row,mode,selection:[row.id,2,.5,0],captures:true});
  assert.equal(value.phase,'inspect');assert.match(value.detail,/no models?/i);
  if(mode==='branches')assert.equal(value.action.id,'capture-strip');
  const changed=workshopNextAction(state,guideSource,'compare',{current:row,mode,selection:[row.id,2,.7,1],captures:true});
  assert.notEqual(changed.stamp,value.stamp);
 }
 const saved=workshopNextAction(state,guideSource,'compare',{current:row,mode:'image',editing:false});
 assert.equal(saved.action.id,'anatomy');assert.match(saved.action.label,/Optional/);
 const reel=workshopNextAction(state,guideSource,'reel',{current:row,rowCount:3,selection:[row.id,2],playing:false});
 assert.equal(reel.phase,'inspect');assert.equal(reel.action.id,'reel-play');assert.match(reel.detail,/no models?/i);
});
test('action stamps change with local draft source ownership and disabled targets without exposing payload copy',async()=>{
 const {workshopNextAction}=await load();assert.equal(typeof workshopNextAction,'function');
 const state=guideState(),input={plans:[{case_id:'photo',kind:'paint_keep',bounds:null,mask:'generated-private-mask'}],runEnabled:true,selection:[0]};
 const before=structuredClone(state),value=workshopNextAction(state,guideSource,'paint',input);
 assert.deepEqual(state,before);assert.doesNotMatch(value.title+' '+value.detail,/generated-private-mask|aaaaaaaa/);
 for(const change of [{...input,plans:[{...input.plans[0],mask:'different-mask'}]},{...input,selection:[1]},{...input,runEnabled:false}])
  assert.notEqual(workshopNextAction(state,guideSource,'paint',change).stamp,value.stamp);
 const other=workshopNextAction({...state,caseId:'different-photo'},guideSource,'paint',input);
 assert.equal(other.phase,'blocked');assert.notEqual(other.stamp,value.stamp);
 const disabled=workshopNextAction(state,guideSource,'paint',{...input,runEnabled:false});
 assert.equal(disabled.phase,'blocked');assert.equal(disabled.action,null);
 assert.throws(()=>{value.action.id='unsafe';});
});
test('all local tool controllers expose read-only action facts and root publishes the active descriptor',()=>{
 for(const file of ['workshop-paint.mjs','workshop-tiles.mjs','workshop-experiments.mjs','workshop-reel.mjs']){
  const code=readFileSync(new URL('../'+file,import.meta.url),'utf8');
  assert.match(code,/getNextAction/,'Missing read-only action getter in '+file);
  assert.match(code,/workshopNextAction/,'Missing shared pure action derivation in '+file);
 }
 const root=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8');
 assert.match(root,/nextAction:getNextAction\(\)/);assert.match(root,/\.getNextAction\?\.\(\)/);
});
test('unrelated pixel loading cannot hide an owned recovery and invalid rectangles stay edits',async()=>{
 const {workshopNextAction}=await load(),state=guideState();state.pending='1'.repeat(32);
 const recovering=workshopNextAction(state,guideSource,'tiles',{plans:p,loading:'pixels',recoverAvailable:true});
 assert.equal(recovering.phase,'recover');assert.equal(recovering.action.id,'tiles-recover');
 const bad=[...p.slice(0,2),{...p[2],bounds:[-1,0,40,40]}];
 const edit=workshopNextAction(guideState(),guideSource,'bench',{plans:bad,runEnabled:true});
 assert.equal(edit.phase,'edit');assert.equal(edit.action.id,'bench-editor');
});
test('unknown tool names never produce an action outside the closed IDs',async()=>{
 const {workshopNextAction}=await load();
 for(const tool of ['unknown','toString','constructor']){
  const value=workshopNextAction(guideState(),guideSource,tool,{plans:null});
  assert.equal(value.phase,'blocked');assert.equal(value.action,null);
 }
});
test('a disabled experiment editor is not offered as the next required action',async()=>{
 const {workshopNextAction}=await load();
 const value=workshopNextAction(guideState(),guideSource,'scan',{plans:[],editorEnabled:false});
 assert.equal(value.phase,'blocked');assert.equal(value.action,null);
});
function harness(){let active=null,stopped=false;const rows=[],sent=[],pending=[],seen=[];return {rows,sent,pending,seen,stop:()=>stopped=true,io:{find:request=>rows.find(r=>JSON.stringify(r.request)===JSON.stringify(request)),read:async id=>rows.find(r=>r.id===id),newId:()=>String(sent.length+1).padStart(32,'0'),setPending:id=>{active=id;pending.push(id);},submit:async(id,request)=>{assert.equal(active,id);sent.push(structuredClone(request));return{id,request,status:'running'};},wait:async row=>({...row,status:'completed'}),record:async row=>{rows.push(row);seen.push(row);},controlPass:()=>true,shouldStop:()=>stopped,progress:()=>{}}};}
test('declared conditions use one serial owner and record pending before admission',async()=>{const {runDeclared}=await load(),h=harness();const r=await runDeclared(p,h.io);assert.equal(r.visited,3);assert.deepEqual(h.sent,p);assert.equal(h.pending.filter(x=>x===null).length,3);assert.equal(h.rows.length,3);});
test('Stop during accepted pair records it and never submits the next condition',async()=>{const {runDeclared}=await load(),h=harness();h.io.wait=async r=>{h.stop();return{...r,status:'completed'};};const r=await runDeclared(p,h.io);assert.equal(h.sent.length,1);assert.equal(h.rows.length,1);assert.equal(r.stopped,true);});
test('completed identical conditions are read without another native submission',async()=>{const {runDeclared}=await load(),h=harness();h.rows.push(...p.map((request,i)=>({id:String(i+1).padStart(32,'0'),request,status:'completed'})));await runDeclared(p,h.io);assert.equal(h.sent.length,0);assert.equal(h.seen.length,3);});
test('serial receipts distinguish newly computed inputs from exact completed reuse',async()=>{
 const {runDeclared}=await load(),h=harness(),origins=[];
 h.rows.push({id:'a'.repeat(32),request:p[0],status:'completed'});
 const record=h.io.record;h.io.record=async(row,request,origin)=>{origins.push(origin);await record(row,request);};
 const done=await runDeclared(p,h.io);
 assert.deepEqual(origins.map(v=>v.origin),['reused','computed','computed']);
 assert.equal(origins[0].submittedId,null);assert.equal(origins[0].requestId,'a'.repeat(32));
 assert.equal(done.computed.length,2);assert.deepEqual(done.reused,['a'.repeat(32)]);
});
test('server deduplication is reported as reuse even after a new command was proposed',async()=>{
 const {runDeclared}=await load(),h=harness();let origin;
 h.io.submit=async(id,request)=>({id:'d'.repeat(32),request,status:'completed'});
 h.io.record=async(row,request,metadata)=>{origin=metadata;};
 const done=await runDeclared([p[0]],h.io);
 assert.equal(origin.origin,'reused');assert.equal(origin.requestId,'d'.repeat(32));
 assert.deepEqual(done.computed,[]);assert.deepEqual(done.reused,['d'.repeat(32)]);
});
test('common execution notice never calls cached, draft or uncertain work fresh inference',async()=>{
 const {executionNotice}=await load();assert.equal(typeof executionNotice,'function');
 const base={ready:true,tool:'paint',sourceId:'photo',sourceHash:'a'.repeat(64),remaining:59};
 assert.match(executionNotice(base).title,/Ready for real inference/);
 const lastRun={sourceId:'photo',sourceHash:'a'.repeat(64),tool:'paint',phase:'completed',entries:[{id:'a'.repeat(32),status:'completed',origin:'reused'}]};
 const cached=executionNotice({...base,lastRun});assert.match(cached.title,/Loaded completed results/);assert.match(cached.detail,/0 new/);
 const fresh=executionNotice({...base,lastRun:{...lastRun,entries:[{id:'b'.repeat(32),status:'completed',origin:'computed'}]}});
 assert.match(fresh.title,/Last Run completed/);assert.match(fresh.detail,/1 new/);assert.match(fresh.detail,/new edits remain drafts/i);
 const other=executionNotice({...base,sourceHash:'c'.repeat(64),lastRun});assert.match(other.title,/Ready for real inference/);
 const queued=executionNotice({...base,busy:true,pending:'c'.repeat(32),activeStatus:'queued'});assert.match(queued.title,/Accepted/);assert.doesNotMatch(queued.title,/Running/);
 assert.match(executionNotice({...base,busy:true,pending:'c'.repeat(32),activeStatus:'running'}).title,/Running A17/);
 assert.match(executionNotice({...base,pending:'c'.repeat(32),activeStatus:'running'}).title,/Recover/);
 assert.match(executionNotice({...base,tool:'reel'}).title,/Saved response playback/);
 assert.match(executionNotice({...base,tool:'compare',viewMode:'branches'}).title,/Inspecting/);
});
test('a common visible execution receipt accompanies every native image tool',()=>{
 const html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8'),source=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8');
 assert.match(html,/id="workshop-execution-receipt"/);assert.match(html,/id="run-receipt-title"/);
 assert.match(source,/executionNotice/);assert.match(source,/lastRun/);
});
test('zero-cost commands distinguish completed, failed, mixed and uncertain cached owners',async()=>{
 const {commandPlanState}=await load();assert.equal(typeof commandPlanState,'function');
 const rows=statuses=>p.map((request,i)=>({id:String(i),request,status:statuses[i]}));
 assert.equal(commandPlanState(p,rows(['completed','completed','completed'])).phase,'completed');
 assert.equal(commandPlanState(p,rows(['failed','failed','failed'])).phase,'failed');
 assert.equal(commandPlanState(p,rows(['completed','failed','completed'])).blocked,true);
 assert.equal(commandPlanState(p,rows(['completed','running','completed'])).phase,'pending');
 assert.equal(commandPlanState(p,rows(['completed','custody_failed','completed'])).phase,'pending');
 assert.equal(commandPlanState(p,[]).phase,'new');
 assert.equal(commandPlanState(p,rows([undefined,undefined,undefined])).phase,'recorded');
});
test('tool activity uses accepted receipts, not the busy interaction lock',async()=>{
 const {executionActivity}=await load();assert.equal(typeof executionActivity,'function');
 const base={busy:true,pending:null,records:new Map(),server:{rows:[]}};
 assert.match(executionActivity(base).title,/Preparing/);
 assert.match(executionActivity({...base,lastRun:{phase:'reuse'}}).title,/Loading stored/);
 const row={id:'a',status:'queued'};
 assert.match(executionActivity({...base,pending:'a',records:new Map([['a',row]])}).title,/Accepted/);
 assert.match(executionActivity({...base,pending:'a',records:new Map([['a',{...row,status:'running'}]])}).title,/Running/);
 assert.doesNotMatch(executionActivity({...base,pending:'a',records:new Map([['a',{...row,status:'custody_failed'}]])}).title,/Running/);
});
test('cached failure halts the plan and is not automatically retried',async()=>{const {runDeclared}=await load(),h=harness();h.rows.push({id:'f'.repeat(32),request:p[0],status:'failed'});await assert.rejects(runDeclared(p,h.io),/did not complete/);assert.equal(h.sent.length,0);assert.equal(h.seen.length,1);});
test('failed PNG parity prevents every intervention',async()=>{const {runDeclared}=await load(),h=harness();h.io.controlPass=()=>false;await assert.rejects(runDeclared(p,h.io),/control did not match/);assert.deepEqual(h.sent.map(x=>x.kind),['original','control']);});
test('lost admission keeps the exact pending ID and stops',async()=>{const {runDeclared}=await load(),h=harness();h.io.submit=async()=>{throw Error('connection lost');};await assert.rejects(runDeclared(p,h.io),/connection lost/);assert.deepEqual(h.pending,['0'.repeat(31)+'1']);assert.equal(h.seen.length,0);});
test('a receipt for another input is not accepted and keeps recovery ownership',async()=>{const {runDeclared}=await load(),h=harness();h.io.wait=async row=>({...row,status:'completed',request:{...row.request,case_id:'other'}});await assert.rejects(runDeclared(p,h.io),/receipt.*declared input/i);assert.ok(h.pending.at(-1));assert.equal(h.seen.length,0);});
test('empty protocol submits nothing including controls',async()=>{const {runDeclared}=await load(),h=harness();const r=await runDeclared([],h.io);assert.equal(r.visited,0);assert.equal(h.sent.length,0);});
test('a caller edit after start cannot change the declared plan',async()=>{const {runDeclared}=await load(),h=harness(),input=structuredClone(p);h.io.progress=()=>{input[2].bounds[0]=5;};await runDeclared(input,h.io);assert.equal(h.sent[2].bounds[0],0);});
test('protocol history and selected step survive snapshots without serializing outputs',()=>{const s={caseId:'photo',bounds:[0,0,40,40],selected:'id',pending:null,reduced:false,lastPlan:[],pins:[],experiments:[{kind:'scan'}],activeExperiment:0,selectedStep:'cell-4'};const saved=sessionSnapshot(s);assert.deepEqual(saved.experiments,s.experiments);assert.equal(saved.activeExperiment,0);assert.equal(saved.selectedStep,'cell-4');s.experiments[0].kind='zoom';assert.equal(saved.experiments[0].kind,'scan');});
test('new experiments are additive and served by the same workshop owner',()=>{const html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8'),server=readFileSync(new URL('../../../tools/workshop/serve_counterexample_workshop.py',import.meta.url),'utf8');for(const name of ['Region Scanner','Zoom Ladder','id="experiment-lab"','id="test"','id="lookalikes"'])assert.ok(html.includes(name),name);for(const name of ['workshop-protocols.mjs','workshop-execution.mjs','workshop-experiment-view.mjs','workshop-experiments.css'])assert.ok(server.includes(name),name);});
