import test from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {TeachingScene,AdaptiveScene} from '../src/demo-experience/ResearchScenes';
import {TeachingCases,type TeachingCasesData} from '../src/demo-experience/TeachingCases';
import {TeachingRelatedTraceView} from '../src/demo-experience/TeachingRelatedCase';
import {joinKnownTeachingRecords} from '../src/demo-experience/teaching-records';
import {adaptiveSelectors,fixedModel,fixedSelectors,validateStudies} from '../src/evidence/data';
import {FIXED_CLASSES} from '../src/walk/fixed-classes';

function pinned(path:string){const bytes=readFileSync(new URL('../../../'+path,import.meta.url));return {raw:JSON.parse(bytes.toString()),source:{path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')}};}
const register=pinned('docs/finishing/2026-10-20/evidence-register.json');
const envelope=validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:register.source,register:register.raw});
const props=(query='')=>({route:'/flowers/phases/fixed',query:new URLSearchParams(query),navigate:()=>{},onReceipt:()=>{},presentation:true,envelope});
const render=(query='')=>renderToStaticMarkup(createElement(TeachingScene,props(query)));
const source=(file:string)=>readFileSync(new URL('../src/'+file,import.meta.url),'utf8');
const attrs=(tag:string)=>Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(m=>[m[1],m[2].replaceAll('&amp;','&')]));

test('Lens twin anchors bind the identical saved interval, family and selectors across both unchanged rulers',()=>{
 const before=JSON.stringify(envelope),bindings=new Set<string>();
 for(const population of ['canonical','exact','candidate'])for(const score of ['macro_recall','accuracy'])for(const seed of ['mean','17','29','43']){
  const query=new URLSearchParams({population,score,seed,contrast:'c-d',mode:'control',scale:'detail'});
  const selectors=fixedSelectors(query),html=render(query.toString()),model=fixedModel(envelope,selectors),row=model.rows.find(r=>r.id==='c-d')!;
  const anchors=[...html.matchAll(/<span[^>]*data-lens-anchor="[^"]+"[^>]*>/g)].map(m=>attrs(m[0]));
  assert.deepEqual(anchors.map(a=>a['data-lens-anchor']),['common','detail']);
  assert.equal(anchors[0]['data-lens-binding'],anchors[1]['data-lens-binding']);
  const binding=anchors[0]['data-lens-binding'];
  assert.equal(binding,['flowers_fixed',envelope.source.sha256,model.population,selectors.score,seed,'c-d',row.confidence,row.point,row.low,row.high].join(':'));
  bindings.add(binding);
  assert.match(html,/Same recorded interval · different display scale/);
  for(const ruler of ['shared axis -1 to 6 pp','shared axis -0.5 to 0.5 pp'])assert.ok(html.includes(ruler));
  const lens=html.slice(html.indexOf('class="pinned-control-layout"'),html.indexOf('class="claim-control-depth"'));
  assert.equal((lens.match(/data-axis-role="zero"/g)||[]).length,2,'Each visible lens ruler keeps zero; the separate closed all-comparisons plot is not a third lens');
  const expectedRole=population==='canonical'&&selectors.score==='macro_recall'?'Primary 98.75%':'Descriptive 95%';assert.ok(html.includes(expectedRole));
  for(const value of [row.point,row.low,row.high])assert.ok((html.match(new RegExp(String(value).replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'g'))||[]).length>=2);
  assert.match(html,/Pairing-specific benefit remains unresolved; this is not equivalence/);
 }
 // Existing control selectors normalize accuracy to macro recall; no new metric is admitted by polish.
 assert.equal(bindings.size,12);assert.equal(JSON.stringify(envelope),before);
});

test('Lens decoration is inert, narrow-safe and uses only existing bounded emphasis with exact-return suppression',()=>{
 const html=render('mode=control&contrast=c-d&scale=detail');
 assert.match(html,/<div[^>]*class="pinned-control-layout"[^>]*data-polish-instrument="lens"/);
 const guide=html.match(/<span[^>]*data-lens-guide[^>]*>/)?.[0];assert.ok(guide);assert.match(guide,/aria-hidden="true"/);assert.doesNotMatch(guide,/tabindex|role="button"/);
 const scenes=source('demo-experience/ResearchScenes.tsx');
 assert.match(scenes,/const controlRef=useBoundVisual<HTMLElement>\(control&&!props\.restoreFocus\?lensBinding:'','emphasis'\)/);
 assert.doesNotMatch(scenes,/\.animate\(|requestAnimationFrame|setTimeout/);
 const css=source('demo-experience/claim-teaching.css');
 assert.match(css,/\.claim-lens-guide\s*\{[^}]*display:none[^}]*pointer-events:none/);
 assert.match(css,/@container teaching-lens \(min-width:896px\)\{\s*\.claim-teaching \.claim-lens-guide\s*\{display:block/,'The actual two-column instrument width, not viewport width, governs the guide');
 assert.doesNotMatch(css.match(/\.claim-lens-guide\s*\{[^}]*\}/)?.[0]||'',/animation|transform/);
});

test('Selection accents link the actual plotted contrast and exact table without altering all four radio choices',()=>{
 for(const selected of ['b-a','c-a','c-b','c-d']){
  const html=render('contrast='+selected);
  assert.match(html,/<section[^>]*data-teaching-comparison="[^"]+"[^>]*data-polish-instrument="focus"/);
  const rows=[...html.matchAll(/<tr[^>]*data-teaching-contrast[^>]*>/g)].map(m=>attrs(m[0]));
  assert.equal(rows.length,4);assert.deepEqual(rows.filter(r=>r['data-polish-selected']==='true').map(r=>r['data-teaching-contrast']),[selected]);
  assert.match(html,new RegExp('<div[^>]*class="ev-effect-row is-selected"[^>]*data-effect-id="'+selected+'"'));
  assert.equal((html.match(/role="radio"/g)||[]).length,4);assert.equal((html.match(/aria-checked="true"/g)||[]).length,1);
 }
});

const prefix='outputs/preservation/flowers102_final_test_56274021_20261017/retained/';
const canonical=pinned(prefix+'test/run/canonical.json'),labels=pinned(prefix+'admission/run/scoring-labels.json');
const references=new Map<number,number>(labels.raw.rows.map((r:any)=>[r.image_id,r.label]));
function casePage(contrast='b-a',outcome:'regression'|'correction'='regression'):TeachingCasesData{
 const saved=canonical.raw.metrics.contrasts[contrast.toUpperCase()],ids=saved.seeds[0][outcome+'_ids'] as number[];
 return {schema:'leaflab_teaching_cases_v1',status:'complete',origin:'saved',live_inference:false,population:{id:'canonical',photographs:6149,seeds:[17,29,43],classes:102,paired_records:18447},selection:{contrast,outcome,seed:'17',page:0},counts:{corrections:saved.seed_photo_totals.corrections,regressions:saved.seed_photo_totals.regressions,net:saved.seed_photo_totals.net_correct},total_selected:ids.length,pages:Math.ceil(ids.length/25),page_size:25,
  records:ids.slice(0,25).map(id=>({id:contrast+':17:'+id,image_id:id,seed:17,outcome,reference_class:references.get(id)!,reference_name:FIXED_CLASSES.names[references.get(id)!],reference_match:{baseline:outcome==='regression',candidate:outcome==='correction'},image_status:'not_attached'})),sources:[canonical.source,labels.source],limitations:['Saved exact IDs; no attached photograph or vector.']};
}

test('Only an admitted exact record receives linked row/case/trail accents; an excluded ID never highlights a substitute',()=>{
 const data=casePage();
 for(const record of ['b-a:17:4','b-a:29:999']){
  const html=renderToStaticMarkup(createElement(TeachingCases,{...props('contrast=b-a&case_outcome=regression&case_seed=17&case_record='+encodeURIComponent(record)),contrast:'b-a',initialData:data}));
  assert.match(html,/data-polish-instrument="focus"/);
  if(record==='b-a:17:4'){
   assert.match(html,/data-polish-record="b-a:17:4"/);
   assert.match(html,/<nav[^>]*data-case-trail[^>]*data-polish-selected="true"/);
   assert.match(html,/<tr[^>]*data-evidence-identity="b-a:17:4"[^>]*class="is-selected"/);
   assert.match(html,/25 shown \/ 146 matching/);assert.match(html,/Test photograph not attached/);
  }else{assert.doesNotMatch(html,/data-polish-record=|data-polish-selected="true"|class="is-selected"/);assert.match(html,/No other row was substituted/);}
 }
 const css=source('demo-experience/claim-teaching.css');
 assert.match(css,/\.claim-teaching \[data-polish-selected=true\]/);
 assert.match(css,/\.claim-teaching \.teaching-case-ledger tr\.is-selected/);
 assert.match(css,/\.claim-teaching \.teaching-selected-case\[data-case-selected\]/);
 assert.match(css,/\.claim-teaching \.study-evidence-trail\[data-polish-selected=true\]/);
});

test('The related pair accents only the two admitted IDs and keeps three separate recipes, absent assets and four restoration owners',()=>{
 const trace=joinKnownTeachingRecords(casePage(),casePage('c-b','correction'));
 const html=renderToStaticMarkup(createElement(TeachingRelatedTraceView,{trace,inspectSource:()=>{}}));
 for(const id of ['b-a:17:4','c-b:17:4'])assert.match(html,new RegExp('data-evidence-identity="'+id+'" data-polish-selected="true"'));
 assert.match(html,/Separate trained recipes/);assert.match(html,/D, the original photo, wrong predicted classes and score vectors remain unspecified/);assert.doesNotMatch(html,/<img/);
 const fixed=render();
 for(const key of ['fixed-exact-contrast-table','fixed-all-seed-arm-table'])assert.match(fixed,new RegExp('data-restore-key="'+key+'"'));
 assert.match(source('demo-experience/TeachingCases.tsx'),/aria-label="Exact final-test matching rows"/);
 assert.match(source('studies/StudyPages.tsx'),/Selected class exact seed table/);
});

test('Adaptive selected rail and reading share the full source/criterion selectors while all four overall gates stay negative',()=>{
 const bindings=new Set<string>();
 for(const gate of ['measurement','selection','recognition','cost']){
  const query='gate='+gate+'&cost_view='+(gate==='cost'?'brackets':'benefit')+'&seed=17&method=n',selected=adaptiveSelectors(new URLSearchParams(query));
  const html=renderToStaticMarkup(createElement(AdaptiveScene,{...props(query),route:'/flowers/phases/adaptive'}));
  assert.match(html,/<div[^>]*data-polish-instrument="adaptive"/);
  const bound=[...html.matchAll(/<(?:button|aside)[^>]*data-adaptive-binding="[^"]+"[^>]*>/g)].map(m=>attrs(m[0]));
  assert.equal(bound.length,2,'Only the selected criterion and its reading carry this identity');assert.equal(bound[0]['data-adaptive-binding'],bound[1]['data-adaptive-binding']);
  const binding=bound[0]['data-adaptive-binding'];assert.equal(binding,['adaptive',envelope.source.sha256,'flowers_adaptive','exposed_validation',1020,gate,selected.cost_view,selected.seed,selected.method].join(':'));bindings.add(binding);
  const rail=html.match(/<div[^>]*data-adaptive-rail[^>]*>[\s\S]*?<\/div>/)?.[0]||'';assert.equal((rail.match(/Not met/g)||[]).length,4);
  assert.match(html,/Overall benefit criteria not met/);
  if(gate==='measurement'){for(const count of ['1 / 756','0 / 1,020','1 / 30'])assert.ok(html.includes(count));assert.match(html,/not one pooled gauge/);}
  if(gate==='selection'){assert.match(html,/Additive subcontrast: Passed/);assert.match(html,/Cubic-additive subcontrast: Not met/);}
  if(gate==='cost'){assert.match(html,/-0.065359/);assert.match(html,/-0.424837/);assert.match(html,/\+0.294118/);assert.match(html,/-0.457516/);}
 }
 assert.equal(bindings.size,4);
 const css=source('demo-experience/claim-teaching.css');
 assert.match(css,/\.claim-adaptive \.et-gate-row\[aria-pressed=true\]/);
 assert.match(css,/\.claim-adaptive \.et-gate-interpretation\[data-adaptive-binding\]/);
 assert.match(css,/:focus-visible/);
});
