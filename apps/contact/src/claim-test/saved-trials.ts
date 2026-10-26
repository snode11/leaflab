/** Strict saved display admission; never creates, restores or submits a session. */
import {admitExperiment,type ExperimentAttempt,type ExperimentResult,type Region} from '../experiment-studio/session';
import {TOMATO_REVIEW_LABELS,type ReviewLabel} from '../tomato-review';

export type SavedCaseId='E01'|'E02';
export type SavedComparisonId='crop'|'earlier-crop'|'identity-control';
export interface SavedTrialAttempt {command:string;kind:'baseline'|'region';region:Region|null;baselineCommand?:string;role:'original'|'crop'|'earlier-crop'|'identity-control';result:ExperimentResult}
export interface SavedTrialCase {id:SavedCaseId;alias:'T007'|'T013';reference:ReviewLabel;original:{sha256:string;width:number;height:number;image_url:string};baselineCommand:string;defaultComparison:'crop';comparisons:Array<{id:SavedComparisonId;command:string}>;attempts:SavedTrialAttempt[]}
export interface SavedTomatoTrials {schema:'leaflab_saved_tomato_trials_v1';status:'complete';origin:'saved';live_inference:false;projection:false;class_order:ReviewLabel[];source:{path:string;bytes:number;sha256:string};cases:SavedTrialCase[]}

const SOURCE={path:'outputs/experiment_studio/20261024/native-session.raw.json',bytes:5971429,sha256:'74ca295c9b66714158f8980154912c7056666e286bfca349bb593f83e3a393eb'};
const MAX_BYTES=8*1024**2;
const MODEL={id:'tomato_compact:cross_source:20260926',checkpoint_sha256:'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad',source_sha256:'100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f',preprocessing_id:'leaf_cross_source_ten224_v1',class_map_sha256:'9863dd79de64b332b7791d192f6fec5c644fb6dbeba06c8d1476b7b2b2c4f749',arm:'cross_source',primary_seed:20260926,checkpoint_receipt_sha256:'c81c32c284dbcba3999aa82e55f816cf9adf8103ca0489ab7d7a49f98da91f7b',selection_sha256:'75e573d1d69b7f04109823abc720775e16492b517b111e073da081a2ba364c08'};
// Identity metadata only. Scores/images stay in the one source-pinned response.
const CASES=[
 {id:'E01',alias:'T007',reference:'late_blight',sha256:'ee57a55de47ca50811e28480e756002bbdc046c8b31d182c6e6fa61ecbcba52e',width:574,height:481,baseline:'7ee9072107784fe488c5edbbef54e59e',comparisons:[['crop','680cf3dc565c4e819902272b49f8e8d5',[86,72,488,409]]]},
 {id:'E02',alias:'T013',reference:'leaf_mold',sha256:'2a72e37ad5ec482c294cee7c29e3d92a6a3a2a92c42a468de3443ac794345fa6',width:828,height:500,baseline:'06e525c774234262be06f360d4ca3fbb',comparisons:[['earlier-crop','a1449207f4794734a4b9be0a9c47f329',[0,120,520,480]],['crop','f97ee48bd89d43b99207f4c224ce5fa8',[180,180,440,400]],['identity-control','e604c28ce689419985dcc792f23c2e0b',[0,0,828,500]]]}
] as const;
const unavailable=()=>new Error('Saved Tomato trials are unavailable. No live request or substitute result was used.');
function check(value:unknown):asserts value {if(!value)throw unavailable();}
const object=(v:unknown):v is Record<string,unknown>=>Boolean(v&&typeof v==='object'&&!Array.isArray(v));
const closed=(v:unknown,keys:string)=>object(v)&&Object.keys(v).sort().join(' ')===keys.split(' ').sort().join(' ');
const same=(a:unknown,b:unknown)=>JSON.stringify(a)===JSON.stringify(b);

export async function validateSavedTomatoTrials(raw:unknown):Promise<SavedTomatoTrials>{
 try{
  const v=raw as SavedTomatoTrials;
  check(closed(v,'schema status origin live_inference projection class_order source cases')&&v.schema==='leaflab_saved_tomato_trials_v1'&&v.status==='complete'&&v.origin==='saved'&&v.live_inference===false&&v.projection===false);
  check(closed(v.source,'path bytes sha256')&&Object.entries(SOURCE).every(([key,value])=>v.source[key as keyof typeof SOURCE]===value)&&same(v.class_order,TOMATO_REVIEW_LABELS));
  check(Array.isArray(v.cases)&&v.cases.length===2);
  const commands=new Set<string>();
  for(const [index,c] of v.cases.entries()){
   const spec=CASES[index];
   check(closed(c,'id alias reference original baselineCommand defaultComparison comparisons attempts')&&c.id===spec.id&&c.alias===spec.alias&&c.reference===spec.reference&&c.baselineCommand===spec.baseline&&c.defaultComparison==='crop');
   check(closed(c.original,'sha256 width height image_url')&&c.original.sha256===spec.sha256&&c.original.width===spec.width&&c.original.height===spec.height&&c.original.image_url==='/api/tomato-review/historical/'+spec.alias+'.jpg');
   check(Array.isArray(c.comparisons)&&c.comparisons.length===spec.comparisons.length&&c.comparisons.every((a,i)=>closed(a,'id command')&&a.id===spec.comparisons[i][0]&&a.command===spec.comparisons[i][1]));
   check(Array.isArray(c.attempts)&&c.attempts.length===spec.comparisons.length+1);
   const baseline=c.attempts[0],original=baseline.result?.input;
   check(object(original)&&typeof original.data_base64==='string'&&original.mime==='image/jpeg');
   const source={alias:c.alias,caseId:c.id,imageId:c.id,reference:c.reference,sha256:c.original.sha256,width:c.original.width,height:c.original.height,mime:'image/jpeg',dataBase64:original.data_base64,bytes:atob(original.data_base64).length};
   for(const [position,a] of c.attempts.entries()){
    const comparison=position?spec.comparisons[position-1]:undefined,command=comparison?.[1]??spec.baseline,region=comparison?.[2]??null;
    check(closed(a,position?'command kind region baselineCommand role result':'command kind region role result')&&a.command===command&&!commands.has(command)&&a.kind===(position?'region':'baseline')&&a.role===(comparison?.[0]??'original')&&same(a.region,region));
    check(a.baselineCommand===(position?spec.baseline:undefined));commands.add(command);
    const captured:ExperimentAttempt={command,kind:a.kind,region:a.region,baselineCommand:a.baselineCommand,source,modelId:MODEL.id,phase:'completed',submitted:0,sent:true};
    // Pure validation of retained complete envelopes only: no session/API exists here.
    await admitExperiment(a.result,captured);
    const d=a.result.demo_result;
    check(closed(d.model,Object.keys(MODEL).join(' '))&&Object.entries(MODEL).every(([key,value])=>d.model[key as keyof typeof d.model]===value));
    check(d.runtime.python==='3.11.15'&&d.runtime.torch==='2.11.0');
    // Every model/runtime field is pinned above; object property order is not identity.
   }
   if(c.id==='E02'){
    const originalResult=baseline.result.demo_result,control=c.attempts[3].result.demo_result;
    check(same(originalResult.prediction,control.prediction)&&same(originalResult.branches,control.branches)&&same(originalResult.views.map(v=>v.rgb_sha256),control.views.map(v=>v.rgb_sha256)));
   }
  }
  check(commands.size===6);return v;
 }catch{throw unavailable();}
}

async function boundedText(response:Response){
 const declared=response.headers.get('Content-Length');
 check(declared===null||/^\d+$/.test(declared)&&Number(declared)<=MAX_BYTES);
 const reader=response.body?.getReader();
 if(!reader){const text=await response.text();check(new TextEncoder().encode(text).length<=MAX_BYTES);return text;}
 const chunks:Uint8Array[]=[];let length=0;
 try{
  while(true){const {done,value}=await reader.read();if(done)break;length+=value.byteLength;check(length<=MAX_BYTES);chunks.push(value);}
 }catch(error){await reader.cancel().catch(()=>undefined);throw error;}finally{reader.releaseLock();}
 const joined=new Uint8Array(length);let offset=0;for(const chunk of chunks){joined.set(chunk,offset);offset+=chunk.length;}
 return new TextDecoder('utf-8',{fatal:true}).decode(joined);
}

export const SAVED_READ_TIMEOUT_MS=15000;
export async function loadSavedTomatoTrials(fetcher:typeof fetch=fetch,signal?:AbortSignal,timeoutMs=SAVED_READ_TIMEOUT_MS):Promise<SavedTomatoTrials>{
 const controller=new AbortController();let timer:ReturnType<typeof setTimeout>|undefined,abort:()=>void=()=>{};
 try{
  if(signal?.aborted)throw new DOMException('Saved evidence read cancelled.','AbortError');
  check(Number.isInteger(timeoutMs)&&timeoutMs>0&&timeoutMs<=30000);
  const deadline=new Promise<never>((_,reject)=>{
   abort=()=>{controller.abort();reject(new DOMException('Saved evidence read cancelled.','AbortError'));};
   signal?.addEventListener('abort',abort,{once:true});
   timer=setTimeout(()=>{controller.abort();reject(unavailable());},timeoutMs);
  });
  const read=async()=>{
   const response=await fetcher('/api/tomato-review/saved-trials',{method:'GET',credentials:'same-origin',headers:{Accept:'application/json'},cache:'no-store',redirect:'error',signal:controller.signal});
   check(response.ok&&response.headers.get('Content-Type')?.split(';')[0].trim()==='application/json');
   const raw=await boundedText(response);controller.signal.throwIfAborted();
   const value=await validateSavedTomatoTrials(JSON.parse(raw));controller.signal.throwIfAborted();return value;
  };
  return await Promise.race([read(),deadline]);
 }catch{if(signal?.aborted)throw new DOMException('Saved evidence read cancelled.','AbortError');throw unavailable();}
 finally{if(timer!==undefined)clearTimeout(timer);signal?.removeEventListener('abort',abort);}
}
