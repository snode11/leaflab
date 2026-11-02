import {NativeClient,checkNative,prepareNativeImage} from './native-client.js';
import {requireCrop} from './crop-geometry.mjs';

const requireThat=(ok,message)=>{if(!ok)throw new Error(message);};
const isHash=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value)&&value.length===64;
const isCommand=value=>typeof value==='string'&&/^[a-f0-9]{32}$/.test(value)&&value.length===32;
const empty=()=>({candidate:null,selectionVersion:0,reading:false,inputError:null,draft:null,draftRevision:0,original:null,crop:null,pair:null,intents:{original:0,crop:0,pair:0},replay:false,ready:false,checking:false,reason:'Local availability has not been checked.',error:null});
const sameRegion=(a,b)=>a===null?b===null:Array.isArray(b)&&a.length===b.length&&a.every((v,i)=>v===b[i]);
const closed=(value,keys)=>value&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).length===keys.length&&keys.every(key=>Object.hasOwn(value,key));
const counter=value=>Number.isSafeInteger(value)&&value>=0&&value<Number.MAX_SAFE_INTEGER;
const compactCandidate=value=>value?{image:{name:value.image.name,mime:value.image.mime,bytes:value.image.bytes,encoded:value.image.encoded,sha256:value.image.sha256},width:value.width,height:value.height,source:value.source}:null;
const compactCapture=value=>({task:value.task,kind:value.kind,candidate:compactCandidate(value.candidate),photoVersion:value.photoVersion,draftRevision:value.draftRevision,intent:value.intent,region:value.region});
const compactCompletion=value=>value?{capture:compactCapture(value.capture),requestId:value.envelope.requestId,result:value.result,wallSeconds:Number.isFinite(value.envelope.wallSeconds)?value.envelope.wallSeconds:null}:null;

// Match normal input preparation: the browser decodes EXIF-oriented pixels from
// the exact prepared data URI, never from a retained preview URL or dimensions.
const decodeRetainedDimensions=image=>new Promise((resolve,reject)=>{
 const decoded=new Image(),clear=()=>{decoded.onload=null;decoded.onerror=null;};
 decoded.onload=()=>{const size={width:decoded.naturalWidth,height:decoded.naturalHeight};clear();resolve(size);};
 decoded.onerror=()=>{clear();reject(new Error('The retained photograph could not be decoded.'));};
 decoded.src=image.preview;
});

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
 /** Native Tomato display custody only. Readiness and running authority are not saved. */
 exportDisplay(view=0){
  const row=this.snapshot.tomato;requireThat([0,1,2].includes(view),'Unknown display view.');
  requireThat(!row.reading,'Keep this page while the input is being prepared, then export or leave.');
  const activeCapture=this.snapshot.pending?.capture||this.snapshot.working?.capture||this.pendingCapture;
  const known=this.snapshot.pending?.requestId||this.snapshot.working?.requestId||this.client.request?.id;
  requireThat(!this.busy||activeCapture?.task==='tomato'&&isCommand(known),'Keep the active request here until its exact recovery ID is known.');
  const pending=this.busy?{requestId:known,capture:compactCapture(activeCapture)}:null;
  return structuredClone({schema:'leaflab.presenter-display.v1',view,row:{candidate:compactCandidate(row.candidate),selectionVersion:row.selectionVersion,draft:row.draft,draftRevision:row.draftRevision,intents:row.intents,replay:row.replay,inputError:row.inputError,error:row.error,original:compactCompletion(row.original),crop:compactCompletion(row.crop)},pending});
 }
 async restoreDisplay(value,{sources=[],decodeDimensions=decodeRetainedDimensions}={}){
  requireThat(!this.busy&&!this.snapshot.tomato.candidate&&!this.snapshot.tomato.original&&!this.snapshot.tomato.crop,'Existing native work cannot be overwritten.');
  requireThat(closed(value,['schema','view','row','pending'])&&value.schema==='leaflab.presenter-display.v1'&&[0,1,2].includes(value.view),'Invalid display snapshot.');
  const row=value.row;
  requireThat(closed(row,['candidate','selectionVersion','draft','draftRevision','intents','replay','inputError','error','original','crop'])&&counter(row.selectionVersion)&&counter(row.draftRevision)&&typeof row.replay==='boolean'&&closed(row.intents,['original','crop','pair'])&&Object.values(row.intents).every(counter)&&row.intents.pair===0&&[row.error,row.inputError].every(error=>error===null||typeof error==='string'&&error.length<=512),'Invalid display state.');
  const candidate=async stored=>{
   requireThat(closed(stored,['image','width','height','source'])&&closed(stored.image,['name','mime','bytes','encoded','sha256'])&&typeof stored.image.encoded==='string'&&stored.image.encoded.length<=Math.ceil(8*1024**2/3)*4&&typeof stored.image.name==='string'&&stored.image.name.length<=512&&Number.isSafeInteger(stored.width)&&stored.width>0&&Number.isSafeInteger(stored.height)&&stored.height>0&&stored.width*stored.height<=20_000_000,'Invalid retained input.');
   const binary=atob(stored.image.encoded);requireThat(btoa(binary)===stored.image.encoded,'Invalid retained encoding.');
   const raw=Uint8Array.from(binary,char=>char.charCodeAt(0)),image=await prepareNativeImage(new File([raw],stored.image.name,{type:stored.image.mime}));
   requireThat(image.sha256===stored.image.sha256&&image.bytes===stored.image.bytes,'Retained input bytes changed.');
   const dimensions=await decodeDimensions(image);
   requireThat(dimensions?.width===stored.width&&dimensions?.height===stored.height,'The retained oriented dimensions differ from the decoded photograph.');
   let source=null;
   if(stored.source!==null){source=sources.find(item=>item.id===stored.source?.id&&item.kind==='supplied'&&item.sha256===image.sha256);requireThat(source&&JSON.stringify(source)===JSON.stringify(stored.source),'The retained source reference is not admitted.');source=Object.freeze(structuredClone(source));}
   return Object.freeze({image,width:dimensions.width,height:dimensions.height,source});
  };
  const capture=async stored=>{
   requireThat(closed(stored,['task','kind','candidate','photoVersion','draftRevision','intent','region'])&&stored.task==='tomato'&&['original','crop'].includes(stored.kind)&&counter(stored.photoVersion)&&stored.photoVersion<=row.selectionVersion&&counter(stored.draftRevision)&&stored.draftRevision<=row.draftRevision&&counter(stored.intent)&&stored.intent>0&&stored.intent<=row.intents[stored.kind],'Invalid captured operation.');
   const input=await candidate(stored.candidate),region=stored.kind==='original'?(requireThat(stored.region===null,'Invalid original binding.'),null):Object.freeze(requireCrop(stored.region,input.width,input.height));
   if(stored.photoVersion===row.selectionVersion)requireThat(row.candidate&&JSON.stringify(compactCandidate(input))===JSON.stringify(row.candidate),'The current input metadata differs from its captured version.');
   return Object.freeze({...stored,candidate:input,region});
  };
  const staged=new PresenterSession();
  staged.patch('tomato',{candidate:row.candidate===null?null:await candidate(row.candidate),selectionVersion:row.selectionVersion,draftRevision:row.draftRevision,intents:{...row.intents},replay:row.replay,inputError:row.inputError,error:row.error});
  if(row.draft!==null){requireThat(staged.snapshot.tomato.candidate,'A draft needs its exact original.');staged.patch('tomato',{draft:Object.freeze(requireCrop(row.draft,staged.snapshot.tomato.candidate.width,staged.snapshot.tomato.candidate.height))});}
  for(const kind of ['original','crop'])if(row[kind]!==null){
   const saved=row[kind];requireThat(closed(saved,['capture','requestId','result','wallSeconds'])&&isCommand(saved.requestId),'Invalid retained completion.');
   const bound=await capture(saved.capture);requireThat(bound.kind===kind,'Completion kind changed.');
   // Reuse the original adapter's complete identity, model, image, vector and
   // fusion validation offline. _admit performs no GET, POST or model work.
   const validator=new NativeClient();validator.request={id:saved.requestId,task:'tomato',sha256:bound.candidate.image.sha256,image:bound.candidate.image,region:bound.region,status:'completed'};
   const done=await validator._admit({id:saved.requestId,task_id:'tomato',status:'completed',result:saved.result,wall_seconds:saved.wallSeconds},()=>{});
   staged.admit(done,bound,saved.requestId);
  }
  let pending=null;
  if(value.pending!==null){
   requireThat(closed(value.pending,['requestId','capture'])&&isCommand(value.pending.requestId),'Invalid recovery identity.');
   const bound=await capture(value.pending.capture);requireThat(bound.intent===row.intents[bound.kind],'Recovery intent changed.');
   pending={task:'tomato',kind:bound.kind,requestId:value.pending.requestId,capture:bound};
  }
  this.patch('tomato',staged.snapshot.tomato);
  if(pending){this.pendingCapture=pending.capture;this.client.request={id:pending.requestId,task:'tomato',sha256:pending.capture.candidate.image.sha256,image:pending.capture.candidate.image,region:pending.capture.region,status:'uncertain',endpoint:'/api/demo/tomato-experiments',submittedAt:null};this.publish({pending});}
  return {view:value.view};
 }
 export(task){this.requireTask(task);const row=this.snapshot[task];return {schema:'leaflab.presenter-experiment.v1',task,display_mode:row.replay?'saved_replay':'native_controls',candidate:row.candidate?{name:row.candidate.image.name,sha256:row.candidate.image.sha256,width:row.candidate.width,height:row.candidate.height,source:row.candidate.source}:null,draft:row.draft,original:row.original,crop:row.crop,pair:row.pair,pending:this.snapshot.pending?{task:this.snapshot.pending.task,request_id:this.snapshot.pending.requestId}:null,limitations:['Drafts have no prediction. Previous completions retain their own input/request binding.','Crop truth is unknown; the whole-photo reference is not a verified crop diagnosis.','Own photographs have no automatic reference label.','Raw closed-set scores are uncalibrated. No teacher or training executes here.','Selected examples and native runs do not replace the separate completed study.']};}
}
