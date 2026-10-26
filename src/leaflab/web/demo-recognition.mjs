import {escape as e} from './view.mjs';
import {renderValueBars} from './botanical-viz.mjs';
import {renderSavedEvidencePreview} from './completed-studies.mjs';

const TASKS={tomato:{title:'Tomato Compact',classes:3},flowers:{title:'Flowers · Study 1 B17',classes:102}};
const active=state=>['reading','uploading','queued','running'].includes(state.phase);
const hash=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
const finite=value=>typeof value==='number'&&Number.isFinite(value);
const positive=value=>Number.isSafeInteger(value)&&value>0;
const canonical64=value=>typeof value==='string'&&value.length>0&&value.length<=12*1024**2&&
 /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(value)&&btoa(atob(value))===value;
const probability=value=>finite(value)&&value>=0&&value<=1;
const vector=(value,count)=>Array.isArray(value)&&value.length===count&&value.every(probability)&&
 Math.abs(value.reduce((sum,v)=>sum+v,0)-1)<1e-5;
const json=value=>'<pre>'+e(JSON.stringify(value,null,2))+'</pre>';
const details=(title,body)=>'<details><summary>'+e(title)+'</summary>'+body+'</details>';

function requireReadiness(value){
 if(value?.schema!=='leaflab_demo_readiness_v1'||value.default_task_id!=='tomato'||!Array.isArray(value.tasks)||value.tasks.length!==2||
    Object.keys(TASKS).some(id=>value.tasks.filter(task=>task.task_id===id).length!==1))throw Error('Demo readiness is unavailable.');
 for(const task of value.tasks){
  if(typeof task.ready!=='boolean'||!['available_unverified','unavailable'].includes(task.status)||
     task.ready!==(task.status==='available_unverified')||typeof task.reason!=='string'||
     typeof task.model_id!=='string'||!task.model_id||typeof task.display_name!=='string'||task.class_count!==TASKS[task.task_id].classes)
   throw Error('Demo readiness does not match the two-task contract.');
 }
 return value;
}

// A second presentation check, not scientific authentication: the server owns
// checkpoint/class-map/preprocessing pins and validates the child result first.
function requireResult(value,{taskId,commandId,inputSha256,modelId}={}){
 const count=TASKS[taskId]?.classes,p=value?.prediction,b=value?.branches;
 if(!count||value?.schema!=='leaflab_demo_prediction_v1'||value.origin!=='live_inference'||value.task_id!==taskId||
    value.request_id!==commandId||!hash(value.input?.sha256)||value.input.sha256!==inputSha256||
    !positive(value.input.width)||!positive(value.input.height)||value.input.width*value.input.height>20_000_000||
    !vector(p?.probabilities,count)||!Number.isSafeInteger(p.class_id)||p.class_id<0||p.class_id>=count||
    p.class_id!==p.probabilities.indexOf(Math.max(...p.probabilities))||typeof p.label!=='string'||!p.label||
    !(p.display_name===null||typeof p.display_name==='string')||typeof value.model?.id!=='string'||!value.model.id||
    modelId!==undefined&&value.model.id!==modelId||!hash(value.model?.checkpoint_sha256)||
    value.runtime?.device!=='cpu'||value.runtime?.dtype!=='float32'||value.runtime?.threads!==2||
    typeof value.runtime.python!=='string'||typeof value.runtime.torch!=='string'||
    !finite(value.timing?.total_seconds)||value.timing.total_seconds<0||typeof value.timing.scope!=='string'||
    !positive(value.execution?.student_forward_calls)||value.execution.teacher_forward_calls!==0||value.execution.controller_calls!==0||
    value.uncertainty?.status!=='not_calibrated'||value.uncertainty?.score_semantics!=='uncalibrated_closed_set'||
    !Array.isArray(value.limitations)||!value.limitations.every(v=>typeof v==='string')||!Array.isArray(value.views)||!b)
  throw Error('Result unavailable: current task, request, image or result contract did not match.');
 if(taskId==='flowers'){
  if(value.views.length!==10||!vector(b.overview_probabilities,count)||!vector(b.detail_probabilities,count)||
     p.probabilities.some((v,i)=>Math.abs(v-(.5*b.overview_probabilities[i]+.5*b.detail_probabilities[i]))>1e-5))
   throw Error('Result unavailable: Flowers requires all ten actual views and both fused branch vectors.');
 }else if(value.views.length===0&&(b.overview_probabilities!==null||b.detail_probabilities!==null||typeof b.unavailable_reason!=='string'||!b.unavailable_reason)){
  throw Error('Result unavailable: absent Tomato evidence needs an explicit reason.');
 }
 if(value.views.length>10)throw Error('Result unavailable: unexpected view count.');
 value.views.forEach((view,index)=>{
  const bounds=view.bounds;
  if(view.index!==index||typeof view.id!=='string'||view.origin!=='live_preprocessing'||
     !['overview','detail'].includes(view.kind)||taskId==='flowers'&&view.kind!==(index===0?'overview':'detail')||
     !positive(view.width)||!positive(view.height)||!['image/png','image/jpeg'].includes(view.mime)||
     !canonical64(view.data_base64)||!hash(view.rgb_sha256)||!Array.isArray(bounds)||bounds.length!==4||!bounds.every(finite)||
     bounds[0]<0||bounds[1]<0||bounds[2]<=bounds[0]||bounds[3]<=bounds[1]||bounds[2]>value.input.width||bounds[3]>value.input.height)
   throw Error('Result unavailable: request-bound view data is incomplete.');
 });
 return value;
}

function scoreTable(result){
 const flowers=result.task_id==='flowers',p=result.prediction,b=result.branches;
 return '<div class="demo-score-scroll" role="region" tabindex="0" aria-label="All class scores in authenticated class order"><table><caption>Captured class scores · authenticated class order</caption>'+
  '<thead><tr><th scope="col">Class ID</th><th scope="col">Final score</th>'+(flowers?'<th scope="col">Overview</th><th scope="col">Pooled detail</th>':'')+'</tr></thead><tbody>'+
  p.probabilities.map((v,i)=>'<tr><th scope="row">'+i+(i===p.class_id?' · predicted':'')+'</th><td>'+(v*100).toFixed(2)+'%</td>'+
   (flowers?'<td>'+(b.overview_probabilities[i]*100).toFixed(2)+'%</td><td>'+(b.detail_probabilities[i]*100).toFixed(2)+'%</td>':'')+'</tr>').join('')+'</tbody></table></div>';
}
function resultPanel(result,state){
 const p=result.prediction,flowers=result.task_id==='flowers';
 const scoreMode=flowers&&['overview','detail'].includes(state.scoreMode)?state.scoreMode:'final';
 const values=scoreMode==='overview'?result.branches.overview_probabilities:scoreMode==='detail'?result.branches.detail_probabilities:p.probabilities;
 const indices=p.probabilities.map((_,i)=>i).sort((a,b)=>p.probabilities[b]-p.probabilities[a]||a-b).slice(0,5);
 const chart=renderValueBars({title:scoreMode==='final'?'Final class scores':scoreMode==='overview'?'Overview branch scores':'Pooled detail branch scores',unit:'%',
  scope:'Uncalibrated closed-set scores · '+(flowers?'top five classes, ordered by final score':'all three classes'),
  rows:indices.map(i=>({id:String(i),label:'Class ID '+i+(i===p.class_id?' · predicted':''),value:values[i]*100}))});
 const views=result.views.map(view=>'<figure class="'+(view.index===(state.viewIndex||0)?'view-selected':'')+'" data-demo-view="'+e(view.id)+'"><button type="button" data-demo-view-select="'+view.index+'" aria-pressed="'+(view.index===(state.viewIndex||0))+'" aria-label="Inspect actual '+view.kind+' input '+view.index+'"><img src="data:'+view.mime+';base64,'+view.data_base64+'" alt="Actual '+e(view.kind)+' model input '+view.index+'" loading="lazy"><span>'+e(view.index===0?'Overview':'Detail '+view.index)+'</span></button>'+
  '<figcaption>Input bounds: '+e(view.bounds.join(', '))+'<br>'+view.width+' × '+view.height+' model pixels</figcaption>'+details('View identity',json({id:view.id,origin:view.origin,rgb_sha256:view.rgb_sha256}))+'</figure>').join('');
 return '<div class="result-heading"><p class="eyebrow">Live inference · current request</p><span class="origin-badge">Local result</span></div><h2>'+e(p.display_name||'Class ID '+p.class_id)+'</h2>'+
  '<p class="result-score">'+(p.probabilities[p.class_id]*100).toFixed(2)+'<span>% class score</span></p><p class="hint">'+e(p.label)+' · Class ID '+p.class_id+'</p>'+
  (!p.display_name?'<p>Verified friendly names are unavailable; class IDs are authoritative.</p>':'')+
  '<p class="demo-caveat">Uncalibrated closed-set scores, not calibrated confidence or validated unknown/healthy/unrelated-image rejection. A high score does not establish diagnosis or treatment.</p>'+
  (flowers?'<p>Original fusion: 0.5 overview + 0.5 pooled-detail probability mixture. Not a ten-label vote; mixture weights are not causal explanations.</p>':'')+
  '<div class="result-meta"><span>'+e(result.model.id)+'</span><span>'+e(result.timing.total_seconds)+' seconds · local CPU</span></div>'+
  (flowers?'<div class="score-switch" role="group" aria-label="Captured score vector">'+[['final','Final'],['overview','Overview'],['detail','Pooled detail']].map(([id,title])=>'<button type="button" data-demo-score-mode="'+id+'" aria-pressed="'+(scoreMode===id)+'">'+title+'</button>').join('')+'</div>':'')+chart+
  details('All final and branch scores',scoreTable(result))+
  '<details class="view-inspector"'+(state.inspectionOpen?' open':'')+'><summary>Explore actual inputs &amp; captured branches'+(flowers?' · 10 views':'')+'</summary>'+(views?'<p class="hint">Select a view to enlarge it. These are actual model inputs, not a heatmap or an explanation of disease.</p><div class="demo-views">'+views+'</div>':'<p>'+e(result.branches.unavailable_reason)+'</p>')+'</details>'+
  details('Request, checkpoint, runtime and measured timing identity','<p>'+e(result.runtime.device)+' / '+e(result.runtime.dtype)+' · '+result.runtime.threads+' threads. Student forward calls: '+result.execution.student_forward_calls+' · teacher forward calls: 0 · controller calls: 0</p>'+json({request_id:result.request_id,task_id:result.task_id,origin:result.origin,input:result.input,model:result.model,runtime:result.runtime,timing:result.timing,execution:result.execution,uncertainty:result.uncertainty})+'<ul>'+result.limitations.map(v=>'<li>'+e(v)+'</li>').join('')+'</ul>')+
  '<button type="button" class="result-download" data-demo-action="export">Download this live result ↗</button>';
}

export function renderDemoRecognition(state){
 const taskId=Object.hasOwn(TASKS,state.taskId)?state.taskId:'tomato',task=state.readiness?.tasks?.find(value=>value.task_id===taskId);
 const working=active(state);let output;
 if(state.result){try{output=resultPanel(requireResult(state.result,{taskId,commandId:state.commandId,inputSha256:state.inputSha256}),state);}
  catch(error){output='<h2>Result unavailable</h2><p role="alert">'+e(error.message)+'</p>';}}
 else if(working)output='<h2>'+e(state.phase==='reading'?'Reading photo…':'Analysis '+state.phase+'…')+'</h2><progress aria-label="Current request in progress"></progress><p>One owned local request; no automatic retry or fallback.</p>';
 else if(state.phase==='failed')output='<h2>Analysis unavailable</h2><p role="alert">'+e(state.error||'No result was returned.')+'</p><p>No automatic retry or fallback was made.</p>';
 else if(state.checking)output='<h2>Checking availability…</h2><p>Metadata only; no model load or inference.</p>';
 else output='<div class="result-waiting"><span class="waiting-symbol" aria-hidden="true">✳</span><p class="eyebrow">'+(task?.ready?'YOUR NEXT OBSERVATION':'LOCAL MODEL STATUS')+'</p><h2>'+(task?.ready?'A photo. A closer look.':'Inference unavailable')+'</h2><p>'+(task?.ready?'Choose a photo, then analyze it. Your actual prediction and class scores will appear here.':e(state.error||task?.reason||'No authenticated readiness record was returned.'))+'</p><p class="hint">Uncalibrated closed-set output, not a diagnosis.</p><details><summary>Availability &amp; task limits</summary><p>'+e(state.error||task?.reason||'No authenticated readiness record was returned.')+'</p><p>Available-unverified means admission only, not a successful neural call. '+(task?.ready?'Ready for an explicit request.':'')+'</p></details><button type="button" data-demo-action="compare">Explore saved studies ↗</button></div>';
 const preview=typeof state.preview==='string'&&/^data:image\/(?:jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/.test(state.preview)?state.preview:null;
 return '<section class="demo-recognition"><header class="botanical-hero photographic-hero"><div><p class="eyebrow">LEAFLAB / PLANT VISION RESEARCH</p><h1>From Leaves to Flowers</h1><p class="hero-subtitle">Evidence-based plant recognition.<br>Local models. Transparent comparisons.</p><div class="hero-actions"><button type="button" class="hero-primary" data-demo-action="choose"'+(working?' disabled':'')+'>Choose a photo <span aria-hidden="true">→</span></button><button type="button" class="hero-secondary" data-page="completed-studies">Explore research</button></div></div><div class="hero-tag"><span class="local-dot"></span>Private · on this device</div></header>'+
  '<div class="demo-workspace-head"><div><p class="eyebrow">THE LIVE DEMO</p><h2>'+e(taskId==='tomato'?'Take a closer look at a leaf.':'Explore a flower, one view at a time.')+'</h2></div><label class="demo-task-label">Recognition task<select data-demo-task aria-describedby="demo-task-scope">'+Object.entries(TASKS).map(([id,value])=>'<option value="'+id+'"'+(id===taskId?' selected':'')+'>'+e(value.title)+'</option>').join('')+'</select></label></div>'+
  '<p id="demo-task-scope" class="hint task-scope">'+(taskId==='tomato'?'Tomato only · early blight, late blight and leaf mold. Not healthy-versus-diseased screening.':'Flowers102 · fixed Study 1 view-matched seed 17, not an adaptive checkpoint or ensemble.')+'</p>'+
  '<div class="demo-layout"><section class="panel demo-photo" aria-label="Current photo"><div class="panel-step"><span>01</span><strong>Your photograph</strong><small>Live input</small></div>'+
  '<div class="demo-upload-controls"><label for="demo-photo-file" class="sr-only">Photo for '+e(TASKS[taskId].title)+'</label><input id="demo-photo-file" type="file" accept="image/jpeg,image/png,image/webp"'+(working?' disabled':'')+'>'+
  '<button type="button" class="primary" data-demo-action="analyze"'+(!task?.ready||!state.encoded||working?' disabled':'')+'>Analyze '+(taskId==='tomato'?'tomato':'Flowers')+' ↗</button></div>'+
  (preview?'<img class="demo-preview" src="'+e(preview)+'" alt="Current uploaded photo; not a saved study case">':'<label class="demo-empty" for="demo-photo-file"><span class="upload-symbol" aria-hidden="true">↥</span><h2>Bring a photo into focus.</h2><p>Choose a JPEG, PNG or WebP<br>Up to 8 MiB · 20 megapixels decoded</p><span class="upload-prompt">Choose a photo ↗</span></label>')+'</section>'+
  '<section class="panel demo-result" aria-live="polite" aria-atomic="true">'+output+'</section></div>'+
  (state.savedPreviewLoaded?renderSavedEvidencePreview(state.savedPreview):'<section class="home-evidence-preview"><p class="eyebrow">SAVED EVIDENCE · NOT YOUR LIVE RESULT</p><h2>Research at a glance</h2><p class="hint">Reading saved study metadata. No model runs.</p></section>')+
  '<details class="demo-session-note"><summary>Session behavior &amp; scope</summary><p>Switching task clears the current photo and result; it does not cancel an already admitted server request. No automatic retry or saved-result fallback. Saved studies and live inference stay separate.</p></details><div class="demo-next"><span>Go deeper into the methods and limits.</span><button type="button" data-page="methods">Methods &amp; evidence ↗</button></div></section>';
}

export function createDemoRecognition({api,main,isActive,notice=()=>{},onCompare}){
 const state={taskId:'tomato',readiness:null,checking:true,phase:'idle',preview:null,encoded:null,inputSha256:null,result:null,job:null,commandId:null,error:'',scoreMode:'final',viewIndex:0,inspectionOpen:false,savedPreview:null,savedPreviewLoaded:false};
 let epoch=0,readinessEpoch=0,polling=false;
 function render(){if(isActive())main.innerHTML=renderDemoRecognition(state);}
 function setSavedPreview(value){state.savedPreview=value;state.savedPreviewLoaded=true;render();}
 function reset(){Object.assign(state,{phase:'idle',preview:null,encoded:null,inputSha256:null,result:null,job:null,commandId:null,error:'',scoreMode:'final',viewIndex:0,inspectionOpen:false});polling=false;}
 function setScoreMode(mode){if(!state.result||!['final','overview','detail'].includes(mode)||state.taskId!=='flowers'&&mode!=='final')return;state.scoreMode=mode;render();main.querySelector('[data-demo-score-mode="'+mode+'"]')?.focus({preventScroll:true});}
 function selectView(index){if(!state.result||!Number.isSafeInteger(index)||index<0||index>=state.result.views.length)return;state.viewIndex=index;state.inspectionOpen=true;render();main.querySelector('[data-demo-view-select="'+index+'"]')?.focus({preventScroll:true});}
 function switchTask(id){
  if(!Object.hasOwn(TASKS,id)||id===state.taskId)return;
  epoch++;reset();state.taskId=id;render();main.querySelector('[data-demo-task]')?.focus({preventScroll:true});
 }
 async function enter(){
  const stamp=++readinessEpoch;epoch++;reset();state.checking=true;state.readiness=null;render();
  try{const value=requireReadiness(await api('/api/demo/readiness'));if(stamp===readinessEpoch)state.readiness=value;}
  catch{if(stamp===readinessEpoch)state.error='Demo readiness is unavailable. No fallback was substituted.';}
  finally{if(stamp===readinessEpoch){state.checking=false;render();}}
 }
 function leave(){epoch++;readinessEpoch++;reset();state.checking=false;}
 async function select(file){
  if(active(state))return;
  if(!file||!['image/jpeg','image/png','image/webp'].includes(file.type)||!positive(file.size)||file.size>8*1024**2){notice('Choose a nonempty JPEG, PNG or WebP up to 8 MiB.',true);return;}
  const stamp=++epoch;reset();state.phase='reading';render();
  try{
   const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(Error('Photo could not be read.'));reader.readAsDataURL(file);});
   if(stamp!==epoch)return;
   const prefix='data:'+file.type+';base64,',encoded=typeof data==='string'&&data.startsWith(prefix)?data.slice(prefix.length):null;
   if(!canonical64(encoded))throw Error('Photo data is invalid.');
   const decoded=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
   if(decoded.length!==file.size)throw Error('Photo byte count changed while reading.');
   const digest=await crypto.subtle.digest('SHA-256',decoded);
   if(stamp!==epoch)return;
   state.inputSha256=Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('');
   Object.assign(state,{preview:data,encoded,phase:'idle'});render();
  }catch{if(stamp===epoch){state.phase='failed';state.error='Photo could not be read or authenticated.';render();}}
 }
 function admitJob(job){
  if(typeof job?.id!=='string'||!/^[A-Za-z0-9_-]{1,64}$/.test(job.id)||job.task_id!==state.taskId||
     state.job!==null&&job.id!==state.job||!['queued','running','completed','failed'].includes(job.status))throw Error('Response did not match the current task/request.');
  if(job.status==='completed')state.result=requireResult(job.result,{taskId:state.taskId,commandId:state.commandId,inputSha256:state.inputSha256,modelId:state.readiness.tasks.find(t=>t.task_id===state.taskId).model_id});
  state.job=job.id;state.phase=job.status;state.error=typeof job.error==='string'?job.error:'';
 }
 async function analyze(){
  if(!state.readiness?.tasks.find(t=>t.task_id===state.taskId)?.ready||!state.encoded||active(state))return;
  const stamp=epoch;state.commandId=crypto.randomUUID().replaceAll('-','');state.result=null;state.phase='uploading';render();
  try{const job=await api('/api/demo/jobs',{method:'POST',body:{command_id:state.commandId,task_id:state.taskId,data_base64:state.encoded}});if(stamp===epoch)admitJob(job);}
  catch{if(stamp===epoch){state.phase='failed';state.error='Request failed or returned mismatched evidence. No automatic retry was made.';}}
  finally{if(stamp===epoch)render();}
 }
 async function tick(){
  if(!state.job||!['queued','running'].includes(state.phase)||polling||!isActive())return;
  const stamp=epoch;polling=true;
  try{const job=await api('/api/demo/jobs/'+encodeURIComponent(state.job));if(stamp===epoch)admitJob(job);}
  catch{if(stamp===epoch){state.phase='failed';state.error='Polling failed or returned mismatched evidence. No automatic retry was made.';}}
  finally{if(stamp===epoch){polling=false;render();}}
 }
 main.addEventListener('change',event=>{
  if(!isActive())return;
  if(event.target.dataset.demoTask!==undefined)switchTask(event.target.value);
  if(event.target.id==='demo-photo-file')void select(event.target.files?.[0]);
 });
 main.addEventListener('click',event=>{
  if(!isActive())return;
  const mode=event.target.closest('[data-demo-score-mode]');if(mode){setScoreMode(mode.dataset.demoScoreMode);return;}
  const view=event.target.closest('[data-demo-view-select]');if(view){selectView(Number(view.dataset.demoViewSelect));return;}
  const node=event.target.closest('[data-demo-action]');if(!node||node.disabled)return;
  if(node.dataset.demoAction==='analyze')void analyze();
  if(node.dataset.demoAction==='choose')main.querySelector('#demo-photo-file')?.click();
  if(node.dataset.demoAction==='compare')onCompare?.();
  if(node.dataset.demoAction==='export'&&state.result){
   const href=URL.createObjectURL(new Blob([JSON.stringify(state.result,null,2)],{type:'application/json'})),link=document.createElement('a');
   link.href=href;link.download='leaflab-live-'+state.taskId+'-'+state.commandId+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(href),0);
  }
 });
 return {state,enter,leave,render,tick,select,analyze,switchTask,setScoreMode,selectView,setSavedPreview};
}
