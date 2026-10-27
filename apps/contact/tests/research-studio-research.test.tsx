import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {createElement,type ComponentType} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {validateStudies} from '../src/evidence/data';
import {validateContactDetails} from '../src/evidence/tomato';
import {catalogFixture} from './study-fixture';
import {detailFixture} from './tomato-fixture';
import {StudyContent} from '../src/studies/StudyPages';
import {TeachingScene,AdaptiveScene} from '../src/demo-experience/ResearchScenes';
import {OutcomeBoard} from '../src/demo-experience/OutcomeBoard';
import {AtlasPage,BridgePage,TomatoPage,TeachingPage,AdaptivePage} from '../src/evidence/pages';
import {MethodBlueprint} from '../src/evidence/Method';

const root=new URL('../../../',import.meta.url);
function pinned(path:string){const bytes=readFileSync(new URL(path,root));return {raw:JSON.parse(bytes.toString()),source:{path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')}};}
function envelope(){const register=pinned('docs/finishing/2026-10-20/evidence-register.json'),bridge=pinned('outputs/final_demo/20261021/bridge-projection.json');return validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:register.source,register:register.raw,supplements:{flowers_adaptive_bridge:{...bridge.raw,source:bridge.source}}});}
const props=(route:string,q='')=>({route,query:new URLSearchParams(q),navigate:()=>{},onReceipt:()=>{}});
const render=<P extends object,>(component:ComponentType<P>,p:P)=>renderToStaticMarkup(createElement(component,p));
const link=(html:string,path:string)=>assert.ok(html.includes('href="#'+path.replaceAll('&','&amp;')+'"'),path);

test('Flowers overview connects both phases, independent scopes, live tools and complete research',()=>{
 const html=render(StudyContent,{...props('/flowers'),catalog:catalogFixture(),envelope:envelope()});
 assert.match(html,/data-studio-depth="flowers"/);
 for(const path of ['/flowers/foundations','/flowers/phases/fixed','/flowers/phases/adaptive','/flowers/supplement','/flowers/live','/flowers/cases','/flowers/method?context=fixed','/flowers/archive','/research'])link(html,path);
 assert.match(html,/6,149 official-test/);assert.match(html,/1,020 exposed official validation/);
 assert.match(html,/15 retained Flowers research records/);
 assert.match(html,/Complete catalog · all 38 records — unfiltered/);
 assert.match(html,/vision-only training teacher/i);assert.match(html,/all four.*gates were not met/);
});
test('Tomato overview keeps 18 owned stages and a visible research/Flowers rejoin',()=>{
 const html=render(StudyContent,{...props('/tomato'),catalog:catalogFixture(),envelope:envelope()});
 assert.match(html,/data-studio-depth="tomato"/);
 for(const path of ['/tomato/live','/tomato/method','/tomato/archive','/flowers','/research'])link(html,path);
 assert.match(html,/18 retained Tomato research records/);
 assert.match(html,/Full catalog|Complete catalog/);assert.match(html,/Study artwork · not a research record/);
 assert.doesNotMatch(html,/Phase III|independent field validation achieved/);
});
test('Teaching remains its four-contrast instrument with connected depth and exact full-study export',()=>{
 const e=envelope(),before=JSON.stringify(e),html=render(TeachingScene,{...props('/flowers/phases/fixed','contrast=c-d'),envelope:e});
 assert.match(html,/data-studio-depth="flowers"/);
 assert.equal((html.match(/data-teaching-contrast=/g)||[]).length,4);
 for(const path of ['/flowers','/flowers/method?context=fixed','/flowers/archive','/research'])link(html,path);
 assert.match(html,/Pairing remains unresolved/);assert.match(html,/All twelve seed \/ arm scores/);
 assert.match(html,/format=csv&amp;study=flowers_fixed/);assert.equal(JSON.stringify(e),before);
});
test('Adaptive retains all nine exact brackets, negative gates and a separate Bridge rejoin',()=>{
 const html=render(AdaptiveScene,{...props('/flowers/phases/adaptive','gate=cost&cost_view=brackets'),envelope:envelope()});
 assert.match(html,/data-studio-depth="flowers"/);assert.equal((html.match(/data-bracket=/g)||[]).length,9);
 assert.equal((html.match(/data-adaptive-gate=/g)||[]).length,4);
 assert.match(html,/Overall benefit criteria not met/);link(html,'/flowers/method?context=adaptive');link(html,'/flowers/supplement');
 assert.match(html,/format=json&amp;study=flowers_adaptive/);
});
test('Adaptive opens an endpoint workbench before the frozen decision details and restores its URL choices',()=>{
 const e=envelope(),before=JSON.stringify(e);
 const html=render(AdaptiveScene,{...props('/flowers/phases/adaptive','gate=selection&bench_mode=paired&bench_metric=accuracy&bench_seed=29&bench_arm=C'),envelope:e});
 assert.match(html,/aria-label="Adaptive experiment workbench"/);
 assert.match(html,/data-workbench-view="paired"/);assert.match(html,/data-workbench-selection="C"/);
 assert.match(html,/Accuracy difference vs Random \(pp\)/);
 assert.equal((html.match(/data-paired-seed=/g)||[]).length,1);assert.match(html,/data-paired-seed="29"/);
 assert.ok(html.indexOf('aria-label="Adaptive experiment workbench"')<html.indexOf('data-adaptive-rail'));
 assert.equal((html.match(/data-adaptive-gate=/g)||[]).length,4);
 assert.equal(JSON.stringify(e),before);
 const header=html.match(/<header class="et-adaptive-heading">[\s\S]*?<\/header>/)?.[0]||'';
 assert.ok(!header.includes('The interaction-aware policy is compared'),'Keep repeated setup out of the first-screen chart space');
 const entry=readFileSync(new URL('../src/main.tsx',import.meta.url),'utf8');
 assert.match(entry,/import ['"].\/demo-experience\/AdaptiveWorkbench.css['"]/);
});
test('Adaptive explains the weak measurement assay without relabelling feedback checks as accuracy',()=>{
 const html=render(AdaptiveScene,{...props('/flowers/phases/adaptive'),envelope:envelope()});
 assert.match(html,/data-measurement-diagnosis="2026-10-26"/);
 assert.match(html,/Why was the interaction signal nearly zero/);
 assert.match(html,/training photographs, not an optimizer-held-out probe set/);
 assert.match(html,/one temporary optimizer update/);
 assert.match(html,/not recognition accuracy/);
 assert.match(html,/4 \/ 756/);assert.match(html,/4 \/ 1,020/);
 assert.match(html,/not a revised gate or a new training result/);
 const other=envelope();other.source.sha256='a'.repeat(64);
 const unavailable=render(AdaptiveScene,{...props('/flowers/phases/adaptive'),envelope:other});
 assert.doesNotMatch(unavailable,/data-measurement-diagnosis/,'Never attach this source-specific audit to a different register');
});
test('Bridge exposes all nine exact contrast rows in one ledger without mixing uncertainty roles',()=>{
 const e=envelope(),before=JSON.stringify(e),html=render(BridgePage,{...props('/flowers/supplement'),envelope:e});
 assert.match(html,/data-studio-depth="flowers"/);
 assert.equal((html.match(/data-bridge-contrast=/g)||[]).length,9);
 assert.match(html,/All nine contrast records/);assert.match(html,/97.5%/);assert.match(html,/95%/);
 assert.match(html,/original adaptive failure unchanged/);assert.match(html,/Return to adaptive decision/);
 assert.match(html,/Actual billed wall time|Execution accounting/);link(html,'/flowers/method?context=adaptive');
 assert.equal(JSON.stringify(e),before);
 const nll=render(BridgePage,{...props('/flowers/supplement','view=exploratory&metric=nll&contrast=rel-vm'),envelope:e});
 assert.match(nll,/Open all nine accuracy contrast records/);
 assert.doesNotMatch(nll,/Primary 97.5%|data-bridge-contrast=/);
});
test('Global research preserves all 38 records and independent study ownership under filters',()=>{
 const catalog=catalogFixture(),before=JSON.stringify(catalog);
 const all=render(AtlasPage,{...props('/research'),catalog});
 assert.match(all,/data-studio-depth="research"/);assert.equal((all.match(/data-stage-id=/g)||[]).length,38);
 for(const path of ['/tomato/archive','/flowers/archive','/research?task=historical'])link(all,path);
 assert.match(all,/18<\/strong> Tomato/);assert.match(all,/15<\/strong> Flowers/);assert.match(all,/5<\/strong> historical/);
 const filtered=render(AtlasPage,{...props('/research','task=flowers&status=completed_negative'),catalog});
 assert.match(filtered,/Complete catalog · all 38 records/);assert.match(filtered,/18<\/strong> Tomato/);
 assert.equal(JSON.stringify(catalog),before);
});
test('Paired outcomes offer source, disease and all-seed access without inventing photographs',()=>{
 const details=validateContactDetails(detailFixture()),before=JSON.stringify(details);
 const html=render(OutcomeBoard,{...props('/tomato/chapters/application-comparison/outcomes','view=ledger&outcome=qwen-only'),details,reviewData:null});
 assert.match(html,/data-studio-depth="tomato"/);
 assert.match(html,/Reference disease/);
 for(const disease of ['Early blight','Late blight','Leaf mold'])assert.ok(html.includes(disease));
 link(html,'/tomato/chapters/application-comparison?lens=runs');link(html,'/tomato/method');
 assert.match(html,/T013/);assert.match(html,/T017/);assert.match(html,/Saved facts only · original not supplied/);
 for(const alias of ['T013','T017']){
  const record=details.tomato.audit!.records.find(r=>r.alias===alias)!;
  assert.ok(html.includes('data-ledger-record="'+record.id+'"'),alias+' keeps its full row identity');
  const selected=render(OutcomeBoard,{...props('/tomato/chapters/application-comparison/outcomes','view=ledger&inspect=open&outcome=qwen-only&record='+record.id),details,reviewData:null});
  assert.match(selected,/Original photograph not included/);assert.ok(selected.includes('aria-label="Open selected source record '+alias+'"'),alias+' has an exact source return target');
 }
 assert.doesNotMatch(html,/<img/);assert.equal(JSON.stringify(details),before);
});
test('Tomato source lens and method retain current study ownership and visible returns',()=>{
 const html=render(TomatoPage,{...props('/tomato/chapters/application-comparison','lens=source'),envelope:envelope(),details:validateContactDetails(detailFixture())});
 assert.match(html,/data-studio-depth="tomato"/);assert.match(html,/Within-source accuracy/);link(html,'/tomato/archive');
 const method=render(MethodBlueprint,{...props('/flowers/method','context=fixed&arm=d'),envelope:envelope()});
 assert.match(method,/data-studio-depth="flowers"/);link(method,'/flowers/phases/fixed');link(method,'/flowers');
 assert.match(method,/Schematic/);assert.match(method,/only inside R/);assert.doesNotMatch(method,/data:image/);
});
test('Non-presentation teaching, control and adaptive remain part of the same research product',()=>{
 for(const q of ['','mode=control&contrast=c-d']){
  const html=render(TeachingPage,{...props('/flowers/phases/fixed',q),envelope:envelope(),details:null});
  assert.match(html,/data-studio-depth="flowers"/);link(html,'/flowers');link(html,'/research');
 }
 const html=render(AdaptivePage,{...props('/flowers/phases/adaptive'),envelope:envelope()});
 assert.match(html,/data-studio-depth="flowers"/);link(html,'/flowers/method?context=adaptive');
});
test('Research styling is studio-scoped, readable, reflowing and focus-visible without touching chart geometry',()=>{
 const path=new URL('../src/studio/research-depth.css',import.meta.url);
 assert.ok(existsSync(path),'Connected research stylesheet exists');
 const css=readFileSync(path,'utf8');
 for(const surface of ['.studio-research-access','.studio-research-ownership','.studio-bridge-ledger','.study-phase-folio','.ev-bridge','.ev-atlas','.method-page'])assert.ok(css.includes(surface),surface);
 assert.match(css,/\.research-studio/);assert.match(css,/:focus-visible/);
 assert.match(css,/@media\s*\(max-width:\s*760px\)/);assert.match(css,/overflow-x:\s*auto/);
 assert.match(css,/min-height:\s*44px/);assert.match(css,/prefers-reduced-motion/);
 assert.doesNotMatch(css,/\.ev-ci|\.ev-zero|\.ev-axis-labels|\.et-contrast-chart|@import|url\(/);
});
