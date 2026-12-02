import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {detailFixture} from './tomato-fixture';
import {catalogFixture} from './study-fixture';
import {validateContactDetails} from '../src/evidence/tomato';
import {OutcomeBoard} from '../src/demo-experience/OutcomeBoard';
import {StudyContent} from '../src/studies/StudyPages';
import {TeachingScene,AdaptiveScene} from '../src/demo-experience/ResearchScenes';
import {AtlasPage,BridgePage} from '../src/evidence/pages';
import {validateStudies} from '../src/evidence/data';
import {MethodBlueprint} from '../src/evidence/Method';

const props=(route:string,q='')=>({route,query:new URLSearchParams(q),navigate:()=>{},onReceipt:()=>{}});
const details=()=>validateContactDetails(detailFixture());
function evidence(){const read=(path:string)=>{const bytes=readFileSync(new URL('../../../'+path,import.meta.url));return {value:JSON.parse(bytes.toString()),source:{path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')}};};const r=read('docs/finishing/2026-10-20/evidence-register.json'),b=read('outputs/final_demo/20261021/bridge-projection.json');return validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:r.source,register:r.value,supplements:{flowers_adaptive_bridge:{...b.value,source:b.source}}});}
async function outcomes(){assert.ok(existsSync(new URL('../src/walk/outcomes.ts',import.meta.url)),'Seed-bound outcome projection exists');return import('../src/walk/outcomes');}

test('Walk outcomes derive all three seed groups and keep full-panel accounting outside filters',async()=>{
 const {walkOutcomes}=await outcomes(),audit=details().tomato.audit!,before=JSON.stringify(audit);
 for(const seed of ['17','29','43']){
  const m=walkOutcomes(audit,new URLSearchParams('seed='+seed+'&source=PlantSeg&disease=leaf_mold&outcome=qwen-only'));
  assert.equal(m.full.population,138);assert.equal(m.full.compact,133);
  assert.equal(m.full.qwen,seed==='43'?121:116);
  assert.deepEqual(m.full.counts,audit.records.reduce((counts,r)=>{const c=r.predictions.compact===r.reference,q=r.predictions[('qwen'+seed) as 'qwen43']===r.reference;counts[c?(q?0:1):(q?2:3)]++;return counts;},[0,0,0,0]));
  assert.equal(m.lens.population,audit.records.filter(r=>r.source==='PlantSeg'&&r.reference==='leaf_mold').length);
  assert.ok(m.rows.every(r=>r.source==='PlantSeg'&&r.reference==='leaf_mold'&&r.predictions[('qwen'+seed) as 'qwen43']===r.reference&&r.predictions.compact!==r.reference));
 }
 assert.deepEqual(walkOutcomes(audit,new URLSearchParams()).full.counts,[119,14,2,3]);
 assert.equal(JSON.stringify(audit),before);
});
test('Selected subset retains exact IDs, seed, filters and source while empty selection stays empty',async()=>{
 const {walkOutcomes,outcomeSubset}=await outcomes(),audit=details().tomato.audit!;
 const m=walkOutcomes(audit,new URLSearchParams('seed=43&outcome=qwen-only'));
 const subset=outcomeSubset(audit,m);
 assert.equal(subset.scope,'selected_subset');assert.equal(subset.total_population,138);
 assert.equal(subset.stored_outcome_seed,43);
 assert.equal(subset.selected_count,2);assert.equal(subset.seed,43);
 assert.deepEqual(subset.records.map(r=>r.id),m.rows.map(r=>r.id));
 assert.deepEqual(subset.source,audit.source);assert.equal(subset.selection.outcome,'qwen-only');
 const empty=walkOutcomes(audit,new URLSearchParams('outcome=qwen-only&source=PlantVillage'));
 assert.equal(empty.rows.length,0);assert.equal(empty.selectedRecord,undefined);
 assert.equal(outcomeSubset(audit,empty).selected_count,0);
 assert.equal(walkOutcomes(audit,new URLSearchParams('record=not-present')).selectedRecord,undefined);
 assert.equal(walkOutcomes(audit,new URLSearchParams('seed=99')).seed,43);
});
test('Paired record field has138 unique static marks with named group-to-case access',()=>{
 const html=renderToStaticMarkup(createElement(OutcomeBoard,{...props('/tomato/chapters/application-comparison/outcomes','outcome=qwen-only&source=PlantSeg'),details:details()}));
 const ids=[...html.matchAll(/data-audit-mark="([^"]+)"/g)].map(m=>m[1]);
 assert.equal(ids.length,138);assert.equal(new Set(ids).size,138);
 assert.equal((html.match(/role="img"/g)||[]).length,4);assert.doesNotMatch(html,/role="listbox"|role="option"/);assert.equal((html.match(/data-audit-mark="[^"]+"[^>]*tabindex="0"/g)||[]).length,0);assert.match(html,/Inspect cases/);
 assert.match(html,/Full panel.*138/);assert.match(html,/133/);assert.match(html,/121/);
 assert.match(html,/Selected support/);assert.match(html,/Qwen seed/);
 assert.match(html,/Export selected rows/);assert.match(html,/Complete 138-row evidence/);
 assert.match(html,/T013|T017/);assert.doesNotMatch(html,/<img/);
});
test('Narrow record reading proceeds from categorical marks through exact ledger to selected facts and exports',()=>{
 const record=details().tomato.audit!.records.find(r=>r.outcome==='qwen-only')!;
 const overview=renderToStaticMarkup(createElement(OutcomeBoard,{...props('/tomato/chapters/application-comparison/outcomes','outcome=qwen-only'),details:details()}));
 const html=renderToStaticMarkup(createElement(OutcomeBoard,{...props('/tomato/chapters/application-comparison/outcomes','view=ledger&inspect=open&outcome=qwen-only&record='+record.id),details:details()}));
 assert.match(overview,/visual-categorical-groups/);assert.match(overview,/Inspect cases/);
 const rows=html.indexOf('class="visual-case-ledger"'),selected=html.indexOf('class="walk-selected-record visual-case-sheet"'),exportRows=html.indexOf('class="walk-subset-export"');
 assert.ok(rows>=0&&rows<selected&&selected<exportRows,'Read exact rows, inspect their immutable identity, then export');
 const css=readFileSync(new URL('../src/demo-experience/visual-comparison.css',import.meta.url),'utf8');
 assert.match(css,/\.visual-ledger-layout\.has-case\s*\{[^}]*grid-template-columns:minmax\(0,1\.65fr\)/);
 assert.match(css.slice(css.indexOf('@media(max-width:1000px)')),/\.visual-ledger-layout\.has-case\s*\{[^}]*grid-template-columns:minmax\(0,1fr\)/);
 assert.doesNotMatch(css,/display:\s*contents/);
});
test('Normal Tomato comparison progression passes through the Flowers role transition',()=>{
 const html=renderToStaticMarkup(createElement(OutcomeBoard,{...props('/tomato/chapters/application-comparison/outcomes'),details:details()}));
 assert.match(html,/data-walk-next="\/flowers"/);
 assert.doesNotMatch(html,/data-walk-next="\/flowers\/phases\/fixed"/);
 const flowers=renderToStaticMarkup(createElement(StudyContent,{...props('/flowers'),catalog:catalogFixture(),envelope:null}));
 assert.match(flowers,/data-walk-role-transition/);assert.match(flowers,/Different task/);
 assert.match(flowers,/vision-only training teacher/i);assert.match(flowers,/data-origin="illustration"/);
 assert.match(flowers,/not field validation of Tomato/);
});
async function classSource(){assert.ok(existsSync(new URL('../src/walk/fixed-classes.ts',import.meta.url)),'Validated printed class projection exists');return import('../src/walk/fixed-classes');}
test('Printed class projection preserves102 IDs in all three populations and exact seed triples',async()=>{
 const {FIXED_CLASSES,validateClassSource}=await classSource(),source=validateClassSource(FIXED_CLASSES);
 assert.equal(source.names.length,102);assert.equal(source.source.sha256,'1b133c918446fad6b361a5652b5d43dc11854455f2ce225caa12fec599517356');
 for(const [population,total] of [['canonical',6149],['exact_sensitivity',6145],['candidate_sensitivity',6111]] as const){
  const rows=source.populations[population];assert.equal(rows.length,102);assert.deepEqual(rows.map(r=>r.id),Array.from({length:102},(_,i)=>i));
  assert.equal(rows.reduce((n,r)=>n+r.support,0),total);
  for(const row of rows){for(const arm of ['A','B','C','D'] as const){assert.equal(row.arms[arm].correct.length,3);assert.ok(row.arms[arm].recall.every(v=>/^\d+\.\d{4}$/.test(v)));}for(const contrast of ['B-A','C-A','C-B','C-D'] as const){assert.equal(row.contrasts[contrast].delta_pp.length,3);assert.ok(row.contrasts[contrast].delta_pp.every(v=>/^[+-]\d+\.\d{4}$/.test(v)));}}
 }
 assert.equal(source.populations.canonical[0].arms.A.recall[0],'80.0000');
 assert.deepEqual(source.populations.canonical[0].contrasts['B-A'].corrections,[4,1,1]);
});
test('Class admission refuses empty/wrong source, duplicate classes and mismatched paired counts',async()=>{
 const {FIXED_CLASSES,validateClassSource}=await classSource();
 assert.throws(()=>validateClassSource({}));
 for(const change of [(v:any)=>v.source.sha256='0'.repeat(64),(v:any)=>v.populations.canonical[1].id=0,(v:any)=>v.populations.canonical[0].contrasts['B-A'].corrections[0]++,(v:any)=>v.names.reverse()]){
  const bad=structuredClone(FIXED_CLASSES);change(bad);assert.throws(()=>validateClassSource(bad));
 }
});
test('Class builder reads the retained printed appendix, not predictions or generated boards',async()=>{
 assert.ok(existsSync(new URL('../scripts/build-fixed-classes.ts',import.meta.url)),'Printed-source builder exists');
 const {buildFixedClasses}=await import('../scripts/build-fixed-classes');
 const {FIXED_CLASSES}=await classSource();
 const text=readFileSync(new URL('../../../docs/research/FLOWERS102_FINAL_TEST_CLASSES.md',import.meta.url),'utf8');
 assert.deepEqual(buildFixedClasses(text,FIXED_CLASSES.names),FIXED_CLASSES);
 assert.throws(()=>buildFixedClasses('',FIXED_CLASSES.names));
});
test('Teaching class inspector uses102 source-owned classes and the selected population',()=>{
 for(const population of ['canonical','exact','candidate']){
  const html=renderToStaticMarkup(createElement(TeachingScene,{...props('/flowers/phases/fixed','population='+population+'&contrast=c-b&class_id=43'),envelope:evidence()}));
  assert.equal((html.match(/data-fixed-class=/g)||[]).length,102);
  assert.match(html,/Printed retained appendix/);assert.match(html,/poinsettia/);
  assert.match(html,/Source precision: four decimal places/);assert.match(html,/Class 43/);
  assert.doesNotMatch(html,/Unsupported selectors were reset/);
 }
});
test('Adaptive exposes three cumulative continuation records without losing nine time brackets',()=>{
 const html=renderToStaticMarkup(createElement(AdaptiveScene,{...props('/flowers/phases/adaptive','gate=cost&cost_view=brackets'),envelope:evidence()}));
 assert.equal((html.match(/data-random-continuation=/g)||[]).length,3);
 assert.equal((html.match(/data-bracket=/g)||[]).length,9);
 assert.match(html,/cumulative.*prefix/);assert.match(html,/Overall benefit criteria not met/);
});
test('Bridge selected contrast shows existing paired outcomes for all three seeds',()=>{
 const html=renderToStaticMarkup(createElement(BridgePage,{...props('/flowers/supplement'),envelope:evidence()}));
 assert.equal((html.match(/data-bridge-pair-seed=/g)||[]).length,3);
 assert.match(html,/Left-only correct/);assert.match(html,/Right-only correct/);
 assert.match(html,/Nested|N − VM/);assert.match(html,/1,020/);
});
test('Narrow direct-stage explicit close uses the actual global filtered caller, never query authority',async()=>{
 const {atlasCloseTarget}=await outcomes();
 assert.equal(atlasCloseTarget('/research?task=flowers&status=completed_negative','/flowers/archive'),'/research?task=flowers&status=completed_negative');
 for(const bad of ['/evil','https://example.test','/flowers/archive#fake'])assert.equal(atlasCloseTarget(bad,'/flowers/archive'),'/flowers/archive');
 const html=renderToStaticMarkup(createElement(AtlasPage,{...props('/flowers/stages/flowers_adaptive','returnTo=%2Fevil'),catalog:catalogFixture(),depthReturnPath:'/research?task=flowers&status=completed_negative'}));
 assert.match(html,/href="#\/research\?task=flowers&amp;status=completed_negative"[^>]*>Back to index/);
 assert.doesNotMatch(html,/href="#\/evil"/);
});
test('Printed integer class counts reconcile existing arm endpoints and paired totals',async()=>{
 const {FIXED_CLASSES}=await classSource(),study=evidence().register.studies[1];
 for(const population of ['canonical','exact_sensitivity','candidate_sensitivity'] as const){
  const rows=FIXED_CLASSES.populations[population],p=study.populations[population];
  for(const arm of ['A','B','C','D'] as const)for(const [i,seed]of [17,29,43].entries())assert.equal(rows.reduce((n,r)=>n+r.arms[arm].correct[i],0),p.arms[arm].seeds.find(r=>r.seed===seed)!.correct);
  for(const contrast of ['B-A','C-A','C-B','C-D'] as const){const counts=p.contrasts[contrast].seed_photo_totals;assert.equal(rows.reduce((n,r)=>n+r.contrasts[contrast].corrections.reduce((a,b)=>a+b,0),0),counts.corrections);assert.equal(rows.reduce((n,r)=>n+r.contrasts[contrast].regressions.reduce((a,b)=>a+b,0),0),counts.regressions);}
 }
});
test('Bridge refuses malformed paired detail while retaining its existing aggregate view',async()=>{
 const {bridgePairedRows}=await import('../src/evidence/pages'),raw=evidence().supplements!.flowers_adaptive_bridge as any;
 raw.contrasts[0].paired_counts_by_seed[0]=null;
 assert.equal(bridgePairedRows(raw,'n-vm'),null);
});
test('Research composition has bounded paper/ink layouts and accessible responsive record fields',()=>{
 const path=new URL('../src/walk/research.css',import.meta.url);assert.ok(existsSync(path),'Evidence Walk research stylesheet exists');
 const css=readFileSync(path,'utf8');
 for(const c of ['walk-outcome-layout','walk-record-field','walk-role-transition','walk-fixed-classes','walk-continuations','walk-bridge-pairs'])assert.ok(css.includes(c),c);
 assert.match(css,/@media\s*\(max-width:\s*760px\)/);assert.match(css,/:focus-visible/);assert.match(css,/prefers-reduced-motion/);
 assert.doesNotMatch(css,/@import|\.ev-ci|\.ev-zero|\.ev-axis-labels|display:\s*none[^}]*data-fixed-class/);
});
test('Method keeps the project question and labelled botanical art separate from schematic model roles',()=>{
 const html=renderToStaticMarkup(createElement(MethodBlueprint,{...props('/flowers/method','context=fixed&arm=d'),envelope:evidence()}));
 assert.match(html,/Image Classification and Analysis Using General Vision-Language Models versus Specialized Models/);
 assert.match(html,/data-origin="illustration"/);assert.match(html,/Schematic/);assert.match(html,/only inside R/);
 assert.doesNotMatch(html,/<img/);
});
test('Laptop outcome composition budgets the first viewport for the full mark field',()=>{
 const html=renderToStaticMarkup(createElement(OutcomeBoard,{...props('/tomato/chapters/application-comparison/outcomes'),details:details()}));
 assert.match(html,/Where do the models disagree/);
 const css=readFileSync(new URL('../src/walk/research.css',import.meta.url),'utf8');
 assert.match(css,/\.walk-record-field\s*\{[^}]*height:156px/);
 assert.match(css,/\.walk-group-accounting button strong\s*\{[^}]*grid-column:3/);
});
test('Pale interpretation panels explicitly replace inherited dark-panel caption colors',()=>{
 const css=readFileSync(new URL('../src/walk/research.css',import.meta.url),'utf8');
 assert.match(css,/\.et-interpretation \.et-control-rule\s*\{[^}]*color:var\(--ink/);
 assert.match(css,/\.et-interpretation \.et-interpretation-limit\s*\{[^}]*color:var\(--muted/);
});
test('Selected class survives contrast/path normalization and exact receipt selection',async()=>{
 const {fixedViewPath}=await classSource();
 assert.equal(fixedViewPath('/evidence/fixed?contrast=c-d&population=candidate',new URLSearchParams('class_id=43')),'/evidence/fixed?contrast=c-d&population=candidate&class_id=43');
 assert.equal(fixedViewPath('/evidence/fixed?contrast=b-a',new URLSearchParams()),'/evidence/fixed?contrast=b-a');
});
test('Adaptive cost headline states the negative finding without implying an earlier gain',()=>{
 const html=renderToStaticMarkup(createElement(AdaptiveScene,{...props('/flowers/phases/adaptive','gate=cost'),envelope:evidence()}));
 const heading=html.match(/id="et-gate-interpretation"[\s\S]*?<h2>([^<]+)<\/h2>/)?.[1];
 assert.equal(heading,'No matched-cost recognition benefit.');
});
test('Atlas ownership links keep historical whole rather than hiding or truncating text',()=>{
 const css=readFileSync(new URL('../src/walk/research.css',import.meta.url),'utf8');
 const rule=css.match(/\.research-studio \.ev-atlas \.studio-research-ownership a\{([^}]+)\}/)?.[1]??'';
 assert.match(rule,/white-space:nowrap/);assert.match(rule,/flex-shrink:0/);
 assert.doesNotMatch(rule,/display:none|overflow:hidden|text-overflow:ellipsis/);
});
test('Atlas Study cells keep historical whole with room for text and deliberate narrow table overflow',()=>{
 const catalog=catalogFixture(),html=renderToStaticMarkup(createElement(AtlasPage,{...props('/research'),catalog}));
 const studyCells=[...html.matchAll(/<td class="ev-atlas-task">([^<]+)<\/td>/g)].map(m=>m[1]);
 assert.equal(studyCells.length,catalog.studies.length,'Each Study cell has its own wrapping scope');
 assert.equal(studyCells.filter(task=>task==='historical').length,catalog.studies.filter(r=>r.task==='historical').length);
 const css=readFileSync(new URL('../src/walk/research.css',import.meta.url),'utf8');
 const width=css.match(/\.research-studio \.ev-atlas-col-task\{width:(\d+)px\}/)?.[1];
 assert.ok(Number(width)>=120,'Study column accommodates historical at the existing 16px type size');
 const rule=css.match(/\.research-studio \.ev-atlas \.ev-atlas-index \.ev-atlas-task\{([^}]+)\}/)?.[1]??'';
 assert.match(rule,/white-space:nowrap/);assert.match(rule,/overflow-wrap:normal/);
 assert.doesNotMatch(rule,/font-size|display:none|overflow:hidden|text-overflow:ellipsis/);
 assert.ok(html.includes('class="ev-table-scroll"'));
 assert.match(readFileSync(new URL('../src/evidence/evidence.css',import.meta.url),'utf8'),/\.ev-atlas-pilot \.ev-atlas-index table\{min-width:620px\}/);
});
