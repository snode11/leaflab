import {ApiError,createApi,prepareImage,requireReadiness,sha256,type Api,type PreparedImage,type Task,type Phase} from '../live';
import {guideModels,object,requireFlowerPair,requireFlowerReadiness,requireGuide,requireTomatoResult,TOMATO_MODEL,type GuideResult} from './contracts';
import {requireCatalogue,taskCatalogue,type GuideCatalogue} from './catalogue';

export interface GuideRequest {id:string;task:Task;image:PreparedImage;generation:number;exampleId?:string;phase:Phase;submitted:string;error?:string;recovering?:boolean}
export interface GuideCompleted {id:string;image:PreparedImage;generation:number;exampleId?:string;result:GuideResult;presentationOrigin:'live_inference'|'saved_replay'}
export interface GuideTaskState {image?:PreparedImage;exampleId?:string;generation:number;reading:boolean;inputError?:string;request?:GuideRequest;completed?:GuideCompleted;checking:boolean;ready:boolean;readinessReason?:string}
export interface FieldGuideSnapshot {tasks:Record<Task,GuideTaskState>;catalogue?:GuideCatalogue;catalogueLoading:boolean;catalogueError?:string}
interface Options {newCommand?:()=>string;prepare?:(file:File)=>Promise<PreparedImage>;fetcher?:typeof fetch}
const blank=():GuideTaskState=>({generation:0,reading:false,checking:false,ready:false});
const active=(phase:Phase)=>['submitting','uncertain','queued','running','interrupted'].includes(phase);
const route=(task:Task)=>task==='flowers'?'/api/demo/flower-guides':'/api/demo/jobs';
const safeFailure=(error:unknown,fallback:string)=>error instanceof ApiError&&!error.uncertain?'The local service refused this request'+(error.status?' ('+error.status+').':'.'):fallback;

/** One App-owned session. Construction is inert; only explicit submit sends POST.
 * Input generations are presentation authority, never scientific model evidence.
 */
export class FieldGuideSession {
 private snapshot:FieldGuideSnapshot={tasks:{tomato:blank(),flowers:blank()},catalogueLoading:false};
 private listeners=new Set<()=>void>();private api:Api;private options:Options;
 constructor(api:Api=createApi(),options:Options={}){this.api=api;this.options=options;}
 subscribe=(listener:()=>void)=>{this.listeners.add(listener);return()=>{this.listeners.delete(listener);};};
 getSnapshot=()=>this.snapshot;
 private patch(patch:Partial<FieldGuideSnapshot>){this.snapshot={...this.snapshot,...patch};this.listeners.forEach(fn=>fn());}
 private task(task:Task,patch:Partial<GuideTaskState>){this.patch({tasks:{...this.snapshot.tasks,[task]:{...this.snapshot.tasks[task],...patch}}});}
 busy(){return Object.values(this.snapshot.tasks).some(row=>row.request&&active(row.request.phase));}
 isCurrent(task:Task){const row=this.snapshot.tasks[task],done=row.completed;return !!done&&!row.reading&&done.generation===row.generation&&done.image.sha256===row.image?.sha256&&(done.presentationOrigin==='saved_replay'?!row.request:row.request?.id===done.id&&row.request.phase==='completed');}
 async check(task:Task){
  if(this.snapshot.tasks[task].checking)return;this.task(task,{checking:true});
  try{if(task==='flowers'){const ready=requireFlowerReadiness(await this.api(route(task)+'/readiness'));this.task(task,{ready:ready.ready,readinessReason:ready.reason});}
   else{const info=requireReadiness(await this.api('/api/demo/readiness')).tasks.find(row=>row.task_id==='tomato')!;requireGuide(info.model_id===TOMATO_MODEL.id);this.task(task,{ready:info.ready,readinessReason:info.reason});}}
  catch{this.task(task,{ready:false,readinessReason:'The local service is unavailable or its readiness identity could not be checked.'});}
  finally{this.task(task,{checking:false});}
 }
 async loadCatalogue(){
  if(this.snapshot.catalogueLoading)return;this.patch({catalogueLoading:true,catalogueError:undefined});
  try{this.patch({catalogue:requireCatalogue(await this.api('/api/demo/field-guide/catalog'))});}
  catch{this.patch({catalogueError:'The exact example and reference catalogue is unavailable. Uploads still work; no substitute images were used.'});}
  finally{this.patch({catalogueLoading:false});}
 }
 rejectInput(task:Task){this.task(task,{generation:this.snapshot.tasks[task].generation+1,reading:false,exampleId:undefined,inputError:'Choose one JPEG, PNG or WebP up to 8 MiB.'});}
 async select(task:Task,file?:File){
  if(!file)return;const generation=this.snapshot.tasks[task].generation+1;this.task(task,{generation,reading:true,exampleId:undefined,inputError:undefined});
  try{const image=await (this.options.prepare??prepareImage)(file);if(this.snapshot.tasks[task].generation===generation)this.task(task,{image,reading:false});}
  catch{if(this.snapshot.tasks[task].generation===generation)this.task(task,{reading:false,inputError:'The selected image could not be read. Choose one JPEG, PNG or WebP up to 8 MiB.'});}
 }
 async selectExample(task:Task,id:string){
  const example=taskCatalogue(this.snapshot.catalogue,task)?.examples.find(row=>row.id===id);requireGuide(example,'The exact example is unavailable.');
  const generation=this.snapshot.tasks[task].generation+1;this.task(task,{generation,reading:true,exampleId:undefined,inputError:undefined});
  try{
   const response=await (this.options.fetcher??fetch)(example.image_url,{credentials:'same-origin'});requireGuide(response.ok&&response.headers.get('Content-Type')?.split(';')[0]===example.mime);
   const length=response.headers.get('Content-Length');requireGuide(length===null||Number(length)===example.bytes);
   const bytes=new Uint8Array(await response.arrayBuffer());requireGuide(bytes.length===example.bytes&&await sha256(bytes)===example.sha256);
   const image=await prepareImage(new File([bytes],example.id+'.jpg',{type:example.mime}));requireGuide(image.sha256===example.sha256);
   if(this.snapshot.tasks[task].generation===generation)this.task(task,{image,exampleId:example.id,reading:false});
  }catch{if(this.snapshot.tasks[task].generation===generation)this.task(task,{reading:false,inputError:'This exact example could not be verified. The previous image is unchanged; no replacement or inference was used.'});}
 }
 showSaved(task:Task){
  const row=this.snapshot.tasks[task],example=taskCatalogue(this.snapshot.catalogue,task)?.examples.find(value=>value.id===row.exampleId);
  requireGuide(!this.busy()&&example?.saved_result&&row.image?.sha256===example.sha256&&!row.reading,'No verified saved answer is available for this input.');
  this.task(task,{request:undefined,completed:{id:example.saved_result.request_id,image:row.image,generation:row.generation,exampleId:example.id,result:example.saved_result,presentationOrigin:'saved_replay'}});
 }
 private update(request:GuideRequest,patch:Partial<GuideRequest>){if(this.snapshot.tasks[request.task].request?.id===request.id)this.task(request.task,{request:{...this.snapshot.tasks[request.task].request!,...patch}});}
 private admit(raw:unknown,request:GuideRequest){
  requireGuide(object(raw)&&raw.id===request.id&&raw.task_id===request.task&&['queued','running','completed','failed'].includes(raw.status));
  if(this.snapshot.tasks[request.task].request?.id!==request.id)return;
  if(raw.status==='completed'){
   const result=request.task==='flowers'?requireFlowerPair(raw.result,request.id,request.image.sha256):requireTomatoResult(raw.result,request.id,request.image.sha256);
   this.task(request.task,{request:{...request,phase:'completed',recovering:false,error:undefined},completed:{id:request.id,image:request.image,generation:request.generation,exampleId:request.exampleId,result,presentationOrigin:'live_inference'}});
  }else this.update(request,{phase:raw.status,error:raw.status==='failed'?'The local model request failed. No saved answer was substituted.':undefined});
 }
 async submit(task:Task){
  const row=this.snapshot.tasks[task];if(!row.image||row.inputError||!row.ready||row.checking||row.reading||this.busy())return;
  const id=(this.options.newCommand??(()=>crypto.randomUUID().replaceAll('-','')))();requireGuide(/^[a-f0-9]{32}$/.test(id),'Invalid local request ID.');
  requireGuide(id!==row.request?.id&&id!==row.completed?.id,'A fresh request needs a distinct command ID.');
  const request:GuideRequest={id,task,image:row.image,exampleId:row.exampleId,generation:row.generation,phase:'submitting',submitted:new Date().toISOString()};this.task(task,{request});
  try{this.admit(await this.api(route(task),{command_id:id,...(task==='tomato'?{task_id:task}:{}),data_base64:request.image.encoded}),request);}
  catch(error){this.update(request,{phase:error instanceof ApiError&&!error.uncertain?'failed':'uncertain',error:safeFailure(error,'Acceptance or response identity is uncertain. Recover this known ID; no new request will be sent automatically.')});}
 }
 async recover(task:Task){
  const request=this.snapshot.tasks[task].request;if(!request||request.recovering||!active(request.phase)||request.phase==='submitting')return;
  this.update(request,{recovering:true,error:undefined});
  try{this.admit(await this.api(route(task)+'/'+request.id),request);}
  catch{this.update(request,{phase:'interrupted',error:'The known request could not be recovered. New runs remain paused; no request was resubmitted.'});}
  finally{this.update(request,{recovering:false});}
 }
 export(task:Task){
  const row=this.snapshot.tasks[task],done=row.completed;requireGuide(done,'There is no completed result to export.');
  const models=Object.fromEntries(Object.entries(guideModels(done.result)).map(([key,result])=>[key,{model:result.model,input:result.input,request_id:result.request_id,prediction:result.prediction,runtime:result.runtime,timing:result.timing,execution:result.execution,uncertainty:result.uncertainty,limitations:result.limitations}]));
  return {schema:'leaflab_field_guide_export_v1',task_id:task,matches_selected_input:this.isCurrent(task),selected_input:row.image?{sha256:row.image.sha256,name:row.image.name,bytes:row.image.bytes,mime:row.image.mime}:null,active_request:row.request?{id:row.request.id,phase:row.request.phase,input_sha256:row.request.image.sha256}:null,
   result:{origin:done.presentationOrigin,recorded_origin:done.result.origin,request_id:done.id,input:done.result.input,models,timing:done.result.timing,execution:done.result.execution},example_id:done.exampleId??null,source_pins:this.snapshot.catalogue?.source_pins??{},
   limits:['Scores are uncalibrated closed-set class scores, not confidence or diagnosis.','Reference photographs are training catalogue examples, not nearest neighbours or attention.','Native CPU answers are not new benchmark findings.','Uploaded photographs have no supplied reference label.','Saved replay, when explicitly selected, performs no inference.']};
 }
}
