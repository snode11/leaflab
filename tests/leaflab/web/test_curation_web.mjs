import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const viewURL=new URL('../../../src/leaflab/web/curation-view.mjs',import.meta.url);
const controllerURL=new URL('../../../src/leaflab/web/curation.mjs',import.meta.url);
const views=existsSync(viewURL)?await import(viewURL):{};
const controls=existsSync(controllerURL)?await import(controllerURL):{};
const selection={method_id:'search_order',requested_count:12,returned_count:2,shortage:10,selected_ids:['a','b'],automatic_selected_ids:['a','b'],manual_edits:{locked_ids:[],excluded_ids:[]},items:[{item_id:'a',original_rank:1},{item_id:'b',original_rank:2}]};
const result={kind:'curation',query:{collection_id:'source',query_text:'brown spots',count:12,method_id:'search_order'},selection,items:[],experimental:false};
const saved={id:'s1',title:'My references',parent_revision_id:null,result,job_id:'j1'};
function setup(api,isActive=()=>true){
 const handlers={};const main={innerHTML:'',classList:{add(){},remove(){}},querySelector(){return null;},addEventListener(k,f){handlers[k]=f;}};
 let next=0;const notices=[];
 return {main,handlers,notices,w:controls.createCuration?.({api,main,isActive,notice:(...args)=>notices.push(args),newId:()=> 'cmd_'+(++next)})};
}
test('collection editor offers a useful task without research questions',()=>{
 const html=views.curationView?.({query:'',collections:[{id:'source',name:'Existing library',count:580}],collectionId:'source',count:12,methodId:'search_order',saved:[]})??'';
 assert.match(html,/Build a collection/);assert.match(html,/Build collection/);
 assert.match(html,/value="6"/);assert.match(html,/value="12"/);assert.match(html,/value="24"/);
 assert.doesNotMatch(html,/questionnaire|rate relevance|disease label|Answer the question/i);
 assert.match(html,/Specialist selection.*experimental/i);
 assert.match(html,/<label[^>]+for="curation-query"/);
});
test('actual counts, query and selected images are shown without quality scores',()=>{
 const html=views.curationView?.({query:'brown spots',result,saved:[],count:12,methodId:'search_order'})??'';
 assert.match(html,/2 of 12/);assert.match(html,/brown spots/);assert.match(html,/10 fewer/);
 assert.match(html,/assistant\/items\/a\/preview/);assert.match(html,/Keep/);assert.match(html,/Replace/);
 assert.doesNotMatch(html,/accuracy|confidence|proven better/i);
});
test('unknown query and title text is escaped; saved snapshot exports need no model',()=>{
 const html=views.curationView?.({query:'<img onerror=x>',result,selectedSaved:{...saved,title:'<svg onload=x>'},saved:[saved],count:12})??'';
 assert.doesNotMatch(html,/<img onerror=x>|<svg onload=x>/);
 assert.match(html,/&lt;svg onload=x&gt;/);assert.match(html,/collections\/s1\/export\?format=html/);
 assert.match(html,/format=csv/);assert.match(html,/format=json/);
});
test('experimental method and changed selections are explicit',()=>{
 const html=views.curationView?.({result:{...result,experimental:true,selection:{...selection,method_id:'C5',user_modified:true}},saved:[]})??'';
 assert.match(html,/experimental/i);assert.match(html,/Edited selection/);assert.doesNotMatch(html,/guaranteed|verified quality/i);
});
test('unknown write outcome blocks duplicate actions and offers reconciliation',()=>{
 const html=views.curationView?.({uncertain:{command_id:'x'},saved:[]})??'';
 assert.match(html,/Check request/);assert.match(html,/data-curation="build"[^>]*disabled/);
});
test('opening collections is read-only and stale page failures are discarded',async()=>{
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return {collections:[],jobs:[]};});
 assert.ok(w);await w.enter();assert.ok(calls.length);assert.ok(calls.every(([,opts])=>!opts));
 let fail;const other=setup(()=>new Promise((_,reject)=>fail=reject));const pending=other.w.enter();other.w.leave();other.main.innerHTML='Find';fail(Error('late'));
 await pending;assert.equal(other.main.innerHTML,'Find');
});
test('build submits one exact request and prevents duplicate starts',async()=>{
 let release;const calls=[];const {w}=setup((path,opts)=>{calls.push([path,opts]);return new Promise(r=>release=r);});
 assert.ok(w);w.state.query='brown spots';const pending=w.build();await assert.rejects(w.build(),/active|pending|working/i);
 release({id:'j1',status:'queued',request:result.query});await pending;
 assert.deepEqual(calls[0],[ '/api/curation/build',{method:'POST',body:{command_id:'cmd_1',collection_id:'source',count:12,method_id:'search_order',query_text:'brown spots'}}]);
});
test('image query uses its existing identity, not an invented caption',async()=>{
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return {id:'j1',status:'queued'};});
 assert.ok(w);w.seed({collection_id:'source',image_id:'image_a'});await w.build();
 assert.equal(calls[0][1].body.image_id,'image_a');assert.ok(!('query_text' in calls[0][1].body));
});
test('late job result cannot replace an edited request or another page',async()=>{
 const {w,main}=setup(async()=>({id:'j1',status:'completed',result}),()=>false);
 assert.ok(w);w.state.activeJob={id:'j1',status:'running',request:result.query};w.state.query='different';main.innerHTML='Other page';
 await w.tick();assert.equal(w.state.result,null);assert.equal(main.innerHTML,'Other page');
});
test('uncertain build reconciles by command identity without issuing another POST',async()=>{
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);if(opts)throw Error('Connection lost');return {jobs:[{id:'j1',command_id:'cmd_1',status:'completed',request:result.query,result}]};});
 assert.ok(w);w.state.query='brown spots';await assert.rejects(w.build());await assert.rejects(w.build(),/confirm|uncertain|pending/i);
 await w.reconcile();assert.equal(w.state.uncertain,null);assert.equal(w.state.result.selection.selected_ids[0],'a');assert.equal(calls.filter(([,o])=>o).length,1);
});
test('reopening a saved collection uses its snapshot with no feature job',async()=>{
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return saved;});
 assert.ok(w);await w.openSaved('s1');assert.equal(w.state.selectedSaved.id,'s1');assert.deepEqual(w.state.result,result);assert.ok(calls.every(([,o])=>!o));
});
test('manual keep sends full edit sets and retains an undo parent',async()=>{
 const calls=[];const changed={...saved,id:'s2',parent_revision_id:'s1'};
 const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return opts?changed:saved;});await w.openSaved('s1');await w.edit('keep','a');
 assert.deepEqual(calls[1][1].body,{command_id:'cmd_1',job_id:'j1',title:'My references',parent_revision_id:'s1',locked_ids:['a'],excluded_ids:[]});
 await w.undo();assert.equal(calls[2][0],'/api/curation/collections/s1');assert.ok(!calls[2][1]);
});
test('first manual edit can restore the automatic set without rerunning features',async()=>{
 const first={...saved,result:{...result,selection:{...selection,user_modified:true,manual_edits:{locked_ids:[],excluded_ids:['a']}}}};
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return opts?{...saved,id:'restored',parent_revision_id:'s1'}:first;});
 await w.openSaved('s1');const html=views.curationView({...w.state,saved:[]});
 assert.match(html,/data-curation="undo"[^>]*>/);assert.doesNotMatch(html,/data-curation="undo"[^>]*disabled/);
 await w.undo();assert.equal(calls[1][0],'/api/curation/collections');
 assert.deepEqual(calls[1][1].body.locked_ids,[]);assert.deepEqual(calls[1][1].body.excluded_ids,[]);
 assert.equal(calls[1][1].body.parent_revision_id,'s1');assert.equal(w.state.selectedSaved.id,'restored');
});
test('replace excludes its current identity but cannot silently drop a kept image',async()=>{
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return saved;});await w.openSaved('s1');await w.edit('replace','b');
 assert.deepEqual(calls[1][1].body.excluded_ids,['b']);
 w.state.result={...result,selection:{...selection,manual_edits:{locked_ids:['a'],excluded_ids:[]}}};
 await assert.rejects(w.edit('replace','a'),/Unkeep/);assert.equal(calls.length,2);
});
test('uncertain save recovers the exact revision without new inference or another save',async()=>{
 let posts=0;const {w}=setup(async(path,opts)=>{if(opts){posts++;throw Error('lost');}return {collections:[{...saved,command_id:'cmd_1'}]};});
 w.state.result=result;w.state.resultJob='j1';await assert.rejects(w.save());await assert.rejects(w.save(),/pending/);await w.reconcile();
 assert.equal(posts,1);assert.equal(w.state.selectedSaved.id,'s1');assert.equal(w.state.uncertain,null);
});
test('late saved record response is discarded after leaving',async()=>{
 let release;const {w,main}=setup(()=>new Promise(r=>release=r));const pending=w.openSaved('s1');w.leave();main.innerHTML='Other view';release(saved);await pending;
 assert.equal(w.state.selectedSaved,null);assert.equal(main.innerHTML,'Other view');
});
test('current collection remains available when a new request is cancelled',async()=>{
 const {w}=setup(async()=>({id:'j2',status:'cancelled'}));w.state.result=result;w.state.activeJob={id:'j2',status:'running'};await w.cancel();
 assert.equal(w.state.result,result);assert.equal(w.state.activeJob,null);assert.match(w.state.error,/cancelled/);
});
test('non-submit buttons inside build form explicitly use button type',()=>{
 const html=views.curationView({imageId:'a',saved:[]});assert.match(html,/data-curation="clear-image"[^>]*type="button"/);
});
test('navigation and Find entrypoint lead to the real collection module',()=>{
 const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 const find=readFileSync(new URL('../../../src/leaflab/web/assistant-view.mjs',import.meta.url),'utf8');
 assert.match(app,/createCuration/);assert.match(app,/curation\.tick\(/);assert.match(html,/data-page="curation"/);assert.match(find,/Build collection/);
});
for(const method of ['C0','C1'])test('saved '+method+' is displayed and rebuilt as its real research control',async()=>{
 const control={...saved,result:{...result,experimental:true,query:{...result.query,method_id:method},selection:{...selection,method_id:method}}};
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return opts?{id:'j2',status:'queued'}:control;});
 await w.openSaved('s1');const html=views.curationView(w.state);
 assert.match(html,new RegExp('value="'+method+'" selected'));
 assert.match(html,new RegExp('Research control '+method));
 assert.doesNotMatch(html,/value="search_order" selected/);
 await w.build();assert.equal(calls[1][1].body.method_id,method);
});
