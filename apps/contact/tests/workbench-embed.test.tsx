import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {registerHooks} from 'node:module';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {workbenchEnabled,workbenchEntry,savedEvidencePath,connectWorkbenchEvidence,WorkbenchEvidenceFrame} from '../src/workbench-embed';
import {resolveRoute} from '../src/navigation';
import {LightTable,createLightTableStore} from '../src/light-table/LightTable';

// Generated hosts and markup only: no browser, native service or scientific run.
function host(search='?workbench=1'){
 const messages:{message:unknown;origin:string}[]=[],listeners=new Set<(event:MessageEvent)=>void>();
 const parent={postMessage(message:unknown,origin:string){messages.push({message,origin});}};
 const value={location:{origin:'http://127.0.0.1:64834',search},parent,
  addEventListener(type:string,listener:(event:MessageEvent)=>void){assert.equal(type,'message');listeners.add(listener);},
  removeEventListener(type:string,listener:(event:MessageEvent)=>void){assert.equal(type,'message');listeners.delete(listener);}};
 const deliver=(data:unknown,source:unknown=parent,origin=value.location.origin)=>{for(const listener of listeners)listener({data,source,origin} as MessageEvent);};
 return {value:value as unknown as Window,parent,messages,listeners,deliver};
}

test('embedded UI requires exactly one explicit outer query value; no mode is inferred',()=>{
 assert.equal(workbenchEnabled('?workbench=1'),true);
 assert.equal(workbenchEnabled('?other=ok&workbench=1'),true);
 for(const search of ['', '?workbench=0','?workbench=true','?mode=embed','?workbench=1&workbench=0'])assert.equal(workbenchEnabled(search),false,search);
 assert.equal(workbenchEntry('#/flowers/phases/fixed?contrast=c-d',''),'#/flowers/phases/fixed?contrast=c-d');
 assert.equal(workbenchEntry('#/tomato/live',''),'#/tomato/live');
 assert.equal(workbenchEntry('#/tomato/live','?workbench=1'),'#/research');
 assert.equal(workbenchEntry('#/tomato/light-table?tool=flowers','?workbench=1'),'#/tomato/light-table?tool=flowers');
});

test('all retained workbench tools and source-record returns are admitted with exact selectors',()=>{
 const paths=['/research','/research?task=historical&q=failed','/tomato','/flowers',
  '/tomato/context-trial?case=05&background=original','/tomato/light-table?tool=surroundings',
  '/tomato/light-table?tool=flowers','/tomato/light-table?tool=teaching','/tomato/light-table?tool=microscope',
  '/tomato/chapters/application-comparison/outcomes?outcome=both-wrong&seed=17',
  '/tomato/public-check?case=3','/flowers/phases/fixed?contrast=c-d&mode=control&class_id=20',
  '/flowers/phases/adaptive?gate=cost','/flowers/supplement?metric=nll','/flowers/cases/correction-685',
  '/flowers/method?context=fixed&arm=b&layer=training','/tomato/method?layer=deployment',
  '/flowers/archive','/research/stages/flowers_fixed',
  '/flowers/records/study%3Aflowers_fixed?contrast=c-d&seed=43',
  '/record/tomato-record%3Atest_source'];
 for(const path of paths)assert.equal(savedEvidencePath(path),resolveRoute(path).path,path);
 assert.equal(resolveRoute(savedEvidencePath('/tomato/light-table?tool=flowers')!).scope,'flowers');
 assert.equal(resolveRoute(savedEvidencePath('/tomato/light-table?tool=teaching')!).scope,'flowers');
});

test('route authority refuses native, command, arbitrary, malformed and oversized targets',()=>{
 for(const value of [null,{},'/tomato/live','/flowers/live','/tomato/guide','/flowers/guide','/tomato/challenge','/system',
  '/flowers/live/jobs/'+'a'.repeat(32),'/record/job%3A'+'a'.repeat(32),'/api/commands',
  '/tomato/light-table?tool=run','/tomato/light-table?tool=flowers&tool=teaching',
  '//elsewhere/path','https://elsewhere/research','/research#run','/research\\run','/research?x=%0a',
  '/research?x=%zz','/research?x='+ 'x'.repeat(2048),'/unknown'])assert.equal(savedEvidencePath(value),undefined,String(value));
 assert.equal(savedEvidencePath('/research?token=do-not-retain'),'/research');
});

test('only the exact same-origin parent can request a saved navigation; messages cannot execute',()=>{
 const h=host(),paths:string[]=[],bridge=connectWorkbenchEvidence(h.value,path=>paths.push(path),'/research');
 const data={type:'leaflab:evidence-navigate',path:'/flowers/phases/fixed?contrast=c-d'};
 h.deliver(data,{},h.value.location.origin);h.deliver(data,h.parent,'https://elsewhere');
 h.deliver({...data,path:'/tomato/live'});h.deliver({...data,type:'leaflab:run'});
 h.deliver({...data,command:'run'});h.deliver(null);h.deliver([]);
 assert.deepEqual(paths,[]);
 h.deliver(data);h.deliver({type:'leaflab:evidence-navigate',path:'/tomato/light-table?tool=flowers'});
 assert.deepEqual(paths,[data.path,'/tomato/light-table?tool=flowers']);
 bridge.dispose();h.deliver(data);assert.equal(paths.length,2);assert.equal(h.listeners.size,0);
});

test('ready, route and explicit return use the exact origin, with no initial navigation or wildcard',()=>{
 const h=host(),paths:string[]=[],bridge=connectWorkbenchEvidence(h.value,path=>paths.push(path),'/tomato/light-table?tool=surroundings');
 assert.deepEqual(paths,[]);
 bridge.route('/flowers/phases/fixed?contrast=b-a');bridge.route('/tomato/live');bridge.returnToWorkbench();
 assert.deepEqual(h.messages.map(item=>item.message),[
  {type:'leaflab:evidence-ready',path:'/tomato/light-table?tool=surroundings'},
  {type:'leaflab:evidence-route',path:'/flowers/phases/fixed?contrast=b-a'},
  {type:'leaflab:evidence-return'}]);
 assert.ok(h.messages.every(item=>item.origin===h.value.location.origin));
 bridge.dispose();bridge.route('/research');bridge.returnToWorkbench();assert.equal(h.messages.length,3);
});

test('standalone and an explicit top-level query never connect to themselves or infer a parent mode',()=>{
 const h=host(''),paths:string[]=[],bridge=connectWorkbenchEvidence(h.value,path=>paths.push(path),'/research');
 h.deliver({type:'leaflab:evidence-navigate',path:'/research'});bridge.route('/research');bridge.returnToWorkbench();bridge.dispose();
 assert.deepEqual(paths,[]);assert.equal(h.listeners.size,0);assert.deepEqual(h.messages,[]);
 const top=host();Object.assign(top.value,{parent:top.value});
 const disconnected=connectWorkbenchEvidence(top.value,()=>assert.fail('no self-navigation'),'/research');
 disconnected.returnToWorkbench();assert.deepEqual(top.messages,[]);assert.equal(top.listeners.size,0);
});

test('every accepted parent navigation acknowledges even the already-current retained path',()=>{
 const h=host(),path='/tomato/light-table?tool=flowers',paths:string[]=[];
 const bridge=connectWorkbenchEvidence(h.value,value=>paths.push(value),path);
 h.deliver({type:'leaflab:evidence-navigate',path});h.deliver({type:'leaflab:evidence-navigate',path});
 assert.deepEqual(paths,[],'same-page acknowledgement must not disturb the held view');
 assert.deepEqual(h.messages.slice(1).map(item=>item.message),[
  {type:'leaflab:evidence-route',path},{type:'leaflab:evidence-route',path}]);
 bridge.dispose();
});

test('motion messages require the same exact parent/origin and exact boolean, and never navigate',()=>{
 const h=host(),motion:boolean[]=[],paths:string[]=[];
 const bridge=connectWorkbenchEvidence(h.value,path=>paths.push(path),'/research',value=>motion.push(value));
 const message={type:'leaflab:evidence-motion',reduced:true};
 h.deliver(message,{});h.deliver(message,h.parent,'https://elsewhere');
 h.deliver({...message,reduced:'true'});h.deliver({...message,path:'/tomato/live'});
 assert.deepEqual(motion,[]);
 h.deliver(message);h.deliver({...message,reduced:false});
 assert.deepEqual(motion,[true,false]);assert.deepEqual(paths,[]);
 bridge.dispose();h.deliver(message);assert.deepEqual(motion,[true,false]);
 const store=createLightTableStore(),before=JSON.stringify(store.getSnapshot());
 const page=html(<LightTable store={store} tool="teaching" navigate={()=>{}} embedded embeddedReducedMotion/>);
 assert.match(page,/data-reduce-motion="true"/);assert.equal(JSON.stringify(store.getSnapshot()),before);
 const frame=html(WorkbenchEvidenceFrame({children:'Retained result',onReturn(){},navigate(){},reducedMotion:true}));
 assert.match(frame,/data-reduce-motion="true"/);
 const css=readFileSync(new URL('../src/workbench-embed.css',import.meta.url),'utf8');
 assert.match(css,/workbench-evidence\[data-reduce-motion=true\][^{]*\{[^}]*animation:none/);
});

test('embedded frame retains real heading/scope/source and exact internal return without the global shell',()=>{
 const calls:string[]=[],element=WorkbenchEvidenceFrame({children:<section><h1>Control remains unresolved</h1><p>Official test · 6,149 photographs · not equivalence</p><a href="/api/completed-studies/export">Source export</a></section>,
  onReturn:()=>calls.push('workbench'),returnPath:'/flowers/phases/fixed?contrast=c-d&seed=43',navigate:path=>calls.push(path)});
 const page=html(element);
 for(const text of ['Control remains unresolved','6,149','not equivalence','Source export','Return to image workbench','Return to exact research view','main-workspace'])assert.ok(page.includes(text),text);
 for(const text of ['studio-masthead','walk-primary','working-strip','Open the connected demo'])assert.ok(!page.includes(text),text);
 assert.deepEqual(calls,[]);
 const frame:React.ReactElement<React.PropsWithChildren<{className:string}>>=element;
 const context=React.Children.toArray(frame.props.children)[0] as React.ReactElement<{children:React.ReactNode}>;
 const actions=React.Children.toArray(context.props.children)[1] as React.ReactElement<{children:React.ReactNode}>;
 const [internal,back]=React.Children.toArray(actions.props.children) as React.ReactElement<{onClick:()=>void}>[];
 internal.props.onClick();back.props.onClick();
 assert.deepEqual(calls,['/flowers/phases/fixed?contrast=c-d&seed=43','workbench']);
 const source=readFileSync(new URL('../src/workbench-embed.ts',import.meta.url),'utf8');
 assert.doesNotMatch(source,/LiveSession|\.submit\(|fetch\(|XMLHttpRequest|method:\s*['"]POST|createApi|new WebSocket/);
});

test('embedded Light Table omits duplicate masthead/settings/steps but keeps scope, notes and exports',()=>{
 const store=createLightTableStore(),render=(embedded:boolean)=>html(<LightTable store={store} tool="flowers" navigate={()=>{}} embedded={embedded}/>);
 const standalone=render(false),embedded=render(true);
 assert.match(standalone,/lt-masthead/);assert.match(standalone,/Three connected demonstration steps/);assert.match(standalone,/lt-setting-bar/);
 for(const text of ['lt-masthead','Three connected demonstration steps','lt-setting-bar','lt-menu'])assert.ok(!embedded.includes(text),text);
 for(const text of ['Flowers · same compact student','Open observations','Observation trail','Export observation notebook','all three fitted seeds','not field reliability'])assert.ok(embedded.includes(text),text);
 const css=readFileSync(new URL('../src/workbench-embed.css',import.meta.url),'utf8');
 assert.match(css,/\.workbench-evidence/);assert.doesNotMatch(css,/display:\s*none/);
});

test('embedded skip link is viewport-anchored offscreen until keyboard focus',()=>{
 const css=readFileSync(new URL('../src/workbench-embed.css',import.meta.url),'utf8');
 const hidden=css.match(/\.workbench-evidence \.light-table \.lt-skip\{([^}]+)\}/)?.[1]||'';
 const focused=css.match(/\.workbench-evidence \.light-table \.lt-skip:focus-visible\{([^}]+)\}/)?.[1]||'';
 assert.match(hidden,/position:fixed/);assert.match(hidden,/top:-100px/);assert.match(hidden,/transform:none/);
 assert.match(focused,/top:8px/);
 const page=html(<LightTable store={createLightTableStore()} tool="flowers" navigate={()=>{}} embedded/>);
 assert.match(page,/class="lt-skip" href="#main-workspace"/);assert.match(page,/Skip to instrument/);
});

test('embedded terracotta actions override the broad pale hover with readable paired colours',()=>{
 const css=readFileSync(new URL('../src/workbench-embed.css',import.meta.url),'utf8');
 const selector='.workbench-evidence .light-table :is([data-flowers-observe],.sur-keep,.mm-keep,.ltt-continue):hover:not(:disabled)';
 const rule=css.split(selector+'{')[1]?.split('}')[0]||'';
 const background=rule.match(/(?:^|;)background:(#[\da-f]{6})(?:;|$)/)?.[1];
 const foreground=rule.match(/(?:^|;)color:(#[\da-f]{6})(?:;|$)/)?.[1];
 assert.ok(background&&foreground,'embedded hover must bind both fill and text, not inherit a pale global fill');
 const luminance=(hex:string)=>{
  const channels=[1,3,5].map(offset=>parseInt(hex.slice(offset,offset+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
  return .2126*channels[0]+.7152*channels[1]+.0722*channels[2];
 };
 const values=[luminance(background),luminance(foreground)].sort((a,b)=>b-a);
 assert.ok((values[0]+.05)/(values[1]+.05)>=4.5,'normal-size action text needs at least 4.5:1 contrast');
});

test('App opts into the reduced frame only for workbench=1 and preserves the standalone shell',async()=>{
 const css=registerHooks({load(url,context,next){return url.endsWith('.css')?{format:'module',source:'',shortCircuit:true}:next(url,context);}});
 const saved=Object.getOwnPropertyDescriptor(globalThis,'window');
 try{
  const {default:App}=await import('../src/App');
  for(const search of ['', '?workbench=1']){
   Object.defineProperty(globalThis,'window',{configurable:true,value:{location:{hash:'#/flowers/phases/fixed?contrast=c-d',search,pathname:'/contact/'},history:{replaceState(){}}}});
   const page=html(<App/>);
   if(search){assert.match(page,/workbench-evidence/);assert.doesNotMatch(page,/studio-masthead|working-strip|lt-rejoin-banner/);assert.match(page,/Return to image workbench/);}
   else{assert.match(page,/studio-masthead/);assert.doesNotMatch(page,/workbench-evidence/);}
  }
  Object.defineProperty(globalThis,'window',{configurable:true,value:{location:{hash:'#/tomato/light-table?tool=flowers',search:'?workbench=1',pathname:'/contact/'},history:{replaceState(){}}}});
  const lightTable=html(<App/>);assert.match(lightTable,/data-lab-tool="flowers"/);
  assert.match(lightTable,/Flowers · same compact student/);assert.doesNotMatch(lightTable,/lt-masthead|Three connected demonstration steps|lt-setting-bar/);
  const app=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');
  assert.match(app,/if\(embedded\)return;void session\.check\(\)/);
  assert.match(app,/if\(!embedded\)void experiment\.check\(\)/);
  assert.equal((app.match(/new LiveSession\(/g)||[]).length,1);
  assert.equal((app.match(/useState\(createLightTableStore\)/g)||[]).length,1);
 }finally{css.deregister();if(saved)Object.defineProperty(globalThis,'window',saved);else Reflect.deleteProperty(globalThis,'window');}
});
