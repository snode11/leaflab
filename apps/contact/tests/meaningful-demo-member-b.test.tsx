import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {validateStudies} from '../src/evidence/data';
import {validateContactDetails} from '../src/evidence/tomato';
import {detailFixture} from './tomato-fixture';
import {OutcomeBoard} from '../src/demo-experience/OutcomeBoard';
import {TomatoComparePage,TomatoPage} from '../src/evidence/TomatoPages';
import {TeachingScene,AdaptiveScene} from '../src/demo-experience/ResearchScenes';
import {StudioMap,StudioConclusion,conclusionFindings} from '../src/studio/StudioPages';
import {Bench,ReadinessConsole} from '../src/LivePages';
import {LiveSession} from '../src/live';
import {walkOutcomes} from '../src/walk/outcomes';
import {WALK_STOPS,studioNext} from '../src/studio/structure';
import {studioReturns} from '../src/demo-experience/state';

const props=(route:string,q='')=>({route,query:new URLSearchParams(q),navigate(){},onReceipt(){}});
function evidence(){
 const path='docs/finishing/2026-10-20/evidence-register.json',bytes=readFileSync(new URL('../../../'+path,import.meta.url));
 return validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:{path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')},register:JSON.parse(bytes.toString())});
}
const details=()=>validateContactDetails(detailFixture());
test('opening leads into the saved research decision before optional live operation',()=>{
 let calls=0;const session=new LiveSession(async()=>{calls++;throw Error('No inference');}),before=session.snapshot;
 const page=html(<Bench {...props('/tomato/live')} session={session} presentation/>);
 assert.ok(page.indexOf('Follow the saved evidence')>=0&&page.indexOf('Follow the saved evidence')<page.indexOf('Start with Tomato'));
 assert.match(page,/One upload illustrates operation/);assert.match(page,/not the research conclusion/);assert.match(page,/Open Context Trial/);
 assert.equal(session.snapshot,before);assert.equal(calls,0);
});
test('visible Tomato comparison explains its paired question, outcome and consequence',()=>{
 const page=html(<OutcomeBoard {...props('/tomato/chapters/application-comparison/outcomes')} details={details()}/>);
 for(const text of ['How to read the Tomato comparison','What was compared?','14 Compact-only gains','2 Qwen-only losses','12 more correct','What follows?','not independent field accuracy','different input pipelines'])assert.ok(page.includes(text),text);
});
test('Tomato reading follows the selected seed rather than borrowing the A43 outcome',()=>{
 const value=details(),view=walkOutcomes(value.tomato.audit!,new URLSearchParams('seed=17'));
 const page=html(<OutcomeBoard {...props('/tomato/chapters/application-comparison/outcomes','seed=17')} details={value}/>),reading=page.match(/aria-label="How to read the Tomato comparison"[\s\S]*?<\/section>/)?.[0]||'';
 assert.ok(reading.includes(view.full.counts[1]+' Compact-only gains'));assert.ok(reading.includes(view.full.counts[2]+' Qwen-only losses'));assert.ok(reading.includes('Qwen A17'));assert.ok(reading.includes((view.full.compact-view.full.qwen)+' more correct'));
});
test('both canonical Tomato study views preserve source values and explain the comparison',()=>{
 const envelope=evidence(),detail=details(),before=JSON.stringify({envelope,detail});
 for(const Component of [TomatoPage,TomatoComparePage]){
  const page=html(<Component {...props('/tomato/chapters/application-comparison')} envelope={envelope} details={detail}/>);
  assert.match(page,/How to read the Tomato comparison/);assert.match(page,/What follows\?/);assert.match(page,/138/);
 }
 assert.equal(JSON.stringify({envelope,detail}),before);
});
test('fixed teaching explains the actual comparison and the practical consequence',()=>{
 const page=html(<TeachingScene {...props('/flowers/phases/fixed','contrast=b-a')} envelope={evidence()}/>);
 assert.match(page,/What is compared\?/);assert.match(page,/same compact student/);assert.match(page,/teacher target for the matching view/);assert.match(page,/What follows\?/);assert.match(page,/Keep the tested view-matched recipe/);
});
test('disrupted control explains the unresolved mechanism without treating uncertainty as equivalence',()=>{
 const page=html(<TeachingScene {...props('/flowers/phases/fixed','contrast=c-d')} envelope={evidence()}/>);
 assert.match(page,/scrambles only the relative pairings/);assert.match(page,/does not resolve whether correct pairing matters/);assert.match(page,/not equivalence/);assert.match(page,/Do not claim the pairing mechanism/);
});
test('adaptive scene explains four different questions and retains the overall negative decision',()=>{
 const questions=['repeatable combination effect','choose better teaching sets','same training length','same measured time budget'];
 for(const [index,gate] of ['measurement','selection','recognition','cost'].entries()){
  const page=html(<AdaptiveScene {...props('/flowers/phases/adaptive','gate='+gate)} envelope={evidence()}/>);
  assert.ok(page.includes(questions[index]),questions[index]);assert.equal((page.match(/data-adaptive-gate=/g)||[]).length,4);assert.match(page,/Overall benefit criteria not met/);assert.match(page,/Required/);assert.match(page,/Observed/);assert.match(page,/Consequence/);
 }
});
test('adaptive main path continues to the conclusion and identifies Bridge as a separate optional question',()=>{
 const page=html(<AdaptiveScene {...props('/flowers/phases/adaptive')} envelope={evidence()}/>);
 assert.match(page,/Optional Bridge supplement/);assert.match(page,/does not repair the failed adaptive requirements/);assert.match(page,/data-walk-next="\/conclusion"/);
 assert.equal(studioNext('/flowers/phases/adaptive')?.path,'/conclusion');
});
test('adaptive conclusion action preserves the exact cost-bracket caller for Resume work',()=>{
 const source=readFileSync(new URL('../src/demo-experience/ResearchScenes.tsx',import.meta.url),'utf8');
 assert.match(source,/data-walk-next="\/conclusion"\s+onClick=\{\(\)=>props\.navigate\('\/conclusion',\{depth:true\}\)\}/);
 const caller='/flowers/phases/adaptive?gate=cost&cost_view=brackets&seed=29&method=n',position={top:680,documentScroll:{top:1150,left:0},details:[true],scrolls:[{top:0,left:140}],focus:{id:'et-gate-exact',receipt:null,label:null,text:'Exact matched-cost recognition requirement',tag:'summary'}};
 const frames=studioReturns([],{path:caller,position},'/conclusion',{depth:true});
 assert.equal(frames.at(-1)?.path,caller);assert.deepEqual(frames.at(-1)?.position,position);
 assert.deepEqual(studioReturns(frames,{path:'/conclusion'},caller,{restore:true}),[]);
});
test('conclusion gives visible scoped consequences and an honest current training decision',()=>{
 const envelope=evidence(),before=JSON.stringify(envelope),page=html(<StudioConclusion navigate={()=>{}} envelope={envelope}/>);
 assert.equal(conclusionFindings(envelope).length,3);assert.equal((page.match(/class="walk-finding-consequence"/g)||[]).length,4);
 for(const text of ['What can we use now?','No new training is needed to explain these saved studies','Independent recognition evidence','not an automatic training job','Optional Context Trial','133/138','6,149','1,020'])assert.ok(page.includes(text),text);
 assert.equal(JSON.stringify(envelope),before);
 const missing=html(<StudioConclusion navigate={()=>{}} envelope={null}/>);assert.doesNotMatch(missing,/walk-finding-consequence|Keep the tested view-matched recipe/);
});
test('map makes the main research progression explicit and detours optional',()=>{
 const page=html(<StudioMap navigate={()=>{}}/>);
 assert.match(page,/not a tour of charts/);assert.match(page,/Optional branches answer a specific follow-up question/);
 assert.deepEqual(WALK_STOPS.map(s=>s.id),['observe','saved-trial','public-check','fixed','harms','control','adaptive','conclusion']);assert.match(page,/different populations/);
});
test('readiness is an operational check, not model-quality proof or a training prerequisite',()=>{
 let calls=0;const session=new LiveSession(async()=>{calls++;throw Error('No new API');}),before=session.snapshot;
 const page=html(<ReadinessConsole {...props('/system')} session={session}/>);
 assert.match(page,/not model-quality evidence/);assert.match(page,/No new training is needed/);assert.match(page,/saved presentation/);assert.equal(session.snapshot,before);assert.equal(calls,0);
});
