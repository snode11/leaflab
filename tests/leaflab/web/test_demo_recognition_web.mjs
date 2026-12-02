import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {createHash,webcrypto} from 'node:crypto';

const url=new URL('../../../src/leaflab/web/demo-recognition.mjs',import.meta.url);
const m=existsSync(url)?await import(url):{};
const hash='a'.repeat(64),command='b'.repeat(32),bytes=Buffer.from('generated upload, not a real photograph');
const imageHash=createHash('sha256').update(bytes).digest('hex');
globalThis.crypto??=webcrypto;
globalThis.FileReader=class {
 readAsDataURL(file){this.result='data:'+file.type+';base64,'+bytes.toString('base64');queueMicrotask(()=>this.onload());}
};
function readiness(){return {schema:'leaflab_demo_readiness_v1',default_task_id:'tomato',tasks:[
 {task_id:'tomato',display_name:'Tomato Compact',ready:true,status:'available_unverified',reason:'Admission only; not a successful neural call.',model_id:'generated-tomato-compact',class_count:3},
 {task_id:'flowers',display_name:'Flowers Study 1 B17',ready:true,status:'available_unverified',reason:'Admission only.',model_id:'generated-flowers-B17',class_count:102}
]};}
function result(task='tomato',request=command){
 const vector=task==='tomato'?[.2,.7,.1]:Array.from({length:102},(_,i)=>i===7?.5:.5/101);
 return {schema:'leaflab_demo_prediction_v1',origin:'live_inference',request_id:request,task_id:task,
  input:{sha256:imageHash,width:640,height:480},
  prediction:{class_id:task==='tomato'?1:7,label:task==='tomato'?'late_blight':'class_7',display_name:task==='tomato'?'Late blight':null,probabilities:vector},
  branches:task==='tomato'?{overview_probabilities:null,detail_probabilities:null,unavailable_reason:'Legacy Tomato path did not retain branch/view evidence.'}:
   {overview_probabilities:[...vector],detail_probabilities:[...vector],unavailable_reason:null},
  views:task==='tomato'?[]:Array.from({length:10},(_,i)=>({id:'view-'+i,index:i,kind:i===0?'overview':'detail',bounds:[0,0,640,480],
   width:224,height:224,mime:'image/png',data_base64:'Z2VuZXJhdGVk',origin:'live_preprocessing',rgb_sha256:hash})),
  model:{id:task==='tomato'?'generated-tomato-compact':'generated-flowers-B17',checkpoint_sha256:hash,selected_seed:17},
  runtime:{python:'3.11.generated',torch:'generated',device:'cpu',dtype:'float32',threads:2},
  timing:{total_seconds:1.234,scope:'Generated measured-component contract; no actual execution.'},
  execution:{student_forward_calls:1,teacher_forward_calls:0,controller_calls:0},
  uncertainty:{status:'not_calibrated',score_semantics:'uncalibrated_closed_set'},
  limitations:['Closed-set only; no validated unknown, healthy or unrelated-image rejection.','Mixture weights are not causal explanations.']};
}
function page(value=result(),extra={}){return m.renderDemoRecognition({taskId:value.task_id,readiness:readiness(),phase:'completed',result:value,commandId:value.request_id,inputSha256:imageHash,...extra});}
function setup(api){
 const events={},notices=[],focus=[];let active=true;
 const main={innerHTML:'',addEventListener(k,fn){events[k]=fn;},querySelector(selector){return {focus(){focus.push(selector);}};}};
 const ui=m.createDemoRecognition({api,main,isActive:()=>active,notice:(...args)=>notices.push(args)});
 return {ui,main,events,notices,focus,setActive(v){active=v;}};
}
async function selected(api){const view=setup(api);await view.ui.enter();await view.ui.select({type:'image/png',size:bytes.length});return view;}

test('demo module has a standalone controller and pure renderer',()=>{
 assert.equal(typeof m.createDemoRecognition,'function');assert.equal(typeof m.renderDemoRecognition,'function');
});
test('tomato is the default and Flowers requires an explicit native task selection',async()=>{
 const calls=[],view=setup(async path=>{calls.push(path);return readiness();});await view.ui.enter();
 assert.equal(view.ui.state.taskId,'tomato');assert.deepEqual(calls,['/api/demo/readiness']);
 assert.match(view.main.innerHTML,/<label[^>]*>[\s\S]*?<select[^>]*data-demo-task/);assert.match(view.main.innerHTML,/value="tomato" selected/);
 assert.match(view.main.innerHTML,/available.*unverified|not.*successful/i);assert.doesNotMatch(view.main.innerHTML,/LoRA|Two automatically/);
 view.ui.switchTask('flowers');assert.equal(view.ui.state.taskId,'flowers');assert.match(view.main.innerHTML,/value="flowers" selected/);
});
test('live rendering shows original identity, scores, scope, timing and no invented Tomato branches',()=>{
 const html=page();assert.match(html,/Live inference/);assert.match(html,/Late blight/);assert.match(html,/70\.00%/);
 assert.match(html,/uncalibrated.*closed.set/i);assert.match(html,/not.*confidence|not.*calibrated probability/i);
 assert.match(html,/generated-tomato-compact/);assert.match(html,new RegExp(hash));assert.match(html,/cpu/);assert.match(html,/float32/);
 assert.match(html,/1\.234/);assert.match(html,/teacher.*0|0.*teacher/i);assert.match(html,/Legacy Tomato path/);
 assert.doesNotMatch(html,/<svg[^>]*recognition-overlay|data-demo-view=|LoRA/);assert.match(html,/unknown.*healthy.*unrelated/i);
});
test('Flowers renders ten actual inline request views and both branch vectors, with literal fusion caveat',()=>{
 const html=page(result('flowers'));
 assert.equal((html.match(/data-demo-view=/g)||[]).length,10);
 assert.equal((html.match(/src="data:image\/png;base64,Z2VuZXJhdGVk"/g)||[]).length,10);
 assert.match(html,/Overview/);assert.match(html,/Pooled detail/);assert.match(html,/0\.5.*overview.*0\.5.*pooled.detail/i);
 assert.match(html,/not.*(?:vote|causal)/i);assert.match(html,/Class ID 7/);assert.match(html,/names.*unavailable/i);
 assert.match(html,/0, 0, 640, 480/);assert.match(html,/live_preprocessing/);assert.match(html,/rgb_sha256/);
});
test('wrong origin, task, request, input, class shape or incomplete Flowers evidence never displays a result',()=>{
 const bad=[{origin:'saved_study_prediction'},{task_id:'flowers'},{request_id:'c'.repeat(32)},
  {input:{sha256:hash,width:640,height:480}},{prediction:{...result().prediction,probabilities:[NaN,.5,.5]}}];
 for(const patch of bad){const html=page({...result(),...patch},{taskId:'tomato',commandId:command});assert.match(html,/Result unavailable/);assert.doesNotMatch(html,/<h2>Late blight/);}
 const flower=result('flowers');flower.views.pop();assert.match(page(flower),/Result unavailable/);
});
test('all model/source text is escaped and views cannot introduce remote or scripted sources',()=>{
 const value=result('flowers');value.model.id='<script>unsafe</script>';value.limitations=['<img onerror="bad()">'];
 const html=page(value);assert.match(html,/&lt;script&gt;/);assert.match(html,/&lt;img/);assert.doesNotMatch(html,/<script|onerror="/);
 value.views[0].mime='text/html';assert.match(page(value),/Result unavailable/);
});
test('exact live POST includes only command, task and bytes; no filename, truth or model selector',async()=>{
 const calls=[];const view=await selected(async(path,options)=>{calls.push([path,options]);return options?{id:options.body.command_id,task_id:options.body.task_id,status:'queued'}:readiness();});
 await view.ui.analyze();const [path,options]=calls[1];assert.equal(path,'/api/demo/jobs');assert.equal(options.method,'POST');
 assert.deepEqual(Object.keys(options.body).sort(),['command_id','data_base64','task_id']);assert.match(options.body.command_id,/^[a-f0-9]{32}$/);
 assert.equal(options.body.task_id,'tomato');assert.equal(options.body.data_base64,bytes.toString('base64'));
 assert.equal(view.ui.state.inputSha256,imageHash);assert.equal(view.ui.state.phase,'queued');
});
test('polling admits only the exact current bound response and never automatically retries',async()=>{
 let id,post=0;const view=await selected(async(path,options)=>{
  if(path.endsWith('readiness'))return readiness();
  if(options){post++;id=options.body.command_id;return {id,task_id:'tomato',status:'running'};}
  return {id,task_id:'tomato',status:'completed',result:result('tomato',id)};
 });await view.ui.analyze();await view.ui.tick();await view.ui.tick();assert.equal(post,1);assert.equal(view.ui.state.phase,'completed');assert.match(view.main.innerHTML,/Late blight/);
});
test('switching task atomically clears image/job/result and refuses late POST and poll replies',async()=>{
 let resolvePost;const view=await selected(async(path,options)=>options?new Promise(resolve=>resolvePost=resolve):readiness());
 const posting=view.ui.analyze();view.ui.switchTask('flowers');resolvePost({id:'old',task_id:'tomato',status:'queued'});await posting;
 assert.equal(view.ui.state.taskId,'flowers');for(const field of ['result','job','preview','encoded','inputSha256'])assert.equal(view.ui.state[field],null);
 assert.equal(view.ui.state.phase,'idle');assert.doesNotMatch(view.main.innerHTML,/Late blight/);
 let resolvePoll;const second=await selected(async(path,options)=>path.endsWith('readiness')?readiness():options?{id:options.body.command_id,task_id:'tomato',status:'running'}:new Promise(resolve=>resolvePoll=resolve));
 await second.ui.analyze();const pending=second.ui.tick();second.ui.switchTask('flowers');resolvePoll({id:'stale',task_id:'tomato',status:'completed',result:result()});await pending;
 assert.equal(second.ui.state.result,null);assert.equal(second.ui.state.taskId,'flowers');
});
test('late file-read completion cannot repopulate a switched task',async()=>{
 const original=globalThis.FileReader;let reader;
 globalThis.FileReader=class {constructor(){reader=this;}readAsDataURL(){}};
 try{const view=setup(async()=>readiness());await view.ui.enter();const pending=view.ui.select({type:'image/png',size:bytes.length});
  view.ui.switchTask('flowers');reader.result='data:image/png;base64,'+bytes.toString('base64');reader.onload();await pending;assert.equal(view.ui.state.preview,null);
 }finally{globalThis.FileReader=original;}
});
test('unavailable/malformed readiness, bad uploads and failed jobs remain explicit, with no fallback',async()=>{
 const unavailable=readiness();unavailable.tasks[0].ready=false;unavailable.tasks[0].status='unavailable';unavailable.tasks[0].reason='Missing authenticated asset';
 const view=await selected(async()=>unavailable);await view.ui.analyze();assert.equal(view.ui.state.phase,'idle');assert.match(view.main.innerHTML,/Missing authenticated asset/);
 for(const file of [{type:'text/html',size:1},{type:'image/png',size:0},{type:'image/png',size:8*1024**2+1}])await view.ui.select(file);
 assert.equal(view.notices.length,3);
 const broken=setup(async()=>({ready:true}));await broken.ui.enter();assert.match(broken.main.innerHTML,/unavailable/i);
 let posts=0;const failed=await selected(async(path,options)=>path.endsWith('readiness')?readiness():options?(posts++,{id:options.body.command_id,task_id:'tomato',status:'failed',error:'Runtime unavailable'}):assert.fail('no retry'));
 await failed.ui.analyze();await failed.ui.tick();assert.equal(posts,1);assert.match(failed.main.innerHTML,/Runtime unavailable/);assert.match(failed.main.innerHTML,/No automatic retry/);
});
test('native task controls, keyboard actions and status regions remain accessible and scoped',async()=>{
 const view=setup(async()=>readiness());await view.ui.enter();view.events.change({target:{dataset:{demoTask:true},value:'flowers'}});
 assert.equal(view.ui.state.taskId,'flowers');assert.ok(view.focus.length>0);assert.match(view.main.innerHTML,/aria-live="polite"/);
 assert.match(view.main.innerHTML,/aria-atomic="true"/);assert.match(view.main.innerHTML,/accept="image\/jpeg,image\/png,image\/webp"/);
 const cssURL=new URL('../../../src/leaflab/web/demo-recognition.css',import.meta.url);assert.ok(existsSync(cssURL));const css=readFileSync(cssURL,'utf8');
 assert.match(css,/focus-visible/);assert.match(css,/@media/);assert.match(css,/minmax\(0/);assert.match(css,/overflow-x:\s*auto/);assert.match(css,/prefers-reduced-motion/);
});
test('switching while metadata loads still admits the current explicit task without another readiness call',async()=>{
 let resolve;const calls=[],view=setup(path=>{calls.push(path);return new Promise(r=>resolve=r);});
 const pending=view.ui.enter();view.ui.switchTask('flowers');resolve(readiness());await pending;
 assert.equal(view.ui.state.taskId,'flowers');assert.equal(view.ui.state.checking,false);assert.equal(view.ui.state.readiness.tasks.length,2);
 assert.deepEqual(calls,['/api/demo/readiness']);assert.match(view.main.innerHTML,/Ready for an explicit request/);
});
test('closing a route invalidates pending work and preserves another page',async()=>{
 let resolve;const view=await selected(async(path,options)=>options?new Promise(r=>resolve=r):readiness());
 const posting=view.ui.analyze();view.ui.leave();view.setActive(false);view.main.innerHTML='Other tool';
 resolve({id:'obsolete',task_id:'tomato',status:'failed',error:'stale error'});await posting;
 assert.equal(view.main.innerHTML,'Other tool');assert.equal(view.ui.state.result,null);assert.equal(view.ui.state.job,null);
});
test('botanical live results offer actual score and view controls without fake empty-state numbers',async()=>{
 const flowers=page(result('flowers'));assert.match(flowers,/data-demo-score-mode="overview"/);assert.equal((flowers.match(/data-demo-view-select=/g)||[]).length,10);
 assert.match(flowers,/<svg[^>]*role="img"/);assert.match(flowers,/data-value="50"/);
 const view=setup(async()=>readiness());await view.ui.enter();assert.match(view.main.innerHTML,/botanical-hero/);assert.doesNotMatch(view.main.innerHTML,/data-value=|% class score/);
 view.ui.setScoreMode('overview');assert.equal(view.ui.state.scoreMode,'final');
});
test('score/view interaction changes presentation only and preserves the complete raw result',async()=>{
 const calls=[],view=setup(async(path,options)=>{calls.push(path);return options?{id:options.body.command_id,task_id:'flowers',status:'completed',result:result('flowers',options.body.command_id)}:readiness();});
 await view.ui.enter();view.ui.switchTask('flowers');await view.ui.select({type:'image/png',size:bytes.length});await view.ui.analyze();
 const raw=JSON.stringify(view.ui.state.result);view.ui.setScoreMode('overview');view.ui.selectView(4);
 assert.equal(view.ui.state.scoreMode,'overview');assert.equal(view.ui.state.viewIndex,4);assert.equal(view.ui.state.inspectionOpen,true);
 assert.match(view.main.innerHTML,/data-demo-score-mode="overview" aria-pressed="true"/);assert.match(view.main.innerHTML,/<figure class="view-selected" data-demo-view="view-4"/);
 assert.equal(JSON.stringify(view.ui.state.result),raw);assert.deepEqual(calls,['/api/demo/readiness','/api/demo/jobs']);
});
