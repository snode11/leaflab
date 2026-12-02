import {key,required} from './workshop-model.mjs';
import {canRunInputs} from './workshop-capacity.mjs';

export function commandPlanState(requests,rows=[]){
 if(!requests?.length)return {phase:'empty',blocked:true,cost:0};
 const matched=(requests||[]).map(request=>rows.find(row=>key(row.request)===key(request))),cost=required(requests||[],rows);
 if(matched.some(r=>['queued','running','admission_uncertain','custody_failed'].includes(r?.status)))return {phase:'pending',blocked:true,cost};
 if(matched.some(r=>r?.status==='failed'))return {phase:'failed',blocked:true,cost};
 if(cost)return {phase:'new',blocked:false,cost};
 return {phase:matched.length&&matched.every(r=>r?.status==='completed')?'completed':'recorded',blocked:false,cost};
}
export function executionActivity(state){
 const accepted=state.records?.get(state.pending)||state.server?.rows?.find(r=>r.id===state.pending);
 return executionNotice({busy:state.busy,pending:state.pending,activeStatus:accepted?.status,lastRun:state.lastRun});
}

const GUIDE_TOOLS={
 bench:{run:'bench-region',editor:'bench-editor',edit:'Draw a region',how:'Drag on the photograph to draw a rectangle. Arrow keys move the focused rectangle; Shift + arrows resize. No model runs while editing.'},
 paint:{run:'paint-run',editor:'paint-editor',recover:'paint-recover',edit:'Paint part of the photograph',how:'Drag the brush over part of the photograph. Arrows move the brush; Space paints. Empty or full masks need an edit. No model runs while painting.'},
 tiles:{run:'tiles-run',editor:'tiles-editor',recover:'tiles-recover',edit:'Arrange the tiles',how:'Drag a tile onto another, or click two tiles to swap. Arrows move focus; Enter selects. No model runs while arranging.'},
 scan:{run:'experiment-run',editor:'experiment-editor',recover:'experiment-recover',edit:'Choose the scanner grid',how:'Review the fixed grid. Uncheck Protect current workbench region if every cell is protected. Selecting a cell or changing protection runs no model.'},
 zoom:{run:'experiment-run',editor:'experiment-editor',recover:'experiment-recover',edit:'Choose the focal point',how:'Click the photograph to place the focal point; arrows move it and Home centres it. No model runs while choosing.'},
 duel:{run:'experiment-run',editor:'experiment-editor',recover:'experiment-recover',edit:'Draw the shared rectangle',how:'Drag a rectangle on the photograph; drag inside to move it or its corner to resize. Arrows move; Shift + arrows resize. No model runs while drawing.'},
 compare:{run:'compare-run',editor:'compare-editor',recover:'compare-recover',edit:'Draw a comparison region',how:'Drag on the photograph to draw a region. Arrows move; Shift + arrows resize. No model runs while drawing.'},
 reel:{edit:'Choose a recorded input',how:'Select or scrub a recorded input. Playback uses saved responses; no model runs.'}
};

/** Display facts only: no control invocation, persistence, pixel work or I/O. */
export function workshopNextAction(state={},source,tool,local={}){
 const info=Object.hasOwn(GUIDE_TOOLS,tool)?GUIDE_TOOLS[tool]:null,sourceId=source?.id,sha=source?.image?.sha256;
 const plans=Array.isArray(local.plans)?local.plans:[],allRows=state.server?.rows||[];
 const rows=allRows.filter(row=>row?.source_sha256===sha&&row.request?.case_id===sourceId);
 const owners=plans.map(request=>rows.find(row=>key(row.request)===key(request)));
 const pending=state.pending?state.records?.get(state.pending)||allRows.find(row=>row.id===state.pending):null;
 const active=pending||allRows.find(row=>['queued','running','admission_uncertain','custody_failed'].includes(row.status));
 const current=local.current,targets=local.targets||plans.slice(-1);
 const stamp=JSON.stringify([tool,sourceId,sha,source?.image?.width,source?.image?.height,state.caseId,state.photo?.sha256,
  state.generation,state.sourceGeneration,plans.map(key),owners.map(row=>row?[row.id,row.status]:null),
  current?[current.id,current.status,current.source_sha256,current.input_sha256,current.request?key(current.request):null]:null,
  local.selection,local.mode,local.editing,local.gesture,local.displayed,local.runEnabled,local.editorEnabled,local.recoverAvailable,
  local.loading,local.issue,local.playing,local.rowCount,local.captures,state.hydrating,state.picking,state.sourceLoading,
  state.busy,state.pending,active?.id,active?.status,state.lastRun?.phase,state.server?.remaining,state.server?.run_policy,state.server?.ready?.ready]);
 const action=(kind,id,label)=>({kind,id,label});
 const result=(phase,title,detail,next=null)=>Object.freeze({phase,title,detail,stamp,action:next?Object.freeze(next):null});
 if(!info)return result('blocked','Tool unavailable','Open an existing image tool. No model action is available.');
 const editRequired=()=>local.editorEnabled===false?result('blocked','Current editor is unavailable','Read the current tool warning before editing. No action is offered while its existing editor is disabled.'):
  result('edit',info.edit,info.how,action('focus',info.editor,info.edit));
 if(state.busy){
  if(active?.status==='running')return result('waiting','Processing with A17 + B17','Wait for the accepted input. Previous answers still belong to their recorded input.');
  if(active?.status==='queued')return result('waiting','Queued for A17 + B17','The input is accepted, not yet confirmed processing. Do not click Run again.');
  if(state.lastRun?.phase==='reuse')return result('waiting','Loading recorded responses','Reading exact saved inputs and answers; no new model submission for this input.');
  return result('waiting','Preparing this comparison','Checking the input and receipts. Fresh model execution is not yet confirmed.');
 }
 const preparingAction=local.loading&&local.loading!=='pixels';
 const loadingSource=state.hydrating||state.picking||state.sourceLoading||local.loading;
 if(preparingAction||(!state.pending&&!active&&loadingSource)){
  const saved=local.loading==='pixels'||local.loading==='loading_saved';
  return result('waiting',saved?'Loading recorded input':'Preparing the image tool',saved?'Opening exact saved pixels or receipts. No models run for this loading.':'Wait for source and tool preparation. No fresh model execution is confirmed.');
 }
 if(active?.status==='custody_failed')return result('blocked','Receipt custody needs attention','The accepted input remains owned. Read its recorded error; no new Run or automatic retry.');
 if(state.pending||active){
  const recovery=state.pending&&info.recover&&local.recoverAvailable?action('control',info.recover,'Recover existing request'):null;
  return result('recover','Recover the accepted request','Use the existing recovery control to read the same request. Do not submit a replacement. No fresh Run.',recovery);
 }
 if(!sourceId||typeof sha!=='string'||!/^[a-f0-9]{64}$/.test(sha)||state.caseId!==sourceId||state.photo?.sha256!==sha)
  return result('blocked','Confirm the photograph','Choose or finish opening the exact source photograph before editing or running models.');
 if(local.issue)return result('blocked','This input is unavailable','Read the local source, geometry or pixel warning. No substitute input or automatic retry is offered.');
 if(local.gesture)return result('edit','Finish the current edit',local.editHint||'Release the pointer or finish the selection first. Editing alone runs no model.');
 if(tool==='paint'&&local.mode==='original')return result('inspect','Original preview only','Release Hold original to return to the painted preview. This display change runs no models.');
 const matches=current?.status==='completed'&&current.source_sha256===sha&&current.request?.case_id===sourceId;
 if(tool==='reel'){
  if(!local.rowCount)return result('inspect','No recorded inputs yet','Open an image editing tool to prepare an input. This empty Reel runs no models.',action('tool','bench','Open image bench'));
  return result('inspect',local.playing?'Playing saved responses':'Inspect saved responses','Scrub or select recorded inputs; failed outcomes stay in the trail. Playback and inspection run no models.',
   local.rowCount>1?action('control','reel-play',local.playing?'Pause saved playback':'Play saved responses'):matches?action('control','reel-inspect','Inspect actual inputs'):null);
 }
 if(tool==='compare'&&['classes','branches'].includes(local.mode)){
  if(!matches)return result('inspect','No completed output selected','Choose a completed saved input before inspecting outputs. No models run for inspection.');
  return local.mode==='branches'?result('inspect','Inspect actual captures and branches','Choose Whole, Nine details or Final; click a capture. Other balances are what-if calculations only. No models run.',
   local.captures?action('focus','capture-strip','Inspect actual captures'):null):
   result('inspect','Inspect saved class scores','Click a class to follow both saved answers. No models run; further exploration is optional.',action('scene','anatomy','Optional: Inside the answer'));
 }
 if(tool==='compare'&&!local.editing){
  if(matches)return result('complete','Saved comparison ready','These answers belong to the selected recorded inputs. No models run. Further inspection is optional.',action('scene','anatomy','Optional: Inside the answer'));
  return result('edit','Choose or draw a comparison','Select a saved input, or enter drawing mode for a new region. No model runs on selection.',action('control','compare-edit','Draw a comparison region'));
 }
 if(!plans.length)return editRequired();
 const invalidBounds=plans.some(request=>request.bounds!==null&&(!Array.isArray(request.bounds)||request.bounds.length!==4
  ||!request.bounds.every(Number.isSafeInteger)||request.bounds[0]<0||request.bounds[1]<0
  ||request.bounds[2]>source.image.width||request.bounds[3]>source.image.height
  ||request.bounds[2]-request.bounds[0]<32||request.bounds[3]-request.bounds[1]<32));
 if(invalidBounds)return editRequired();
 const command=commandPlanState(plans,rows);
 if(command.blocked)return result('blocked','Recorded attempt needs attention','A declared input failed or is unresolved. Inspect its trail; it is not retried automatically.');
 const exact=matches&&targets.some(request=>request&&key(request)===key(current.request));
 if(command.phase==='completed'&&local.displayed&&exact)return result('complete','Exact input comparison complete','The displayed answers match this source and current input. No models are running; the next comparison is optional.',action('tool','compare','Optional: Compare changes'));
 if(local.runEnabled===false)return result('blocked','Current action is unavailable','Finish the local edit or read the current tool warning. No Run or Load is offered while its existing control is disabled.');
 if(command.cost>0&&(!state.server?.ready?.ready||!canRunInputs(state.server,command.cost)))
  return result('blocked','New inference unavailable','The local runtime or remaining allowance cannot admit this declared plan. Existing results stay preserved; no automatic retry.');
 const runId=tool==='bench'&&local.whole?'bench-whole':info.run;
 return command.cost===0?result('ready','Load this recorded comparison','0 new inputs · no models run. Load the exact retained receipts; older displayed answers are not this draft.',action('control',runId,'Load recorded results')):
  result('ready','Run this exact input',`${command.cost} new paired input${command.cost===1?'':'s'} · A17 + B17 on each · local CPU. Only this explicit Run requests models.`,action('control',runId,'Run A17 + B17'));
}

/** Serial execution only. All admission, custody and recovery stay with the caller. */
export async function runDeclared(requests, io){
 const declared=structuredClone(requests);
 let visited=0;const computed=[],reused=[];
 for(let index=0;index<declared.length;index++){
  if(io.shouldStop())break;
  const request=declared[index],cached=io.find(request);
  let row,submittedId=null;
  if(cached){
   io.progress({phase:'reuse',request,index,total:declared.length});
   row=await io.read(cached.id);
  }else{
   const id=io.newId();submittedId=id;
   io.setPending(id);
   io.progress({phase:'run',request,index,total:declared.length});
   row=await io.submit(id,request);
   // A deduplicated response can name an earlier accepted command.
   if(!row?.id||key(row.request)!==key(request))throw new Error('The receipt does not match the declared input.');
   io.setPending(row.id);
  }
  if(['queued','running','admission_uncertain'].includes(row?.status)){
   io.setPending(row.id);
   row=await io.wait(row);
  }
  if(!row?.id||key(row.request)!==key(request))throw new Error('The receipt does not match the declared input.');
  if(!['completed','failed','custody_failed'].includes(row.status))throw new Error('The accepted input has no verified terminal receipt.');
  // A custody-failed admission remains unresolved, even if no model ran.
  if(row.status!=='custody_failed')io.setPending(null);
  const origin=cached||row.id!==submittedId?'reused':'computed';
  await io.record(row,request,{origin,submittedId,requestId:row.id});
  visited++;
  if(row.status!=='completed')throw new Error('This condition did not complete. The remaining batch was not submitted.');
  (origin==='computed'?computed:reused).push(row.id);
  if(request.kind==='control'&&!io.controlPass(row))throw new Error('The re-encoding control did not match. Content changes were not submitted.');
 }
 return {visited,stopped:io.shouldStop(),computed,reused};
}

/** Display-only provenance. A prior answer never becomes a prediction for a new draft. */
export function executionNotice(c={}){
 const result=(title,detail,tone='idle')=>({title,detail,tone});
 const models='A17 ordinary + B17 view-matched · real trained students · local CPU';
 if(c.pending&&!c.busy)return result('Recover the accepted request','Read the existing request before another Run. No replacement is submitted.','pending');
 if(c.busy){
  if(c.activeStatus==='running')return result('Running A17 + B17',`${models}. Wait for both returned answers; previous scores stay attached to their own input.`,'running');
  if(c.activeStatus==='queued')return result('Accepted · waiting for the models',`${models}. The request is queued, not completed.`,'pending');
  if(c.pending)return result('Checking the accepted request','Its exact request ID is retained. No answer is assumed and no replacement is submitted.','pending');
  if(c.lastRun?.phase==='reuse')return result('Loading stored responses','Reading exact retained receipts · no new model submission for this input.','saved');
  return result('Preparing this comparison','Checking the exact input and existing receipts. Fresh inference has not been confirmed yet.','pending');
 }
 if(c.tool==='reel')return result('Saved response playback','Replays completed trials for this photograph · 0 new model calls.','saved');
 if(c.tool==='compare'&&['classes','branches'].includes(c.viewMode))return result('Inspecting completed model outputs','Class scores and branch calculations use recorded outputs · 0 new model calls. Return to Image to change the input.','saved');
 const last=c.lastRun,matching=last&&last.sourceId===c.sourceId&&last.sourceHash===c.sourceHash&&last.tool===c.tool;
 if(matching&&last.phase==='failed')return result('Last Run did not complete','The accepted attempts remain in the trail. No answer or automatic retry has been substituted.','error');
 if(matching&&last.phase==='stopped')return result('Stopped after the accepted pair','Remaining conditions were not submitted. Completed pairs remain inspectable.','saved');
 if(matching&&last.phase==='completed'){
  const completed=last.entries.filter(r=>r.status==='completed'),fresh=completed.filter(r=>r.origin==='computed').length,reused=completed.filter(r=>r.origin==='reused').length;
  return result(fresh?'Last Run completed':'Loaded completed results',`${fresh} new paired input${fresh===1?'':'s'} · ${reused} reused · 2 students per input. New edits remain drafts until Run.`,fresh?'completed':'saved');
 }
 if(!c.ready)return result('Live models unavailable','Completed trials remain available. Check the local service before a new Run.','error');
 if(c.remaining===0)return result('No new paired tests available','Inspect or load completed inputs. New inference is blocked; the limit is not extended.','saved');
 return result('Ready for real inference',`${models}. Edit the image, then press Run; drawing alone runs no model.`);
}
