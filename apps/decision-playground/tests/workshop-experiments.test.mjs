import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createProtocol} from '../workshop-protocols.mjs';
test('experiment action facts are safely readable before any source or draft is opened',async()=>{
 const {connectExperiments}=await import('../workshop-experiments.mjs'),previous=globalThis.document;
 const root={open:false,classList:{add(){}},ownerDocument:{defaultView:{}},setAttribute(){},addEventListener(){},querySelectorAll:()=>[],querySelector:()=>null};
 const nodes=new Map();globalThis.document={querySelector(selector){if(selector==='#experiment-lab')return root;if(!nodes.has(selector))nodes.set(selector,{});return nodes.get(selector);}};
 try{
  const state={server:{cases:[],rows:[]},records:new Map(),experiments:[]};
  const controller=connectExperiments({state,current:()=>null,names:()=>[],remember(){},say(){},execute(){throw Error('No execution allowed');},recover(){},restoreTrial(){},choose(){}});
  assert.equal(controller.getNextAction().phase,'blocked');
 }finally{globalThis.document=previous;}
});
test('duel opening states three primary views plus the unchanged auxiliary request and exact counts',async()=>{
 const {experimentOpeningMessage}=await import('../workshop-experiments.mjs');
 const source={id:'photo',image:{sha256:'a'.repeat(64),width:300,height:240}},p=createProtocol('duel',source,{bounds:[30,24,240,192]});
 const fresh=experimentOpeningMessage(p,[]);
 assert.match(fresh,/3 primary views/);assert.match(fresh,/original-byte auxiliary/);assert.match(fresh,/4 new/);
 const cached=p.requests.slice(0,2).map(request=>({request,status:'completed',source_sha256:p.source_sha256}));
 assert.match(experimentOpeningMessage(p,cached),/2 new/);assert.match(experimentOpeningMessage(p,cached),/2 reused/);
});
test('all declared context rounds retain source order and failed outcomes with the whole control',async()=>{
 const {measuredDuelRounds}=await import('../workshop-experiments.mjs');
 const source={id:'photo',image:{sha256:'a'.repeat(64),width:300,height:240}};
 const first=createProtocol('duel',source,{bounds:[30,24,240,192]}),second=createProtocol('duel',source,{bounds:[40,34,200,180]});
 const rows=[{id:'1'.repeat(32),status:'failed',request:first.requests[2],source_sha256:first.source_sha256}];
 const rounds=measuredDuelRounds([first,second],source,rows);
 assert.deepEqual(rounds.map(r=>r.index),[0,1]);
 assert.equal(rounds[0].context.views[0].request.kind,'control');
 assert.equal(rounds[0].context.views[1].status,'failed');
 assert.equal(rounds[1].context.views[1].status,'missing');
});
test('opening a previously measured plan does not invite another model run',async()=>{
 const {experimentOpeningMessage}=await import('../workshop-experiments.mjs');assert.equal(typeof experimentOpeningMessage,'function');
 const p={requests:[{case_id:'photo',kind:'original',bounds:null}]};
 assert.match(experimentOpeningMessage(p,[]),/Run A17 \+ B17/);
 assert.match(experimentOpeningMessage(p,[{request:p.requests[0],status:'completed'}]),/No new tests needed/);
 assert.doesNotMatch(experimentOpeningMessage(p,[{request:p.requests[0],status:'failed'}]),/completed successfully/i);
});

test('the measured selector identifies only the exact current declared experiment',async()=>{
 const {activeExperimentIndex}=await import('../workshop-experiments.mjs');assert.equal(typeof activeExperimentIndex,'function');const a={kind:'duel',case_id:'a',source_sha256:'a'.repeat(64),options:{bounds:[1,2,40,50]}},b={...a,kind:'zoom'};
 assert.equal(activeExperimentIndex([a,b],0,structuredClone(a)),0);assert.equal(activeExperimentIndex([a,b],0,b),null);assert.equal(activeExperimentIndex([a,b],0,{...a,case_id:'b'}),null);assert.equal(activeExperimentIndex([a,b],0,{...a,source_sha256:'b'.repeat(64)}),null);assert.equal(activeExperimentIndex([a,b],3,a),null);assert.equal(activeExperimentIndex([a,b],null,a),null);
});

test('declared protocol is cloned and repeated exact protocols reuse their history entry',async()=>{
 const {retainExperiment}=await import('../workshop-experiments.mjs');
 const p={kind:'scan',source_sha256:'a'.repeat(64),requests:[{kind:'cover',bounds:[0,0,32,32]}]};
 const first=retainExperiment([],p);assert.equal(first.index,0);assert.equal(first.history.length,1);
 const again=retainExperiment(first.history,p);assert.equal(again.index,0);assert.equal(again.history.length,1);
 p.requests[0].bounds[0]=12;assert.equal(first.history[0].requests[0].bounds[0],0);
});
test('history capacity refuses a new protocol instead of dropping prior declarations',async()=>{
 const {retainExperiment}=await import('../workshop-experiments.mjs');
 const all=Array.from({length:24},(_,i)=>({kind:'zoom',focus:i})),before=structuredClone(all);
 assert.throws(()=>retainExperiment(all,{kind:'scan'}),/No history was removed|no history was removed/);
 assert.deepEqual(all,before);assert.equal(retainExperiment(all,all[12]).index,12);
});
test('instrument controller delegates native execution and exports plans plus all measured steps',()=>{
 const code=readFileSync(new URL('../workshop-experiments.mjs',import.meta.url),'utf8');
 assert.doesNotMatch(code,/fetch\(|XMLHttpRequest|method:'POST'/);
 assert.match(code,/await execute\(protocol.kind,protocol\)/);
 assert.match(code,/return experimentExport\(state,payload\)/);
 assert.match(code,/state\.stop=true/);
});

test('export derives measurements from its fresh receipt snapshot and retains exact configured selection',async()=>{
 const module=await import('../workshop-experiments.mjs');
 assert.equal(typeof module.experimentExport,'function','Fresh-snapshot experiment export is not implemented');
 const source={id:'photo',image:{sha256:'a'.repeat(64),width:300,height:300}};
 const protocol=createProtocol('scan',source),request=protocol.steps[0].request;
 const probabilities=Array(102).fill(0);probabilities[0]=1;
 const result={models:{A:{prediction:{class_id:0,probabilities}},B:{prediction:{class_id:0,probabilities}}}};
 const row={id:'1'.repeat(32),status:'completed',source_sha256:source.image.sha256,request,result,dimensions:[300,300]};
 const state={experiments:[protocol],experimentDraft:protocol,activeExperiment:0,selectedStep:protocol.steps[0].id,records:new Map()};
 const payload={results:[row],state:{cases:[source]}};
 const exported=module.experimentExport(state,payload);
 assert.equal(exported.declared_experiments[0].measurements.completed,1);
 assert.equal(exported.experiment_context.selected_step,protocol.steps[0].id);
 assert.equal(exported.experiment_context.active_experiment_index,0);
 assert.deepEqual(exported.experiment_context.draft,protocol);
 assert.equal(exported.experiment_context.draft_measurements.completed,1);
 assert.equal(state.records.size,0,'Export must not mutate the screen cache');
 const different=createProtocol('zoom',source,{focus:[.2,.4]});
 const moved=module.experimentExport({...state,experimentDraft:different,selectedStep:'missing'},payload);
 assert.equal(moved.experiment_context.active_experiment_index,null);
 assert.equal(moved.experiment_context.selected_step,null);
 assert.deepEqual(moved.experiment_context.draft.options.focus,[.2,.4]);
});
test('browser export passes the complete fetched snapshot rather than using the screen cache',()=>{
 const code=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8');
 assert.ok(code.includes('experiments?.export(payload)'),'The exporter must receive the fetched snapshot');
 assert.ok(!code.includes('experiments?.export()'),'The exporter must not use a stale client cache');
 assert.ok(code.includes('||experimentExport(state,payload)'),'Declarations must survive optional view-load failure');
});
