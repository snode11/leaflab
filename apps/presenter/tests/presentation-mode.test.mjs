import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const api=()=>import('../presentation-mode.mjs');

test('native top-level entry loads real controls without forcing saved replay or blocking Run',async()=>{
 const source=readFileSync(new URL('../presentation-mode-source.mjs',import.meta.url),'utf8');
 const native=source.slice(source.indexOf("}else if(window.top===window&&location.pathname.startsWith('/demo-presenter/'))"),source.lastIndexOf(' }else{'));
 assert.ok(native.length>0);assert.match(native,/NativePresenterBridge|createNativePresenterBridge/);
 assert.doesNotMatch(native,/prepareSavedUsage\(|await bridge\.scene\('tomato'\)|allowsSavedAction/);
 assert.match(native,/import\('\.\/app\.js'\)/);
});
test('native view/evidence navigation preserves the actual upload, draft and display mode',async()=>{
 const {NativePresenterBridge}=await api();assert.equal(typeof NativePresenterBridge,'function');
 const clicks=[],state={task:'tomato',tool:'crop',workspace:'tomato',view:0,replay:false,busy:false,pending:null,draft:[3,4,80,90],context:{mode:'native',execution:'idle',ready:true,source:{caseId:'upload-exact',sourceHash:'a'.repeat(64),title:'Exact upload'},verified:true}};
 const drawer={open:false},doc={querySelector(selector){if(selector==='#drawer')return drawer;if(selector==='[data-action="drawer"][data-value="tomato-screen"]')return {disabled:false,isConnected:true,dataset:{action:'drawer',value:'tomato-screen'},getAttribute:()=>null,click(){clicks.push('evidence');drawer.open=true;}};if(selector==='[data-action="close"]')return {disabled:false,isConnected:true,dataset:{action:'close'},getAttribute:()=>null,click(){clicks.push('close');drawer.open=false;}};if(selector==='#drawer-title')return {textContent:'The wider Tomato evidence'};return null;},body:{},addEventListener(){},removeEventListener(){}};
 class Observer{observe(){}disconnect(){}}
 const bridge=new NativePresenterBridge({document:doc,readState:()=>structuredClone(state),readData:()=>({}),MutationObserver:Observer});
 await bridge.open({scene:'tomato',view:2});assert.equal(state.replay,false);assert.deepEqual(state.draft,[3,4,80,90]);assert.equal(bridge.getContext().caseId,'upload-exact');assert.equal(bridge.getContext().sourceHash,'a'.repeat(64));
 await bridge.open({scene:'tomato-evidence'});assert.equal(bridge.getContext().scene,'tomato-evidence');await bridge.open({scene:'tomato'});
 assert.equal(bridge.getContext().mode,'native');assert.deepEqual(clicks,['evidence','close']);assert.equal(state.replay,false);assert.deepEqual(state.draft,[3,4,80,90]);
});

test('the preserved inspector receives clear click behavior without replacing recorded vectors or double-firing a drag',async()=>{
 const {installLegacyTenViewUsage}=await api(),events=new Map(),nodes=new Map();const node=()=>({textContent:'',setAttribute(){},classList:{remove(){},add(){}}});
 const stage={...node(),addEventListener:(k,f,c)=>{if(c)events.set(k,f);},focus(){},setPointerCapture(){},hasPointerCapture:()=>true,releasePointerCapture(){},getBoundingClientRect:()=>({left:0,width:300})},workspace={isConnected:true,querySelector:s=>s==='.tv-stage'?stage:nodes.has(s)?nodes.get(s):(nodes.set(s,node()),nodes.get(s))};
 class Legacy{constructor(){this.mode='overview';this.workspace=workspace;this.context={result:{unchanged:true}};}hasResult(){return true;}render(){return '<span class="model-chip">A17 ↔ B17</span><p>↔ Drag the photograph · or use 1 / 2 / 3</p>';}bind(w){this.workspace=w;}setMode(m){this.mode=m;}selectPosition(x){this.setMode(['overview','detail','fused'][Math.min(2,Math.floor(x/100))]);}}
 assert.equal(installLegacyTenViewUsage(Legacy),true);assert.equal(installLegacyTenViewUsage(Legacy),false);const view=new Legacy();view.bind(workspace);const event=(x=0)=>({detail:1,button:0,pointerId:1,clientX:x,preventDefault(){},stopImmediatePropagation(){}});
 events.get('click')(event());assert.equal(view.mode,'detail');events.get('pointerdown')(event(150));events.get('pointermove')(event(250));events.get('pointerup')(event(250));events.get('click')(event(250));assert.equal(view.mode,'fused');assert.deepEqual(view.context.result,{unchanged:true});assert.match(view.render(),/No models running/);
});

// Only generated DOM/state. No image, fetch, model or native-client operation.
function fixture({missingAction,disabledAction,missingReceipt=false,holdView=false}={}){
 const state={task:'tomato',tool:'crop',workspace:'tomato',view:0,flower:0,replay:false,tenView:null,busy:false,pending:null};
 const data={tomato:{cases:[{id:'T013',variants:[{id:'original',input:{url:'unit:whole'}},{id:'earlier-crop',input:{url:'unit:wide'}},{id:'crop',input:{url:'unit:close'}}]}]},
  flowers:{cases:[{id:'flowers-74',imageId:74,outcome:'correction',image:{url:'unit:74'}},{id:'flowers-4',imageId:4,outcome:'regression',image:{url:'unit:4'}},{id:'flowers-254',imageId:254,outcome:'correction',image:{url:'unit:254'}}]}};
 const clicks=[],observers=new Set(),events=new Map(),observationWaiters=[],toast={hidden:true,textContent:''};let paired=false,modal=false,failed=false;
 const emit=()=>{for(const observer of [...observers])observer.callback();};
 class Observer{constructor(callback){this.callback=callback;}observe(){observers.add(this);observationWaiters.splice(0).forEach(resolve=>resolve());}disconnect(){observers.delete(this);}}
 const photo=()=>({complete:true,naturalWidth:320,getAttribute:name=>name==='src'?(state.task==='tomato'?data.tomato.cases[0].variants[state.view].input.url:data.flowers.cases[state.flower].image.url):null});
 const doc={body:{},addEventListener(type,listener){if(!events.has(type))events.set(type,new Set());events.get(type).add(listener);},removeEventListener(type,listener){events.get(type)?.delete(listener);},
  querySelector(selector){
   if(selector==='#main-photo')return state.tenView?null:photo();
   if(selector==='.pair-results .student-result.a'||selector==='.pair-results .student-result.b')return paired&&!state.tenView?{}:null;
   if(selector==='.tv-stage')return state.tenView?.available?{}:null;
   if(selector==='.tv-unavailable-copy:not(.tv-loading-copy)')return failed?{textContent:'Branch receipt not included'}:null;
   if(selector==='#drawer')return {open:modal};
   if(selector==='#drawer .study-chart')return modal?{}:null;
   if(selector==='#drawer .gain-harm')return modal?{}:null;
   if(selector==='#app .boot')return null;
   if(selector==='#toast')return toast;
   const action=/^\[data-action="([a-z-]+)"\](?:\[data-value="([a-z0-9-]+)"\])?$/.exec(selector);
   const mode=/^\[data-ten-mode="(overview|detail|fused)"\]$/.exec(selector);
   if(!action&&!mode)return null;
   const [kind,value]=action?[action[1],action[2]]:['branch',mode[1]],key=kind+':'+(value||'');
   if(kind==='tool'&&state.workspace!==(value==='crop'?'tomato':'flowers'))return null;
   if(key===missingAction)return null;
   return {disabled:key===disabledAction,isConnected:true,dataset:action?{action:kind,value}:{tenMode:value},getAttribute:()=>null,
    click(){
     clicks.push(key);
     if(kind==='workspace'){state.workspace=value;state.task=value;state.tool=value==='tomato'?'crop':'compare';state.tenView=null;}
     else if(kind==='tool'){state.tool=value;state.workspace=value==='crop'?'tomato':'flowers';state.task=state.workspace;state.tenView=value==='branches'?{available:!missingReceipt,mode:'fused'}:null;if(value==='branches')failed=missingReceipt;}
     else if(kind==='replay')state.replay=true;
     else if(kind==='view'){if(!holdView)state.view=Number(value);}
     else if(kind==='flower'){state.flower=Number(value);paired=false;}
     else if(kind==='compare'){assert.equal(state.replay,true,'Native comparison is forbidden');assert.equal(state.task,'flowers');paired=true;}
     else if(kind==='branch'){assert.ok(state.tenView?.available);state.tenView.mode=value;}
     else if(kind==='ten-view'){state.tool='branches';state.tenView={available:!missingReceipt,mode:'fused'};failed=missingReceipt;}
     else if(kind==='drawer'){assert.ok(['study','tomato-screen'].includes(value));modal=true;}
     else if(kind==='close')modal=false;
     else assert.fail('Unapproved action: '+key);
     emit();
    }};
  }};
 return {state,data,clicks,observers,doc,Observer,emit,get modal(){return modal;},completeView(value){state.view=value;emit();},failImage(){toast.hidden=false;toast.textContent='This exact saved photograph is unavailable.';emit();},waitForObservation(){return observers.size?Promise.resolve():new Promise(resolve=>observationWaiters.push(resolve));}};
}

test('new entry prepares saved Tomato and changed pixels through existing controls, never native actions',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture(),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 await bridge.open(0);assert.equal(f.state.replay,true);assert.equal(f.state.view,0);
 await bridge.open(1);assert.equal(f.state.view,2);
 assert.deepEqual(f.clicks,['replay:','view:2']);
 assert.equal(f.observers.size,0);assert.ok(f.clicks.every(value=>!/^run|native|check|reset/.test(value)));
});
test('continuous scenes carry the regression photograph into branches without substituting74',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture(),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 assert.equal(typeof bridge.scene,'function','Continuous saved-scene adapter missing');
 await bridge.scene('flowers','flowers-4');assert.equal(f.state.flower,1);assert.equal(f.state.replay,true);
 await bridge.scene('branches','flowers-4');assert.equal(f.state.flower,1);assert.deepEqual(f.state.tenView,{available:true,mode:'overview'});
 assert.ok(f.clicks.every(value=>!/^run|native|check|reset/.test(value)));
 await assert.rejects(()=>bridge.scene('branches','flowers-254'),/unavailable|retained|source/i);
});
test('continuous Tomato return preserves its selected saved view rather than resetting it',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture(),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 assert.equal(typeof bridge.scene,'function');f.state.view=1;
 await bridge.scene('tomato');assert.equal(f.state.view,1);assert.equal(f.state.replay,true);
});
test('native-page arrival restores an explicit branch mode even if that branch page is already open',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture(),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 await bridge.scene('branches','flowers-4');await bridge.scene('branches','flowers-4',{branchMode:'detail'});assert.equal(f.state.tenView.mode,'detail');
 await bridge.scene('tomato','T013',{view:2});assert.equal(f.state.view,2);assert.equal(f.state.task,'tomato');
});
test('Tomato evidence opens the actual saved Tomato drawer and returns to the same selected view',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture(),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 f.state.view=1;await bridge.scene('tomato-evidence');assert.equal(f.state.task,'tomato');assert.equal(f.state.view,1);assert.equal(f.modal,true);
 assert.ok(f.clicks.includes('drawer:tomato-screen'));assert.ok(!f.clicks.includes('workspace:flowers'));
 await bridge.scene('tomato');assert.equal(f.modal,false);assert.equal(f.state.view,1);
 assert.ok(f.clicks.every(value=>!/^run|native|check|reset/.test(value)));assert.equal(f.observers.size,0);
});
test('saved view reporting follows actual drawers and branch workspace, not the last navigation command',async()=>{
 const {visibleSavedScene}=await api();assert.equal(typeof visibleSavedScene,'function');
 const drawer={open:false},doc={querySelector:s=>s==='#drawer'?drawer:s==='#drawer-title'?{textContent:'The wider Tomato evidence'}:s==='#drawer .study-chart'?{}:null};
 assert.equal(visibleSavedScene({task:'tomato'},doc),'tomato');drawer.open=true;assert.equal(visibleSavedScene({task:'tomato'},doc),'tomato-evidence');
 assert.equal(visibleSavedScene({task:'flowers',tool:'compare'},doc),'study');drawer.open=false;
 assert.equal(visibleSavedScene({task:'flowers',tool:'branches'},doc),'branches');assert.equal(visibleSavedScene({task:'flowers',tool:'compare'},doc),'flowers');
 assert.equal(visibleSavedScene({task:'flowers',tool:'compare',evidencePath:'/contact/'},doc),null);
});
test('correction, branches, regression and complete-study modal keep exact photo and saved A17/B17 ownership',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture(),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 await bridge.open(2);assert.equal(f.state.flower,0);assert.ok(f.clicks.includes('compare:'));
 await bridge.open(3);assert.deepEqual(f.state.tenView,{available:true,mode:'overview'});assert.equal(f.state.flower,0);
 // The underlying engine still owns the three measured positions and gestures.
 f.state.tenView.mode='detail';await bridge.open(4);assert.equal(f.state.flower,1);assert.equal(f.state.tenView,null);
 const same=f.state.flower;await bridge.open(5);assert.equal(f.modal,true);assert.equal(f.state.flower,same);
 await bridge.returnFromStudy();assert.equal(f.modal,false);assert.equal(f.state.flower,same);assert.equal(f.state.replay,true);
 assert.equal(f.observers.size,0);assert.ok(f.clicks.every(value=>!/^run|native|check|reset/.test(value)));
});
test('all six stops can be entered and reversed without a hidden route prerequisite',async()=>{
 const {SavedPresentationBridge}=await api();
 for(const index of [5,4,3,2,1,0]){
  const f=fixture(),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
  await bridge.open(index);assert.equal(f.state.replay,true);assert.equal(f.observers.size,0);
 }
});

test('cross-task transitions switch the visible workspace before selecting one of its tools',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture(),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 await bridge.open(2);assert.equal(f.state.workspace,'flowers');assert.ok(f.clicks.includes('workspace:flowers'));
 await bridge.open(0);assert.equal(f.state.workspace,'tomato');assert.ok(f.clicks.includes('workspace:tomato'));
 assert.equal(f.state.replay,true);assert.equal(f.observers.size,0);
});
test('branch entry uses the existing measured-answer launch, including its engine-owned receipt retry',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture(),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 await bridge.open(3);assert.ok(f.clicks.includes('ten-view:'),'Use the original launch that clears a failed saved receipt, not an alternate tool toggle');
});
test('missing or disabled saved controls fail explicitly before a comparison or substitute result',async()=>{
 const {SavedPresentationBridge}=await api();
 for(const option of [{missingAction:'replay:'},{disabledAction:'replay:'}]){
  const f=fixture(option),before=JSON.stringify(f.state),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
  await assert.rejects(()=>bridge.open(0),/saved control.*unavailable/i);assert.equal(JSON.stringify(f.state),before);assert.deepEqual(f.clicks,[]);assert.equal(f.observers.size,0);
 }
 const f=fixture({missingReceipt:true}),bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 await assert.rejects(()=>bridge.open(3),/branch receipt/i);assert.equal(f.state.flower,0);assert.equal(f.state.replay,true);assert.equal(f.observers.size,0);
});
test('a missing required photo cannot silently use another indexed case',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture();f.data.flowers.cases.shift();
 const bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 await assert.rejects(()=>bridge.open(2),/required saved photograph/i);assert.deepEqual(f.clicks,[]);
});
test('view transitions wait on actual observed state, and cancellation cleans up without timeouts or resends',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture({holdView:true});f.state.replay=true;
 const bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 let completed=false;const pending=bridge.open(1).then(()=>{completed=true;});await f.waitForObservation();
 assert.equal(completed,false);assert.equal(f.observers.size,1);f.completeView(2);await pending;assert.equal(completed,true);assert.equal(f.observers.size,0);
 f.state.view=0;const controller=new AbortController(),cancelled=bridge.open(1,{signal:controller.signal});await f.waitForObservation();controller.abort();
 await assert.rejects(()=>cancelled,/cancel/i);assert.equal(f.observers.size,0);assert.deepEqual(f.clicks,['view:2','view:2']);
});
test('unknown or busy native ownership is preserved, not reset or worked around',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture();f.state.pending='unit-owned-request';f.state.busy=true;
 const bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 await assert.rejects(()=>bridge.open(0),/unresolved request/i);assert.equal(f.state.pending,'unit-owned-request');assert.deepEqual(f.clicks,[]);
});
test('a saved prefetch failure is observed as an explicit error rather than an indefinite transition',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture({holdView:true});f.state.replay=true;
 const bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 const controller=new AbortController(),pending=bridge.open(1,{signal:controller.signal});await f.waitForObservation();f.failImage();controller.abort();
 await assert.rejects(()=>pending,/saved image.*unavailable/i);assert.equal(f.state.view,0);assert.equal(f.observers.size,0);
});
test('saved mode is rechecked immediately before clicking the engine comparison',async()=>{
 const {SavedPresentationBridge}=await api(),f=fixture(),query=f.doc.querySelector;
 f.doc.querySelector=selector=>{const value=query(selector);if(selector==='[data-action="compare"]')f.state.replay=false;return value;};
 const bridge=new SavedPresentationBridge({document:f.doc,readState:()=>({...f.state}),readData:()=>f.data,MutationObserver:f.Observer});
 await assert.rejects(()=>bridge.open(2),/saved mode/i);assert.ok(!f.clicks.includes('compare:'));assert.equal(f.observers.size,0);
});

function uiFixture(){
 const events=new Map(),classes=new Set(),labels=[{textContent:'Ordinary teaching'},{textContent:'Corresponding views'}],appended=[];
 const app={inert:false};
 const make=()=>({dataset:{},innerHTML:'',setAttribute(){},querySelector(){return null;},remove(){this.removed=true;}});
 const caseButtons=[0,1,2].map(value=>({dataset:{action:'flower',value:String(value)},disabled:false,note:null,querySelector(selector){return selector==='.presentation-case-note'?this.note:selector==='span'?{append:note=>{this.note=note;note.remove=()=>{this.note=null;};}}:null;}}));
 const drawer={open:true,querySelector(selector){if(selector==='.study-chart')return {};if(selector==='[data-presentation-action="finish"]')return appended[0]||null;if(selector==='.drawer-body')return {append:button=>appended.push(button)};return null;}};
 const doc={createElement:make,body:{classList:{add(...values){values.forEach(value=>classes.add(value));},remove(...values){values.forEach(value=>classes.delete(value));}},prepend(node){doc.rail=node;}},
  defaultView:{MutationObserver:class{observe(){}disconnect(){}}},
  addEventListener(type,listener){if(!events.has(type))events.set(type,new Set());events.get(type).add(listener);},removeEventListener(type,listener){events.get(type)?.delete(listener);},
  querySelector:selector=>selector==='#drawer'?drawer:selector==='#app'?app:null,querySelectorAll:selector=>selector==='[data-action="flower"]'?caseButtons:selector.startsWith('.student-result.a')?[labels[0]]:[labels[1]]};
 return {doc,events,classes,labels,appended,caseButtons,app};
}
test('the UI preserves its last successful stop on failure, keeps Explore reversible and adds an in-modal return',async()=>{
 const {PresentationMode,allowsSavedAction}=await api(),f=uiFixture(),calls=[];let fail=false;
 const bridge={readState:()=>({task:'flowers',replay:true}),async open(index){calls.push(index);if(fail)throw Error('Missing <receipt>');},async returnFromStudy(){calls.push('return');}};
 const mode=new PresentationMode({document:f.doc,bridge});assert.ok(f.classes.has('presentation-preparing'));
 assert.equal(await mode.go(0),true);assert.equal(f.classes.has('presentation-preparing'),false);
 fail=true;assert.equal(await mode.go(3),false);assert.equal(mode.index,0);assert.match(f.doc.rail.innerHTML,/Missing &lt;receipt&gt;/);
 assert.ok(f.doc.rail.innerHTML.includes('data-presentation-action="retry"'));
 fail=false;await mode.go(5);assert.equal(f.appended.length,1);assert.match(f.appended[0].textContent,/Return to this photograph/);mode.enhance();assert.equal(f.appended.length,1);
 assert.equal(f.labels[1].textContent,'View-matched teaching');await mode.finish();assert.ok(mode.returned);assert.match(f.doc.rail.innerHTML,/Continue with slide 42/);
 const event=action=>({target:{closest:selector=>selector==='[data-presentation-action]'?{dataset:{presentationAction:action}}:null},preventDefault(){}});
 mode.click(event('explore'));assert.ok(f.classes.has('presentation-exploring'));assert.equal(calls.at(-1),'return','Explore must not operate the engine');
 await mode.go(5);assert.equal(f.classes.has('presentation-exploring'),false);
 for(const action of ['run-original','run-crop','native-run','native-mode','native-recover','native-show','check-native','reset'])assert.equal(allowsSavedAction(action,'',bridge.readState()),false,action);
 assert.equal(allowsSavedAction('compare','',{task:'flowers',replay:false}),false);assert.equal(allowsSavedAction('compare','',bridge.readState()),true);
 assert.equal(allowsSavedAction('drawer','native',bridge.readState()),false);
 mode.dispose();assert.ok(f.doc.rail.removed);assert.ok([...f.events.values()].every(set=>set.size===0));assert.equal(f.classes.size,0);
});
test('guided case choices map 74/4 to truthful stops and keep unrelated photos explicitly in Explore',async()=>{
 const {PresentationMode}=await api();
 for(const [stop,wrong]of [[2,'1'],[3,'2'],[4,'0']]){
  const f=uiFixture(),engine=fixture(),bridge={...engine,readState:()=>({...engine.state,task:'flowers',replay:true}),readData:()=>engine.data,async open(){},async returnFromStudy(){}};
  const mode=new PresentationMode({document:f.doc,bridge});await mode.go(stop);
  let prevented=false,stopped=false;
  mode.click({target:{closest:selector=>selector==='[data-action]'?{dataset:{action:'flower',value:wrong}}:null},preventDefault(){prevented=true;},stopImmediatePropagation(){stopped=true;}});
  assert.ok(prevented&&stopped,'Changing a guided case must not leave the old scientific claim on screen');
  await Promise.resolve();assert.match(f.doc.rail.innerHTML,/Explore|Counterexample/);assert.equal(mode.index,wrong==='1'?4:wrong==='0'?2:stop);
  mode.enhance();assert.equal(f.caseButtons[2].disabled,true);assert.equal(f.caseButtons[2].note.textContent,'Explore for this photo');assert.equal(f.caseButtons[0].disabled,false);assert.equal(f.caseButtons[1].disabled,false);
  mode.exploring=true;mode.enhance();assert.equal(f.caseButtons[2].disabled,false);assert.equal(f.caseButtons[2].note,null);mode.dispose();
 }
});
test('manual Whole, Wider and Close inputs synchronize the Tomato cue after the exact image is observable',async()=>{
 const {PresentationMode}=await api(),f=uiFixture(),engine=fixture();engine.state.replay=true;
 const bridge={readState:()=>({...engine.state}),readData:()=>engine.data,imageIs:()=>true,async open(){},async returnFromStudy(){}};
 const mode=new PresentationMode({document:f.doc,bridge});await mode.go(0);
 for(const view of [2,1,0]){engine.state.view=view;mode.enhance();assert.equal(mode.index,view===0?0:1);}
 assert.match(f.doc.rail.innerHTML,/three-category/);mode.dispose();
});
test('a manually selected image updates its cue when decoding finishes after the DOM mutation',async()=>{
 const {PresentationMode}=await api(),f=uiFixture(),engine=fixture();engine.state.replay=true;let loaded=false;
 const bridge={readState:()=>({...engine.state}),readData:()=>engine.data,imageIs:()=>loaded,async open(){},async returnFromStudy(){}};
 const mode=new PresentationMode({document:f.doc,bridge});await mode.go(0);engine.state.view=2;mode.enhance();assert.equal(mode.index,0);
 loaded=true;for(const listener of f.events.get('load')||[])listener({target:{id:'reference-photo'}});assert.equal(mode.index,0);
 for(const listener of f.events.get('load')||[])listener({target:{id:'main-photo'}});assert.equal(mode.index,1);
 mode.dispose();assert.ok([...f.events.values()].every(set=>set.size===0));
});
test('Flowers number shortcuts obey the same case boundary while measured branch shortcuts stay operable',async()=>{
 const {PresentationMode}=await api(),f=uiFixture(),engine=fixture();engine.state.task='flowers';engine.state.replay=true;f.doc.querySelector('#drawer').open=false;
 const bridge={readState:()=>({...engine.state}),readData:()=>engine.data,async open(){},async returnFromStudy(){}};
 const mode=new PresentationMode({document:f.doc,bridge});await mode.go(2);
 let prevented=false,stopped=false;
 const event={key:'2',target:{closest:()=>null},preventDefault(){prevented=true;},stopImmediatePropagation(){stopped=true;}};
 mode.key(event);await Promise.resolve();assert.ok(prevented&&stopped,'The engine direct number-key selector must not bypass the guided photo boundary');
 assert.equal(mode.index,4);assert.match(f.doc.rail.innerHTML,/Photograph 4.*regression/);
 engine.state.tenView={available:true,mode:'fused'};prevented=false;stopped=false;mode.key(event);
 assert.equal(prevented,false);assert.equal(stopped,false);mode.dispose();
});
test('manual image-to-Flowers and measured-answer handoffs choose the admitted stop rather than a remembered different photo',async()=>{
 const {PresentationMode}=await api();
 for(const [action,target]of [['journey-flowers',2],['ten-view',3]]){
  const f=uiFixture(),calls=[],bridge={readState:()=>({task:'flowers',replay:true}),async open(index){calls.push(index);},async returnFromStudy(){}};
  const mode=new PresentationMode({document:f.doc,bridge});await mode.go(1);let prevented=false,stopped=false;
  mode.click({target:{closest:selector=>selector==='[data-action]'?{dataset:{action}}:null},preventDefault(){prevented=true;},stopImmediatePropagation(){stopped=true;}});
  await Promise.resolve();assert.ok(prevented&&stopped);assert.equal(calls.at(-1),target);assert.equal(mode.index,target);mode.dispose();
 }
});
test('source-only enhancement imports the engine, observes DOM, and cannot access transport or re-score results',async()=>{
 await api();const source=readFileSync(new URL('../presentation-mode-source.mjs',import.meta.url),'utf8');
 assert.match(source,/import\(['"]\.\/app\.js['"]\)/);assert.match(source,/MutationObserver/);
 assert.doesNotMatch(source,/setTimeout|setInterval|fetch\(|XMLHttpRequest|NativeClient|\.run(?:Tomato|Flowers)|\.probabilities\s*=|\.setReplay\(/);
 assert.match(source,/View-matched teaching|METHOD_LABELS/);assert.match(source,/data-presentation-action/);
 const css=readFileSync(new URL('../presentation.css',import.meta.url),'utf8');
 for(const part of ['presentation-active','presentation-next',':focus-visible','prefers-reduced-motion','1280','Instrument Serif','Instrument Sans'])assert.ok(css.includes(part),part);
 assert.match(css,/presentation-preparing[\s\S]*visibility:hidden/);
 assert.match(css,/\.presentation-active:not\(\.presentation-exploring\) #app \.mode-controls\{display:none\}/,'native-mode controls belong only to deliberate full-workbench exploration');
});

test('guided layout gives result cards their intrinsic height and removes duplicate primary handoffs',()=>{
 const css=readFileSync(new URL('../presentation.css',import.meta.url),'utf8');
 assert.match(css,/\.presentation-active:not\(\.presentation-exploring\) #app \.student-result\{[^}]*flex:0 0 auto/);
 assert.match(css,/\.presentation-active:not\(\.presentation-exploring\) #app \.pair-results\{[^}]*flex:0 0 auto/);
 assert.match(css,/\.presentation-active:not\(\.presentation-exploring\) #app :is\(\.journey-handoff,\.ten-view-launch\)\{display:none/);
});
test('the readable layout uses explicit viewing roles and reflows instead of microtype or viewport clipping',()=>{
 const css=readFileSync(new URL('../presentation.css',import.meta.url),'utf8');
 assert.match(css,/--demo-body-size:\s*18px/);assert.match(css,/--demo-meta-size:\s*16px/);
 assert.match(css,/--demo-score-size:\s*20px/);assert.match(css,/min-height:\s*44px/);
 assert.match(css,/body\.presentation-active\{[^}]*overflow-y:\s*auto/);
 assert.match(css,/\.presentation-exploring \.presentation-stops/);
 assert.doesNotMatch(css,/font-size:\s*(?:[0-9]|1[0-3])px/);
 assert.match(css,/\.presentation-active \.tv-gesture\{[^}]*position:static/,'the enlarged drag track must participate in layout, not cover the captures');
 assert.ok(css.includes('@media(max-width:1050px){.presentation-heading{flex-wrap:wrap}'),'equivalent 200% reflow puts the title above controls rather than in a narrow leftover column');
});
test('research readability attaches one self-hosted style only to the admitted same-origin frame',async()=>{
 const {installEvidenceReadability}=await api();assert.equal(typeof installEvidenceReadability,'function');
 const nodes=[],classes=new Set(),doc={location:{origin:'http://leaflab.local'},documentElement:{classList:{add:n=>classes.add(n)}},head:{append:n=>nodes.push(n)},querySelector:()=>nodes[0]||null,createElement:()=>({})};
 assert.equal(installEvidenceReadability({contentDocument:doc},'http://different.local','http://leaflab.local/presenter/presentation.css'),false);assert.equal(nodes.length,0);
 assert.equal(installEvidenceReadability({contentDocument:doc},'http://leaflab.local','http://leaflab.local/presenter/presentation.css'),true);
 assert.equal(nodes.length,1);assert.equal(nodes[0].rel,'stylesheet');assert.ok(classes.has('presentation-evidence'));assert.equal(nodes[0].href,'http://leaflab.local/presenter/presentation.css');
 installEvidenceReadability({contentDocument:doc},'http://leaflab.local','http://leaflab.local/presenter/presentation.css');assert.equal(nodes.length,1);
 assert.equal(installEvidenceReadability({get contentDocument(){throw Error('cross origin')}},'http://leaflab.local','http://leaflab.local/presenter/presentation.css'),false);
});
test('research microtype receives a readable floor while large figures and later frame content keep their roles',async()=>{
 const {installEvidenceReadability}=await api(),nodes=[],watchers=[];
 const text=size=>({size,childNodes:[{nodeType:3,textContent:'Saved label'}],classes:new Set(),classList:{add(name){this.owner.classes.add(name);}}});
 const small=text(11),figure=text(56),added=text(12);for(const node of [small,figure,added])node.classList.owner=node;
 nodes.push(small,figure);let link;
 const doc={location:{origin:'http://leaflab.local'},body:{},documentElement:{classList:{add(){}}},head:{append:n=>{link=n;}},querySelector:()=>link,createElement:()=>({}),querySelectorAll:()=>nodes,
  defaultView:{getComputedStyle:node=>({fontSize:String(node.size)+'px'}),MutationObserver:class{constructor(callback){watchers.push(callback);}observe(){}}}};
 installEvidenceReadability({contentDocument:doc},doc.location.origin,'http://leaflab.local/presenter/presentation.css');
 assert.ok(small.classes.has('presentation-type-floor'));assert.equal(figure.classes.size,0);
 installEvidenceReadability({contentDocument:doc},doc.location.origin,link.href);assert.equal(watchers.length,1);
 nodes.push(added);watchers[0]();assert.ok(added.classes.has('presentation-type-floor'));
 const css=readFileSync(new URL('../presentation.css',import.meta.url),'utf8');
 assert.match(css,/\.presentation-evidence \.presentation-type-floor\{[^}]*font-size:16px!important/);
});
test('an evidence detour removes duplicate navigation chrome and gives enlarged class tiles real space',()=>{
 const css=readFileSync(new URL('../presentation.css',import.meta.url),'utf8');
 assert.match(css,/\.presentation-exploring #app \.evidence-open \.masthead\{display:none/);
 assert.match(css,/\.presentation-evidence :is\(\.workbench-evidence-context,\.lt-trail\)\{display:none/);
 assert.match(css,/\.presentation-evidence \.ltf-class-map>button\{[^}]*height:64px/);
 assert.match(css,/1500px[\s\S]*\.presentation-evidence :is\(\.ltf-study-header,\.ltf-workspace\)\{grid-template-columns:minmax\(0,1fr\)/);
});

test('partial failure stays neutral and inert until explicit rejoin, including late image updates',async()=>{
 const {PresentationMode}=await api(),f=uiFixture(),engine=fixture();engine.state.replay=true;
 let fail=false;const bridge={readState:()=>({...engine.state}),readData:()=>engine.data,imageIs:()=>true,async open(){if(fail){engine.state.task='flowers';throw Error('Missing branch receipt');}},async returnFromStudy(){}};
 const mode=new PresentationMode({document:f.doc,bridge});await mode.go(0);fail=true;
 assert.equal(await mode.go(3),false);assert.equal(mode.index,0);assert.equal(f.app.inert,true);
 assert.match(f.doc.rail.innerHTML,/This step is not confirmed/);assert.doesNotMatch(f.doc.rail.innerHTML,/aria-current="step"|This three-category leaf recognizer/);
 engine.state.task='tomato';engine.state.view=2;mode.enhance();
 assert.equal(mode.index,0);assert.match(mode.error,/Missing branch/);assert.equal(f.app.inert,true);
 fail=false;await mode.go(1);assert.equal(mode.index,1);assert.equal(mode.error,'');assert.equal(f.app.inert,false);mode.dispose();
});

test('cancelled transition cannot become a confirmed stop after a late crop image load',async()=>{
 const {PresentationMode}=await api(),f=uiFixture(),engine=fixture();engine.state.replay=true;
 let pending=false;const bridge={readState:()=>({...engine.state}),readData:()=>engine.data,imageIs:()=>true,async open(index,{signal}){if(pending)await new Promise((resolve,reject)=>signal.addEventListener('abort',()=>reject(Error('Presentation transition cancelled.')),{once:true}));},async returnFromStudy(){}};
 const mode=new PresentationMode({document:f.doc,bridge});await mode.go(0);pending=true;
 const changing=mode.go(1);mode.controller.abort();assert.equal(await changing,false);
 engine.state.view=2;mode.enhance();assert.equal(mode.index,0);assert.match(mode.error,/cancelled/);assert.match(f.doc.rail.innerHTML,/This step is not confirmed/);assert.equal(f.app.inert,true);mode.dispose();assert.equal(f.app.inert,false);
});
