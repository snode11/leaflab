import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {sweep} from './workshop-model.mjs';
import {emptyMask, encodeMask, paintPlan} from './workshop-paint-model.mjs';
import {createProtocol} from './workshop-protocols.mjs';
import {tilePlan,IDENTITY,SCATTER} from './workshop-tiles-model.mjs';

async function model() {
  assert.ok(existsSync(new URL('./flower-lab-model.mjs', import.meta.url)), 'Flower Lab pure model is missing');
  return import('./flower-lab-model.mjs');
}

test('compact export keeps every outcome, score, mask and capture hash without duplicated PNG bytes',async()=>{
 const {compactJournalExport}=await model();
 const journal={schema:'leaflab.workshop-export.v1',state:{used:2},results:[{id:'one',request:{mask:'exact-mask'},result:{models:{A:{prediction:{probabilities:[.25,.75]},views:[{rgb_sha256:'a'.repeat(64),data_base64:'large-png'}]}}}},{id:'two',status:'failed'}],tomato_results:[{id:'old-tomato'}],scope:'Original scope'};
 const out=compactJournalExport(journal);
 assert.equal(out.results.length,2);assert.equal(out.tomato_results.length,1);
 assert.equal(out.results[0].request.mask,'exact-mask');
 assert.deepEqual(out.results[0].result.models.A.prediction.probabilities,[.25,.75]);
 assert.equal(out.results[0].result.models.A.views[0].rgb_sha256,'a'.repeat(64));
 assert.equal(out.results[0].result.models.A.views[0].data_base64,undefined);
 assert.equal(journal.results[0].result.models.A.views[0].data_base64,'large-png');
 assert.match(out.image_policy,/omitted/);assert.equal(out.source_schema,journal.schema);
 assert.throws(()=>compactJournalExport({results:[]}),/journal/);
});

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

const openingSHA='e36323bbaf48d7d3cee5723ac01b4d2f225215c8e83fa6eafbd89147a58ef7d4';
const openingPhoto=()=>({id:'upload-'+openingSHA,title:'images-6.jpeg',origin:{kind:'upload'},reference:null,image:{sha256:openingSHA,width:679,height:452}});
const openingRow=kind=>({id:'7'.repeat(32),request:{case_id:'upload-'+openingSHA,kind,bounds:null},status:'completed',source_sha256:openingSHA});

test('the selected opening requires the exact registered photograph and a completed whole-image receipt',async()=>{
 const {preferredOpening,openingExample}=await model(),photo=openingPhoto(),control=openingRow('control'),original=openingRow('original');
 assert.deepEqual(openingExample(photo),{title:'Bird of Paradise',classId:7});
 const selected=preferredOpening([source,photo],[original,control]);
 assert.equal(selected.source,photo);assert.equal(selected.record,control);
 assert.equal(preferredOpening([photo],[original]).record,original);
 assert.equal(photo.reference,null,'A friendly title is not a verified reference label');
 assert.equal(preferredOpening([source],[control]),null);
});

test('the Desktop opening follows exact image bytes, not its filename or the former default',async()=>{
 const {preferredOpening,openingExample}=await model(),photo=openingPhoto();
 const oldSHA='4f13a6b5ebf242fd20b25157d95c0cfb0cfe5f923637614c11dbec3753a7d5e7';
 const former={...openingPhoto(),id:'upload-'+oldSHA,image:{sha256:oldSHA,width:447,height:447}};
 assert.equal(openingExample(former),null);
 assert.equal(preferredOpening([former,photo],[openingRow('control')]).source,photo);
 photo.title='bird-of-paradise.jpeg';
 assert.deepEqual(openingExample(photo),{title:'Bird of Paradise',classId:7});
 assert.equal(preferredOpening([photo],[openingRow('control')]).source,photo);
});

test('missing, failed, mismatched or ambiguous opening receipts cannot select a favourable-looking fallback',async()=>{
 const {preferredOpening,openingExample}=await model();
 for(const mutate of [p=>p.image.sha256='f'.repeat(64),p=>p.id='different-source',p=>p.origin.kind='reviewed']){
  const photo=openingPhoto();mutate(photo);assert.equal(openingExample(photo),null);assert.equal(preferredOpening([photo],[openingRow('control')]),null);
 }
 for(const rows of [[],[{...openingRow('control'),status:'failed'}],[{...openingRow('control'),source_sha256:'f'.repeat(64)}],[{...openingRow('control'),request:{...openingRow('control').request,kind:'crop',bounds:[1,1,100,100]}}],[openingRow('control'),openingRow('control')]]){
  assert.equal(preferredOpening([openingPhoto()],rows),null);
 }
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

test('the seven tools have visible question groups and the shared Flower Lab labels',async()=>{
 const html=readFileSync(new URL('./flower-lab.html',import.meta.url),'utf8');
 for(const [name,modes] of [['Information available',['crop','duel','paint']],['Position and scale',['scan','zoom']],['Arrangement and degradation',['tiles','stress']]]){
  const group=html.match(new RegExp(`<fieldset[^>]*>[\\s\\S]*?<legend>${name}<\\/legend>([\\s\\S]*?)<\\/fieldset>`));
  assert.ok(group,name);for(const mode of modes)assert.match(group[1],new RegExp(`data-mode="${mode}"`));
 }
 assert.match(html,/<title>LeafLab Flower Lab<\/title>/);assert.match(html,/Earlier workbench/);
 assert.doesNotMatch(html,/Alternative workspace|Current demo/);
 assert.match(html,/Pull apart/);assert.match(html,/Response Reel/);assert.match(html,/Whole study/);
 const {actionState}=await model();assert.equal(actionState(whole(),server(rowsFor(whole()))).label,'Load saved result');
});

test('shared theme uses ivory, forest and lilac model identities with readable critical text',()=>{
 const css=readFileSync(new URL('./flower-lab.css',import.meta.url),'utf8');
 assert.match(css,/--porcelain:\s*#F4F1E8/i);assert.match(css,/--ink:\s*#214C3D/i);
 assert.match(css,/--a:\s*#71518A/i);assert.match(css,/--b:\s*#214C3D/i);
 assert.match(css,/--action:\s*#A84D34/i);
 assert.match(css,/\.score-note[^}]*font-size:\s*13px/);
 assert.match(css,/\.tool-group[^}]*min-width:\s*0/);
});

test('missing Tile Lab baseline is described as an intact-grid control',async()=>{
 const {resultMarkup}=await import('./flower-lab-view.mjs');
 const html=resultMarkup(record(request('tiles',{order:[...SCATTER]})),source,Array.from({length:102},(_,i)=>'Flower '+i),null);
 assert.match(html,/No matching intact-grid control/);assert.doesNotMatch(html,/No matching whole-image control/);
});

test('paired answers name the exact deployed students and lead directly to Pull apart',async()=>{
 const {resultMarkup}=await import('./flower-lab-view.mjs');
 const html=resultMarkup(record(),source,Array.from({length:102},(_,i)=>'Flower '+i),null);
 assert.match(html,/Ordinary teaching · A17/);
 assert.match(html,/View-matched teaching · B17/);
 const page=readFileSync(new URL('./flower-lab.html',import.meta.url),'utf8');
 assert.match(page,/id="model-cards"[\s\S]*?id="inspect"[\s\S]*?id="lens"/);
});

test('Pull apart shows the exact overview separately from the nine recorded detail crops',async()=>{
 const {inspectionMarkup}=await import('./flower-lab-view.mjs');
 const row=record(),views=Array.from({length:10},(_,i)=>({mime:'image/png',data_base64:'YWJj',bounds:i?[100,50,300,250]:[0,0,667,500]}));
 row.result.models.A.views=views;
 for(const arm of ['A','B'])row.result.models[arm].branches={overview_probabilities:scores(.8,.2),detail_probabilities:scores(.7,.3)};
 const html=inspectionMarkup(row,Array.from({length:102},(_,i)=>'Flower '+i),3);
 assert.match(html,/class="overview-capture" data-capture="0" aria-pressed="false"/);
 const grid=html.match(/aria-label="Nine actual detail captures">([\s\S]*?)<\/div>/)?.[1]||'';
 assert.deepEqual([...grid.matchAll(/data-capture="(\d+)"/g)].map(m=>Number(m[1])),[1,2,3,4,5,6,7,8,9]);
 assert.match(grid,/data-capture="3" aria-pressed="true"/);
 assert.match(html,/Detail 3 · bounds \[100, 50, 300, 250\]/);
 assert.match(html,/not nine separate predictions/i);
});

function studyFixtures(){
 const seeds=[17,29,43],source={path:'evidence/frozen-source-data/flowers/canonical_test_analysis.json',sha256:'f'.repeat(64)};
 const classes=Array.from({length:102},(_,id)=>({id,support:id<29?61:60,fits:Object.fromEntries(seeds.map(seed=>[seed,{A:{correct:40},B:{correct:44},corrections:4,regressions:0}]))}));
 const mean=correct=>classes.reduce((sum,c)=>sum+correct/c.support,0)/102;
 const means={A:mean(40),B:mean(44),C:mean(45),D:mean(45)};
 const totals={'B-A':[1224,0],'C-A':[1530,0],'C-B':[306,0],'C-D':[3,3]};
 const full={population:{photos:6149,classes:102,seeds,pairedDecisions:18447},source:{...source},
  arms:Object.fromEntries(Object.entries(means).map(([arm,value])=>[arm,{macroRecall:{mean:value}}])),
  contrasts:Object.fromEntries(Object.entries(totals).map(([name,[corrections,regressions]])=>{
   const [candidate,baseline]=name.split('-'),point=means[candidate]-means[baseline];
   return [name,{mean_macro_difference:point,seed_photo_totals:{corrections,regressions,net_correct:corrections-regressions},macroRecallInterval:{bounds:[point-.002,point+.002],point,confidence:.9875,method:'basic'}}];
  }))};
 return {projection:{schema:'leaflab.study-lens.v1',seeds,classes,source},full};
}

test('complete-test gains and harms share a zero-based scale and keep the denominator separate',async()=>{
 const {studyMarkup}=await import('./flower-lab-view.mjs'),{projection,full}=studyFixtures();
 projection.classes[0].fits[17].regressions=102;
 const html=studyMarkup(projection,full);
 assert.match(html,/class="study-outcomes"/);
 assert.match(html,/Corrections[\s\S]*?--outcome-width:100%[\s\S]*?1,224/);
 assert.match(html,/Regressions[\s\S]*?--outcome-width:8\.3333%[\s\S]*?102/);
 assert.match(html,/18,447<\/strong> seed–photo outcomes/);
 assert.match(html,/class="outcome-axis"[^>]*><span>0<\/span><span>1,224<\/span>/);
});

test('Whole study adds all four source-bound contrasts with gains, harms and conditional interval scope',async()=>{
 const {studyMarkup}=await import('./flower-lab-view.mjs'),{projection,full}=studyFixtures();
 const html=studyMarkup(projection,full);
 assert.match(html,/<details class="study-contrasts"/);
 for(const key of ['B-A','C-A','C-B','C-D'])assert.match(html,new RegExp(`data-contrast="${key}"`));
 assert.match(html,new RegExp((full.contrasts['B-A'].mean_macro_difference*100).toFixed(4)));
 assert.match(html,/1,224/);assert.match(html,/98\.75%/);assert.match(html,/Bonferroni/);
 assert.match(html,/fixed fits.*classes/);assert.match(html,/18,447.*seed.photo/);
 assert.match(html,/not unique photographs/);assert.match(html,/C.*relative guidance/);
 assert.match(html,/D.*retains B.*relative.*pairing/);assert.match(html,/interval.*zero/);
});

test('missing or incompatible four-contrast data never gets substituted with hardcoded study values',async()=>{
 const {studyMarkup}=await import('./flower-lab-view.mjs');
 for(const mutate of [f=>delete f.contrasts['C-D'],f=>f.source.sha256='a'.repeat(64),f=>f.population.photos=6148,
  f=>f.contrasts['B-A'].mean_macro_difference=.99,f=>f.contrasts['C-D'].macroRecallInterval.bounds[0]=NaN]){
  const {projection,full}=studyFixtures();mutate(full);const html=studyMarkup(projection,full);
  assert.doesNotMatch(html,/data-contrast=/);assert.match(html,/four.contrast.*unavailable/i);
 }
 const {projection}=studyFixtures();assert.match(studyMarkup(projection),/A\/B.*projection/);
});

test('tile score lens identifies the intact grid, not a different whole-image control',async()=>{
 const {lensMarkup}=await import('./flower-lab-view.mjs');
 const intact=record(request('tiles',{order:[...IDENTITY]})),changed=record(request('tiles',{order:[...SCATTER]}),'completed','2');
 intact.dimensions=changed.dimensions=[666,498];
 const html=lensMarkup(changed,intact,Array.from({length:102},(_,i)=>'Flower '+i),0);
 assert.match(html,/Intact tile control/);assert.doesNotMatch(html,/Whole.image/);
});

test('Follow one class prints the exact whole and edited percentages for each student',async()=>{
 const {lensMarkup}=await import('./flower-lab-view.mjs');
 const whole=record(),hide=record(request('cover',{bounds}),'completed','2');
 const names=Array.from({length:102},(_,i)=>i===0?'Passion Flower':'Flower '+i);
 whole.result.models.A.prediction.probabilities=scores(.4473,.5527);
 whole.result.models.B.prediction.probabilities=scores(.4607,.5393);
 hide.result.models.A.prediction.probabilities=scores(.2116,.7884);
 hide.result.models.B.prediction.probabilities=scores(.1236,.8764);
 const html=lensMarkup(hide,whole,names,0);
 assert.match(html,/<option value="0" selected>Passion Flower<\/option>/);
 const trackValues=[...html.matchAll(/<div class="score-track [ab]"><b>([AB]17)<\/b>.*?<span class="track-before">.*?<\/span>([\d.]+%)<\/span>.*?<strong class="track-after">.*?<\/span>([\d.]+%)<\/strong>/g)];
 assert.deepEqual(trackValues.map(track=>track.slice(1)),[['A17','44.73%','21.16%'],['B17','46.07%','12.36%']]);
 assert.match(html,/-23\.57 pp/);assert.match(html,/-33\.71 pp/);
 assert.doesNotMatch(lensMarkup(hide,null,names,0),/44\.73%|46\.07%/);
});

test('all prior input kinds can be restored to an exact editable draft without inference',async()=>{
 const {draftFromRequest,draftPlan}=await model();
 for(const req of [request('keep',{bounds}),request('cover',{bounds}),request('tiles',{order:[...SCATTER]}),request('crop',{bounds}),request('blur')]){
  const draft=draftFromRequest(source,req);assert.ok(draftPlan(source,draft).some(r=>JSON.stringify(r)===JSON.stringify(req)));
 }
 const hidden=draftFromRequest(source,request('cover',{bounds}));assert.equal(hidden.mode,'duel');
 assert.throws(()=>draftFromRequest(source,{...request('crop',{bounds}),case_id:'other'}));
});

test('all seven workshop tools are visible without navigating to another demo',()=>{
 const html=readFileSync(new URL('./flower-lab.html',import.meta.url),'utf8');
 for(const mode of ['crop','duel','paint','scan','zoom','tiles','stress'])assert.match(html,new RegExp(`data-mode="${mode}"`),mode);
 assert.doesNotMatch(html,/<iframe/i);
});

test('batch view shows every step and opens only exact completed records',async()=>{
 const {batchMarkup}=await import('./flower-lab-view.mjs');
 const requests=createProtocol('scan',source).requests;
 const rows=[record(requests[2],'completed','a'),record(requests[3],'failed','b'),record(requests[4],'queued','c'),
  {...record(requests[5],'completed','d'),source_sha256:'f'.repeat(64)}];
 const html=batchMarkup(source,{mode:'scan'},rows,new Map([[rows[0].id,rows[0]]]),Array.from({length:102},(_,i)=>'Flower '+i),rows[0].id);
 const cards=[...html.matchAll(/<button[^>]*class="batch-step"[^>]*>[\s\S]*?<\/button>/g)].map(m=>m[0]);
 assert.equal(cards.length,9);
 assert.match(cards[0],new RegExp(`data-batch-record="${rows[0].id}"`));
 assert.match(cards[0],new RegExp(`/workshop/inputs/${rows[0].id}`));
 assert.match(cards[0],/aria-pressed="true"/);
 assert.match(cards[0],/Flower 0<\/span>\s*<strong>80\.00%/);assert.match(cards[0],/Flower 1<\/span>\s*<strong>70\.00%/);
 assert.match(cards[1],/failed/);assert.match(cards[2],/queued/);assert.match(cards[3],/Not measured/);
 for(const card of cards.slice(1)){
  assert.match(card,/<button[^>]*\sdisabled\b/);
  assert.doesNotMatch(card,/data-batch-record|\/workshop\/inputs\/|step-answer/);
 }
});

test('pixel divider admits only matching full-canvas edits and exact compatible controls',async()=>{
 const {pixelComparison}=await model();
 const control={...record(),input_sha256:'1'.repeat(64)};
 for(const kind of ['blur','grayscale','cover','keep']){
  const row={...record(request(kind, ['cover','keep'].includes(kind)?{bounds}:{}),'completed','2'),input_sha256:'2'.repeat(64)};
  const pair=pixelComparison(row,control);
  assert.equal(pair.available,true,kind);assert.equal(pair.beforeId,control.id);assert.equal(pair.afterId,row.id);
  assert.equal(pixelComparison({...row,dimensions:[100,100]},control).available,false);
  assert.equal(pixelComparison({...row,source_sha256:'e'.repeat(64)},control).available,false);
 }
 assert.equal(pixelComparison(record(request('crop',{bounds})),control).available,false,'Do not stretch crops into the original frame');
 assert.equal(pixelComparison(control,control).available,false,'No self-comparison presented as a change');
 assert.equal(pixelComparison(null,control).available,false);
});

function captureReceipts(){
 const whole=record(),edited=record(request('cover',{bounds}),'completed','2');
 for(const row of [whole,edited]){
  row.input_sha256=row.id.repeat(2);
  for(const arm of ['A','B']){
   row.result.models[arm].branches={overview_probabilities:scores(.8,.2),detail_probabilities:scores(.7,.3)};
   row.result.models[arm].views=Array.from({length:10},(_,index)=>{
    const changed=row===edited&&(index===0||index===3);
    return {index,width:224,height:224,mime:'image/png',bounds:index?[100,50,300,250]:[0,0,667,500],
     rgb_sha256:(changed?'f':String(index)).repeat(64),data_base64:changed?'ZWRpdA==':'d2hvbGU='};
   });
  }
 }
 return {whole,edited};
}

test('saved capture comparison pairs the same view and counts changed RGB, not changed PNG encodings',async()=>{
 const {captureComparison}=await model(),{whole,edited}=captureReceipts();
 edited.result.models.A.views[4].data_base64='c2FtZQ==';
 const pair=captureComparison(edited,whole);
 assert.equal(pair.changedCount,2);
 assert.deepEqual(pair.views.map(v=>v.changed),[true,false,false,true,false,false,false,false,false,false]);
 assert.equal(pair.views[3].before,whole.result.models.A.views[3]);
 assert.equal(pair.views[3].after,edited.result.models.A.views[3]);
});

test('capture comparison declines unrelated, incomplete, or spatially mismatched receipts',async()=>{
 const {captureComparison}=await model();
 for(const invalidate of [
  (w,e)=>{w.source_sha256='f'.repeat(64);},
  (w,e)=>{w.result.models.B.model.checkpoint_sha256='f'.repeat(64);},
  (w,e)=>{e.request=request('crop',{bounds});},
  (w,e)=>{e.result.models.A.views.pop();},
  (w,e)=>{e.result.models.A.views[3].index=4;},
  (w,e)=>{e.result.models.B.views[3].rgb_sha256='e'.repeat(64);},
  (w,e)=>{e.result.models.B.views[3].bounds=[0,0,300,250];},
  (w,e)=>{for(const a of ['A','B'])w.result.models[a].views[3].bounds=[0,0,300,250];},
  (w,e)=>{w.result.models.A.views[3].data_base64='';}
 ]){
  const {whole,edited}=captureReceipts();invalidate(whole,edited);
  assert.equal(captureComparison(edited,whole),null);
 }
 const {whole,edited}=captureReceipts();
 assert.equal(captureComparison(whole,whole),null);
 assert.equal(captureComparison(edited,null),null);
});

test('Pull apart shows both saved captures and all ten choices only when a valid pair exists',async()=>{
 const {inspectionMarkup}=await import('./flower-lab-view.mjs'),{whole,edited}=captureReceipts();
 const names=Array.from({length:102},(_,i)=>'Flower '+i);
 const html=inspectionMarkup(edited,names,3,whole);
 assert.match(html.replace(/<[^>]*>/g,''),/2 of 10 input views changed/);
 assert.match(html,/Before edit[\s\S]*?data:image\/png;base64,d2hvbGU=[\s\S]*?After edit[\s\S]*?data:image\/png;base64,ZWRpdA==/);
 assert.match(html,/Detail 3 · bounds \[100, 50, 300, 250\]/);
 assert.match(html,/data-capture="3" aria-pressed="true"/);
 assert.deepEqual([...html.matchAll(/data-capture="(\d+)"/g)].map(m=>Number(m[1])),[0,1,2,3,4,5,6,7,8,9]);
 assert.match(html,/No per-view prediction or model run/);
 const solo=inspectionMarkup(edited,names,3,null);
 assert.doesNotMatch(solo,/Before edit|input views changed/);
 assert.match(solo,/EXACT SUBMITTED INPUT/);
 for(const a of ['A','B'])whole.result.models[a].views[3].bounds=[0,0,300,250];
 assert.equal(inspectionMarkup(edited,names,3,whole),solo);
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

test('action matching requires the registered current source hash and unambiguous canonical rows', async () => {
  const {actionState} = await model(), requests = whole();
  const wrongHash = rowsFor(requests).map(row => ({...row,source_sha256:'f'.repeat(64)}));
  assert.equal(actionState(requests,server(wrongHash)).disabled,true);
  assert.equal(actionState(requests,server(wrongHash)).reused,0);
  const extraFields = rowsFor(requests).map(row => ({...row,request:{...row.request,extra:true}}));
  assert.equal(actionState(requests,server(extraFields)).disabled,true);
  assert.equal(actionState(requests,server(extraFields)).reused,0);
  for (const snapshot of [server([],{cases:[]}),server([],{cases:[source,source]}),
    server([record(),record(request('control'),'completed','2')]),server([],{rows:null})]) {
    assert.equal(actionState(requests,snapshot).disabled,true);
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
  const mutations = [row => row.request.case_id = 'other', row => row.source_sha256 = 'f'.repeat(64),
    row => delete row.source_sha256, row => row.status = 'failed', row => row.dimensions = [1,1],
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

test('common lens requires fixed A17/B17 identity and compatible checkpoints, class maps and preprocessing', async () => {
  const {commonLens} = await model();
  for (const arm of ['A','B']) for (const mutate of [m => m.checkpoint_sha256 = 'f'.repeat(64),
    m => delete m.checkpoint_sha256,m => m.class_map_sha256 = 'f'.repeat(64),m => delete m.class_map_sha256,
    m => m.preprocessing_id = 'another',m => delete m.preprocessing_id,
    m => m.id = 'flowers_fixed:ordinary:99']) {
    const edited = record(request('blur')); mutate(edited.result.models[arm].model);
    assert.throws(() => commonLens(edited,record(),1));
  }
  const bad = record(request('blur')); bad.result.task_id = 'tomato';
  assert.throws(() => commonLens(bad,record(),1));
  const bothBad = record(); bothBad.result.models.A.model.id = 'unrelated';
  const edited = record(request('blur')); edited.result.models.A.model.id = 'unrelated';
  assert.throws(() => commonLens(edited,bothBad,1));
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
