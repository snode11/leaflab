import test from 'node:test';import assert from 'node:assert/strict';
import {SCENES,readPageMemory} from '../demo-model.mjs';
import {installNativeNavigation} from '../demo.mjs';

function fixture({locked=false,engine='story'}={}){
 const savedGlobals=new Map();for(const key of ['window','document','location','sessionStorage','history','setInterval'])savedGlobals.set(key,Object.getOwnPropertyDescriptor(globalThis,key));
 const bodyClasses=new Set(),rootClasses=new Set();
 const attrs=()=>{const map=new Map();return {dataset:{},hidden:false,disabled:false,inert:false,scrollIntoView(){},focus(){},setAttribute:(k,v)=>map.set(k,v),getAttribute:k=>map.get(k),removeAttribute:k=>map.delete(k),classList:{add(){},toggle(){}}};};
 const nodes=new Map(),get=s=>{if(!nodes.has(s))nodes.set(s,attrs());return nodes.get(s);};
 const taskButtons=['tomato','flowers'].map(task=>({...attrs(),dataset:{workspace:task}})),viewButtons=Object.keys(SCENES).map(scene=>({...attrs(),dataset:{scene,viewTask:SCENES[scene].task}}));
 const headerEvents=new Map();
 const header={...attrs(),innerHTML:'',querySelector:get,querySelectorAll:s=>s==='button[data-workspace]'?taskButtons:s==='button[data-scene]'?viewButtons:[...taskButtons,...viewButtons],addEventListener(name,handler){headerEvents.set(name,handler);},contains:()=>false,after(){}};
 const events=new Map(),created=[];
 const doc={documentElement:{dataset:{},classList:{add(){},toggle(name,on){if(on)rootClasses.add(name);else rootClasses.delete(name);}},style:{setProperty(){}}},body:{...attrs(),classList:{add(){},toggle(name,on){if(on)bodyClasses.add(name);else bodyClasses.delete(name);}},prepend(){}},head:{append(){}},createElement:t=>{created.push(t);return t==='header'?header:t==='section'?{...attrs(),querySelector:get}:attrs();},querySelector:s=>s==='#native-navigation'?null:['#app','main','#export','.source-picker','#source-select','#experiment-file','#motion,[data-action="motion"]'].includes(s)?get(s):null,querySelectorAll:()=>[],addEventListener(name,handler){if(!events.has(name))events.set(name,[]);events.get(name).push(handler);}};
 const loc={port:'999',origin:'http://127.0.0.1:999',hash:engine==='lab'?'#paint':'#tomato',assign(url){this.assigned=url;}},storage=new Map();
 const memory=readPageMemory(null);memory.tomato={task:'tomato',caseId:'T013',view:2};storage.set('leaflab.native-pages.999',JSON.stringify(memory));
 const win={addEventListener(){}};win.top=win;
 Object.assign(globalThis,{window:win,document:doc,location:loc,sessionStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},history:{replaceState(a,b,hash){loc.hash=hash;}},setInterval:()=>0});
 let context=engine==='lab'?{task:'flowers',scene:'lab',caseId:'flowers-74',sourceHash:'a'.repeat(64),verified:true,tool:'bench',locked}:{task:'tomato',scene:'tomato',caseId:'T013',view:0,locked};const requests=[];
 const bridge={getContext:()=>({...context}),async open(request){requests.push(request);context={...context,scene:request.scene,view:request.view??context.view};}};
 return {bridge,requests,loc,nodes,header,headerEvents,taskButtons,storage,bodyClasses,rootClasses,events,created,nativeExport:get('#export'),getContext:()=>context,cleanup(){for(const [key,descriptor]of savedGlobals){if(descriptor)Object.defineProperty(globalThis,key,descriptor);else delete globalThis[key];}}};
}
test('Flowers is the only primary workspace while the previous Tomato task lives under More',async()=>{
 const f=fixture({engine:'lab'});f.loc.hash='#bench';
 try{
  await installNativeNavigation({engine:'lab',bridge:f.bridge});
  const primary=f.header.innerHTML.match(/<nav class="demo-workspaces"[^>]*>([\s\S]*?)<\/nav>/)?.[1]||'';
  const more=f.header.innerHTML.match(/<details id="demo-more">([\s\S]*?)<\/details>/)?.[1]||'';
  assert.match(primary,/data-workspace="flowers"/);assert.doesNotMatch(primary,/Tomato|data-workspace="tomato"/);
  assert.match(primary,/A17 \+ B17 · frozen students/);
  assert.match(more,/data-workspace="tomato">Tomato<span>Previous leaf-recognition task<\/span>/);
  for(const label of ['Image experiments','Compare changes','Inside the answer'])assert.ok(f.header.innerHTML.includes(label),label);
  for(const scene of ['flowers','branches','study','mixer'])assert.ok(more.includes('data-scene="'+scene+'"'),scene);
  assert.ok(more.includes('id="demo-export"'));
 }finally{f.cleanup();}
});
test('the Flowers caption is a return destination on Tomato and identifies students only on Flowers',async()=>{
 const f=fixture();Object.assign(f.getContext(),{mode:'native',execution:'idle'});
 try{
  await installNativeNavigation({engine:'story',bridge:f.bridge});
  const caption=f.header.querySelector('button[data-workspace="flowers"] span');
  caption.textContent??=f.header.innerHTML.match(/data-workspace="flowers">Flowers<span>([^<]*)<\/span>/)?.[1];
  assert.equal(caption.textContent,'Return to Flowers presentation');
  assert.match(f.nodes.get('#demo-mode').textContent,/Tomato Compact/);
  const before=f.requests.length;
  Object.assign(f.getContext(),{task:'flowers',scene:'flowers',caseId:'flowers-74',mode:'saved'});
  window.LEAFLAB_NATIVE_NAV.refresh();
  assert.equal(caption.textContent,'A17 + B17 · frozen students');
  Object.assign(f.getContext(),{task:'tomato',scene:'tomato-evidence',caseId:'T013'});
  window.LEAFLAB_NATIVE_NAV.refresh();
  assert.equal(caption.textContent,'Return to Flowers presentation');
  assert.equal(f.requests.length,before,'Caption updates do not open an engine or run a model');
 }finally{f.cleanup();}
});
test('choosing the previous Tomato task closes More and retains the exact Flowers work without model dispatch',async()=>{
 const f=fixture({engine:'lab'}),draft={bounds:[20,30,140,180]},completed={id:'b'.repeat(32),status:'completed'};
 Object.assign(f.getContext(),{caseId:'reference-4103',sourceHash:'c'.repeat(64),tool:'paint',draft,completed,selected:completed.id});
 try{
  await installNativeNavigation({engine:'lab',bridge:f.bridge});
  const before=f.requests.length,button=f.taskButtons.find(b=>b.dataset.workspace==='tomato');f.header.querySelector('#demo-more').open=true;
  f.headerEvents.get('click')({target:{closest:selector=>selector==='button[data-workspace]'?button:null}});
  await Promise.resolve();await Promise.resolve();
  assert.equal(f.nodes.get('#demo-more').open,false);
  assert.equal(f.loc.assigned,'/demo-presenter/#tomato');assert.equal(f.requests.length,before);
  const memory=window.LEAFLAB_NATIVE_NAV.getMemory();
  assert.deepEqual(memory.lab,{task:'flowers',caseId:'reference-4103',sourceHash:'c'.repeat(64),tool:'paint'});
  assert.deepEqual(memory.handoff,{scene:'tomato',view:2});
  assert.equal(f.getContext().draft,draft);assert.equal(f.getContext().completed,completed);assert.equal(f.getContext().selected,completed.id);
 }finally{f.cleanup();}
});
test('arrival restores the remembered Tomato view before recording the fresh engine default',async()=>{
 const f=fixture();try{await installNativeNavigation({engine:'story',bridge:f.bridge});assert.equal(f.requests[0].view,2);assert.equal(f.getContext().view,2);}finally{f.cleanup();}
});
test('native Tomato header shows real execution status and its source control opens only the current file chooser',async()=>{
 const f=fixture();Object.assign(f.getContext(),{mode:'native',execution:'idle',ready:true,sourceHash:'b'.repeat(64),models:[{name:'Tomato Compact · three classes',available:true}]});let picks=0;document.querySelector('#experiment-file').click=()=>picks++;
 try{
  await installNativeNavigation({engine:'story',bridge:f.bridge});assert.equal(f.requests[0].view,0);
  assert.match(f.nodes.get('#demo-mode').textContent,/Tomato Compact.*CPU/);assert.doesNotMatch(f.nodes.get('#demo-mode').textContent,/Saved Tomato/);
  const before=f.requests.length;assert.equal(f.nodes.get('#demo-source').disabled,false);f.nodes.get('#demo-source').onclick();assert.equal(picks,1);assert.equal(f.requests.length,before);
  Object.assign(f.getContext(),{execution:'running',locked:true});window.LEAFLAB_NATIVE_NAV.refresh();assert.match(f.nodes.get('#demo-mode').textContent,/Processing/);
  Object.assign(f.getContext(),{execution:'uncertain'});window.LEAFLAB_NATIVE_NAV.refresh();assert.match(f.nodes.get('#demo-mode').textContent,/Recover|recovery/);
  Object.assign(f.getContext(),{mode:'saved',execution:'idle',locked:false});window.LEAFLAB_NATIVE_NAV.refresh();assert.match(f.nodes.get('#demo-mode').textContent,/Saved Tomato/);
 }finally{f.cleanup();}
});
test('an accepted owner cannot navigate away and remains accessible for recovery',async()=>{
 const f=fixture({locked:true});try{await installNativeNavigation({engine:'story',bridge:f.bridge});assert.deepEqual(f.requests,[]);assert.equal(f.nodes.get('#app').inert,false);assert.ok(f.taskButtons.every(b=>b.disabled));assert.equal(f.loc.assigned,undefined);}finally{f.cleanup();}
});
test('a page stays inoperable while its exact arrival is still being confirmed',async()=>{
 const f=fixture();let release;const opening=new Promise(resolve=>release=resolve),open=f.bridge.open;
 f.bridge.open=async request=>{await opening;return open(request);};
 try{const pending=installNativeNavigation({engine:'story',bridge:f.bridge});assert.equal(f.nodes.get('#app').inert,true);assert.ok(f.taskButtons.every(b=>b.disabled));release();await pending;assert.equal(f.nodes.get('#app').inert,false);assert.ok(f.taskButtons.every(b=>!b.disabled));}finally{release();f.cleanup();}
});
test('a silent tool or view mismatch cannot confirm a different page as ready',async()=>{
 for(const engine of ['story','lab']){
  const f=fixture({engine});f.bridge.open=async request=>{f.requests.push(request);};
  try{await installNativeNavigation({engine,bridge:f.bridge});assert.equal(window.LEAFLAB_NATIVE_NAV.getContext().unconfirmed,true,engine);assert.equal(f.nodes.get(engine==='lab'?'main':'#app').inert,true,engine);assert.match(f.nodes.get('#demo-feedback span').textContent,/not confirmed/i);}finally{f.cleanup();}
 }
});
test('a blocked arrival preserves the exact handoff after recovery and requires an explicit rejoin',async()=>{
 const f=fixture({engine:'lab',locked:true}),memory=readPageMemory(null);
 memory.lab={task:'flowers',caseId:'upload-saved',sourceHash:'b'.repeat(64),tool:'paint'};memory.handoff={scene:'lab',caseId:'flowers-4',sourceHash:'c'.repeat(64),tool:'paint'};
 f.storage.set('leaflab.native-pages.999',JSON.stringify(memory));
 try{
  await installNativeNavigation({engine:'lab',bridge:f.bridge});const nav=window.LEAFLAB_NATIVE_NAV;
  assert.equal(nav.getContext().unconfirmed,true);assert.equal(f.nodes.get('main').inert,false);assert.deepEqual(f.requests,[]);
  f.getContext().locked=false;nav.refresh();assert.equal(f.nodes.get('main').inert,true);assert.deepEqual(nav.getMemory(),memory);
  f.bridge.open=async request=>{f.requests.push(request);Object.assign(f.getContext(),request,{task:'flowers',verified:true});};
  await nav.go('lab');assert.equal(f.requests.at(-1).caseId,'flowers-4');assert.equal(f.requests.at(-1).tool,'paint');assert.equal(nav.getContext().unconfirmed,false);
 }finally{f.cleanup();}
});
test('read-only journal export remains available to a pending owner when the native export is ready',async()=>{
 const f=fixture({engine:'lab',locked:true});let exports=0;
 try{
  await installNativeNavigation({engine:'lab',bridge:f.bridge});const control=f.nodes.get('#export');control.click=()=>exports++;
  assert.equal(f.nodes.get('#demo-export').disabled,false);f.nodes.get('#demo-export').onclick();assert.equal(exports,1);assert.deepEqual(f.requests,[]);
  control.disabled=true;window.LEAFLAB_NATIVE_NAV.refresh();assert.equal(f.nodes.get('#demo-export').disabled,true);f.nodes.get('#demo-export').onclick();assert.equal(exports,1);
 }finally{f.cleanup();}
});
test('a validated exact-window arrival has priority over remembered source/tool defaults',async()=>{
 const f=fixture({engine:'lab'}),memory=readPageMemory(null);
 memory.lab={task:'flowers',caseId:'flowers-74',sourceHash:'a'.repeat(64),tool:'paint'};f.storage.set('leaflab.native-pages.999',JSON.stringify(memory));f.loc.hash='#experiment=duel&source=flowers-4';
 Object.assign(f.getContext(),{caseId:'flowers-4',sourceHash:'b'.repeat(64),tool:'duel'});
 try{await installNativeNavigation({engine:'lab',bridge:f.bridge,verifiedArrival:true});assert.equal(f.requests[0].caseId,'flowers-4');assert.equal(f.requests[0].tool,'duel');assert.equal(window.LEAFLAB_NATIVE_NAV.getContext().unconfirmed,false);}finally{f.cleanup();}
});
test('the photo chooser opens explicitly and closes after an exact source change without running models',async()=>{
 const f=fixture({engine:'lab'});
 try{
  await installNativeNavigation({engine:'lab',bridge:f.bridge});const button=f.nodes.get('#demo-source'),before=f.requests.length;
  assert.equal(button.getAttribute('aria-expanded'),'false');button.onclick();assert.equal(button.getAttribute('aria-expanded'),'true');assert.equal(f.bodyClasses.has('native-source-picker-open'),true);
  button.onclick();assert.equal(f.bodyClasses.has('native-source-picker-open'),false);button.onclick();Object.assign(f.getContext(),{caseId:'flowers-4',sourceHash:'d'.repeat(64)});window.LEAFLAB_NATIVE_NAV.refresh();assert.equal(button.getAttribute('aria-expanded'),'false');assert.equal(f.bodyClasses.has('native-source-picker-open'),false);assert.equal(f.requests.length,before);
 }finally{f.cleanup();}
});
test('native Reduce motion reflects the restored underlying setting and later changes',async()=>{
 const f=fixture({engine:'lab'});try{const underlying=f.nodes.get('#motion,[data-action="motion"]')||document.querySelector('#motion,[data-action="motion"]');underlying.setAttribute('aria-pressed','true');await installNativeNavigation({engine:'lab',bridge:f.bridge});assert.equal(f.nodes.get('#demo-motion').getAttribute('aria-pressed'),'true');assert.equal(f.rootClasses.has('demo-reduced'),true);underlying.setAttribute('aria-pressed','false');window.LEAFLAB_NATIVE_NAV.refresh();assert.equal(f.nodes.get('#demo-motion').getAttribute('aria-pressed'),'false');assert.equal(f.rootClasses.has('demo-reduced'),false);}finally{f.cleanup();}
});
test('a failed native custody write blocks cross-document departure with the prior input still operable',async()=>{
 const f=fixture();try{
  await installNativeNavigation({engine:'story',bridge:f.bridge,beforeLeave:async()=>{throw Error('Keep this page and export its source/results; storage is full.');}});
  const count=f.requests.length;await window.LEAFLAB_NATIVE_NAV.go('lab');
  assert.equal(f.loc.assigned,undefined);assert.equal(f.requests.length,count);assert.match(f.nodes.get('#demo-feedback span').textContent,/Keep.*export/);assert.equal(f.nodes.get('#app').inert,false);
 }finally{f.cleanup();}
});
test('navigation adds no instruction card or proxy button and emphasizes the actual available control without dispatch',async()=>{
 const f=fixture();let calls=0;const marked=new Map(),control={isConnected:true,disabled:false,hidden:false,inert:false,getClientRects:()=>[{}],closest:()=>null,setAttribute:(key,value)=>marked.set(key,value),removeAttribute:key=>marked.delete(key),click(){calls++;}};
 document.querySelectorAll=selector=>selector==='#app button[data-action="run-original"]'||selector==='[data-demo-primary]'?[control]:[];
 Object.assign(f.getContext(),{mode:'native',execution:'idle',verified:true,nextAction:{phase:'ready',title:'Run the whole photograph first',detail:'Tomato Compact will read this whole image on CPU.',stamp:'current-photo',action:{kind:'control',id:'tomato-whole',label:'Run whole photograph'}}});
 try{
  await installNativeNavigation({engine:'story',bridge:f.bridge});assert.equal(calls,0);
  assert.equal(f.created.includes('section'),false,'No second instruction layer');
  assert.equal(f.nodes.has('#demo-guide-action'),false,'No proxy inference control');
  assert.equal(marked.get('data-demo-primary'),'true');
  assert.equal(document.body.getAttribute('data-action-phase'),'ready');
  control.disabled=true;window.LEAFLAB_NATIVE_NAV.refresh();assert.equal(marked.has('data-demo-primary'),false);assert.equal(calls,0);
  control.disabled=false;f.getContext().nextAction={...f.getContext().nextAction,phase:'waiting',action:null};window.LEAFLAB_NATIVE_NAV.refresh();assert.equal(marked.has('data-demo-primary'),false);assert.equal(calls,0);
 }finally{f.cleanup();}
});
test('interaction refresh runs after the event owner commits, without waiting for a polling tick',async()=>{
 const f=fixture(),frames=[];window.requestAnimationFrame=callback=>frames.push(callback);Object.assign(f.getContext(),{mode:'native',execution:'idle',verified:true,nextAction:{phase:'edit',title:'Draw a crop',detail:'No model runs while drawing.',stamp:'empty',action:null}});
 try{
  await installNativeNavigation({engine:'story',bridge:f.bridge});assert.equal(document.body.getAttribute('data-action-phase'),'edit');
  for(const handler of f.events.get('pointerup')||[])handler({});assert.equal(frames.length,1);
  f.getContext().nextAction={phase:'ready',title:'Run this crop',detail:'This draft has no prediction.',stamp:'drawn',action:{kind:'control',id:'tomato-crop',label:'Run this crop'}};
  assert.equal(document.body.getAttribute('data-action-phase'),'edit');frames.shift()();
  assert.equal(document.body.getAttribute('data-action-phase'),'ready');assert.equal(f.requests.length,1);
 }finally{f.cleanup();}
});
test('aggregate study Back returns to the retained workshop rather than a different saved photograph',async()=>{
 const f=fixture(),memory=readPageMemory(null);memory.lab={task:'flowers',caseId:'reference-4103',sourceHash:'c'.repeat(64),tool:'paint'};
 f.storage.set('leaflab.native-pages.999',JSON.stringify(memory));f.loc.hash='#study';
 Object.assign(f.getContext(),{task:'flowers',scene:'study',caseId:'flowers-74',sourceHash:'a'.repeat(64),verified:true,mode:'saved'});
 let prevented=false,stopped=false;
 try{
  await installNativeNavigation({engine:'story',bridge:f.bridge});
  const event={target:{closest:s=>s==='#drawer[data-native-page="true"] [data-action="close"]'?{}:null},preventDefault(){prevented=true;},stopImmediatePropagation(){stopped=true;}};
  for(const handler of f.events.get('click')||[])await handler(event);
  assert.equal(prevented,true);assert.equal(stopped,true);assert.equal(f.loc.assigned,'/workshop#paint');
  const handoff=window.LEAFLAB_NATIVE_NAV.getMemory().handoff;
  assert.equal(handoff.caseId,'reference-4103');assert.equal(handoff.sourceHash,'c'.repeat(64));
 }finally{f.cleanup();}
});
