import test from 'node:test';
import assert from 'node:assert/strict';
import {sweep} from './workshop-model.mjs';
import {emptyMask, encodeMask, paintPlan} from './workshop-paint-model.mjs';
import {createProtocol} from './workshop-protocols.mjs';
import {tilePlan,IDENTITY,SCATTER} from './workshop-tiles-model.mjs';

async function model() {
  return import('./flower-lab-model.mjs');
}

// Deliberately synthetic test records: no private photograph or saved inference fixture.
const source = {id:'flowers-74', image:{sha256:'a'.repeat(64), width:667, height:500}};
const bounds = [167,125,500,375];
const request = (kind, extra={}) => ({case_id:source.id, kind, bounds:null, ...extra});
const whole = () => [request('original'), request('control')];
const cropPlan = () => [...whole(), request('crop', {bounds:[...bounds]})];
function paintedMask() { const mask = emptyMask(); mask.fill(1, 0, 32768); return mask; }
function scores(first, second) { return [first, second, ...Array(100).fill(0)]; }
function record(req=request('control'), status='completed', id='1') {
  const result = {task_id:'flowers', models:Object.fromEntries(['A','B'].map((arm, index) => [arm, {
    model:{id:`flowers_fixed:${index ? 'view_matched' : 'ordinary'}:17`,
      checkpoint_sha256:(index ? 'b' : 'c').repeat(64), class_map_sha256:'d'.repeat(64),
      preprocessing_id:'flowers102_original_ten224_v1', architecture:'Compact102'},
    prediction:{class_id:index, probabilities:index ? scores(.3,.7) : scores(.8,.2)}
  }]))};
  return {id:id.repeat(32), request:structuredClone(req), status, source_sha256:source.image.sha256,
    dimensions:req.kind === 'crop' ? [req.bounds[2]-req.bounds[0],req.bounds[3]-req.bounds[1]] : [667,500],
    ...(status === 'completed' ? {result} : {})};
}
const rowsFor = requests => requests.map((req, index) => record(req, 'completed', String(index+1)));
const server = (rows=[], extra={}) => ({cases:[source], rows, remaining:25, ready:{ready:true}, ...extra});

test('explicit local no-cap policy admits every tool without inventing a remaining allowance',async()=>{
 const {actionState,draftPlan}=await model();
 const snapshot=server([],{used:160,limit:null,remaining:null,run_policy:'local_unlimited'});
 for(const draft of [{mode:'crop',bounds},{mode:'duel',bounds},{mode:'paint',mask:paintedMask(),paintMode:'keep'},
  {mode:'scan'},{mode:'zoom',focus:[.5,.5]},{mode:'tiles',order:[...SCATTER]},{mode:'stress',stress:'blur'}]){
  const action=actionState(draftPlan(source,draft),snapshot);
  assert.equal(action.disabled,false,draft.mode);assert.match(action.label,/Run/);
 }
 const pending={id:'f'.repeat(32),status:'running',request:request('grayscale')};
 assert.equal(actionState(cropPlan(),{...snapshot,rows:[pending]}).disabled,true);
 assert.equal(actionState(cropPlan(),{...snapshot,ready:{ready:false}}).disabled,true);
 assert.equal(actionState(cropPlan(),{...snapshot,run_policy:undefined}).disabled,true,'Unknown capacity is not permission');
});

test('restored tools use the original canonical experiment plans and exact controls',async()=>{
 const {draftPlan}=await model();
 assert.deepEqual(draftPlan(source,{mode:'duel',bounds}),createProtocol('duel',source,{bounds}).requests);
 assert.deepEqual(draftPlan(source,{mode:'scan'}),createProtocol('scan',source).requests);
 assert.deepEqual(draftPlan(source,{mode:'zoom',focus:[.3,.7]}),createProtocol('zoom',source,{focus:[.3,.7]}).requests);
 assert.deepEqual(draftPlan(source,{mode:'tiles',order:[...SCATTER]}),tilePlan(source,SCATTER));
 assert.equal(draftPlan(source,{mode:'tiles',order:[...IDENTITY]}).length,3,'Intact control is not duplicated');
 for(const draft of [{mode:'zoom',focus:[2,0]},{mode:'zoom',focus:[NaN,.5]},{mode:'tiles',order:[0,0,2,3,4,5,6,7,8]}])assert.throws(()=>draftPlan(source,draft));
});

test('batch step inventory retains every unmeasured or failed position, without invented answers',async()=>{
 const {experimentSteps,draftPlan}=await model();
 const draft={mode:'scan'},steps=experimentSteps(source,draft);
 assert.equal(steps.length,9);assert.deepEqual(steps.map(s=>s.request),draftPlan(source,draft).slice(2));
 assert.equal(steps[0].label,'Row 1, column 1');assert.equal(steps[8].label,'Row 3, column 3');
 assert.equal(experimentSteps(source,{mode:'zoom',focus:[.5,.5]}).length,5);
 assert.equal(experimentSteps(source,{mode:'duel',bounds}).length,2);
 assert.equal(experimentSteps(source,{mode:'tiles',order:[...SCATTER]}).length,2,'Intact and changed tile grids both visible');
 assert.ok(steps.every(s=>!('score' in s)&&!('prediction' in s)));
});

test('edge-deduplicated sweep labels follow the actual surviving crop positions',async()=>{
 const {experimentSteps}=await model();
 const steps=experimentSteps(source,{mode:'stress',stress:'sweep',bounds:[0,50,100,150]});
 assert.equal(steps.length,2);assert.deepEqual(steps[1].request.bounds,[35,50,135,150]);
 assert.equal(steps[1].label,'Position 2');
});

test('Zoom labels describe actual clamped geometry, not a nominal twenty-percent crop',async()=>{
 const {experimentSteps,draftPlan}=await model(),tiny={...source,image:{...source.image,width:64,height:64}},draft={mode:'zoom',focus:[.5,.5]};
 const steps=experimentSteps(tiny,draft);
 assert.equal(steps.length,4);assert.equal(steps.at(-1).shortLabel,'50%');
 assert.match(steps.at(-1).label,/50%.*32 × 32.*minimum/i);
 assert.deepEqual(draftPlan(tiny,draft),createProtocol('zoom',tiny,{focus:draft.focus}).requests,'Presentation does not alter scientific request geometry');
});

test('all prior input kinds can be restored to an exact editable draft without inference',async()=>{
 const {draftFromRequest,draftPlan}=await model();
 for(const req of [request('keep',{bounds}),request('cover',{bounds}),request('tiles',{order:[...SCATTER]}),request('crop',{bounds}),request('blur')]){
  const draft=draftFromRequest(source,req);assert.ok(draftPlan(source,draft).some(r=>JSON.stringify(r)===JSON.stringify(req)));
 }
 const hidden=draftFromRequest(source,request('cover',{bounds}));assert.equal(hidden.mode,'duel');
 assert.throws(()=>draftFromRequest(source,{...request('crop',{bounds}),case_id:'other'}));
});

test('branch balance converts overview weight correctly and preserves the deployed result',async()=>{
 const {branchBalance}=await model(),row=record();
 for(const arm of ['A','B']){
  row.result.models[arm].branches={overview_probabilities:scores(.8,.2),detail_probabilities:scores(.1,.9)};
  row.result.models[arm].prediction={class_id:1,probabilities:scores(.45,.55)};
 }
 const before=structuredClone(row);
 assert.deepEqual(branchBalance(row,50).A.probabilities,row.result.models.A.prediction.probabilities);
 assert.equal(branchBalance(row,50).recorded,true);
 assert.equal(branchBalance(row,100).A.winner,0);
 assert.equal(branchBalance(row,0).A.winner,1);
 assert.ok(Math.abs(branchBalance(row,60).A.score-.52)<1e-12);
 assert.equal(branchBalance(row,60).recorded,false);
 assert.deepEqual(row,before,'The calculator cannot mutate the native answer');
 for(const weight of [-1,101,NaN,undefined])assert.throws(()=>branchBalance(row,weight));
 row.result.models.A.prediction.probabilities=scores(.1,.9);
 assert.throws(()=>branchBalance(row,60),/reproduce/);
});

test('original draft declares the original bytes and whole-image PNG only', async () => {
  const {draftPlan} = await model();
  assert.deepEqual(draftPlan(source, {mode:'original'}), whole());
});

test('crop draft adds only the exact crop and detaches mutable bounds', async () => {
  const {draftPlan} = await model(), draft = {mode:'crop', bounds:[...bounds]};
  const plan = draftPlan(source, draft);
  assert.deepEqual(plan, cropPlan());
  draft.bounds[0] = 0;
  assert.deepEqual(plan[2].bounds, bounds);
  assert.equal(plan.some(req => req.kind === 'cover'), false);
});

test('paint drafts reuse the existing canonical keep/hide mask planner', async () => {
  const {draftPlan} = await model(), mask = paintedMask();
  for (const paintMode of ['keep','hide']) {
    const plan = draftPlan(source, {mode:'paint', paintMode, mask});
    assert.deepEqual(plan, paintPlan(source, mask, `paint_${paintMode}`));
    assert.equal(plan.length, 3);
  }
  const saved = draftPlan(source, {mode:'paint', paintMode:'keep', mask})[2].mask;
  mask.fill(0);
  assert.notEqual(saved, encodeMask(mask));
});

test('blur and grayscale each declare only the chosen stress input', async () => {
  const {draftPlan} = await model();
  for (const stress of ['blur','grayscale']) {
    assert.deepEqual(draftPlan(source, {mode:'stress', stress}), [...whole(), request(stress)]);
  }
});

test('sweep uses existing centre/left/right positions and deduplicates clamped edges', async () => {
  const {draftPlan} = await model();
  for (const rect of [bounds, [0,0,333,250], [0,0,667,500]]) {
    const plan = draftPlan(source, {mode:'stress', stress:'sweep', bounds:[...rect]});
    assert.deepEqual(plan, [...whole(), ...sweep(rect,667,500).map(b => request('crop',{bounds:b}))]);
    assert.equal(new Set(plan.map(req => JSON.stringify(req))).size, plan.length);
  }
  assert.equal(draftPlan(source,{mode:'stress',stress:'sweep',bounds}).length,5);
});

test('draft planning rejects unknown modes, missing choices and invalid masks', async () => {
  const {draftPlan} = await model();
  for (const draft of [null, {}, {mode:'tiles'}, {mode:'stress'}, {mode:'stress',stress:'both'},
    {mode:'paint',paintMode:'keep',mask:emptyMask()}, {mode:'paint',paintMode:'hide',mask:emptyMask().fill(1)},
    {mode:'paint',paintMode:'keep',mask:new Uint8Array(3)}, {mode:'paint',paintMode:'keep',mask:emptyMask().fill(2)},
    {mode:'paint',mask:paintedMask()}, {mode:'original',autoRun:true}]) {
    assert.throws(() => draftPlan(source,draft));
  }
});

test('draft planning validates exact source identity and bounded integer geometry', async () => {
  const {draftPlan} = await model();
  for (const bad of [{...source,id:''},{...source,image:{...source.image,sha256:'unknown'}},
    {...source,image:{...source.image,width:0}},{...source,image:{...source.image,height:Infinity}},
    {...source,image:{...source.image,width:20000000}}]) {
    assert.throws(() => draftPlan(bad,{mode:'original'}));
  }
  for (const bad of [null,[0,0,31,32],[0,0,32,31],[-1,0,100,100],[0,0,668,500],
    [0,0,667,501],[0,0,100.5,100],[20,20,10,10],[0,0,100,100,5]]) {
    assert.throws(() => draftPlan(source,{mode:'crop',bounds:bad}));
    assert.throws(() => draftPlan(source,{mode:'stress',stress:'sweep',bounds:bad}));
  }
});

test('all recorded input labels are readable and immutable', async () => {
  const {labels} = await model();
  for (const kind of ['original','control','crop','cover','keep','paint_keep','paint_hide','blur','grayscale','tiles']) {
    assert.equal(typeof labels[kind], 'string');
    assert.ok(labels[kind].length > 3);
    assert.equal(labels[kind].includes('_'),false);
  }
  assert.ok(Object.isFrozen(labels));
});

test('sourceRows retains every status and order for one exact source without mutation', async () => {
  const {sourceRows} = await model();
  const retained = ['completed','failed','queued','running','admission_uncertain','custody_failed']
    .map((status,index) => record(request('control'),status,String(index+1)));
  const rows = [...retained, {...record(),source_sha256:'f'.repeat(64)},
    {...record(),request:{...request('control'),case_id:'other'}}, {kind:'whole_image_control'}, null];
  const before = structuredClone(rows), result = sourceRows(rows,source);
  assert.deepEqual(result,retained);
  assert.notEqual(result,rows);
  assert.equal(result[0],retained[0]);
  assert.deepEqual(rows,before);
  assert.throws(() => sourceRows(rows,{id:source.id,image:{sha256:''}}));
  assert.throws(() => sourceRows(null,source));
});

test('exactRow matches source bytes and full canonical request, including paint mode/mask and tile order', async () => {
  const {exactRow} = await model(), mask = paintedMask();
  for (const req of [request('crop',{bounds}), request('paint_keep',{mask:encodeMask(mask)}),
    request('tiles',{order:[1,0,2,3,4,5,6,7,8]})]) {
    const wanted = record(req), decoy = {...wanted,source_sha256:'f'.repeat(64)};
    assert.equal(exactRow([decoy,wanted],structuredClone(req),source),wanted);
    assert.equal(exactRow([decoy],req,source),null);
    assert.equal(exactRow([{...wanted,request:{...req,extra:true}}],req,source),null);
  }
  const req = request('paint_keep',{mask:encodeMask(mask)});
  const otherMask = mask.slice(); otherMask[40000] = 1;
  assert.equal(exactRow([record(request('paint_hide',{mask:req.mask})),
    record(request('paint_keep',{mask:encodeMask(otherMask)}))],req,source),null);
  assert.equal(exactRow([record(request('crop',{bounds:[0,0,100,100]}))],request('crop',{bounds}),source),null);
  assert.equal(exactRow([record(request('tiles',{order:[0,1,2,3,4,5,6,7,8]}))],
    request('tiles',{order:[1,0,2,3,4,5,6,7,8]}),source),null);
});

test('exactRow returns failed attempts too, rejects ambiguous matches and never infers fixture labels', async () => {
  const {exactRow} = await model(), req = request('control'), failed = record(req,'failed');
  assert.equal(exactRow([failed],req,source),failed);
  assert.equal(exactRow([{kind:'whole_image_control',status:'completed',source_sha256:source.image.sha256}],req,source),null);
  assert.throws(() => exactRow([record(req),record(req,'completed','2')],req,source),/ambiguous|multiple/i);
  assert.throws(() => exactRow([],request('control',{extra:true}),source));
  assert.throws(() => exactRow([],request('control',{case_id:'other'}),source));
});

test('new action reports exact paired-input cost and completed reuse without editing the snapshot', async () => {
  const {actionState} = await model(), requests = cropPlan(), snapshot = server(rowsFor(whole()));
  const before = structuredClone(snapshot), action = actionState(requests,snapshot);
  assert.deepEqual(Object.keys(action).sort(),['cost','detail','disabled','label','phase','reused']);
  assert.equal(action.phase,'new'); assert.equal(action.disabled,false);
  assert.equal(action.cost,1); assert.equal(action.reused,2);
  assert.match(action.label,/Run/); assert.match(action.detail,/1 new paired input/);
  assert.deepEqual(snapshot,before);
  assert.equal(actionState(requests,server()).cost,3);
});

test('all exact completed inputs offer Load with no runtime or remaining allowance', async () => {
  const {actionState} = await model(), requests = cropPlan();
  const action = actionState(requests,server(rowsFor(requests),{remaining:0,ready:{ready:false}}));
  assert.equal(action.phase,'completed'); assert.equal(action.disabled,false);
  assert.equal(action.cost,0); assert.equal(action.reused,3);
  assert.match(action.label,/Load/); assert.match(action.detail,/no models run/i);
});

test('failed exact inputs cannot become a new request or successful Load', async () => {
  const {actionState} = await model(), requests = cropPlan();
  const rows = [...rowsFor(whole()),record(requests[2],'failed','3')];
  const action = actionState(requests,server(rows));
  assert.equal(action.phase,'failed'); assert.equal(action.disabled,true);
  assert.equal(action.cost,0); assert.equal(action.reused,2);
  assert.match(action.detail,/not retried|no retry/i);
});

test('unresolved global rows block both new work and cached Loads, even on another source', async () => {
  const {actionState} = await model(), requests = cropPlan();
  for (const status of ['queued','running','admission_uncertain','custody_failed']) {
    const active = record(request('control',{case_id:'other-source'}),status,'9');
    for (const completed of [[],rowsFor(requests)]) {
      const action = actionState(requests,server([...completed,active]));
      assert.equal(action.phase,'pending'); assert.equal(action.disabled,true);
      assert.match(action.detail,/existing|same|accepted/i);
    }
  }
  const tomatoPending = {id:'8'.repeat(32),status:'admission_uncertain',request:{case_id:'tomato-native'}};
  assert.equal(actionState(requests,server([],{tomato_rows:[tomatoPending]})).disabled,true);
});

test('pending IDs and busy preparation never imply unconfirmed execution or allow Run', async () => {
  const {actionState} = await model(), requests = cropPlan();
  const pending = actionState(requests,server(),{pending:'9'.repeat(32)});
  assert.equal(pending.phase,'pending'); assert.equal(pending.disabled,true);
  const busy = actionState(requests,server(),{busy:true});
  assert.equal(busy.phase,'busy'); assert.equal(busy.disabled,true);
  assert.match(busy.label,/Preparing/); assert.doesNotMatch(busy.label,/Processing/);
  const running = actionState(requests,server([record(request('blur'),'running')]),{busy:true});
  assert.match(running.label,/Processing/);
  const queued = actionState(requests,server([record(request('blur'),'queued')]),{busy:true});
  assert.match(queued.label,/Queued/); assert.doesNotMatch(queued.label,/Processing/);
});

test('new work is blocked for insufficient, invalid or unavailable allowance/runtime', async () => {
  const {actionState} = await model(), requests = cropPlan(), rows = rowsFor(whole());
  for (const extra of [{remaining:0},{remaining:-1},{remaining:NaN},{remaining:1.5},
    {remaining:undefined},{ready:{ready:false}},{ready:null}]) {
    const action = actionState(requests,server(rows,extra));
    assert.equal(action.phase,'blocked'); assert.equal(action.disabled,true);
    assert.equal(action.cost,1); assert.equal(action.reused,2);
  }
  assert.equal(actionState(requests,server(rows,{remaining:1})).disabled,false);
});

test('empty, malformed, duplicate or multi-source plans cannot offer an action', async () => {
  const {actionState} = await model();
  assert.equal(actionState([],server()).phase,'empty');
  for (const requests of [null,[request('control',{extra:true})],[request('control'),request('control')],
    [request('control'),request('blur',{case_id:'other'})]]) {
    const action = actionState(requests,server());
    assert.equal(action.disabled,true);
    assert.notEqual(action.phase,'new');
  }
});

test('unknown recorded status blocks instead of displaying a Load or silently retrying', async () => {
  const {actionState} = await model();
  const action = actionState(whole(),server([record(request('original')),record(request('control'),'unknown','2')]));
  assert.equal(action.phase,'recorded'); assert.equal(action.disabled,true);
  assert.equal(action.cost,0); assert.equal(action.reused,1);
});

test('common lens compares the same named class for both models, in percentage points', async () => {
  const {commonLens} = await model(), baseline = record(), edited = record(request('crop',{bounds}));
  edited.result.models.A.prediction = {class_id:1,probabilities:scores(.1,.9)};
  edited.result.models.B.prediction = {class_id:0,probabilities:scores(.6,.4)};
  const before = structuredClone([edited,baseline]), lens = commonLens(edited,baseline,1);
  assert.deepEqual(Object.keys(lens),['A','B']);
  assert.deepEqual(Object.keys(lens.A),['before','after','delta']);
  assert.equal(lens.A.before,.2); assert.equal(lens.A.after,.9);
  assert.ok(Math.abs(lens.A.delta-70)<1e-10);
  assert.equal(lens.B.before,.7); assert.equal(lens.B.after,.4);
  assert.ok(Math.abs(lens.B.delta+30)<1e-10);
  assert.deepEqual([edited,baseline],before);
});

test('common lens accepts each supported genuine edit with its matching control', async () => {
  const {commonLens} = await model(), baseline = record();
  for (const req of [request('crop',{bounds}),request('cover',{bounds}),request('keep',{bounds}),
    request('blur'),request('grayscale'),request('paint_keep',{mask:encodeMask(paintedMask())}),
    request('paint_hide',{mask:encodeMask(paintedMask())})]) {
    assert.equal(commonLens(record(req),baseline,101).A.after,0);
  }
  const intact = record(request('tiles',{order:[0,1,2,3,4,5,6,7,8]}));
  const mixed = record(request('tiles',{order:[1,0,2,3,4,5,6,7,8]}));
  assert.equal(commonLens(mixed,intact,0).A.delta,0);
  assert.throws(() => commonLens(mixed,baseline,0));
});

test('original/control rows do not manufacture a zero-change chart', async () => {
  const {commonLens} = await model();
  for (const kind of ['original','control']) assert.throws(() => commonLens(record(request(kind)),record(),1));
  assert.throws(() => commonLens(record(request('blur')),record(request('original')),1));
});

test('common lens rejects unrelated source, missing control, status and geometry', async () => {
  const {commonLens} = await model();
  const mutations = [row => row.request.case_id = 'other',
    row => row.status = 'failed', row => row.dimensions = [1,1],
    row => row.request.bounds = [0,0,999,500], row => row.request.extra = true];
  for (const mutate of mutations) {
    const edited = record(request('crop',{bounds})); mutate(edited);
    assert.throws(() => commonLens(edited,record(),1));
  }
  for (const baseline of [null,record(request('control'),'failed'),record(request('blur'))]) {
    assert.throws(() => commonLens(record(request('crop',{bounds})),baseline,1));
  }
});

test('common lens validates both complete 102-class vectors and the selected class', async () => {
  const {commonLens} = await model();
  for (const classId of [-1,102,1.5,null,undefined,'1']) {
    assert.throws(() => commonLens(record(request('blur')),record(),classId));
  }
  for (const arm of ['A','B']) for (const mutate of [p => p.pop(),p => p[0] = NaN,p => p[0] = -1,
    p => p[0] = Infinity,p => p[0] = 1.1,p => p.fill(0),p => p[99] = .01]) {
    for (const target of ['edited','baseline']) {
      const edited = record(request('blur')), baseline = record();
      mutate((target === 'edited' ? edited : baseline).result.models[arm].prediction.probabilities);
      assert.throws(() => commonLens(edited,baseline,1));
    }
  }
});

test('sparse bounds, tile order and class vectors cannot pass complete-data validation', async () => {
  const {draftPlan,exactRow,commonLens,actionState} = await model();
  const sparseBounds = [0,0,100,100]; delete sparseBounds[2];
  assert.throws(() => draftPlan(source,{mode:'crop',bounds:sparseBounds}));
  const sparseOrder = [0,1,2,3,4,5,6,7,8]; delete sparseOrder[8];
  assert.throws(() => exactRow([],request('tiles',{order:sparseOrder}),source));
  const sparsePlan = whole(); delete sparsePlan[1];
  assert.equal(actionState(sparsePlan,server(rowsFor(whole()))).disabled,true);
  for (const target of ['edited','baseline']) {
    const edited = record(request('blur')), baseline = record();
    const vector = (target === 'edited' ? edited : baseline).result.models.A.prediction.probabilities;
    delete vector[101];
    assert.throws(() => commonLens(edited,baseline,101));
  }
});

test('a global Tomato owner blocks Flower Lab without claiming A17/B17 is processing', async () => {
  const {actionState} = await model();
  const owner = {id:'9'.repeat(32),status:'running',request:{case_id:'tomato'}};
  const action = actionState(whole(),server([],{tomato_rows:[owner]}),{busy:true,pending:owner.id});
  assert.equal(action.disabled,true); assert.equal(action.phase,'pending');
  assert.match(action.label,/Processing/); assert.doesNotMatch(action.label,/A17|B17/);
});
