import {NativeClient,checkNative} from './native-client.js';
import {requireCrop} from './crop-geometry.mjs';

const requireThat=(ok,message)=>{if(!ok)throw new Error(message);};
const isHash=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value)&&value.length===64;
const isCommand=value=>typeof value==='string'&&/^[a-f0-9]{32}$/.test(value)&&value.length===32;
const empty=()=>({candidate:null,selectionVersion:0,reading:false,inputError:null,draft:null,draftRevision:0,original:null,crop:null,pair:null,intents:{original:0,crop:0,pair:0},replay:false,ready:false,checking:false,reason:'Local availability has not been checked.',error:null});
const sameRegion=(a,b)=>a===null?b===null:Array.isArray(b)&&a.length===b.length&&a.every((v,i)=>v===b[i]);

/** UI lifetime and intent binding only. NativeClient validates scientific pins,
 * score vectors, response pixels and request identity; the server admits assets.
 * There is one shared client, and no operation here ever chooses saved fallback.
 */
export class PresenterSession {
 constructor({client=new NativeClient(),checkReady=checkNative}={}){this.client=client;this.checkReady=checkReady;this.snapshot={tomato:empty(),flowers:empty(),working:null,pending:null};this.listeners=new Set();this.running=false;this.pendingCapture=null;}
 getSnapshot=()=>this.snapshot;
 subscribe(listener){this.listeners.add(listener);return()=>this.listeners.delete(listener);}
 publish(patch){this.snapshot={...this.snapshot,...patch};for(const fn of this.listeners)fn();}
 patch(task,patch){this.publish({[task]:{...this.snapshot[task],...patch}});}
 get busy(){return this.running||Boolean(this.pendingCapture)||this.client.busy;}
 async check(task){
  this.requireTask(task);if(this.snapshot[task].checking)return;this.patch(task,{checking:true});
  try{const result=await this.checkReady(task);this.patch(task,{ready:result.ready===true,reason:typeof result.reason==='string'?result.reason:'Native availability could not be checked.'});}
  catch{this.patch(task,{ready:false,reason:'Native availability could not be checked. No model ran.'});}
  finally{this.patch(task,{checking:false});}
 }
 requireTask(task){requireThat(task==='tomato'||task==='flowers','Unknown presenter task.');}
 beginSelection(task){this.requireTask(task);const version=this.snapshot[task].selectionVersion+1;this.patch(task,{selectionVersion:version,reading:true,inputError:null,draft:null,draftRevision:this.snapshot[task].draftRevision+1,error:null});return version;}
 acceptSelection(task,version,candidate){
  this.requireTask(task);if(version!==this.snapshot[task].selectionVersion)return false;
  const image=candidate?.image;requireThat(image&&isHash(image.sha256)&&typeof image.encoded==='string'&&typeof image.preview==='string'&&Number.isSafeInteger(image.bytes)&&image.bytes>0&&image.bytes<=8*1024**2&&Number.isSafeInteger(candidate.width)&&candidate.width>0&&Number.isSafeInteger(candidate.height)&&candidate.height>0&&candidate.width*candidate.height<=20_000_000,'The prepared photograph or oriented dimensions are invalid.');
  if(candidate.source)requireThat(candidate.source.sha256===image.sha256,'The supplied source identity differs from these bytes.');
  const accepted=Object.freeze({...candidate,image:Object.freeze({...image}),source:candidate.source?Object.freeze({...candidate.source}):null});
  this.patch(task,{candidate:accepted,reading:false,inputError:null});return true;
 }
 failSelection(task,version){if(version===this.snapshot[task].selectionVersion)this.patch(task,{reading:false,inputError:'The new photograph could not be verified. The preceding photo/result is retained, but cannot be run under this failed selection.'});}
 setDraft(region){
  const row=this.snapshot.tomato;requireThat(row.candidate&&!row.reading&&!row.inputError,'Select the whole original photograph before making a crop.');
  const draft=region===null?null:Object.freeze(requireCrop(region,row.candidate.width,row.candidate.height));
  this.patch('tomato',{draft,draftRevision:row.draftRevision+1,error:null});return draft;
 }
 setReplay(task,replay){this.requireTask(task);this.patch(task,{replay:Boolean(replay)});}
 isCurrent(task,kind){
  const row=this.snapshot[task],done=row[kind];return !!done&&!row.reading&&!row.inputError&&done.capture.photoVersion===row.selectionVersion&&done.capture.intent===row.intents[kind]&&(kind!=='crop'||done.capture.draftRevision===row.draftRevision);
 }
 canRun(task,kind){const row=this.snapshot[task];return !!row.candidate&&!row.reading&&!row.inputError&&row.ready&&!row.checking&&!this.busy&&(kind!=='crop'||!!row.draft&&this.isCurrent('tomato','original'));}
 runOriginal(){return this.run('tomato','original',null);}
 runCrop(){return this.run('tomato','crop',this.snapshot.tomato.draft);}
 compareFlowers(){return this.run('flowers','pair',undefined);}
 async run(task,kind,region){
  requireThat(!this.busy,'A local request remains active or unresolved. Recover its known ID first.');
  const row=this.snapshot[task];requireThat(row.candidate&&!row.reading&&!row.inputError,'Select and verify the new photograph before running.');requireThat(row.ready&&!row.checking,'Native metadata is unavailable. Check the local service or explicitly choose saved replay.');
  if(kind==='crop')requireThat(row.draft&&this.isCurrent('tomato','original'),'Run the whole photograph first, then explicitly run a valid crop.');
  const intent=row.intents[kind]+1,capture=Object.freeze({task,kind,candidate:row.candidate,photoVersion:row.selectionVersion,draftRevision:row.draftRevision,intent,region:region===undefined?undefined:region===null?null:Object.freeze([...region])});
  this.patch(task,{intents:{...row.intents,[kind]:intent},error:null});
  return this.execute(capture,false);
 }
 async execute(capture,recovery){
  this.running=true;let requestId=recovery?this.snapshot.pending?.requestId:null,returned=false;
  const onStatus=status=>{if(isCommand(status?.id)){if(requestId)requireThat(status.id===requestId,'The active request ID changed.');requestId=status.id;}this.publish({working:{task:capture.task,kind:capture.kind,status:status?.status??'running',requestId,capture}});};
  this.publish({working:{task:capture.task,kind:capture.kind,status:recovery?'recovering':'checking',requestId,capture}});
  try{
   const options={onStatus,...(capture.region!==undefined?{region:capture.region}:{})};
   const envelope=recovery?await this.client.recover(options):await this.client.run(capture.task,capture.candidate.image,options);
   returned=true;
   this.admit(envelope,capture,requestId);this.pendingCapture=null;this.publish({pending:null});return envelope;
  }catch(error){
   const known=requestId??this.client.request?.id;
   if((returned||error?.recoverable||this.client.busy)&&isCommand(known)){this.pendingCapture=capture;this.publish({pending:{task:capture.task,kind:capture.kind,requestId:known,capture}});}
   else{this.pendingCapture=null;this.publish({pending:null});}
   this.patch(capture.task,{error:this.pendingCapture?'Native acceptance or result is unresolved. Recover the same command ID; no POST will be repeated.':'The native run failed. Previous completed input/results are retained; saved replay was not substituted.'});throw error;
  }finally{this.running=false;this.publish({working:null});}
 }
 admit(envelope,capture,requestId){
  const {task,candidate,region}=capture,value=envelope?.result;
  requireThat(envelope?.task===task&&envelope.mode==='live_inference'&&envelope.phase==='completed'&&isCommand(envelope.requestId)&&(!requestId||envelope.requestId===requestId)&&envelope.inputSha256===candidate.image.sha256&&envelope.image?.sha256===candidate.image.sha256&&value?.origin==='live_inference'&&value.request_id===envelope.requestId,'The completed request or input identity differs from its captured operation.');
  if(task==='tomato')requireThat(value.schema==='leaflab_tomato_experiment_v1'&&value.original?.sha256===candidate.image.sha256&&value.original.width===candidate.width&&value.original.height===candidate.height&&sameRegion(region,value.region)&&value.input?.width===(region?region[2]-region[0]:candidate.width)&&value.input.height===(region?region[3]-region[1]:candidate.height),'The completed crop/oriented original differs from the requested input.');
  else requireThat(value.schema==='leaflab_flower_guide_v1'&&value.task_id==='flowers'&&value.input?.sha256===candidate.image.sha256&&value.input.width===candidate.width&&value.input.height===candidate.height,'The paired result belongs to a different photograph.');
  this.patch(task,{[capture.kind]:Object.freeze({capture,envelope,result:value}),error:null});
 }
 async recover(){requireThat(!this.running&&this.pendingCapture&&this.snapshot.pending,'There is no known recoverable command.');return this.execute(this.pendingCapture,true);}
 export(task){this.requireTask(task);const row=this.snapshot[task];return {schema:'leaflab.presenter-experiment.v1',task,display_mode:row.replay?'saved_replay':'native_controls',candidate:row.candidate?{name:row.candidate.image.name,sha256:row.candidate.image.sha256,width:row.candidate.width,height:row.candidate.height,source:row.candidate.source}:null,draft:row.draft,original:row.original,crop:row.crop,pair:row.pair,pending:this.snapshot.pending?{task:this.snapshot.pending.task,request_id:this.snapshot.pending.requestId}:null,limitations:['Drafts have no prediction. Previous completions retain their own input/request binding.','Crop truth is unknown; the whole-photo reference is not a verified crop diagnosis.','Own photographs have no automatic reference label.','Raw closed-set scores are uncalibrated. No teacher or training executes here.','Selected examples and native runs do not replace the separate completed study.']};}
}
