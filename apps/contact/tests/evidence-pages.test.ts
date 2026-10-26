import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {validateStudies,validateCatalog} from '../src/evidence/data';
import {detailFixture} from './tomato-fixture';
const root=new URL('../../../',import.meta.url),read=(p:string)=>readFileSync(new URL(p,root));
const source=(p:string)=>({path:p,bytes:read(p).length,sha256:createHash('sha256').update(read(p)).digest('hex')});
function studies(){return validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:source('docs/finishing/2026-10-20/evidence-register.json'),register:JSON.parse(read('docs/finishing/2026-10-20/evidence-register.json').toString()),supplements:{flowers_adaptive_bridge:{...JSON.parse(read('outputs/final_demo/20261021/bridge-projection.json').toString()),source:source('outputs/final_demo/20261021/bridge-projection.json')}}});}
async function pages(){assert.ok(existsSync(new URL('../src/evidence/pages.tsx',import.meta.url)),'Evidence instrument pages missing');return import('../src/evidence/pages');}
const props=(route:string,query='')=>({route,query:new URLSearchParams(query),navigate:(_:string)=>{},onReceipt:(_:unknown)=>{}});

test('Tomato Compare is a labelled whole-panel matrix with a separate source-bound text drawer',async()=>{
 const p=await pages(),{validateContactDetails}=await import('../src/evidence/tomato'),details=validateContactDetails(detailFixture());
 const html=renderToStaticMarkup(createElement(p.TomatoComparePage,{...props('/compare/tomato','outcome=compact-only&records=open&disease=leaf_mold'),envelope:studies(),details}));
 assert.match(html,/Where did the answers change/);assert.match(html,/aria-label="Qwen43 correctness by Compact correctness/);
 for(const n of [119,14,2,3])assert.match(html,new RegExp('data-outcome-count="'+n+'"'));
 assert.match(html,/5 of 14 records shown/);assert.equal((html.match(/data-tomato-record=/g)??[]).length,5);
 assert.match(html,/Photographs are not included/);assert.match(html,/12 additional correct/);assert.match(html,/\+8\.70 pp/);
 assert.match(html,/Qwen43 correct/);assert.match(html,/Compact wrong/);assert.doesNotMatch(html,/<img|<rect /);
 assert.match(html,/format=json&amp;study=tomato_case/);
});
test('Tomato Evidence keeps four runs and support together, with distinct disease/source/error lenses',async()=>{
 const p=await pages(),{validateContactDetails}=await import('../src/evidence/tomato'),details=validateContactDetails(detailFixture());
 const render=(q:string)=>renderToStaticMarkup(createElement(p.TomatoPage,{...props('/evidence/tomato',q),envelope:studies(),details}));
 const main=render('lens=runs');assert.match(main,/What does the panel establish/);assert.match(main,/Qwen continuation 17/);assert.match(main,/Qwen continuation 29/);assert.match(main,/Qwen continuation 43/);assert.match(main,/Retained Compact/);assert.match(main,/No matching predictions/);assert.match(main,/PlantVillage 119/);assert.match(main,/PlantSeg 19/);assert.match(main,/Five Compact errors/);assert.doesNotMatch(main,/ev-outcome-matrix/);
 assert.match(main,/role="group" aria-label="Tomato evidence lens"/);assert.doesNotMatch(main,/role="tablist"|role="tab"/);
 assert.match(main,/aria-pressed="true"/);assert.doesNotMatch(main,/of138|same138|retained;43|labels,not|panel,different/);
 const disease=render('lens=disease');assert.match(disease,/Within-disease recall/);assert.match(disease,/10 \/ 14/);assert.match(disease,/Qwen17/);
 const source=render('lens=source');assert.match(source,/Within-source accuracy/);assert.match(source,/107 \/ 119/);assert.match(source,/15 \/ 19/);
 const errors=render('lens=errors');assert.match(errors,/Rows: reference/);assert.match(errors,/Columns: Compact prediction/);assert.equal((errors.match(/data-confusion-cell=/g)??[]).length,9);
});

test('Tomato matrix preserves four counts and missing DINO never becomes a zero score',async()=>{
 const p=await pages();
 const tally=renderToStaticMarkup(createElement(p.TomatoComparePage,{...props('/compare/tomato'),envelope:studies(),details:null}));
 assert.equal((tally.match(/data-outcome-count=/g)??[]).length,4);assert.match(tally,/12 additional correct/);
 const models=renderToStaticMarkup(createElement(p.TomatoPage,{...props('/evidence/tomato','view=models'),envelope:studies(),details:null}));
 assert.match(models,/Retained Compact/);assert.match(models,/Qwen continuation 17/);assert.match(models,/Qwen continuation 29/);assert.match(models,/Qwen continuation 43/);
 assert.match(models,/0 available \/ 138 missing/);assert.match(models,/No matching predictions/);assert.doesNotMatch(models,/0%<\/td>/);
});
test('remaining hierarchy keeps primary gains/hurdles and moves audit depth behind explicit inspection',async()=>{
 const p=await pages(),v=studies(),before=JSON.stringify(v);
 const tomato=renderToStaticMarkup(createElement(p.TomatoComparePage,{...props('/compare/tomato'),envelope:v,details:null}));
 assert.match(tomato,/ev-tomato-compare/);assert.match(tomato,/<details/);assert.match(tomato,/14 corrections/);assert.match(tomato,/No architecture-causality/);
 const adaptive=renderToStaticMarkup(createElement(p.AdaptivePage,{...props('/evidence/adaptive'),envelope:v}));
 assert.match(adaptive,/ev-adaptive-hierarchy/);assert.equal((adaptive.match(/role="tab"/g)??[]).length,4);assert.equal((adaptive.match(/role="tabpanel"/g)??[]).length,1);assert.match(adaptive,/<details class="ev-adaptive-endpoints"/);
 const bridge=renderToStaticMarkup(createElement(p.BridgePage,{...props('/evidence/bridge'),envelope:v}));
 assert.match(bridge,/ev-bridge-hierarchy/);assert.match(bridge,/Selected supplementary comparison/);assert.match(bridge,/<details class="ev-bridge-provenance"/);assert.match(bridge,/not a repair|does not overturn/);
 assert.equal(JSON.stringify(v),before);
});
test('Evidence Index uses source-preserving URL task filters and stable question identities',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.EvidenceIndex,{...props('/evidence','task=tomato'),envelope:studies()}));
 assert.match(html,/ev-index-hierarchy/);assert.equal((html.match(/data-question-id=/g)??[]).length,1);assert.match(html,/data-question-id="tomato"/);assert.match(html,/Which answers changed/);assert.doesNotMatch(html,/<h2>What should the teacher teach/);
});
test('Evidence home defaults to Tomato without relabelling explicit Flowers or all-research scope',async()=>{
 const p=await pages(),v=studies();
 const render=(q:string)=>renderToStaticMarkup(createElement(p.EvidenceIndex,{...props('/evidence',q),envelope:v}));
 assert.equal((render('').match(/data-question-id=/g)??[]).length,1);assert.match(render(''),/data-question-id="tomato"/);
 assert.equal((render('task=flowers').match(/data-question-id=/g)??[]).length,3);assert.doesNotMatch(render('task=flowers'),/data-question-id="tomato"/);
 assert.equal((render('task=all').match(/data-question-id=/g)??[]).length,4);
});
test('recipe explanation state is labelled separately from the selected statistical contrast',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/evidence/fixed','contrast=c-d'),envelope:studies(),details:null}));
 assert.match(html,/Explain saved recipe B; does not select a contrast or model/);assert.match(html,/Pairing mechanism unresolved/);
});
test('measured fixed/adaptive correction preserves consequences while moving secondary detail out of primary rows',async()=>{
 const p=await pages(),envelope=studies();
 const fixed=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/flowers/phases/fixed'),envelope,details:null}));
 const aside=/<aside class="ev-teaching-interpretation">([\s\S]*?)<\/aside>/.exec(fixed)![1];
 assert.doesNotMatch(aside,/ev-teaching-audit|ev-teaching-full-source/);assert.match(fixed,/class="ev-teaching-technical"/);
 assert.match(fixed,/>0 pp<\/span>/);
 for(const role of ['low','zero','middle','high'])assert.match(fixed,new RegExp('data-axis-role="'+role+'"'));
 assert.match(fixed,/data-paired-outcome="corrections"/);assert.match(fixed,/data-paired-outcome="regressions"/);assert.match(fixed,/417/);
 const adaptive=renderToStaticMarkup(createElement(p.AdaptivePage,{...props('/flowers/phases/adaptive'),envelope}));
 assert.match(adaptive,/How should teaching be allocated/);assert.match(adaptive,/ev-measurement-anchor/);assert.match(adaptive,/1.*distinct qualifying anchor/);assert.match(adaptive,/<details class="ev-measurement-rules"/);assert.match(adaptive,/both 10ε and 5%/);
 const footer=/<div class="ev-adaptive-footer">([\s\S]*?)<details class="ev-adaptive-provenance"/.exec(adaptive)?.[1]??'';
 assert.match(footer,/ev-adaptive-bridge-link/);assert.match(footer,/Separate; gates unchanged/);
});

test('Teaching control mode is a real simultaneous C-B/C-D instrument with matched V',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/evidence/fixed','mode=control&contrast=c-d&scale=detail'),envelope:studies(),details:null}));
 assert.match(html,/Hold it against the control/);assert.match(html,/V stays matched/);assert.match(html,/R is disrupted/);
 assert.match(html,/C − B/);assert.match(html,/C − D/);assert.match(html,/Pairing mechanism unresolved/);assert.match(html,/98.75%/);assert.match(html,/6149|6,149/);
 assert.match(html,/format=json&amp;study=flowers_fixed/);
});
test('control mode has a dominant C/D optical stage and attached unresolved receipt, with charts below',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/evidence/fixed','mode=control&contrast=c-d&scale=detail'),envelope:studies(),details:null}));
 assert.match(html,/class="ev-control-stage"/);assert.match(html,/class="ev-control-receipt"/);
 assert.match(html,/<h2>Pairing mechanism unresolved\.?<\/h2>/);
 assert.equal((html.match(/data-control-arm=/g)??[]).length,2);
 assert.equal((html.match(/data-control-term="V" data-pairing="matched"/g)??[]).length,2);
 assert.equal((html.match(/data-control-term="R" data-pairing="disrupted"/g)??[]).length,1);
 assert.ok(html.indexOf('ev-control-comparisons')>html.indexOf('ev-control-receipt'));
 assert.match(html,/Real selected interval/);assert.match(html,/Schematic.*not.*activations/i);
 assert.match(html,/common overview/);assert.match(html,/Additional detail ruler/);
 assert.doesNotMatch(html,/class="ev-control-layout"/);
});
test('entering control from the effects default cannot leave B-A in the evidence margin',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/evidence/fixed','mode=control&contrast=b-a'),envelope:studies(),details:null}));
 assert.match(html,/<h3>C − D \/ macro recall<\/h3>/);assert.doesNotMatch(html,/<h[23]>B − A \/ macro recall<\/h[23]>/);
});
test('control sensitivity keeps its own interval and no canonical paired decision count',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/evidence/fixed','mode=control&population=candidate&contrast=c-b&scale=detail'),envelope:studies(),details:null}));
 assert.match(html,/<h3>C − B \/ macro recall<\/h3>/);assert.match(html,/6111|6,111/);assert.match(html,/Descriptive 95%/);
 assert.doesNotMatch(html,/Primary 98.75%|18,447/);assert.match(html,/Paired count summary not supplied/);
 assert.match(html,/Complete fixed study/);assert.match(html,/All twelve seed \/ arm scores/);
});
test('sensitivity context cannot retain canonical paired-count or interval labels',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/evidence/fixed','population=candidate&contrast=c-b'),envelope:studies(),details:null}));
 assert.match(html,/6,111|6111/);assert.match(html,/95%/);assert.doesNotMatch(html,/Primary 98.75%|18,447/);assert.match(html,/Paired count.*not supplied/i);
});
test('Teaching pilot groups four raw-position effects and both linked consequence bars in its primary surface',async()=>{
 const p=await pages(),v=studies(),before=JSON.stringify(v);const html=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/evidence/fixed'),envelope:v,details:null}));
 assert.match(html,/ev-teaching-pilot/);assert.match(html,/View options/);assert.match(html,/Hold against control/);
 assert.equal((html.match(/data-paired-outcome=/g)??[]).length,2);assert.match(html,/1182|1,182/);assert.match(html,/417/);assert.match(html,/18,447/);
 assert.match(html,/\+4\.40 pp/);assert.match(html,/4\.395594499743916/);
 const circle=Number(html.match(/<circle cx="([^"]+)"/)![1]);assert.ok(Math.abs(circle-(44+(4.395594499743916+1)/7*520))<1e-10);
 assert.match(html,/format=json&amp;study=flowers_fixed/);assert.equal(JSON.stringify(v),before);
});
test('teaching copy distinguishes twenty-epoch budget from validation-selected checkpoint epochs',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/evidence/fixed','mode=control'),envelope:studies(),details:null}));
 assert.match(html,/20-epoch training budget; validation-selected checkpoints/);assert.doesNotMatch(html,/Fixed 20-epoch endpoints/);
});
test('Scores scope labels the selected individual checkpoint without relabelling paired effects',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/evidence/fixed','mode=scores&seed=17'),envelope:studies(),details:null}));
 const scope=html.match(/<p class="ev-teaching-scope">([\s\S]*?)<\/p>/)![1];
 assert.match(scope,/seed 17 checkpoint/);assert.doesNotMatch(scope,/three-seed means/);assert.match(html,/Three-seed paired effect/);
});
test('Atlas pilot uses compact authored index rows while retaining exact source title in selected detail',async()=>{
 const p=await pages(),catalog=validateCatalog({...JSON.parse(read('catalog/research-studies.json').toString()),status:'complete',evidence_kind:'retained',source:source('catalog/research-studies.json')});
 const html=renderToStaticMarkup(createElement(p.AtlasPage,{...props('/atlas'),catalog}));
 assert.match(html,/ev-atlas-pilot/);assert.match(html,/>Ordinary distillation</);assert.doesNotMatch(html,/ev-atlas-invitation/);assert.equal((html.match(/data-stage-id=/g)??[]).length,38);
 const detail=renderToStaticMarkup(createElement(p.AtlasPage,{...props('/atlas/flowers_kd'),catalog}));
 assert.match(detail,/Ordinary DINO knowledge distillation/);assert.match(detail,/Material limitation/);assert.match(detail,/Complete catalog/);
});
test('adaptive drawers show differing actual instruments and all nine bracket rows',async()=>{
 const p=await pages();const v=studies();
 const measurement=renderToStaticMarkup(createElement(p.AdaptivePage,{...props('/evidence/adaptive','gate=measurement'),envelope:v}));
 assert.match(measurement,/20%/);assert.match(measurement,/1\s*\/\s*756/);assert.match(measurement,/Not met/);
 const selection=renderToStaticMarkup(createElement(p.AdaptivePage,{...props('/evidence/adaptive','gate=selection'),envelope:v}));
 assert.match(selection,/regret/);assert.match(selection,/Individually met/);assert.match(selection,/Overall selection.*not met/i);
 const costs=renderToStaticMarkup(createElement(p.AdaptivePage,{...props('/evidence/adaptive','gate=cost&cost_view=brackets'),envelope:v}));
 assert.equal((costs.match(/data-bracket=/g)??[]).length,9);assert.match(costs,/12604/);assert.match(costs,/12802/);assert.match(costs,/relative to budget/);
});
test('measurement copy states the repeated quartet and leave-one-out qualification rule exactly',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.AdaptivePage,{...props('/evidence/adaptive','gate=measurement'),envelope:studies()}));
 assert.match(html,/smaller absolute repeated quartet contrast/i);
 assert.match(html,/both 10ε and 5% of the larger repeat menu-utility range/);
 assert.match(html,/same nonzero sign/);
 assert.match(html,/more than half of qualifying episodes under leave-one-out analysis/);
 assert.doesNotMatch(html,/Utility spread|half of the gain/);
 assert.match(html,/1\s*\/\s*756/);assert.match(html,/0\s*\/\s*1020/);assert.match(html,/Not met/);
});
test('cost contrasts retain method-minus-Random direction, and page roots support shell focus',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.AdaptivePage,{...props('/evidence/adaptive','gate=cost'),envelope:studies()}));
 assert.match(html,/Method minus budget-matched Random/);assert.match(html,/A − R/);assert.match(html,/C − R/);assert.match(html,/N − R/);
 assert.doesNotMatch(html,/random minus continued|N − additive|<main/);assert.match(html,/<h1 tabindex="-1"/);
});
test('adaptive requirements have an accessible tab panel and a separate +0.5pp rule',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.AdaptivePage,{...props('/evidence/adaptive','gate=recognition'),envelope:studies()}));
 assert.match(html,/role="tablist"/);assert.equal((html.match(/role="tab"/g)??[]).length,4);assert.match(html,/role="tabpanel"/);
 assert.match(html,/data-requirement="0.5"/);assert.match(html,/10,000.*within-class/i);
});
test('Bridge NLL is separate exploratory log loss, not a primary accuracy chart',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.BridgePage,{...props('/evidence/bridge','view=exploratory&contrast=rel-vm&metric=nll'),envelope:studies()}));
 assert.match(html,/Log loss/);assert.match(html,/NLL/);assert.match(html,/Exploratory 95%/);assert.doesNotMatch(html,/Primary 97.5%/);assert.match(html,/calibrat/i);
 assert.match(html,/Full adaptive study \+ bridge/);
});
test('Bridge primary hierarchy has one comparison heading and preserves both source contrasts',async()=>{
 const p=await pages();const html=renderToStaticMarkup(createElement(p.BridgePage,{...props('/evidence/bridge'),envelope:studies()}));
 assert.match(html,/ev-bridge-primary/);assert.match(html,/Two primary contrasts · 97.5% intervals/);
 assert.doesNotMatch(html,/The two declared primary contrasts\./);assert.match(html,/N − VM/);assert.match(html,/N − REL/);
 assert.match(html,/not a repair/);assert.match(html,/1,020 exposed validation/);
});
test('Bridge summaries use compact precision while exact source values remain available',async()=>{
 const p=await pages(),v=studies(),before=JSON.stringify(v);
 const {bridgeModel,bridgeSelectors}=await import('../src/evidence/data');
 const {formatEffect,formatEffectInterval}=await import('../src/evidence/presentation');
 for(const query of ['', 'view=exploratory&contrast=rel-vm', 'view=exploratory&contrast=rel-vm&metric=nll']){
  const input=props('/evidence/bridge',query),m=bridgeModel(v,bridgeSelectors(input.query));
  assert.ok(m);
  const html=renderToStaticMarkup(createElement(p.BridgePage,{...input,envelope:v}));
  const summaries=[...html.matchAll(/<div class="ev-effect-numbers">(.*?)<\/div>/g)].map(x=>x[1]);
  assert.equal(summaries.length,m.rows.length);
  m.rows.forEach((r,i)=>{
   assert.ok(summaries[i].includes('>'+formatEffect(r.point)+' '+r.unit+'</strong>'));
   assert.ok(summaries[i].includes('>'+formatEffectInterval(r.low,r.high)+'</span>'));
   assert.ok(html.includes('<td>'+String(r.point)+'</td>'));
   assert.ok(html.includes('<small>'+r.role+'</small>'));
  });
  assert.match(html,/Exact difference and interval table/);
  if(query.includes('metric=nll'))assert.match(html,/ev-bridge-point">-0\.01 NLL/);
 }
 const {EffectPlot}=await import('../src/evidence/components');
 const tiny={id:'tiny-nll',label:'Tiny NLL',point:-1e-9,low:-2e-9,high:1e-9,unit:'NLL' as const,role:'Exploratory 95%',confidence:.95};
 const chartProps={rows:[tiny],domain:[-3e-9,3e-9] as [number,number],unit:'NLL'};
 const compact=renderToStaticMarkup(createElement(EffectPlot,{...chartProps,presentation:'compact'}));
 const exact=renderToStaticMarkup(createElement(EffectPlot,chartProps));
 assert.match(compact,/>-1\.00e-9 NLL<\/strong>/);
 assert.match(compact,/>\[-2\.00e-9, \+1\.00e-9\]<\/span>/);
 assert.match(compact,/<small>Exploratory 95%<\/small>/);
 assert.deepEqual(compact.match(/<svg viewBox="0 0 610 50".*?<\/svg>/g),exact.match(/<svg viewBox="0 0 610 50".*?<\/svg>/g));
 assert.equal(JSON.stringify(v),before);
});
test('a malformed optional bridge shows its own unavailable boundary, not a render exception',async()=>{
 const p=await pages(),v=studies();(v.supplements!.flowers_adaptive_bridge as Record<string,unknown>).schema='bad';
 const html=renderToStaticMarkup(createElement(p.BridgePage,{...props('/evidence/bridge'),envelope:v}));
 assert.match(html,/not supplied|unavailable/i);assert.doesNotMatch(html,/0 pp|Primary 97.5%/);
});
test('Atlas renders the full index and a directly selected expanded source record',async()=>{
 const p=await pages(),catalog=validateCatalog({...JSON.parse(read('catalog/research-studies.json').toString()),status:'complete',evidence_kind:'retained',source:source('catalog/research-studies.json')});
 const html=renderToStaticMarkup(createElement(p.AtlasPage,{...props('/atlas/flowers_final_test','q=impossible-filter'),catalog}));
 assert.match(html,/Opened directly/);assert.match(html,/Frozen|official test/i);assert.match(html,/Sources/);assert.match(html,/Not.*independent|not.*independent/i);assert.match(html,/Complete catalog/);
 const all=renderToStaticMarkup(createElement(p.AtlasPage,{...props('/atlas'),catalog}));assert.equal((all.match(/data-stage-id=/g)??[]).length,38);
 assert.match(all,/Keep the whole record/);
});
test('canonical study archives keep fixed scope and selected-query detail uses reviewed related links',async()=>{
 const p=await pages(),path='catalog/research-studies.json',catalog=validateCatalog({...JSON.parse(read(path).toString()),status:'complete',evidence_kind:'retained',source:source(path)});
 const render=(route:string,q='')=>renderToStaticMarkup(createElement(p.AtlasPage,{...props(route,q),catalog}));
 assert.equal((render('/tomato/archive','task=flowers').match(/data-stage-id=/g)??[]).length,18);
 assert.equal((render('/flowers/archive').match(/data-stage-id=/g)??[]).length,15);
 assert.match(render('/tomato/archive'),/Tomato · 18 retained source records/);
 assert.match(render('/flowers/archive'),/Flowers · 15 retained source records/);
 assert.match(render('/tomato/archive','q=no-such-record'),/0 \/ 18 records/);
 assert.match(render('/flowers/archive','q=no-such-record'),/0 \/ 15 records/);
 assert.match(render('/tomato/archive'),/Complete catalog · all 38 records/);
 assert.equal((render('/research','task=historical').match(/data-stage-id=/g)??[]).length,5);
 const detail=render('/research','selected=flowers_vmrel');assert.match(detail,/Reuses adaptive endpoints/);assert.match(detail,/Open stage/);assert.match(detail,/Complete catalog/);
 const historical=render('/research','selected=archive_mixed_organ');assert.doesNotMatch(historical,/Tomato origin case|Controlled teaching/);assert.match(historical,/Historical archive/);
});
test('canonical instruments retain exact next-question population and teacher boundaries',async()=>{
 const p=await pages(),v=studies();
 const fixed=renderToStaticMarkup(createElement(p.TeachingPage,{...props('/flowers/phases/fixed'),envelope:v,details:null}));assert.match(fixed,/Fixed teaching asks what supervision helps/);assert.match(fixed,/exposed validation population and a different training budget/);assert.match(fixed,/href="#\/flowers\/phases\/adaptive"/);
 const adaptive=renderToStaticMarkup(createElement(p.AdaptivePage,{...props('/flowers/phases/adaptive'),envelope:v}));assert.match(adaptive,/Inspect the separate teaching supplement/);assert.match(adaptive,/Reused endpoints and new fits/);assert.match(adaptive,/Original gates remain unchanged/);
 const tomato=renderToStaticMarkup(createElement(p.TomatoPage,{...props('/tomato/chapters/application-comparison'),envelope:v,details:null}));assert.match(tomato,/Next question: how can a compact specialist be improved/);assert.match(tomato,/vision-only DINOv2/);assert.match(tomato,/href="#\/flowers"/);
});
