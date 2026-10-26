import test from 'node:test';
import assert from 'node:assert/strict';
import {Children,createElement,isValidElement,type ReactNode} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {TeachingScene} from '../src/demo-experience/ResearchScenes';
import {TeachingAchievement} from '../src/demo-experience/TeachingAchievement';
import {fixedModel,fixedSelectors,validateStudies} from '../src/evidence/data';
import * as comparison from '../src/demo-experience/TeachingComparison';
import * as caseModule from '../src/demo-experience/TeachingCases';
import {MOTION_MS,VisualEffectCoordinator} from '../src/result-effects/motion';

const path='docs/finishing/2026-10-20/evidence-register.json';
const bytes=readFileSync(new URL('../../../'+path,import.meta.url));
const envelope=validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:{path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')},register:JSON.parse(bytes.toString())});
const render=(query='')=>renderToStaticMarkup(createElement(TeachingScene,{route:'/flowers/phases/fixed',query:new URLSearchParams(query),navigate:()=>{},onReceipt:()=>{},presentation:true,envelope}));
const attrs=(tag:string)=>Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(m=>[m[1],m[2].replaceAll('&amp;','&')]));

test('The teaching tool selects only the four saved contrasts and marks their actual candidate/reference recipes',()=>{
 for(const id of ['b-a','c-a','c-b','c-d']){
  const html=render('contrast='+id),buttons=[...html.matchAll(/<button[^>]*data-teaching-contrast-choice[^>]*>/g)].map(m=>attrs(m[0]));
  assert.equal(buttons.length,4,'Four direct choices, not unrecorded arm combinations');
  assert.match(html,/role="radiogroup" aria-label="Saved teaching comparisons"/);
  assert.deepEqual(buttons.map(b=>b['data-teaching-contrast-choice']),['b-a','c-a','c-b','c-d']);
  assert.deepEqual(buttons.filter(b=>b['aria-checked']==='true').map(b=>b['data-teaching-contrast-choice']),[id]);
  assert.deepEqual(buttons.filter(b=>b.tabindex==='0').map(b=>b['data-teaching-contrast-choice']),[id]);
  assert.ok(html.includes('data-teaching-comparison="'+id+'"'));
  if(id==='b-a')for(const arm of ['A','B'])assert.match(html,new RegExp('data-teaching-operand="'+arm+'"'));
  else for(const [arm,role] of [[id[0].toUpperCase(),'candidate'],[id[2].toUpperCase(),'reference']])assert.match(html,new RegExp('data-claim-recipe="'+arm+'"[^>]*data-comparison-role="'+role+'"'));
 }
});

test('Selecting a contrast shows its own frozen interval, with primary context on the same ruler',()=>{
 for(const id of ['b-a','c-a','c-b','c-d']){
  const html=render('contrast='+id),chart=id==='b-a'?html.match(/<section class="ev-effects"[^>]*aria-label="Paired effect · B−A">[\s\S]*?<\/section>/)?.[0]||'':html.slice(html.indexOf('data-achievement-effects'),html.indexOf('data-teaching-record-balance'));
  assert.ok(chart.length>0,'The interval instrument leads into its linked records');
  const selected=fixedModel(envelope,fixedSelectors(new URLSearchParams('contrast='+id))).rows.find(r=>r.id===id)!;
  assert.ok(chart.includes('title="'+selected.point+'"'));assert.ok(chart.includes('title="'+selected.low+' / '+selected.high+'"'));
  assert.match(chart,/shared axis -1 to 6 pp/);assert.equal((chart.match(/class="ev-effect-row /g)||[]).length,id==='b-a'?1:2);
  assert.match(html,/98\.75%/);if(id!=='b-a')assert.match(html,/Crossing zero is not equivalence/);
 }
});

test('Gain and loss rails use each contrast’s exact paired counts and links to the matching source slice',()=>{
 for(const [id,gains,losses] of [['b-a',1182,417],['c-a',1215,367],['c-b',341,258],['c-d',125,116]] as const){
  const html=render('contrast='+id),balance=html.match(/<section[^>]*data-teaching-record-balance[^>]*>[\s\S]*?<\/section>/)?.[0];assert.ok(balance);
  for(const [outcome,count] of [['correction',gains],['regression',losses]] as const){
   const tag:string|undefined=balance.match(new RegExp('<a[^>]*data-teaching-records="'+outcome+'"[^>]*>'))?.[0];assert.ok(tag);const a=attrs(tag);
   assert.equal(a['data-record-count'],String(count));const q=new URLSearchParams(a.href.split('?')[1]);
   assert.equal(q.get('contrast'),id);assert.equal(q.get('case_outcome'),outcome);assert.equal(q.get('case_seed'),'all');assert.equal(q.get('case_page'),'0');
   assert.equal(q.has('case_record'),false,'Do not invent a representative final-test ID');
  }
  assert.match(balance,/18,447/);assert.match(balance,/6,149/);assert.match(balance,/accuracy changes, not macro recall/);assert.match(balance,/0–1,250/);
 }
});

test('The selected C-D action explicitly opens its control while its own loss rail never silently reopens B-A',()=>{
 const html=render('contrast=c-d');
 assert.match(html,/<button class="primary"[^>]*data-teaching-control[^>]*>Inspect pairing control/);
 assert.match(html,/data-teaching-records="regression" data-record-count="116"/);
 assert.doesNotMatch(html,/data-claim-harm=/);
 assert.match(render(),/data-teaching-example="regression"/,'The B-A exact regression stays available beside the correction');
});

test('Keyboard contrast selection wraps only among recorded pairs and invokes the controlled callback',()=>{
 assert.equal(typeof comparison.teachingContrastForKey,'function');
 assert.equal(comparison.teachingContrastForKey('b-a','ArrowLeft'),'c-d');
 assert.equal(comparison.teachingContrastForKey('c-d','ArrowRight'),'b-a');
 assert.equal(comparison.teachingContrastForKey('c-b','Home'),'b-a');
 assert.equal(comparison.teachingContrastForKey('b-a','End'),'c-d');
 assert.equal(comparison.teachingContrastForKey('b-a','Enter'),null);
 const selected:string[]=[],tree=comparison.TeachingContrastSelector({selected:'c-a',onSelect:id=>selected.push(id)}),buttons:any[]=[];
 const walk=(node:ReactNode)=>Children.forEach(node,child=>{if(isValidElement<{children?:ReactNode}>(child)){if(child.type==='button')buttons.push(child);walk(child.props.children);}});walk(tree);
 assert.equal(buttons.length,4);buttons[3].props.onClick();assert.deepEqual(selected,['c-d']);
 let prevented=false,focus='';assert.equal(typeof buttons[1].props.onKeyDown,'function');
 buttons[1].props.onKeyDown({key:'ArrowRight',preventDefault(){prevented=true;},currentTarget:{parentElement:{querySelector(selector:string){return {focus(){focus=selector;}};}}}});
 assert.equal(prevented,true);assert.deepEqual(selected,['c-d','c-b']);assert.match(focus,/c-b/);
 assert.throws(()=>comparison.teachingComparison('a-d'),/four saved/);
});

test('Selection motion reuses the complete source-bound lifecycle: app/OS preferences, hidden/resize and superseded/source/unmount cleanup',()=>{
 const source=readFileSync(new URL('../src/demo-experience/TeachingAchievement.tsx',import.meta.url),'utf8'),scene=readFileSync(new URL('../src/demo-experience/ResearchScenes.tsx',import.meta.url),'utf8');
 assert.match(source,/useBoundVisual<HTMLDivElement>\(restoreFocus\?'':`teaching-comparison:\$\{sourceKey\}:\$\{selected\}`,'emphasis'\)/,'The complete data/ruler surface must remain stationary');
 assert.match(source,/restoreFocus\?:boolean/);assert.match(scene,/<TeachingAchievement[^>]*restoreFocus=\{props\.restoreFocus\}/,'The existing held-return owner suppresses decorative re-entry');
 assert.match(source,/data-achievement-effects ref=\{surface\}/);assert.match(scene,/sourceBinding=\{props.envelope.source.sha256\}/);
 const shared=readFileSync(new URL('../src/result-effects/motion.ts',import.meta.url),'utf8');
 assert.match(shared,/data-reduce-motion/);assert.match(shared,/prefers-reduced-motion: reduce/);
 assert.match(shared,/new MutationObserver\(preference\)/);assert.match(shared,/visibilitychange/);assert.match(shared,/resize',settle/);
 assert.match(shared,/kind==='panel'\?\[\{transform:'translateY\(8px\)'\},\{transform:'translateY\(0\)'\}\]/,'The shared panel reveal never interpolates a source number or interval width');
 assert.match(shared,/return\(\)=>\{engine.cancel\(\);observer\?\.disconnect\(\)/);assert.match(shared,/\[binding,kind,replay,store\]/);
 assert.equal(MOTION_MS.emphasis,120);
 const engine=new VisualEffectCoordinator();let cancelled=0,stale=0;
 const first=engine.begin('source-A:b-a');engine.track(first,{cancel(){cancelled++;}});
 const selected=engine.begin('source-A:c-d');assert.equal(cancelled,1);engine.track(selected,{cancel(){cancelled++;}});
 const refreshed=engine.begin('source-B:c-d');assert.equal(cancelled,2);engine.track(refreshed,{cancel(){cancelled++;}});
 assert.equal(engine.settle(first,()=>stale++),false);assert.equal(stale,0);engine.cancel();engine.cancel();assert.equal(cancelled,3);
});

test('Held teaching restoration leaves all four selected contrasts and exact ruler geometry identical',()=>{
 for(const selected of ['b-a','c-a','c-b','c-d']){
  const props={route:'/flowers/phases/fixed',query:new URLSearchParams('contrast='+selected),navigate:()=>{},onReceipt:()=>{},presentation:true,envelope};
  const ordinary=renderToStaticMarkup(createElement(TeachingScene,props));
  const held=renderToStaticMarkup(createElement(TeachingScene,{...props,restoreFocus:true}));
  assert.equal(held,ordinary,'Held-return suppression affects decoration only, not any values, marks, axes or selection');
 }
});

test('A case slice returns to its exact comparison caller and never substitutes a nested case or foreign path',()=>{
 assert.equal(typeof caseModule.teachingComparisonReturnPath,'function');
 const caller='/flowers/phases/fixed?contrast=c-d&population=canonical&score=macro_recall&seed=mean&mode=effects&scale=overview&class_id=43';
 assert.equal(caseModule.teachingComparisonReturnPath(caller),caller);
 for(const value of [undefined,'/tomato','https://example.com','/flowers/phases/fixed?mode=control&contrast=c-d','/flowers/phases/fixed?case_outcome=regression'])assert.equal(caseModule.teachingComparisonReturnPath(value),null);
 const html=renderToStaticMarkup(createElement(caseModule.TeachingCases,{route:'/flowers/phases/fixed',query:new URLSearchParams('contrast=c-d&case_outcome=regression'),contrast:'c-d',depthReturnPath:caller,navigate:()=>{},onReceipt:()=>{},presentation:true}));
 assert.ok(html.includes('data-teaching-return="'+caller.replaceAll('&','&amp;')+'"'));assert.match(html,/Back to comparison/);
});

test('The instrument has tactile selected pairs, linked record rails and a narrow layout without clipping',()=>{
 const css=readFileSync(new URL('../src/demo-experience/claim-teaching.css',import.meta.url),'utf8');
 assert.match(css,/\.teaching-contrast-selector\s*\{[^}]*grid-template-columns:repeat\(4,minmax\(0,1fr\)\)/);
 assert.match(css,/\.teaching-contrast-selector[^}]*aria-checked=true/);
 assert.match(css,/data-comparison-role=candidate/);assert.match(css,/data-comparison-role=reference/);
 assert.match(css,/\.teaching-record-link:focus-visible/);assert.match(css,/\.teaching-record-track/);
 const mobile=css.match(/@media\(max-width:639px\)\{[\s\S]*?\n\}/)?.[0]||'';
 assert.match(mobile,/\.teaching-contrast-selector\s*\{[^}]*grid-template-columns:repeat\(2,minmax\(0,1fr\)\)/);
 assert.match(mobile,/\.teaching-record-link\s*\{[^}]*grid-template-columns:minmax\(0,1fr\) 72px/);
 assert.match(css,/prefers-reduced-motion:reduce/);
});

test('The canonical A/B stage is absent from sensitivities, secondary accuracy, score mode and control detail; pinning retains all pairs',()=>{
 for(const query of ['population=exact','population=candidate','score=accuracy','mode=scores','mode=control&contrast=c-d']){
  const html=render(query);assert.doesNotMatch(html,/data-teaching-comparison=|data-teaching-record-balance/);
 }
 assert.equal((render('seed=17').match(/data-teaching-seed-pair=/g)||[]).length,3);
});

test('The self-contained teaching surface derives an advanced selected interval from the same study when no row projection is supplied',()=>{
 const study=envelope.register.studies[1],before=JSON.stringify(study);
 const html=renderToStaticMarkup(createElement(TeachingAchievement,{study,selected:'c-b',onSelect:()=>{},onInspectControl:()=>{}}));
 const chart=html.slice(html.indexOf('data-achievement-effects'),html.indexOf('data-teaching-record-balance'));
 const interval=study.populations.canonical.contrasts['C-B'].macro_interval;
 assert.match(chart,/Relative term added · C−B/);assert.ok(chart.includes('title="'+interval.point*100+'"'));
 assert.ok(chart.includes('title="'+interval.bounds[0]*100+' / '+interval.bounds[1]*100+'"'));
 assert.equal((chart.match(/class="ev-effect-row /g)||[]).length,2);assert.equal(JSON.stringify(study),before);
});
