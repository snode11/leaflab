import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import * as shell from '../src/StudyShell';
const {StudyShell}=shell;
import {readFileSync} from 'node:fs';

const chapters=[{id:'reference',study:'tomato' as const,title:'Reference comparisons',path:'/tomato/chapters/reference-comparisons',recordIds:['a','b','c']}];
const base={route:'/tomato',title:'Tomato study',navigate:()=>{},reduced:false,onReduced:()=>{},compact:false,onCompact:()=>{},chapters};
test('home shell has no study rail, old task/mode tabs or leftover context strip',()=>{
  const page=html(<StudyShell {...base} route="/" title="Research home"><h1>Project question</h1></StudyShell>);
  assert.match(page,/home-shell/);assert.ok(!page.includes('study-contents'));assert.ok(!page.includes('working-strip'));
  assert.ok(!page.includes('Research task'));assert.ok(!page.includes('Working mode'));assert.match(page,/href="#\/"/);
});
test('study contents distinguish Research from Tools and never map a peer study counterpart',()=>{
  const page=html(<StudyShell {...base} study="tomato"><h1>Tomato study</h1></StudyShell>);
  for(const text of ['Research','Tools','Reference comparisons','3 retained records','Live leaf bench','Study archive','All studies'])assert.ok(page.includes(text),text);
  assert.ok(!page.includes('Observe'));assert.ok(!page.includes('Working mode'));assert.ok(!page.includes('Open Flowers'));
  assert.match(page,/href="#\/tomato\/method"/);assert.match(page,/aria-current="page"/);
});
test('Flowers tools keep captured inputs contextual and collapse is explicitly labelled',()=>{
  const page=html(<StudyShell {...base} study="flowers" route="/flowers/live" compact><h1>Specimen</h1></StudyShell>);
  assert.match(page,/data-contents="compact"/);assert.match(page,/aria-label="Expand study contents"/);
  assert.match(page,/Saved cases/);assert.ok(!page.includes('href="#/flowers/inputs"'));assert.ok(!page.includes('Live leaf bench'));
});
test('study frame owns revised geometry and home removes the study rows entirely',()=>{
  const css=readFileSync(new URL('../src/styles.css',import.meta.url),'utf8');
  for(const token of ['--study-header:60px','--contents-width:192px','--study-context:56px','--contents-width:208px','--study-context:64px'])assert.ok(css.includes(token),token);
  assert.match(css,/\.study-first\[data-contents=compact\]\s*\{[^}]*--contents-width:56px/);
  assert.match(css,/\.study-first\.home-shell\s*\{[^}]*grid-template-columns:minmax\(0,1fr\)[^}]*grid-template-rows:var\(--study-header\) minmax\(0,1fr\)/);
  assert.match(css,/@media\(max-width:1099px\)/);assert.match(css,/\.contents-mobile-toggle/);
});
test('hub contents default expanded without discarding an explicit per-study choice',()=>{
  const compact=(shell as any).contentsCompact;
  assert.equal(typeof compact,'function');assert.equal(compact('overview'),false);assert.equal(compact('chapter'),false);
  assert.equal(compact('live'),true);assert.equal(compact('overview',true),true);assert.equal(compact('live',false),false);
});
test('mobile disclosure Escape restores the visible invoking control, not a hidden desktop toggle',()=>{
  const source=readFileSync(new URL('../src/StudyShell.tsx',import.meta.url),'utf8');
  assert.match(source,/ref=\{mobileToggle\} className="contents-mobile-toggle"/);
  assert.match(source,/function close\(\)\{setDrawer\(false\);mobileToggle.current\?\.focus\(\)/);
});
test('compact Flowers phase masthead names its actual formal question, not a generic instrument',()=>{
  for(const [route,label] of [['/flowers/phases/fixed','Phase I · Fixed teaching'],['/flowers/phases/adaptive','Phase II · Adaptive teaching']]){
    const page=html(<StudyShell {...base} study="flowers" route={route} title="Generic instrument · CONTACT" compact><h1>Question</h1></StudyShell>);
    const masthead=page.match(/<header class="study-masthead">([\s\S]*?)<\/header>/)?.[1]||'';
    assert.ok(masthead.includes(label),label);assert.ok(!masthead.includes('Generic instrument'));
  }
});
