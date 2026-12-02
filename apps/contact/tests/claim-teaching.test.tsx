import test from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {existsSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {TeachingScene,AdaptiveScene} from '../src/demo-experience/ResearchScenes';
import {TeachingCases,type TeachingCasesData} from '../src/demo-experience/TeachingCases';
import {fixedModel,fixedSelectors,validateStudies} from '../src/evidence/data';
import {FIXED_CLASSES} from '../src/walk/fixed-classes';

const root=new URL('../../../',import.meta.url);
const pinned=(path:string)=>{const raw=readFileSync(new URL(path,root));return {raw:JSON.parse(raw.toString()),source:{path,bytes:raw.length,sha256:createHash('sha256').update(raw).digest('hex')}};};
const source=pinned('docs/finishing/2026-10-20/evidence-register.json');
const envelope=validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:source.source,register:source.raw});
const props=(query='',route='/flowers/phases/fixed')=>({route,query:new URLSearchParams(query),navigate:()=>{},onReceipt:()=>{},presentation:true});
const teaching=(query='')=>renderToStaticMarkup(createElement(TeachingScene,{...props(query),envelope}));

function cases():TeachingCasesData{
 const prefix='outputs/preservation/flowers102_final_test_56274021_20261017/retained/',c=pinned(prefix+'test/run/canonical.json'),l=pinned(prefix+'admission/run/scoring-labels.json');
 const labels=new Map<number,number>(l.raw.rows.map((r:any)=>[r.image_id,r.label]));
 return {schema:'leaflab_teaching_cases_v1',status:'complete',origin:'saved',live_inference:false,population:{id:'canonical',photographs:6149,seeds:[17,29,43],classes:102,paired_records:18447},selection:{contrast:'b-a',outcome:'regression',seed:'17',page:0},counts:{corrections:1182,regressions:417,net:765},total_selected:146,pages:6,page_size:25,records:c.raw.metrics.contrasts['B-A'].seeds[0].regression_ids.slice(0,25).map((id:number)=>({id:'b-a:17:'+id,image_id:id,seed:17,outcome:'regression',reference_class:labels.get(id)!,reference_name:FIXED_CLASSES.names[labels.get(id)!],reference_match:{baseline:true,candidate:false},image_status:'not_attached'})),sources:[c.source,l.source],limitations:['Saved final-test metadata, no test photograph/wrong-class vector attached.']};
}

test('Claim teaching names the active reference and candidate before effects and retains all four recipes',()=>{
 const html=teaching(),m=fixedModel(envelope,fixedSelectors(new URLSearchParams()));
 assert.match(html,/Flowers · separate controlled benchmark/);assert.match(html,/Saved completed training/);
 for(const arm of ['A','B','C','D'] as const){
  assert.match(html,new RegExp('data-claim-recipe-detail="'+arm+'"'));
  if(arm==='A'||arm==='B')assert.ok(html.indexOf('data-claim-recipe="'+arm+'"')<html.indexOf('data-achievement-effects'));
  assert.ok(html.includes((m.study.populations.canonical.arms[arm].macro_recall.mean*100).toFixed(4)+'%'));
 }
 for(const name of ['Ordinary distillation','View-matched teaching','Relative transfer','Disrupted relative pairing'])assert.ok(html.includes(name));
 assert.match(html,/All four recipes use the vision-only DINOv2 teacher during training/);
 assert.match(html,/data-training-deployment/);assert.match(html,/Student only at inference/);
 assert.match(html,/V stays matched/);assert.match(html,/20 epochs · 1,700 updates/);assert.match(html,/no teacher at inference/i);
});

test('F04 leads with compact named recipes and training boundary, then the graph before closed full-method depth',()=>{
 const html=teaching(),effect=html.indexOf('data-achievement-effects');
 const compact=html.match(/<div class="claim-recipe-names"[^>]*>[\s\S]*?<\/div>/)?.[0];
 assert.ok(compact,'Names must not require four expanded protocol cards before the graph');
 for(const arm of ['A','B'])assert.ok(compact.includes('data-claim-recipe="'+arm+'"'));
 assert.equal((compact.match(/data-claim-recipe=/g)||[]).length,2);assert.match(compact,/>Reference<\/p>/);assert.match(compact,/>Candidate<\/p>/);
 assert.doesNotMatch(compact,/Mean macro recall|<code>|Teacher-output distillation/);
 const training=html.match(/<p[^>]*data-training-deployment[^>]*>[\s\S]*?<\/p>/)?.[0];assert.ok(training);
 assert.match(training,/vision-only DINOv2/);assert.match(training,/Student only at inference/);
 assert.ok(html.indexOf('data-training-deployment')<effect);
 const method=html.match(/<details[^>]*data-claim-recipe-depth[^>]*>[\s\S]*?<\/details>/)?.[0];assert.ok(method);
 assert.doesNotMatch(method.split('>')[0],/\bopen/);assert.ok(html.indexOf('data-claim-recipe-depth')>effect);
 for(const text of ['Teacher-output distillation','B = G + 0.25V','20 epochs · 1,700 updates','Mean macro recall','V stays matched'])assert.ok(method.includes(text),'Expanded method must retain '+text);
 assert.doesNotMatch(html,/Four recipes\. One unchanged deployed student/,'The frame already has its main question');
 const css=readFileSync(new URL('../src/demo-experience/claim-teaching.css',import.meta.url),'utf8');
 assert.match(css,/\.claim-recipe-names\s*\{[^}]*grid-template-columns:repeat\(2,minmax\(0,1fr\)\)/);
 assert.match(css,/\.claim-recipe-name h3\s*\{[^}]*font-size:18px/,'Readable names, not tiny protocol cards');
 assert.match(css,/\.claim-teaching\[data-claim-frame=teaching\] \.et-teaching-deck\s*\{[^}]*font-size:20px/);
 assert.doesNotMatch(css,/\[data-achievement-effects\][^{]*\{[^}]*(?:display:none|overflow:hidden|max-height)/,'Never hide or clip the dominant plot to meet a height target');
});

test('The active takeaway and unresolved control qualification wrap without being hidden on narrow screens',()=>{
 const html=teaching(),takeaway=html.match(/<div class="teaching-comparison-reading"[^>]*>[\s\S]*?<\/div>/)?.[0];assert.ok(takeaway);
 for(const text of ['View teaching helped.','Supported under this controlled recipe'])assert.ok(takeaway.includes(text));
 const control=html.match(/<div class="claim-pairing-next">[\s\S]*?<\/div>/)?.[0];assert.ok(control);assert.match(control,/Pairing remains unresolved\. Crossing zero is not equivalence\./);
 assert.doesNotMatch(takeaway+control,/<details|aria-hidden|\bhidden=/,'Both qualifications remain default-visible');
 const css=readFileSync(new URL('../src/demo-experience/claim-teaching.css',import.meta.url),'utf8');
 const reading=css.match(/\.teaching-comparison-reading\s*\{([^}]+)\}/)?.[1],paragraph=css.match(/\.claim-teaching \.teaching-comparison-question\s*\{([^}]+)\}/)?.[1];assert.ok(reading);assert.ok(paragraph);
 assert.match(reading,/min-width:0/);assert.match(reading,/max-width:100%/);assert.match(paragraph,/white-space:normal/);assert.match(paragraph,/overflow-wrap:anywhere/);
 assert.doesNotMatch(reading+paragraph,/overflow(?:-x)?:\s*(?:hidden|clip)|display:\s*none|max-height:|text-overflow:\s*ellipsis/,'Fit the meaning; do not conceal it');
});

test('The gain leads to the exact seed-17 regression instead of a generic favourable slice',()=>{
 const html=teaching(),target=html.match(/data-claim-harm="([^"]+)"/)?.[1]?.replaceAll('&amp;','&');
 assert.ok(target);const query=new URLSearchParams(target.split('?')[1]);
 for(const [key,value] of Object.entries({contrast:'b-a',case_outcome:'regression',case_seed:'17',case_page:'0',case_record:'b-a:17:4'}))assert.equal(query.get(key),value);
 assert.equal(query.has('frame'),false);assert.match(html,/What did this gain cost individual cases/);
 assert.equal((html.match(/class="primary"/g)||[]).length,1);
 assert.match(html,/1,182/);assert.match(html,/417/);assert.match(html,/18,447/);
});

test('Every canonical case view leads with its records and uses only its selected contrast counts',()=>{
 for(const contrast of ['b-a','c-a','c-b','c-d']){
  const html=teaching('contrast='+contrast+'&case_outcome=regression');
  assert.match(html,/data-teaching-view="cases"/);
  assert.ok(html.indexOf('id="teaching-case-ledger"')<html.indexOf('class="claim-gain-harm"'));
  const counts=html.match(/<details class="claim-gain-harm"[^>]*>[\s\S]*?<\/details>/)?.[0];assert.ok(counts);
  assert.ok(counts.includes('data-teaching-record-balance="'+contrast+'"'));
  const model=fixedModel(envelope,fixedSelectors(new URLSearchParams('contrast='+contrast)));
  for(const count of [model.paired!.corrections,model.paired!.regressions])assert.ok(counts.includes('data-record-count="'+count+'"'));
  assert.match(counts,/Shared count scale 0–1,250/);
  for(const width of [...counts.matchAll(/style="width:([\d.]+)%"/g)].map(m=>Number(m[1])))assert.ok(width<=100);
 }
 for(const query of ['population=exact&case_outcome=regression','population=candidate&case_outcome=regression','score=accuracy&case_outcome=regression','seed=17&case_outcome=regression','contrast=c-d&mode=control&case_outcome=regression'])assert.doesNotMatch(teaching(query),/claim-gain-harm/);
});

test('The harm frame puts the exact missing-photo case ahead of its 25 rows and exports all 146',()=>{
 const query='contrast=b-a&case_outcome=regression&case_seed=17&case_record=b-a%3A17%3A4';
 const html=renderToStaticMarkup(createElement(TeachingCases,{...props(query),contrast:'b-a',initialData:cases(),onInspectControl:()=>{}}));
 assert.ok(html.indexOf('data-case-selected')<html.indexOf('Ordered by seed, then exact image ID'));
 assert.match(html,/All 146 matching rows/);assert.match(html,/25 shown \/ 146 matching/);
 assert.match(html,/passion flower/);assert.match(html,/Wrong predicted class and score vector are not attached/);
 assert.match(html,/data-claim-control/);assert.match(html,/Inspect pairing control/);
 assert.match(html,/Test photograph not attached/);assert.doesNotMatch(html,/<img/);
 assert.match(html,/export\?contrast=b-a&amp;outcome=regression&amp;seed=17/);
});

test('Control keeps both scientific rulers and exact caller but has an explicit forward adaptive action',()=>{
 const caller='/flowers/phases/fixed?contrast=b-a&case_outcome=regression&case_seed=17&case_record=b-a%3A17%3A4';
 const html=renderToStaticMarkup(createElement(TeachingScene,{...props('mode=control&contrast=c-d&scale=detail'),depthReturnPath:caller,envelope}));
 assert.match(html,/shared axis -1 to 6 pp/);assert.match(html,/shared axis -0.5 to 0.5 pp/);
 assert.ok(html.includes('#'+caller.replaceAll('&','&amp;')));assert.match(html,/Only R pairing is disrupted/);
 assert.match(html,/data-claim-next="\/flowers\/phases\/adaptive\?gate=cost&amp;cost_view=benefit"/);
 assert.match(html,/Did adaptive teaching earn its extra machinery/);assert.equal((html.match(/class="primary"/g)||[]).length,1);
 assert.match(html,/98\.75%/);assert.match(html,/not equivalence/);
});

test('F06 puts both control instruments before closed repeated explanation and keeps the interval family visible',()=>{
 const html=teaching('mode=control&contrast=c-d&scale=detail'),common=html.indexOf('data-study-overview'),detail=html.indexOf('data-control-magnifier');
 const depth=html.match(/<details[^>]*data-control-depth[^>]*>[\s\S]*?<\/details>/)?.[0];
 assert.ok(depth,'Repeated setup and source precision belong in honest closed depth after both instruments');
 assert.doesNotMatch(depth.split('>')[0],/\bopen/);assert.ok(html.indexOf('data-control-depth')>detail);
 for(const text of ['Only R pairing is disrupted','Detail scale: −0.50 to +0.50 percentage points','same recorded estimate and interval','pinned-control-precision'])assert.ok(depth.includes(text));
 const scope=html.match(/<p class="et-scientific-scope">[\s\S]*?<\/p>/)?.[0];assert.ok(scope);assert.doesNotMatch(scope,/<br/);
 assert.ok(html.indexOf('et-interval-family')<common,'The compact graphs must retain their uncertainty family before interpretation');
 const leading=html.slice(common,detail);assert.doesNotMatch(leading,/Full comparison retained|The same two comparisons/);
 assert.match(html,/C−D · detail −0\.50 to \+0\.50 pp/);assert.match(html,/Common scale · −1 to \+6 pp/);
 assert.match(html,/Training: vision-only DINOv2 teacher\. Deployment: student only/);
 assert.ok(html.indexOf('The interval crosses zero')<html.indexOf('data-control-depth'));
 assert.match(html,/shared axis -1 to 6 pp/);assert.match(html,/shared axis -0.5 to 0.5 pp/);
 const sensitivity=teaching('mode=control&contrast=c-d&scale=detail&population=exact&score=accuracy');
 const sensitivityScope=sensitivity.match(/<p class="et-scientific-scope">[\s\S]*?<\/p>/)?.[0]||'';
 assert.match(sensitivityScope,/6,145/);assert.match(sensitivityScope,/same-prediction sensitivity/);
 // The accepted selector normalizes control requests to macro recall, even if accuracy was requested.
 assert.match(sensitivityScope,/Macro-recall difference \(pp\)/);assert.doesNotMatch(sensitivityScope,/canonical population|Accuracy difference/);
 assert.match(sensitivity,/Descriptive 95% basic intervals/);
 const css=readFileSync(new URL('../src/demo-experience/claim-teaching.css',import.meta.url),'utf8');
 const wide=css.slice(css.indexOf('@media(min-width:1100px)'));
 assert.match(wide,/\.ev-axis-grid[^}]*\.ev-effect-row\s*\{[^}]*grid-template-columns:140px minmax\(0,1fr\) 124px/,'Rulers and marks must use identical wide three-column geometry');
 assert.match(wide,/\.ev-effect-label\s*\{[^}]*grid-column:1;grid-row:1/);
 assert.match(wide,/\.ev-effect-row>svg\s*\{[^}]*grid-column:2;grid-row:1/);
 assert.match(wide,/\.ev-effect-numbers\s*\{[^}]*grid-column:3;grid-row:1/);
 assert.match(wide,/\.ev-axis-grid>span:first-child\s*\{[^}]*display:block/,'The label spacer must be restored along with the ruler column');
});

test('Adaptive to Bridge enters exact caller depth rather than dropping the cost selection',()=>{
 const source=readFileSync(new URL('../src/demo-experience/ResearchScenes.tsx',import.meta.url),'utf8');
 assert.match(source,/className="et-bridge-entrance"[\s\S]*?props\.navigate\('\/flowers\/supplement',\{depth:true\}\)/);
});

test('Adaptive separates each stage denominator and anchor hurdle, with all four failures and a real consequence',()=>{
 const before=JSON.stringify(envelope);
 for(const gate of ['measurement','selection','recognition','cost']){
  const html=renderToStaticMarkup(createElement(AdaptiveScene,{...props('gate='+gate+'&cost_view=benefit','/flowers/phases/adaptive'),envelope}));
  assert.match(html,/Did adaptive teaching earn its extra machinery/);
  const reading=html.match(/<dl class="pinned-criterion-reading">[\s\S]*?<\/dl>/)?.[0]||'';
  for(const label of ['Required','Observed','Consequence'])assert.ok(reading.includes('<dt>'+label+'</dt>'));
  assert.equal((html.match(/data-adaptive-gate=/g)||[]).length,4);assert.match(html,/Overall benefit criteria not met/);
  assert.doesNotMatch(html,/1 \/ 2,796 qualifying episodes/);assert.match(html,/1,020 exposed validation photographs/);
  if(gate==='measurement'){
   for(const [stage,total,minimum] of [[0,756,152],[1,1020,204],[2,1020,204]]){
    assert.ok(html.includes('data-claim-stage="'+stage+'"'));assert.ok(html.includes('data-episodes="'+total+'"'));assert.ok(html.includes('data-minimum="'+minimum+'"'));
   }
   assert.match(html,/20% in each stage/);assert.match(html,/data-claim-anchors/);assert.match(html,/1 \/ 30/);
  }
  if(gate==='selection'){assert.match(html,/Additive subcontrast: Passed/);assert.match(html,/Cubic-additive subcontrast: Not met/);}
  if(gate==='cost'){assert.match(reading,/claim-cost-uncertainty/);assert.match(reading,/Nominal 95% interval/);assert.match(reading,/98\.333/);}
 }
 assert.equal(JSON.stringify(envelope),before);
});

test('Claim teaching styles are scoped, responsive and centrally imported, never imported by SSR components',()=>{
 const path=new URL('../src/demo-experience/claim-teaching.css',import.meta.url);assert.ok(existsSync(path));
 const css=readFileSync(path,'utf8');assert.match(css,/\.claim-recipe-grid/);assert.match(css,/\.claim-stage-rates/);assert.match(css,/max-width:639px/);assert.match(css,/prefers-reduced-motion/);
 assert.match(css,/\.claim-teaching \.teaching-case-layout\s*\{[^}]*grid-template-columns:minmax\(0,1fr\)/,'Unselected and excluded rows must retain the full table lane too');
 for(const file of ['ResearchScenes.tsx','TeachingAchievement.tsx','TeachingCases.tsx']){
  const source=readFileSync(new URL('../src/demo-experience/'+file,import.meta.url),'utf8');assert.doesNotMatch(source,/import[^;]*claim-teaching\.css/);
  assert.doesNotMatch(source,/session\.(?:run|recover)\(|method:\s*['"]POST/);
 }
});
