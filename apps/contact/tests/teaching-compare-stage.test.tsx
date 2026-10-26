import test from 'node:test';
import assert from 'node:assert/strict';
import {Children,createElement,isValidElement,type ReactNode} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {fixedModel,fixedSelectors,validateStudies} from '../src/evidence/data';
import {TeachingScene} from '../src/demo-experience/ResearchScenes';

const api=await import('../src/demo-experience/TeachingCompareStage');
const path='docs/finishing/2026-10-20/evidence-register.json',bytes=readFileSync(new URL('../../../'+path,import.meta.url));
const source={path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')};
const envelope=validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source,register:JSON.parse(bytes.toString())});
const model=fixedModel(envelope,fixedSelectors(new URLSearchParams()));
const casePaths={correction:'/flowers/phases/fixed?contrast=b-a&case_outcome=correction&case_seed=17&case_record=b-a%3A17%3A74',regression:'/flowers/phases/fixed?contrast=b-a&case_outcome=regression&case_seed=17&case_record=b-a%3A17%3A4'};
const props=()=>({study:model.study,sourceBinding:source.sha256,selectedSeed:'mean' as const,casePaths,onSelectSeed(_seed:string){},onInspectCase(_outcome:'correction'|'regression'){}});
const page=(patch:Record<string,unknown>={})=>renderToStaticMarkup(createElement(api.TeachingCompareStage,{...props(),...patch}));
const scene=(query='',extra:Record<string,unknown>={})=>renderToStaticMarkup(createElement(TeachingScene,{route:'/flowers/phases/fixed',query:new URLSearchParams(query),navigate(){},onReceipt(){},presentation:true,envelope,...extra}));
function elements(tree:ReactNode){const found:any[]=[];const walk=(node:ReactNode)=>Children.forEach(node,child=>{if(isValidElement<{children?:ReactNode}>(child)){found.push(child);walk(child.props.children);}});walk(tree);return found;}
const view=(patch:Record<string,unknown>={})=>api.TeachingCompareStageView({...props(),previewSeed:null,onPreview(){},...patch});

test('the forest comparison leads with source-derived A/B means and training-only change',()=>{
 const before=JSON.stringify(envelope),html=page();
 assert.match(html,/data-comparison-contract="flowers-teaching"/);assert.match(html,/Saved official-test comparison/);
 assert.match(html,/Ordinary distillation/);assert.match(html,/View-matched distillation/);
 const canonical=model.study.populations.canonical;
 for(const arm of ['A','B'] as const){const value=canonical.arms[arm].macro_recall.mean*100;
  assert.ok(html.includes('data-teaching-operand="'+arm+'"'));assert.ok(html.includes('data-endpoint-value="'+value+'"'));
  assert.ok(html.includes(value.toFixed(2)+'%'));assert.ok(html.includes(value.toFixed(4)+'%'));
 }
 for(const text of ['86.82%','91.21%','Training changes','DINOv2 teacher','training only','Student only at inference','1 overview + 9 detail views','different trained checkpoints'])assert.ok(html.includes(text),text);
 assert.match(html,/6,149 official-test photographs/);assert.match(html,/102 classes/);assert.match(html,/3 fitted seeds/);
 assert.doesNotMatch(html,/live inference|<img|runtime capture|count-up/i);assert.equal(JSON.stringify(envelope),before);
});

test('all three paired endpoint rows, connectors and exact table share source binding on a fixed 84–94% ruler',()=>{
 const rows=api.teachingPairedRows(model.study,source.sha256),html=page();assert.equal(rows.length,3);
 assert.match(html,/84–94%/);assert.equal((html.match(/data-teaching-seed-pair=/g)||[]).length,3);
 assert.equal((html.match(/data-teaching-seed-row=/g)||[]).length,3);
 for(const row of rows){
  const a=model.study.populations.canonical.arms.A.seeds.find(seed=>seed.seed===row.seed)!,b=model.study.populations.canonical.arms.B.seeds.find(seed=>seed.seed===row.seed)!;
  assert.equal(row.ordinary,a.macro_recall*100);assert.equal(row.matched,b.macro_recall*100);
  assert.equal(row.difference,row.matched!-row.ordinary!);assert.ok(row.binding.includes(source.sha256));
  const occurrences=html.split('data-teaching-pair-binding="'+row.binding+'"').length-1;assert.equal(occurrences,2);
  assert.ok(html.includes('data-ordinary-value="'+row.ordinary+'"'));assert.ok(html.includes('data-matched-value="'+row.matched+'"'));
 }
 assert.match(html,/not a training trajectory/);assert.match(html,/Macro recall \(%\)/);
});

test('the effect is the frozen paired interval, separate from endpoint means and seed-photo counts',()=>{
 const html=page(),effect=model.rows.find(row=>row.id==='b-a')!;
 for(const value of [effect.point,effect.low,effect.high])assert.ok(html.includes(String(value)),String(value));
 assert.match(html,/98\.75%.*basic/);assert.match(html,/conditional on three fitted seeds/);
 assert.match(html,/1,182 corrections/);assert.match(html,/417 regressions/);assert.match(html,/18,447 paired seed–photograph records/);
 assert.match(html,/not unique photographs/);assert.match(html,/not the macro-recall denominator/);
 assert.match(html,/not intervals on the endpoint means/);
});

test('hover and focus preview a pair without committing; pointer/Enter/Space pin the existing seed selector',()=>{
 for(const action of ['click','Enter',' ']){
  let preview:string|null=null;const committed:string[]=[];
  const all=elements(view({onPreview(value:string|null){preview=value;},onSelectSeed(seed:string){committed.push(seed);}}));
  const pair=all.find(element=>element.props['data-teaching-seed-pair']===29);assert.ok(pair);
  pair.props.onPointerEnter();assert.equal(preview,'29');assert.deepEqual(committed,[]);
  pair.props.onPointerLeave();assert.equal(preview,null);pair.props.onFocus();assert.equal(preview,'29');assert.deepEqual(committed,[]);
  pair.props.onBlur();assert.equal(preview,null);
  let prevented=false;if(action==='click')pair.props.onClick();else pair.props.onKeyDown({key:action,preventDefault(){prevented=true;}});
  assert.deepEqual(committed,['29']);assert.equal(prevented,action!=='click');
  pair.props.onKeyDown({key:'Escape',preventDefault(){assert.fail('Unrelated keys remain native');}});assert.deepEqual(committed,['29']);
  const tableButton=all.find(element=>element.props['data-teaching-seed-button']==='17');assert.ok(tableButton);tableButton.props.onClick();assert.deepEqual(committed,['29','17']);
 }
 const previewPage=renderToStaticMarkup(view({previewSeed:'29',selectedSeed:'17'}));
 assert.match(previewPage,/Preview only · Seed 29/);assert.match(previewPage,/Pinned seed 17/);
 assert.match(previewPage,/data-teaching-seed-pair="17"[^>]*aria-pressed="true"/);
 assert.match(previewPage,/data-teaching-seed-row="17"[^>]*aria-selected="true"/);
});

test('pinning a seed or opening a case leaves both headline means, the interval and all three plotted pairs unchanged',()=>{
 const values=(html:string)=>[...html.matchAll(/data-(?:endpoint|ordinary|matched)-value="([^"]+)"/g)].map(match=>match[0]);
 const unchanged=values(page());for(const selectedSeed of ['17','29','43']){
  const html=page({selectedSeed,selectedCase:'b-a:17:4'});assert.deepEqual(values(html),unchanged);assert.equal((html.match(/data-teaching-seed-pair=/g)||[]).length,3);
 }
 const normal=page({selectedSeed:'17'}),restored=page({selectedSeed:'17',restoreFocus:true});assert.equal(restored,normal,'Return suppression changes decoration, not source values or state');
});

test('balanced exact examples expose two separate missing originals and preserve the aggregate selection',()=>{
 const html=page({selectedCase:'b-a:17:4'});assert.equal((html.match(/Exact photograph not attached/g)||[]).length,2);
 for(const id of ['b-a:17:74','b-a:17:4'])assert.ok(html.includes(id));
 assert.match(html,/numeric seed, then numeric image ID/);assert.match(html,/two different photographs/);assert.doesNotMatch(html,/<img|B17 capture|data:image/);
 const actions:string[]=[];const tree=elements(view({onInspectCase(outcome:string){actions.push(outcome);}}));
 for(const outcome of ['correction','regression']){let prevented=false;const link=tree.find(element=>element.props['data-teaching-example']===outcome);assert.ok(link);
  assert.equal(link.props.href,'#'+casePaths[outcome as keyof typeof casePaths]);link.props.onClick({preventDefault(){prevented=true;}});assert.equal(prevented,true);
 }
 assert.deepEqual(actions,['correction','regression']);
});

test('fixed-scene integration keeps the A/B aggregate visible through seed pinning and exact case inspection',()=>{
 for(const query of ['', 'seed=29','seed=17&case_outcome=correction&case_seed=17&case_record=b-a%3A17%3A74','seed=43&case_outcome=regression&case_seed=17&case_record=b-a%3A17%3A4']){
  const html=scene(query);assert.match(html,/Same student\. Different teaching\./);assert.match(html,/data-comparison-contract="flowers-teaching"/);
  assert.match(html,/86\.82%/);assert.match(html,/91\.21%/);assert.equal((html.match(/data-teaching-seed-pair=/g)||[]).length,3);
  assert.match(html,/data-teaching-next="conclusion"/);assert.match(html,/Inspect adaptive evidence/);
  assert.match(html,/format=json&amp;study=flowers_fixed/);assert.match(html,/data-receipt-id="study:flowers_fixed"/);
 }
 const baseline=scene();for(const id of ['b-a:17:74','b-a:17:4'])assert.ok(baseline.includes(encodeURIComponent(id)));
 const depth=baseline.match(/<details[^>]*data-teaching-comparison-depth[^>]*>/)?.[0];assert.ok(depth);assert.doesNotMatch(depth,/\bopen/);
 for(const query of ['contrast=c-b','contrast=c-d&mode=control','score=accuracy','population=exact','mode=scores'])assert.doesNotMatch(scene(query),/data-comparison-contract="flowers-teaching"/);
});

test('scene case links preserve the aggregate seed and exact case identities without changing population/metric/contrast',()=>{
 const query=new URLSearchParams('contrast=b-a&population=canonical&score=macro_recall&seed=29&mode=effects&scale=overview&class_id=76');
 const html=scene(query.toString());
 for(const outcome of ['correction','regression']){
  const href=html.match(new RegExp('<a[^>]*data-teaching-example="'+outcome+'"[^>]*href="([^"]+)"'))?.[1];assert.ok(href);
  const target=new URLSearchParams(href.replaceAll('&amp;','&').split('?')[1]);assert.equal(target.get('seed'),'29');assert.equal(target.get('case_seed'),'17');assert.equal(target.get('case_record'),outcome==='correction'?'b-a:17:74':'b-a:17:4');
  for(const key of ['contrast','population','score','class_id'])assert.equal(target.get(key),query.get(key));
 }
});

test('nonfinite or missing source endpoints are unavailable, never zero or cross-seed substitutions',()=>{
 const study=structuredClone(model.study);study.populations.canonical.arms.A.seeds=study.populations.canonical.arms.A.seeds.filter(row=>row.seed!==17);
 study.populations.canonical.arms.B.seeds.find(row=>row.seed===29)!.macro_recall=NaN;
 const rows=api.teachingPairedRows(study,source.sha256);assert.equal(rows[0].ordinary,null);assert.equal(rows[1].matched,null);
 const html=page({study});assert.match(html,/Unavailable/);assert.doesNotMatch(html,/NaN|Infinity|null%/);
});

test('stage styles are forest/teal/lilac scoped, readable, responsive and motion-safe without assets or CSS imports',()=>{
 const css=readFileSync(new URL('../src/demo-experience/TeachingCompareStage.css',import.meta.url),'utf8');
 for(const value of ['.teaching-compare-stage','--tcs-forest:','--tcs-teal:','--tcs-lilac:',':focus-visible','min-height:44px','prefers-reduced-motion','data-reduce-motion','@media'])assert.ok(css.includes(value),value);
 assert.doesNotMatch(css,/url\(|@import|@keyframes|animation\s*:/);
 const sourceCode=readFileSync(new URL('../src/demo-experience/TeachingCompareStage.tsx',import.meta.url),'utf8');
 assert.doesNotMatch(sourceCode,/import ['"][^'"]+\.css|fetch\(|XMLHttpRequest|setInterval|requestAnimationFrame|\.animate\(/);
 assert.match(sourceCode,/useBoundVisual/);assert.match(sourceCode,/restoreFocus/);
});

test('the separate effect tick labels have a local positioning box matching its axis, not the page',()=>{
 const css=readFileSync(new URL('../src/demo-experience/TeachingCompareStage.css',import.meta.url),'utf8');
 const labels=css.match(/\.teaching-compare-stage \.tcs-effect \.ev-axis-labels\{([^}]+)\}/)?.[1];
 assert.ok(labels,'The reused absolute tick labels need a positioned container inside this aside');
 assert.match(labels,/position:relative/);assert.match(labels,/display:block/);assert.match(labels,/padding:0/);
 assert.match(labels,/height:26px/);assert.doesNotMatch(labels,/overflow:(?:hidden|clip)/,'Local placement must not merely hide escaped labels');
 assert.match(css,/\.teaching-compare-stage \.tcs-effect \.ev-axis-labels>span\{top:0\}/);
 const html=page(),effect=html.match(/<section class="ev-effects"[^>]*aria-label="Paired effect · B−A">[\s\S]*?<\/section>/)?.[0];assert.ok(effect);
 const ticks=[...effect.matchAll(/data-axis-role="[^"]+" style="position:absolute;left:([^%;]+)%/g)].map(match=>Number(match[1]));
 const axis=effect.match(/<svg class="ev-axis"[^>]*>[\s\S]*?<\/svg>/)?.[0];assert.ok(axis);
 const x=[...axis.matchAll(/<line x1="([^"]+)"/g)].slice(1).map(match=>Number(match[1]));
 assert.equal(ticks.length,5);assert.equal(x.length,5);
 for(const width of [137.25,456,737.844])for(let i=0;i<ticks.length;i++){
  const asideLeft=918,labelX=asideLeft+ticks[i]/100*width,axisX=asideLeft+x[i]/610*width;
  assert.ok(Math.abs(labelX-axisX)<1e-8);assert.ok(labelX>=asideLeft&&labelX<=asideLeft+width);
 }
});
