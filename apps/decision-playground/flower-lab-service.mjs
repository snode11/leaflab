// A UI adapter to the existing native owner, not a second model runtime.
import {runDeclared, commandPlanState} from './workshop-execution.mjs';
import {key,controlCheck} from './workshop-model.mjs';
import {ApiError,pendingAfterError} from './workshop-transport.mjs';
import {canRunInputs} from './workshop-capacity.mjs';

const SHARED_PINS={class_map_sha256:'ab5a01c306ee34c15a8b197b40a46f3964972275aba7ec9d7ec55569d19c36a9',preprocessing_id:'flowers102_original_ten224_v1'};
export const MODEL_PINS=Object.freeze({
 A:Object.freeze({...SHARED_PINS,id:'flowers_fixed:ordinary:17',checkpoint_sha256:'4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e'}),
 B:Object.freeze({...SHARED_PINS,id:'flowers_fixed:view_matched:17',checkpoint_sha256:'b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd'})
});
const unresolved=row=>['queued','running','admission_uncertain','custody_failed'].includes(row.status);
const validVector=p=>Array.isArray(p)&&p.length===102&&Array.from(p).every(v=>Number.isFinite(v)&&v>=0&&v<=1)&&Math.abs(p.reduce((a,b)=>a+b,0)-1)<.001;
const sha=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
const savedChanged=()=>new Error('The saved result is unavailable or changed. Review the updated action.');
const savedIdentity=row=>JSON.stringify([row.id,row.status,row.source_sha256,row.input_sha256,row.rgb_sha256,row.dimensions,row.input_mime,
 Object.keys(row.request).sort().map(field=>[field,row.request[field]])]);

export function checkedReceipt(row,source,request=row?.request){
 if(!row||!source||row.source_sha256!==source.image.sha256||row.request?.case_id!==source.id||key(row.request)!==key(request))throw new Error('The response does not match this exact source and input.');
 if(row.status==='completed'){
  if(!/^[a-f0-9]{32}$/.test(row.id)||!sha(row.input_sha256)||!sha(row.rgb_sha256)||!Array.isArray(row.dimensions)||row.dimensions.length!==2||!row.dimensions.every(n=>Number.isInteger(n)&&n>0)||row.result?.request_id!==row.id||row.result?.input?.sha256!==row.input_sha256||row.result.input.width!==row.dimensions[0]||row.result.input.height!==row.dimensions[1]||row.result?.execution?.teacher_forward_calls!==0||row.result?.execution?.student_forward_calls!==2)throw new Error('The completed execution identity is incomplete.');
  for(const a of ['A','B']){
   const model=row.result.models?.[a],p=model?.prediction;
   if(!model||Object.entries(MODEL_PINS[a]).some(([k,v])=>model.model?.[k]!==v)||!validVector(p?.probabilities)||!Number.isInteger(p.class_id)||p.class_id<0||p.class_id>101||Math.abs(p.probabilities[p.class_id]-Math.max(...p.probabilities))>1e-7||!validVector(model.branches?.overview_probabilities)||!validVector(model.branches?.detail_probabilities)||!Array.isArray(model.views)||model.views.length!==10)throw new Error('Both pinned students and all 102 scores are required.');
   if(!Array.from(model.views).every((v,i)=>v&&v.index===i&&sha(v.rgb_sha256)&&v.width===224&&v.height===224&&v.mime==='image/png'&&typeof v.data_base64==='string'&&v.data_base64.length>0&&Array.isArray(v.bounds)&&v.bounds.length===4&&v.bounds.every(Number.isInteger)&&v.bounds[0]>=0&&v.bounds[1]>=0&&v.bounds[2]>v.bounds[0]&&v.bounds[3]>v.bounds[1]&&v.bounds[2]<=row.dimensions[0]&&v.bounds[3]<=row.dimensions[1]))throw new Error('The ten actual captured inputs are incomplete.');
  }
  if(row.result.models.A.views.some((v,i)=>v.rgb_sha256!==row.result.models.B.views[i].rgb_sha256))throw new Error('The students did not receive identical captured pixels.');
 }
 return row;
}

export function createClient({fetcher=fetch,storage=globalThis.sessionStorage,onChange=()=>{},pause=ms=>new Promise(r=>setTimeout(r,ms)),storageKey='leaflab.flower-lab.pending',pollLimit=140}={}){
 let pending;try{pending=storage?.getItem(storageKey)||null;}catch{pending=null;}
 if(pending&&!/^[a-f0-9]{32}$/.test(pending))pending=null;
 const client={server:null,records:new Map(),pending,busy:false,stop:false,activity:{phase:'idle'},api,refresh,read,run,recover};
 function emit(activity){if(activity)client.activity=activity;onChange(client);}
 function setPending(id){client.pending=id;try{storage?.setItem(storageKey,id||'');}catch{}emit();}
 async function api(path,options={}){const response=await fetcher(path,{credentials:'same-origin',signal:AbortSignal.timeout(12000),...options});const value=await response.json();if(!response.ok)throw new ApiError(response.status,value);return value;}
 async function refresh(){client.server=await api('/workshop/state');const active=[...(client.server.rows||[]),...(client.server.tomato_rows||[])].find(unresolved);if(active&&!client.pending)setPending(active.id);emit();return client.server;}
 async function read(id,verify){
  const cached=client.records.get(id);if(cached?.status==='completed'){verify?.(cached);return cached;}
  const row=await api('/workshop/jobs/'+id);if(row.id!==id)throw new Error('The returned request ID does not match the accepted request ID.');
  const source=client.server?.cases?.find(s=>s.id===row.request?.case_id);
  checkedReceipt(row,source);verify?.(row);client.records.set(id,row);return row;
 }
 async function wait(row){for(let i=0;i<pollLimit;i++){
  if(!['queued','running','admission_uncertain'].includes(row.status))return row;
  emit({phase:row.status,id:row.id});await pause(900);row=await read(row.id);
 }throw new Error('Still waiting for the accepted request. Recover this same request; do not submit another.');}
 async function recover(){if(client.busy)throw new Error('A request is already being followed.');if(!client.pending)return null;
  client.busy=true;emit({phase:'recovering'});try{await refresh();const id=client.pending;
   // A fresh terminal status releases this tab's guard only. Tomato receipts,
   // inference and unresolved recovery remain owned by their original tool.
   const external=client.server.tomato_rows?.find(r=>r.id===id);
   if(external){
    if(!['completed','failed'].includes(external.status))throw new Error('The original Tomato tool owns this pending request. Recover it there before using Flower Lab.');
    setPending(null);await refresh();emit({phase:'external_terminal',status:external.status,id});return null;
   }
   const row=await wait(await read(id));if(['completed','failed'].includes(row.status))setPending(null);await refresh();emit({phase:row.status,id:row.id});return row;
  }catch(error){emit({phase:'error',message:error.message});throw error;}finally{client.busy=false;emit();}}
 async function run(requests,source,{loadOnly=false}={}){
  if(client.busy||client.pending)throw new Error('Finish or recover the existing request first.');
  client.busy=true;client.stop=false;
  try{
   // Pin the exact completed owners from the snapshot that offered Load, not
   // from the refreshed snapshot that might now offer a new Run.
   const savedRow=req=>{
    const matches=(client.server?.rows||[]).filter(row=>row.request&&key(row.request)===key(req));
    const row=matches[0];
    if(matches.length!==1||row.status!=='completed'||row.source_sha256!==source.image.sha256)throw savedChanged();
    return row;
   };
   const expected=loadOnly?new Map(requests.map(req=>{const row=savedRow(req);return [row.id,savedIdentity(row)];})):null;
   const verifySaved=row=>{if(savedIdentity(row)!==expected.get(row.id))throw savedChanged();return row;};
   const verifySavedPlan=()=>{
    if(!client.server.cases.some(s=>s.id===source.id&&s.image?.sha256===source.image.sha256))throw savedChanged();
    requests.forEach(req=>verifySaved(savedRow(req)));
   };
   const forbidSubmission=()=>{throw savedChanged();};
   emit({phase:loadOnly?'loading_saved':'preparing'});
   await refresh();if(client.pending)throw new Error(loadOnly?'Recover the existing accepted request before loading.':'Recover the existing accepted request before another Run.');
   const current=client.server.cases.find(s=>s.id===source.id);
   if(current?.image?.sha256!==source.image.sha256||requests.some(r=>r.case_id!==source.id))throw new Error('Source identity changed; no input submitted.');
   const rows=client.server.rows.filter(r=>r.source_sha256===source.image.sha256),plan=commandPlanState(requests,rows);
   if(loadOnly)verifySavedPlan();
   if(plan.blocked)throw new Error('A recorded input failed or is unresolved. No automatic retry.');
   if(plan.cost&&(!client.server.ready?.ready||!canRunInputs(client.server,plan.cost)))throw new Error('This plan exceeds the available local allowance or runtime.');
   const result=await runDeclared(requests,{
    shouldStop:()=>client.stop,find:loadOnly?req=>verifySaved(savedRow(req)):req=>rows.find(r=>key(r.request)===key(req)),
    read:loadOnly?id=>read(id,verifySaved):read,
    newId:loadOnly?forbidSubmission:()=>crypto.randomUUID().replaceAll('-',''),setPending:loadOnly?()=>{}:setPending,
    submit:loadOnly?forbidSubmission:async(id,req)=>checkedReceipt(await api('/workshop/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({command_id:id,...req})}),source,req),
    wait,controlPass:row=>controlCheck([...client.records.values()].find(r=>r.request.case_id===source.id&&r.source_sha256===source.image.sha256&&r.request.kind==='original'&&r.status==='completed'),row).pass,
    progress:emit,record:async(row,req)=>{checkedReceipt(row,source,req);client.records.set(row.id,row);await refresh();if(loadOnly)verifySavedPlan();}
   });
   emit({phase:result.stopped?'stopped':result.computed.length?'completed':'loaded',...result});return result;
  }catch(error){if(client.pending&&!loadOnly)setPending(pendingAfterError(client.pending,error));if(loadOnly)error=new Error(error.message+' No model was requested by this Load.',{cause:error});emit({phase:'error',message:error.message});throw error;}
  finally{client.busy=false;emit();}
 }
 return client;
}
