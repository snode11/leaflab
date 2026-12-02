import {canRunInputs} from './workshop-capacity.mjs';
export const clamp=(v,lo,hi)=>Math.min(hi,Math.max(lo,v));
export const key=r=>JSON.stringify(r.mask!==undefined?[r.case_id,r.kind,r.bounds,r.mask]:r.order!==undefined?[r.case_id,r.kind,r.bounds,r.order]:[r.case_id,r.kind,r.bounds]);
export function rectangle(a,b,w,h){
 const x=clamp(Math.round(Math.min(a[0],b[0])*w),0,w-32),y=clamp(Math.round(Math.min(a[1],b[1])*h),0,h-32);
 return [x,y,clamp(Math.round(Math.max(a[0],b[0])*w),x+32,w),clamp(Math.round(Math.max(a[1],b[1])*h),y+32,h)];
}
export function move(bounds,dx,dy,w,h){const [x,y,x2,y2]=bounds;const nx=clamp(x+dx,0,w-(x2-x)),ny=clamp(y+dy,0,h-(y2-y));return [nx,ny,nx+x2-x,ny+y2-y];}
export function sweep(bounds,w,h){const step=Math.max(32,Math.round((bounds[2]-bounds[0])*.35));return [bounds,move(bounds,-step,0,w,h),move(bounds,step,0,w,h)].filter((r,i,a)=>a.findIndex(b=>JSON.stringify(b)===JSON.stringify(r))===i);}
export function plan(tool,case_id,bounds,w,h){
 const base=[{case_id,kind:'original',bounds:null},{case_id,kind:'control',bounds:null}];
 if(tool==='whole')return base;
 if(tool==='stress')return [...base,...['blur','grayscale'].map(kind=>({case_id,kind,bounds:null}))];
 if(tool==='sweep')return [...base,...sweep(bounds,w,h).map(b=>({case_id,kind:'crop',bounds:b}))];
 if(tool==='microscope')return [...base,...['crop','cover'].map(kind=>({case_id,kind,bounds:[...bounds]}))];
 throw new Error('Unknown experiment tool.');
}
export function required(plans,rows){return plans.filter(p=>!rows.some(r=>key(r.request)===key(p))).length;}
export const isIntactTiles=row=>row?.request?.kind==='tiles'&&Array.isArray(row.request.order)&&row.request.order.length===9&&row.request.order.every((value,index)=>value===index);
export function measurementControlFor(row,rows){return rows.find(candidate=>candidate.status==='completed'&&candidate.request.case_id===row.request.case_id&&candidate.source_sha256===row.source_sha256&&(row.request.kind==='tiles'?isIntactTiles(candidate):candidate.request.kind==='control'));}
function tileAligned(row,control){return row?.request?.kind==='tiles'&&isIntactTiles(control)&&row.request.bounds===null&&control.request.bounds===null&&row.source_sha256===control.source_sha256&&Boolean(row.source_sha256)&&JSON.stringify(row.dimensions)===JSON.stringify(control.dimensions)&&['A','B'].every(arm=>row.result?.models?.[arm]?.model?.checkpoint_sha256&&row.result.models[arm].model.checkpoint_sha256===control.result?.models?.[arm]?.model?.checkpoint_sha256);}
export function outcome(row,control){
 if(!row||row.status!=='completed')return {label:'Not completed',changed:[]};
 if(!control||control.status!=='completed'||row.request.case_id!==control.request.case_id||(row.request.kind==='tiles'?!tileAligned(row,control):control.request.kind!=='control'))return {label:'Control needed',changed:[]};
 const changed=['A','B'].filter(arm=>row.result.models[arm].prediction.class_id!==control.result.models[arm].prediction.class_id);
 return {label:changed.length===2?'Both labels changed':changed.length===1?`${changed[0]} changed · ${changed[0]==='A'?'B':'A'} held`:'Both held their labels',changed};
}
export function resultScope(row,caseId,bounds){
 if(row.request.case_id!==caseId)return 'Previous photograph · not this candidate';
 if(['paint_keep','paint_hide'].includes(row.request.kind))return 'Actual CPU response · recorded painted input';
 if(row.request.kind==='tiles')return 'Actual CPU response · recorded tile layout';
 if(row.request.bounds&&JSON.stringify(row.request.bounds)!==JSON.stringify(bounds))return 'Completed input · not this draft';
 if(row.request.kind==='blur')return 'Actual CPU response · blurred input';
 if(row.request.kind==='grayscale')return 'Actual CPU response · black-and-white input';
 return row.request.bounds?'Actual CPU response · these bounds':'Actual whole-image response';
}
export function controlCheck(original,control){
 if(!original||!control||original.status!=='completed'||control.status!=='completed')return {pass:false,label:'Original / PNG check pending'};
 const pixels=original.rgb_sha256===control.rgb_sha256&&JSON.stringify(original.dimensions)===JSON.stringify(control.dimensions);
 const captures=['A','B'].every(a=>JSON.stringify(original.result.models[a].views.map(v=>v.rgb_sha256))===JSON.stringify(control.result.models[a].views.map(v=>v.rgb_sha256)));
 const maxDelta=Math.max(...['A','B'].flatMap(a=>original.result.models[a].prediction.probabilities.map((v,i)=>Math.abs(v-control.result.models[a].prediction.probabilities[i]))));
 return {pass:pixels&&captures&&maxDelta<=1e-6,label:pixels&&captures&&maxDelta<=1e-6?'Original / PNG check passed':'Original / PNG control differs — interpret with caution',maxDelta};
}
export const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

// Instruments only inspect completed, source-bound records. They never infer.
export function comparisonSpec(row,control){
 if(row?.status!=='completed'||control?.status!=='completed'||(row.request.kind==='tiles'?!tileAligned(row,control):control.request.kind!=='control')||row.request.case_id!==control.request.case_id||!row.source_sha256||row.source_sha256!==control.source_sha256)throw new Error('A matching exact input control is required.');
 const b=row.request.bounds,[w,h]=control.dimensions||[],[iw,ih]=row.dimensions||[];
 if(![w,h,iw,ih].every(v=>Number.isInteger(v)&&v>0))throw new Error('The recorded image geometry is unavailable.');
 if(row.request.kind==='tiles'&&tileAligned(row,control))return {mode:'wipe',bounds:null,dimensions:[w,h]};
 if(['blur','grayscale','paint_keep','paint_hide'].includes(row.request.kind)){
  if(b===null&&w===iw&&h===ih)return {mode:'wipe',bounds:null,dimensions:[w,h]};
  throw new Error('These inputs cannot be aligned as the same canvas.');
 }
 if(!Array.isArray(b)||b.length!==4||!b.every(Number.isInteger)||b[0]<0||b[1]<0||b[2]>w||b[3]>h||b[2]<=b[0]||b[3]<=b[1])throw new Error('The recorded image geometry is unavailable.');
 if(['cover','keep'].includes(row.request.kind)&&w===iw&&h===ih)return {mode:'wipe',bounds:[...b],dimensions:[w,h]};
 if(row.request.kind==='crop'&&iw===b[2]-b[0]&&ih===b[3]-b[1])return {mode:'crop',bounds:[...b],dimensions:[w,h]};
 throw new Error('These inputs cannot be aligned as the same canvas.');
}
export function candidateClasses(row,sourceClass){
 if(sourceClass!==null&&(!Number.isInteger(sourceClass)||sourceClass<0||sourceClass>101))throw new Error('Source class is unavailable.');
 const ids=[];
 for(const arm of ['A','B']){
  const p=row?.result?.models?.[arm]?.prediction?.probabilities;
  if(!Array.isArray(p)||p.length!==102||!p.every(v=>Number.isFinite(v)&&v>=0&&v<=1)||Math.abs(p.reduce((a,b)=>a+b,0)-1)>.001)throw new Error('Complete class scores are required.');
  ids.push(...p.map((value,id)=>({id,value})).sort((a,b)=>b.value-a.value||a.id-b.id).slice(0,3).map(v=>v.id));
 }
 return [...new Set(sourceClass===null?ids:[...ids,sourceClass])];
}
export function referenceCatalog(value,names){
 const task=value?.tasks?.find(t=>t.task_id==='flowers');
 if(value?.schema!=='leaflab_field_guide_catalog_v1'||!Array.isArray(names)||names.length!==102||JSON.stringify(task?.class_names)!==JSON.stringify(names))throw new Error('The reference catalogue does not match these 102 classes.');
 const result=new Map(names.map((_,i)=>[i,[]])),seen=new Set();
 for(const ref of task.references||[]){
  if(!Number.isInteger(ref.class_id)||!result.has(ref.class_id)||ref.display_name!==names[ref.class_id]||ref.split!=='train'||!/^flower-reference-\d+$/.test(ref.id)||ref.image_url!=='/api/demo/field-guide/images/'+ref.id||seen.has(ref.id))throw new Error('A reference photograph failed its identity or training-split check.');
  seen.add(ref.id);result.get(ref.class_id).push({...ref});
 }
 if([...result.values()].some(refs=>refs.length!==2))throw new Error('Two distinct training photographs are required for each class.');
 return result;
}
export function restoreTray(ids,rows){
 const available=new Set(rows.filter(r=>r.status==='completed').map(r=>r.id));
 return [...new Set(Array.isArray(ids)?ids.filter(id=>available.has(id)):[])].slice(0,4);
}
export function keepTrial(ids,id,rows){
 const next=restoreTray(ids,rows);
 if(!rows.some(r=>r.id===id&&r.status==='completed'))throw new Error('Only a completed trial can be kept.');
 if(next.includes(id))return next;
 if(next.length===4)throw new Error('Your tray holds four trials. Remove one before adding another.');
 return [...next,id];
}
export function reorderTrials(ids,id,offset){
 if(![-1,1].includes(offset))throw new Error('Move one position at a time.');
 const next=[...ids],from=next.indexOf(id),to=from+offset;
 if(from<0||to<0||to>=next.length)return next;
 [next[from],next[to]]=[next[to],next[from]];return next;
}
export function trayFocusId(ids,id,previousIndex){
 return ids.includes(id)?id:ids[clamp(previousIndex,0,ids.length-1)]??null;
}
export function sessionSnapshot(state){
 if(state.hydrating)return null;
 const {caseId,bounds,selected,pending,reduced,lastPlan,pins,experiments,activeExperiment,selectedStep,experimentDraft}=state;
 const saved={caseId,bounds,selected,pending,reduced,lastPlan,pins};
 if(experiments!==undefined)Object.assign(saved,{experiments,activeExperiment,selectedStep,experimentDraft});
 if(state.paintDraft!==undefined)saved.paintDraft=state.paintDraft;
 if(state.reelSession!==undefined)saved.reelSession=state.reelSession;
 if(state.experimentDrafts!==undefined)saved.experimentDrafts=state.experimentDrafts;
 if(state.tileDraft!==undefined)saved.tileDraft=state.tileDraft;
 if(state.comparisonSession!==undefined)saved.comparisonSession=state.comparisonSession;
 if(state.toolSessions!==undefined)saved.toolSessions=state.toolSessions;
 return structuredClone(saved);
}
/** A fresh server snapshot is required immediately before any new submission. */
export function planAvailability(plans,server){
 const cost=required(plans,server.rows);
 if(!canRunInputs(server,cost))return {cost,allowed:false,reason:'This declared comparison exceeds the remaining paired-test allowance.'};
 if(cost&&!server.ready?.ready)return {cost,allowed:false,reason:'The local model runtime is unavailable. Drawing and cached replay still work; no new test was submitted.'};
 return {cost,allowed:true,reason:''};
}
