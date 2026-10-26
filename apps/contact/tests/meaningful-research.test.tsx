import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {validateStudies} from '../src/evidence/data';
import {AdaptivePage, BridgePage, EvidenceIndex, TeachingPage} from '../src/evidence/pages';
import {AtlasPage} from '../src/evidence/pages';
import {StudyContent} from '../src/studies/StudyPages';
import {catalogFixture} from './study-fixture';

const root=new URL('../../../',import.meta.url);
const read=(path:string)=>readFileSync(new URL(path,root));
const source=(path:string)=>({path,bytes:read(path).length,sha256:createHash('sha256').update(read(path)).digest('hex')});
function studies(){return validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:source('docs/finishing/2026-10-20/evidence-register.json'),register:JSON.parse(read('docs/finishing/2026-10-20/evidence-register.json').toString()),supplements:{flowers_adaptive_bridge:{...JSON.parse(read('outputs/final_demo/20261021/bridge-projection.json').toString()),source:source('outputs/final_demo/20261021/bridge-projection.json')}}});}
const props=(route:string,query='')=>({route,query:new URLSearchParams(query),navigate:(_:string)=>{},onReceipt:(_:unknown)=>{}});
const contains=(html:string,pattern:RegExp,message:string)=>assert.ok(pattern.test(html),message);
const adaptive=(query='')=>renderToStaticMarkup(createElement(AdaptivePage,{...props('/flowers/phases/adaptive',query),envelope:studies()}));

test('measurement explains combination feedback with readable observed and required counts per training stage',()=>{
 const html=adaptive();
 contains(html,/repeatable combination effect/i,'Explain what measurement measures');
 contains(html,/not (?:recognition |test )?accuracy/i,'Do not confuse feedback qualification with recognition accuracy');
 for(const epochs of ['6–20','21–40','41–60'])contains(html,new RegExp('Epochs '+epochs),'Map every source stage to its training epochs');
 for(const pair of ['1 / 756','0 / 1020','152 / 756','204 / 1020'])assert.ok(html.includes(pair),'Show observed and minimum-required counts: '+pair);
 contains(html,/20% in each stage/,'The rate gate is per stage, not pooled');
 contains(html,/1 of 2,796 feedback checks/,'Show the small observed total without making it a pooled gate');
 assert.ok(!html.includes('ev-measurement-ruler'),'Do not hide the result in near-invisible full-range bars');
});

test('measurement defines the training-photo anchor and retains exact frozen rules as depth',()=>{
 const html=adaptive();
 contains(html,/training photograph used to probe a teaching-choice menu/,'Define anchor in everyday terms');
 contains(html,/Minimum 30 required/,'Keep distinct-anchor threshold');
 contains(html,/1<\/strong> distinct qualifying anchor/,'Keep actual distinct-anchor count');
 contains(html,/same nonzero sign/,'Keep repeat sign rule');
 contains(html,/both 10ε and 5% of the larger repeat menu-utility range/,'Keep exact scale rule');
 contains(html,/more than half of qualifying episodes under leave-one-out analysis/,'Keep influence rule');
 contains(html,/0\.0013227513227513227/,'Retain source precision in depth');
});

test('measurement leads with the decision and anchor shortfall before its detailed counts',()=>{
 const html=adaptive();
 const table=html.indexOf('class="ev-measurement-counts');
 assert.ok(table>0);
 for(const name of ['ev-measurement-result','ev-measurement-anchor']){
  const at=html.indexOf('class="'+name+'"');
  assert.ok(at>0&&at<table,name+' must be readable before the measurements');
 }
});

test('direct research stages use a full reading surface rather than an empty two-column index',()=>{
 const catalog=catalogFixture(),row=catalog.studies.find(r=>r.id==='flowers_adaptive')!;
 const html=renderToStaticMarkup(createElement(AtlasPage,{...props('/flowers/stages/'+row.id),catalog}));
 contains(html,/ev-stage-full/,'Direct stage keeps its distinct layout scope');
 contains(html,/class="ev-atlas-summary"/,'Guide and unchanged finding share a readable summary');
 assert.ok(!html.includes('class="ev-atlas-index"'),'Do not create an empty index column');
 const css=readFileSync(new URL('../src/evidence/evidence.css',import.meta.url),'utf8');
 contains(css,/\.ev-stage-full\.ev-atlas-pilot\.ev-atlas-open \.ev-atlas-layout\s*\{[^}]*grid-template-columns:\s*minmax\(0,1fr\)/,'Direct record spans the available surface');
 contains(css,/\.ev-stage-full\.ev-atlas-pilot \.ev-atlas-detail\s*\{[^}]*position:\s*static[^}]*max-height:\s*none/,'Direct record scrolls with the document, not a second sticky panel');
});

test('selection explains regret units and the failed overall comparison without turning it into accuracy',()=>{
 const html=adaptive('gate=selection');
 contains(html,/utility left on the table/i,'Define regret rather than leaving a technical label');
 contains(html,/not an image error rate/i,'Keep utility separate from recognition');
 contains(html,/both Additive and Cubic-additive/,'Name both required comparators');
 contains(html,/does not establish recognition benefit/i,'State why one successful subcomparison is insufficient');
 for(const v of ['8.944717992969061e-7','1.4147300981089105e-7'])assert.ok(html.includes(v),'Keep source gain '+v);
});

test('recognition and cost explain different fair-comparison questions and negative decisions',()=>{
 const recognition=adaptive('gate=recognition'),cost=adaptive('gate=cost');
 contains(recognition,/same 60 epochs and 5,100 updates/,'Define fixed budget');
 contains(recognition,/Random, Additive and Cubic-additive/,'Expand comparison initials');
 contains(recognition,/does not prove equivalence or universal Random superiority/,'Do not overread negative evidence');
 contains(cost,/last complete update within each method’s measured training-time budget/,'Explain recorded cost matching');
 contains(cost,/extra complexity did not earn a demonstrated recognition benefit/,'Give a bounded consequence');
 contains(cost,/separate from the longer-budget bridge supplement/,'Keep Bridge separate');
 contains(cost,/<h2>Did extra complexity help at matched cost\?<\/h2>/,'Do not presuppose a gain that the study did not establish');
});

test('plain-language meaning and Measurement counts remain readable in light and dark narrow layouts',()=>{
 const css=readFileSync(new URL('../src/evidence/evidence.css',import.meta.url),'utf8');
 contains(css,/\.ev-study-meaning\s*\{[^}]*color:\s*inherit/,'Explanation color follows paper or dark drawer');
 contains(css,/\.ev-study-meaning dl\s*\{[^}]*grid-template-columns:\s*repeat\(3,minmax\(0,1fr\)\)/,'Use a bounded three-part reading order');
 contains(css,/@media\s*\(max-width:760px\)[\s\S]*?\.ev-study-meaning dl[^}]*grid-template-columns:\s*1fr/,'Stack explanation blocks on narrow screens');
 contains(css,/\.ev-measurement-counts\s*\{[^}]*overflow-x:auto/,'Counts stay contained at narrow widths');
});

test('fixed teaching explains what changed and what the selected comparison can support',()=>{
 const render=(query:string)=>renderToStaticMarkup(createElement(TeachingPage,{...props('/flowers/phases/fixed',query),envelope:studies(),details:null}));
 const fixed=render('contrast=b-a'),control=render('mode=control&contrast=c-d'),sensitivity=render('population=exact&contrast=b-a');
 contains(fixed,/same compact student/i,'Explain teacher changes versus student deployment');
 contains(fixed,/corresponding overview and detail views/i,'Define view-matched teaching');
 contains(fixed,/B versus A/,'Name selected recipe comparison in prose');
 contains(fixed,/does not isolate why the recipe works/i,'Keep mechanism limit near consequence');
 contains(fixed,/6,149 official-test/,'Keep canonical scope');
 contains(control,/only the relative-pairing term/i,'Explain intervention held against control');
 contains(control,/not evidence that pairing is irrelevant/i,'Do not infer equivalence');
 contains(sensitivity,/not a fresh test or independent confirmation/,'Keep sensitivity boundary');
 assert.ok(!sensitivity.includes('6,149 official-test photos'),'Never relabel sensitivity as canonical');
});

test('Bridge explains fixed recipes versus adaptive endpoints without claiming equal time or repaired gates',()=>{
 const html=renderToStaticMarkup(createElement(BridgePage,{...props('/flowers/supplement'),envelope:studies()}));
 contains(html,/view-matched and relative recipes/i,'Expand the new fit labels');
 contains(html,/same 60-epoch length, not the same measured time/i,'State the comparison budget');
 contains(html,/keep the simpler teaching recipes as useful references/i,'Explain the scoped consequence');
 contains(html,/not a repair/,'Do not rescue the failed adaptive claim');
 contains(html,/1,020 exposed validation/,'Keep exposed-validation scope');
 contains(html,/97\.5%/,'Keep interval family');
});

test('index and catalog distinguish useful research decisions from a count of successful experiments',()=>{
 const envelope=studies(),catalog=catalogFixture();
 const index=renderToStaticMarkup(createElement(EvidenceIndex,{...props('/evidence','task=flowers'),envelope}));
 contains(index,/negative findings are decisions/i,'Index explains why negative research belongs');
 const atlas=renderToStaticMarkup(createElement(AtlasPage,{...props('/research','selected=flowers_adaptive'),catalog}));
 const chapter=renderToStaticMarkup(createElement(StudyContent,{...props('/flowers/foundations','selected=flowers_coverage'),catalog,envelope}));
 contains(atlas,/not 38 independent successes/,'Do not equate catalog size with confirmation');
 for(const html of [atlas,chapter])contains(html,/data-record-meaning=/,'Integrate source-bound Main explanation');
 assert.ok(atlas.includes(catalog.studies.find(r=>r.id==='flowers_adaptive')!.claim),'Retain original saved claim');
});
