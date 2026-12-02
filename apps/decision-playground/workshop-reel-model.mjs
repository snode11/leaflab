import {candidateClasses,comparisonSpec,measurementControlFor,plan,planAvailability,move,clamp} from './workshop-model.mjs';
import {unlimitedRuns,capacityLabel} from './workshop-capacity.mjs';
const classCheck=id=>{if(!Number.isInteger(id)||id<0||id>101)throw new Error('Choose one recorded flower class.');};
function sourceCheck(source){if(typeof source?.id!=='string'||!/^[a-f0-9]{64}$/.test(source?.image?.sha256||''))throw new Error('An exact photograph is required.');}
export const inputNames={original:'Original bytes',control:'Whole-image PNG',crop:'Crop',keep:'Keep window',cover:'Remove window',blur:'Blur',grayscale:'Black-and-white',paint_keep:'Paint · Keep',paint_hide:'Paint · Hide',tiles:'Tile layout'};
export function reelRows(rows,source){
 sourceCheck(source);const seen=new Set();
 return rows.filter(row=>row?.request?.case_id===source.id&&row.source_sha256===source.image.sha256).map(row=>{
  if(!/^[a-f0-9]{32}$/.test(row.id)||seen.has(row.id))throw new Error('Duplicate or invalid recorded input identity.');seen.add(row.id);return row;
 });
}
export function defaultReelClass(source,control){
 const id=source?.reference?.class_id??control?.result?.models?.B?.prediction?.class_id??null;
 return Number.isInteger(id)&&id>=0&&id<102?id:null;
}
export function reelFrame(row,control,trackedClass){
 classCheck(trackedClass);
 if(row?.status!=='completed')return {status:row?.status||'unavailable',compatible:false,A:null,B:null,error:row?.error||null};
 candidateClasses(row,null);
 const same=control?.status==='completed'&&control.request?.kind==='control'&&row.request?.case_id===control.request.case_id&&/^[a-f0-9]{64}$/.test(row.source_sha256||'')&&row.source_sha256===control.source_sha256;
 if(same)candidateClasses(control,null);
 let compatible=Boolean(same);const result={status:'completed',error:null};
 for(const arm of ['A','B']){
  const model=row.result.models[arm],p=model.prediction;
  if(!Number.isInteger(p.class_id)||p.class_id<0||p.class_id>101||p.probabilities[p.class_id]!==Math.max(...p.probabilities))throw new Error('The recorded winning class is invalid.');
  const checkpoint=model.model?.checkpoint_sha256;
  const aligned=same&&/^[a-f0-9]{64}$/.test(checkpoint||'')&&checkpoint===control.result.models[arm].model?.checkpoint_sha256;
  compatible=compatible&&Boolean(aligned);
  const baseline=aligned?control.result.models[arm].prediction.probabilities[trackedClass]:null;
  result[arm]={winner:p.class_id,score:p.probabilities[p.class_id],tracked:p.probabilities[trackedClass],baseline,delta:baseline===null?null:100*(p.probabilities[trackedClass]-baseline)};
 }
 return {...result,compatible};
}
export function reelControl(row,rows,fallback=null){
 const control=measurementControlFor(row,rows)||fallback;
 try{return comparisonFrame(row,control,0).compatible?control:null;}catch{return null;}
}
export function reelSeries(rows,control,trackedClass){
 classCheck(trackedClass);
 const points=rows.map((row,index)=>{
  try{const frame=comparisonFrame(row,reelControl(row,rows,control),trackedClass);return {index,id:row.id,A:frame.compatible?frame.A.tracked:null,B:frame.compatible?frame.B.tracked:null,error:frame.error,status:frame.status};}
  catch(error){return {index,id:row.id,A:null,B:null,error:error.message,status:'unavailable'};}
 });
 const segments={A:[],B:[]};
 for(const arm of ['A','B']){let active=null;for(const point of points){if(point[arm]===null){active=null;continue;}if(!active){active=[];segments[arm].push(active);}active.push(point);}}
 return {points,segments};
}
export function reelSnapshot(source,selected,classId){
 sourceCheck(source);classCheck(classId);if(!/^[a-f0-9]{32}$/.test(selected||''))throw new Error('Select an actual recorded input.');
 return {schema:'leaflab.response-reel.v1',case_id:source.id,source_sha256:source.image.sha256,selected,classId};
}
export function restoreReel(saved,source,rows){
 try{
  if(!saved||Object.keys(saved).sort().join(',')!=='case_id,classId,schema,selected,source_sha256'||saved.schema!=='leaflab.response-reel.v1'||saved.case_id!==source.id||saved.source_sha256!==source.image.sha256)return null;
  reelSnapshot(source,saved.selected,saved.classId);if(!reelRows(rows,source).some(row=>row.id===saved.selected))return null;
  return {selected:saved.selected,classId:saved.classId};
 }catch{return null;}
}
export function reelOpeningIndex(rows,currentId,restoredId){for(const id of [currentId,restoredId]){const index=rows.findIndex(r=>r.id===id);if(index>=0)return index;}return Math.max(0,rows.length-1);}

/** One actual input, two students, every class. No inferred correctness. */
export function comparisonModels(ready){
 return [['A','ordinary','Ordinary teaching'],['B','view_matched','View-matched teaching']].map(([arm,condition,name])=>{
  const m=ready?.models?.[arm],available=ready?.ready===true&&m?.id===`flowers_fixed:${condition}:17`&&/^[a-f0-9]{64}$/.test(m.checkpoint_sha256||'');
  return {arm,name:`${arm}17 · ${name}`,available,availability:available?'Checkpoint found':'Unavailable',id:m?.id||null};
 });
}
export function comparisonUsage({server={},row=null,mode='image',editing=false,plan=null,busy=false,pending=null,active=null,operation='idle'}={}){
 active=active||server.rows?.find(r=>['queued','running','admission_uncertain','custody_failed'].includes(r.status));
 const found=comparisonModels(server.ready).every(m=>m.available),cached=plan?.cost===0,showRun=mode==='image'&&editing;
 const blocked=busy||Boolean(pending)||Boolean(active)||['preparing','checking','loading_saved'].includes(operation);
 const available=Boolean(plan?.allowed)&&(cached||found),remaining=server.remaining??0,limit=server.limit??64;
 const result={title:'Viewing a saved result',modelState:'No models running',guide:'Choose a saved input below. Use the divider handle to compare its pixels, or draw a test region.',interaction:'saved',showRun,canRun:showRun&&available&&!blocked,runLabel:cached?'Load saved comparison':'Run A17 + B17',cost:cached?'Exact inputs already have results. No model will run.':`${plan?.cost??'—'} new input${plan?.cost===1?'':'s'} · A17 + B17 on each · ${capacityLabel(server)}.`};
 if(showRun&&!available){result.runLabel='New test unavailable';result.cost=!unlimitedRuns(server)&&remaining===0&&!cached?`${limit} / ${limit} inputs used. No new model run is available; saved comparisons still work.`:!found&&!cached?'Student checkpoints unavailable. Saved results are still readable.':plan?.reason||'Draw a valid region first.';}
 if(mode==='branches')Object.assign(result,{title:'Inspecting saved branch outputs',guide:'Choose Whole view, Nine details, or Final answer. These are the selected input’s saved outputs; an optional different balance is calculation only. No model runs.',interaction:'reference'});
 else if(mode==='classes')Object.assign(result,{title:'Inspecting saved class scores',guide:'Click a class row or choose a class. Both columns use the same saved input; no model runs.',interaction:'reference'});
 else if(editing)Object.assign(result,{title:'Draft region · not tested',guide:cached?'This exact crop and the photo with that region covered already have saved answers. Load the comparison; no model runs.':'Drag a rectangle, then Run A17 + B17. Both students test the crop and the photo with that region covered; missing whole-photo controls are included.',interaction:'draw'});
 else if(!row)Object.assign(result,{title:'No saved result for this photo',guide:'Draw a test region to prepare an input. No answer is shown until the input has a completed result.',interaction:'reference'});
 else if(row.status!=='completed')Object.assign(result,{title:'Saved input did not complete',guide:'This saved attempt has no completed pair of model answers. Choose another result or read its error.'});
 if(pending&&!busy)Object.assign(result,{title:'Existing request needs recovery',modelState:'Execution status not confirmed',guide:'Use Recover existing request. Do not submit a replacement input.',canRun:false});
 else if(active?.status==='running')Object.assign(result,{title:'Processing the accepted input',modelState:'Processing with A17 + B17 on local CPU',guide:'Wait for this exact request. The previous saved answer stays labelled until completion.',canRun:false});
 else if(active?.status==='queued')Object.assign(result,{title:'Accepted input is queued',modelState:'Queued for A17 + B17 · not yet confirmed processing',guide:'The request is accepted. Wait for its result; do not click Run again.',canRun:false});
 else if(active||pending)Object.assign(result,{title:'Checking the accepted request',modelState:'Execution status not confirmed',guide:'Keep this request ID. Recovery reads its status without a second submission.',canRun:false});
 else if(operation==='checking')Object.assign(result,{title:'Checking model availability',modelState:'Checking files only · no model run',guide:'Reading local readiness and the remaining allowance.',canRun:false});
 else if(operation==='loading_saved'||operation==='preparing'&&cached)Object.assign(result,{title:'Loading the saved comparison',modelState:'No models running',guide:'Reading the exact recorded inputs and answers. No inference is being submitted.',canRun:false});
 else if(operation==='preparing'||busy)Object.assign(result,{title:'Preparing the comparison',modelState:'Checking inputs · model execution not yet confirmed',guide:'Validating the source, saved inputs and allowance before any new test.',canRun:false});
 else if(operation==='failed')Object.assign(result,{title:'The action did not complete',guide:'Read the error below. The last completed result is retained; nothing is retried automatically.'});
 else if(operation==='completed')result.title='Comparison completed';
 else if(operation==='reused')result.title='Saved comparison loaded';
 return result;
}
export function initialComparisonSelection(rows,currentId,restoredId){
 return rows.find(r=>r.id===currentId)?.id||rows.find(r=>r.id===restoredId)?.id||rows.find(r=>r.status==='completed'&&['keep','cover','blur','grayscale','paint_keep','paint_hide'].includes(r.request.kind))?.id||rows.find(r=>r.status==='completed'&&r.request.kind==='control')?.id||rows[0]?.id||null;
}
export function comparisonRecordStatus(row){
 try{const frame=comparisonFrame(row,null,0);return frame.agreement===null?frame.status:frame.agreement?'Same top label':'Different top labels';}catch{return 'Response unavailable';}
}
export const comparisonKeepable=row=>['Same top label','Different top labels'].includes(comparisonRecordStatus(row));
export function comparisonAgreement(frame,mix){
 if(mix&&!mix.recorded){const prefix=mix.detailWeight===0?'Whole-view: ':mix.detailWeight===1?'Pooled details: ':'What-if: ';if(mix.A.winner===null||mix.B.winner===null)return {label:prefix+'tied top scores',split:false};const same=mix.A.winner===mix.B.winner;return {label:prefix+(same?'same top label':'different top labels'),split:!same};}
 return {label:frame.agreement===null?'No comparable answers':frame.agreement?'Same top label':'Different top labels',split:frame.agreement===false};
}
export function comparisonFrame(row,control,classId){
 const tiles=row?.request?.kind==='tiles',frame=reelFrame(row,tiles?null:control,classId);
 if(!frame.A)return {...frame,agreement:null,differences:[]};
 if(tiles&&control){try{comparisonSpec(row,control);candidateClasses(control,null);for(const arm of ['A','B']){frame[arm].baseline=control.result.models[arm].prediction.probabilities[classId];frame[arm].delta=100*(frame[arm].tracked-frame[arm].baseline);}frame.compatible=true;}catch{/* Incompatible controls have no inferred delta. */}}
 const a=row.result.models.A.prediction.probabilities,b=row.result.models.B.prediction.probabilities;
 return {...frame,agreement:frame.A.winner===frame.B.winner,differences:a.map((value,id)=>({classId:id,A:value,B:b[id],gapPP:100*(b[id]-value),rankA:1+a.filter(v=>v>value).length,rankB:1+b.filter(v=>v>b[id]).length}))};
}
/** Display comparison only. An arbitrary pinned input is not a study control. */
export function comparisonPair(row,reference,classId){
 classCheck(classId);const unavailable=reason=>({compatible:false,reason,A:null,B:null});
 if(!row||!reference)return unavailable('A completed reference input is required; no comparison values substituted.');
 if(row.status!=='completed'||reference.status!=='completed')return unavailable('Both recorded inputs must have completed model outputs.');
 if(typeof row.request?.case_id!=='string'||row.request.case_id!==reference.request?.case_id||!/^[a-f0-9]{64}$/.test(row.source_sha256||'')||row.source_sha256!==reference.source_sha256)return unavailable('These inputs do not share the exact source photograph and hash.');
 try{
  const selected=reelFrame(row,null,classId),before=reelFrame(reference,null,classId),result={compatible:true,reason:'',identical:row.id===reference.id};
  for(const arm of ['A','B']){
   const checkpoint=row.result.models[arm].model?.checkpoint_sha256;
   if(!/^[a-f0-9]{64}$/.test(checkpoint||'')||checkpoint!==reference.result.models[arm].model?.checkpoint_sha256)return unavailable('A student checkpoint differs; no before/after comparison calculated.');
   result[arm]={winner:selected[arm].winner,score:selected[arm].score,referenceWinner:before[arm].winner,referenceScore:before[arm].score,tracked:selected[arm].tracked,referenceTracked:before[arm].tracked,deltaPP:100*(selected[arm].tracked-before[arm].tracked),labelChanged:selected[arm].winner!==before[arm].winner};
  }
  return result;
 }catch{return unavailable('A recorded probability vector or winner is invalid; no before/after values substituted.');}
}
export function comparisonCaptures(row){
 const unavailable=reason=>({available:false,reason,views:[]});
 if(row?.status!=='completed')return unavailable('A completed received-input record is required.');
 try{
  reelFrame(row,null,0);const a=row.result.models.A.views,b=row.result.models.B.views,[w,h]=row.dimensions;
  if(!Array.isArray(a)||!Array.isArray(b)||a.length!==10||b.length!==10||![w,h].every(v=>Number.isInteger(v)&&v>0))throw Error();
  for(let i=0;i<10;i++){
   const x=a[i],y=b[i],bounds=x.bounds;
   if(x.index!==i||x.kind!==(i?'detail':'overview')||x.width!==224||x.height!==224||!['image/png','image/jpeg'].includes(x.mime)||typeof x.data_base64!=='string'||!x.data_base64.length||x.data_base64.length>1500000||!/^[A-Za-z0-9+/]+={0,2}$/.test(x.data_base64)||!/^[a-f0-9]{64}$/.test(x.rgb_sha256||'')||!Array.isArray(bounds)||bounds.length!==4||!bounds.every(Number.isInteger)||bounds[0]<0||bounds[1]<0||bounds[2]>w||bounds[3]>h||bounds[2]<=bounds[0]||bounds[3]<=bounds[1])throw Error();
   if(['index','kind','width','height','mime','data_base64','rgb_sha256'].some(k=>x[k]!==y[k])||JSON.stringify(bounds)!==JSON.stringify(y.bounds))throw Error();
  }
  return {available:true,reason:'Identical actual captures supplied to A17 and B17.',views:a.map(v=>({index:v.index,kind:v.kind,bounds:[...v.bounds],src:`data:${v.mime};base64,${v.data_base64}`,width:v.width,height:v.height}))};
 }catch{return unavailable('The ten matching actual captures are missing or inconsistent. No replacement inputs are generated.');}
}
/** Spatial display only: bind a recorded capture to its exact submitted canvas. */
export function comparisonCaptureGeometry(row,index){
 const unavailable=()=>({available:false,reason:'The capture cannot be linked to this exact submitted input. No source image or geometry is substituted.',input:null,capture:null});
 try{
  const captures=comparisonCaptures(row),[width,height]=row.dimensions||[],sha256=row.input_sha256;
  if(!captures.available||!Number.isInteger(index)||index<0||index>9||!/^[a-f0-9]{32}$/.test(row.id||'')||!/^[a-f0-9]{64}$/.test(sha256||''))return unavailable();
  for(const result of [row.result,row.result.models.A,row.result.models.B])if(result.request_id!==row.id||result.input?.sha256!==sha256||result.input.width!==width||result.input.height!==height)return unavailable();
  for(let i=0;i<10;i++){
   const x=(i-1)%3/4,y=Math.floor((i-1)/3)/4,expected=i?[Math.floor(x*width),Math.floor(y*height),Math.ceil((x+.5)*width),Math.ceil((y+.5)*height)]:[0,0,width,height];
   for(const arm of ['A','B']){const view=row.result.models[arm].views[i];if(view.id!==`${row.id}:${i}`||view.origin!=='live_preprocessing'||view.bounds.some((n,k)=>n!==expected[k]))return unavailable();}
  }
  const capture=captures.views[index],[left,top,right,bottom]=capture.bounds;
  return {available:true,reason:'Recorded capture geometry within the submitted input.',input:{id:row.id,sha256,width,height,src:'/workshop/inputs/'+row.id},index,kind:capture.kind,bounds:[...capture.bounds],rect:{x:left,y:top,width:right-left,height:bottom-top},capture};
 }catch{return unavailable();}
}
const probabilityVector=value=>Array.isArray(value)&&value.length===102&&value.every(v=>Number.isFinite(v)&&v>=0&&v<=1)&&Math.abs(value.reduce((a,b)=>a+b,0)-1)<.001;
export function comparisonMix(row,detailWeight){
 if(!Number.isFinite(detailWeight)||detailWeight<0||detailWeight>1)throw new Error('Choose an overview/detail balance between0 and1.');
 if(row?.status!=='completed')throw new Error('Actual completed branch outputs are required.');
 candidateClasses(row,null);const result={recorded:detailWeight===.5,detailWeight};
 for(const arm of ['A','B']){
  const model=row.result.models[arm],overview=model.branches?.overview_probabilities,detail=model.branches?.detail_probabilities,final=model.prediction.probabilities;
  if(!probabilityVector(overview)||!probabilityVector(detail))throw new Error('These branch vectors are unavailable or invalid. No substitute has been calculated.');
  if(overview.some((v,i)=>Math.abs((v+detail[i])/2-final[i])>1e-5))throw new Error('The branches do not reproduce this recorded final answer.');
  const probabilities=result.recorded?[...final]:overview.map((v,i)=>(1-detailWeight)*v+detailWeight*detail[i]);
  const maximum=Math.max(...probabilities),ties=probabilities.flatMap((v,i)=>v===maximum?[i]:[]);
  result[arm]={probabilities,score:maximum,ties,winner:result.recorded?model.prediction.class_id:ties.length===1?ties[0]:null};
 }
 return result;
}
const receiptID=id=>typeof id==='string'&&/^[a-f0-9]{32}$/.test(id);
export function comparisonSnapshot(source,settings){
 sourceCheck(source);classCheck(settings.classId);
 const {selected,bounds,mode,alpha,rack,editing=false}=settings,{width,height}=source.image;
 if(selected!==null&&!receiptID(selected)||!Array.isArray(bounds)||bounds.length!==4||!bounds.every(Number.isInteger)||bounds[0]<0||bounds[1]<0||bounds[2]>width||bounds[3]>height||bounds[2]-bounds[0]<32||bounds[3]-bounds[1]<32)throw new Error('The comparison draft must match the exact source bounds.');
 if(!['image','classes','branches'].includes(mode)||!Number.isFinite(alpha)||alpha<0||alpha>1||typeof editing!=='boolean'||!Array.isArray(rack)||rack.length>3||new Set(rack).size!==rack.length||!rack.every(receiptID))throw new Error('Invalid comparison display controls.');
 if(Object.hasOwn(settings,'referenceId')&&settings.referenceId!==null&&!receiptID(settings.referenceId)||Object.hasOwn(settings,'layout')&&!['paired','overlay'].includes(settings.layout))throw new Error('Invalid pinned reference or image layout.');
 return {schema:'leaflab.model-duel.v1',case_id:source.id,source_sha256:source.image.sha256,selected,classId:settings.classId,bounds:[...bounds],mode,alpha,rack:[...rack],editing,...(Object.hasOwn(settings,'referenceId')?{referenceId:settings.referenceId}:{}),...(Object.hasOwn(settings,'layout')?{layout:settings.layout}:{})};
}
export function restoreComparison(saved,source,rows){
 try{
  const required=['alpha','bounds','case_id','classId','mode','rack','schema','selected','source_sha256'],allowed=[...required,'editing','referenceId','layout'];
  if(!saved||required.some(k=>!Object.hasOwn(saved,k))||Object.keys(saved).some(k=>!allowed.includes(k))||saved.schema!=='leaflab.model-duel.v1'||saved.case_id!==source.id||saved.source_sha256!==source.image.sha256)return null;
  const settings=comparisonSnapshot(source,saved),valid=reelRows(rows,source);
  if(settings.selected!==null&&!valid.some(r=>r.id===settings.selected)||settings.rack.some(id=>!valid.some(r=>r.id===id&&comparisonKeepable(r))))return null;
  if(settings.referenceId&&!comparisonPair(valid.find(r=>r.id===settings.selected),valid.find(r=>r.id===settings.referenceId),settings.classId).compatible)return null;
  return settings;
 }catch{return null;}
}
export function comparisonWindow(source,bounds,server){
 comparisonSnapshot(source,{selected:null,classId:0,bounds,mode:'image',alpha:.5,rack:[]});
 const requests=plan('microscope',source.id,bounds,source.image.width,source.image.height);
 return {...planAvailability(requests,server),requests};
}
export function comparisonMove(source,bounds,key,resizing=false){
 comparisonSnapshot(source,{selected:null,classId:0,bounds,mode:'image',alpha:.5,rack:[]});
 const dx=key==='ArrowLeft'?-10:key==='ArrowRight'?10:0,dy=key==='ArrowUp'?-10:key==='ArrowDown'?10:0;
 return resizing?[bounds[0],bounds[1],clamp(bounds[2]+dx,bounds[0]+32,source.image.width),clamp(bounds[3]+dy,bounds[1]+32,source.image.height)]:move(bounds,dx,dy,source.image.width,source.image.height);
}
export function comparisonPoint(source,event,matrix){
 sourceCheck(source);if(!matrix||![matrix.a,matrix.b,matrix.c,matrix.d,matrix.e,matrix.f,event.clientX,event.clientY].every(Number.isFinite))throw new Error('The displayed photograph geometry is unavailable.');
 const {a,b,c,d,e,f}=matrix,det=a*d-b*c;if(!Number.isFinite(det)||det===0)throw new Error('The displayed photograph transform is unavailable.');
 const x=event.clientX-e,y=event.clientY-f;
 return [clamp((d*x-c*y)/det/source.image.width,0,1),clamp((a*y-b*x)/det/source.image.height,0,1)];
}
