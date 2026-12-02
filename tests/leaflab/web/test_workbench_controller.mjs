import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/workbench.mjs',import.meta.url);
const c=existsSync(url)?await import(url):{};
const item={id:'a',title:'Leaf A',dataset_label:'early_blight',source:'plantseg',split:'train',provenance:{kind:'admitted_source'}};
function setup(api,isActive=()=>true){const handlers={};const main={innerHTML:'',addEventListener(type,handler){handlers[type]=handler;},classList:{add(){},remove(){}},querySelector(){return null;},focus(){}};return {main,handlers,w:c.createWorkbench?.({api,main,isActive,notice(){},navigate(){},newId:()=> 'command-a'})};}
test('opening decision data and local filters never initiates inference',async()=>{
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return {datasets:[],models:[],limitations:[]};});
 assert.ok(w);await w.enter('decision');w.setExecution('local_cpu');assert.equal(calls.length,1);assert.equal(calls[0][0],'/api/workbench/decision');
});
test('image selection reads source metadata/history only and ignores a late prior item',async()=>{
 let release;const {w}=setup(async path=>{if(path==='/api/evidence/items/a')return new Promise(r=>release=r);if(path.startsWith('/api/workbench/runs'))return {runs:[]};return {...item,id:'b'};});
 assert.ok(w);const first=w.openItem('a');await w.openItem('b');release(item);await first;assert.equal(w.state.item.id,'b');
});
test('preview uses a preview route only and stale preview is discarded after transform change',async()=>{
 let release;const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return new Promise(r=>release=r);});
 assert.ok(w);w.state.item=item;const promise=w.preview();w.setTransform({kind:'brightness',factor:1});release({mime:'image/jpeg',image_base64:'AAA'});await promise;
 assert.equal(w.state.preview,null);assert.equal(calls[0][0],'/api/workbench/preview');
});
test('explicit run binds immutable source/model/transform and blocks duplicates',async()=>{
 let release;const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return new Promise(r=>release=r);});
 assert.ok(w);w.state.item=item;const running=w.run();await assert.rejects(w.run(),/active|confirm/i);
 release({id:'r',status:'queued',item_id:'a',command_id:'command-a'});await running;
 assert.deepEqual(calls[0][1].body,{command_id:'command-a',item_id:'a',model_id:'compact',transform:{kind:'blur',radius:1}});assert.equal(w.state.activeRun,'r');
});
test('uncertain launch is not blindly retried; reconciliation recovers saved command',async()=>{
 let fail=true;const {w}=setup(async(path,opts)=>{if(opts?.method==='POST')throw Error('Connection lost');return {runs:fail?[]:[{id:'r',status:'completed',item_id:'a',command_id:'command-a'}]};});
 assert.ok(w);w.state.item=item;await assert.rejects(w.run(),/Connection lost/);await assert.rejects(w.run(),/confirm/i);await w.reconcile();assert.ok(w.state.uncertain);fail=false;await w.reconcile();assert.equal(w.state.uncertain,null);assert.equal(w.state.runs[0].id,'r');
});
test('background polling preserves a different page and the selected image',async()=>{
 const {w,main}=setup(async()=>({id:'r',item_id:'a',status:'completed'}),()=>false);
 assert.ok(w);w.state.activeRun='r';w.state.item={...item,id:'b'};main.innerHTML='Saved cases';await w.tick();assert.equal(main.innerHTML,'Saved cases');assert.equal(w.state.item.id,'b');assert.equal(w.state.activeRun,null);
});
test('late decision errors cannot replace a departed page',async()=>{
 let reject;const {w,main}=setup(()=>new Promise((_,r)=>reject=r));assert.ok(w);const load=w.enter('decision');w.leave();main.innerHTML='Cases';reject(Error('offline'));await load;assert.equal(main.innerHTML,'Cases');
});
test('known refused requests release submission lock, unlike uncertain network failures',async()=>{
 const {w}=setup(async()=>{throw Object.assign(Error('Another analysis is active'),{status:409});});
 w.state.item=item;await assert.rejects(w.run(),/active/);assert.equal(w.state.uncertain,null);assert.equal(w.state.submitting,false);
});
test('saved history can paginate and reconcile a command beyond the first page',async()=>{
 const calls=[];const {w}=setup(async path=>{calls.push(path);return path.includes('offset=50')?{runs:[{id:'r',item_id:'a',status:'completed',command_id:'command-a'}],total:51,offset:50,has_more:false}:{runs:[],total:51,offset:0,has_more:true};});
 w.state.uncertain={command_id:'command-a'};await w.reconcile();assert.equal(w.state.uncertain,null);assert.ok(calls.some(p=>p.includes('offset=50')));
 await w.loadHistory(50);assert.equal(w.state.historyOffset,50);assert.equal(w.state.historyTotal,51);assert.equal(w.state.history[0].id,'r');
});
test('polling does not steal the selected historic result or replace an edited form',async()=>{
 const {w,main}=setup(async()=>({id:'r',item_id:'a',status:'completed'}));
 w.state.item=item;w.state.runs=[{id:'old',item_id:'a',status:'completed'}];w.state.selectedRun='old';w.state.activeRun='r';
 main.querySelector=selector=>selector===':focus'?{matches:()=>true}:null;main.innerHTML='editing';
 await w.tick();assert.equal(w.state.selectedRun,'old');assert.equal(main.innerHTML,'editing');
});
test('input draft survives polling, blur and rendering; run submits the edited value',async()=>{
 const originalFormData=globalThis.FormData;let sent;const form={fields:{kind:'blur',radius:'2'}};
 globalThis.FormData=class {constructor(f){this.f=f;}[Symbol.iterator](){return Object.entries(this.f.fields)[Symbol.iterator]();}};
 try{
  const {w,main,handlers}=setup(async(path,opts)=>{if(opts){sent=opts.body;return {id:'new',item_id:'a',status:'queued'};}return {id:'r',item_id:'a',status:'completed'};});
  w.state.page='lab';w.state.item=item;w.state.activeRun='r';let focused=true;
  main.querySelector=selector=>selector==='#wb-transform-form'?form:selector===':focus'&&focused?{matches:()=>true}:null;
  handlers.input({target:{closest:()=>form,id:'radius'}});await w.tick();focused=false;handlers.focusout();await Promise.resolve();
  assert.match(main.innerHTML,/name="radius"[^>]*value="2"/);await w.run();assert.equal(sent.transform.radius,2);
  form.fields.radius='';handlers.input({target:{closest:()=>form,id:'radius'}});w.render();assert.match(main.innerHTML,/name="radius"[^>]*value=""/);
 }finally{globalThis.FormData=originalFormData;}
});
test('lab collection is train-only and a saved-case item is refused at selection',async()=>{
 const calls=[];const {w}=setup(async path=>{calls.push(path);if(path.includes('/collection?'))return {items:[],total:0};if(path.startsWith('/api/workbench/runs'))return {runs:[]};return {...item,source:'saved_case',split:'user_supplied',provenance:{kind:'saved_case'}};});
 await w.enter('lab');assert.ok(calls.some(p=>p.includes('/collection?')&&p.includes('split=train')));
 await assert.rejects(w.openItem('saved'),/source-training/);assert.equal(w.state.item,null);
});
