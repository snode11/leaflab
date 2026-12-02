import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/testbench.mjs',import.meta.url);
const c=existsSync(url)?await import(url):{};
const caps={models:{compact:{available:true},dino:{available:true}},qwen:{available:false,runtime_verified:false}};
const image={image_id:'i1',origin:'user_upload',original_sha256:'a'.repeat(64),width:10,height:10};
const run={id:'r1',kind:'specialist',status:'completed',images:[image],models:['compact','dino'],steps:[],children:[],counts:{}};
const selective={id:'s1',status:'completed',image,result:{status:'unavailable',error:'policy_unavailable'}};
function setup(api,active=()=>true){let counter=0;const handlers={},main={innerHTML:'',classList:{add(){},remove(){}},querySelector(){return null;},querySelectorAll(){return [];},addEventListener(k,fn){handlers[k]=fn;}};const downloads=[];return {main,handlers,downloads,w:c.createTestbench?.({api,main,notice(){},isActive:active,newId:()=>`cmd${++counter}`,readFile:async f=>f.base64||'AAA',download:url=>downloads.push(url)})};}
test('opening and browsing samples only reads metadata',async()=>{
 const calls=[];const {w}=setup(async(path,opts)=>{calls.push([path,opts]);return path.includes('capabilities')?caps:{items:[]};});assert.ok(w);await w.enter();await w.samples();
 assert.deepEqual(w.state.models,['compact','dino']);assert.ok(calls.every(([,opts])=>!opts||opts.method==='GET'));
});
test('missing model does not silently select a different run',async()=>{
 const {w}=setup(async()=>({...caps,models:{compact:{available:true},dino:{available:false}}}));assert.ok(w);await w.enter();assert.deepEqual(w.state.models,[]);
});
test('sequential import retains good inputs while rejecting another',async()=>{
 const sent=[];const {w}=setup(async(path,opts)=>{sent.push([path,opts?.body]);if(opts?.body?.filename==='broken.png')throw Object.assign(Error('Invalid image'),{status:400});return {case_id:'case1',image};});assert.ok(w);
 await w.importFiles([{name:'good.jpg',size:5,type:'image/jpeg'},{name:'bad.heic',size:4,type:'image/heic'},{name:'broken.png',size:5,type:'image/png'}]);
 assert.equal(w.state.selection.images.length,1);assert.equal(w.state.rejected.length,2);assert.equal(sent.length,2);assert.equal(sent[0][1].batch_id,sent[1][1].batch_id);
});
test('uncertain import reconciles same command without duplicating a POST',async()=>{
 let posts=0;const {w}=setup(async(path,opts)=>{if(opts){posts++;throw Error('Lost');}assert.match(path,/imports\/by-command/);return {case_id:'case1',image};});assert.ok(w);
 await w.importFiles([{name:'a.jpg',size:3,type:'image/jpeg'}]);assert.equal(posts,1);assert.equal(w.state.pending,null);assert.equal(w.state.selection.images.length,1);
});
test('unconfirmed import preserves request and blocks another import',async()=>{
 let posts=0;const {w}=setup(async(path,opts)=>{if(opts)posts++;throw Error('Offline');});assert.ok(w);await assert.rejects(w.importFiles([{name:'a.jpg',size:3,type:'image/jpeg'}]));
 const pending=w.state.pending;await assert.rejects(w.importFiles([{name:'b.jpg',size:3,type:'image/jpeg'}]));assert.equal(w.state.pending,pending);assert.equal(posts,1);
});
test('only explicit check starts immutable selected run and double clicks refuse',async()=>{
 let release,sent;const {w}=setup(async(path,opts)=>{sent=opts.body;return new Promise(r=>release=r);});assert.ok(w);w.state.selection={case_id:'case1',images:[image]};w.state.models=['compact','dino'];w.state.capabilities=caps;
 const first=w.run();await assert.rejects(w.run(),/active|pending|finish/i);w.state.selection={case_id:'other',images:[]};release({run});await first;
 assert.deepEqual(sent.image_ids,['i1']);assert.equal(sent.case_id,'case1');assert.deepEqual(sent.models,['compact','dino']);assert.equal(w.state.run.id,'r1');
});
test('uncertain run resolves by command without a second submission',async()=>{
 let posts=0;const {w}=setup(async(path,opts)=>{if(opts){posts++;throw Error('Connection lost');}assert.match(path,/runs\/by-command/);return {run};});assert.ok(w);w.state.selection={case_id:'case1',images:[image]};w.state.models=['compact'];w.state.capabilities=caps;
 await w.run();assert.equal(posts,1);assert.equal(w.state.run.id,'r1');assert.equal(w.state.pending,null);
});
test('late run response does not replace a departed page or another selected result',async()=>{
 let release;const {w,main}=setup(async(path,opts)=>opts?new Promise(r=>release=r):{run:{...run,id:'other'}});assert.ok(w);w.state.selection={case_id:'case1',images:[image]};w.state.models=['compact'];w.state.capabilities=caps;
 const first=w.run();w.leave();main.innerHTML='Evidence';release({run});await first;assert.equal(main.innerHTML,'Evidence');assert.equal(w.state.run,null);
});
test('live Qwen requires verified capability and submits original identity only',async()=>{
 let sent;const {w}=setup(async(path,opts)=>{sent=[path,opts.body];return {run:{...run,id:'child',kind:'qwen',parent_run_id:'r1'}};});assert.ok(w);w.state.run=run;w.state.capabilities=caps;
 await assert.rejects(w.compareQwen('i1'),/unavailable/i);w.state.capabilities={...caps,qwen:{available:true,runtime_verified:true}};await w.compareQwen('i1');
 assert.equal(sent[0],'/api/testbench/runs/r1/qwen');assert.deepEqual(Object.keys(sent[1]).sort(),['command_id','image_id']);assert.equal(sent[1].image_id,'i1');
});
test('saved open and export use retained run, not draft photo or current model',async()=>{
 const {w,downloads}=setup(async()=>({run}));assert.ok(w);await w.openSaved('r1');w.state.models=['dino'];w.state.selection={case_id:'new',images:[]};w.exportRun('json');assert.match(downloads[0],/runs\/r1\/export\?format=json&include_images=0$/);
});
test('preview stale response is ignored when another saved attempt is opened',async()=>{
 let release;const {w}=setup(async path=>path.includes('/preview')?new Promise(r=>release=r):{run:{...run,id:'r2'}});assert.ok(w);w.state.run=run;const first=w.preview('i1','mild_blur');await w.openSaved('r2');release({mime:'image/jpeg',image_base64:'AAA'});await first;assert.equal(w.state.preview,null);
});
test('polling preserves off-screen content and never submits models',async()=>{
 let calls=0;const {w,main}=setup(async()=>{calls++;return {run};},()=>false);assert.ok(w);w.state.run={...run,status:'running'};main.innerHTML='Other screen';await w.tick();assert.equal(calls,1);assert.equal(main.innerHTML,'Other screen');assert.equal(w.state.run.status,'completed');
});
test('returning to bench permits rendering without inferring again',async()=>{const {w,main}=setup(async()=>caps);assert.ok(w);w.leave();await w.enter();assert.match(main.innerHTML,/Check images/);});
test('reversed checkbox selection still sends canonical compact then dino',async()=>{let sent;const {w}=setup(async(path,opts)=>{sent=opts.body;return {run};});w.state.selection={case_id:'case1',images:[image]};w.state.models=['dino','compact'];w.state.capabilities=caps;await w.run();assert.deepEqual(sent.models,['compact','dino']);});
test('renderer restores focus by stable control identity',()=>{let focus=0;const {w,main}=setup(async()=>caps);main.querySelector=selector=>selector===':focus'?{id:'bench-order',dataset:{}}:null;main.querySelectorAll=()=>[{id:'bench-order',dataset:{},focus(){focus++;}}];w.render();assert.equal(focus,1);});
test('sample batch admission is one explicit command for the selected identities',async()=>{let sent;const {w}=setup(async(path,opts)=>{sent=opts.body;return {case_id:'c1',images:[image,{...image,image_id:'i2'}]};});assert.equal(typeof w.selectSamples,'function');await w.selectSamples(['s1','s2']);assert.deepEqual(sent.item_ids,['s1','s2']);assert.equal(w.state.selection.images.length,2);});
test('sample checkbox retains focus during selection redraw',()=>{let focus=0;const {w,main}=setup(async()=>caps);main.querySelector=s=>s===':focus'?{dataset:{benchSample:'s1'}}:null;main.querySelectorAll=()=>[{dataset:{benchSample:'s1'},focus(){focus++;}}];w.render();assert.equal(focus,1);});
test('explicit saved open and preview bring the requested content into view',async()=>{
 const revealed=[];const {w,main}=setup(async path=>path.includes('/preview')?{mime:'image/jpeg',image_base64:'AAA'}:{run});
 main.querySelector=selector=>selector===':focus'?null:{scrollIntoView:()=>revealed.push(selector)};
 await w.openSaved('r1');await w.preview('i1','darker');
 assert.deepEqual(revealed,['.bench-results','.bench-preview']);
});
test('late preview on a departed page never scrolls that page',async()=>{
 let release,scrolled=0;const {w,main}=setup(async()=>new Promise(r=>release=r));w.state.run=run;
 main.querySelector=s=>s===':focus'?null:{scrollIntoView:()=>scrolled++};
 const pending=w.preview('i1','darker');w.leave();release({mime:'image/jpeg',image_base64:'AAA'});await pending;
 assert.equal(scrolled,0);
});
test('selective check sends only one image identity, reopens and exports without inference',async()=>{
 const sent=[];const {w,downloads}=setup(async(path,opts)=>{sent.push([path,opts]);return {job:selective};});
 assert.equal(typeof w.checkSelective,'function');w.state.selection={images:[image]};
 await w.checkSelective('i1');assert.deepEqual(sent[0][1].body,{command_id:'cmd1',image_id:'i1'});
 assert.equal(w.state.selective.id,'s1');w.state.selection={images:[]};await w.openSelective('s1');w.exportSelective('json');
 assert.equal(sent.filter(([,opts])=>opts?.method==='POST').length,1);
 assert.match(downloads[0],/selective\/jobs\/s1\/export\?format=json$/);
});
test('selective lost reply reconciles by command and never repeats POST',async()=>{
 let posts=0;const {w}=setup(async(path,opts)=>{if(opts){posts++;throw Error('lost');}assert.match(path,/selective\/jobs\/by-command/);return {job:selective};});
 assert.equal(typeof w.checkSelective,'function');w.state.selection={images:[image]};await w.checkSelective('i1');
 assert.equal(posts,1);assert.equal(w.state.pending,null);assert.equal(w.state.selective.id,'s1');
});
test('late selective reply does not render or replace departed state',async()=>{
 let release;const {w,main}=setup(async()=>new Promise(r=>release=r));assert.equal(typeof w.checkSelective,'function');
 w.state.selection={images:[image]};const pending=w.checkSelective('i1');w.leave();main.innerHTML='Elsewhere';
 release({job:selective});await pending;assert.equal(main.innerHTML,'Elsewhere');assert.equal(w.state.selective,null);
});
test('selective active job prevents raw and selective double submission',async()=>{
 const {w}=setup(async()=>({job:selective}));assert.equal(typeof w.checkSelective,'function');
 w.state.selective={...selective,status:'running'};w.state.selection={case_id:'case',images:[image]};w.state.models=['compact'];w.state.capabilities=caps;
 await assert.rejects(w.checkSelective('i1'),/active|finish/i);await assert.rejects(w.run(),/active|finish/i);
});
test('selective keyboard focus survives the temporary disabled busy redraw',async()=>{
 let focused=true,restored=0;const {w,main}=setup(async()=>({job:selective}));
 main.querySelector=s=>s===':focus'&&focused?{dataset:{bench:'selective',id:'i1'}}:null;
 main.querySelectorAll=()=>[{dataset:{bench:'selective',id:'i1'},focus(){if(w.state.busy){focused=false;}else{restored++;focused=true;}}}];
 w.state.selection={images:[image]};await w.checkSelective('i1');assert.equal(restored,1);
});
