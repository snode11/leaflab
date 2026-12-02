import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import {plan,required,key} from '../workshop-model.mjs';
import {commandPlanState} from '../workshop-execution.mjs';
import {createProtocol} from '../workshop-protocols.mjs';
import {comparisonUsage} from '../workshop-reel-model.mjs';
import {canRunInputs,unlimitedRuns,capacityLabel} from '../workshop-capacity.mjs';

const source={id:'generated',title:'Generated source',image:{sha256:'a'.repeat(64),width:300,height:240,url:'/workshop/source-images/generated'},origin:{kind:'reviewed'}};
const bounds=[60,48,240,192],names=Array.from({length:102},(_,i)=>'Class '+i);
function records(requests){return requests.map((request,i)=>({id:(i+1).toString(16).padStart(32,'0'),request,status:'completed',source_sha256:source.image.sha256,dimensions:request.kind==='crop'?[request.bounds[2]-request.bounds[0],request.bounds[3]-request.bounds[1]]:[300,240],result:{models:Object.fromEntries(['A','B'].map(arm=>[arm,{prediction:{class_id:0,probabilities:[.8,.2,...Array(100).fill(0)]}}]))}}));}

test('Bench permits exact saved Loads without checkpoints but keeps every new or pending input blocked',()=>{
 const nodes=new Map(),node=id=>{if(!nodes.has(id))nodes.set(id,{disabled:false,hidden:false,textContent:'',innerHTML:'',setAttribute(){},querySelectorAll:()=>[]});return nodes.get(id);};
 const requests=[...new Map(['microscope','sweep','whole','stress'].flatMap(tool=>plan(tool,source.id,bounds,300,240)).map(r=>[key(r),r])).values()];
 const state={caseId:source.id,bounds,photo:{sha256:source.image.sha256},library:[],server:{rows:records(requests),remaining:0,ready:{ready:false}}};
<<<<<<< HEAD:apps/decision-playground/tests/workshop-cache-controls.test.mjs
 const code=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8'),body=code.slice(code.indexOf('function updateActions()'),code.indexOf('async function switchLab('));
 const refresh=()=>runInNewContext(body+'\nupdateActions();',{state,current:()=>source,$:node,plan,required,commandPlanState,document:{body:{classList:{toggle(){}}}},renderResultContext(){},updateInstruments(){},renderExecutionReceipt(){},experiments:null,painting:null,reel:null,tiling:null,comparison:null});
=======
 const code=readFileSync(new URL('./workshop.mjs',import.meta.url),'utf8'),body=code.slice(code.indexOf('function updateActions()'),code.indexOf('async function switchLab('));
 const refresh=()=>runInNewContext(body+'\nupdateActions();',{state,current:()=>source,$:node,plan,required,commandPlanState,canRunInputs,document:{body:{classList:{toggle(){}}}},renderResultContext(){},updateInstruments(){},renderExecutionReceipt(){},experiments:null,painting:null,reel:null,tiling:null,comparison:null});
>>>>>>> origin/codex/team-demo-2026-10-26:apps/decision-playground/workshop-cache-controls.test.mjs
 refresh();for(const id of ['test','sweep','whole','stress'])assert.equal(node('#'+id).disabled,false,id+' should load its exact saved inputs');
 state.server.rows=state.server.rows.filter(r=>r.request.kind!=='blur');state.server.remaining=20;refresh();
 assert.equal(node('#stress').disabled,true,'A missing input still needs checkpoints');assert.equal(node('#whole').disabled,false);
 state.server={...state.server,rows:[],ready:{ready:true},limit:null,remaining:null,run_policy:'local_unlimited'};refresh();
 for(const id of ['test','sweep','whole','stress'])assert.equal(node('#'+id).disabled,false,id+' should allow a fresh local input');
 state.pending='f'.repeat(32);refresh();for(const id of ['test','sweep','whole','stress'])assert.equal(node('#'+id).disabled,true);
});

for(const kind of ['scan','zoom'])test(`${kind} controller loads zero-new plans without checkpoints and refuses fresh or unresolved plans`,async()=>{
 const {connectExperiments}=await import('../workshop-experiments.mjs'),previous=globalThis.document,nodes=new Map();
 const root={open:false,innerHTML:'',ownerDocument:{defaultView:{}},classList:{add(){},toggle(){}},setAttribute(){},contains:()=>false,querySelector:()=>null,querySelectorAll:()=>[],addEventListener(){},showModal(){this.open=true;},close(){this.open=false;}};
 globalThis.document={querySelector(selector){if(selector==='#experiment-lab')return root;if(!nodes.has(selector))nodes.set(selector,{});return nodes.get(selector);}};
 const protocol=createProtocol(kind,source),rows=records(protocol.requests),state={caseId:source.id,bounds,photo:{sha256:source.image.sha256},server:{cases:[source],rows,remaining:0,ready:{ready:false}},records:new Map(rows.map(r=>[r.id,r])),experiments:[],experimentDrafts:[],experimentDraft:protocol,selectedStep:protocol.steps[0].id};
 let executions=0;
 try{
  const app=connectExperiments({state,current:()=>source,names:()=>names,remember(){},say(){},execute(){executions++;},recover(){},restoreTrial(){},choose(){}});app.open(kind);
  const run=()=>root.innerHTML.match(/<button[^>]*data-action="run"[^>]*>/)?.[0];
  assert.ok(run());assert.doesNotMatch(run(),/ disabled/,'The exact saved plan must not depend on model files');assert.match(root.innerHTML,/Load completed/);
  assert.match(root.innerHTML,/0 inputs remaining/);
  state.server.rows=rows.slice(0,-1);state.records.delete(rows.at(-1).id);state.server.remaining=20;app.render();assert.match(run(),/ disabled/);
  state.server.rows=rows;state.records.set(rows.at(-1).id,rows.at(-1));state.pending='f'.repeat(32);app.render();assert.match(run(),/ disabled/);assert.match(root.innerHTML,/data-action="recover"[^>]*>/);
  assert.equal(executions,0);
 }finally{globalThis.document=previous;}
});

test('Bench labels the shared Tomato/Flowers allowance as inputs, not paired Flowers tests',async()=>{
 const code=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8'),body=code.match(/async function refresh\(\)\{[^\n]+\}/)[0];
 const capacity={},state={},server={cases:[],remaining:42,limit:128,ready:{ready:true}};
 await runInNewContext(body+'\nrefresh();',{state,api:async()=>server,$:()=>capacity,checkedSource:s=>s,names:()=>[],unlimitedRuns,capacityLabel,renderSources(){},renderLedger(){},updateActions(){}});
 assert.match(capacity.textContent,/42 \/ 128 inputs remaining/);assert.doesNotMatch(capacity.textContent,/paired tests/);
});
test('comparison costs and exhaustion retain input units for the shared allowance',()=>{
 const server={remaining:42,limit:128,rows:[],ready:{ready:true,models:{A:{id:'flowers_fixed:ordinary:17',checkpoint_sha256:'b'.repeat(64)},B:{id:'flowers_fixed:view_matched:17',checkpoint_sha256:'c'.repeat(64)}}}};
 assert.match(comparisonUsage({server,mode:'image',editing:true,plan:{cost:2,allowed:true}}).cost,/42 inputs remaining/);
 assert.match(comparisonUsage({server:{...server,remaining:0},mode:'image',editing:true,plan:{cost:2,allowed:false}}).cost,/128 \/ 128 inputs used/);
});
