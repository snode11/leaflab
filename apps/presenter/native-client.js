/* Additive, same-origin adapter for LeafLab's admitted native service.
 * This module never substitutes replay, changes a model, or contacts an external host.
 * Scientific result validation mirrors retained source/apps/contact/src/live.ts and
 * field-guide/contracts.ts; the original Python service remains admission authority.
 */
export const MODEL_PINS = Object.freeze({
  tomato: {id:'tomato_compact:cross_source:20260926', checkpoint_sha256:'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad'},
  A: {id:'flowers_fixed:ordinary:17', checkpoint_sha256:'4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e', training_condition:'ordinary', seed:17, selected_epoch:15},
  B: {id:'flowers_fixed:view_matched:17', checkpoint_sha256:'b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd', training_condition:'view_matched', seed:17, selected_epoch:20}
});
const active = new Set(['submitting','queued','running','uncertain','interrupted']);
const progress = req => ({id:req.id,task:req.task,status:req.status,sha256:req.sha256,endpoint:req.endpoint,submittedAt:req.submittedAt});
const hash = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);
const command = value => typeof value === 'string' && /^[a-f0-9]{32}$/.test(value);
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const vector = (value,n) => Array.isArray(value) && value.length === n && value.every(x => Number.isFinite(x) && x >= 0 && x <= 1) && Math.abs(value.reduce((a,b)=>a+b,0)-1) < 1e-5;
const close = (a,b) => a.length === b.length && a.every((v,i)=>Math.abs(v-b[i]) <= 1e-5 + 1e-5*Math.abs(b[i]));
const softmax = value => { const mx=Math.max(...value), ex=value.map(x=>Math.exp(x-mx)), total=ex.reduce((a,b)=>a+b,0); return ex.map(x=>x/total); };
const assert = (ok,message='The response did not match the selected image, request, and pinned model.') => { if(!ok) throw new NativeError(message); };
const endpoint = (task,region) => task === 'flowers' ? '/api/demo/flower-guides' : region !== undefined ? '/api/demo/tomato-experiments' : '/api/demo/jobs';

export class NativeError extends Error {
  constructor(message,{status,recoverable=false,request}={}) { super(message); this.name='NativeError'; this.status=status; this.recoverable=recoverable; this.request=request; }
}

export async function sha256(bytes) {
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new Uint8Array(bytes))),x=>x.toString(16).padStart(2,'0')).join('');
}

function decode64(value,max=12*1024**2) {
  assert(typeof value==='string' && value.length>0 && value.length<=max && /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(value),'The native image encoding is invalid.');
  const binary=atob(value); assert(btoa(binary)===value,'The native image encoding is not canonical.');
  return Uint8Array.from(binary,x=>x.charCodeAt(0));
}

export async function prepareNativeImage(file) {
  assert(file && ['image/jpeg','image/png','image/webp'].includes(file.type) && file.size>0 && file.size<=8*1024**2,'Choose one JPEG, PNG or WebP up to 8 MiB.');
  const raw=new Uint8Array(await file.arrayBuffer()); assert(raw.length===file.size,'The selected image changed while being read.');
  let binary=''; for(let i=0;i<raw.length;i+=8192) binary+=String.fromCharCode(...raw.subarray(i,i+8192));
  const encoded=btoa(binary);
  return Object.freeze({name:file.name,mime:file.type,bytes:raw.length,encoded,sha256:await sha256(raw),preview:'data:'+file.type+';base64,'+encoded});
}

async function api(path,{body,signal}={}) {
  assert(/^\/api\/demo\/(?:readiness|jobs(?:\/[a-f0-9]{32})?|tomato-experiments(?:\/[a-f0-9]{32})?|flower-guides(?:\/readiness|\/[a-f0-9]{32})?)$/.test(path),'Only the retained same-origin native endpoints are allowed.');
  let response;
  try { response=await fetch(path,{method:body?'POST':'GET',credentials:'same-origin',headers:{'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{}),signal}); }
  catch { throw new NativeError('The local connection was interrupted. Recover the same request ID before another run.',{recoverable:true}); }
  let value;
  try { value=await response.json(); } catch { throw new NativeError('The local response was unreadable. Recover the same request ID.',{status:response.status,recoverable:true}); }
  if(!response.ok) throw new NativeError(typeof value?.error==='string'?value.error:'The local model service refused the request.',{status:response.status});
  return value;
}

function pin(model,key) {
  assert(object(model) && Object.entries(MODEL_PINS[key]).every(([k,v])=>model[k]===v),'The native model identity differs from the retained LeafLab checkpoint.');
}

export async function checkNative(task) {
  assert(task==='tomato'||task==='flowers','Unknown task.');
  try {
    if(task==='flowers') {
      const value=await api('/api/demo/flower-guides/readiness');
      assert(value?.schema==='leaflab_flower_guide_readiness_v1' && typeof value.ready==='boolean' && typeof value.reason==='string');
      pin(value.models?.A,'A'); pin(value.models?.B,'B');
      return {ready:value.ready,reason:value.reason,mode:'native',modelLoaded:false,models:value.models};
    }
    const value=await api('/api/demo/readiness');
    assert(value?.schema==='leaflab_demo_readiness_v1' && value.default_task_id==='tomato' && Array.isArray(value.tasks));
    const rows=value.tasks.filter(x=>x.task_id==='tomato'), row=rows[0];
    assert(rows.length===1 && row.model_id===MODEL_PINS.tomato.id && row.class_count===3 && typeof row.ready==='boolean' && typeof row.reason==='string' && row.ready===(row.status==='available_unverified'));
    return {ready:row.ready,reason:row.reason,mode:'native',modelLoaded:false,model:MODEL_PINS.tomato};
  } catch(error) { return {ready:false,reason:error.message || 'The native service is unavailable.',mode:'native',modelLoaded:false}; }
}

function validatePrediction(value,request,inputHash,key,withViews) {
  const n=request.task==='flowers'?102:3,p=value?.prediction,input=value?.input,b=value?.branches;
  assert(value?.schema==='leaflab_demo_prediction_v1' && value.origin==='live_inference' && value.task_id===request.task && value.request_id===request.id && input?.sha256===inputHash && Number.isSafeInteger(input.width) && input.width>0 && Number.isSafeInteger(input.height) && input.height>0 && input.width*input.height<=20_000_000);
  pin(value.model,key);
  assert(vector(p?.probabilities,n) && Number.isInteger(p.class_id) && p.class_id===p.probabilities.indexOf(Math.max(...p.probabilities)) && p.label===(request.task==='flowers'?'class_'+p.class_id:['early_blight','late_blight','leaf_mold'][p.class_id]) && (p.display_name===null || typeof p.display_name==='string'));
  assert(value.runtime?.device==='cpu' && value.runtime.dtype==='float32' && value.runtime.threads===2 && typeof value.runtime.python==='string' && typeof value.runtime.torch==='string');
  assert(value.execution?.student_forward_calls===1 && value.execution.teacher_forward_calls===0 && value.execution.controller_calls===0 && value.uncertainty?.status==='not_calibrated' && value.uncertainty.score_semantics==='uncalibrated_closed_set' && Number.isFinite(value.timing?.total_seconds) && value.timing.total_seconds>=0 && Array.isArray(value.limitations) && Array.isArray(value.views) && object(b));
  if(!withViews) {
    assert(value.views.length===0 && typeof b.unavailable_reason==='string' && !!b.unavailable_reason && Object.entries(b).every(([k,x])=>k==='unavailable_reason'||x===null));
    return value;
  }
  assert(value.views.length===10 && vector(b.overview_probabilities,n) && vector(b.detail_probabilities,n) && ['overview_logits','detail_logits'].every(k=>Array.isArray(b[k])&&b[k].length===n&&b[k].every(Number.isFinite)) && b.unavailable_reason===null && close(b.overview_probabilities,softmax(b.overview_logits)) && close(b.detail_probabilities,softmax(b.detail_logits)) && close(p.probabilities,b.overview_probabilities.map((x,i)=>(x+b.detail_probabilities[i])/2)));
  value.views.forEach((view,i)=>{
    const r=Math.floor((i-1)/3),c=(i-1)%3,w=input.width,h=input.height;
    const bounds=i===0?[0,0,w,h]:[Math.floor(c*w/4),Math.floor(r*h/4),Math.ceil((c+2)*w/4),Math.ceil((r+2)*h/4)];
    assert(view.id===request.id+':'+i && view.index===i && view.kind===(i===0?'overview':'detail') && view.origin==='live_preprocessing' && view.width===224 && view.height===224 && view.mime==='image/png' && hash(view.rgb_sha256) && Array.isArray(view.bounds) && view.bounds.length===4 && view.bounds.every((v,j)=>v===bounds[j]));
    const raw=decode64(view.data_base64,350000);
    assert(raw.length>=24 && raw.length<=256*1024 && [137,80,78,71,13,10,26,10].every((v,j)=>raw[j]===v) && String.fromCharCode(...raw.subarray(12,16))==='IHDR' && new DataView(raw.buffer).getUint32(16)===224 && new DataView(raw.buffer).getUint32(20)===224);
  });
  return value;
}

async function validateResult(value,request) {
  if(request.task==='flowers') {
    assert(value?.schema==='leaflab_flower_guide_v1' && value.origin==='live_inference' && value.task_id==='flowers' && value.request_id===request.id && value.input?.sha256===request.sha256 && object(value.models) && Object.keys(value.models).length===2);
    const a=validatePrediction(value.models.A,request,request.sha256,'A',true), b=validatePrediction(value.models.B,request,request.sha256,'B',true);
    assert(JSON.stringify(a.input)===JSON.stringify(b.input) && JSON.stringify(a.input)===JSON.stringify(value.input) && a.views.every((v,i)=>v.rgb_sha256===b.views[i].rgb_sha256 && v.data_base64===b.views[i].data_base64 && JSON.stringify(v.bounds)===JSON.stringify(b.views[i].bounds)) && value.execution?.student_forward_calls===2 && value.execution.teacher_forward_calls===0 && value.execution.controller_calls===0);
    return value;
  }
  if(request.region!==undefined) {
    assert(value?.schema==='leaflab_tomato_experiment_v1' && value.origin==='live_inference' && value.request_id===request.id && value.original?.sha256===request.sha256 && JSON.stringify(value.region)===JSON.stringify(request.region) && hash(value.input?.sha256));
    const raw=decode64(value.input.data_base64);
    assert(raw.length<=8*1024**2 && await sha256(raw)===value.input.sha256);
    const width=request.region===null?value.original.width:request.region[2]-request.region[0],height=request.region===null?value.original.height:request.region[3]-request.region[1];
    assert(value.input.width===width && value.input.height===height && (request.region===null?value.input.sha256===request.sha256:value.input.mime==='image/png'));
    validatePrediction(value.demo_result,request,value.input.sha256,'tomato',true);
    assert(value.demo_result.input.width===width && value.demo_result.input.height===height);
    return value;
  }
  return validatePrediction(value,request,request.sha256,'tomato',false);
}

/** One serial request context. Unknown acceptance stays recoverable by the same ID.
 * Canceling browser polling does not claim to cancel the server's model worker.
 */
export class NativeClient {
  constructor() { this.request=null; this.lastCompleted=null; this._working=false; }
  get busy() { return this._working || !!this.request && active.has(this.request.status); }
  async run(task,image,{region,onStatus=()=>{},signal}={}) {
    assert(!this.busy,'A local request is unresolved. Recover its known ID before starting another.');
    assert(task==='tomato'||task==='flowers','Unknown task.');
    assert(image && hash(image.sha256) && typeof image.encoded==='string' && image.bytes>0 && image.bytes<=8*1024**2,'Prepare the exact image bytes before running.');
    if(region!==undefined) assert(task==='tomato' && (region===null || Array.isArray(region)&&region.length===4&&region.every(Number.isSafeInteger)&&Math.min(...region)>=0&&region[2]-region[0]>=32&&region[3]-region[1]>=32),'Use integer oriented Tomato bounds of at least 32 by 32 pixels.');
    this._working=true;
    try {
      const ready=await checkNative(task); assert(ready.ready,ready.reason);
      assert(await sha256(decode64(image.encoded))===image.sha256,'The image bytes differ from their prepared SHA-256.');
      const id=crypto.randomUUID().replaceAll('-',''); assert(command(id));
      this.request={id,task,sha256:image.sha256,image,region:region===undefined?undefined:region===null?null:[...region],status:'submitting',endpoint:endpoint(task,region),submittedAt:new Date().toISOString()};
      onStatus(progress(this.request));
      const body={command_id:id,data_base64:image.encoded,...(task==='tomato'?(region===undefined?{task_id:'tomato'}:{region}):{})};
      try {
        const job=await api(this.request.endpoint,{body,signal});
        const completed=await this._admit(job,onStatus);
        if(completed)return completed;
      } catch(error) {
        // An HTTP/transport failure is not a validated terminal job record.
        // Keep the captured command until same-ID GET confirms completion/failure.
        const uncertain=this.request.status!=='failed';
        this.request.status=uncertain?'uncertain':'failed'; onStatus(progress(this.request));
        throw new NativeError(error.message,{status:error.status,recoverable:uncertain,request:progress(this.request)});
      }
      return await this._poll({onStatus,signal});
    } finally { this._working=false; }
  }
  async recover({onStatus=()=>{},signal}={}) {
    assert(!this._working && this.request && command(this.request.id),'There is no known recoverable request.');
    this._working=true;
    try { return await this._poll({onStatus,signal}); }
    finally { this._working=false; }
  }
  async _admit(job,onStatus) {
    const req=this.request;
    if(!(object(job) && job.id===req.id && job.task_id===req.task && ['queued','running','completed','failed'].includes(job.status) && (job.input_sha256===undefined || job.input_sha256===req.sha256)))throw new NativeError('The native response identity could not be confirmed. Recover this same request ID.',{recoverable:true,request:progress(req)});
    if(job.status==='failed') { req.status='failed';onStatus(progress(req));throw new NativeError('The native model request failed. The last completed output is retained; no saved result was substituted.',{request:progress(req)}); }
    if(job.status==='completed') {
      let result;
      try { result=await validateResult(job.result,req); }
      catch { throw new NativeError('The native result failed its captured identity or result check. Recover this same request ID; previous results are unchanged.',{recoverable:true,request:progress(req)}); }
      req.status='completed';
      const done={task:req.task,requestId:req.id,inputSha256:req.sha256,image:req.image,result,mode:'live_inference',phase:'completed',wallSeconds:job.wall_seconds};
      this.lastCompleted=done;onStatus(progress(req));return done;
    }
    req.status=job.status;onStatus(progress(req));return null;
  }
  async _poll({onStatus,signal}) {
    const deadline=Date.now()+135000;
    while(Date.now()<deadline) {
      try {
        if(signal?.aborted) throw new NativeError('Polling stopped. The server may still be running; recover the same request ID.',{recoverable:true});
        const done=await this._admit(await api(this.request.endpoint+'/'+this.request.id,{signal}),onStatus);
        if(done)return done;
      } catch(error) {
        const uncertain=this.request.status!=='failed';
        this.request.status=uncertain?'interrupted':'failed';onStatus(progress(this.request));
        throw new NativeError(error.message,{status:error.status,recoverable:uncertain,request:progress(this.request)});
      }
      await new Promise(resolve=>setTimeout(resolve,650));
    }
    this.request.status='interrupted';onStatus(progress(this.request));
    throw new NativeError('The native request is taking longer than this wait. Recover the same ID; no new request was sent.',{recoverable:true,request:progress(this.request)});
  }
}
