import test from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {TeachingScene,AdaptiveScene} from '../src/demo-experience/ResearchScenes';
import {EffectPlot} from '../src/evidence/components';
import {fixedModel,fixedSelectors,validateStudies} from '../src/evidence/data';

const path='docs/finishing/2026-10-20/evidence-register.json',raw=readFileSync(new URL('../../../'+path,import.meta.url));
const envelope=validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:{path,bytes:raw.length,sha256:createHash('sha256').update(raw).digest('hex')},register:JSON.parse(raw.toString())});
const props=(query='')=>({route:'/flowers/phases/fixed',query:new URLSearchParams(query),navigate:()=>{},onReceipt:()=>{},presentation:true,envelope});
const render=(query='')=>renderToStaticMarkup(createElement(TeachingScene,props(query)));

test('Every selected teaching contrast owns its first-fold question, interpretation and explicitly named next action',()=>{
 for(const [id,question,reading,next] of [
  ['b-a','Same student. Different teaching.','View teaching helped.','Continue to conclusion'],
  ['c-a','What did the combined recipe change?','The combined recipe helped.','Inspect the relative increment'],
  ['c-b','What did relative transfer add?','A small relative increment.','Inspect pairing control'],
  ['c-d','Did the intended relative pairing matter?','Pairing remains unresolved.','Inspect pairing control'],
 ]){
  const html=render('contrast='+id),heading=html.match(/<h1[^>]*>(.*?)<\/h1>/)?.[1];assert.equal(heading,question);
  const interpretation=html.match(/<div[^>]*data-teaching-interpretation[^>]*>[\s\S]*?<\/div>/)?.[0];assert.ok(interpretation);assert.ok(interpretation.includes(reading));
  const primary=html.match(/<button class="primary"[^>]*>[\s\S]*?<\/button>/)?.[0];assert.ok(primary?.includes(next));
  if(id==='b-a')assert.match(html,/Same architecture · 1 overview \+ 9 detail views · different trained checkpoints/);
  else assert.match(html,/Same student architecture and inference path; different trained checkpoints/);
  assert.doesNotMatch(html,/Same deployed student/);
  if(id==='b-a')for(const arm of ['A','B'])assert.match(html,new RegExp('data-teaching-operand="'+arm+'"'));
  else for(const arm of ['A','B','C','D']){const name=html.match(new RegExp('<article[^>]*data-claim-recipe="'+arm+'"[^>]*>(.*?)<\/article>'))?.[1];assert.ok(name);assert.ok(name.indexOf('<h3>')<name.indexOf('<span'),'Human names precede recipe letters');}
 }
});

test('Plot selection always selects the contrast; only the separately named control action opens the magnifier',()=>{
 const source=readFileSync(new URL('../src/demo-experience/TeachingAchievement.tsx',import.meta.url),'utf8');
 assert.match(source,/onSelect=\{onSelect\}/);assert.doesNotMatch(source,/id==='c-d'\?onInspectControl/);
 const html=render('contrast=c-d');assert.match(html,/data-teaching-control/);assert.match(html,/Inspect pairing control/);
 assert.doesNotMatch(html,/<h1[^>]*>Did matched views improve/);
});

test('Static plots expose text, not inert buttons, while selectable plots keep their real controls and unchanged geometry',()=>{
 const rows=fixedModel(envelope,fixedSelectors(new URLSearchParams())).rows;
 const staticPlot=renderToStaticMarkup(createElement(EffectPlot,{rows,domain:[-1,6],selected:'c-d',presentation:'teaching'}));
 assert.doesNotMatch(staticPlot,/<button/);assert.equal((staticPlot.match(/class="ev-effect-label"/g)||[]).length,4);
 const interactive=renderToStaticMarkup(createElement(EffectPlot,{rows,domain:[-1,6],selected:'c-d',onSelect:()=>{},presentation:'teaching'}));
 assert.equal((interactive.match(/<button/g)||[]).length,4);assert.match(interactive,/aria-pressed="true"/);
 const svgs=(text:string)=>[...text.matchAll(/<svg[\s\S]*?<\/svg>/g)].map(m=>m[0].replaceAll(/_R_[^" ]*/g,'stable'));
 assert.deepEqual(svgs(staticPlot),svgs(interactive));
});

test('The selected record leads the harm fold; the unchanged paired-count plot is optional native depth, not clipped or discarded',()=>{
 const html=render('contrast=b-a&case_outcome=regression&case_seed=17&case_record=b-a%3A17%3A4');
 const counts=html.match(/<details[^>]*class="claim-gain-harm"[^>]*>[\s\S]*?<\/details>/)?.[0];assert.ok(counts);
 assert.doesNotMatch(counts.split('>')[0],/\bopen/);assert.match(counts,/Shared display scale: 0–1,200/);assert.match(counts,/18,447/);assert.match(counts,/1,182/);assert.match(counts,/417/);
 assert.match(html,/<h1[^>]*>Same student\. Different teaching\./);assert.match(html,/data-comparison-contract="flowers-teaching"/);
});

test('A B-A correction slice asks about corrections rather than presenting it as a selected loss',()=>{
 const html=render('contrast=b-a&case_outcome=correction&case_seed=17');
 assert.match(html,/<h1[^>]*>Same student\. Different teaching\./);assert.doesNotMatch(html,/<h1[^>]*>An overall gain can contain a loss/);assert.match(html,/data-comparison-contract="flowers-teaching"/);
});

test('Adaptive requirements form a compact parallel rail beside their selected evidence, with no progress-sequence metaphor',()=>{
 for(const gate of ['measurement','selection','recognition','cost']){
  const html=renderToStaticMarkup(createElement(AdaptiveScene,{...props('gate='+gate),route:'/flowers/phases/adaptive'}));
  const rail=html.match(/<div[^>]*data-adaptive-rail[^>]*>[\s\S]*?<\/div>/)?.[0];assert.ok(rail);
  assert.equal((rail.match(/data-adaptive-gate=/g)||[]).length,4);assert.equal((rail.match(/Not met/g)||[]).length,4);
  assert.doesNotMatch(rail,/Stage 0|qualifying|N−R|utility|Saved mean gain/,'The selector is not four expanded observations');
  assert.match(html,/data-adaptive-reading="/);for(const label of ['Required','Observed','Consequence'])assert.ok(html.includes('<dt>'+label+'</dt>'));
  assert.match(html,/Overall benefit criteria not met/);assert.match(html,/1,020 exposed validation/);
  if(gate==='measurement'){for(const count of ['756','1,020','152','204'])assert.ok(html.includes(count));assert.match(html,/1 \/ 30/);}
  if(gate==='selection'){assert.match(html,/Additive subcontrast: Passed/);assert.match(html,/Cubic-additive subcontrast: Not met/);assert.match(html,/Utility \/ regret, not accuracy/);}
 }
 const source=readFileSync(new URL('../src/demo-experience/ResearchScenes.tsx',import.meta.url),'utf8');assert.match(source,/'emphasis'\)/);
 const css=readFileSync(new URL('../src/demo-experience/claim-teaching.css',import.meta.url),'utf8');
 assert.match(css,/\.claim-adaptive \.et-adaptive-layout\s*\{[^}]*grid-template-columns:minmax\(180px,\.28fr\) minmax\(0,1fr\)/);
 assert.match(css,/max-width:700px/);assert.doesNotMatch(css,/\.claim-adaptive \.et-gate-row[^}]*min-height:168px/);
 const laptop=css.match(/@media\(max-width:1050px\)\{[\s\S]*?\n\}/)?.[0]||'';
 assert.doesNotMatch(laptop,/pinned-criterion-reading/,'Do not stack Required/Observed/Consequence below the rail at the named 1024px target');
});
