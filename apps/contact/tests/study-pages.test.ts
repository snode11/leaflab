import test from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {readFileSync} from 'node:fs';
import {renderToStaticMarkup} from 'react-dom/server';
import {catalogFixture} from './study-fixture';
const props=(route:string,query='')=>({route,query:new URLSearchParams(query),navigate:(_:string)=>{},onReceipt:(_:unknown)=>{}});
async function api(){return import('../src/studies');}
test('study overviews are distinct dossier/folio surfaces with real chapter and tool routes',async()=>{
 const a=await api(),catalog=catalogFixture();
 const tomato=renderToStaticMarkup(createElement(a.StudyPages,{...props('/tomato'),catalog,envelope:null}));
 assert.match(tomato,/General model or specialist/);assert.match(tomato,/Direct application comparison/);assert.equal((tomato.match(/data-study-chapter=/g)??[]).length,4);assert.match(tomato,/18 retained/);assert.match(tomato,/Application comparison unavailable/);assert.match(tomato,/href="#\/tomato\/live"/);assert.doesNotMatch(tomato,/Phase I|133 \/ 138/);assert.match(tomato,/src="\/hero-leaf.jpg"/);assert.match(tomato,/Study artwork · not a research record/);
 const flowers=renderToStaticMarkup(createElement(a.StudyPages,{...props('/flowers'),catalog,envelope:null}));
 assert.match(flowers,/What was built/);assert.match(flowers,/Vision-only training teacher/);assert.match(flowers,/DINOv2 supplies training targets/);assert.match(flowers,/Foundations/);assert.match(flowers,/Phase I · Fixed teaching/);assert.match(flowers,/Phase II · Adaptive teaching/);assert.match(flowers,/Bridge supplement/);assert.match(flowers,/controlled specialist-teaching benchmark, not field validation of Tomato/);assert.doesNotMatch(flowers,/<h[1-6][^>]*>Phase (?:0|III|IV)\b|role="progressbar"/);
 assert.match(flowers,/6,149 official-test photographs · three fitted seeds/);
 assert.match(flowers,/1,020 exposed official validation photographs · three fitted seeds/);
 assert.doesNotMatch(flowers,/populations,not|outcomes,class|measurement,selection/);
 assert.equal(a.supportsStudyRoute('/tomato/chapters/application-comparison'),false);assert.equal(a.supportsStudyRoute('/flowers/phases/fixed'),false);assert.equal(a.supportsStudyRoute('/tomato/chapters/unknown'),false);
});
test('study folios preserve distinct desktop proportions and flow at narrow/enlarged widths',()=>{
 const css=readFileSync(new URL('../src/studies/studies.css',import.meta.url),'utf8');
 assert.match(css,/\.study-tomato-dossier\s*\{[^}]*grid-template-columns:\s*minmax\(0,\.86fr\) minmax\(0,1\.14fr\)/);
 assert.match(css,/\.study-phase-folios\s*\{[^}]*grid-template-columns:\s*repeat\(2,minmax\(0,1fr\)\)/);
 assert.match(css,/\.study-phase-adaptive\s*\{[^}]*background:\s*var\(--ink/);
 assert.match(css,/@media\(max-width:1100px\)[\s\S]*grid-template-columns:1fr/);
 assert.match(css,/prefers-reduced-motion:reduce/);
});
test('measured overview correction budgets useful content before decorative/caption space',()=>{
 const css=readFileSync(new URL('../src/studies/studies.css',import.meta.url),'utf8');
 assert.match(css,/\.study-editorial-plate\s*\{[^}]*height:210px/);
 assert.match(css,/\.study-preview caption\s*\{[^}]*padding:4px 0[^}]*margin:0/);
 assert.match(css,/\.study-chapter-ledger>section\s*\{[^}]*min-height:118px/);
 assert.match(css,/\.study-phase-folio\s*\{[^}]*min-height:330px/);
 assert.match(css,/\.study-supplement-band>div\s*\{[^}]*display:grid/);
 assert.match(css,/@media\(min-width:1101px\) and \(max-width:1350px\)[\s\S]*\.study-editorial-plate\s*\{height:170px/);
});
test('study primary actions use functional Instrument Sans,not editorial display type',()=>{
 const css=readFileSync(new URL('../src/studies/studies.css',import.meta.url),'utf8');
 assert.match(css,/\.study-page \.study-primary-action\s*\{[^}]*font:600 16px\/1\.25 'Instrument Sans',sans-serif/);
});
test('chapter hubs retain exact rows,source findings and honest unavailable deep projections',async()=>{
 const a=await api(),catalog=catalogFixture();
 for(const [route,n]of [['/tomato/chapters/reference-comparisons',3],['/tomato/chapters/refinement-reliability',8],['/tomato/chapters/continuation-controls',6],['/flowers/foundations',5]] as const){
  const html=renderToStaticMarkup(createElement(a.StudyPages,{...props(route),catalog,envelope:null}));assert.equal((html.match(/data-chapter-record=/g)??[]).length,n);assert.match(html,/Open stage/);assert.match(html,/Detailed quantities unavailable|Detailed comparison unavailable/);assert.match(html,/data-receipt-id="catalog:/);assert.doesNotMatch(html,/Run historical|independent experiments/);
 }
 const foundations=renderToStaticMarkup(createElement(a.StudyPages,{...props('/flowers/foundations'),catalog,envelope:null}));assert.match(foundations,/one overview \+ nine overlapping details/);assert.match(foundations,/equal probability fusion/);assert.match(foundations,/The multi-view system is established. What should its teacher teach/);
});
test('unknown and outside-chapter selection never silently substitute a favorable record',async()=>{
 const a=await api(),catalog=catalogFixture(),render=(q:string)=>renderToStaticMarkup(createElement(a.StudyPages,{...props('/tomato/chapters/refinement-reliability',q),catalog,envelope:null}));
 assert.match(render('selected=flowers_final_test'),/belongs to another chapter/);assert.match(render('selected=flowers_final_test'),/href="#\/flowers\/stages\/flowers_final_test"/);
 assert.match(render('selected=not_present'),/Selection unavailable/);assert.doesNotMatch(render('selected=not_present'),/data-selected-record="tomato_source_refinement"/);
 const group=render('group=reliability');assert.equal((group.match(/data-chapter-record=/g)??[]).length,3);assert.match(group,/data-selected-record="tomato_second_opinion"/);assert.match(group,/Selection reset/);
 const bad=renderToStaticMarkup(createElement(a.StudyPages,{...props('/tomato'),catalog:null,envelope:null}));assert.match(bad,/Catalog unavailable/);assert.doesNotMatch(bad,/18 retained research records/);
});
test('chapter selection and working context use the same default/group-reset source record',async()=>{
 const {chapterSelection}=await import('../src/studies/StudyPages'),{STUDY_CHAPTERS}=await import('../src/studies/manifest');
 const chapter=STUDY_CHAPTERS.find(c=>c.id==='refinement-reliability')!,catalog=catalogFixture();
 assert.equal(chapterSelection(catalog,chapter,new URLSearchParams()).selected?.id,'tomato_source_refinement');
 const reset=chapterSelection(catalog,chapter,new URLSearchParams('group=reliability&selected=tomato_patch'));
 assert.equal(reset.selected?.id,'tomato_second_opinion');assert.match(reset.notice,/Selection reset/);
 assert.equal(chapterSelection(catalog,chapter,new URLSearchParams('selected=flowers_final_test')).selected,undefined);
});
