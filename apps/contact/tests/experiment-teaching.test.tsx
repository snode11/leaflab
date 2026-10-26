import test from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {existsSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {TeachingScene} from '../src/demo-experience/ResearchScenes';
import {fixedModel,fixedSelectors,validateStudies} from '../src/evidence/data';
import {resolveRoute} from '../src/navigation';
import {fixedViewPath,fixedStudyQuery,FIXED_CLASSES} from '../src/walk/fixed-classes';
import {studioNext,studioSections,WALK_STOPS,WALK_BRANCHES,walkVisitKey} from '../src/studio/structure';

const bytes=readFileSync(new URL('../../../docs/finishing/2026-10-20/evidence-register.json',import.meta.url));
const envelope=validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:{path:'docs/finishing/2026-10-20/evidence-register.json',bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')},register:JSON.parse(bytes.toString())});
const props=(query='')=>({route:'/flowers/phases/fixed',query:new URLSearchParams(query),navigate:()=>{},onReceipt:()=>{},presentation:true,envelope});
const render=(query='')=>renderToStaticMarkup(createElement(TeachingScene,props(query)));

test('The teaching reveal keeps all four actual macro means on request without claiming accuracy or an ensemble',()=>{
 const html=render(),main=html.match(/<section[^>]*data-teaching-achievement[\s\S]*?data-achievement-endpoints[\s\S]*?<\/details><\/section>/)?.[0];
 assert.ok(main,'Prominent final-test teaching achievement is missing');
 assert.match(html,/Did matched views improve the student/);
 const population=fixedModel(envelope,fixedSelectors(new URLSearchParams())).study.populations.canonical;
 for(const arm of ['A','B','C','D'] as const){
  assert.match(main,new RegExp('data-achievement-arm="'+arm+'"'));
  assert.ok(main.includes((population.arms[arm].macro_recall.mean*100).toFixed(4)+'%'));
 }
 assert.match(main,/macro recall/);assert.match(main,/three fitted seeds/);
 assert.match(main,/0–100%/);assert.match(main,/not an ensemble/);
 assert.doesNotMatch(main,/99\.61|teacher-level|test accuracy|new mechanism proven/);
});

test('The Claim Test teaching achievement exposes its single harm action before the deep uncertainty material',()=>{
 const html=render(),main=html.match(/<section[^>]*data-teaching-achievement[\s\S]*?data-achievement-endpoints[\s\S]*?<\/details><\/section>/)?.[0];
 assert.ok(main,'Teaching achievement is absent');
 assert.match(main,/<button class="primary"[^>]*>What did this gain cost individual cases/);
 assert.equal((html.match(/class="primary"/g)||[]).length,1);
 assert.ok(html.indexOf('What did this gain cost individual cases')<html.indexOf('data-teaching-uncertainty'));
});

test('The default paired effects are primary, with closed method depth and the same real numbers',()=>{
 const html=render();
 assert.match(html,/<details[^>]*data-teaching-uncertainty[^>]*><summary[^>]*>Paired uncertainty/);
 assert.doesNotMatch(html.match(/<details[^>]*data-teaching-uncertainty[^>]*>/)?.[0]||'',/\bopen/);
 assert.match(html,/View teaching and pairing control/);assert.match(html,/98\.75%/);
 assert.match(html,/Pairing remains unresolved/);
 assert.ok(html.indexOf('data-achievement-effects')<html.indexOf('data-teaching-uncertainty'));
});

test('Correction and regression counts are real controls opening distinct case groups',()=>{
 const html=render();
 assert.match(html,/<button[^>]*data-teaching-cases="correction"/);
 assert.match(html,/<button[^>]*data-teaching-cases="regression"/);
 assert.match(html,/1,182/);assert.match(html,/417/);
 assert.match(html,/These counts explain accuracy, not macro recall/);
});

test('Canonical case selectors survive routes and fixed helper returns, but never become scientific selectors',()=>{
 const query='population=canonical&contrast=c-b&case_outcome=regression&case_seed=29&case_page=1&case_record=c-b%3A29%3A99&class_id=17';
 const route=resolveRoute('/flowers/phases/fixed?'+query);
 assert.equal(route.query.get('case_outcome'),'regression');assert.equal(route.query.get('case_seed'),'29');
 assert.equal(route.query.get('case_record'),'c-b:29:99');
 const roundtrip=new URLSearchParams(fixedViewPath('/flowers/phases/fixed?contrast=c-b',route.query).split('?')[1]);
 assert.equal(roundtrip.get('case_record'),'c-b:29:99');assert.equal(roundtrip.get('class_id'),'17');
 const scientific=fixedStudyQuery(route.query);
 for(const key of ['class_id','case_outcome','case_seed','case_page','case_record'])assert.equal(scientific.has(key),false);
});

test('New Challenge route remains Tomato, preserving the exact historical source selector',()=>{
 const route=resolveRoute('/tomato/challenge?case=T013');
 assert.equal(route.kind,'challenge');assert.equal(route.scope,'tomato');assert.equal(route.query.get('case'),'T013');
});

test('One connected main path is Compare, Challenge, Teaching, then conclusion; completed research stays reachable',()=>{
 assert.deepEqual(WALK_STOPS.map(stop=>stop.id),['observe','saved-trial','public-check','fixed','harms','control','adaptive','conclusion']);
 assert.equal(studioNext('/tomato/live')?.path,'/tomato/claim-test?case=E02&comparison=crop');
 assert.equal(studioNext('/tomato/challenge?case=T013')?.path,'/flowers/phases/fixed');
 assert.match(studioNext('/flowers/phases/fixed')?.path||'',/case_outcome=regression/);
 assert.equal(walkVisitKey('/tomato/challenge?case=T013'),'challenge');
 assert.ok(studioSections('tomato').some(s=>s.path==='/tomato/challenge'));
 for(const id of ['tomato','flowers','adaptive','bridge','research'])assert.ok([...WALK_STOPS,...WALK_BRANCHES].some(branch=>branch.id===id));
});

test('Teaching sensitivity or selected-seed views do not inherit canonical mean achievement labels',()=>{
 for(const query of ['population=exact','population=candidate','seed=29','score=accuracy','mode=control&contrast=c-d']){
  assert.doesNotMatch(render(query),/data-teaching-achievement/);
 }
});

async function caseModule(){
 assert.ok(existsSync(new URL('../src/demo-experience/TeachingCases.tsx',import.meta.url)),'Exact teaching case ledger is missing');
 return import('../src/demo-experience/TeachingCases');
}

function caseFixture(){
 const base='../../../outputs/preservation/flowers102_final_test_56274021_20261017/retained/';
 const canonical=JSON.parse(readFileSync(new URL(base+'test/run/canonical.json',import.meta.url),'utf8'));
 const labels=new Map<number,number>(JSON.parse(readFileSync(new URL(base+'admission/run/scoring-labels.json',import.meta.url),'utf8')).rows.map((r:any)=>[r.image_id,r.label]));
 const ids=canonical.metrics.contrasts['B-A'].seeds[0].regression_ids.slice(0,25);
 return {schema:'leaflab_teaching_cases_v1',status:'complete',origin:'saved',live_inference:false,
  population:{id:'canonical',photographs:6149,seeds:[17,29,43],classes:102,paired_records:18447},
  selection:{contrast:'b-a',outcome:'regression',seed:'17',page:0},counts:{corrections:1182,regressions:417,net:765},total_selected:146,pages:6,page_size:25,
  records:ids.map((id:number)=>({id:'b-a:17:'+id,image_id:id,seed:17,outcome:'regression',reference_class:labels.get(id)!,reference_name:FIXED_CLASSES.names[labels.get(id)!],reference_match:{baseline:true,candidate:false},image_status:'not_attached'})),
  sources:[{path:'outputs/preservation/flowers102_final_test_56274021_20261017/retained/test/run/canonical.json',bytes:3089688,sha256:'2e47c848a766c311197eac262d7afdc2e9959478452ec9b975cd0300af6825d2'},{path:'outputs/preservation/flowers102_final_test_56274021_20261017/retained/admission/run/scoring-labels.json',bytes:337019,sha256:'1e3dd8d409899866dcb04343388325e56c0b93030068226725b6e197482c6595'}],limitations:['Saved final-test IDs, no attached original test photographs.']};
}

test('Case ledger binds the exact contrast, source, outcome and seed; it never accepts a different slice',async()=>{
 const m=await caseModule(),query=new URLSearchParams('case_outcome=regression&case_seed=17'),v=caseFixture();
 assert.equal(m.validateTeachingCases(v,'b-a',query).records[0].image_id,4);
 for(const mutate of [(r:any)=>r.selection.outcome='correction',(r:any)=>r.sources[0].sha256='0'.repeat(64),(r:any)=>r.records[0].reference_match.baseline=false,(r:any)=>r.records[0].id='b-a:29:4']){
  const invalid=structuredClone(v);mutate(invalid);assert.throws(()=>m.validateTeachingCases(invalid,'b-a',query));
 }
});

test('Focused teaching case shows exact record facts and explicitly missing final-test photo, never a validation substitute',async()=>{
 const m=await caseModule(),query='contrast=b-a&case_outcome=regression&case_seed=17&case_record=b-a%3A17%3A4';
 const html=renderToStaticMarkup(createElement(m.TeachingCases,{...props(query),contrast:'b-a',initialData:caseFixture() as any}));
 assert.match(html,/146 matching/);assert.match(html,/image 4/);assert.match(html,/Seed 17/);
 assert.match(html,/Test photograph not attached/);assert.match(html,/not independent photographs/);
 assert.doesNotMatch(html,/<img|\/api\/demo\/cases\/.+\/image/);
 assert.match(html,/all matching rows/);
});
