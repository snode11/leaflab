import test from 'node:test';
import assert from 'node:assert/strict';
import * as model from '../demo-model.mjs';
import * as ui from '../demo.mjs';

const context=(patch={})=>({task:'flowers',scene:'lab',tool:'paint',caseId:'flowers-74',sourceHash:'a'.repeat(64),verified:true,mode:'native',execution:'idle',nextAction:{phase:'ready',title:'Test the painted view',detail:'Run A17 and B17 on these exact pixels.',stamp:'photo-74:mask1',action:{kind:'control',id:'paint-run',label:'Test painted view'}},...patch});
test('next action exposes one closed action and distinguishes required, waiting and optional',()=>{
 const ready=model.presentNextAction(context(),'lab');assert.equal(ready.status,'Action needed');assert.equal(ready.action.id,'paint-run');
 const waiting=model.presentNextAction(context({execution:'running',locked:true,nextAction:{phase:'waiting',title:'Processing the painted input',detail:'A17 and B17 are working. No further click is needed.',stamp:'job1',action:null}}),'lab');assert.equal(waiting.status,'Working');assert.equal(waiting.action,null);
 const complete=model.presentNextAction(context({nextAction:{phase:'complete',title:'Complete — both answers are ready',detail:'You can compare their changes next. No model runs.',stamp:'done1',action:{kind:'tool',id:'compare',label:'Optional: compare changes'}}}),'lab');assert.equal(complete.status,'Complete · next is optional');
});
test('invalid arbitrary selectors, running controls and unconfirmed state cannot produce a runnable guide',()=>{
 for(const patch of [
  {nextAction:{...context().nextAction,action:{kind:'control',id:'#any-selector',label:'Run'}}},
  {execution:'running',locked:true}, {unconfirmed:true}, {busy:true}, {verified:false},
  {nextAction:{...context().nextAction,phase:'waiting'}}
 ]){const guide=model.presentNextAction(context(patch),'lab');assert.ok(!guide?.action,JSON.stringify(patch));}
});
test('guide identity changes with source, draft stamp, tool, scene and action label',()=>{
 const base=model.presentNextAction(context(),'lab');
 for(const patch of [{caseId:'flowers-4'},{sourceHash:'b'.repeat(64)},{tool:'tiles'},{scene:'anatomy'},{nextAction:{...context().nextAction,stamp:'mask2'}},{nextAction:{...context().nextAction,action:{...context().nextAction.action,label:'Different action'}}}]){
  assert.notEqual(model.presentNextAction(context(patch),'lab')?.key,base.key);
 }
});
test('explicit guide dispatch delegates once and refuses stale, hidden, disabled or inert targets',async()=>{
 let current=context(),clicks=0;const target={isConnected:true,disabled:false,hidden:false,inert:false,click(){clicks++;},closest(){return null;},getClientRects(){return [{}];}};
 const displayed=model.presentNextAction(current,'lab');
 const ports={engine:'lab',readContext:()=>current,resolveControl:()=>target,navigate(){throw Error('unexpected navigation');},focusControl(){throw Error('unexpected focus');}};
 await ui.dispatchNextAction(displayed,ports);assert.equal(clicks,1);
 current=context({nextAction:{...context().nextAction,stamp:'mask2'}});await assert.rejects(ui.dispatchNextAction(displayed,ports),/changed/i);assert.equal(clicks,1);
 current=context();for(const key of ['disabled','hidden','inert']){target[key]=true;await assert.rejects(ui.dispatchNextAction(displayed,ports),/available/i);target[key]=false;}
 target.getClientRects=()=>[];await assert.rejects(ui.dispatchNextAction(displayed,ports),/available/i);assert.equal(clicks,1);
});
test('manual interaction only focuses its editor, optional tool uses existing navigation',async()=>{
 let current=context({nextAction:{phase:'edit',title:'Paint part of the image',detail:'Drag to paint; Space also paints. This only edits the draft.',stamp:'empty',action:{kind:'focus',id:'paint-editor',label:'Paint on the image'}}}),focused=0,navigated=[];
 const target={isConnected:true,disabled:false,hidden:false,inert:false,closest(){return null;},getClientRects(){return [{}];},click(){throw Error('must not click an editor');}};
 const ports={engine:'lab',readContext:()=>current,resolveControl:()=>target,focusControl(node){assert.equal(node,target);focused++;},navigate:async(scene,options)=>navigated.push([scene,options])};
 await ui.dispatchNextAction(model.presentNextAction(current,'lab'),ports);assert.equal(focused,1);
 current=context({nextAction:{phase:'complete',title:'Complete',detail:'Optional inspection; no models run.',stamp:'done',action:{kind:'tool',id:'compare',label:'Optional: compare changes'}}});
 await ui.dispatchNextAction(model.presentNextAction(current,'lab'),ports);assert.deepEqual(navigated,[['lab',{tool:'compare'}]]);
});
test('only an explicit idle recovery descriptor may delegate while owner is locked',async()=>{
 let current=context({locked:true,execution:'uncertain',nextAction:{phase:'recover',title:'Recover this existing request',detail:'No new input will be sent.',stamp:'request1',action:{kind:'control',id:'paint-recover',label:'Recover existing request'}}});let clicks=0;
 const target={isConnected:true,getClientRects:()=>[{}],closest:()=>null,click(){clicks++;}};
 const ports={engine:'lab',readContext:()=>current,resolveControl:()=>target};await ui.dispatchNextAction(model.presentNextAction(current,'lab'),ports);assert.equal(clicks,1);
 current={...current,execution:'running'};assert.equal(model.presentNextAction(current,'lab').action,null);
});
test('native Draw uses the existing non-inference bounds control; other edit controls stay closed',()=>{
 const native={task:'tomato',scene:'tomato',mode:'native',execution:'idle',verified:true,nextAction:{phase:'edit',title:'Draw a crop',detail:'This creates editable starting bounds, not a model result.',stamp:'no-crop',action:{kind:'control',id:'tomato-draw',label:'Draw a crop'}}};
 assert.equal(model.presentNextAction(native,'story')?.action?.id,'tomato-draw');
 native.nextAction.action.id='tomato-crop';assert.equal(model.presentNextAction(native,'story'),null);
 const comparison=context({nextAction:{...context().nextAction,phase:'edit',action:{kind:'control',id:'compare-edit',label:'Draw a comparison region'}}});assert.equal(model.presentNextAction(comparison,'lab')?.action?.id,'compare-edit');
});
test('blocked or rejected input can offer a closed metadata/photo action, never inference or false waiting',()=>{
 const native={task:'tomato',scene:'tomato',mode:'native',verified:false,nextAction:{phase:'blocked',title:'Check the local service',detail:'Check metadata only. No model runs.',stamp:'unavailable',action:{kind:'control',id:'tomato-check',label:'Check local service'}}};
 const check=model.presentNextAction(native,'story');assert.equal(check?.action?.id,'tomato-check');assert.equal(check.title,'Check the local service');
 assert.equal(model.presentNextAction({...native,locked:true},'story').action,null);
 assert.equal(model.presentNextAction({...native,execution:'running'},'story').action,null);
 native.nextAction.action={kind:'control',id:'tomato-whole',label:'Run'};assert.equal(model.presentNextAction(native,'story')?.action,null);
});
