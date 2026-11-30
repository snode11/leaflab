import {createProtocol,protocolView,contextExperimentView,restoreProtocol,experimentExport} from './workshop-protocols.mjs';
export {experimentExport} from './workshop-protocols.mjs';
import {mountExperimentLab} from './workshop-experiment-view.mjs';
import {required,rectangle,key,escape as esc} from './workshop-model.mjs';
import {sourceURL,sourceLabel} from './workshop-picker.mjs';
import {rememberDraft,recallDraft} from './workshop-navigation.mjs';
import {commandPlanState,workshopNextAction} from './workshop-execution.mjs';

export function experimentTitle(kind){
 const title={scan:'Region Scanner',zoom:'Zoom Ladder',duel:'Keep / Remove'}[kind];
 if(!title)throw new Error('Unknown image experiment.');return title;
}
export function experimentOpeningMessage(protocol,rows){
 const count=required(protocol.requests,rows);
 if(protocol.kind==='duel'){
  const owners=protocol.requests.map(request=>rows.find(row=>row.source_sha256===protocol.source_sha256&&key(row.request)===key(request)));
  const fresh=owners.filter(row=>!row).length,reused=owners.filter(row=>row?.status==='completed').length,recorded=owners.length-fresh-reused;
  return `3 primary views + 1 original-byte auxiliary · ${fresh} new · ${reused} reused${recorded?` · ${recorded} other recorded attempts`:''}. ${fresh?'Run A17 + B17 through the existing serial path.':'Review these recorded inputs; no automatic retry.'} Drawing and selection run no model.`;
 }
 return count?`${count} new input${count===1?'':'s'} needed. Run A17 + B17 to measure the declared conditions; drawing and selection run no model.`:'No new tests needed. Showing recorded attempts for these exact inputs; no models are running. Select a result to inspect it.';
}
export function experimentOptions(kind,source,bounds){
 experimentTitle(kind);
 if(kind!=='duel')return {};
 const {width:w,height:h}=source?.image||{};
 if(![w,h].every(n=>Number.isSafeInteger(n)&&n>=32))throw new Error('The source must fit a32-pixel window.');
 const b=bounds===null||bounds===undefined?rectangle([.25,.25],[.75,.75],w,h):bounds;
 if(!Array.isArray(b)||b.length!==4||!b.every(Number.isSafeInteger)||b[0]<0||b[1]<0||b[2]>w||b[3]>h||b[2]-b[0]<32||b[3]-b[1]<32)throw new Error('Use a source-bound rectangle at least32 by32 pixels.');
 return {bounds:[...b]};
}
export function measuredDuelRounds(history,source,rows){
 if(!source||!Array.isArray(history))return [];
 return history.flatMap((value,index)=>{
  if(value?.kind!=='duel'||value.case_id!==source.id)return [];
  const protocol=restoreProtocol(value,[source]);
  return protocol?[{index,protocol,view:protocolView(protocol,rows),context:contextExperimentView(protocol,rows)}]:[];
 });
}
export function parseExperimentLink(search,sources){
 const params=new URLSearchParams(search.startsWith('#')?search.slice(1):search);
 if(!params.has('experiment'))return null;
 const keys=['experiment','source','sha256','bounds'];
 if([...params].length!==4||keys.some(key=>params.getAll(key).length!==1)||params.get('experiment')!=='duel')throw new Error('This saved-window link is invalid. No experiment was run.');
 const matches=(sources||[]).filter(s=>s.id===params.get('source'));
 if(matches.length!==1||matches[0].image.sha256!==params.get('sha256'))throw new Error('The exact photograph in this link is unavailable or has changed. No substitute was selected.');
 const value=params.get('bounds');
 if(!/^\d+(,\d+){3}$/.test(value))throw new Error('This link has invalid source bounds. No experiment was run.');
 return createProtocol('duel',matches[0],{bounds:value.split(',').map(Number)});
}

export function retainExperiment(history,protocol){
 const stamp=JSON.stringify(protocol),found=history.findIndex(p=>JSON.stringify(p)===stamp);
 if(found>=0)return {history,index:found};
 if(history.length>=24)throw new Error('This session already holds 24 declared experiments. Export them before starting another session; no history was removed.');
 return {history:[...history,structuredClone(protocol)],index:history.length};
}
export function activeExperimentIndex(history,index,protocol){
 return Number.isInteger(index)&&index>=0&&index<history.length&&protocol&&JSON.stringify(history[index])===JSON.stringify(protocol)?index:null;
}

/** Instruments have no native owner. Only the existing controller may execute. */
export function connectExperiments({state,current,names,remember,say,execute,recover,restoreTrial,choose}){
 const root=document.querySelector('#experiment-lab');
 let message='',error=false,restoring=false,guideCache=null;
 const locked=()=>state.hydrating||state.picking||state.busy||Boolean(state.pending)||restoring;
 const source=()=>state.server?.cases.find(c=>c.id===state.experimentDraft?.case_id);
 const notify=(text,isError=false)=>{message=text;error=isError;say(text,isError);render();};
 function stash(){if(state.experimentDraft)state.experimentDrafts=rememberDraft(state.experimentDrafts,state.experimentDraft,state.selectedStep,state.server.cases);}
 function configure(kind,options={}){
  if(locked()||!state.photo)return;
  try{
   const changedKind=state.experimentDraft?.kind!==kind;
   const configured=kind==='duel'?(options.bounds?options:experimentOptions(kind,current(),state.bounds)):(changedKind?{}:options);
   state.experimentDraft=createProtocol(kind,current(),configured);
   state.selectedStep=state.experimentDraft.steps.find(s=>!s.skipped)?.id||state.experimentDraft.steps[0]?.id;
   message=experimentOpeningMessage(state.experimentDraft,state.server.rows);error=false;
   remember();render();
  }catch(e){notify(e.message,true);}
 }
 function open(kind){
  if(locked()||!state.photo)return;
  try{stash();}catch(e){notify(e.message,true);return;}
  if(!state.experimentDraft||state.experimentDraft.kind!==kind||state.experimentDraft.case_id!==state.caseId){
   const cached=recallDraft(state.experimentDrafts,kind,current());
   if(cached){state.experimentDraft=cached.protocol;state.selectedStep=cached.selectedStep;message='Restored this tool’s source-bound draft. No model ran.';error=false;remember();}
   else configure(kind,experimentOptions(kind,current(),state.bounds));
  }
  if(!state.experimentDraft)return;
  render(true);view.open();
 }
 async function run(){
  if(locked()||!state.photo)return;
  try{
   const protocol=restoreProtocol(state.experimentDraft,state.server.cases);
   if(!protocol||protocol.case_id!==state.caseId||protocol.source_sha256!==state.photo.sha256)throw new Error('This experiment no longer matches the verified source. Open it again from the current photograph.');
   if(!protocol.requests.length)throw new Error('No eligible regions remain. Turn off protection or choose a smaller protected rectangle. No model was run.');
   const retained=retainExperiment(state.experiments,protocol);
   state.experiments=retained.history;state.activeExperiment=retained.index;remember();
   await execute(protocol.kind,protocol);
  }catch(e){notify(e.message,true);}
 }
 async function restore(index){
  if(locked())return;
  const protocol=restoreProtocol(state.experiments[index],state.server.cases);if(!protocol){notify('The declared source is unavailable. No replacement experiment was created.',true);return;}
  restoring=true;render();
  try{await choose(protocol.case_id);if(!state.photo||state.photo.sha256!==protocol.source_sha256)throw new Error('The exact experiment photograph could not be restored.');state.experimentDraft=protocol;state.activeExperiment=index;state.selectedStep=protocol.steps[0]?.id;message='Restored this declared experiment and its actual results. No models were run.';error=false;remember();}
  catch(e){notify(e.message,true);}finally{restoring=false;render(true);}
  if(state.experimentDraft===protocol)view.open();
 }
 async function openLink(search){
  if(locked())return false;
  let protocol;
  try{protocol=parseExperimentLink(search,state.server.cases);}catch(e){notify(e.message,true);return false;}
  if(!protocol)return false;
  restoring=true;render();let opened=false;
  try{
   await choose(protocol.case_id);
   if(!state.photo||state.photo.sha256!==protocol.source_sha256)throw new Error('The exact linked photograph could not be opened. No experiment was run.');
   state.experimentDraft=protocol;state.selectedStep=protocol.steps[0].id;
   const index=state.experiments.findIndex(p=>JSON.stringify(p)===JSON.stringify(protocol));
   state.activeExperiment=index<0?null:index;
   message='Opened this exact window. Completed inputs are shown when available; no model was run.';error=false;opened=true;remember();
  }catch(e){notify(e.message,true);}finally{restoring=false;render(true);}
  if(opened)view.open();return opened;
 }
 function close(){
  try{stash();remember();}catch(e){say(e.message,true);}
  if(state.busy){state.stop=true;say('Closing the instrument. Finishing the accepted pair; all later conditions remain unsubmitted.');}
  view.close();
 }
 const view=mountExperimentLab({root,onConfigure:configure,onRun:run,
  onStop:()=>{state.stop=true;notify('Finishing this accepted pair, then stopping. Completed measurements stay available.');},
  onRecover:recover,onInspect:async id=>{if(locked())return;view.close();await restoreTrial(id);},
  onSelect:id=>{if(state.experimentDraft?.steps.some(s=>s.id===id)){state.selectedStep=id;remember();render();}},onRestore:index=>restore(index),onClose:close});
 function render(force=false){
  if(!state.server)return;
  for(const kind of ['scan','zoom','duel']){const button=document.querySelector('#open-'+kind);button.disabled=locked()||!state.photo;}
  const history=document.querySelector('#experiment-history');
  const selected=activeExperimentIndex(state.experiments,state.activeExperiment,state.experimentDraft);
  history.innerHTML='<option value="">Return to a measured experiment…</option>'+state.experiments.map((p,index)=>{const c=state.server.cases.find(c=>c.id===p.case_id),v=p.kind==='duel'?contextExperimentView(p,[...state.records.values()]):protocolView(p,[...state.records.values()]);return `<option value="${index}">${index+1} · ${experimentTitle(p.kind)} · ${esc(c?sourceLabel(c):p.case_id)} · ${v.completed}/${v.total}${p.kind==='duel'?' primary':''}</option>`;}).join('');
  history.value=selected===null?'':String(selected);history.disabled=locked()||!state.experiments.length;
  if(!root.open&&!force)return;
  const c=source();if(!c||!state.experimentDraft)return;
  const measured=protocolView(state.experimentDraft,[...state.records.values()]),contextView=state.experimentDraft.kind==='duel'?contextExperimentView(state.experimentDraft,[...state.records.values()]):null;
  const selectedStep=measured.steps.find(step=>step.id===state.selectedStep)||measured.steps[0];
  guideCache={stamp:JSON.stringify(state.experimentDraft),plans:state.experimentDraft.requests,
   targets:state.experimentDraft.steps.filter(step=>!step.skipped).map(step=>step.request),
   current:selectedStep?.row_id?state.records.get(selectedStep.row_id):null,
   displayed:contextView?contextView.completed===3&&contextView.request_counts.reused===4:measured.total>0&&measured.completed===measured.total&&Boolean(measured.tracked.A&&measured.tracked.B),
   issue:contextView?[...contextView.views,contextView.auxiliary].some(row=>row.status==='invalid'):measured.steps.some(step=>step.status==='invalid')};
  const sourceReady=!state.hydrating&&!state.picking&&!restoring&&Boolean(state.photo)&&state.photo.sha256===c.image.sha256;
  view.render({protocol:state.experimentDraft,view:measured,
   contextView,
   source:{...c,image:{...c.image,url:sourceURL(c)}},names:names(),busy:state.busy,pending:state.pending,
   run_policy:state.server.run_policy,limit:state.server.limit,
   remaining:state.server.remaining,needed:required(state.experimentDraft.requests,state.server.rows),
   command:commandPlanState(state.experimentDraft.requests,state.server.rows),
   navigationLocked:locked(),
   sourceReady,ready:sourceReady&&Boolean(state.server.ready.ready),
   reduced:state.reduced,selectedStep:state.selectedStep,draftBounds:state.bounds,
   duelRounds:measuredDuelRounds(state.experiments,c,[...state.records.values()]),
   activeExperiment:activeExperimentIndex(state.experiments,state.activeExperiment,state.experimentDraft),message,error});
 }
 document.querySelector('#open-scan').onclick=()=>open('scan');
 document.querySelector('#open-zoom').onclick=()=>open('zoom');
 document.querySelector('#open-duel').onclick=()=>open('duel');
 document.querySelector('#open-freeform').onclick=()=>document.querySelector('#experiment').scrollIntoView({behavior:state.reduced?'instant':'smooth',block:'start'});
 document.querySelector('#experiment-history').onchange=e=>{if(e.target.value!=='')restore(Number(e.target.value));};
 function getNextAction(){
  const protocol=state.experimentDraft,same=Boolean(guideCache&&guideCache.stamp===JSON.stringify(protocol)),draft=view.getDraftContext();
  const run=[...root.querySelectorAll('[data-action="run"]')].find(node=>!node.disabled&&!node.hidden),recovery=root.querySelector('[data-action="recover"]'),editor=root.querySelector('[data-guide-editor]');
  return workshopNextAction(state,source(),protocol?.kind||'scan',{plans:same?guideCache.plans:null,
   targets:same?guideCache.targets:[],current:same?guideCache.current:null,displayed:same&&guideCache.displayed,
   gesture:draft.gesture||draft.rangeActive,selection:[state.selectedStep,draft.bounds,protocol?.options],
   loading:restoring?'loading_saved':null,issue:!same||guideCache?.issue?'receipt':protocol?.kind==='scan'&&(protocol.width<96||protocol.height<96)?'size':null,
   runEnabled:root.open&&Boolean(run),editorEnabled:root.open&&Boolean(editor)&&!editor.disabled&&!editor.hidden&&editor.getAttribute('aria-disabled')!=='true',
   recoverAvailable:root.open&&Boolean(recovery)&&!recovery.hidden&&!recovery.disabled});
 }
 return {render,notify,openLink,open,close,getNextAction,restoreSaved(saved){
  state.experimentDrafts=Array.isArray(saved?.experimentDrafts)?saved.experimentDrafts.slice(0,48):[];
  state.experiments=(Array.isArray(saved?.experiments)?saved.experiments:[]).slice(0,24).map(p=>restoreProtocol(p,state.server.cases)).filter(Boolean);
  state.experimentDraft=restoreProtocol(saved?.experimentDraft,state.server.cases);
  state.activeExperiment=Number.isInteger(saved?.activeExperiment)?saved.activeExperiment:null;
  state.selectedStep=state.experimentDraft?.steps.some(s=>s.id===saved?.selectedStep)?saved.selectedStep:state.experimentDraft?.steps[0]?.id;
 },export(payload){return experimentExport(state,payload);}};
}
