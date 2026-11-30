import {labTools} from './workshop-navigation.mjs';
import {comparisonModels} from './workshop-reel-model.mjs';
export function labContext(state,source,imageURL){
 const verified=Boolean(state.photo&&state.photo.sha256===source?.image?.sha256);
 const accepted=state.pending?state.records?.get(state.pending)||state.server?.rows?.find(r=>r.id===state.pending):null;
 return {task:'flowers',caseId:state.caseId,sourceHash:verified?state.photo.sha256:undefined,title:source?.title||state.caseId,imageURL:verified?imageURL:null,run_policy:state.server?.run_policy,remaining:state.server?.remaining,limit:state.server?.limit,models:comparisonModels(state.server?.ready),execution:accepted?.status||(state.pending?'unknown':state.busy?'preparing':'idle'),verified,loading:Boolean(state.sourceLoading),locked:Boolean(state.hydrating||state.picking||state.sourceLoading||state.busy||state.pending)};
}
/** Displays known tools only. No inference or arbitrary transport is exposed. */
export function createLabBridge({getContext,prepare,open,suspend=()=>{}}){
 return Object.freeze({getContext,suspend,async open(request){
  if(!['lab','anatomy'].includes(request?.scene)||request.scene==='anatomy'&&request.tool!=='compare'||typeof request.caseId!=='string'||!labTools.some(([id])=>id===request.tool)||Object.keys(request).some(k=>!['scene','caseId','sourceHash','tool'].includes(k)))throw new Error('Unknown image-lab destination.');
  if(getContext().locked)throw new Error('Finish or recover the existing request first.');
  await prepare(request.caseId);const confirmed=getContext();
  if(confirmed.locked||confirmed.caseId!==request.caseId||request.sourceHash&&confirmed.sourceHash!==request.sourceHash)throw new Error('The carried source photograph/hash is not confirmed.');
  if(request.tool==='compare')await open(request.tool,request.scene==='anatomy'?'branches':'image');else await open(request.tool);return getContext();
 }});
}
