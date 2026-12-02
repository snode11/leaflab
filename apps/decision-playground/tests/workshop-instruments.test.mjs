import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {comparisonSpec,candidateClasses,referenceCatalog,keepTrial,reorderTrials,restoreTray,trayFocusId,sessionSnapshot} from '../workshop-model.mjs';

const vector=(ids)=>{const p=Array(102).fill(0);ids.forEach((id,i)=>p[id]=[.6,.3,.1][i]);return p;};
const row=(id,kind='cover',overrides={})=>({id,status:'completed',request:{case_id:'flowers-74',kind,bounds:kind==='control'?null:[10,20,100,120]},source_sha256:'source',dimensions:kind==='crop'?[90,100]:[667,500],result:{models:{A:{prediction:{probabilities:vector([3,1,2])}},B:{prediction:{probabilities:vector([2,5,3])}}}},...overrides});
const control=row('control','control');
test('cover wipe is admitted only against its own same-canvas PNG control',()=>{
 assert.deepEqual(comparisonSpec(row('x'),control),{mode:'wipe',bounds:[10,20,100,120],dimensions:[667,500]});
 for(const bad of [row('c','original'),row('c','control',{source_sha256:'other'}),row('c','control',{dimensions:[500,667]}),row('c','control',{request:{kind:'control',case_id:'flowers-4'}})])assert.throws(()=>comparisonSpec(row('x'),bad));
});
test('crop uses geometry, never stretches into a false same-canvas comparison',()=>{
 assert.equal(comparisonSpec(row('crop','crop'),control).mode,'crop');
 assert.throws(()=>comparisonSpec(row('bad','crop',{dimensions:[91,100]}),control));
 assert.throws(()=>comparisonSpec(row('bad','cover',{request:{kind:'cover',case_id:'flowers-74',bounds:[-1,0,20,30]}}),control));
 assert.throws(()=>comparisonSpec(row('bad','cover',{status:'failed'}),control));
});
test('blur and grayscale align with the matching whole canvas without a fabricated rectangle',()=>{
 for(const kind of ['blur','grayscale']){
  const r=row(kind,kind,{request:{case_id:'flowers-74',kind,bounds:null}});
  assert.deepEqual(comparisonSpec(r,control),{mode:'wipe',bounds:null,dimensions:[667,500]});
  assert.throws(()=>comparisonSpec({...r,dimensions:[668,500]},control));
  assert.throws(()=>comparisonSpec({...r,request:{...r.request,bounds:[10,20,100,120]}},control));
  assert.throws(()=>comparisonSpec({...r,source_sha256:'different'},control));
 }
});
test('candidate classes are actual top three from each arm plus the source reference',()=>{
 assert.deepEqual(candidateClasses(row('x'),74),[3,1,2,5,74]);
 assert.deepEqual(candidateClasses(row('x'),3),[3,1,2,5]);
 const invalid=row('x');invalid.result.models.A.prediction.probabilities[4]=NaN;
 assert.throws(()=>candidateClasses(invalid,74));
 assert.throws(()=>candidateClasses(row('x'),102));
});
test('uploads with unknown reference add no invented class to their actual model candidates',()=>{
 assert.deepEqual(candidateClasses(row('upload'),null),[3,1,2,5]);
 for(const invalid of [undefined,-1,'0',NaN])assert.throws(()=>candidateClasses(row('upload'),invalid));
 const incomplete=row('upload');incomplete.result.models.B.prediction.probabilities.pop();assert.throws(()=>candidateClasses(incomplete,null));
});
const names=Array.from({length:102},(_,i)=>`class ${i}`);
const refs=names.flatMap((name,id)=>[0,1].map(n=>({id:`flower-reference-${id*2+n}`,class_id:id,display_name:name,split:'train',image_url:`/api/demo/field-guide/images/flower-reference-${id*2+n}`})));
const catalog=()=>({schema:'leaflab_field_guide_catalog_v1',tasks:[{task_id:'flowers',class_names:[...names],references:structuredClone(refs)}]});
test('reference catalogue binds 102 names to two distinct training photographs each',()=>{
 const map=referenceCatalog(catalog(),names);assert.equal(map.size,102);assert.equal(map.get(6).length,2);
 for(const change of [c=>c.tasks[0].class_names.reverse(),c=>c.tasks[0].references[0].split='test',c=>c.tasks[0].references[0].image_url='https://other/image',c=>c.tasks[0].references[0].class_id=102,c=>c.tasks[0].references.pop(),c=>c.tasks[0].references[1]=c.tasks[0].references[0]]){
  const c=catalog();change(c);assert.throws(()=>referenceCatalog(c,names));
 }
});
test('tray keeps only distinct completed records, at most four, without mutation',()=>{
 const rows=['a','b','c','d','e'].map(id=>row(id));const ids=['a'];
 assert.deepEqual(keepTrial(ids,'b',rows),['a','b']);assert.deepEqual(ids,['a']);
 assert.deepEqual(keepTrial(ids,'a',rows),['a']);
 assert.throws(()=>keepTrial(['a','b','c','d'],'e',rows));
 assert.throws(()=>keepTrial(ids,'missing',rows));
 assert.throws(()=>keepTrial(ids,'bad',[...rows,row('bad','crop',{status:'failed'})]));
});
test('tray ordering/restoration is stable and drops stale IDs without substitution',()=>{
 const ids=['a','b','c'];assert.deepEqual(reorderTrials(ids,'c',-1),['a','c','b']);
 assert.deepEqual(reorderTrials(ids,'a',-1),ids);assert.deepEqual(ids,['a','b','c']);
 assert.deepEqual(restoreTray(['b','stale','a','b'],[row('a'),row('b')]),['b','a']);
 assert.deepEqual(restoreTray(null,[row('a')]),[]);
 assert.throws(()=>reorderTrials(ids,'b',4));
});
test('reordering focuses the moved card; removal focuses its neighbour or the keep control',()=>{
 assert.equal(trayFocusId(['a','b'],'a',1),'a');
 assert.equal(trayFocusId(['b','c'],'a',0),'b');
 assert.equal(trayFocusId(['a','b'],'c',2),'b');
 assert.equal(trayFocusId([],'a',0),null);
});
test('incomplete hydration cannot overwrite saved work; the final snapshot stores only metadata',()=>{
 const state={hydrating:true,caseId:'flowers-74',bounds:[1,2,40,50],selected:'a',pending:null,reduced:false,lastPlan:[],pins:['a'],records:new Map([['a',row('a')]])};
 assert.equal(sessionSnapshot(state),null);
 state.hydrating=false;const saved=sessionSnapshot(state);
 assert.deepEqual(Object.keys(saved).sort(),['bounds','caseId','lastPlan','pending','pins','reduced','selected']);
 state.pins.push('b');state.bounds[0]=5;
 assert.deepEqual(saved.pins,['a']);assert.equal(saved.bounds[0],1);
});
test('new instruments stay in a visible dock and existing results have an explicit entry',()=>{
 const css=readFileSync(new URL('../workshop.css',import.meta.url),'utf8'),html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8');
 assert.match(css,/\.instrument-dock\{[^}]*position:fixed/);
 assert.match(html,/id="review-latest"/);
 assert.match(css,/body\{[^}]*grid-template-rows:auto minmax\(0,1fr\) auto/);
 assert.match(css,/main\{[^}]*min-height:0;overflow:auto/);
 assert.ok(html.indexOf('class="instrument-dock"')>html.indexOf('</main>'),'the fixed dock must not scroll its original position into view inside the content');
});
