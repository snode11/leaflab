import {key, plan, comparisonSpec, candidateClasses} from './workshop-model.mjs';
import {paintPlan, decodeMask, coverage} from './workshop-paint-model.mjs';
import {commandPlanState} from './workshop-execution.mjs';
import {comparisonMix} from './workshop-reel-model.mjs';
import {createProtocol} from './workshop-protocols.mjs';
import {tilePlan} from './workshop-tiles-model.mjs';
import {canRunInputs} from './workshop-capacity.mjs';

/** Pure journal/draft helpers only: no I/O, inference, persistence or state writes.
 * Source: {id, image:{sha256, width, height}} from the native cases registry.
 * Request: {case_id, kind, bounds, mask? | order?}, in native canonical form.
 * Row: {request, source_sha256, status, dimensions?, result?}. Rows are borrowed,
 * never rewritten; metadata-only rows suffice for actionState/sourceRows/exactRow.
 * Completed comparison rows additionally need result.models.{A,B}.{model,prediction}.
 */
const SHA256 = /^[a-f0-9]{64}$/;
const SOURCE_ID = /^[a-zA-Z0-9_-]{1,128}$/;
const UNRESOLVED = new Set(['queued','running','admission_uncertain','custody_failed']);
const FULL_FRAME = new Set(['original','control','blur','grayscale']);
const RECTANGLE = new Set(['crop','cover','keep']);
const PAINT = new Set(['paint_keep','paint_hide']);
const DRAFT_FIELDS = new Set(['mode','bounds','mask','paintMode','stress','focus','order']);
const MODEL_IDS = {A:'flowers_fixed:ordinary:17', B:'flowers_fixed:view_matched:17'};

// Presentation choice only. The name is not a verified reference label and
// neither scores nor image bytes are embedded here. Other installations fall
// back normally when this private upload or its saved whole-image run is absent.
const OPENING_SHA='e36323bbaf48d7d3cee5723ac01b4d2f225215c8e83fa6eafbd89147a58ef7d4';
const OPENING_LABEL=Object.freeze({title:'Bird of Paradise',classId:7});
export function openingExample(source){
 return source?.id==='upload-'+OPENING_SHA&&source.image?.sha256===OPENING_SHA&&source.origin?.kind==='upload'&&source.reference===null?OPENING_LABEL:null;
}
export function preferredOpening(cases,rows){
 const source=cases.find(s=>openingExample(s));if(!source)return null;
 try{
  for(const kind of ['control','original']){
   const record=exactRow(rows,{case_id:source.id,kind,bounds:null},source);
   if(record?.status==='completed')return {source,record};
  }
 }catch{/* Ambiguous or malformed journals are not a recommended opening. */}
 return null;
}

export const labels = Object.freeze({
  original:'Original bytes', control:'Whole-image PNG', crop:'Crop',
  cover:'Hide window', keep:'Keep window', paint_keep:'Keep painted',
  paint_hide:'Hide painted', blur:'Blur', grayscale:'Black-and-white',
  tiles:'Tile layout', sweep:'Three-position crop sweep'
});

/** Numerical custody, not a substitute for the native image archive. */
export function compactJournalExport(journal){
 if(journal?.schema!=='leaflab.workshop-export.v1'||!Array.isArray(journal.results)||!Array.isArray(journal.tomato_results)||!journal.state)throw new Error('A complete native journal is required for export.');
 const omitPixels=value=>Array.isArray(value)?value.map(omitPixels):value&&typeof value==='object'?Object.fromEntries(Object.entries(value).filter(([key])=>key!=='data_base64').map(([key,item])=>[key,omitPixels(item)])):value;
 return {...omitPixels(journal),schema:'leaflab.flower-lab-compact-export.v1',source_schema:journal.schema,image_policy:'Embedded capture PNG bytes omitted. All numerical scores, input requests, outcome records and capture hashes retained. Original input images and captured pixels remain in the native local journal; this is not a standalone image backup.'};
}

/** A divider is meaningful only for edits on the same pixel canvas. Crops and
 * tile layouts have different geometry; never stretch them onto the source. */
export function pixelComparison(row,control){
 try{
  if(!['paint_keep','paint_hide','cover','keep','blur','grayscale'].includes(row?.request?.kind))throw new Error('A pixel divider needs a completed full-frame paint, hide or stress edit. Crops are inspected at their own size.');
  commonLens(row,control,0);
  if(!row.dimensions?.every((n,i)=>n===control.dimensions[i])||row.dimensions.length!==2)throw new Error('The recorded canvases have different dimensions.');
  for(const item of [row,control])if(!/^[a-f0-9]{32}$/.test(item.id||'')||!SHA256.test(item.input_sha256||''))throw new Error('Exact recorded input identities are required.');
  return {available:true,beforeId:control.id,afterId:row.id,dimensions:[...row.dimensions]};
 }catch(error){return {available:false,reason:error.message};}
}

/** Compare model inputs only after establishing the same canvas and geometry.
 * Both arms of each validated receipt must agree on the capture's pixels. */
export function captureComparison(row,control){
 const comparison=pixelComparison(row,control);
 if(!comparison.available||comparison.beforeId===comparison.afterId)return null;
 const [w,h]=comparison.dimensions;
 const valid=(v,index)=>v?.index===index&&v.width===224&&v.height===224&&v.mime==='image/png'
   &&typeof v.data_base64==='string'&&v.data_base64.length>0&&SHA256.test(v.rgb_sha256||'')
   &&Array.isArray(v.bounds)&&v.bounds.length===4&&Array.from(v.bounds).every(Number.isInteger)
   &&v.bounds[0]>=0&&v.bounds[1]>=0&&v.bounds[2]>v.bounds[0]&&v.bounds[3]>v.bounds[1]&&v.bounds[2]<=w&&v.bounds[3]<=h;
 const sameBounds=(a,b)=>a.bounds.every((n,i)=>n===b.bounds[i]);
 const [[aBefore,bBefore],[aAfter,bAfter]]=[control,row].map(r=>['A','B'].map(arm=>r.result.models[arm].views));
 if([aBefore,bBefore,aAfter,bAfter].some(views=>!Array.isArray(views)||views.length!==10))return null;
 const views=[];
 for(let i=0;i<10;i++){
  const [before,beforeB,after,afterB]=[aBefore[i],bBefore[i],aAfter[i],bAfter[i]];
  if(![before,beforeB,after,afterB].every(v=>valid(v,i)&&sameBounds(v,before))
    ||before.rgb_sha256!==beforeB.rgb_sha256||after.rgb_sha256!==afterB.rgb_sha256)return null;
  views.push({before,after,changed:before.rgb_sha256!==after.rgb_sha256});
 }
 return {views,changedCount:views.filter(v=>v.changed).length};
}

/** Display-only arithmetic. The deployed model remains at 50/50. */
export function branchBalance(row,overviewPercent){
 if(!Number.isFinite(overviewPercent)||overviewPercent<0||overviewPercent>100)throw new Error('Choose an overview weight from 0 to 100 percent.');
 return comparisonMix(row,1-overviewPercent/100);
}

function checkedSource(source) {
  if (typeof source?.id !== 'string' || !SOURCE_ID.test(source.id) || !SHA256.test(source?.image?.sha256 || '')) {
    throw new Error('An exact registered source photograph is required.');
  }
  const {width,height} = source.image;
  if (![width,height].every(value => Number.isSafeInteger(value) && value > 0) || width*height > 20_000_000) {
    throw new Error('Bounded source dimensions are required.');
  }
  return source;
}

function checkedBounds(bounds, source) {
  if (!Array.isArray(bounds) || bounds.length !== 4 || !Array.from(bounds).every(Number.isSafeInteger)
    || bounds[0] < 0 || bounds[1] < 0 || bounds[2] > source.image.width || bounds[3] > source.image.height
    || bounds[2]-bounds[0] < 32 || bounds[3]-bounds[1] < 32) {
    throw new Error('Choose integer source bounds at least 32 by 32 pixels.');
  }
  return [...bounds];
}

function checkedRequest(request, source) {
  if (!request || typeof request !== 'object' || Array.isArray(request) || request.case_id !== source.id) {
    throw new Error('The request must belong to this exact source.');
  }
  const kind = request.kind;
  const fields = ['case_id','kind','bounds', ...(PAINT.has(kind) ? ['mask'] : kind === 'tiles' ? ['order'] : [])];
  if (Object.keys(request).sort().join(',') !== fields.sort().join(',')) {
    throw new Error('Use the complete canonical input request, without extra fields.');
  }
  if (RECTANGLE.has(kind)) checkedBounds(request.bounds,source);
  else if (FULL_FRAME.has(kind) || PAINT.has(kind) || kind === 'tiles') {
    if (request.bounds !== null) throw new Error('This input uses the complete source canvas.');
    if (PAINT.has(kind)) {
      const {selected,total} = coverage(decodeMask(request.mask),source.image.width,source.image.height);
      if (!(selected > 0 && selected < total)) throw new Error('A painted input must select part of the photograph.');
    }
    if (kind === 'tiles' && (!Array.isArray(request.order) || request.order.length !== 9
      || !Array.from(request.order).every(value => Number.isInteger(value) && value >= 0 && value < 9)
      || new Set(request.order).size !== 9)) {
      throw new Error('A complete nine-tile permutation is required.');
    }
  } else throw new Error('Unknown recorded input kind.');
  return request;
}

/** A fresh declaration, never a submission. Unused known draft fields may persist
 * across tabs. Stress selects one transform; sweep uses the existing clamped,
 * deduplicated centre/left/right helper (fewer than three at an image edge).
 */
export function draftPlan(source, draft) {
  checkedSource(source);
  if (!draft || typeof draft !== 'object' || Array.isArray(draft)
    || Object.keys(draft).some(field => !DRAFT_FIELDS.has(field))) {
    throw new Error('Choose a supported Flower Lab draft.');
  }
  const base = plan('whole',source.id);
  switch (draft.mode) {
    case 'original': return base;
    case 'crop': return [...base,{case_id:source.id,kind:'crop',bounds:checkedBounds(draft.bounds,source)}];
    case 'paint':
      if (!['keep','hide'].includes(draft.paintMode)) throw new Error('Choose Keep painted or Hide painted.');
      return paintPlan(source,draft.mask,`paint_${draft.paintMode}`);
    case 'duel': return createProtocol('duel',source,{bounds:checkedBounds(draft.bounds,source)}).requests;
    case 'scan': return createProtocol('scan',source).requests;
    case 'zoom': return createProtocol('zoom',source,{focus:draft.focus}).requests;
    case 'tiles': return tilePlan(source,draft.order);
    case 'stress':
      if (['blur','grayscale'].includes(draft.stress)) {
        return [...base,{case_id:source.id,kind:draft.stress,bounds:null}];
      }
      if (draft.stress === 'sweep') {
        return plan('sweep',source.id,checkedBounds(draft.bounds,source),source.image.width,source.image.height);
      }
      throw new Error('Choose Blur, Black-and-white or the crop sweep.');
    default: throw new Error('Choose one of the available image tools.');
  }
}

/** Explicit positions, never a heatmap inferred from incomplete measurements. */
export function experimentSteps(source,draft){
 const requests=draftPlan(source,draft);
 if(['duel','scan','zoom'].includes(draft.mode)){
  const options=draft.mode==='duel'?{bounds:draft.bounds}:draft.mode==='zoom'?{focus:draft.focus}:{};
  const steps=createProtocol(draft.mode,source,options).steps;
  if(draft.mode!=='zoom')return steps;
  return steps.map(step=>{
   const [x,y,x2,y2]=step.bounds,w=x2-x,h=y2-y;
   const widthPercent=Math.round(w/source.image.width*100),heightPercent=Math.round(h/source.image.height*100);
   const shortLabel=widthPercent===heightPercent?`${widthPercent}%`:`${widthPercent}% × ${heightPercent}%`;
   const label=step.request?.kind==='control'?step.label:`${shortLabel} side crop · ${w} × ${h} px${w===32||h===32?' · minimum-size limit':''}`;
   return {...step,label,shortLabel};
  });
 }
 if(draft.mode==='tiles')return requests.filter(r=>r.kind==='tiles').map((request,i)=>({id:'tile-'+i,label:i?'Your tile arrangement':'Intact tile control',request,skipped:false}));
 return requests.slice(draft.mode==='original'?0:2).map((request,i)=>({id:'input-'+i,label:draft.stress==='sweep'?`Position ${i+1}`:labels[request.kind],request,bounds:request.bounds,skipped:false}));
}

/** Restore a recorded edit into an editable declaration; no receipt is changed. */
export function draftFromRequest(source,request){
 checkedRequest(request,source);
 const {kind,bounds}=request;
 if(['original','control'].includes(kind))return {mode:'original'};
 if(kind==='crop')return {mode:'crop',bounds:[...bounds]};
 if(['keep','cover'].includes(kind))return {mode:'duel',bounds:[...bounds]};
 if(kind==='tiles')return {mode:'tiles',order:[...request.order]};
 if(PAINT.has(kind))return {mode:'paint',paintMode:kind==='paint_keep'?'keep':'hide',mask:decodeMask(request.mask)};
 return {mode:'stress',stress:kind};
}

/** All statuses, in supplied order. Returns a new array of the original rows. */
export function sourceRows(rows, source) {
  checkedSource(source);
  if (!Array.isArray(rows)) throw new Error('The recorded-input journal is unavailable.');
  return rows.filter(row => row?.request?.case_id === source.id && row.source_sha256 === source.image.sha256);
}

function matches(row, request, source) {
  if (row?.source_sha256 !== source.image.sha256 || row?.request?.case_id !== source.id) return false;
  try { checkedRequest(row.request,source); } catch { return false; }
  return key(row.request) === key(request);
}

/** Returns the exact row (including failed/pending), or null. Multiple owners
 * are an error, never an arbitrary selection. Fixture prose is not a request.
 */
export function exactRow(rows, request, source) {
  checkedSource(source);
  checkedRequest(request,source);
  if (!Array.isArray(rows)) throw new Error('The recorded-input journal is unavailable.');
  const found = rows.filter(row => matches(row,request,source));
  if (found.length > 1) throw new Error('Multiple recorded owners make this exact input ambiguous.');
  return found[0] || null;
}

/** server is the complete native snapshot: {cases,rows,tomato_rows?,remaining,
 * ready:{ready}}. cost = unrecorded paired inputs; reused = completed exact rows.
 * This is display guidance, not permission to submit: the native adapter must
 * refresh and verify ownership/readiness again immediately before admission.
 */
export function actionState(requests, server, {busy=false,pending=null}={}) {
  let cost = 0, reused = 0;
  const state = (phase,label,detail,disabled=true) => ({phase,label,detail,disabled,cost,reused});
  if (Array.isArray(requests) && requests.length === 0) {
    return state('empty','Choose an input','Finish an edit to prepare an exact input. Editing runs no models.');
  }
  if (!Array.isArray(requests) || !Array.isArray(server?.rows) || !Array.isArray(server?.cases)
    || (server.tomato_rows !== undefined && !Array.isArray(server.tomato_rows))) {
    return state('blocked','Input state unavailable','Refresh the existing journal and registered source before Run or Load.');
  }
  let command;
  try {
    const sources = server.cases.filter(source => source?.id === requests[0]?.case_id);
    if (sources.length !== 1) throw new Error('One unambiguous registered source is required.');
    const source = checkedSource(sources[0]);
    for (const request of requests) checkedRequest(request,source);
    if (new Set(requests.map(key)).size !== requests.length) throw new Error('The plan repeats an exact input.');
    const owners = requests.map(request => exactRow(server.rows,request,source));
    // The native journal deduplicates by request key. A same-key row with a
    // conflicting source/shape cannot be treated as fresh work or valid reuse.
    for (const request of requests) {
      if (server.rows.some(row => row?.request && key(row.request) === key(request) && !matches(row,request,source))) {
        throw new Error('A recorded request has conflicting source or input identity. Do not resubmit it.');
      }
    }
    const matched = owners.filter(Boolean);
    command = commandPlanState(requests,matched);
    cost = command.cost;
    reused = matched.filter(row => row.status === 'completed').length;
    if (matched.some(row => !['completed','failed',...UNRESOLVED].includes(row.status))) {
      command = {...command,phase:'recorded'};
    }
  } catch (error) {
    return state('blocked','Verify the recorded input',error.message);
  }

  const globalRows = [...server.rows,...(server.tomato_rows || [])];
  const active = globalRows.find(row => row?.id === pending && UNRESOLVED.has(row.status))
    || globalRows.find(row => UNRESOLVED.has(row?.status));
  if (pending || active) {
    if (busy && active?.status === 'running') {
      return state('pending',server.rows.includes(active) ? 'Processing with A17 + B17' : 'Processing the accepted request',
        'The accepted request is running. Wait for its existing receipt; no replacement is submitted.');
    }
    if (busy && active?.status === 'queued') {
      return state('pending','Queued for the models','The existing request is accepted but is not confirmed processing. Do not submit another input.');
    }
    return state('pending','Check the accepted request',
      active?.status === 'custody_failed'
        ? 'The existing receipt needs attention. Its request remains owned; no fresh Run or automatic retry.'
        : 'Read or recover the same accepted request ID before Run or Load. No replacement is submitted.');
  }
  if (busy) return state('busy','Preparing this input','Checking the exact input and saved receipts. Fresh model execution is not yet confirmed.');
  if (command.phase === 'failed') {
    return state('failed','Inspect the failed input','A declared input has a failed recorded attempt. It is not retried automatically; inspect the saved trail.');
  }
  if (command.phase === 'recorded') {
    return state('recorded','Inspect the recorded input','A declared input has no verified completed status. No successful Load or new submission is offered.');
  }
  if (command.phase === 'completed') {
    return state('completed','Load saved result',`0 new inputs · ${reused} recorded input${reused === 1 ? '' : 's'} · no models run.`,false);
  }
  if (!canRunInputs(server,cost)) {
    return state('blocked','Not enough paired tests','This exact plan exceeds the verified remaining allowance. Existing results are preserved; the limit is not extended.');
  }
  if (server.ready?.ready !== true) {
    return state('blocked','New inference unavailable','The local runtime is unavailable. Editing and exact saved-result replay remain possible; no new test was submitted.');
  }
  return state('new','Run A17 + B17',`${cost} new paired input${cost === 1 ? '' : 's'} · ${reused} completed input${reused === 1 ? '' : 's'} reused. Only explicit Run requests models.`,false);
}

/** Compare one class, never one model's winner against another model's winner.
 * Returns {A:{before,after,delta},B:{before,after,delta}}; scores are 0..1 and
 * delta is percentage points. Invalid/unrelated/original-only comparisons throw.
 * Each model identity must include the fixed A17/B17 id, checkpoint_sha256,
 * class_map_sha256 and preprocessing_id. Both rows need complete 102-class
 * final prediction vectors. The service remains responsible for receipt custody.
 */
export function commonLens(row, baseline, classId) {
  if (!Number.isInteger(classId) || classId < 0 || classId > 101) throw new Error('Choose one of the 102 named classes.');
  if (row?.status !== 'completed' || baseline?.status !== 'completed'
    || !row.request || !baseline.request || ['original','control'].includes(row.request.kind)) {
    throw new Error('A completed edited input and matching control are required; original-only inputs have no change chart.');
  }
  const source = checkedSource({id:baseline.request.case_id,image:{sha256:baseline.source_sha256,
    width:baseline.dimensions?.[0],height:baseline.dimensions?.[1]}});
  checkedRequest(row.request,source);
  checkedRequest(baseline.request,source);
  comparisonSpec(row,baseline);
  if (key(row.request) === key(baseline.request)) throw new Error('Choose a genuine edited input for the change chart.');
  for (const completed of [row,baseline]) {
    // Array.every/reduce skip holes; the shared validator needs a dense-vector
    // guard so a missing class cannot turn into undefined or a NaN delta.
    for (const arm of ['A','B']) {
      const probabilities = completed.result?.models?.[arm]?.prediction?.probabilities;
      if (!Array.isArray(probabilities) || !Array.from(probabilities).every(Number.isFinite)) {
        throw new Error('Complete class scores are required.');
      }
    }
    candidateClasses(completed,null);
  }
  const result = {};
  for (const arm of ['A','B']) {
    const beforeModel = baseline.result.models[arm], afterModel = row.result.models[arm];
    const beforeIdentity = beforeModel.model, afterIdentity = afterModel.model;
    if (beforeIdentity?.id !== MODEL_IDS[arm] || afterIdentity?.id !== MODEL_IDS[arm]
      || !SHA256.test(beforeIdentity?.checkpoint_sha256 || '')
      || afterIdentity?.checkpoint_sha256 !== beforeIdentity.checkpoint_sha256
      || !SHA256.test(beforeIdentity?.class_map_sha256 || '')
      || afterIdentity?.class_map_sha256 !== beforeIdentity.class_map_sha256
      || beforeIdentity.class_map_sha256 !== baseline.result.models.A.model.class_map_sha256
      || typeof beforeIdentity.preprocessing_id !== 'string' || !beforeIdentity.preprocessing_id
      || afterIdentity?.preprocessing_id !== beforeIdentity.preprocessing_id
      || beforeIdentity.preprocessing_id !== baseline.result.models.A.model.preprocessing_id
      || [row,baseline].some(value => value.result.task_id !== undefined && value.result.task_id !== 'flowers')) {
      throw new Error('Matching fixed A17/B17 checkpoints, class maps and preprocessing are required.');
    }
    const before = beforeModel.prediction.probabilities[classId], after = afterModel.prediction.probabilities[classId];
    result[arm] = {before,after,delta:100*(after-before)};
  }
  return result;
}
