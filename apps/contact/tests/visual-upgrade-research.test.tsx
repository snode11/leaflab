import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {TeachingScene,AdaptiveScene} from '../src/demo-experience/ResearchScenes';
import {fixedModel,fixedSelectors,validateStudies} from '../src/evidence/data';
import {EffectPlot} from '../src/evidence/components';

const bytes=readFileSync(new URL('../../../docs/finishing/2026-10-20/evidence-register.json',import.meta.url));
const evidence=()=>validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:{path:'docs/finishing/2026-10-20/evidence-register.json',bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')},register:JSON.parse(bytes.toString())});
const props=(query='')=>({route:'/flowers/phases/fixed',query:new URLSearchParams(query),navigate:()=>{},onReceipt:()=>{},presentation:true,envelope:evidence()});
const render=(query='')=>renderToStaticMarkup(createElement(TeachingScene,props(query)));
const plot=(html:string,title:string)=>{const result=html.match(new RegExp('<section class="ev-effects[^\"]*"[^>]*aria-label="'+title+'"[^>]*>[\\s\\S]*?</section>'));assert.ok(result,'Missing plot: '+title);return result[0];};

test('Flowers default separates three fixed-scale endpoint pairs from its frozen paired-effect interval',()=>{
 const html=render(),overview=plot(html,'Paired effect · B−A');
 assert.match(html,/data-teaching-view="overview"/);
 assert.equal((overview.match(/class="ev-effect-row /g)||[]).length,1);
 assert.match(overview,/View-matched.*B−A/);assert.equal((html.match(/data-teaching-seed-pair=/g)||[]).length,3);assert.match(html,/shared 84–94% endpoint ruler/);
 assert.match(overview,/shared axis -1 to 6 pp/);
 assert.match(html,/class="et-interval-family"[^>]*>[^<]*98\.75%[^<]*four prespecified contrasts[^<]*three fitted seeds/);
 assert.match(html,/Inspect pairing control/);assert.match(html,/View teaching helped/);assert.match(render('contrast=c-d'),/Pairing remains unresolved/);
});

test('All four contrasts remain in a native closed disclosure with the same source values and ruler',()=>{
 const html=render(),disclosure=html.match(/<details[^>]*data-teaching-comparisons[^>]*>[\s\S]*?<\/details>/)?.[0];
 assert.ok(disclosure);assert.doesNotMatch(disclosure.split('>')[0],/\bopen/);
 assert.match(disclosure,/<summary[^>]*>All four comparisons/);
 const complete=plot(disclosure,'All four teaching contrasts');
 assert.equal((complete.match(/class="ev-effect-row /g)||[]).length,4);
 assert.match(complete,/shared axis -1 to 6 pp/);
 const m=fixedModel(evidence(),fixedSelectors(new URLSearchParams()));
 for(const r of m.rows){assert.ok(complete.includes(String(r.point)));assert.ok(html.includes(String(r.low)));assert.ok(html.includes(String(r.high)));}
 assert.equal((html.match(/data-teaching-contrast=/g)||[]).length,4);
});

test('Inspect control plots C-D alone on a labelled additional -0.5 to +0.5 pp ruler',()=>{
 const html=render('mode=control&contrast=c-d&population=exact&seed=29&scale=detail&class_id=43');
 const control=plot(html,'Pairing control detail');
 assert.match(html,/data-teaching-view="control"/);
 assert.equal((control.match(/class="ev-effect-row /g)||[]).length,1);
 assert.match(control,/C−D/);assert.match(control,/shared axis -0.5 to 0.5 pp/);
 assert.match(html,/Detail scale: −0\.50 to \+0\.50 percentage points/);
 assert.match(html,/same recorded estimate and interval/);
 assert.match(html,/scrambles only the relative pairings/);assert.match(html,/not equivalence/);
 assert.match(html,/href="#\/flowers\/phases\/fixed\?[^\"]*population=exact[^\"]*mode=effects[^\"]*seed=29[^\"]*scale=overview[^\"]*class_id=43"/);
 assert.match(html,/Back to overview/);
});

test('Control return uses the held exact research caller after a source detour remount',()=>{
 const caller='/flowers/phases/fixed?population=candidate&contrast=c-b&mode=effects&score=accuracy&seed=43&scale=detail&class_id=43';
 const html=renderToStaticMarkup(createElement(TeachingScene,{...props('mode=control&contrast=c-d&population=candidate'),depthReturnPath:caller}));
 const back=html.match(/href="([^"]+)"[^>]*>← Back to overview/)?.[1];
 assert.equal(back,'#'+caller.replaceAll('&','&amp;'));
});

test('Sensitivity and secondary accuracy never inherit the primary interval-family caption',()=>{
 for(const query of ['population=exact','population=candidate','score=accuracy','population=exact&mode=control&contrast=c-d']){
  const html=render(query),caption=html.match(/class="et-interval-family"[^>]*>([^<]*)</)?.[1];
  assert.ok(caption);assert.match(caption,/Descriptive 95%/);assert.doesNotMatch(caption,/98\.75%|Primary/);
  const source=html.match(/id="et-teaching-exact"[\s\S]*?<\/details>/)?.[0]||'';
  assert.doesNotMatch(source,/Primary:|98\.75%/);
  assert.match(html,/not a new replication|not new replication/);
 }
});

test('Absolute-score mode honors the requested seed while preserving all twelve endpoints',()=>{
 const html=render('mode=scores&seed=29&population=exact&score=accuracy'),table=html.match(/data-teaching-scores[^>]*>[\s\S]*?<\/table>/)?.[0]||'';
 assert.match(table,/Seed 29 · absolute endpoint scores/);
 assert.equal((table.match(/data-score-arm=/g)||[]).length,4);
 const m=fixedModel(evidence(),fixedSelectors(new URLSearchParams('mode=scores&seed=29&population=exact&score=accuracy')));
 for(const r of m.scoreRows){assert.ok(table.includes(String(r.accuracy)));assert.ok(table.includes(String(r.macro_recall)));}
 assert.match(html,/All twelve seed \/ arm scores/);assert.match(html,/Seed scores only/);
 assert.match(html,/Endpoint scores have no interval here/);assert.match(html,/three-seed paired differences below, not the selected seed score/);
});

test('Requested advanced contrast stays visible and source/receipt/class capabilities remain immutable',()=>{
 const p=props('population=candidate&contrast=c-b&mode=effects&score=accuracy&seed=43&scale=detail&class_id=43'),before=JSON.stringify(p.envelope);
 const html=renderToStaticMarkup(createElement(TeachingScene,p));
 assert.match(html,/<details[^>]*data-teaching-comparisons[^>]*open/);
 assert.equal((html.match(/data-fixed-class=/g)||[]).length,102);
 assert.match(html,/6,111/);assert.match(html,/Class 43/);assert.match(html,/data-receipt-id="study:flowers_fixed"/);
 assert.match(html,/format=json&amp;study=flowers_fixed/);assert.match(html,/format=csv&amp;study=flowers_fixed/);
 assert.match(html,new RegExp(p.envelope.source.sha256));assert.equal(JSON.stringify(p.envelope),before);
 assert.doesNotMatch(html,/Unsupported selectors were reset/);
});

test('Calm scene uses Flowers artwork and one filled primary action; adaptive keeps all four failures',()=>{
 const html=render();assert.match(html,/Flowers botanical illustration; not a model input/);assert.doesNotMatch(html,/Tomato vine botanical/);
 assert.equal((html.match(/class="primary"/g)||[]).length,1);
 const adaptive=renderToStaticMarkup(createElement(AdaptiveScene,{...props('gate=cost&cost_view=brackets'),route:'/flowers/phases/adaptive'}));
 assert.equal((adaptive.match(/data-adaptive-gate=/g)||[]).length,4);
 assert.equal((adaptive.match(/data-bracket=/g)||[]).length,9);
 assert.equal((adaptive.match(/data-random-continuation=/g)||[]).length,3);
 assert.match(adaptive,/Overall benefit criteria not met/);assert.match(adaptive,/Optional Bridge supplement/);
 assert.equal((adaptive.match(/class="primary"/g)||[]).length,1,'One filled action in the adaptive default composition');
});

test('Research-scene motion is optional and narrow layouts retain readable chart values',()=>{
 const css=readFileSync(new URL('../src/demo-experience/research-scenes.css',import.meta.url),'utf8');
 assert.match(css,/prefers-reduced-motion:\s*reduce/);assert.match(css,/focus-visible/);
 assert.match(css,/\.et-teaching-heading/);assert.match(css,/\.et-control-scale/);
 assert.match(css,/@media\s*\(max-width:\s*639px\)/);assert.match(css,/min-height:\s*44px/);
});

test('Receipt styling wins the inherited important fill on the actual rendered receipt control',()=>{
 const html=render(),receipt=html.match(/<button[^>]*data-receipt-id="study:flowers_fixed"[^>]*>/)?.[0];
 assert.ok(receipt);assert.match(receipt,/class="ev-pull"/);
 const inherited=readFileSync(new URL('../src/evidence/evidence.css',import.meta.url),'utf8');
 assert.match(inherited,/\.ev-pull\{[^}]*background:[^;}]+!important/,'Reproduce the actual cascade source');
 const css=readFileSync(new URL('../src/demo-experience/research-scenes.css',import.meta.url),'utf8');
 const quiet=css.match(/\.evidence-table\s+\.et-research\s+\[data-receipt-id\]\s*\{([^}]+)\}/)?.[1];
 assert.ok(quiet,'A source-identified receipt has its own scoped secondary style');
 assert.match(quiet,/background:\s*transparent\s*!important/);
 assert.match(quiet,/color:\s*var\(--ink\)\s*!important/);
 assert.match(quiet,/border:\s*1px solid var\(--rule\)\s*!important/);
});

const attributes=(tag:string)=>Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(m=>[m[1],m[2]]));
function viewportX(svg:string,x:number,width:number,height:number){
 const a=attributes(svg),[left,,viewWidth,viewHeight]=a.viewBox.split(' ').map(Number);
 if(a.preserveAspectRatio==='none')return (x-left)*width/viewWidth;
 // The SVG default is xMidYMid meet: the case that caused the rendered mismatch.
 const scale=Math.min(width/viewWidth,height/viewHeight);
 return (width-viewWidth*scale)/2+(x-left)*scale;
}
const near=(actual:number,expected:number,context:string)=>assert.ok(Math.abs(actual-expected)<1e-8,context+': '+actual+' ≠ '+expected);

test('Wide and narrow rulers, HTML tick anchors, zero, estimates and intervals share one rendered X transform',()=>{
 const queries=[['','Paired effect · B−A'],['contrast=c-d','View teaching and pairing control'],['mode=control&contrast=c-d','Pairing control detail'],['contrast=c-b','All four teaching contrasts']];
 for(const [query,title] of queries){
  const instrument=plot(render(query),title),axis=instrument.match(/<svg[^>]*class="ev-axis"[^>]*>[\s\S]*?<\/svg>/)?.[0];
  assert.ok(axis);
  const axisAttributes=attributes(axis.split('>')[0]),viewWidth=Number(axisAttributes.viewBox.split(' ')[2]);
  const lines=[...axis.matchAll(/<line\s+[^>]+>/g)].map(m=>attributes(m[0]));
  const [ruler,...ticks]=lines;
  const anchors=[...instrument.matchAll(/<span[^>]*data-axis-role="[^"]+"[^>]*style="[^"]*left:([^%;]+)%/g)].map(m=>Number(m[1])/100);
  assert.equal(ticks.length,anchors.length);
  const rowSvgs=[...instrument.matchAll(/<svg[^>]*aria-hidden="true"[^>]*>[\s\S]*?<\/svg>/g)].map(m=>m[0]);
  const s=fixedSelectors(new URLSearchParams(query));
  const rows=fixedModel(evidence(),s).rows.filter(r=>title==='Paired effect · B−A'?r.id==='b-a':title==='Pairing control detail'?r.id==='c-d':title==='All four teaching contrasts'||['b-a','c-d'].includes(r.id));
  assert.equal(rowSvgs.length,rows.length);
  const domain=title==='Pairing control detail'?[-.5,.5]:[-1,6];
  const sourceX=(value:number)=>Number(ruler.x1)+(value-domain[0])/(domain[1]-domain[0])*(Number(ruler.x2)-Number(ruler.x1));
  for(const width of [137.25,246.5,737.844,1200.875]){
   for(let i=0;i<ticks.length;i++)near(viewportX(axis,Number(ticks[i].x1),width,22),anchors[i]*width,title+' tick at '+width);
   rows.forEach((row,i)=>{
    const svg=rowSvgs[i],zero=attributes(svg.match(/<line[^>]*class="ev-zero"[^>]*>/)![0]),interval=attributes(svg.match(/<line[^>]*class="ev-ci"[^>]*>/)![0]),point=attributes(svg.match(/<circle[^>]*>/)![0]);
    near(viewportX(svg,Number(zero.x1),width,48),viewportX(axis,sourceX(0),width,22),title+' zero at '+width);
    near(viewportX(svg,Number(point.cx),width,48),viewportX(axis,sourceX(row.point),width,22),title+' point at '+width);
    near(viewportX(svg,Number(interval.x1),width,48),viewportX(axis,sourceX(row.low),width,22),title+' lower at '+width);
    near(viewportX(svg,Number(interval.x2),width,48),viewportX(axis,sourceX(row.high),width,22),title+' upper at '+width);
   });
   // Also prove the rule's endpoints use the same percentage positions as the labels.
   near(viewportX(axis,Number(ruler.x1),width,22),Number(ruler.x1)/viewWidth*width,title+' low endpoint at '+width);
   near(viewportX(axis,Number(ruler.x2),width,22),Number(ruler.x2)/viewWidth*width,title+' high endpoint at '+width);
  }
 }
});

test('The affine fix leaves legacy exact and compact SVG aspect behavior unchanged',()=>{
 const row=fixedModel(evidence(),fixedSelectors(new URLSearchParams())).rows[0];
 for(const presentation of ['exact','compact'] as const){
  const html=renderToStaticMarkup(createElement(EffectPlot,{rows:[row],domain:[-1,6],presentation}));
  assert.doesNotMatch(html,/preserveAspectRatio="none"/);
  assert.ok(html.includes(String(row.low)));assert.ok(html.includes(String(row.high)));
 }
});

test('Narrow Flowers art hide outranks the later botanical display without hiding the instrument',()=>{
 const css=readFileSync(new URL('../src/demo-experience/research-scenes.css',import.meta.url),'utf8');
 const botanical=readFileSync(new URL('../src/walk/botanical.css',import.meta.url),'utf8');
 const imports=readFileSync(new URL('../src/main.tsx',import.meta.url),'utf8');
 assert.ok(imports.indexOf('research-scenes.css')<imports.indexOf('walk/botanical.css'));
 assert.match(botanical,/\.walk-botanical\{[^}]*display:grid/,'Reproduce the later competing display rule');
 const start=css.indexOf('@media(max-width:639px){'),end=css.indexOf('@media(prefers-reduced-motion:',start);
 assert.ok(start>=0&&end>start);
 const narrow=css.slice(start,end),hide=narrow.match(/\.evidence-table\s+\.et-teaching\s+\.et-teaching-art\s*\{([^}]+)\}/)?.[1];
 assert.ok(hide,'The narrow rule needs higher specificity than the later one-class botanical rule');
 assert.match(hide,/display:\s*none/);
 assert.doesNotMatch(css.slice(0,start),/\.et-teaching-art\s*\{[^}]*display:\s*none/,'Do not remove desktop Flowers artwork');
 assert.match(render(),/<figure class="walk-botanical walk-botanical-flowers et-teaching-art"/);
 assert.match(render(),/Illustration · not a model input/);
 assert.doesNotMatch(narrow,/\.et-(?:flowers-instrument|control-chart|scientific-scope)\s*\{[^}]*display:\s*none/);
});
