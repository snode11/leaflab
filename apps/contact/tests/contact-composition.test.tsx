import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {WorkingStrip,workingObjectIsCurrent} from '../src/WorkingStrip';
import type {WorkingObject} from '../src/types';
import {readFileSync} from 'node:fs';
import * as navigation from '../src/navigation';
import {registerHooks} from 'node:module';

// App's style imports have no behavior in this DOM-free action test.
const styles=registerHooks({load(url,context,nextLoad){return url.endsWith('.css')?{format:'module',source:'',shortCircuit:true}:nextLoad(url,context);}});
const shell=await import('../src/App');styles.deregister();

const path='/evidence/fixed?contrast=c-d';
const study:WorkingObject={id:'study:flowers_fixed',title:'Fixed teaching',origin:'saved',task:'Flowers',population:'Official test · n=6,149',selection:'C − D',returnTo:path};
test('working-object callback is bound to the current route and query, including stale same-page selection',()=>{
  assert.equal(workingObjectIsCurrent(study,path),true);assert.equal(workingObjectIsCurrent(study,'/evidence/fixed?contrast=b-a'),false);
  assert.equal(workingObjectIsCurrent(study,'/atlas'),false);
});
test('aggregate working strip cannot show an unrelated live specimen even when a thumbnail is supplied',()=>{
  const html=renderToStaticMarkup(<WorkingStrip object={study} thumbnails={[{src:'data:image/png;base64,eA==',label:'unrelated original'}]} actionLabel="Pull receipt" onAction={()=>{}}/>);
  assert.match(html,/Fixed teaching/);assert.match(html,/C − D/);assert.match(html,/Official test/);assert.ok(!html.includes('<img'));
  assert.equal((html.match(/<button/g)||[]).length,1);
});
test('desktop frame reserves a 64–72px strip and uses the real existing italic face, not smaller data labels',()=>{
  const css=readFileSync(new URL('../src/styles.css',import.meta.url),'utf8'),fonts=readFileSync(new URL('../src/fonts.css',import.meta.url),'utf8');
  assert.match(css,/--working-strip-height:\s*64px/);assert.match(css,/--working-strip-height:\s*72px/);
  assert.match(css,/\.application-body\s*\{[^}]*height:\s*100dvh[^}]*display:\s*flex/);
  assert.match(css,/\.working-strip\s*\{[^}]*flex:\s*0 0 var\(--working-strip-height\)/);
  assert.match(css,/\.editorial-question\s*\{[^}]*font-style:\s*italic/);
  assert.match(fonts,/font-style:'?italic'?[^}]*instrument-serif-italic-latin\.woff2/);
});

function routeWorkspace(active:string) {
  const state={active,headingFocuses:0},main={scrollTop:600};
  const heading={tabIndex:0,focus(options:{preventScroll:boolean}){assert.equal(options.preventScroll,true);state.active='main-heading';state.headingFocuses++;}};
  const root={title:'',getElementById:(id:string)=>id==='main-workspace'?main:null,querySelector:(selector:string)=>selector==='main h1'?heading:null};
  return {state,main,root};
}
test('App route work leaves Atlas child-restored scroll and detail/row focus intact on open and close',()=>{
  assert.equal(typeof navigation.focusRouteWorkspace,'function');
  for(const [from,to,active] of [
    ['/atlas','/atlas/tomato_geometry','detail-heading'],
    ['/atlas/tomato_geometry','/atlas','ev-stage-tomato_geometry'],
    ['/atlas/tomato_geometry','/atlas/flowers_fixed','next-detail-heading'],
  ]) {
    // The child selection effect has already restored these before App's effect.
    const {state,main,root}=routeWorkspace(active);
    navigation.focusRouteWorkspace(to,from,undefined,root as any);
    assert.equal(main.scrollTop,600);assert.equal(state.active,active);assert.equal(state.headingFocuses,0);
    assert.equal(root.title,'Research atlas · CONTACT');
  }
});
test('initial or genuine route entry still resets workspace scroll and focuses its heading',()=>{
  assert.equal(typeof navigation.focusRouteWorkspace,'function');
  for(const [from,to] of [
    [undefined,'/atlas/tomato_geometry'],
    ['/evidence/fixed','/atlas'],
    ['/atlas','/method'],
    ['/atlas-extra','/atlas'],
    ['/atlas','/atlas/invalid/nested'],
  ]) {
    const {state,main,root}=routeWorkspace('old-control');
    navigation.focusRouteWorkspace(to!,from,undefined,root as any);
    assert.equal(main.scrollTop,0);assert.equal(state.active,'main-heading');assert.equal(state.headingFocuses,1);
  }
});
test('explicit receipt return keeps its saved scroll and newly mounted control restoration',()=>{
  assert.equal(typeof navigation.focusRouteWorkspace,'function');
  for(const from of ['/record/catalog%3Atomato_geometry','/atlas']) {
    const {state,main,root}=routeWorkspace('old-control');
    navigation.focusRouteWorkspace('/atlas/tomato_geometry',from,540,root as any);
    assert.equal(main.scrollTop,540);assert.equal(state.headingFocuses,1);
    const control={focus(options:{preventScroll:boolean}){assert.equal(options.preventScroll,true);state.active='working-context-action';}};
    assert.ok(navigation.restoreControl({id:'working-context-action',receipt:null,label:null,text:''},{getElementById:()=>control,querySelectorAll:()=>[]} as any));
    assert.equal(state.active,'working-context-action');assert.equal(main.scrollTop,540);
  }
});
test('remaining hierarchy is page-scoped, permits normal reflow and uses only short reduced-motion-safe specimen continuity',()=>{
  const css=readFileSync(new URL('../src/styles.css',import.meta.url),'utf8');
  for(const selector of ['.bench-page .bench-result','.case-comparison .paired-columns','.receipt-page .receipt-nav','.system-hierarchy .known-job-summary'])assert.ok(css.includes(selector),selector);
  assert.match(css,/\.receipt-page \.receipt-sheet\s*\{[^}]*min-width:\s*0/);
  assert.match(css,/\.case-comparison \.case-photo img\s*\{[^}]*animation:\s*specimen-continuity 160ms/);
  assert.match(css,/@media\(prefers-reduced-motion:reduce\)[\s\S]*animation:none!important/);
  assert.match(css,/\[data-reduce-motion=true\][\s\S]*animation:none!important/);
  const shortFlow=css.slice(css.lastIndexOf('@media(max-width:1180px),(max-height:699px)'));
  assert.match(shortFlow,/\.receipt-page \.provenance-margin\s*\{[^}]*grid-column:\s*2/);
});
test('navigation-only working objects have honest local or explicit navigation actions, never individual receipts',()=>{
  assert.equal(typeof shell.workingNavigation,'function');
  const base={...study,id:'evidence:index',title:'Evidence index'};
  assert.deepEqual(shell.workingNavigation(base),{label:'Choose a question',path:'/'});
  assert.deepEqual(shell.workingNavigation({...base,id:'page:/flowers/supplement',title:'Bridge unavailable'}),{label:'Open Flowers study',path:'/flowers'});
  for(const task of ['flowers','tomato'])assert.deepEqual(shell.workingNavigation({...base,id:'method:fixed',origin:'schematic',task}),{label:'Open bench',path:'/'+task+'/live'});
  assert.equal(shell.workingNavigation(study),undefined);
  assert.equal(shell.workingNavigation({...base,id:'bridge:flowers_adaptive_bridge'}),undefined);
});
test('Studio starts Tomato for normal and old query entries; the explicit map shares its shell and clears bootstrap',()=>{
  for(const hash of ['', '#token=test-bootstrap-only', '#/unknown', '#/bench?task=invalid'])assert.equal(navigation.parseRoute(hash).route,'/');
  assert.equal(navigation.parseRoute('#/bench?task=flowers').route,'/flowers/live');
  const previous=(globalThis as any).window;
  try {
    (globalThis as any).window={location:{hash:'',pathname:'/',search:''},history:{replaceState(){}}};
    const demo=renderToStaticMarkup(React.createElement(shell.default));
    assert.match(demo,/What evidence would make this answer trustworthy/);assert.match(demo,/Start with Tomato/);
    assert.ok(!demo.includes('study-contents'));assert.ok(!demo.includes('<img'));
    (globalThis as any).window.location.search='?legacy=1';
    const html=renderToStaticMarkup(React.createElement(shell.default));
    assert.match(html,/research-studio/);assert.match(html,/Research Studio/);
    assert.match(html,/What evidence would make this answer trustworthy/);assert.match(html,/Start with Tomato/);
    assert.ok(!html.includes('study-contents'));assert.ok(!html.includes('study-masthead'));
    (globalThis as any).window.location.hash='#/map';
    const map=renderToStaticMarkup(React.createElement(shell.default));
    assert.match(map,/Follow the question/);assert.match(map,/research-studio/);
    assert.match(map,/Flowers laboratory/);assert.match(map,/Study archive/);
    (globalThis as any).window.location.hash='#token=test-bootstrap-only';
    let destination='';(globalThis as any).window.history.replaceState=(_:unknown,__:string,url:string)=>{destination=url;};
    shell.clearBootstrapFragment();assert.ok(destination.endsWith('#/'));
  } finally {(globalThis as any).window=previous;}
});
test('immutable job/case/study/receipt task wins over query preference and all-research is not a model',()=>{
  assert.equal(typeof navigation.routeScope,'function');
  assert.equal(navigation.routeScope('/bench',new URLSearchParams('task=flowers')),'flowers');
  assert.equal(navigation.routeScope('/cases/flowers-val-17',new URLSearchParams('task=tomato')),'flowers');
  assert.equal(navigation.routeScope('/evidence/tomato',new URLSearchParams('task=flowers')),'tomato');
  assert.equal(navigation.routeScope('/record/study%3Atomato_case',new URLSearchParams('task=flowers')),'tomato');
  assert.equal(navigation.routeScope('/bench/jobs/'+'a'.repeat(32),new URLSearchParams('task=flowers'),{jobTask:'tomato'}),'tomato');
  assert.equal(navigation.routeScope('/bench/jobs/'+'a'.repeat(32),new URLSearchParams('task=flowers')),'unknown');
  assert.equal(navigation.routeScope('/record/catalog%3Astage',new URLSearchParams('task=flowers'),{recordTask:'tomato_three_disease'}),'tomato');
  assert.equal(navigation.routeScope('/atlas',new URLSearchParams()),'all');
  assert.equal(navigation.routeScope('/atlas',new URLSearchParams('task=historical')),'historical');
});
test('opening a study never silently resumes or maps a counterpart; receipt fallbacks remain source-derived',()=>{
  assert.equal(typeof navigation.taskSwitchDestination,'function');
  assert.equal(navigation.taskSwitchDestination('tomato','/cases',new URLSearchParams()),'/tomato');
  assert.equal(navigation.taskSwitchDestination('flowers','/compare/tomato',new URLSearchParams(),'/flowers/cases/flowers-val-17'),'/flowers');
  assert.equal(navigation.taskSwitchDestination('tomato','/evidence/fixed',new URLSearchParams()),'/tomato');
  assert.equal(navigation.taskSwitchDestination('flowers','/method',new URLSearchParams('context=tomato')),'/flowers');
  const id='job:'+'a'.repeat(32);
  assert.equal(navigation.receiptContextPath(id,new URLSearchParams(),'tomato'),'/tomato/live/jobs/'+'a'.repeat(32));
  assert.equal(navigation.receiptContextPath(id,new URLSearchParams(),'flowers'),'/flowers/live/jobs/'+'a'.repeat(32)+'/inputs');
  assert.equal(navigation.modeForRoute('/compare/tomato'),'Compare');
});
test('bare aliases never inherit unrelated preference; explicit legacy Method retains its old meaning',()=>{
  const evidence=navigation.parseRoute('#/evidence','tomato');assert.equal(evidence.route,'/');
  const flowers=navigation.parseRoute('#/evidence','flowers');assert.equal(flowers.route,'/');assert.equal(flowers.query.has('task'),false);
  assert.equal(navigation.parseRoute('#/evidence?task=invalid','flowers').route,'/');
  assert.equal(navigation.parseRoute('#/method','flowers').query.get('context'),'fixed');
  assert.equal(navigation.parseRoute('#/method').query.get('context'),'fixed');
  assert.equal(navigation.parseRoute('#/method?context=tomato','flowers').route,'/tomato/method');
  assert.equal(navigation.parseRoute('#/method?context=tomato','flowers').query.has('context'),false);
});
test('joint compositions reserve the new frame and distinct Tomato score band / Flowers optical spread budgets',()=>{
  const css=readFileSync(new URL('../src/styles.css',import.meta.url),'utf8');
  assert.match(css,/--task-header-height:\s*64px/);assert.match(css,/--rail-width:\s*96px/);
  assert.match(css,/\.joint-workspaces\s*\{[^}]*grid-template-rows:\s*var\(--task-header-height\) minmax\(0,1fr\) var\(--working-strip-height\)/);
  assert.match(css,/\.joint-workspaces>\.working-strip\s*\{[^}]*grid-column:\s*1\/-1/);
  assert.match(css,/--tomato-scores:\s*96px/);assert.match(css,/--tomato-scores:\s*112px/);
  assert.match(css,/\.joint-observe\.tomato-bench\s*\{[^}]*grid-template-rows:[^}]*var\(--tomato-scores\)/);
  assert.match(css,/\.joint-observe \.tomato-score-lanes\s*\{[^}]*grid-template-columns:\s*repeat\(3,minmax\(0,1fr\)\)/);
  assert.match(css,/\.joint-observe \.flowers-field\s*\{[^}]*grid-template-columns:[^}]*var\(--flowers-inputs\)[^}]*var\(--flowers-docket\)/);
  assert.match(css,/\.joint-observe \.flowers-capture\s*\{[^}]*grid-column:\s*2/);
});
test('the input working strip names the selected admitted view rather than only the completed phase',()=>{
  assert.equal(typeof shell.liveWorkingSelection,'function');
  const attempt={phase:'completed',viewIndex:5,result:{}} as any;
  assert.equal(shell.liveWorkingSelection(attempt,true),'Selected Detail 05');
  assert.equal(shell.liveWorkingSelection({...attempt,viewIndex:0},true),'Captured overview');
  assert.equal(shell.liveWorkingSelection(attempt,false),'completed');
});
test('verified live-capture correction reserves honest seams and a readable Flowers result margin at both desktops',()=>{
  const css=readFileSync(new URL('../src/styles.css',import.meta.url),'utf8');
  const correction=css.slice(css.indexOf('/* Verified live r2'));
  assert.ok(correction.length>0);
  for(const token of ['--tomato-research:76px','--flowers-research:68px','--tomato-research:90px','--flowers-research:76px'])assert.ok(correction.includes(token),token);
  assert.match(correction,/\.flowers-field\s*\{[^}]*minmax\(0,45fr\) minmax\(0,28fr\) minmax\(300px,27fr\)/);
  assert.match(correction,/\.result-actions button\s*\{[^}]*display:flex[^}]*justify-content:space-between/);
  assert.match(correction,/\.observe-research\s*\{[^}]*overflow:visible/);
});
test('overview working context opens that study archive instead of navigating back to itself',()=>{
  for(const [task,name] of [['tomato','Tomato'],['flowers','Flowers']])assert.deepEqual(shell.workingNavigation({...study,id:'page:/'+task,task,title:name+' study'}),{label:'Open all '+name+' records',path:'/'+task+'/archive'});
});
test('Flowers docket actions stay one-line at full 16px by dropping only decorative arrows',()=>{
  const css=readFileSync(new URL('../src/styles.css',import.meta.url),'utf8');
  const correction=css.slice(css.indexOf('/* Verified live r2'));
  assert.match(correction,/\.flowers-field \.result-actions button\s*\{[^}]*white-space:nowrap[^}]*font-size:16px/);
  assert.match(correction,/\.flowers-field \.result-actions button>span\[aria-hidden=true\]\s*\{display:none\}/);
});
test('Tomato desktop score tracks have equal inner lane budgets, fixed value width and reserved Highest width',()=>{
  const css=readFileSync(new URL('../src/styles.css',import.meta.url),'utf8');
  assert.match(css,/\.joint-observe \.disease-lane:first-child\s*\{border-left-color:transparent\}/);
  assert.match(css,/\.joint-observe \.disease-lane-title\s*\{display:grid;grid-template-columns:24px minmax\(0,1fr\) 7ch/);
  assert.match(css,/\.joint-observe \.disease-lane-score\s*\{[^}]*grid-template-columns:minmax\(0,1fr\) 90px/);
  assert.match(css,/\.joint-observe \.highest-label\s*\{[^}]*width:7ch[^}]*border-bottom:2px solid transparent/);
});
