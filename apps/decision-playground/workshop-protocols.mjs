// Deterministic input-sensitivity plans only. No inference, DOM, storage or I/O.
const SCHEMA='leaflab.workshop-protocol.v1';
const ARMS=['A','B'];

/** Derivations and selection refer to the same complete fetched receipt snapshot. */
export function experimentExport(state,payload){
 if(!Array.isArray(payload?.results)||!Array.isArray(payload?.state?.cases))throw new Error('The complete receipt snapshot is unavailable.');
 const rows=payload.results,draft=restoreProtocol(state.experimentDraft,payload.state.cases);
 const selected=draft?.steps.some(step=>step.id===state.selectedStep)?state.selectedStep:null;
 const index=Number.isInteger(state.activeExperiment)&&state.activeExperiment>=0&&state.activeExperiment<state.experiments.length&&JSON.stringify(state.experiments[state.activeExperiment])===JSON.stringify(draft)?state.activeExperiment:null;
 return {declared_experiments:state.experiments.map(protocol=>({protocol:structuredClone(protocol),measurements:protocolView(protocol,rows)})),
  experiment_context:{schema:'leaflab.experiment-context.v1',draft,selected_step:selected,active_experiment_index:index,draft_measurements:draft?protocolView(draft,rows):null}};
}
const clamp=(value,lo,hi)=>Math.max(lo,Math.min(hi,value));
const plain=value=>value!==null&&typeof value==='object'
 &&[Object.prototype,null].includes(Object.getPrototypeOf(value));

function freeze(value){
 if(value&&typeof value==='object'){
  Object.values(value).forEach(freeze);Object.freeze(value);
 }
 return value;
}

function sourceIdentity(source){
 const {id,image}=source??{};
 if(typeof id!=='string'||!/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$/.test(id)
  ||!image||typeof image.sha256!=='string'||!/^[a-f0-9]{64}$/.test(image.sha256)
  ||![image.width,image.height].every(n=>Number.isSafeInteger(n)&&n>0)
  ||image.width*image.height>20_000_000)throw new Error('A registered source hash and oriented pixel geometry are required.');
 return {case_id:id,source_sha256:image.sha256,width:image.width,height:image.height};
}

function protocolOptions(value,width,height){
 if(!plain(value)||Object.keys(value).some(key=>!['protectedBounds','focus'].includes(key)))
  throw new Error('Unknown protocol options.');
 const protectedBounds=value.protectedBounds===undefined?null:value.protectedBounds;
 const focus=value.focus===undefined?[.5,.5]:value.focus;
 if(!Array.isArray(focus)||focus.length!==2||!focus.every(n=>typeof n==='number'&&Number.isFinite(n)&&n>=0&&n<=1))
  throw new Error('Focus must contain two normalized coordinates from0 to1.');
 if(protectedBounds!==null&&(!Array.isArray(protectedBounds)||protectedBounds.length!==4
  ||!protectedBounds.every(Number.isSafeInteger)||protectedBounds[0]<0||protectedBounds[1]<0
  ||protectedBounds[2]>width||protectedBounds[3]>height
  ||protectedBounds[2]<=protectedBounds[0]||protectedBounds[3]<=protectedBounds[1]))
  throw new Error('Protected bounds must be an integer rectangle inside the source.');
 return {protectedBounds:protectedBounds===null?null:[...protectedBounds],focus:[...focus]};
}

const intersects=(a,b)=>b!==null&&Math.max(a[0],b[0])<Math.min(a[2],b[2])&&Math.max(a[1],b[1])<Math.min(a[3],b[3]);

function duelOptions(value,width,height){
 const bounds=value?.bounds;
 if(!plain(value)||Object.keys(value).length!==1||!Object.hasOwn(value,'bounds')
  ||!Array.isArray(bounds)||bounds.length!==4||!bounds.every(Number.isSafeInteger)
  ||bounds[0]<0||bounds[1]<0||bounds[2]>width||bounds[3]>height
  ||bounds[2]-bounds[0]<32||bounds[3]-bounds[1]<32)
  throw new Error('Keep / Remove requires only integer source bounds of at least32 by32.');
 return {bounds:[...bounds]};
}

export function createProtocol(kind,source,options={}){
 if(!['scan','zoom','duel'].includes(kind))throw new Error('Unknown experiment protocol kind.');
 const identity=sourceIdentity(source),{case_id,width,height}=identity;
 const configured=kind==='duel'?duelOptions(options,width,height):protocolOptions(options,width,height),steps=[];
 const request=(kind,bounds)=>({case_id,kind,bounds:bounds===null?null:[...bounds]});
 function step(id,label,bounds,skipped,kind){
  steps.push({id,label,bounds:[...bounds],
   area_fraction:(bounds[2]-bounds[0])*(bounds[3]-bounds[1])/(width*height),skipped,
   request:skipped?null:request(kind,kind==='control'?null:bounds)});
 }
 if(kind==='scan'){
  // Every scanner tile must fit the existing32-pixel request minimum.
  const small=width<96||height<96;
  for(let row=0;row<3;row++)for(let col=0;col<3;col++){
   const bounds=[Math.floor(col*width/3),Math.floor(row*height/3),Math.floor((col+1)*width/3),Math.floor((row+1)*height/3)];
   step(`scan-r${row+1}-c${col+1}`,`Row ${row+1}, column ${col+1}`,bounds,small||intersects(bounds,configured.protectedBounds),'cover');
  }
 }else if(kind==='zoom'){
  const seen=new Set();
  for(const fraction of [1,.8,.6,.4,.2]){
   const w=Math.min(width,Math.max(32,Math.round(width*fraction)));
   const h=Math.min(height,Math.max(32,Math.round(height*fraction)));
   const x=clamp(Math.round(configured.focus[0]*width-w/2),0,width-w);
   const y=clamp(Math.round(configured.focus[1]*height-h/2),0,height-h);
   const bounds=[x,y,x+w,y+h],key=JSON.stringify(bounds);
   if(seen.has(key))continue;
   seen.add(key);
   const full=w===width&&h===height;
   step(`zoom-${Math.round(fraction*100)}`,full?'Whole-image PNG control':`${Math.round(fraction*100)}% side crop`,
    bounds,w<32||h<32,full?'control':'crop');
  }
 }else{
  step('duel-keep','Keep only this window',configured.bounds,false,'keep');
  step('duel-cover','Remove this window',configured.bounds,false,'cover');
 }
 const valid=steps.filter(step=>!step.skipped);
 const requests=valid.length?[request('original',null),request('control',null),...valid.map(s=>s.request)]:[];
 const seen=new Set();
 const unique=requests.filter(r=>{const key=JSON.stringify(r);if(seen.has(key))return false;seen.add(key);return true;});
 return freeze({schema:SCHEMA,kind,...identity,options:configured,steps,requests:unique});
}

function sameValue(a,b){
 if(a===b)return true;
 if(Array.isArray(a)||Array.isArray(b))return Array.isArray(a)&&Array.isArray(b)
  &&a.length===b.length&&Object.keys(a).length===Object.keys(b).length&&a.every((v,i)=>sameValue(v,b[i]));
 if(!plain(a)||!plain(b))return false;
 const keys=Object.keys(a);
 return keys.length===Object.keys(b).length&&keys.every(k=>Object.hasOwn(b,k)&&sameValue(a[k],b[k]));
}

function canonicalProtocol(value){
 if(!plain(value))throw new Error('A complete deterministic protocol is required.');
 const source={id:value.case_id,image:{sha256:value.source_sha256,width:value.width,height:value.height}};
 const canonical=createProtocol(value.kind,source,value.options);
 if(!sameValue(value,canonical))throw new Error('The saved protocol differs from its source-bound plan.');
 return canonical;
}

export function restoreProtocol(value,sources){
 try{
  if(!Array.isArray(sources)||!plain(value))return null;
  const matches=sources.filter(s=>s?.id===value.case_id);
  if(matches.length!==1)return null;
  const canonical=createProtocol(value.kind,matches[0],value.options);
  return sameValue(value,canonical)?canonical:null;
 }catch{return null;}
}

function actualPredictions(row,request,protocol){
 const dimensions=request.kind==='crop'?[request.bounds[2]-request.bounds[0],request.bounds[3]-request.bounds[1]]:[protocol.width,protocol.height];
 if(row.status!=='completed'||!sameValue(row.dimensions,dimensions))return null;
 const result={};
 for(const arm of ARMS){
  const prediction=row.result?.models?.[arm]?.prediction,p=prediction?.probabilities,id=prediction?.class_id;
  if(!Array.isArray(p)||p.length!==102||!p.every(n=>Number.isFinite(n)&&n>=0&&n<=1)
   ||Math.abs(p.reduce((a,b)=>a+b,0)-1)>.001||!Number.isInteger(id)||id<0||id>=102)return null;
  // Keep the received winner when maximum scores tie; do not invent a new label.
  if(p[id]!==Math.max(...p))return null;
  result[arm]=prediction;
 }
 return result;
}

/** Three primary views, one auxiliary; no requests, pixels or inferred truth. */
export function contextExperimentView(protocol,rows){
 const plan=canonicalProtocol(protocol);
 if(plan.kind!=='duel')throw new Error('A Keep / Remove context protocol is required.');
 if(!Array.isArray(rows))throw new Error('Full actual receipt rows are required.');
 const states=['queued','running','admission_uncertain','custody_failed','failed','completed'];
 const boundPredictions=(row,request)=>{
  const predictions=actualPredictions(row,request,plan),input=row.result?.input;
  if(!predictions||!/^[a-f0-9]{32}$/.test(row.id)||!/^[a-f0-9]{64}$/.test(row.input_sha256||'')
   ||row.result.request_id!==row.id||input?.sha256!==row.input_sha256
   ||input.width!==plan.width||input.height!==plan.height)return null;
  for(const arm of ARMS){const model=row.result.models[arm];
   if(model.request_id!==row.id||model.input?.sha256!==row.input_sha256
    ||model.input.width!==plan.width||model.input.height!==plan.height)return null;
  }
  return predictions;
 };
 const entries=plan.requests.map(request=>{
  // The first owner stays authoritative, including a failed/invalid receipt.
  const row=rows.find(row=>typeof row?.id==='string'&&row.id.length>0
   &&row.source_sha256===plan.source_sha256&&sameValue(row.request,request));
  const predictions=row?.status==='completed'?boundPredictions(row,request):null;
  const status=!row?'missing':!states.includes(row.status)||(row.status==='completed'&&!predictions)?'invalid':row.status;
  const bounds=request.bounds===null?[0,0,plan.width,plan.height]:[...request.bounds];
  return {predictions,slot:{id:'duel-'+request.kind,request,bounds,skipped:false,
   label:{original:'Original-byte auxiliary control',control:'Whole image · PNG control',keep:'Selected region retained',cover:'Surroundings retained'}[request.kind],
   area_fraction:(bounds[2]-bounds[0])*(bounds[3]-bounds[1])/(plan.width*plan.height),
   row_id:row?.id??null,input_sha256:predictions?row.input_sha256:null,status,A:null,B:null}};
 });
 const baseline=entries.find(entry=>entry.slot.request.kind==='control').predictions;
 for(const entry of entries)for(const arm of ARMS){
  const prediction=entry.predictions?.[arm];if(!prediction)continue;
  const base=baseline?.[arm],tracked=base?prediction.probabilities[base.class_id]:null;
  entry.slot[arm]={class_id:prediction.class_id,score:prediction.probabilities[prediction.class_id],
   tracked_class_id:base?.class_id??null,tracked_score:tracked,
   baseline_score:base?base.probabilities[base.class_id]:null,
   delta_pp:base?100*(tracked-base.probabilities[base.class_id]):null,
   label_changed:base?prediction.class_id!==base.class_id:null};
 }
 const views=['control','keep','cover'].map(kind=>entries.find(entry=>entry.slot.request.kind===kind).slot);
 const all=entries.map(entry=>entry.slot),auxiliary=all.find(slot=>slot.request.kind==='original');
 return freeze({case_id:plan.case_id,source_sha256:plan.source_sha256,width:plan.width,height:plan.height,
  bounds:[...plan.options.bounds],views,auxiliary,total:3,
  completed:views.filter(slot=>slot.status==='completed').length,
  failed:views.filter(slot=>['failed','custody_failed'].includes(slot.status)).length,
  request_counts:{total:all.length,new:all.filter(slot=>slot.status==='missing').length,
   reused:all.filter(slot=>slot.status==='completed').length,
   recorded:all.filter(slot=>!['missing','completed'].includes(slot.status)).length}});
}

export function protocolView(protocol,rows){
 const plan=canonicalProtocol(protocol);
 if(!Array.isArray(rows))throw new Error('Full actual receipt rows are required.');
 // Keep the first accepted owner, including failures. Never hide it with a retry.
 const owner=request=>rows.find(r=>typeof r?.id==='string'&&r.id.length>0
  &&r.source_sha256===plan.source_sha256&&sameValue(r.request,request));
 const control={case_id:plan.case_id,kind:'control',bounds:null};
 const base=owner(control),baseline=base?actualPredictions(base,control,plan):null;
 const tracked=Object.fromEntries(ARMS.map(arm=>[arm,baseline?
  {class_id:baseline[arm].class_id,score:baseline[arm].probabilities[baseline[arm].class_id]}:null]));
 function measurement(prediction,arm){
  const base=tracked[arm],id=prediction.class_id,p=prediction.probabilities;
  const trackedScore=base?p[base.class_id]:null;
  return {class_id:id,score:p[id],tracked_class_id:base?.class_id??null,tracked_score:trackedScore,
   baseline_score:base?.score??null,delta_pp:base?100*(trackedScore-base.score):null,
   label_changed:base?id!==base.class_id:null};
 }
 const statuses=['queued','running','admission_uncertain','custody_failed','failed','completed'];
 const steps=plan.steps.map(step=>{
  const row=step.skipped?null:owner(step.request);
  const predictions=row?actualPredictions(row,step.request,plan):null;
  const status=step.skipped?'skipped':!row?'missing':!statuses.includes(row.status)
   ||(row.status==='completed'&&!predictions)?'invalid':row.status;
  return {...step,row_id:row?.id??null,status,
   A:predictions?measurement(predictions.A,'A'):null,B:predictions?measurement(predictions.B,'B'):null};
 });
 const deltas=steps.flatMap(s=>ARMS.map(arm=>s[arm]?.delta_pp)).filter(Number.isFinite);
 const magnitude=deltas.length?Math.max(1,...deltas.map(Math.abs)):null;
 const firstChanges=Object.fromEntries(ARMS.map(arm=>[arm,steps.find(s=>s[arm]?.label_changed===true)??null]));
 return freeze({steps,tracked,completed:steps.filter(s=>s.status==='completed').length,
  total:steps.filter(s=>!s.skipped).length,failed:steps.filter(s=>['failed','custody_failed'].includes(s.status)).length,
  domain:magnitude===null?null:[-magnitude,magnitude],firstChanges});
}
