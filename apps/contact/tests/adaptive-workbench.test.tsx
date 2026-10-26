import test from 'node:test';
import assert from 'node:assert/strict';
import {Children,createElement,isValidElement,type ReactNode} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import type {AdaptiveStudy} from '../src/evidence/data';

const api=await import('../src/demo-experience/AdaptiveWorkbench');
const study=JSON.parse(readFileSync(new URL('../../../docs/finishing/2026-10-20/evidence-register.json',import.meta.url),'utf8')).studies[2] as AdaptiveStudy;
const initial=()=>api.adaptiveWorkbenchSelectors(new URLSearchParams());
const render=(state=initial(),saved=study,preview:string|null=null)=>renderToStaticMarkup(createElement(api.AdaptiveWorkbenchView,{study:saved,state,preview,onPreview(){},onChange(){}}));
function elements(tree:ReactNode){const found:any[]=[];const visit=(node:ReactNode)=>Children.forEach(node,child=>{if(isValidElement<{children?:ReactNode}>(child)){found.push(child);visit(child.props.children);}});visit(tree);return found;}
function chartElements(state:ReturnType<typeof initial>,onChange:(patch:Record<string,string>)=>void,saved=study){
 const view=api.AdaptiveWorkbenchView({study:saved,state,preview:null,onPreview(){},onChange});
 const chart=elements(view).find(element=>typeof element.type==='function'&&element.props.rows);
 assert.ok(chart,'The real stateless chart is present');return elements(chart.type(chart.props));
}

test('all twelve endpoints retain exact source identity and values without changing the study',()=>{
 const before=JSON.stringify(study),rows=api.adaptiveWorkbenchRows(study);
 assert.equal(rows.length,12);assert.equal(new Set(rows.map(row=>row.key)).size,12);
 for(const row of rows){const saved=study.runs.find(run=>run.arm===row.policy&&run.seed===row.seed)!;
  assert.equal(row.runId,saved.id);assert.equal(row.macro_recall,saved.metrics.macro_recall*100);assert.equal(row.accuracy,saved.metrics.accuracy*100);
 }
 const page=render();assert.equal((page.match(/data-workbench-run=/g)||[]).length,12);
 assert.match(page,/0–100%/);assert.match(page,/Macro recall \(%\)/);assert.match(page,/Recipe/);
 for(const seed of [17,29,43])assert.match(page,new RegExp('Seed '+seed));
 assert.equal(JSON.stringify(study),before);
});

test('paired differences use Random from the exact same seed, with an equal-weight three-seed mean',()=>{
 const rows=api.adaptiveWorkbenchRows(study);
 for(const metric of ['macro_recall','accuracy'] as const){const result=api.adaptiveWorkbenchComparison(rows,'N',metric,'all');
  const differences=[17,29,43].map(seed=>{const candidate=study.runs.find(run=>run.arm==='N'&&run.seed===seed)!,random=study.runs.find(run=>run.arm==='R'&&run.seed===seed)!;
   const pair=result.pairs.find(row=>row.seed===seed)!;assert.equal(pair.runId,candidate.id);assert.equal(pair.randomRunId,random.id);
   const value=candidate.metrics[metric]*100-random.metrics[metric]*100;assert.equal(pair.difference,value);return value;});
  assert.equal(result.meanDifference,differences.reduce((sum,value)=>sum+value,0)/3);
 }
 const seed=api.adaptiveWorkbenchComparison(rows,'C','accuracy',29);assert.equal(seed.pairs.length,1);assert.equal(seed.pairs[0].seed,29);
 assert.equal(seed.meanDifference,seed.pairs[0].difference);
 assert.equal(api.adaptiveWorkbenchComparison(rows,'R','accuracy','all').meanDifference,0);
});

test('macro recall and accuracy are independent source fields, never interchangeable despite balanced-study equality',()=>{
 const saved=structuredClone(study),candidate=saved.runs.find(run=>run.arm==='N'&&run.seed===17)!,random=saved.runs.find(run=>run.arm==='R'&&run.seed===17)!;
 // Synthetic unequal metrics exercise the field selector, not a new scientific result.
 candidate.metrics.macro_recall=.35;candidate.metrics.accuracy=.9;random.metrics.macro_recall=.4;random.metrics.accuracy=.8;
 const rows=api.adaptiveWorkbenchRows(saved);
 assert.equal(api.adaptiveWorkbenchComparison(rows,'N','macro_recall',17).meanDifference,-5);
 assert.equal(api.adaptiveWorkbenchComparison(rows,'N','accuracy',17).meanDifference,10);
});

test('compare switches to a labelled paired pp axis and selected exact seed ledger, not a training curve',()=>{
 const page=render({...initial(),mode:'paired',arm:'A',metric:'accuracy'});
 assert.match(page,/data-workbench-view="paired"/);assert.match(page,/Accuracy difference vs Random \(pp\)/);
 assert.match(page,/zero = same score/);assert.match(page,/Selected recipe: Additive/);
 assert.equal((page.match(/data-paired-seed=/g)||[]).length,3);assert.equal((page.match(/data-workbench-run=/g)||[]).length,12);
 assert.match(page,/Same seed/);assert.match(page,/Equal-weight mean of three paired differences/);
 assert.doesNotMatch(page,/<polyline|<path[^>]*data-workbench-run|confidence interval|training replay|new inference result/i);
});

test('native controls commit a recipe/metric/seed/view while preview never changes the pinned selection',()=>{
 const query=new URLSearchParams('gate=cost&cost_view=brackets&seed=43&method=n');let state=api.adaptiveWorkbenchSelectors(query),preview:string|null=null;
 const patches:Record<string,string>[]=[];
 const onChange=(patch:Record<string,string>)=>{patches.push(patch);Object.entries(patch).forEach(([key,value])=>query.set(key,value));state=api.adaptiveWorkbenchSelectors(query);};
 const tree=()=>api.AdaptiveWorkbenchView({study,state,preview,onPreview(value:string|null){preview=value;},onChange});
 const choose=(predicate:(element:any)=>boolean)=>{const element=elements(tree()).find(predicate);assert.ok(element);return element;};
 const additive=choose(element=>element.props['data-workbench-policy']==='A');
 additive.props.onPointerEnter();assert.equal(preview,'A');assert.equal(state.arm,'N');assert.equal(patches.length,0);
 assert.match(render(state,study,preview),/Preview only · Additive/);assert.match(render(state,study,preview),/Selected recipe: Nested/);
 assert.match(render(state,study,preview),/data-workbench-policy="N"[^>]*aria-pressed="true"/);
 additive.props.onPointerLeave();assert.equal(preview,null);
 additive.props.onFocus();assert.equal(state.arm,'N');assert.equal(preview,'A');
 additive.props.onBlur();assert.equal(preview,null);
 additive.props.onClick();assert.equal(state.arm,'A');assert.equal(preview,null);
 assert.match(render(state),/Selected recipe: Additive/);
 choose(element=>element.props['aria-label']==='Score').props.onChange({target:{value:'accuracy'}});
 choose(element=>element.props['aria-label']==='Fitted seed').props.onChange({target:{value:'29'}});
 choose(element=>element.props['data-workbench-mode']==='paired').props.onClick();
 assert.equal(state.metric,'accuracy');assert.equal(state.seed,29);assert.equal(state.mode,'paired');
 const page=render(state);assert.equal((page.match(/data-workbench-run=/g)||[]).length,4);assert.equal((page.match(/data-paired-seed=/g)||[]).length,1);
 assert.match(page,/Accuracy difference vs Random \(pp\)/);assert.match(page,/data-paired-seed="29"/);
 assert.deepEqual(patches,[{bench_arm:'A'},{bench_metric:'accuracy'},{bench_seed:'29'},{bench_mode:'paired'}]);
 assert.equal(query.get('gate'),'cost');assert.equal(query.get('cost_view'),'brackets');assert.equal(query.get('seed'),'43');assert.equal(query.get('method'),'n');
});

test('missing, nonfinite, duplicate or cross-population endpoints never become zero or a partial mean',()=>{
 for(const change of ['missing','nan','infinite','duplicate','population','condition','identity'] as const){
  const saved=structuredClone(study),run=saved.runs.find(row=>row.arm==='N'&&row.seed===17)!;
  if(change==='missing')saved.runs=saved.runs.filter(row=>row!==run);
  if(change==='nan')run.metrics.macro_recall=NaN;
  if(change==='infinite')run.metrics.macro_recall=Infinity;
  if(change==='duplicate')saved.runs.push(structuredClone(run));
  if(change==='population')run.metrics.images=6149;
  if(change==='condition')run.condition='random';
  if(change==='identity')run.id='flowers_adaptive:R:43';
  const rows=api.adaptiveWorkbenchRows(saved),result=api.adaptiveWorkbenchComparison(rows,'N','macro_recall','all');
  assert.equal(rows.find(row=>row.policy==='N'&&row.seed===17)!.macro_recall,null,change);
  assert.equal(result.pairs.find(row=>row.seed===17)!.difference,null,change);assert.equal(result.meanDifference,null,change);
  const page=render({...initial(),mode:'paired'},saved);assert.match(page,/Unavailable/);assert.doesNotMatch(page,/NaN|Infinity/);
  assert.match(page,/11 \/ 12/,'Inventory reports incomplete admitted endpoints instead of claiming twelve usable runs');
 }
});

test('an absent Random endpoint cannot be substituted by another seed or continuation',()=>{
 const saved=structuredClone(study);saved.runs=saved.runs.filter(run=>!(run.arm==='R'&&run.seed===29));
 const result=api.adaptiveWorkbenchComparison(api.adaptiveWorkbenchRows(saved),'A','accuracy','all');
 assert.equal(result.pairs.find(row=>row.seed===29)!.difference,null);assert.equal(result.meanDifference,null);
});

test('the public component is source-keyed and offers four separate saved gate outcomes with honest limits',()=>{
 const props={study,query:new URLSearchParams(),onChange(){}};
 const page=renderToStaticMarkup(createElement(api.AdaptiveWorkbench,props));
 assert.equal((page.match(/data-workbench-gate=/g)||[]).length,4);assert.equal((page.match(/Not met/g)||[]).length,4);
 for(const text of ['Saved-run comparison','1,020 exposed validation photographs','60 epochs','not equal time','not new inference','Bridge','official-test'])assert.ok(page.includes(text),text);
 assert.match(page,/Full saved run identities/);assert.match(page,/flowers_adaptive:N:17/);
 const changed=structuredClone(study);changed.runs[0].metrics.accuracy=.75;
 assert.notEqual(api.AdaptiveWorkbench(props).key,api.AdaptiveWorkbench({...props,study:changed}).key,'Changed source evidence clears ephemeral preview');
 assert.equal(api.AdaptiveWorkbench(props).key,api.AdaptiveWorkbench(props).key);
 const query=new URLSearchParams('bench_mode=paired&bench_seed=29&bench_arm=C');
 assert.equal(api.AdaptiveWorkbench(props).key,api.AdaptiveWorkbench({...props,query}).key,'URL choices must not remount native controls and discard keyboard focus');
});

test('URL selections restore exactly; invalid or duplicate values are explicitly reported without changing scientific scope',()=>{
 const q=new URLSearchParams('bench_mode=paired&bench_metric=accuracy&bench_seed=43&bench_arm=C');
 const state=api.adaptiveWorkbenchSelectors(q);assert.deepEqual({...state},{mode:'paired',metric:'accuracy',seed:43,arm:'C',notice:undefined});
 assert.match(render(state),/Selected recipe: Cubic-additive/);assert.match(render(state),/data-paired-seed="43"/);
 for(const field of ['bench_mode','bench_metric','bench_seed','bench_arm']){
  const bad=new URLSearchParams(q);bad.set(field,'unsupported');const result=api.adaptiveWorkbenchSelectors(bad);
  assert.ok(result.notice?.includes(field));assert.match(render(result),/role="status"/);assert.match(render(result),/saved study unchanged/);
  const duplicate=new URLSearchParams(q);duplicate.append(field,q.get(field)!);assert.ok(api.adaptiveWorkbenchSelectors(duplicate).notice?.includes(field));
 }
 assert.equal(q.toString(),'bench_mode=paired&bench_metric=accuracy&bench_seed=43&bench_arm=C');
});

test('invalid study scope is unavailable rather than pooling official-test or other evidence',()=>{
 const saved=structuredClone(study);saved.population.split='official_test';
 const page=render(initial(),saved);assert.match(page,/Saved comparison unavailable/);assert.doesNotMatch(page,/<svg|data-workbench-run=/);
});

test('the component has local responsive/focus/reduced-motion styles and no idle animation or network',()=>{
 const css=readFileSync(new URL('../src/demo-experience/AdaptiveWorkbench.css',import.meta.url),'utf8');
 for(const token of ['.adaptive-workbench',':focus-visible','@media','prefers-reduced-motion','min-height:44px'])assert.ok(css.includes(token),token);
 assert.match(render(),/aria-label="Saved-run chart, horizontally scrollable on narrow screens"/);
 assert.match(css,/\.awb-chart-scroll\{[^}]*overflow-x:auto/);assert.match(css,/\.awb-chart-scroll svg\{[^}]*min-width:640px/,'Chart text cannot shrink to five-pixel labels on a narrow screen');
 assert.doesNotMatch(css,/@import|url\(|@keyframes|animation\s*:/);
 const source=readFileSync(new URL('../src/demo-experience/AdaptiveWorkbench.tsx',import.meta.url),'utf8');
 assert.doesNotMatch(source,/import ['"]\.\/AdaptiveWorkbench\.css['"]/,'The app entry, not a research component, owns CSS loading');assert.doesNotMatch(source,/fetch\(|XMLHttpRequest|WebSocket|setInterval|requestAnimationFrame|\.continuations/);
});

test('the research component imports in a fresh Node SSR process without a CSS hook',()=>{
 const moduleUrl=new URL('../src/demo-experience/AdaptiveWorkbench.tsx',import.meta.url).href;
 const result=spawnSync(process.execPath,['--import','tsx','--input-type=module','-e','await import('+JSON.stringify(moduleUrl)+')'],{encoding:'utf8',timeout:5000});
 assert.equal(result.status,0,result.stderr);assert.equal(result.stdout,'');
});

test('plotted runs inspect atomically by pointer, Enter or Space while every other selector is preserved',()=>{
 for(const mode of ['endpoints','paired'])for(const activation of ['click','Enter',' ']){
  const query=new URLSearchParams('gate=cost&cost_view=brackets&seed=43&method=n&bench_metric=accuracy&bench_arm=N&bench_seed=all&bench_mode='+mode);
  const patches:Record<string,string>[]=[];const onChange=(patch:Record<string,string>)=>{patches.push(patch);Object.entries(patch).forEach(([key,value])=>query.set(key,value));};
  const point=chartElements(api.adaptiveWorkbenchSelectors(query),onChange).find(element=>element.props['data-workbench-run']==='flowers_adaptive:C:29');assert.ok(point);
  assert.equal(typeof point.props.onClick,'function');assert.equal(typeof point.props.onKeyDown,'function');
  for(const event of ['onFocus','onPointerEnter'])point.props[event]?.();assert.equal(patches.length,0,'Preview never commits a point');
  let prevented=false;
  if(activation==='click')point.props.onClick();
  else point.props.onKeyDown({key:activation,preventDefault(){prevented=true;}});
  assert.deepEqual(patches,[{bench_arm:'C',bench_seed:'29'}]);assert.equal(prevented,activation!=='click');
  assert.equal(query.get('bench_mode'),mode);assert.equal(query.get('bench_metric'),'accuracy');
  assert.equal(query.get('gate'),'cost');assert.equal(query.get('cost_view'),'brackets');assert.equal(query.get('seed'),'43');assert.equal(query.get('method'),'n');
  const restored=chartElements(api.adaptiveWorkbenchSelectors(query),onChange),selected=restored.find(element=>element.props['data-workbench-run']==='flowers_adaptive:C:29');
  assert.ok(selected);assert.equal(selected.key,point.key,'Exact source point retains its React identity');assert.equal(selected.props['aria-pressed'],true);
  for(const key of ['ArrowRight','Escape','Tab'])selected.props.onKeyDown({key,preventDefault(){assert.fail('Unrelated keys keep their native behavior');}});
  assert.equal(patches.length,1,'Unrelated keys do not activate a point');
 }
});

test('interactive plot groups expose exact accessible run labels and a clear keyboard instruction',()=>{
 const state=initial(),page=render(state),tree=chartElements(state,()=>{}),svg=tree.find(element=>element.type==='svg');
 assert.equal(svg.props.role,'group');assert.ok(svg.props['aria-label']);
 const marks=tree.filter(element=>element.props['data-workbench-run']);assert.equal(marks.length,12);
 for(const mark of marks){
  assert.equal(mark.props.role,'button');assert.equal(mark.props.tabIndex,0);
  assert.ok(mark.props['aria-label'].includes(mark.props['data-workbench-run']));assert.ok(mark.props['aria-label'].includes(String(mark.props['data-value'])));
  const title=elements(mark).find(element=>element.type==='title');assert.ok(title);assert.ok(title.props.children.includes(mark.props['data-workbench-run']));
 }
 assert.match(page,/press Enter or Space/);assert.doesNotMatch(page,/<svg[^>]*role="img"/);
});

test('unavailable marks cannot activate and point focus styling remains visibly source-scoped',()=>{
 const saved=structuredClone(study);saved.runs=saved.runs.filter(run=>!(run.arm==='C'&&run.seed===29));
 const tree=chartElements(initial(),()=>assert.fail('An unavailable value cannot inspect a run'),saved);
 assert.equal(tree.filter(element=>element.props['data-workbench-run']).length,11);
 const missing=tree.find(element=>element.props.className==='awb-missing-mark');assert.ok(missing);
 assert.equal(missing.props.role,undefined);assert.equal(missing.props.tabIndex,undefined);assert.equal(missing.props.onClick,undefined);assert.equal(missing.props.onKeyDown,undefined);
 const css=readFileSync(new URL('../src/demo-experience/AdaptiveWorkbench.css',import.meta.url),'utf8');
 assert.match(css,/\.adaptive-workbench \.awb-point:focus-visible[^}]*awb-point-ring/);
 assert.match(css,/\.adaptive-workbench \.awb-point\{[^}]*cursor:pointer/);
 assert.doesNotMatch(css,/@keyframes|animation\s*:/);
});

test('compact setup prioritizes the chart without hiding scope or shrinking native control targets',()=>{
 const page=render();assert.match(page,/Pin a recipe\. Inspect its saved score and paired difference\./);
 assert.match(page,/1,020 exposed validation photographs/);assert.match(page,/not equal time/);assert.match(page,/not new inference/);
 const css=readFileSync(new URL('../src/demo-experience/AdaptiveWorkbench.css',import.meta.url),'utf8');
 assert.match(css,/\.adaptive-workbench\{[^}]*margin-block:16px;[^}]*padding:clamp\(12px,1\.8vw,20px\)/);
 assert.match(css,/\.awb-preview\{[^}]*min-height:28px;[^}]*padding-block:5px/);
 assert.match(css,/min-height:44px/);
});
