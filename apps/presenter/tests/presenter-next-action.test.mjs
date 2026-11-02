import test from 'node:test';
import assert from 'node:assert/strict';
import * as view from '../presenter-view.mjs';
import {PresenterSession} from '../presenter-session.mjs';

// Generated owner-state fixtures, not native results or model/image execution.
const image={name:'generated.png',mime:'image/png',bytes:19,encoded:'Z2VuZXJhdGVkLW9ubHktYnl0ZXM=',preview:'data:image/png;base64,Z2VuZXJhdGVkLW9ubHktYnl0ZXM=',sha256:'a'.repeat(64)};
const bounds=[10,20,110,120],id='1'.repeat(32);
function completion(session,kind,requestId){
 const row=session.getSnapshot().tomato,intent=row.intents[kind]+1;
 const capture={task:'tomato',kind,candidate:row.candidate,photoVersion:row.selectionVersion,draftRevision:row.draftRevision,intent,region:kind==='crop'?[...row.draft]:null};
 session.patch('tomato',{intents:{...row.intents,[kind]:intent},[kind]:{capture,envelope:{requestId,phase:'completed'},result:{}}});
}
function fixture({selected=true,ready=true,whole=false,draft=null,crop=false}={}){
 const client={request:null,_working:false,get busy(){return this._working||Boolean(this.request&&['submitting','queued','running','uncertain','interrupted'].includes(this.request.status));},run(){assert.fail('Guide cannot run a model');},recover(){assert.fail('Guide cannot recover a request');}};
 const session=new PresenterSession({client,checkReady:()=>assert.fail('Guide cannot check metadata')});
 if(selected){const version=session.beginSelection('tomato');session.acceptSelection('tomato',version,{image:{...image},width:400,height:300,source:null});}
 session.patch('tomato',{ready});if(whole)completion(session,'original','2'.repeat(32));if(draft)session.setDraft(draft);if(crop)completion(session,'crop','3'.repeat(32));return session;
}
function next(session,options={}){assert.equal(typeof view.presenterNextAction,'function');return view.presenterNextAction({session,task:'tomato',view:0,tool:'crop',...options});}
function pending(session){
 const row=session.getSnapshot().tomato,capture={task:'tomato',kind:'original',candidate:row.candidate,photoVersion:row.selectionVersion,draftRevision:row.draftRevision,intent:row.intents.original+1,region:null};
 session.patch('tomato',{intents:{...row.intents,original:capture.intent}});session.pendingCapture=capture;
 session.client.request={id,task:'tomato',sha256:row.candidate.image.sha256,status:'uncertain',region:null};session.publish({pending:{task:'tomato',kind:'original',requestId:id,capture}});
}

test('initial selection guidance is edit-only, with no invented result or model action',()=>{
 const descriptor=next(fixture({selected:false,ready:false}));assert.equal(descriptor.phase,'edit');assert.deepEqual(descriptor.action,{kind:'control',id:'choose-source',label:'Choose a photograph'});assert.match(descriptor.title,/Choose.*photo/i);assert.match(descriptor.detail,/Own photo/);assert.match(descriptor.detail,/no model|does not run/i);
});
for(const flag of ['reading','checking'])test(flag+' exposes truthful waiting with no action',()=>{
 const session=fixture();session.patch('tomato',{[flag]:true});const descriptor=next(session);assert.equal(descriptor.phase,'waiting');assert.equal(descriptor.action,null);assert.match(descriptor.detail,/no model|does not run|metadata/i);
});
test('unavailable prepared input asks for metadata check, never grants a Run or chooses saved replay',()=>{
 const descriptor=next(fixture({ready:false}));assert.equal(descriptor.phase,'blocked');assert.deepEqual(descriptor.action,{kind:'control',id:'tomato-check',label:'Check local service'});assert.match(descriptor.detail,/metadata/);assert.match(descriptor.detail,/does not run a model/);
});
test('a ready native photograph requires its own explicit whole-photo Run before any crop',()=>{
 const session=fixture({draft:bounds}),descriptor=next(session);assert.equal(descriptor.phase,'ready');assert.equal(descriptor.action.id,'tomato-whole');assert.match(descriptor.title,/Run whole photograph/);assert.match(descriptor.detail,/Required/);assert.match(descriptor.detail,/Tomato Compact/);
});
test('a completed whole photo without a draft names the existing editable-rectangle control, not a Run',()=>{
 const descriptor=next(fixture({whole:true}));assert.equal(descriptor.phase,'edit');assert.deepEqual(descriptor.action,{kind:'control',id:'tomato-draw',label:'Create crop rectangle'});assert.match(descriptor.detail,/editable/);assert.match(descriptor.detail,/does not run a model/);
});
test('an untested valid crop requires its own Run; previous results never count for a changed draft',()=>{
 const session=fixture({whole:true,draft:bounds,crop:true}),completed=session.getSnapshot().tomato.crop;session.setDraft([20,30,120,130]);
 const descriptor=next(session);assert.equal(descriptor.phase,'ready');assert.equal(descriptor.action.id,'tomato-crop');assert.match(descriptor.title,/Run this crop/);assert.match(descriptor.detail,/draft.*no prediction/i);assert.equal(session.getSnapshot().tomato.crop,completed);
});
test('an exact completed pair offers only optional continuation, even if fresh metadata is unavailable',()=>{
 const session=fixture({whole:true,draft:bounds,crop:true});session.patch('tomato',{ready:false});const descriptor=next(session);
 assert.equal(descriptor.phase,'complete');assert.deepEqual(descriptor.action,{kind:'tool',id:'duel',label:'Continue to Flowers'});assert.match(descriptor.detail,/optional/i);assert.match(descriptor.detail,/does not run/i);
});
test('saved replay exposes optional real controls without suggesting native inference',()=>{
 const session=fixture();session.setReplay('tomato',true);const descriptor=next(session);assert.equal(descriptor.phase,'inspect');assert.equal(descriptor.action.id,'tomato-native');assert.match(descriptor.detail,/saved replay/i);assert.match(descriptor.detail,/no model|does not run/i);
});
test('a rejected new photo is blocked and cannot run the retained preceding bytes',()=>{
 const session=fixture({whole:true,draft:bounds,crop:true}),version=session.beginSelection('tomato');session.failSelection('tomato',version);const descriptor=next(session);assert.equal(descriptor.phase,'blocked');assert.deepEqual(descriptor.action,{kind:'control',id:'choose-source',label:'Choose a photograph'});assert.match(descriptor.detail,/Own photo/);assert.match(descriptor.detail,/previous/i);
});
test('a valid new photo requires a new whole Run, not an old crop result',()=>{
 const session=fixture({whole:true,draft:bounds,crop:true}),version=session.beginSelection('tomato');session.acceptSelection('tomato',version,{image:{...image,sha256:'b'.repeat(64)},width:400,height:300,source:null});
 const descriptor=next(session);assert.equal(descriptor.phase,'ready');assert.equal(descriptor.action.id,'tomato-whole');
});
test('a terminal failed crop is not Complete and describes a separate explicit new click',()=>{
 const session=fixture({whole:true,draft:bounds,crop:true}),row=session.getSnapshot().tomato;session.patch('tomato',{intents:{...row.intents,crop:2},error:'Generated failed attempt'});
 const descriptor=next(session);assert.equal(descriptor.phase,'ready');assert.equal(descriptor.action.id,'tomato-crop');assert.match(descriptor.detail,/failed/i);assert.match(descriptor.detail,/explicit/i);
});
for(const status of ['checking','submitting','queued','running','recovering'])test(status+' owner never exposes a second Run or recovery action',()=>{
 const session=fixture();session.running=true;session.publish({working:{task:'tomato',kind:'original',status,requestId:status==='checking'?null:id}});const descriptor=next(session);assert.equal(descriptor.phase,'waiting');assert.equal(descriptor.action,null);if(status==='queued')assert.match(descriptor.title,/queued/i);if(status==='running')assert.match(descriptor.title,/processing/i);if(status==='recovering')assert.match(descriptor.detail,/GET|same request/i);
});
test('known pending recovery precedes readiness, replay and changed-photo state, using no fresh Run',()=>{
 const session=fixture({ready:false});pending(session);session.setReplay('tomato',true);const version=session.beginSelection('tomato');session.acceptSelection('tomato',version,{image:{...image,sha256:'b'.repeat(64)},width:400,height:300,source:null});
 const descriptor=next(session);assert.equal(session.busy,true);assert.equal(descriptor.phase,'recover');assert.deepEqual(descriptor.action,{kind:'control',id:'tomato-recover',label:'Recover known request'});assert.match(descriptor.detail,/GET/);assert.match(descriptor.detail,/no new|not submit/i);
});
test('active recovery waits, and unknown or incomplete ownership cannot expose recovery or a fresh Run',()=>{
 const session=fixture();pending(session);session.running=true;session.publish({working:{task:'tomato',kind:'original',status:'recovering',requestId:id}});assert.equal(next(session).action,null);
 const orphan=fixture();orphan.client.request={id,task:'tomato',status:'uncertain'};assert.equal(next(orphan).phase,'blocked');assert.equal(next(orphan).action,null);
 const incomplete=fixture();incomplete.publish({pending:{task:'tomato',kind:'original',requestId:id}});assert.equal(next(incomplete).phase,'blocked');assert.equal(next(incomplete).action,null);
});
test('active drawing waits; retained evidence and Flowers fallback are model-free navigation',()=>{
 const session=fixture({whole:true});assert.equal(next(session,{editing:true}).phase,'waiting');assert.equal(next(session,{editing:true}).action,null);
 const inspect=next(session,{inspecting:true});assert.equal(inspect.phase,'inspect');assert.deepEqual(inspect.action,{kind:'scene',id:'tomato',label:'Return to my photo'});assert.match(inspect.detail,/no model|does not run/i);
 const flowers=next(session,{task:'flowers',tool:'compare'});assert.equal(flowers.phase,'inspect');assert.equal(flowers.action.kind,'tool');assert.equal(flowers.action.id,'duel');
 const flowerPanel=next(session,{task:'flowers',tool:'compare',inspecting:true});assert.equal(flowerPanel.phase,'inspect');assert.deepEqual(flowerPanel.action,{kind:'tool',id:'duel',label:'Open Flowers comparison'});assert.match(flowerPanel.detail,/does not run/i);
});
test('descriptor is closed, frozen, bounded and deterministic; reading never publishes or operates',()=>{
 const session=fixture({whole:true,draft:bounds,crop:true}),before=session.getSnapshot(),copy=structuredClone(before),request=session.client.request,old=globalThis.fetch;let published=0;
 session.subscribe(()=>published++);globalThis.fetch=()=>assert.fail('Guide cannot fetch');
 try{const descriptor=next(session);assert.deepEqual(Object.keys(descriptor).sort(),['action','detail','phase','stamp','title']);assert.deepEqual(Object.keys(descriptor.action).sort(),['id','kind','label']);assert.ok(Object.isFrozen(descriptor));assert.ok(Object.isFrozen(descriptor.action));assert.ok(descriptor.stamp.length>0&&descriptor.stamp.length<=2048);assert.ok(descriptor.title.length<=120&&descriptor.detail.length<=512);assert.ok(!JSON.stringify(descriptor).includes(image.encoded));for(let i=0;i<5;i++)assert.deepEqual(next(session),descriptor);assert.equal(session.getSnapshot(),before);assert.deepEqual(before,copy);assert.equal(session.client.request,request);assert.equal(published,0);}
 finally{globalThis.fetch=old;}
});
test('stamp changes with exact source, selection, draft, intent, mode and readiness facts',()=>{
 const mutations=[row=>({candidate:{...row.candidate,image:{...row.candidate.image,sha256:'b'.repeat(64)}}}),row=>({selectionVersion:row.selectionVersion+1}),row=>({draftRevision:row.draftRevision+1}),()=>({draft:[20,30,120,130]}),row=>({intents:{...row.intents,crop:row.intents.crop+1}}),()=>({replay:true}),()=>({ready:false}),()=>({checking:true}),()=>({reading:true}),()=>({error:'Generated failure'}),()=>({inputError:'Generated input failure'})];
 for(const mutate of mutations){const session=fixture({whole:true,draft:bounds,crop:true}),before=next(session).stamp;session.patch('tomato',mutate(session.getSnapshot().tomato));assert.notEqual(next(session).stamp,before);}
 const session=fixture();for(const options of [{view:1},{tool:'surroundings'},{editing:true},{inspecting:true}])assert.notEqual(next(session,options).stamp,next(session).stamp);
});
test('stamp binds complete request IDs and owner state, not just a visible ID prefix',()=>{
 const session=fixture();pending(session);const before=next(session).stamp,newId=id.slice(0,-1)+'2';session.client.request={...session.client.request,id:newId};session.publish({pending:{...session.getSnapshot().pending,requestId:newId}});assert.notEqual(next(session).stamp,before);
 const known=next(session).stamp;session.client.request.status='interrupted';assert.notEqual(next(session).stamp,known);
});
