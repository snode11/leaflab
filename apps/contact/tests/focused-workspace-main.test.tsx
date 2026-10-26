import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {EvidenceTableShell} from '../src/demo-experience/Shell';
import {captureQuestionHold} from '../src/demo-experience/state';
import {resolveRoute,readStudioPosition,applyStudioPosition,watchStudioRestoration} from '../src/navigation';
import {StudioConclusion} from '../src/studio/StudioPages';
import {OutcomeBoard} from '../src/demo-experience/OutcomeBoard';
import {validateContactDetails} from '../src/evidence/tomato';
import {detailFixture} from './tomato-fixture';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';

const callers={flowersTeaching:'/flowers/phases/fixed',adaptiveTeaching:'/flowers/phases/fixed',bridgeAdaptive:'/flowers/phases/adaptive',depthActive:false};
test('a question hold preserves the closed opening-selection union',()=>{
 const claim={kind:'opening' as const,caseId:'E01' as const,predictFirst:false};
 const hold=captureQuestionHold(undefined,{path:'/tomato/live',label:'Opening E01',position:{top:0},frames:[],callers,claim});
 assert.deepEqual(hold.claim,claim);
 assert.ok(!JSON.stringify(hold).includes('demo_result'));
});
test('saved presentation selectors survive canonical route admission',()=>{
 const route=resolveRoute('#/tomato/claim-test?case=E01&comparison=crop&turn=ct-1&panel=explain&predict=1');
 assert.equal(route.kind,'saved-trial');assert.equal(route.query.get('panel'),'explain');assert.equal(route.query.get('predict'),'1');
});
test('related teaching child retains the parent selector rather than silently dropping it',()=>{
 const route=resolveRoute('#/flowers/phases/fixed?contrast=b-a&case_outcome=regression&case_seed=17&case_record=b-a%3A17%3A4&case_related=c-b%3A17%3A4');
 assert.equal(route.query.get('contrast'),'b-a');assert.equal(route.query.get('case_record'),'b-a:17:4');assert.equal(route.query.get('case_related'),'c-b:17:4');
});
test('the default shell has one header, not competing chapter and fixed working strips',()=>{
 const page=html(<EvidenceTableShell path="/tomato/live" navigate={()=>{}} footer={<p>Current object facts</p>}><h1>Question</h1></EvidenceTableShell>);
 assert.ok(!page.includes('studio-context-footer'));
 assert.ok(!page.includes('studio-context-row'));
 assert.ok(page.includes('Current object facts'));
 for(const text of ['Tomato','Flowers','Research','Finish demo','Explore Tomato'])assert.ok(page.includes(text),text);
});
test('system-reduced motion is labelled as effective system preference, never a contradictory off switch',()=>{
 const previous=Object.getOwnPropertyDescriptor(globalThis,'window');
 Object.defineProperty(globalThis,'window',{configurable:true,value:{matchMedia:()=>({matches:true})}});
 try{
  const page=html(<EvidenceTableShell path="/tomato/live" navigate={()=>{}}>Question</EvidenceTableShell>);
  assert.match(page,/Reduced motion[^<]*system preference/);
  assert.ok(!/Reduce motion <span>Off/.test(page));
 }finally{if(previous)Object.defineProperty(globalThis,'window',previous);else Reflect.deleteProperty(globalThis,'window');}
});
test('the short-desktop masthead has an explicit compact height rather than inherited auto content sizing',()=>{
 const css=readFileSync(new URL('../src/studio/focused-shell.css',import.meta.url),'utf8'),rule=css.match(/\.research-studio\.evidence-workspace \.studio-masthead\.walk-masthead\{([^}]+)\}/)?.[1]||'';
 assert.match(rule,/(?:^|;)height:64px;/);
 const nav=css.match(/\.research-studio\.evidence-workspace \.walk-primary\{([^}]+)\}/)?.[1]||'';assert.match(nav,/grid-row:1/);assert.match(nav,/grid-column:2/);
});
function positionFixture(){
 const node=<T extends Record<string,unknown>,>(key:string,extra:T)=>({id:'',getAttribute:(name:string)=>name==='data-restore-id'?key:null,...extra});
 const a=node('panel:a',{open:true}),b=node('panel:b',{open:false});
 const x=node('scroll:x',{scrollTop:17,scrollLeft:11}),y=node('scroll:y',{scrollTop:3,scrollLeft:4});
 let details=[a,b],regions=[x,y];
 const main={scrollTop:40,querySelectorAll:(selector:string)=>selector==='details'?details:regions};
 const scrolling={scrollTop:0,scrollLeft:0};
 const root={getElementById:()=>main,scrollingElement:scrolling,documentElement:scrolling,activeElement:null};
 return {a,b,x,y,main,root,reorder(){details=[b,a];regions=[y,x];},remove(){details=[node('panel:c',{open:false}),b];}};
}
test('return restores disclosures and nested scroll by stable identity after DOM order changes',()=>{
 const f=positionFixture(),saved=readStudioPosition(f.root as unknown as Document);
 f.reorder();f.a.open=false;f.b.open=false;f.x.scrollTop=0;f.x.scrollLeft=0;f.y.scrollTop=0;f.y.scrollLeft=0;
 assert.equal(applyStudioPosition(saved,f.main as unknown as HTMLElement,f.root as unknown as Document),true);
 assert.equal(f.a.open,true);assert.equal(f.b.open,false);assert.equal(f.x.scrollTop,17);assert.equal(f.x.scrollLeft,11);assert.equal(f.y.scrollTop,3);
});
test('a missing keyed disclosure cannot masquerade as a successful exact restoration',()=>{
 const f=positionFixture(),saved=readStudioPosition(f.root as unknown as Document);f.remove();
 assert.equal(applyStudioPosition(saved,f.main as unknown as HTMLElement,f.root as unknown as Document),false);
});
function restoreFixture(){
 let pending=true,notify=()=>{},disconnected=false,sequence=0,selector='',observed:MutationObserverInit|undefined;
 const frames=new Map<number,FrameRequestCallback>(),timers=new Map<number,{callback:()=>void;delay:number}>(),events=new Map<string,EventListener>();
 const document={fonts:undefined,addEventListener:(name:string,callback:EventListener)=>events.set(name,callback),removeEventListener:(name:string)=>events.delete(name)};
 const main={ownerDocument:document,querySelector:(value:string)=>{selector=value;return pending?{}:null;},addEventListener(){},removeEventListener(){}};
 const host={MutationObserver:class{constructor(callback:()=>void){notify=callback;}observe(_target:unknown,options:MutationObserverInit){observed=options;}disconnect(){disconnected=true;}},requestAnimationFrame(callback:FrameRequestCallback){frames.set(++sequence,callback);return sequence;},cancelAnimationFrame(id:number){frames.delete(id);},setTimeout(callback:()=>void,delay:number){timers.set(++sequence,{callback,delay});return sequence;},clearTimeout(id:number){timers.delete(id);}};
 return {main,host,frames,timers,events,get selector(){return selector;},get observed(){return observed;},get disconnected(){return disconnected;},ready(){pending=false;notify();},paint(){const batch=[...frames.values()];frames.clear();batch.forEach(callback=>callback(0));}};
}
test('return waits for declared saved-view readiness beyond the old 2.5 second limit',()=>{
 const f=restoreFixture();let calls=0;
 watchStudioRestoration(f.main as unknown as HTMLElement,()=>{calls++;return true;},f.host as any);
 assert.ok([...f.timers.values()][0].delay>=15000);f.paint();assert.equal(calls,0);assert.ok(f.selector.includes('data-view-ready'));assert.ok(f.observed?.attributeFilter?.includes('data-view-ready'));
 f.ready();f.paint();assert.equal(calls,1);assert.equal(f.disconnected,true);assert.equal(f.events.size,0);
});
test('an intentional wheel action cancels late return focus/scroll instead of fighting the user',()=>{
 const f=restoreFixture();let calls=0;
 watchStudioRestoration(f.main as unknown as HTMLElement,()=>{calls++;return true;},f.host as any);
 assert.equal(typeof f.events.get('wheel'),'function');
 f.events.get('wheel')!({isTrusted:true} as Event);f.ready();f.paint();assert.equal(calls,0);assert.equal(f.disconnected,true);
});
test('conclusion findings and their visible consequences precede session actions',()=>{
 const file='docs/finishing/2026-10-20/evidence-register.json',bytes=readFileSync(new URL('../../../'+file,import.meta.url));
 const envelope={schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,source:{path:file,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')},register:JSON.parse(bytes.toString())};
 const page=html(<StudioConclusion navigate={()=>{}} envelope={envelope} tomatoReview={null}/>);
 assert.ok(page.indexOf('data-claim-finding')<page.indexOf('claim-finish-actions'));
 assert.ok(page.indexOf('walk-finding-consequence')<page.indexOf('walk-finding-details'));
});
test('historical dot fields are visual context with an explicit accessible group-to-record path',()=>{
 const page=html(<OutcomeBoard route="/tomato/chapters/application-comparison/outcomes" query={new URLSearchParams()} navigate={()=>{}} onReceipt={()=>{}} details={validateContactDetails(detailFixture())} reviewData={null}/>);
 assert.ok(!page.includes('role="listbox"'));assert.ok(!page.includes('role="option"'));
 assert.match(page,/Inspect cases/);assert.match(page,/Both correct/);assert.match(page,/data-audit-mark/);
});
