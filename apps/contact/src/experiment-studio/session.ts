/** Independent local experiment state. No legacy LiveSession state is assigned. */
import {ApiError,canonicalBase64,isHash,requireReadiness,sha256,type DemoResult,type TaskInfo} from '../live';
import type {HistoricalPhoto,ReviewLabel} from '../tomato-review';
export type Region=[number,number,number,number];
export type Point=[number,number];
export interface DisplayBox {left:number;top:number;width:number;height:number}
const integer=(n:unknown):n is number=>typeof n==='number'&&Number.isSafeInteger(n);
function geometry(width:number,height:number){if(!integer(width)||!integer(height)||width<32||height<32||width*height>20_000_000)throw Error('The oriented original dimensions are unavailable or unsupported.');}
export function validateRegion(value:unknown,width:number,height:number):Region{
 geometry(width,height);
 if(!Array.isArray(value)||value.length!==4||!value.every(integer))throw Error('Use four integer original-pixel bounds.');
 const [left,top,right,bottom]=value;
 if(left<0||top<0||right>width||bottom>height||right-left<32||bottom-top<32)throw Error('Choose an in-bounds region at least 32 × 32 original pixels.');
 return [left,top,right,bottom];
}
/** Map the fitted, EXIF-oriented image, excluding object-fit letterboxing. */
export function originalPoint(x:number,y:number,box:DisplayBox,width:number,height:number,clamp=false):Point|undefined{
 geometry(width,height);
 if(![x,y,box.left,box.top,box.width,box.height].every(Number.isFinite)||box.width<=0||box.height<=0)return;
 const scale=Math.min(box.width/width,box.height/height),left=box.left+(box.width-width*scale)/2,top=box.top+(box.height-height*scale)/2;
 let px=(x-left)/scale,py=(y-top)/scale;
 if(!clamp&&(px<0||py<0||px>width||py>height))return;
 px=Math.min(width,Math.max(0,px));py=Math.min(height,Math.max(0,py));
 return [Math.floor(px),Math.floor(py)];
}
export function regionFromPoints(a:Point,b:Point,width:number,height:number):Region{
 if(![...a,...b].every(Number.isFinite))throw Error('Pointer bounds are unavailable.');
 return validateRegion([Math.floor(Math.min(a[0],b[0])),Math.floor(Math.min(a[1],b[1])),Math.ceil(Math.max(a[0],b[0])),Math.ceil(Math.max(a[1],b[1]))],width,height);
}
export interface ExperimentSource {alias:string;caseId:string;imageId:string;reference:ReviewLabel;sha256:string;bytes:number;mime:string;dataBase64:string;width:number;height:number;preview?:string}
export interface ExperimentRequest {command_id:string;data_base64:string;region:Region|null}
export interface ExperimentResult {schema:'leaflab_tomato_experiment_v1';origin:'live_inference';request_id:string;original:{sha256:string;width:number;height:number};region:Region|null;input:{sha256:string;width:number;height:number;mime:string;data_base64:string};demo_result:DemoResult}
export type ExperimentPhase='waiting_baseline'|'submitting'|'queued'|'running'|'completed'|'failed'|'blocked'|'uncertain'|'interrupted'|'unavailable'|'rejected';
export interface ExperimentAttempt {command:string;kind:'baseline'|'region';source:ExperimentSource;region:Region|null;modelId:string;baselineCommand?:string;phase:ExperimentPhase;submitted:number;sent:boolean;result?:ExperimentResult;compatible?:boolean;error?:string;wallSeconds?:number}
export interface ExperimentState {source?:ExperimentSource;region?:Region;regionError?:string;attempts:ExperimentAttempt[];viewedCommand?:string;checking:boolean;readiness?:TaskInfo;serviceError?:string}
export type ExperimentApi=(path:string,body?:ExperimentRequest)=>Promise<unknown>;
const endpoint='/api/demo/tomato-experiments';
const commandId=(v:unknown):v is string=>typeof v==='string'&&/^[a-f0-9]{32}$/.test(v);
const object=(v:unknown):v is Record<string,any>=>Boolean(v&&typeof v==='object'&&!Array.isArray(v));
const finite=(v:unknown):v is number=>typeof v==='number'&&Number.isFinite(v);
const closed=(v:unknown,keys:string)=>object(v)&&Object.keys(v).sort().join(' ')===keys.split(' ').sort().join(' ');
function check(ok:unknown,message='The returned experiment does not match its captured source, request or native result.'):asserts ok{if(!ok)throw Error(message);}
const bytes=(v:string)=>Uint8Array.from(atob(v),c=>c.charCodeAt(0));
const vector=(v:unknown)=>Array.isArray(v)&&v.length===3&&v.every(n=>finite(n)&&n>=0&&n<=1)&&Math.abs(v.reduce((a,b)=>a+b,0)-1)<1e-5;
const sameRegion=(a:unknown,b:Region|null)=>JSON.stringify(a)===JSON.stringify(b);
const originalKey=(s:ExperimentSource)=>s.sha256+':'+s.width+':'+s.height;
const sourceKey=(s:ExperimentSource)=>s.imageId+':'+originalKey(s);
const environmentKey=(r:ExperimentResult)=>JSON.stringify(r.demo_result.model)+'|'+JSON.stringify(r.demo_result.runtime);

export function createExperimentApi(fetcher:typeof fetch=fetch):ExperimentApi{
 return async(path,body)=>{
  check(path==='/api/demo/readiness'||path===endpoint||new RegExp('^'+endpoint+'/[a-f0-9]{32}$').test(path),'Only the local experiment service may be contacted.');
  let response:Response;
  try{response=await fetcher(path,{method:body?'POST':'GET',credentials:'same-origin',headers:{Accept:'application/json',...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{})});}
  catch{throw new ApiError('Connection interrupted; acceptance is unknown. Recover this same command.',undefined,true);}
  let raw:string,value:unknown;try{raw=await response.text();check(raw.length<=8*1024**2);value=JSON.parse(raw);}catch{throw new ApiError('The local response could not be admitted. Recover this same command.',response.status,true);}
  if(!response.ok)throw new ApiError('The local experiment service refused this request ('+response.status+').',response.status);
  return value;
 };
}
/** Fetch exact original bytes only. Orientation/geometry comes from the displayed oriented image. */
export async function loadHistoricalOriginal(photo:HistoricalPhoto,width:number,height:number,fetcher:typeof fetch=fetch,signal?:AbortSignal):Promise<ExperimentSource>{
 geometry(width,height);check(photo.image_url==='/api/tomato-review/historical/'+photo.alias+'.jpg'&&/^T\d{3}$/.test(photo.alias)&&isHash(photo.sha256),'The original source identity is unavailable.');
 const response=await fetcher(photo.image_url,{method:'GET',credentials:'same-origin',signal});check(response.ok,'The exact original could not be opened. No replacement was used.');
 const raw=new Uint8Array(await response.arrayBuffer());check(raw.length===photo.bytes&&raw.length>0&&raw.length<=8*1024**2&&await sha256(raw)===photo.sha256,'The original bytes do not match the retained hash.');
 const mime=response.headers.get('Content-Type')?.split(';')[0];check(mime==='image/jpeg','The retained JPEG content type is unavailable.');
 let binary='';for(let i=0;i<raw.length;i+=8192)binary+=String.fromCharCode(...raw.subarray(i,i+8192));
 return {alias:photo.alias,caseId:photo.case_id,imageId:photo.image_id,reference:photo.reference,sha256:photo.sha256,bytes:raw.length,mime,dataBase64:btoa(binary),width,height};
}
function pngShape(encoded:string,width:number,height:number,maxBytes=256*1024){
 check(canonicalBase64(encoded));const raw=bytes(encoded);
 check(raw.length>=24&&raw.length<=maxBytes&&[137,80,78,71,13,10,26,10].every((n,i)=>raw[i]===n)&&String.fromCharCode(...raw.slice(12,16))==='IHDR'&&new DataView(raw.buffer).getUint32(16)===width&&new DataView(raw.buffer).getUint32(20)===height);
}
/** Additive captured-Tomato admission; the legacy unavailable-capture contract is not changed. */
export async function admitExperiment(value:unknown,attempt:ExperimentAttempt):Promise<ExperimentResult>{
 const v=value as ExperimentResult,s=attempt.source;
 check(closed(v,'schema origin request_id original region input demo_result')&&v.schema==='leaflab_tomato_experiment_v1'&&v.origin==='live_inference'&&v.request_id===attempt.command);
 check(closed(v.original,'sha256 width height')&&v.original.sha256===s.sha256&&v.original.width===s.width&&v.original.height===s.height&&sameRegion(v.region,attempt.region));
 const region=attempt.region,width=region?region[2]-region[0]:s.width,height=region?region[3]-region[1]:s.height,input=v.input;
 check(closed(input,'sha256 width height mime data_base64')&&isHash(input.sha256)&&input.width===width&&input.height===height&&canonicalBase64(input.data_base64));
 const raw=bytes(input.data_base64);check(raw.length<=8*1024**2&&await sha256(raw)===input.sha256);
 if(region){check(input.mime==='image/png');pngShape(input.data_base64,width,height,8*1024**2);}else check(input.mime===s.mime&&input.sha256===s.sha256&&input.data_base64===s.dataBase64);
 const d=v.demo_result,p=d?.prediction,b=d?.branches;
 check(d?.schema==='leaflab_demo_prediction_v1'&&d.origin==='live_inference'&&d.task_id==='tomato'&&d.request_id===attempt.command&&d.input?.sha256===input.sha256&&d.input.width===width&&d.input.height===height);
 check(vector(p?.probabilities)&&integer(p.class_id)&&p.class_id===p.probabilities.indexOf(Math.max(...p.probabilities))&&p.label===['early_blight','late_blight','leaf_mold'][p.class_id]&&(p.display_name===null||typeof p.display_name==='string'));
 check(object(d.model)&&d.model.id===attempt.modelId&&isHash(d.model.checkpoint_sha256)&&closed(d.runtime,'device dtype threads python torch')&&d.runtime.device==='cpu'&&d.runtime.dtype==='float32'&&d.runtime.threads===2&&typeof d.runtime.python==='string'&&typeof d.runtime.torch==='string');
 check(finite(d.timing?.total_seconds)&&d.timing.total_seconds>=0&&typeof d.timing.scope==='string'&&d.execution?.student_forward_calls===1&&d.execution.teacher_forward_calls===0&&d.execution.controller_calls===0&&d.uncertainty?.status==='not_calibrated'&&d.uncertainty.score_semantics==='uncalibrated_closed_set'&&Array.isArray(d.limitations)&&d.limitations.every(x=>typeof x==='string'));
 check(closed(b,'overview_probabilities detail_probabilities overview_logits detail_logits unavailable_reason')&&b.unavailable_reason===null&&vector(b.overview_probabilities)&&vector(b.detail_probabilities));
 for(const [prob,logit]of [[b.overview_probabilities,b.overview_logits],[b.detail_probabilities,b.detail_logits]]){
  check(Array.isArray(logit)&&logit.length===3&&logit.every(finite));const max=Math.max(...logit),ex=logit.map(n=>Math.exp(n-max)),sum=ex.reduce((a,b)=>a+b,0);check(prob!.every((n,i)=>Math.abs(n-ex[i]/sum)<=1e-5+1e-5*Math.abs(ex[i]/sum)));
 }
 check(p.probabilities.every((n,i)=>{const fused=(b.overview_probabilities![i]+b.detail_probabilities![i])/2;return Math.abs(n-fused)<=1e-5+1e-5*Math.abs(fused);}));
 check(Array.isArray(d.views)&&d.views.length===10);
 d.views.forEach((view,i)=>{const row=Math.floor((i-1)/3),col=(i-1)%3,bounds=i===0?[0,0,width,height]:[Math.floor(col*width/4),Math.floor(row*height/4),Math.ceil((col+2)*width/4),Math.ceil((row+2)*height/4)];
  check(closed(view,'id index kind bounds width height mime data_base64 origin rgb_sha256')&&view.id===attempt.command+':'+i&&view.index===i&&view.kind===(i===0?'overview':'detail')&&sameRegion(view.bounds,bounds as Region)&&view.width===224&&view.height===224&&view.mime==='image/png'&&view.origin==='live_preprocessing'&&isHash(view.rgb_sha256));pngShape(view.data_base64,224,224);
 });
 return v;
}

export class TomatoExperimentSession {
 private snapshot:ExperimentState={attempts:[],checking:false};
 private listeners=new Set<()=>void>();private active=false;private environment?:string;private invalidBaselines=new Set<string>();
 private created=new Date().toISOString();
 constructor(private api:ExperimentApi=createExperimentApi(),private newCommand=()=>crypto.randomUUID().replaceAll('-',''),private wait=()=>new Promise<void>(resolve=>setTimeout(resolve,400))){}
 subscribe=(listener:()=>void)=>{this.listeners.add(listener);return()=>{this.listeners.delete(listener);};};
 getSnapshot=()=>this.snapshot;
 private patch(patch:Partial<ExperimentState>){this.snapshot={...this.snapshot,...patch};this.listeners.forEach(listener=>listener());}
 private update(a:ExperimentAttempt,patch:Partial<ExperimentAttempt>){const next={...this.find(a.command)!,...patch};this.patch({attempts:this.snapshot.attempts.map(row=>row.command===a.command?next:row)});return next;}
 private find(command:string){return this.snapshot.attempts.find(a=>a.command===command);}
 busy(){return this.active||this.snapshot.attempts.some(a=>['waiting_baseline','submitting','queued','running','uncertain','interrupted','unavailable','rejected'].includes(a.phase));}
 setSource(value:ExperimentSource){
  geometry(value.width,value.height);check(isHash(value.sha256)&&canonicalBase64(value.dataBase64)&&bytes(value.dataBase64).length===value.bytes&&value.bytes>0&&value.bytes<=8*1024**2&&['image/jpeg','image/png','image/webp'].includes(value.mime)&&typeof value.imageId==='string'&&value.imageId.length>0&&['early_blight','late_blight','leaf_mold'].includes(value.reference),'The captured original source is invalid.');
  if(this.snapshot.source&&sourceKey(this.snapshot.source)===sourceKey(value))return;
  const source={...value,preview:'data:'+value.mime+';base64,'+value.dataBase64};this.patch({source,region:[0,0,source.width,source.height],regionError:undefined,viewedCommand:undefined});
 }
 setRegion(value:unknown){
  const s=this.snapshot.source;if(!s)return;
  try{this.patch({region:validateRegion(value,s.width,s.height),regionError:undefined,viewedCommand:undefined});}
  catch{this.patch({region:undefined,regionError:'Choose integer bounds within the original, at least 32 × 32 pixels.',viewedCommand:undefined});}
 }
 selectAttempt(command:string){const a=this.find(command);if(!a)return;this.patch({source:a.source,region:a.region?[...a.region]:[0,0,a.source.width,a.source.height],regionError:undefined,viewedCommand:a.command});}
 async check(){
  if(this.snapshot.checking)return;this.patch({checking:true,serviceError:undefined});
  try{const ready=requireReadiness(await this.api('/api/demo/readiness'));this.patch({readiness:ready.tasks.find(t=>t.task_id==='tomato')});}
  catch{this.patch({readiness:undefined,serviceError:'Local model readiness is unavailable. Saved history remains inspectable.'});}
  finally{this.patch({checking:false});}
 }
 private baseline(source:ExperimentSource){return [...this.snapshot.attempts].reverse().find(a=>a.kind==='baseline'&&a.phase==='completed'&&a.result&&originalKey(a.source)===originalKey(source)&&a.modelId===this.snapshot.readiness?.model_id&&!this.invalidBaselines.has(a.command)&&(!this.environment||environmentKey(a.result)===this.environment));}
 private attempt(source:ExperimentSource,region:Region|null,baselineCommand?:string):ExperimentAttempt{
  const command=this.newCommand();check(commandId(command)&&!this.find(command),'A unique local command ID could not be created.');
  return {command,kind:region?'region':'baseline',source,region:region?[...region]:null,modelId:this.snapshot.readiness!.model_id,baselineCommand,phase:region?'waiting_baseline':'submitting',submitted:Date.now(),sent:false};
 }
 private async admit(raw:unknown,a:ExperimentAttempt){
  check(object(raw)&&raw.id===a.command&&raw.task_id==='tomato'&&['queued','running','completed','failed'].includes(raw.status));
  if(raw.status==='failed'){check(raw.result===undefined);this.update(a,{phase:'failed',error:'The local worker failed this captured request. No alternate result was used.',wallSeconds:finite(raw.wall_seconds)?raw.wall_seconds:undefined});return;}
  if(raw.status!=='completed'){check(raw.result===undefined);this.update(a,{phase:raw.status,error:undefined});return;}
  const result=await admitExperiment(raw.result,a),base=a.baselineCommand?this.find(a.baselineCommand):undefined;
  const compatible=a.kind==='baseline'||Boolean(base?.result&&base.kind==='baseline'&&base.region===null&&originalKey(base.source)===originalKey(a.source)&&environmentKey(base.result)===environmentKey(result));
  this.environment=environmentKey(result);if(!compatible&&base)this.invalidBaselines.add(base.command);
  this.update(a,{phase:'completed',result,compatible,error:compatible?undefined:'The model/runtime identity changed. This baseline is incompatible; the next explicit run needs a fresh baseline.',wallSeconds:finite(raw.wall_seconds)?raw.wall_seconds:undefined});
 }
 private async request(a:ExperimentAttempt,post:boolean){
  let raw:unknown;
  try{
   if(post){check(!this.find(a.command)?.sent);this.update(a,{phase:'submitting',sent:true,error:undefined});raw=await this.api(endpoint,{command_id:a.command,data_base64:a.source.dataBase64,region:a.region});}
   else raw=await this.api(endpoint+'/'+a.command);
  }catch(error){
   const phase=post?(error instanceof ApiError&&!error.uncertain?'failed':'uncertain'):(error instanceof ApiError&&error.status===404?'unavailable':'interrupted');
   this.update(a,{phase,error:phase==='unavailable'?'This known job is unavailable or the service session expired. Do not silently resend it.':phase==='failed'?'The local service did not accept this request.':'Acceptance or completion is unknown. Recover this same command; no new command was sent.'});return;
  }
  try{await this.admit(raw,a);}catch{this.update(a,{phase:'rejected',result:undefined,error:'Returned evidence did not match the captured request. Recover the same command; no result was substituted.'});}
 }
 /** Observation loop belongs only to an explicit Run/Recover action, never page mounting. */
 private async requestAndWatch(a:ExperimentAttempt,post:boolean){
  await this.request(a,post);
  while(['queued','running'].includes(this.find(a.command)!.phase)){await this.wait();await this.request(this.find(a.command)!,false);}
 }
 private async continueRegion(region:ExperimentAttempt){
  const base=this.find(region.baselineCommand!)!;
  if(base.phase==='completed'&&base.result)await this.requestAndWatch(region,true);
  else if(['failed','blocked','unavailable'].includes(base.phase))this.update(region,{phase:'blocked',error:'Selected region was not sent because its fresh baseline did not complete.'});
 }
 async run(){
  const s=this.snapshot;if(this.busy()||!s.source||!s.region||!s.readiness?.ready)return;
  const source=s.source,region=validateRegion(s.region,source.width,source.height),existing=this.baseline(source),base=existing||this.attempt(source,null),crop=this.attempt(source,region,base.command);
  check(base.command!==crop.command,'A unique baseline and selected-input command identity is required.');
  this.active=true;this.patch({attempts:[...s.attempts,...(existing?[]:[base]),crop],viewedCommand:crop.command});
  try{if(!existing)await this.requestAndWatch(base,true);await this.continueRegion(crop);}
  finally{this.active=false;this.patch({});}
 }
 /** Explicit recovery observes the original ID; only its captured, unsent crop may continue. */
 async recover(command:string){
  const a=this.find(command);if(!a||this.active||!['uncertain','interrupted','unavailable','rejected'].includes(a.phase))return;
  this.active=true;
  try{await this.requestAndWatch(a,false);if(a.kind==='baseline'){const region=this.snapshot.attempts.find(row=>row.baselineCommand===command&&row.phase==='waiting_baseline'&&!row.sent);if(region)await this.continueRegion(region);}}
  finally{this.active=false;this.patch({});}
 }
 exportSession(){
  const sources=new Map<string,ExperimentSource>();for(const a of this.snapshot.attempts)sources.set(sourceKey(a.source),a.source);if(this.snapshot.source)sources.set(sourceKey(this.snapshot.source),this.snapshot.source);
  return {schema:'leaflab_tomato_experiment_session_v1',created_at:this.created,scope:'Current page session; not permanent backup or field accuracy.',sources:[...sources].map(([key,s])=>{const {preview,...original}=s;return {key,...original};}),selection:{source:this.snapshot.source?sourceKey(this.snapshot.source):undefined,region:this.snapshot.region,viewedCommand:this.snapshot.viewedCommand},attempts:this.snapshot.attempts.map(a=>{const {source,...rest}=a;return {...rest,sourceKey:sourceKey(source)};})};
 }
}
