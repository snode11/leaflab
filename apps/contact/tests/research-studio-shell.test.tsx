import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {registerHooks} from 'node:module';
import {studioWorkspace,studioSections,studioNext,STUDIO_WORKSPACES} from '../src/studio/structure';
import {StudioMap,StudioConclusion,conclusionFindings} from '../src/studio/StudioPages';
import {studioReturns,researchCallers,demoEntry} from '../src/demo-experience/state';
import {EvidenceTableShell} from '../src/demo-experience/Shell';
import {resolveRoute,captureControl,restoreControl} from '../src/navigation';
import * as navigation from '../src/navigation';

test('studio workspace is route-owned, including globally filtered research',()=>{
 assert.equal(studioWorkspace('/flowers/phases/fixed?contrast=c-d'),'flowers');
 assert.equal(studioWorkspace('/research?task=tomato'),'research');
 assert.equal(studioWorkspace('/tomato/live'),'tomato');
 assert.equal(studioWorkspace('/map'),'research');assert.equal(studioWorkspace('/conclusion'),'research');
});
test('all three visible workspaces expose their whole capability set',()=>{
 assert.deepEqual(STUDIO_WORKSPACES.map(item=>item.id),['tomato','flowers','research']);
 const flowers=studioSections('flowers').map(item=>item.path);
 for(const path of ['/flowers','/flowers/foundations','/flowers/phases/fixed','/flowers/phases/adaptive','/flowers/supplement','/flowers/live','/flowers/cases','/flowers/method','/flowers/archive'])assert.ok(flowers.includes(path),path);
 for(const path of ['/tomato/live','/tomato/chapters/application-comparison/outcomes','/tomato','/tomato/method','/tomato/archive'])assert.ok(studioSections('tomato').some(item=>item.path===path),path);
 for(const path of ['/research','/map','/system','/conclusion'])assert.ok(studioSections('research').some(item=>item.path===path),path);
});
test('project and conclusion are real canonical routes and meaningful next questions remain explicit',()=>{
 for(const [route,kind] of [['/map','project'],['/conclusion','conclusion']]){const result=resolveRoute('#'+route+'?task=flowers');assert.equal(result.route,route);assert.equal(result.kind,kind);assert.equal(result.query.size,0);assert.equal(result.scope,'all');}
 assert.equal(studioNext('/tomato/live')?.path,'/tomato/claim-test?case=E02&comparison=crop');
 assert.equal(studioNext('/flowers/phases/fixed?contrast=c-d&mode=control')?.path,'/flowers/phases/adaptive?gate=cost&cost_view=benefit');
 assert.equal(studioNext('/flowers/phases/adaptive')?.path,'/conclusion');
 assert.equal(studioNext('/flowers/supplement')?.path,'/conclusion');
 assert.equal(demoEntry(''),'#/tomato/live');
});
const position=(top:number)=>({top,focus:{id:'control-'+top,receipt:null,label:null,text:'Selected source'}});
test('nested Evidence and Finish returns preserve each exact caller and position, including same-route detours',()=>{
 const inspector='/flowers/live/jobs/'+'a'.repeat(32)+'/inputs',fixed='/flowers/phases/fixed?contrast=c-d&population=exact&seed=43';
 let stack=studioReturns([],{path:inspector,position:position(300)},fixed,{depth:true});
 stack=studioReturns(stack,{path:fixed,position:position(420)},fixed,{depth:true});
 stack=studioReturns(stack,{path:fixed,position:position(480)},'/conclusion',{depth:true});
 assert.equal(stack.length,3);assert.equal(stack.at(-1)?.position?.top,480);
 stack=studioReturns(stack,{path:'/conclusion'},fixed,{restore:true});assert.equal(stack.length,2);
 assert.equal(stack.at(-1)?.position?.top,420);
 stack=studioReturns(stack,{path:fixed},fixed,{restore:true});assert.equal(stack.length,1);
 assert.equal(stack.at(-1)?.path,inspector);assert.equal(stack.at(-1)?.position?.top,300);
 stack=studioReturns(stack,{path:fixed},inspector,{restore:true});assert.equal(stack.length,0);
});
test('ordinary navigation cannot corrupt a research caller inside nested depth, while deliberate leave is explicit',()=>{
 const first='/flowers/phases/fixed?contrast=b-a&population=exact&seed=17',other='/flowers/phases/fixed?contrast=c-d&mode=control';
 let caller={flowersTeaching:first,adaptiveTeaching:first,bridgeAdaptive:'/flowers/phases/adaptive?gate=cost',depthActive:false};
 caller=researchCallers(caller,first,'/flowers/live');
 caller=researchCallers(caller,'/flowers/live',other,{depth:true});
 caller=researchCallers(caller,other,'/flowers/phases/adaptive');assert.equal(caller.flowersTeaching,first);assert.equal(caller.adaptiveTeaching,first);
 const frames=studioReturns([{path:'/flowers/live',position:position(4)}],{path:other},'/tomato/live',{leaveDepth:true});assert.equal(frames.length,0);
 assert.equal(studioReturns([{path:'/flowers/live'}],{path:other},'/research',{restore:true}).length,1,'unrelated restore must not consume the real caller');
});
test('compact studio shell retains navigation, source context, present and finish without a fixed footer',()=>{
 const page=html(<EvidenceTableShell path="/flowers/phases/fixed?contrast=c-d" navigate={()=>{}} returnPath="/flowers/live" footer={<footer>Exact current object</footer>}><h1>Question</h1></EvidenceTableShell>);
 for(const text of ['contact-app evidence-table research-studio','Tomato application','Flowers laboratory','Research','Map','Evidence','Present','Finish demo','Bridge','Saved cases','Method','Return to work','Exact current object'])assert.ok(page.includes(text),text);
 assert.doesNotMatch(page,/class="studio-context-footer"/);assert.doesNotMatch(page,/class="studio-context-row"/);assert.match(page,/href="#\/flowers\/phases\/adaptive"/);assert.ok(!page.includes('legacy=1'));
});
test('project map makes all capabilities reachable without executing or embedding scientific payloads',()=>{
 let calls=0;const page=html(<StudioMap navigate={()=>{calls++;}}/>);
 for(const workspace of STUDIO_WORKSPACES)for(const destination of studioSections(workspace.id))assert.ok(page.includes('#'+destination.path),destination.path);
 assert.match(page,/vision-only/);assert.match(page,/different populations/);assert.equal(calls,0);assert.ok(!page.includes('data_base64'));
});
function studies(){const path='docs/finishing/2026-10-20/evidence-register.json',raw=readFileSync(new URL('../../../'+path,import.meta.url));return {schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,source:{path,bytes:raw.length,sha256:createHash('sha256').update(raw).digest('hex')},register:JSON.parse(raw.toString())};}
test('conclusion is source-checked and keeps three scopes, unvisited markers and resumable session status',()=>{
 const envelope=studies(),before=JSON.stringify(envelope),findings=conclusionFindings(envelope);assert.equal(findings.length,3);
 const page=html(<StudioConclusion navigate={()=>{}} envelope={envelope} visited={['tomato']} resumePath="/flowers/phases/fixed?contrast=c-d&seed=43" session={{fresh:0,retained:1}}/>);
 for(const text of ['133/138','121/138','14 gains','2 losses','6,149','1,020','vision-only','not opened','Resume work','Saved research','retained run'])assert.ok(page.includes(text),text);
 assert.ok(page.includes('contrast=c-d'));assert.equal(JSON.stringify(envelope),before);
 const altered=structuredClone(envelope);altered.register.studies[0].runs[0].metrics.correct++;assert.throws(()=>conclusionFindings(altered));
});
test('missing conclusion source never paints substitute findings and source loading performs no SSR request',()=>{
 const saved=globalThis.fetch;let calls=0;globalThis.fetch=()=>{calls++;throw Error('No request in SSR');};
 try{const page=html(<StudioConclusion navigate={()=>{}} envelope={null} session={{fresh:0,retained:0}}/>);assert.match(page,/source.*unavailable/i);assert.ok(!page.includes('133/138'));assert.match(page,/Resume work/);assert.equal(calls,0);}finally{globalThis.fetch=saved;}
});
test('conclusion result-context counts describe bounded current retention, never lifetime execution totals',()=>{
 const page=html(<StudioConclusion navigate={()=>{}} envelope={null} session={{fresh:1,retained:1}}/>);
 assert.match(page,/Currently held result contexts/);
 assert.match(page,/1 fresh run context/);assert.match(page,/1 retained run context/);
 assert.match(page,/bounded retention/i);assert.match(page,/not lifetime execution totals/i);
 assert.doesNotMatch(page,/completed fresh executions/);
});
test('real App has one connected studio for default and old query links with no legacy-only functionality',async()=>{
 const css=registerHooks({load(url,context,next){return url.endsWith('.css')?{format:'module',source:'',shortCircuit:true}:next(url,context);}});
 const saved=Object.getOwnPropertyDescriptor(globalThis,'window');
 try{const {default:App}=await import('../src/App');for(const search of ['', '?legacy=1']){
  Object.defineProperty(globalThis,'window',{configurable:true,value:{location:{hash:'#/flowers/phases/fixed?contrast=c-d',search,pathname:'/'},history:{replaceState(){}}}});
  const page=html(<App/>);assert.match(page,/contact-app evidence-table research-studio/);assert.match(page,/Tomato application/);assert.match(page,/Flowers laboratory/);assert.ok(!page.includes('study-contents'));
 }}finally{css.deregister();if(saved)Object.defineProperty(globalThis,'window',saved);else Reflect.deleteProperty(globalThis,'window');}
});
test('studio stylesheet reserves four rows, flows when narrow and never imports through SSR components',()=>{
 const css=readFileSync(new URL('../src/studio/studio-shell.css',import.meta.url),'utf8');
 assert.match(css,/grid-template-rows:var\(--studio-header\) var\(--studio-sections\) minmax\(0,1fr\) var\(--studio-footer\)/);
 assert.match(css,/@media\(max-width:760px\),\(max-height:699px\)/);assert.match(css,/\.studio-context-footer/);
 for(const file of ['demo-experience/Shell.tsx','studio/StudioPages.tsx'])assert.doesNotMatch(readFileSync(new URL('../src/'+file,import.meta.url),'utf8'),/import\s+['"][^'"]+\.css['"]/);
});
test('return metadata is immutable/bounded and includes disclosures and nested scroll without raw results',()=>{
 const frame={path:'/flowers/phases/fixed?contrast=c-d',position:{...position(400),details:[true,false],scrolls:[{top:120,left:20}]}};
 const before=JSON.stringify(frame);let stack=studioReturns([] ,frame,'/map',{depth:true});
 for(let i=0;i<25;i++)stack=studioReturns(stack,{path:'/research?q='+i},'/map',{depth:true});
 assert.equal(stack.length,16);assert.equal(JSON.stringify(frame),before);
 const saved=studioReturns([],frame,'/conclusion',{depth:true})[0];assert.deepEqual(saved.position,frame.position);assert.ok(!JSON.stringify(saved).includes('data_base64'));
});
test('global detour controls retain exact focus identity outside the work surface',()=>{
 const page=html(<EvidenceTableShell path="/flowers/phases/fixed" navigate={()=>{}}>Question</EvidenceTableShell>);
 for(const name of ['map','evidence','finish']){
  const id='studio-'+name;assert.ok(page.includes('id="'+id+'"'),id);
  let focused=false;const control={id,getAttribute:()=>null,textContent:name,focus(){focused=true;}};
  const identity=captureControl(control as unknown as HTMLElement);
  assert.equal(restoreControl(identity,{getElementById:(key:string)=>key===id?control:null,querySelectorAll:()=>[]} as unknown as Document),true);
  assert.equal(focused,true);
 }
});
for(const [tag,attribute,text] of [
 ['SUMMARY','','Exact teaching contrasts and source values'],
 ['INPUT','Search retained studies',''],
 ['SELECT','Canonical class','A long list of choices'],
 ['TEXTAREA','Review note',''],
 ['H2','','Exact source evidence'],
])test('focus return discovers the actual '+tag.toLowerCase()+' focusable',()=>{
 const attributes:Record<string,string>={'aria-label':attribute,...(tag==='H2'?{tabindex:'-1'}:{})};let focused=false;
 const target={tagName:tag,id:'',textContent:text,getAttribute:(name:string)=>attributes[name]||null,focus(options:{preventScroll:boolean}){assert.equal(options.preventScroll,true);focused=true;}};
 const identity=captureControl(target as unknown as HTMLElement),selector=tag==='H2'?'main [tabindex]':'main '+tag.toLowerCase();
 const root={getElementById:()=>null,querySelectorAll:(query:string)=>query.split(',').map(value=>value.trim()).includes(selector)?[target]:[]};
 assert.equal(restoreControl(identity,root as unknown as Document),true);assert.equal(focused,true);
});
test('captured focus metadata omits document/container subtree text and bounds fallback control text',()=>{
 for(const tagName of ['BODY','HTML'])assert.equal(captureControl({tagName,id:'large-root',getAttribute:()=>null,get textContent(){throw Error('Document text must not be read');}} as unknown as HTMLElement),undefined);
 const root={tagName:'MAIN',id:'main-workspace',getAttribute:()=>null,get textContent(){throw Error('Stable target text must not be read');}};
 assert.equal(captureControl(root as unknown as HTMLElement)?.text,'');
 assert.equal(captureControl({tagName:'MAIN',id:'',getAttribute:()=>null,get textContent(){throw Error('Unnamed main text must not be read');}} as unknown as HTMLElement),undefined);
 for(const attributes of [{'aria-label':'Search studies'},{'data-receipt-id':'study:flowers_fixed'}]){
  const identity=captureControl({tagName:'BUTTON',id:'',getAttribute:(key:string)=>attributes[key as keyof typeof attributes]||null,get textContent(){throw Error('Named target text must not be read');}} as unknown as HTMLElement);
  assert.ok(identity);assert.equal(identity.text,'');
 }
 const text='Long focusable heading '.repeat(500),identity=captureControl({tagName:'H2',id:'',getAttribute:()=>null,textContent:text} as unknown as HTMLElement);
 assert.ok(identity);assert.ok(identity.text.length<=256);assert.ok(JSON.stringify(identity).length<400);
});
test('unnamed form controls return by their associated label without retaining input values or option lists',()=>{
 for(const tagName of ['INPUT','SELECT','TEXTAREA']){
  let focused=false;const label={childNodes:[] as unknown[]},target={tagName,id:'',labels:[label],getAttribute:()=>null,get textContent(){throw Error('Form contents must not be retained');},get value(){throw Error('Input value must not be retained');},focus(){focused=true;}};
  label.childNodes=[{textContent:'Find a question',contains:()=>false},target];
  const identity=captureControl(target as unknown as HTMLElement);assert.equal(identity?.text,'Find a question');
  assert.equal(restoreControl(identity,{getElementById:()=>null,querySelectorAll:()=>[target]} as unknown as Document),true);assert.equal(focused,true);
 }
});

function historyFixture(path:string){
 type Entry={state:unknown;url:string};
 const entries:Entry[]=[{state:null,url:'/demo#'+path}],listeners=new Map<string,Set<()=>void>>();let index=0;
 const location={pathname:'/demo',search:'',get hash(){return entries[index].url.slice(entries[index].url.indexOf('#'));}};
 const history={scrollRestoration:'auto',get state(){return entries[index].state;},replaceState(state:unknown,_title:string,url?:string|URL|null){entries[index]={state:structuredClone(state),url:url?String(url):entries[index].url};},pushState(state:unknown,_title:string,url?:string|URL|null){entries.splice(index+1);entries.push({state:structuredClone(state),url:String(url)});index++;}};
 const host={history,location,addEventListener(name:string,callback:()=>void){if(!listeners.has(name))listeners.set(name,new Set());listeners.get(name)!.add(callback);},removeEventListener(name:string,callback:()=>void){listeners.get(name)?.delete(callback);}};
 function emit(name:string){for(const callback of listeners.get(name)||[])callback();}
 return {host,entries,back(){assert.ok(index>0);index--;emit('popstate');emit('hashchange');},forward(){assert.ok(index+1<entries.length);index++;emit('popstate');emit('hashchange');},external(path:string){history.pushState(null,'','/demo#'+path);emit('hashchange');},emit};
}
const initialCallers=()=>({flowersTeaching:'/flowers/phases/fixed?contrast=c-d',adaptiveTeaching:'/flowers/phases/fixed?seed=43',bridgeAdaptive:'/flowers/phases/adaptive?gate=cost',depthActive:false});
test('browser Back/Forward restores entry-bound caller frames and positions without duplicate/self returns',()=>{
 const connect=(navigation as any).connectStudioHistory;assert.equal(typeof connect,'function');
 const bridge='/flowers/supplement?view=exploratory&contrast=rel-vm&metric=nll',fixture=historyFixture(bridge);
 let screen={...position(0),documentScroll:{top:885,left:0}},current={path:bridge,frames:[] as Array<{path:string;position?:any}>,callers:initialCallers(),position:screen},arrivals=0;
 const history=connect(()=>({...current,position:screen}),(entry:typeof current)=>{current=entry;screen=entry.position||{...position(0),documentScroll:{top:0,left:0}};arrivals++;},fixture.host);
 const go=(path:string,options:{depth?:boolean;restore?:boolean}={})=>{const target=options.restore?current.frames.at(-1)?.position:undefined,frames=studioReturns(current.frames,{path:current.path,position:screen},path,options);history.push({path,frames,callers:{...current.callers,depthActive:frames.length>0},position:target});};
 assert.equal(fixture.host.history.scrollRestoration,'manual');
 go('/conclusion',{depth:true});screen={...position(0),documentScroll:{top:240,left:0}};
 fixture.back();assert.equal(current.path,bridge);assert.equal(current.frames.length,0);assert.equal(screen.documentScroll.top,885);assert.equal(arrivals,2);
 assert.doesNotMatch(html(<EvidenceTableShell path={current.path} returnPath={current.frames.at(-1)?.path} navigate={()=>{}}>Bridge</EvidenceTableShell>),/Return to work/);
 fixture.forward();assert.equal(current.path,'/conclusion');assert.deepEqual(current.frames.map(frame=>frame.path),[bridge]);assert.equal(screen.documentScroll.top,240);assert.equal(arrivals,3);assert.equal(fixture.entries.length,2);
 fixture.back();go('/conclusion',{depth:true});assert.deepEqual(current.frames.map(frame=>frame.path),[bridge]);go(bridge,{restore:true});assert.equal(current.frames.length,0);assert.equal(screen.documentScroll.top,885);
 fixture.back();assert.equal(current.path,'/conclusion');assert.deepEqual(current.frames.map(frame=>frame.path),[bridge]);fixture.forward();assert.equal(current.frames.length,0);
 assert.equal(current.callers.bridgeAdaptive,'/flowers/phases/adaptive?gate=cost');history.dispose();assert.equal(fixture.host.history.scrollRestoration,'auto');
});
test('same-route history entries keep distinct positions and unowned fragment entries clear stale depth',()=>{
 const connect=(navigation as any).connectStudioHistory;assert.equal(typeof connect,'function');
 const fixture=historyFixture('/flowers/phases/fixed?contrast=c-d');let current={path:'/flowers/phases/fixed?contrast=c-d',frames:[] as Array<{path:string;position?:any}>,callers:initialCallers(),position:position(120)},screen=position(120),arrivals=0;
 const history=connect(()=>({...current,position:screen}),(entry:typeof current)=>{current=entry;screen=entry.position||position(0);arrivals++;},fixture.host);
 history.push({...current,position:position(640)});fixture.back();assert.equal(screen.top,120);fixture.forward();assert.equal(screen.top,640);assert.equal(current.frames.length,0);assert.equal(arrivals,3);
 history.push({path:'/map',frames:[{path:current.path,position:screen}],callers:{...current.callers,depthActive:true}});
 fixture.external('/research?task=tomato');assert.equal(current.frames.length,0);assert.equal(current.callers.depthActive,false);assert.equal(current.path,'/research?task=tomato');
 history.push({...current,path:'/'});fixture.back();fixture.forward();assert.equal(current.path,'/','an owned explicit home entry must not be reinterpreted as a new default visit');
 history.dispose();
});
function positionRoot(mainTop:number,documentTop:number){
 const detail={open:true},region={scrollTop:25,scrollLeft:50},main={scrollTop:mainTop,querySelectorAll(selector:string){return selector==='details'?[detail]:[region];}},scrolling={scrollTop:documentTop,scrollLeft:12};
 const root={activeElement:null,scrollingElement:scrolling,documentElement:scrolling,getElementById:(id:string)=>id==='main-workspace'?main:null,querySelector:()=>null,title:''};
 return {root,main,scrolling,detail,region};
}
test('a question hold captures the visible modal opener instead of the now-hidden Q&A menu action',()=>{
 const fixture=positionRoot(2022,0),opener={tagName:'SUMMARY',id:'studio-more',getAttribute:()=>null,textContent:'More'};
 const saved=navigation.readStudioPosition(fixture.root as unknown as Document,opener as unknown as HTMLElement);
 assert.equal(saved.top,2022);assert.equal(saved.focus?.id,'studio-more');assert.deepEqual(saved.details,[true]);
 const shell=html(<EvidenceTableShell path="/tomato/claim-test?case=E02&comparison=crop&turn=ct-1" navigate={()=>{}}>Question</EvidenceTableShell>);
 assert.match(shell,/<summary id="studio-more">/);
 const source=readFileSync(new URL('../src/demo-experience/Shell.tsx',import.meta.url),'utf8');
 assert.match(source,/onQuestionsOpen\?\.\(opener\.current\)/);
});
test('real position helpers preserve main and document scroll plus disclosures and nested table coordinates',()=>{
 const read=(navigation as any).readStudioPosition,apply=(navigation as any).applyStudioPosition;assert.equal(typeof read,'function');assert.equal(typeof apply,'function');
 for(const [mainTop,documentTop] of [[460,0],[0,920]]){
  const fixture=positionRoot(mainTop,documentTop),saved=read(fixture.root),before=JSON.stringify(saved);
  assert.equal(saved.top,mainTop);assert.deepEqual(saved.documentScroll,{top:documentTop,left:12});
  fixture.main.scrollTop=0;fixture.scrolling.scrollTop=0;fixture.scrolling.scrollLeft=0;fixture.detail.open=false;fixture.region.scrollTop=0;fixture.region.scrollLeft=0;
  assert.equal(apply(saved,fixture.main,fixture.root),true);assert.equal(fixture.main.scrollTop,mainTop);assert.equal(fixture.scrolling.scrollTop,documentTop);assert.equal(fixture.scrolling.scrollLeft,12);assert.equal(fixture.detail.open,true);assert.equal(fixture.region.scrollTop,25);assert.equal(fixture.region.scrollLeft,50);assert.equal(JSON.stringify(saved),before);
 }
 const fixture=positionRoot(0,940);navigation.focusRouteWorkspace('/conclusion','/flowers/supplement',undefined,fixture.root as any);assert.equal(fixture.scrolling.scrollTop,0);
});
test('position restoration opens disclosure layout before scrolling and refuses readiness while coordinates clamp',()=>{
 const apply=(navigation as any).applyStudioPosition;assert.equal(typeof apply,'function');
 let mainTop=0,documentTop=0;const detail={open:false},main={get scrollTop(){return mainTop;},set scrollTop(value:number){mainTop=Math.min(value,detail.open?1000:100);},querySelectorAll:(selector:string)=>selector==='details'?[detail]:[]},scrolling={get scrollTop(){return documentTop;},set scrollTop(value:number){documentTop=Math.min(value,detail.open?1200:100);},scrollLeft:0};
 const saved={top:600,documentScroll:{top:850,left:0},details:[true],scrolls:[]},root={scrollingElement:scrolling,documentElement:scrolling};
 assert.equal(apply(saved,main,root),true);assert.equal(detail.open,true);assert.equal(mainTop,600);assert.equal(documentTop,850);
 detail.open=false;assert.equal(apply({...saved,details:[]},main,root),false,'clamped content must wait for the async layout, not claim restoration');
});
test('actual App wires the tested history and both-scroll position boundaries',()=>{
 const app=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');
 assert.match(app,/connectStudioHistory\(/);assert.match(app,/historyController\.current\?\.push\(/);assert.match(app,/historyController\.current\?\.replacePath\(/);
 assert.match(app,/readStudioPosition\(/);assert.match(app,/applyStudioPosition\(/);
 assert.doesNotMatch(app,/window\.addEventListener\('hashchange',change\)/);
});
test('nested history through Evidence and receipt returns to exact callers before a new deliberate branch',()=>{
 const connect=(navigation as any).connectStudioHistory,root='/flowers/live/jobs/'+'b'.repeat(32)+'/inputs?view=4&class=17',fixture=historyFixture(root);
 let current={path:root,frames:[] as Array<{path:string;position?:any}>,callers:initialCallers(),position:position(300)},screen=position(300);
 const history=connect(()=>({...current,position:screen}),(entry:typeof current)=>{current=entry;screen=entry.position||position(0);},fixture.host);
 const depth=(path:string)=>{const frames=studioReturns(current.frames,{path:current.path,position:screen},path,{depth:true});history.push({path,frames,callers:{...current.callers,depthActive:true}});};
 depth('/conclusion');screen=position(400);depth('/flowers/phases/fixed?contrast=c-d&population=exact&seed=43');screen=position(500);depth('/flowers/records/study%3Aflowers_fixed?contrast=c-d&population=exact&seed=43');
 fixture.back();assert.equal(screen.top,500);assert.deepEqual(current.frames.map(frame=>frame.path),[root,'/conclusion']);fixture.back();assert.equal(screen.top,400);assert.deepEqual(current.frames.map(frame=>frame.path),[root]);fixture.forward();assert.equal(screen.focus?.id,'control-500');assert.equal(current.frames.length,2);
 fixture.back();fixture.back();assert.equal(current.path,root);assert.equal(screen.top,300);assert.equal(current.frames.length,0);
 history.push({path:'/flowers/phases/fixed?contrast=b-a&seed=17',frames:[],callers:{...current.callers,depthActive:false}});assert.equal(current.frames.length,0);assert.equal(current.callers.depthActive,false);history.dispose();
});
for(const [path,origin,task,population] of [
 ['/system','Live context','Operational metadata','Readiness and known attempts · not inference'],
 ['/map','Schematic','Project navigation','Destination map · no scientific measurement'],
 ['/conclusion','Schematic','Separate study scopes','Findings appear only after source validation'],
])test('global working context is honest and source-neutral: '+path,async()=>{
 const css=registerHooks({load(url,context,next){return url.endsWith('.css')?{format:'module',source:'',shortCircuit:true}:next(url,context);}}),saved=Object.getOwnPropertyDescriptor(globalThis,'window');
 try{const {default:App}=await import('../src/App');Object.defineProperty(globalThis,'window',{configurable:true,value:{location:{hash:'#'+path,search:'',pathname:'/'},history:{replaceState(){}}}});
  const page=html(<App/>),footer=page.match(/<footer class="working-strip"[\s\S]*?<\/footer>/)?.[0];assert.ok(footer);assert.ok(footer.includes(origin+' · '+task+' · '+population));assert.doesNotMatch(footer,/Select a source-bound record|source-checked|<img/);assert.equal(resolveRoute(path).scope,'all');
 }finally{css.deregister();if(saved)Object.defineProperty(globalThis,'window',saved);else Reflect.deleteProperty(globalThis,'window');}
});

function layoutRetryFixture(fonts?:{status:string;ready:Promise<unknown>}){
 const frames=new Map<number,FrameRequestCallback>(),timers=new Map<number,()=>void>(),loads=new Set<()=>void>();let sequence=0,observed:MutationObserverInit|undefined,notify:(()=>void)|undefined,disconnected=false;
 class Observer{constructor(callback:()=>void){notify=callback;}observe(_target:unknown,options:MutationObserverInit){observed=options;}disconnect(){disconnected=true;}}
 const main={ownerDocument:{fonts},addEventListener(name:string,callback:()=>void,capture:boolean){assert.equal(name,'load');assert.equal(capture,true);loads.add(callback);},removeEventListener(_name:string,callback:()=>void,capture:boolean){assert.equal(capture,true);loads.delete(callback);}};
 const host={MutationObserver:Observer,requestAnimationFrame(callback:FrameRequestCallback){const id=++sequence;frames.set(id,callback);return id;},cancelAnimationFrame(id:number){frames.delete(id);},setTimeout(callback:()=>void,delay:number){assert.equal(delay,20000);const id=++sequence;timers.set(id,callback);return id;},clearTimeout(id:number){timers.delete(id);}};
 return {main,host,frames,timers,loads,get observed(){return observed;},get disconnected(){return disconnected;},layout(){notify?.();},load(){for(const callback of loads)callback();},paint(){const batch=[...frames];frames.clear();for(const [,callback] of batch)callback(0);},expire(){for(const callback of [...timers.values()])callback();}};
}
test('bounded restoration retries image style/load layout and cleans up without a self-triggered loop',()=>{
 const watch=(navigation as any).watchStudioRestoration;assert.equal(typeof watch,'function');
 const fixture=layoutRetryFixture();let ready=false,calls=0;
 const dispose=watch(fixture.main,()=>{calls++;return ready;},fixture.host);
 assert.equal(fixture.observed?.attributes,true);assert.ok(fixture.observed?.attributeFilter?.includes('style'));assert.equal(fixture.loads.size,1);
 fixture.paint();assert.equal(calls,1);assert.equal(fixture.disconnected,false);
 fixture.layout();fixture.layout();fixture.load();assert.equal(fixture.frames.size,1,'layout notifications coalesce into one frame');
 ready=true;fixture.paint();assert.equal(calls,2);assert.equal(fixture.disconnected,true);assert.equal(fixture.loads.size,0);assert.equal(fixture.frames.size,0);assert.equal(fixture.timers.size,0);
 fixture.layout();fixture.load();fixture.paint();assert.equal(calls,2);dispose();
});
test('restoration makes final placement after pending fonts and cancels scheduled work on timeout/unmount',async()=>{
 const watch=(navigation as any).watchStudioRestoration;assert.equal(typeof watch,'function');
 let resolveFonts!:()=>void;const fixture=layoutRetryFixture({status:'loading',ready:new Promise<void>(resolve=>{resolveFonts=resolve;})});let calls=0;
 watch(fixture.main,()=>{calls++;return true;},fixture.host);fixture.paint();assert.equal(calls,1);assert.equal(fixture.disconnected,false,'pending fonts can still move the document');
 resolveFonts();await Promise.resolve();fixture.paint();assert.equal(calls,2);assert.equal(fixture.disconnected,true);
 for(const reason of ['timeout','unmount']){const pending=layoutRetryFixture();let attempts=0;const dispose=watch(pending.main,()=>{attempts++;return false;},pending.host);if(reason==='timeout')pending.expire();else dispose();pending.paint();pending.layout();assert.equal(attempts,0);assert.equal(pending.disconnected,true);assert.equal(pending.frames.size,0);assert.equal(pending.loads.size,0);assert.equal(pending.timers.size,0);}
});
test('actual App uses the bounded layout-aware restoration boundary',()=>{
 const app=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');assert.match(app,/watchStudioRestoration\(main,restore,undefined,\{onLimited:/);assert.doesNotMatch(app,/new MutationObserver\(/);
});
