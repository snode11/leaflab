import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const viewURL=new URL('../../../src/leaflab/web/assistant-view.mjs',import.meta.url);
const controllerURL=new URL('../../../src/leaflab/web/assistant.mjs',import.meta.url);
const v=existsSync(viewURL)?await import(viewURL):{};
const c=existsSync(controllerURL)?await import(controllerURL):{};
const item={id:'a',image_sha256:'1'.repeat(64),collection_id:'source',group_id:'g1'};
const result={kind:'find',query:{query_text:'yellow edges'},index_id:'idx',encoder_identity:{model:'OpenCLIP'},matches:[{item_id:'a',rank:1,similarity:.23,image_sha256:item.image_sha256}]};
function setup(api,isActive=()=>true,navigate=()=>{}){
 const handlers={};const main={innerHTML:'',addEventListener(k,f){handlers[k]=f;},classList:{add(){},remove(){}},querySelector(){return null;},focus(){}};
 return {main,handlers,w:c.createAssistant?.({api,main,isActive,notice(){},navigate,newId:()=> 'command_1'})};
}
test('Find is ready for an ordinary search without questions or labeling',()=>{
 const html=v.findView?.({collections:[{id:'source',name:'Existing image library',count:580}],collectionId:'source',items:[item],query:''})??'';
 assert.match(html,/Find images/);assert.match(html,/580/);assert.match(html,/Search/);
 assert.match(html,/assistant\/items\/a\/preview/);assert.doesNotMatch(html,/textarea|suggested_label|Answer the question|Select a model/i);
});
test('retrieval results display ranking rather than a fabricated probability',()=>{
 const html=v.findView?.({collections:[],result,query:'yellow edges',items:[]})??'';
 assert.match(html,/yellow edges/);assert.match(html,/Related images|matches/i);
 assert.doesNotMatch(html,/23%|confidence|correctness probability/i);
});
test('description renders exact text safely and missing generation is explicit',()=>{
 const html=v.understandView?.({item,description:{kind:'describe',text:'<img onerror=x> visible content',identity:{model:'Qwen4B'}},readiness:{describe:{status:'ready'}}})??'';
 assert.match(html,/&lt;img onerror=x&gt;/);assert.doesNotMatch(html,/<img onerror=x>/);
 const missing=v.understandView?.({item,readiness:{describe:{status:'unavailable',reason:'Local generation unavailable.'}}})??'';
 assert.match(missing,/unavailable/i);assert.doesNotMatch(missing,/early blight|This image shows/i);
});
test('saved results offer the actual record exports without a model run',()=>{
 const saved={id:'saved1',title:'My reference',created_at:'2026-10-01',item_id:'a',snapshot:{result,item}};
 const html=v.savedView?.({saved:[saved],selectedSaved:saved})??'';
 assert.match(html,/My reference/);assert.match(html,/saved\/saved1\/export\?format=html/);assert.match(html,/format=json/);
});
test('opening app destinations reads metadata and never submits inference',async()=>{
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return path.endsWith('/collections')?{collections:[{id:'source',count:580}]}:path.includes('/items?')?{items:[item]}:path.endsWith('/jobs')?{jobs:[]}:{};});
 assert.ok(w);await w.enter('find');assert.ok(calls.length);assert.ok(calls.every(([,opts])=>!opts));
});
test('search submits one exact query and prevents a duplicate while active',async()=>{
 let release;const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return new Promise(r=>release=r);});
 assert.ok(w);w.state.collectionId='source';w.state.query='yellow edges';
 const request=w.search();await assert.rejects(w.search(),/active|working|pending/i);
 release({id:'j1',kind:'find',status:'queued',request:{collection_id:'source',query_text:'yellow edges'}});await request;
 assert.deepEqual(calls[0][1].body,{command_id:'command_1',collection_id:'source',query_text:'yellow edges'});
 assert.equal(w.state.activeJob.id,'j1');
});
test('late selected-image metadata cannot replace a newer selection',async()=>{
 let release;const {w}=setup(path=>path.endsWith('/a')?new Promise(r=>release=r):Promise.resolve({...item,id:'b'}));
 assert.ok(w);const old=w.openItem('a');await w.openItem('b');release(item);await old;
 assert.equal(w.state.item.id,'b');
});
test('automatic description needs only the selected image ID',async()=>{
 let body;const {w}=setup(async(path,opts)=>{body=opts.body;return {id:'d1',kind:'describe',status:'queued'};});
 assert.ok(w);w.state.item=item;await w.describe();
 assert.deepEqual(body,{command_id:'command_1',item_id:'a'});
});
test('job completion from an edited query does not replace the current search',async()=>{
 const {w}=setup(async()=>({id:'j1',kind:'find',status:'completed',result}));
 assert.ok(w);w.state.activeJob={id:'j1',kind:'find',status:'running'};w.state.jobQuery='yellow edges';w.state.query='new search';
 await w.tick();assert.equal(w.state.result,null);assert.equal(w.state.activeJob,null);
});
test('completion polling preserves another destination and entered text',async()=>{
 const {w,main}=setup(async()=>({id:'j1',kind:'find',status:'completed',result}),()=>false);
 assert.ok(w);w.state.activeJob={id:'j1',kind:'find',status:'running'};w.state.jobQuery=w.state.query='yellow edges';main.innerHTML='Other destination';
 await w.tick();assert.equal(main.innerHTML,'Other destination');assert.equal(w.state.query,'yellow edges');
});
test('uncertain submission is reconciled by command identity before another run',async()=>{
 let fail=true;const {w}=setup(async(path,opts)=>{if(opts)throw Error('Lost connection');return {jobs:fail?[]:[{id:'j1',command_id:'command_1',kind:'find',status:'completed',result}]};});
 assert.ok(w);w.state.query='yellow edges';w.state.collectionId='source';await assert.rejects(w.search());await assert.rejects(w.search(),/confirm|uncertain|pending/i);
 await w.reconcile();assert.ok(w.state.uncertain);fail=false;await w.reconcile();assert.equal(w.state.uncertain,null);
});
test('leaving during a page load discards its late error',async()=>{
 let reject;const {w,main}=setup(()=>new Promise((_,r)=>reject=r));assert.ok(w);
 const open=w.enter('saved');w.leave();main.innerHTML='Model lab';reject(Error('Unavailable'));await open;assert.equal(main.innerHTML,'Model lab');
});
test('image save is enabled only for a result that includes the selected image',()=>{
 const html=v.findView({collections:[],item:{...item,id:'outside'},result,resultJob:'j1'});
 assert.match(html,/data-assistant="save"[^>]*disabled/);
 const included=v.findView({collections:[],item,result,resultJob:'j1'});
 assert.doesNotMatch(included,/data-assistant="save"[^>]*disabled/);
});
test('reopening a live query restores its request without publishing it over edited text',async()=>{
 const {w}=setup(async path=>path.endsWith('/collections')?[]:path.endsWith('/jobs')?[{id:'j1',kind:'find',status:'running',request:{collection_id:'source',query_text:'yellow edges'}}]:path.includes('/items?')?{items:[]}:{});
 await w.enter('find');assert.equal(w.state.query,'yellow edges');assert.equal(w.state.jobQuery,'yellow edges');
});
test('submitting with Enter ends query editing so job progress can render',async()=>{
 let blurred=false;
 const {w,main,handlers}=setup(async()=>({id:'j1',kind:'find',status:'queued'}));
 main.querySelector=selector=>selector==='#ai-query'?{blur(){blurred=true;}}:null;
 w.state.query='yellow edges';
 handlers.submit({target:{id:'ai-search-form'},preventDefault(){}});
 await Promise.resolve();assert.equal(blurred,true);assert.equal(w.state.query,'yellow edges');
});
test('opening a saved match enters Find with its image rather than an inert selection',async()=>{
 const destinations=[];const {w,handlers}=setup(async()=>item,()=>true,x=>destinations.push(x));
 w.state.page='saved';handlers.click({target:{closest:()=>({dataset:{assistant:'open',id:'a'}})}});
 await Promise.resolve();await Promise.resolve();assert.equal(w.state.item.id,'a');assert.deepEqual(destinations,['find']);
});
test('a late saved-match selection does not navigate after leaving',async()=>{
 let release;const destinations=[];const {w,handlers}=setup(()=>new Promise(r=>release=r),()=>true,x=>destinations.push(x));
 w.state.page='saved';handlers.click({target:{closest:()=>({dataset:{assistant:'open',id:'a'}})}});
 w.leave();release(item);await Promise.resolve();await Promise.resolve();assert.deepEqual(destinations,[]);
});
