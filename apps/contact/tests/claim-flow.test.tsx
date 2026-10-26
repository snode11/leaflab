import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {readTomatoReviewFixture} from './python-fixture';
import {resolveRoute,pageTitle} from '../src/navigation';
import * as structure from '../src/studio/structure';
import * as pages from '../src/studio/StudioPages';
import {EvidenceTableShell} from '../src/demo-experience/Shell';

const root=fileURLToPath(new URL('../../../',import.meta.url));
function study(){const path='docs/finishing/2026-10-20/evidence-register.json',raw=readFileSync(new URL('../../../'+path,import.meta.url));return {schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,source:{path,bytes:raw.length,sha256:createHash('sha256').update(raw).digest('hex')},register:JSON.parse(raw.toString())};}
function review(){return readTomatoReviewFixture(root);}

test('saved Claim Test is a real Tomato route with a known default and no native selectors',()=>{
 const parsed=resolveRoute('#/tomato/claim-test');assert.equal(parsed.kind,'saved-trial');assert.equal(parsed.scope,'tomato');assert.equal(parsed.query.get('case'),'E02');assert.equal(parsed.query.get('comparison'),'crop');
 const exact=resolveRoute('#/tomato/claim-test?case=E01&comparison=crop&turn=ct-1&job=private&run=now&frame=2');assert.equal(exact.kind,'saved-trial');assert.equal(exact.query.get('turn'),'ct-1');for(const key of ['job','run','frame'])assert.equal(exact.query.has(key),false);
 assert.match(pageTitle('/tomato/claim-test'),/Claim Test/i);
});
test('invalid saved case, comparison and malformed turn never become a guessed result',()=>{
 for(const query of ['case=E99','case=E01&comparison=identity-control','comparison=run','turn=../private','turn=ct-0'])assert.equal(resolveRoute('#/tomato/claim-test?'+query).kind,'unavailable',query);
 for(const comparison of ['crop','earlier-crop','identity-control'])assert.equal(resolveRoute('#/tomato/claim-test?case=E02&comparison='+comparison).kind,'saved-trial');
});
test('the required path is eight saved-evidence frames and the live crop lab is only a branch',()=>{
 assert.deepEqual(structure.WALK_STOPS.map(s=>s.id),['observe','saved-trial','public-check','fixed','harms','control','adaptive','conclusion']);
 assert.ok(structure.WALK_BRANCHES.some(s=>s.id==='challenge'));
 assert.equal(structure.studioNext('/tomato/live')?.path,'/tomato/claim-test?case=E02&comparison=crop');
 assert.equal(structure.studioNext('/tomato/claim-test?case=E01&comparison=crop&turn=ct-1')?.path,'/tomato/public-check');
 assert.equal(structure.studioNext('/tomato/public-check')?.path,'/flowers/phases/fixed');
});
test('the teaching sequence distinguishes gain, exact harm, mechanism control and adaptive cost',()=>{
 const harm=structure.studioNext('/flowers/phases/fixed')?.path;assert.ok(harm);const q=new URLSearchParams(harm.split('?')[1]);assert.equal(q.get('case_outcome'),'regression');assert.equal(q.get('case_seed'),'17');assert.equal(q.get('case_record'),'b-a:17:4');
 assert.equal(structure.walkVisitKey(harm),'harms');
 const control=structure.studioNext(harm)?.path;assert.ok(control);assert.equal(new URLSearchParams(control.split('?')[1]).get('contrast'),'c-d');assert.equal(structure.walkVisitKey(control),'control');
 assert.equal(structure.studioNext(control)?.path,'/flowers/phases/adaptive?gate=cost&cost_view=benefit');
 assert.equal(structure.studioNext('/flowers/phases/adaptive?gate=cost')?.path,'/conclusion');
});
test('changing a major frame resets its reading focus even when the canonical route is shared',()=>{
 const same=(structure as any).sameWalkScene;assert.equal(typeof same,'function');
 const fixed='/flowers/phases/fixed?contrast=b-a',harm=fixed+'&case_outcome=regression&case_seed=17&case_record=b-a%3A17%3A4',control='/flowers/phases/fixed?contrast=c-d&mode=control&scale=detail';
 assert.equal(same(fixed,harm),false);assert.equal(same(harm,control),false);assert.equal(same(control,fixed),false);
 assert.equal(same(harm,harm.replace('17%3A4','17%3A8')),true);assert.equal(same(fixed+'&seed=17',fixed+'&seed=43'),true);assert.equal(same(undefined,fixed),false);
 const source=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');assert.match(source,/if\(sameWalkScene\(from,logicalPath\)&&!returning\.current\)/);
});
test('Bridge returns to its exact adaptive depth frame rather than a stale global default',()=>{
 const target=(structure as any).bridgeReturnTarget;assert.equal(typeof target,'function');
 const exact='/flowers/phases/adaptive?gate=cost&cost_view=brackets&seed=29&method=nested';
 assert.deepEqual(target('/flowers/phases/adaptive',exact),{path:exact,restore:true});
 assert.deepEqual(target(exact,'/tomato/claim-test?turn=ct-1'),{path:exact,restore:false});
 assert.deepEqual(target(undefined,undefined),{path:'/flowers/phases/adaptive',restore:false});
 const source=readFileSync(new URL('../src/evidence/pages.tsx',import.meta.url),'utf8');assert.match(source,/bridgeReturnTarget\(props\.adaptiveReturnPath,props\.depthReturnPath\)/);assert.match(source,/props\.navigate\(returnTarget\.path,returnTarget\.restore\?\{restore:true\}:undefined\)/);
});
test('three acts explain the route without adding frame parameters to source selectors',()=>{
 const act=(structure as any).claimAct;assert.equal(typeof act,'function');assert.equal(act('/tomato/claim-test?case=E02').title,'Test a prediction');assert.equal(act('/flowers/phases/fixed?contrast=c-d').title,'Test the teaching');assert.equal(act('/conclusion').title,'State the claim');
 const page=html(<EvidenceTableShell path="/tomato/claim-test?case=E02" navigate={()=>{}}><h1>Test</h1></EvidenceTableShell>);assert.match(page,/The Claim Test/);assert.doesNotMatch(page,/studio-context-row/);assert.doesNotMatch(page,/frame=/);
});
test('four conclusion claims are source-backed and distinguish gain from mechanism and Tomato reliability',()=>{
 const fn=(pages as any).claimConclusionFindings;assert.equal(typeof fn,'function');const v=study(),r=review(),before=JSON.stringify({v,r}),findings=fn(v,r);assert.equal(findings.length,4);assert.deepEqual(findings.map((f:any)=>f.key),['fixed','control','adaptive','tomato']);
 assert.match(findings[0].body,/4\.3956/);assert.match(findings[1].body,/0\.1764/);assert.match(findings[1].body,/not equivalence/);assert.match(findings[2].title,/not meet/);assert.match(findings[3].body,/5\/10/);assert.match(findings[3].body,/4\/7/);assert.match(findings[3].body,/seven|7/);assert.equal(JSON.stringify({v,r}),before);
});
test('missing Tomato diagnostic stays unavailable rather than borrowing the historical 138-photo score',()=>{
 const fn=(pages as any).claimConclusionFindings;assert.equal(typeof fn,'function');const findings=fn(study(),null);assert.equal(findings.length,4);assert.match(findings[3].title,/unavailable/i);assert.doesNotMatch(findings[3].body,/133|121|5\/10/);
});
test('Finish presents four claims, a separate presentation summary and exact Resume',()=>{
 const page=html(<pages.StudioConclusion navigate={()=>{}} envelope={study()} tomatoReview={review()} visited={['observe','fixed','control']} resumePath="/tomato/claim-test?case=E02&comparison=crop&turn=ct-1"/>);
 assert.equal((page.match(/class="walk-finding-consequence"/g)||[]).length,4);assert.match(page,/Four bounded claims/);assert.match(page,/Presentation summary/);assert.match(page,/Resume work/);assert.match(page,/no new training/i);assert.match(page,/133\/138/,'historical detail is still accessible, not the new Tomato headline');
});
test('Finish leads with four evidence findings before its one Resume action',()=>{
 const page=html(<pages.StudioConclusion navigate={()=>{}} envelope={study()} tomatoReview={review()} onResume={()=>{}}/>);
 assert.ok(page.indexOf('Resume work')>page.indexOf('class="studio-findings'),'the findings lead, administrative actions follow');
 assert.equal((page.match(/>Resume work/g)||[]).length,1);
});
test('the closing spread uses three scoped teaching columns and an explicit full-width Tomato limitation',()=>{
 const page=html(<pages.StudioConclusion navigate={()=>{}} envelope={study()} tomatoReview={review()}/>),css=readFileSync(new URL('../src/claim-test/flow.css',import.meta.url),'utf8');
 assert.match(page,/walk-findings claim-findings/);for(const key of ['fixed','control','adaptive','tomato'])assert.ok(page.includes('data-claim-finding="'+key+'"'));
 assert.match(css,/\.claim-findings\{[^}]*grid-template-columns:repeat\(3,minmax\(0,1fr\)\)/);
 assert.match(css,/\.claim-findings>section\[data-claim-finding="tomato"\]\{[^}]*grid-column:1\/-1/);
 assert.match(css,/@media\(max-width:760px\)[\s\S]*\.claim-findings\{grid-template-columns:minmax\(0,1fr\)/);
});

for(const [name,visited,opened] of [
 ['public diagnostic visited',[structure.walkVisitKey('/tomato/public-check?case=eppo-3022')!],true],
 ['historical comparison only',[structure.walkVisitKey('/tomato/chapters/application-comparison/outcomes')!],false],
 ['no Tomato evidence visited',[],false],
] as const)test('Tomato conclusion visit metadata follows its public source path: '+name,()=>{
 const envelope=study(),tomato=review(),before=JSON.stringify(pages.claimConclusionFindings(envelope,tomato));
 const markup=html(<pages.StudioConclusion navigate={()=>{}} envelope={envelope} tomatoReview={tomato} visited={visited}/>);
 const section=markup.match(/<section[^>]*data-claim-finding="tomato"[\s\S]*?<\/section>/)?.[0];assert.ok(section);
 assert.equal(section.includes('not opened in this session'),!opened);
 assert.equal(JSON.stringify(pages.claimConclusionFindings(envelope,tomato)),before,'visit metadata cannot change scientific findings');
});
test('source-path visit status preserves the three Flowers findings independently',()=>{
 const envelope=study(),tomato=review();
 for(const visited of [[],['fixed'],['control'],['adaptive'],['fixed','control','adaptive','public-check']]){
  const markup=html(<pages.StudioConclusion navigate={()=>{}} envelope={envelope} tomatoReview={tomato} visited={visited}/>);
  for(const key of ['fixed','control','adaptive']){
   const section=markup.match(new RegExp('<section[^>]*data-claim-finding="'+key+'"[\\s\\S]*?<\\/section>'))?.[0];assert.ok(section);
   assert.equal(section.includes('not opened in this session'),!visited.includes(key),key+' is independent');
  }
 }
});
test('adaptive stage counts and observed rates have separate rows and narrow cards cannot force overflow',()=>{
 const css=readFileSync(new URL('../src/demo-experience/claim-teaching.css',import.meta.url),'utf8');
 assert.match(css,/\.claim-stage-rates>article\{display:grid;grid-template-columns:minmax\(0,1fr\);row-gap:5px/);
 for(const element of ['strong','small'])assert.match(css,new RegExp('\\.claim-stage-rates '+element+'\\{display:block;min-width:0'));
 assert.match(css,/\.claim-stage-rates\{display:grid;grid-template-columns:repeat\(auto-fit,minmax\(min\(100%,112px\),1fr\)\)/);
 assert.match(css,/@media\(max-width:639px\)\{[\s\S]*\.claim-stage-rates\{grid-template-columns:minmax\(0,1fr\)\}/);
 assert.equal((css.match(/\.claim-stage-rates>article\{/g)||[]).length,1,'repair the canonical rule, not a duplicate override');
});
