import {libraryItems,searchLibrary,surprisePhoto,checkedSource,sourceURL,referenceText,sourceLabel,mergeSource,loadSourcePhoto,uploadPayload,recordSource,resultContext} from './workshop-picker.mjs';
import {ApiError,pendingAfterError} from './workshop-transport.mjs';
import {runDeclared,executionNotice,commandPlanState,workshopNextAction} from './workshop-execution.mjs';
import {restoreProtocol,protocolView,experimentExport} from './workshop-protocols.mjs';
import {paintPlan,decodeMask,paintKinds} from './workshop-paint-model.mjs';
import {labTools,initializeToolPanels,restoreToolSessions} from './workshop-navigation.mjs';
import {tilePlan} from './workshop-tiles-model.mjs';
import {createLabBridge,labContext} from './demo-lab-bridge.mjs';
import {comparisonWindow} from './workshop-reel-model.mjs';
import {canRunInputs,unlimitedRuns,capacityLabel} from './workshop-capacity.mjs';
import {rectangle,move,plan,required,planAvailability,key,outcome,controlCheck,resultScope,comparisonSpec,candidateClasses,referenceCatalog,keepTrial,reorderTrials,restoreTray,trayFocusId,sessionSnapshot,isIntactTiles,measurementControlFor,escape as esc,clamp} from './workshop-model.mjs';

const $=s=>document.querySelector(s), state={server:null,data:null,caseId:null,bounds:null,photo:null,records:new Map(),selected:null,busy:false,pending:null,stop:false,reduced:false,generation:0,lastPlan:[],lastRun:null,pins:[],catalog:null,dialogGeneration:0,hydrating:true,library:null,libraryPromise:null,picking:false,sourceLoading:false,sourceGeneration:0,experiments:[],activeExperiment:null,selectedStep:null,experimentDraft:null,paintDraft:null,experimentDrafts:[],reelSession:null,tileDraft:null,toolSessions:[]};
let experiments=null,painting=null,reel=null,tiling=null,comparison=null,benchEditing=false;
const activeTool=()=>$('#model-duel')?.open?'compare':$('#tile-lab')?.open?'tiles':$('#paint-lab')?.open?'paint':$('#response-reel')?.open?'reel':$('#experiment-lab')?.open?state.experimentDraft?.kind:'bench';
function stashPageTools(){
 for(const controller of [painting,tiling,reel,comparison]){const saved=controller?.stash?.();if(saved?.ok===false){say(saved.reason,true);remember();return false;}}
 remember();return true;
}
const closePageTools=()=>{if(!stashPageTools())return false;painting?.close();experiments?.close();reel?.close();tiling?.close();comparison?.close();return true;};
const labels={original:'Original bytes',control:'Whole-image PNG control',crop:'Keep this region',keep:'Keep window · grey outside',cover:'Cover this region',blur:'Blur · radius 4px',grayscale:'Black-and-white',paint_keep:'Keep painted pixels',paint_hide:'Hide painted pixels',tiles:'Tile layout'};
const storage='leaflab.workshop.'+location.port;
const pct=v=>(v*100).toFixed(2)+'%';
const say=(message,error=false)=>{$('#status').textContent=message;$('#status').classList.toggle('error',error);};
const current=()=>state.server.cases.find(c=>c.id===state.caseId);
const names=()=>state.data.flowers.classNames;
const control=id=>[...state.records.values()].find(r=>r.request.case_id===id&&r.request.kind==='control'&&r.status==='completed');
const measurementControl=row=>measurementControlFor(row,[...state.records.values()]);
const baselineName=row=>row.request.kind==='tiles'?'Intact grid':'Whole image';
const original=id=>[...state.records.values()].find(r=>r.request.case_id===id&&r.request.kind==='original'&&r.status==='completed');
const sourceOf=row=>recordSource(row,state.server?.cases||[]);
const sourceTitle=row=>{const source=sourceOf(row);return source?sourceLabel(source):`Recorded source ${row.request.case_id}`;};
const originText=source=>source?.origin.kind==='training_reference'?'Training reference':source?.origin.kind==='upload'?'Local upload · label unknown':'Previously reviewed example';
function remember(){const saved=sessionSnapshot(state);if(!saved)return;try{sessionStorage.setItem(storage,JSON.stringify(saved));}catch{}}
async function api(path,options={}){const res=await fetch(path,{credentials:'same-origin',signal:AbortSignal.timeout(12000),...options});const value=await res.json();if(!res.ok)throw new ApiError(res.status,value);return value;}
async function refresh(){const server=await api('/workshop/state');server.cases=server.cases.map(c=>checkedSource(c,names()));state.server=server;$('#capacity').textContent=`${unlimitedRuns(server)?capacityLabel(server):`${server.remaining} / ${server.limit} inputs remaining`} · ${server.ready.ready?'local models available':'runtime unavailable'}`;renderSources();renderLedger();updateActions();}
function getNextAction(){
 const tool=activeTool(),owner=tool==='paint'?painting:tool==='tiles'?tiling:tool==='reel'?reel:tool==='compare'?comparison:['scan','zoom','duel'].includes(tool)?experiments:null;
 if(tool!=='bench')return owner?.getNextAction?.()||workshopNextAction(state,current(),tool,{loading:'preparing'});
 const source=current();let declared=null;
 try{if(source&&Array.isArray(state.bounds))declared=plan('microscope',source.id,state.bounds,source.image.width,source.image.height);}catch{}
 const typed=[0,1,2,3].map(i=>$('#bound-'+i)?.value),unapplied=Array.isArray(state.bounds)&&typed.every(value=>value!==undefined)&&typed.some((value,i)=>value!==String(state.bounds[i]));
 const button=$('#test');
 return workshopNextAction(state,source,'bench',{plans:declared,targets:declared?.slice(2),current:state.records.get(state.selected),displayed:true,
  gesture:benchEditing||unapplied,editHint:unapplied?'Apply the typed bounds in the workbench before Run. Coordinate edits alone run no model.':null,
  selection:[state.bounds,typed,state.selected],runEnabled:Boolean(button)&&!button.disabled&&!button.hidden});
}
function renderExecutionReceipt(){
 const accepted=state.records.get(state.pending)||state.server?.rows.find(r=>r.id===state.pending),notice=executionNotice({ready:state.server?.ready?.ready,remaining:state.server?.remaining,tool:activeTool(),viewMode:comparison?.getMode(),sourceId:state.caseId,sourceHash:state.photo?.sha256,busy:state.busy,pending:state.pending,activeStatus:accepted?.status,lastRun:state.lastRun});
 $('#run-receipt-title').textContent=notice.title;$('#run-receipt-detail').textContent=notice.detail;$('#workshop-execution-receipt').dataset.phase=notice.tone;$('#run-receipt-recover').hidden=!state.pending||state.busy;
 $('#scan').hidden=notice.tone!=='running';$('#scan span').textContent=notice.title;
}
function updateActions(){if(!state.server)return;const source=current(),count=source&&state.bounds?required(plan('microscope',state.caseId,state.bounds,source.image.width,source.image.height),state.server.rows):0;
 const disabled=state.hydrating||state.picking||state.busy||Boolean(state.pending)||!state.photo;
 const needed=tool=>source&&state.bounds?required(plan(tool,state.caseId,state.bounds,source.image.width,source.image.height),state.server.rows):Infinity;
 const needsModels=tool=>needed(tool)>0&&!state.server.ready.ready;
 const commandFor=tool=>commandPlanState(source&&state.bounds?plan(tool,state.caseId,state.bounds,source.image.width,source.image.height):[],state.server.rows),commandLabel=(command,newLabel,loadLabel)=>command.phase==='failed'?'Recorded failure · see trail':command.phase==='pending'?'Recover existing request':command.phase==='completed'?loadLabel:command.phase==='recorded'?'Review recorded attempts':newLabel;
 $('#test').disabled=disabled||needsModels('microscope')||!canRunInputs(state.server,count)||commandFor('microscope').blocked;$('#sweep').disabled=disabled||needsModels('sweep')||!canRunInputs(state.server,needed('sweep'))||commandFor('sweep').blocked;
 for(const tool of ['whole','stress']){const command=commandFor(tool);$('#'+tool).disabled=disabled||!state.library||needsModels(tool)||!canRunInputs(state.server,needed(tool))||command.blocked;$('#'+tool).title=state.library?`${needed(tool)} new paired tests; completed inputs are reused`:'Available after the open-image runtime is ready';$('#'+tool).textContent=commandLabel(command,tool==='whole'?'Run whole photo · A17 + B17 ↗':'Run blur + B&W · A17 + B17 ↗',tool==='whole'?'Load completed whole photo ↗':'Load completed blur + B&W ↗');}
 $('#test').innerHTML=`${commandLabel(commandFor('microscope'),'Run region · A17 + B17','Load completed region')} <span>↗</span>`;
 $('#sweep').textContent=commandLabel(commandFor('sweep'),'Run 3 positions · A17 + B17','Load completed 3 positions');
 const regionNote=state.pending?'Recover the existing request before another Run.':state.busy?'Current plan in progress; no second Run.':!state.photo?'Open the source photograph first.':commandFor('microscope').blocked?'Inspect the recorded attempt; no automatic retry.':count===0?'0 new inputs · saved A17 + B17 responses; no models run.':`${count} new paired ${count===1?'input':'inputs'} · A17 + B17 · local CPU. Missing whole-photo controls are included.`;
 $('#plan-note').textContent=`Drag to draw; arrows move, Shift + arrows resize. ${regionNote}`;
 $('#recover').hidden=!state.pending;$('#stop').hidden=!state.busy;document.body.classList.toggle('busy',state.busy);
 const sourceLocked=state.hydrating||state.picking||state.sourceLoading||state.busy||Boolean(state.pending);
 $('#choices').querySelectorAll('button').forEach(b=>b.disabled=sourceLocked);$('#source-select').disabled=sourceLocked;
 for(const id of ['browse-library','surprise-photo','upload-photo'])$('#'+id).disabled=sourceLocked;
 $('#inspection-body').querySelectorAll('[data-library]').forEach(b=>b.disabled=sourceLocked);
 $('#center').disabled=disabled||!state.server.ready.ready;$('#apply-bounds').disabled=disabled||!state.server.ready.ready;
 $('#ledger').querySelectorAll('button').forEach(b=>b.disabled=sourceLocked);$('#export').disabled=state.hydrating;
 const latest=$('#review-latest');if(latest){latest.hidden=!state.server.rows.some(r=>r.status==='completed');latest.disabled=sourceLocked;}
 renderResultContext();updateInstruments();experiments?.render();painting?.refresh();reel?.refresh();tiling?.refresh();comparison?.refresh();renderExecutionReceipt();
}
async function switchLab(kind,comparisonMode=null){
 if(!labTools.some(([id])=>id===kind)||state.hydrating||state.picking||state.busy||state.pending||!state.photo)return;
 state.picking=true;updateActions();let allowed=false;
 try{
  await refresh();
  for(const meta of state.server.rows){const cached=state.records.get(meta.id);if(['completed','failed','custody_failed'].includes(meta.status)&&(!cached||cached.status!==meta.status))await getRecord(meta.id);}
  const unresolved=state.server.rows.find(r=>['queued','running','admission_uncertain','custody_failed'].includes(r.status));
  if(unresolved){state.pending=unresolved.id;remember();throw new Error('An existing request needs recovery before switching experiments. No model was run.');}
  allowed=true;
 }catch(e){say(e.message,true);for(const selector of ['#paint-lab[open] #paint-status','#response-reel[open] #reel-status']){const note=$(selector);if(note)note.textContent=e.message;}if($('#experiment-lab').open)experiments?.notify(e.message,true);}finally{state.picking=false;updateActions();}
 if(!allowed)return;
 if(!closePageTools())return;
 if(kind==='compare'){comparison?.open();if(comparisonMode)comparison?.setMode(comparisonMode);}else if(kind==='paint')painting?.open();else if(kind==='reel')reel?.open();else if(kind==='tiles')tiling?.open();else if(kind==='bench')$('#experiment').scrollIntoView({block:'start',behavior:state.reduced?'instant':'smooth'});else experiments?.open(kind);
 renderExecutionReceipt();window.LEAFLAB_NATIVE_NAV?.refresh();
}
async function runComparison(bounds,identity){
 if(state.hydrating||state.picking||state.sourceLoading||state.busy||state.pending)throw new Error('Finish or recover the existing request first.');
 const source=current();if(!source||!state.photo||identity?.id!==source.id||identity.sha256!==source.image.sha256||state.photo.sha256!==source.image.sha256)throw new Error('The comparison source identity changed. No model was run.');
 const proposed=comparisonWindow(source,bounds,state.server);if(!proposed.allowed)throw new Error(proposed.reason);
 state.bounds=[...bounds];renderBounds();
 if(proposed.cost)await execute('microscope');
 const outcomes=proposed.requests.slice(-2).map(request=>[...state.records.values()].find(r=>key(r.request)===key(request)&&r.source_sha256===source.image.sha256));
 const last=outcomes[1]||outcomes[0],complete=outcomes.every(r=>r?.status==='completed');
 if(state.pending)return {rowId:null,error:true,message:'Recover the existing accepted request. No replacement input was submitted.'};
 if(last)show(last);
 return {rowId:last?.id||null,error:!complete,message:complete?'Both declared inputs are measured. Select either result; no extra model call.':last?.error||'The declared comparison did not complete. All accepted attempts remain in the trail.'};
}
function renderSources(){
 if(!state.server)return;
 $('#choices').innerHTML=state.server.cases.filter(c=>c.origin.kind==='reviewed').map(c=>`<button data-case="${esc(c.id)}" aria-pressed="${state.caseId===c.id}"><img src="${esc(sourceURL(c))}" alt=""><span><strong>${esc(c.title)}</strong><small>${esc(originText(c))}</small></span></button>`).join('');
 $('#source-select').innerHTML=state.server.cases.map(c=>`<option value="${esc(c.id)}">${esc(sourceLabel(c))} · ${esc(originText(c))}</option>`).join('');
 if(state.caseId)$('#source-select').value=state.caseId;
 for(const img of $('#choices').querySelectorAll('img'))img.onerror=()=>{img.hidden=true;};
}
function renderResultContext(){
 const row=state.records.get(state.selected),context=resultContext(row,state.caseId,state.bounds),node=$('#result-context');
 if(state.busy){context.kind='running';context.text='Comparison in progress. Scores below remain the named recorded input, not a prediction for the next input.';}
 node.dataset.scope=context.kind;node.textContent=(row?sourceTitle(row)+' · ':'')+context.text;
 if(row?.status==='completed')$('#result-kind').textContent=resultScope(row,state.caseId,state.bounds);
}
function renderBounds(){const [x,y,x2,y2]=state.bounds,c=current(),r=$('#draft');Object.assign(r.style,{left:x/c.image.width*100+'%',top:y/c.image.height*100+'%',width:(x2-x)/c.image.width*100+'%',height:(y2-y)/c.image.height*100+'%'});$('#geometry').textContent=`[${state.bounds.join(', ')}] · ${x2-x} × ${y2-y} pixels`;
 ['Left','Top','Right','Bottom'].forEach((name,i)=>{const input=$('#bound-'+i);if(input)input.value=state.bounds[i];});r.setAttribute('aria-label',`Draft region ${state.bounds.join(', ')}. Arrow keys move; Shift plus arrows resize.`);renderResultContext();remember();updateActions();}
async function choose(id,bounds=null){
 const source=state.server.cases.find(c=>c.id===id);if(!source){say('This recorded source is unavailable. No substitute has been selected.',true);return;}
 const previousTool=activeTool(),previousComparisonMode=comparison?.getMode();if(!closePageTools()){renderSources();return;}
 const generation=++state.generation;state.sourceGeneration++;state.sourceLoading=true;state.caseId=id;state.photo?.dispose();state.photo=null;$('#photo').removeAttribute('src');$('#draft').hidden=true;$('#photo-stage').style.opacity='.4';$('#reference').textContent='Loading '+source.title+'…';$('#source-credit').textContent='';renderSources();renderResultContext();updateActions();
 let loaded;
 try{
  loaded=await loadSourcePhoto(source,names());if(generation!==state.generation){loaded.dispose();return;}
  $('#photo').src=loaded.url;await $('#photo').decode();if(generation!==state.generation){loaded.dispose();return;}
  state.photo=loaded;$('#photo').alt=source.title;$('#photo-wrap').style.setProperty('--source-ratio',String(source.image.width/source.image.height));$('#photo-stage').style.opacity='1';$('#reference').textContent=referenceText(source);$('#draft').hidden=false;
  $('#source-credit').textContent=[`Source ${source.id}`,originText(source),source.origin.scope,typeof source.origin.credit==='string'?source.origin.credit:null].filter(Boolean).join(' · ');
  const {width:w,height:h}=source.image,valid=Array.isArray(bounds)&&bounds.length===4&&bounds.every(Number.isInteger)&&bounds[0]>=0&&bounds[1]>=0&&bounds[2]<=w&&bounds[3]<=h&&bounds[2]-bounds[0]>=32&&bounds[3]-bounds[1]>=32;
  state.bounds=valid?[...bounds]:rectangle([.25,.25],[.75,.75],w,h);renderBounds();
  say('Source bytes and dimensions verified. Choose Analyse whole or a challenge; source selection alone runs no model.');
 }catch(error){loaded?.dispose();if(generation!==state.generation)return;$('#photo').removeAttribute('src');$('#reference').textContent='Source unavailable · '+source.title;say(error.message+' No input has been tested.',true);updateActions();}finally{if(generation===state.generation){state.sourceLoading=false;updateActions();if(previousTool!=='bench'&&!state.picking&&!state.busy&&!state.pending&&state.photo)await switchLab(previousTool,previousComparisonMode);}}
}
async function loadLibrary(){
 if(state.library)return state.library;
 if(!state.libraryPromise)state.libraryPromise=(async()=>{
  try{state.library=libraryItems(await api('/workshop/library'),names());$('#source-capability').textContent=`${state.library.length} training photographs available. Search or choose uniformly; no model runs on selection.`;return state.library;}
  catch(error){$('#source-capability').textContent='Photo tools unavailable here. Reviewed examples still work; retry after local maintenance. No model ran.';throw error;}
  finally{state.libraryPromise=null;updateActions();}
 })();
 return state.libraryPromise;
}
async function registerSource(payload){
 if(state.hydrating||state.busy||state.pending||state.picking)return;
 if(!stashPageTools())return;
 const previousTool=activeTool(),previousComparisonMode=comparison?.getMode();let reopen=false;
 const generation=++state.sourceGeneration;state.picking=true;updateActions();
 try{
  const source=checkedSource(await api('/workshop/sources',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}),names());
  if(generation!==state.sourceGeneration)return;
  state.server.cases=mergeSource(state.server.cases,source);
  if($('#inspection').open)$('#inspection').close();await choose(source.id);reopen=state.caseId===source.id&&state.photo?.sha256===source.image.sha256;
 }catch(error){const message='Photo registration unavailable: '+error.message+' No model was run; the retained result has not changed.';say(message,true);$('#source-capability').textContent=message;if($('#inspection').classList.contains('picker-modal')&&$('#library-count'))$('#library-count').textContent=message;}
 finally{state.picking=false;updateActions();if(reopen&&previousTool!=='bench'&&!state.busy&&!state.pending)await switchLab(previousTool,previousComparisonMode);}
}
async function browseLibrary(){
 if(state.hydrating||state.busy||state.pending||state.picking)return;
 const generation=beginDialog('204 photographs. Your choice.',false);$('#inspection').classList.add('picker-modal');$('#inspection-body').innerHTML='<p role="status">Loading the training-photo library. No model runs on selection.</p>';
 try{
  const items=await loadLibrary();if(generation!==state.dialogGeneration||!$('#inspection').open)return;
  $('#inspection-body').innerHTML='<p class="instrument-intro">Existing Oxford Flowers training references—not unseen test images. Choose an image, then explicitly test it. No model-result ranking.</p><label class="library-search">Search flower name or reference ID<input id="library-search" type="search" autocomplete="off" placeholder="Try passion flower"></label><p id="library-count" role="status"></p><div id="library-grid"></div>';
  const render=()=>{
   const matches=searchLibrary(items,$('#library-search').value);$('#library-count').textContent=`${matches.length} of ${items.length} photographs · two per class`;
   $('#library-grid').innerHTML=matches.length?matches.map(item=>`<button class="library-photo" data-library="${esc(item.id)}"><img src="${esc(item.image_url)}" alt="Training reference: ${esc(item.display_name)}" loading="lazy"><strong>${esc(item.display_name)}</strong><span>Training reference · ${esc(item.id)}</span><small>${esc(item.credit||'Original photographer')}</small></button>`).join(''):'<p>No names match. Clear the search to see all 204; no results have been excluded by score.</p>';
   for(const img of $('#library-grid').querySelectorAll('img'))img.onerror=()=>{if(!img.isConnected)return;const note=document.createElement('span');note.className='thumbnail-unavailable';note.textContent='Thumbnail unavailable · no replacement';img.replaceWith(note);};
   updateActions();
  };
  $('#library-search').oninput=render;$('#library-grid').onclick=e=>{const button=e.target.closest('[data-library]');if(button)registerSource({library_id:button.dataset.library});};render();$('#library-search').focus();
 }catch(error){if(generation===state.dialogGeneration&&$('#inspection').open)$('#inspection-body').innerHTML='<p role="alert">The photo library is unavailable in this runtime. Close and retry after local maintenance. No model was run.</p>';}
}
function animateResult(){if(state.reduced||matchMedia('(prefers-reduced-motion:reduce)').matches)return;$('#result').animate([{opacity:.3,transform:'translateY(18px)'},{opacity:1,transform:'translateY(0)'}],{duration:300,easing:'cubic-bezier(.22,.7,.15,1)'});}
function show(row){state.selected=row.id;remember();renderResultContext();$('#result-kind').textContent=row.status==='completed'?resultScope(row,state.caseId,state.bounds):'No completed response';$('#result').className='';const ctrl=measurementControl(row),check=controlCheck(original(row.request.case_id),control(row.request.case_id));
 const info=outcome(row,ctrl);$('#control-check').textContent=check.label+(row.request.kind==='tiles'?' · tile changes use the separate intact-grid control.':'');
 if(row.status!=='completed'){$('#result').innerHTML=`<div class="result-empty"><h2>${esc({failed:'This test failed.',custody_failed:'Result custody needs recovery.',queued:'Request accepted · queued.',running:'Models are processing this input.',admission_uncertain:'This request needs recovery.'}[row.status]||'No completed response.')}</h2><p>${esc(row.error||'Its input stays visible in the experiment trail. No prediction has been substituted.')}</p></div>`;$('#inputs').disabled=true;$('#scores').disabled=true;renderLedger();updateInstruments();return;}
 const tiled=row.request.kind==='tiles',isControl=['control','original'].includes(row.request.kind)||isIntactTiles(row);
 $('#result').innerHTML=`<div class="completed-top"><img src="/workshop/inputs/${row.id}" alt="Actual submitted ${esc(labels[row.request.kind])}"><div><p>${esc(labels[row.request.kind])} · ${esc(sourceTitle(row))}</p><h2>${isControl?(tiled?'The intact-grid anchor':'The whole-image anchor'):esc(info.label)}</h2><p>${esc(referenceText(sourceOf(row)))}</p><p>${tiled?'Compared with the same model’s intact-grid control. Rearranged-image truth is unknown.':isControl?'Original and PNG control are checked separately.':'Compared with the same model’s whole-image PNG control.'}</p></div></div><div class="answer-pair">${['A','B'].map(arm=>{const p=row.result.models[arm].prediction,base=ctrl?.result.models[arm].prediction,changed=base&&base.class_id!==p.class_id;return `<article class="answer ${arm.toLowerCase()}"><small>${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'} TEACHING</small><h3>${esc(names()[p.class_id])}</h3><span class="number">${pct(p.probabilities[p.class_id])}</span><span class="score-label">uncalibrated top-class score</span><span class="changed">${isControl?'Pinned '+baselineName(row).toLowerCase():base?changed?'↗ Label changed':'— Label held':'Control not yet available'}</span>${base?`<div class="control-line"><strong>${baselineName(row)}: ${esc(names()[base.class_id])}</strong><span>That class: ${pct(base.probabilities[base.class_id])} → ${pct(p.probabilities[base.class_id])}</span><div class="mini-rail"><b style="width:${p.probabilities[base.class_id]*100}%"></b><i style="left:${base.probabilities[base.class_id]*100}%"></i></div></div>`:''}</article>`;}).join('')}</div>`;
 $('#inputs').disabled=false;$('#scores').disabled=false;renderLedger();updateInstruments();animateResult();}
function renderLedger(){if(!state.server)return;const rows=state.server.rows;$('#ledger').innerHTML=rows.length?rows.map(meta=>{const row=state.records.get(meta.id)||meta,ctrl=measurementControl(row),result=row.result;return `<button class="trial" data-trial="${row.id}" aria-pressed="${state.selected===row.id}"><img src="/workshop/inputs/${row.id}" alt="Submitted ${esc(labels[row.request.kind])}"><strong>${esc(labels[row.request.kind])}</strong><small>${esc(sourceTitle(row))} · ${row.request.bounds?'['+row.request.bounds.join(', ')+']':'full frame'}</small><small>Source ${esc(row.request.case_id)}</small><span class="labels">${result?`A · ${esc(names()[result.models.A.prediction.class_id])}<br>B · ${esc(names()[result.models.B.prediction.class_id])}`:esc(row.status)}</span><small>${result&&!['control','original'].includes(row.request.kind)?esc(outcome(row,ctrl).label):esc(row.status)}</small></button>`;}).join(''):'<p class="empty-trail">Whole-image controls and every declared challenge will appear here.</p>';}
async function getRecord(id){const row=await api('/workshop/jobs/'+id);state.records.set(row.id,row);comparison?.refresh();renderExecutionReceipt();return row;}
async function poll(id){for(let n=0;n<140;n++){const row=await getRecord(id);if(!['queued','running','admission_uncertain'].includes(row.status))return row;await new Promise(r=>setTimeout(r,900));}throw new Error('Still awaiting this exact request. Use Recover; do not submit it again.');}
async function execute(tool,protocol=null,declared=null){if(state.hydrating||state.picking||state.busy||state.pending||!state.photo)return;const c=current();if(state.photo.sha256!==c.image.sha256)return;
 if(['whole','stress'].includes(tool)&&!state.library){say('The open-image runtime is not ready. No model request was started.',true);return;}
 const notify=(message,error=false)=>tool==='tiles'&&tiling?tiling.notify(message,error):protocol&&experiments?experiments.notify(message,error):say(message,error);
 state.lastRun={sourceId:state.caseId,sourceHash:state.photo.sha256,tool:activeTool(),phase:'preparing',entries:[]};
 state.busy=true;state.stop=false;updateActions();
 try{
 await refresh();
 const unresolved=state.server.rows.find(r=>['queued','running','admission_uncertain','custody_failed'].includes(r.status));
 if(unresolved){state.pending=unresolved.id;remember();throw new Error('An existing command needs recovery. No new condition was submitted.');}
 const verified=protocol?restoreProtocol(protocol,state.server.cases):null;
 if(protocol&&(!verified||verified.case_id!==state.caseId||verified.source_sha256!==state.photo.sha256))throw new Error('This plan no longer matches the verified source. No input was submitted.');
 let p;
 if(tool==='paint'){
  const request=declared?.at(-1);p=paintPlan(c,decodeMask(request?.mask),request?.kind);
  if(JSON.stringify(p)!==JSON.stringify(declared))throw new Error('This painted input no longer matches the verified photograph. No input was submitted.');
 }else if(tool==='tiles'){
  p=tilePlan(c,declared?.at(-1)?.order);
  if(JSON.stringify(p)!==JSON.stringify(declared))throw new Error('This tile layout no longer matches the verified photograph. No input was submitted.');
 }else p=verified?verified.requests:plan(tool,state.caseId,state.bounds,c.image.width,c.image.height);
 if(!p.length)throw new Error('No eligible conditions remain. No model was run.');
 const available=planAvailability(p,state.server);if(!available.allowed)throw new Error(available.reason);
 state.lastPlan=p;remember();$('#trail-note').textContent=protocol?`${{scan:'Region Scanner',zoom:'Zoom Ladder',duel:'Keep / Remove'}[tool]} · ${p.length} declared conditions including original/control; every outcome retained.`:tool==='sweep'?`Declared sweep: ${p.filter(r=>r.kind==='crop').map(r=>'['+r.bounds.join(', ')+']').join(' · ')}`:p.map(r=>labels[r.kind]).join(' → ');
 const receipt=await runDeclared(p,{
  find:request=>state.server.rows.find(r=>key(r.request)===key(request)),read:getRecord,
  newId:()=>crypto.randomUUID().replaceAll('-',''),
  setPending:id=>{state.pending=id;remember();updateActions();},
  submit:async(id,request)=>{const row=await api('/workshop/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({command_id:id,...request})});state.records.set(row.id,row);renderExecutionReceipt();return row;},
  wait:row=>poll(row.id),shouldStop:()=>state.stop,
  controlPass:row=>controlCheck(original(row.request.case_id),row).pass,
  progress:({phase,request,index,total})=>{
   state.lastRun.phase=phase==='reuse'?'reuse':'submitting';
   const step=protocol?.steps.find(s=>s.request&&key(s.request)===key(request));if(step)state.selectedStep=step.id;
   notify(phase==='reuse'?`Reusing ${labels[request.kind]} — no extra model call.`:`${index+1} / ${total} · ${labels[request.kind]}. Submitting to A17 + B17; awaiting acceptance…`);renderExecutionReceipt();
  },
  record:async(row,request,metadata)=>{state.lastRun.entries.push({id:row.id,status:row.status,origin:metadata.origin});state.records.set(row.id,row);remember();await refresh();show(row);experiments?.render();painting?.refresh();tiling?.refresh();}
 });
 state.lastRun.phase=receipt.stopped?'stopped':'completed';
 const completed=p.filter(r=>r.kind==='crop').map(r=>state.server.rows.find(m=>key(m.request)===key(r))).filter(Boolean).map(r=>state.records.get(r.id)).filter(r=>r?.status==='completed');
 const changed=completed.filter(r=>outcome(r,control(r.request.case_id)).changed.length);
 const view=protocol?protocolView(protocol,[...state.records.values()]):null;
 notify(state.stop?'Stopped after the accepted pair. No remaining conditions were submitted.':view?`${view.completed} / ${view.total} conditions measured. ${tool==='duel'?'Compare the opposite inputs, or tighten the window for a new draft.':'Select measured inputs; replay runs no models.'}`:tool==='sweep'?`${completed.length} declared crops completed; ${changed.length} changed at least one top label. Every result remains visible.`:'Comparison complete. Select any trial, or move the region and test a new input.');
 }catch(e){state.lastRun.phase='failed';const pending=state.pending;state.pending=pendingAfterError(pending,e);remember();notify(e.message+(state.pending?' The existing request ID is retained; Recover only reads its state.':pending?' No model job was accepted. Change the input, then explicitly test again.':''),true);}finally{state.busy=false;updateActions();}}
async function recover(){if(!state.pending||state.busy)return;state.busy=true;updateActions();try{const row=await poll(state.pending);if(row.status!=='custody_failed')state.pending=null;remember();await refresh();show(row);const message='Recovered the existing request. No new inference was submitted.';say(message);experiments?.notify(message);}catch(e){say(e.message,true);experiments?.notify(e.message,true);}finally{state.busy=false;updateActions();}}
function inspect(kind){const row=state.records.get(state.selected);if(!row?.result||state.busy||state.pending)return;beginDialog(kind==='inputs'?'The actual ten inputs':'All 102 class scores',false);const ctrl=measurementControl(row),models=row.result.models;
 $('#inspection-body').innerHTML=kind==='inputs'?`<p>Both models received these identical captured inputs. One overview and nine overlapping details; selecting an image does not imply an individual-tile score or attention map.</p><div class="capture-grid">${models.A.views.map(v=>`<figure><img src="data:${v.mime};base64,${v.data_base64}" alt="Actual ${v.kind} input ${v.index}"><figcaption>${v.index?'Detail '+v.index:'Overview'} · 224 × 224<br>[${v.bounds.join(', ')}]</figcaption></figure>`).join('')}</div><div class="receipt">Request ${row.id}<br>Source SHA256 ${row.source_sha256}<br>Submitted SHA256 ${row.input_sha256}<br>Oriented RGB SHA256 ${row.rgb_sha256}<br>A checkpoint ${models.A.model.checkpoint_sha256}<br>B checkpoint ${models.B.model.checkpoint_sha256}<br>${row.result.execution.student_forward_calls} student forwards / ${row.result.execution.teacher_forward_calls} teacher forwards / CPU float32, 2 threads</div>`:`<p>Actual uncalibrated scores, on a shared0–100% scale. Control means ${row.request.kind==='tiles'?'the separate intact-grid layout':'the whole-image PNG'}.  No verified crop label is assigned.</p><table class="scores-table"><thead><tr><th>Class</th><th>A control</th><th>A input</th><th>B control</th><th>B input</th></tr></thead><tbody>${names().map((name,i)=>`<tr><td>${esc(name)}</td>${['A','B'].map(a=>`<td>${ctrl?pct(ctrl.result.models[a].prediction.probabilities[i]):'—'}</td><td>${pct(models[a].prediction.probabilities[i])}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
 }

function updateInstruments(){
 const row=state.records.get(state.selected),disabled=state.hydrating||state.picking||state.busy||Boolean(state.pending)||row?.status!=='completed';
 let aligned=false;if(!disabled)try{comparisonSpec(row,measurementControl(row));aligned=true;}catch{}
 $('#difference').disabled=disabled||!aligned;$('#lookalikes').disabled=disabled;$('#keep-trial').disabled=disabled;
 $('#inputs').disabled=disabled;$('#scores').disabled=disabled;
 $('#keep-trial').setAttribute('aria-pressed',String(state.pins.includes(state.selected)));
 $('#keep-trial strong').textContent=state.pins.includes(state.selected)?'Kept in your tray':'Keep this trial';
 $('#compare-tray').disabled=state.hydrating||state.picking||state.busy||Boolean(state.pending)||state.pins.length<2;
 $('#challenge-tray').querySelectorAll('button').forEach(b=>b.disabled=state.hydrating||state.picking||state.busy||Boolean(state.pending)||b.dataset.edge==='true');
}
function beginDialog(title,instrument=true){
 state.dialogGeneration++;$('#inspection-title').textContent=title;$('#inspection').classList.remove('picker-modal');$('#inspection').classList.toggle('instrument-modal',instrument);
 $('#inspection-body').innerHTML='<p role="status">Opening this completed trial…</p>';
 if(!$('#inspection').open)$('#inspection').showModal();
 $('#inspection').scrollTop=0;return state.dialogGeneration;
}
function instrumentError(error){$('#inspection-body').innerHTML=`<div class="instrument-error" role="alert"><strong>This view is unavailable.</strong>${esc(error.message)} The completed result has not changed.</div>`;}
function armReadout(row,arm){
 const p=row.result.models[arm].prediction,base=measurementControl(row)?.result.models[arm].prediction;
 return `<section class="lens-arm ${arm.toLowerCase()}"><p class="arm">${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'} TEACHING</p><h3>${esc(names()[p.class_id])}</h3><span class="score">${pct(p.probabilities[p.class_id])}</span><p class="small">uncalibrated top-class score</p>${base?`<div class="from"><strong>${baselineName(row)}: ${esc(names()[base.class_id])}</strong>${base.class_id===p.class_id?'Label held':'Label changed'} · that class ${pct(base.probabilities[base.class_id])} → ${pct(p.probabilities[base.class_id])}</div>`:''}</section>`;
}
function compactArmReadout(row,arm){
 const p=row.result.models[arm].prediction,base=measurementControl(row)?.result.models[arm].prediction;
 return `<section class="compact-arm ${arm.toLowerCase()}"><p class="arm">${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'}</p><div><h4>${esc(names()[p.class_id])}</h4><strong>${pct(p.probabilities[p.class_id])}</strong></div><p class="origin">${base?`${base.class_id===p.class_id?'Held':'Changed from'}: ${esc(names()[base.class_id])} (${pct(base.probabilities[base.class_id])} ${baselineName(row).toLowerCase()})`:'Whole-image control unavailable'}</p></section>`;
}
async function differenceLens(){
 if(state.busy||state.pending)return;const row=state.records.get(state.selected);if(!row)return;
 const generation=beginDialog('What did you change in the pixels?');
 try{
  const ctrl=measurementControl(row),spec=comparisonSpec(row,ctrl),[w,h]=spec.dimensions,b=spec.bounds;
  const change=row.request.kind==='tiles'?'Exact source tiles were rearranged without resizing. Compare with the intact-grid control, not the full photograph.':row.request.kind==='paint_keep'?'Only the manual painted selection remains. All other source pixels are grey128.':row.request.kind==='paint_hide'?'Only the manual painted selection is grey128. All other source pixels remain.':row.request.kind==='keep'?'Everything outside the recorded rectangle was replaced with grey. Source pixels inside remain unchanged.':row.request.kind==='cover'?'Only the recorded rectangle was covered.':row.request.kind==='blur'?'The full image received Gaussian blur, radius 4 pixels.':'The full image was converted to grayscale and stored as RGB.';
  const image=spec.mode==='wipe'?`<div class="lens-tags"><span>${baselineName(row).toUpperCase()} CONTROL</span><span>ACTUAL ${esc(labels[row.request.kind]).toUpperCase()}</span></div><div class="lens-frame" id="wipe-frame" style="--canvas-ratio:${w/h}"><img src="/workshop/inputs/${ctrl.id}" alt="Actual ${baselineName(row).toLowerCase()} control"><img class="changed-pixels" src="/workshop/inputs/${row.id}" alt="Actual ${esc(labels[row.request.kind])} input"><span class="wipe-seam"></span></div><label class="range-control">Reveal control<input id="wipe" type="range" min="0" max="100" value="50" aria-label="Whole-image reveal"><output id="wipe-value">50%</output></label><p class="instrument-caption">Drag the divider or use the slider. Both images share the same ${w} × ${h} canvas. ${change}</p>`:
   `<div class="crop-lens-pair"><figure><figcaption>01 / Whole image + recorded bounds</figcaption><div class="lens-frame"><img src="/workshop/inputs/${ctrl.id}" alt="Whole image with the recorded crop outlined"><span class="crop-marker" style="left:${b[0]/w*100}%;top:${b[1]/h*100}%;width:${(b[2]-b[0])/w*100}%;height:${(b[3]-b[1])/h*100}%"></span></div></figure><figure><figcaption>02 / The actual submitted crop</figcaption><div class="crop-zoom" id="crop-zoom" tabindex="0" aria-label="Crop magnifier. Arrow keys move the magnified position."><img src="/workshop/inputs/${row.id}" alt="Exact submitted crop"></div></figure></div><label class="range-control">Magnify<input id="magnify" type="range" min="1" max="3" step="0.1" value="1" aria-label="Crop magnification"><output id="zoom-value">1.0×</output></label><p class="instrument-caption">Move over the crop to inspect it; arrow keys also move the magnified position. Display magnification only—not a new model input or new detail.</p>`;
  $('#inspection-body').innerHTML=`<p class="instrument-intro">${esc(labels[row.request.kind])} · ${esc(sourceTitle(row))} · ${b?'recorded bounds ['+b.join(', ')+']':'full frame; no region bounds'}</p><div class="lens-layout"><div>${image}</div><div class="lens-readout">${['A','B'].map(a=>armReadout(row,a)).join('')}<p class="lens-note">The image moves; the completed scores stay fixed. This shows input sensitivity, not what caused the prediction.</p></div></div>`;
  if(spec.mode==='wipe'){
   const frame=$('#wipe-frame'),slider=$('#wipe'),update=()=>{frame.style.setProperty('--wipe',slider.value+'%');$('#wipe-value').value=slider.value+'%';};
   slider.oninput=update;let dragging=false;
   const move=e=>{const r=frame.getBoundingClientRect();slider.value=clamp((e.clientX-r.left)/r.width*100,0,100);update();};
   frame.onpointerdown=e=>{if(e.button!==0)return;dragging=true;frame.setPointerCapture(e.pointerId);move(e);};frame.onpointermove=e=>{if(dragging)move(e);};frame.onpointerup=frame.onpointercancel=()=>{dragging=false;};
  }else{
   const zoom=$('#crop-zoom'),slider=$('#magnify');let origin=[50,50];
   const apply=()=>zoom.style.setProperty('--origin',origin.map(v=>v+'%').join(' '));
   slider.oninput=()=>{zoom.style.setProperty('--zoom',slider.value);$('#zoom-value').value=Number(slider.value).toFixed(1)+'×';};
   zoom.onpointermove=e=>{const r=zoom.getBoundingClientRect();origin=[clamp((e.clientX-r.left)/r.width*100,0,100),clamp((e.clientY-r.top)/r.height*100,0,100)];apply();};
   zoom.onkeydown=e=>{if(!e.key.startsWith('Arrow'))return;e.preventDefault();origin=[clamp(origin[0]+(e.key==='ArrowRight'?10:e.key==='ArrowLeft'?-10:0),0,100),clamp(origin[1]+(e.key==='ArrowDown'?10:e.key==='ArrowUp'?-10:0),0,100)];apply();};
  }
  await Promise.all([...$('#inspection-body').querySelectorAll('img')].map(img=>img.decode()));
 }catch(error){if(generation===state.dialogGeneration&&$('#inspection').open)instrumentError(error);}
}
async function lookAlikes(){
 if(state.busy||state.pending)return;const row=state.records.get(state.selected);if(!row?.result)return;
 const generation=beginDialog('What do those flower names look like?');
 try{
  const source=sourceOf(row),sourceClass=source?.reference?.class_id??null;
  const candidates=candidateClasses(row,sourceClass);
  if(!state.catalog)state.catalog=referenceCatalog(await api('/api/demo/field-guide/catalog'),names());
  if(generation!==state.dialogGeneration||!$('#inspection').open)return;
  $('#inspection-body').innerHTML=`<p class="instrument-intro">Your submitted image beside real training photographs. Choose a class to see its actual score from each model.</p><div class="class-controls">${candidates.map(id=>`<button data-class="${id}" aria-pressed="false">${esc(names()[id])}${id===sourceClass?' · whole-photo reference':''}</button>`).join('')}<label>Or any of the 102 classes<select id="reference-class">${names().map((name,id)=>`<option value="${id}">${esc(name)}</option>`).join('')}</select></label></div><div class="reference-table"><figure class="reference-query"><img src="/workshop/inputs/${row.id}" alt="Exact submitted input for this completed trial"><figcaption><strong>Your actual input</strong><br>${esc(sourceTitle(row))} · ${esc(labels[row.request.kind])}<br>${row.dimensions.join(' × ')} pixels</figcaption><p class="instrument-caption">${esc(referenceText(source))}</p></figure><div id="class-detail"></div></div><p class="instrument-caption">Two catalogue training examples per class—not nearest neighbours, retrieved matches, or an explanation of the model. Uncalibrated scores use a common 0–100% scale. References are for private educational use; original photograph rights remain with their owners.</p>`;
  let selection=0;
  async function selectClass(id){
   if(generation!==state.dialogGeneration||!$('#inspection').open)return;const token=++selection,refs=state.catalog.get(id);if(!refs)return;
   $('#reference-class').value=id;$('#inspection-body').querySelectorAll('[data-class]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.class)===id)));
   $('#class-detail').innerHTML=`<div class="reference-heading"><h3>${esc(names()[id])}</h3><p>${id===sourceClass?'Whole-photo reference. Not verified crop truth.':sourceClass===null?'A model class, not a verified label for your photograph.':'Another class in the same 102-class model.'}</p></div><div class="reference-photos">${refs.map(ref=>`<figure><img src="${esc(ref.image_url)}" alt="Training reference: ${esc(ref.display_name)}" data-reference="${esc(ref.id)}"><figcaption>${esc(ref.credit||'Oxford Flowers 102 · training photograph')}<br>Catalogue example; may be the selected library source</figcaption></figure>`).join('')}</div><div class="class-scores">${['A','B'].map(a=>{const score=row.result.models[a].prediction.probabilities[id];return `<div class="class-score ${a.toLowerCase()}"><small>${a} / ${a==='A'?'ORDINARY':'VIEW-MATCHED'}</small><strong>${pct(score)}</strong><span class="small">${esc(names()[id])} score</span><div class="score-rule"><i style="width:${score*100}%"></i></div></div>`;}).join('')}</div>`;
   for(const img of $('#class-detail').querySelectorAll('img'))img.decode().catch(()=>{if(token!==selection||generation!==state.dialogGeneration||!img.isConnected)return;const missing=document.createElement('div');missing.className='missing-photo';missing.setAttribute('role','status');missing.textContent='This reference image is unavailable. No replacement has been invented.';img.replaceWith(missing);});
  }
  $('#reference-class').onchange=e=>selectClass(Number(e.target.value));$('#inspection-body').querySelectorAll('[data-class]').forEach(b=>b.onclick=()=>selectClass(Number(b.dataset.class)));
  await selectClass(candidates[0]);
  try{await $('#inspection-body .reference-query img').decode();}catch(error){if(generation===state.dialogGeneration&&$('#inspection').open)throw new Error('The actual submitted input could not be loaded.');}
 }catch(error){if(generation===state.dialogGeneration&&$('#inspection').open)instrumentError(error);}
}
function renderTray(message=''){
 const rows=[...state.records.values()];state.pins=restoreTray(state.pins,rows);remember();
 $('#tray-status').textContent=message||`${state.pins.length} / 4 kept · drag to arrange, or use the arrow buttons. The full trail below is never filtered.`;
 $('#challenge-tray').innerHTML=state.pins.map((id,index)=>{const row=state.records.get(id);return `<article class="tray-card" data-pin="${id}" draggable="true"><button class="tray-open" data-open="${id}"><img src="/workshop/inputs/${id}" alt="Completed ${esc(labels[row.request.kind])}"><strong>${index+1} / ${esc(labels[row.request.kind])}</strong><small>${esc(sourceTitle(row))} · ${esc(outcome(row,measurementControl(row)).label)}</small></button><div class="tray-tools"><button data-left="${id}" data-edge="${index===0}" aria-label="Move trial ${index+1} left">←</button><button data-right="${id}" data-edge="${index===state.pins.length-1}" aria-label="Move trial ${index+1} right">→</button><button data-remove="${id}" aria-label="Remove trial ${index+1} from tray">Remove</button></div></article>`;}).join('')+Array.from({length:4-state.pins.length},(_,i)=>`<div class="tray-slot">${String(state.pins.length+i+1).padStart(2,'0')} / Keep a trial here</div>`).join('');
 updateInstruments();
}
async function restoreTrial(id){
 if(state.hydrating||state.picking||state.busy||state.pending)return;const row=state.records.get(id);if(!row)return;
 if(!sourceOf(row)){say('The exact recorded source metadata is unavailable. No replacement image was selected.',true);return;}
 if($('#inspection').open)$('#inspection').close();const generation=state.generation+1;await choose(row.request.case_id,row.request.bounds);if(generation!==state.generation||!state.photo)return;show(row);say('Restored this exact trial. No model was run.');if(paintKinds.includes(row.request.kind)&&painting){painting.open();painting.restoreRow(row.id);return;}if(row.request.kind==='tiles'&&tiling){tiling.open();tiling.restoreRow(row.id);return;}$('#result').scrollIntoView({behavior:state.reduced||matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth',block:'center'});
}
function compareTray(){
 if(state.busy||state.pending||state.pins.length<2)return;beginDialog('Your trials. Side by side.');
 $('#inspection-body').innerHTML=`<p class="instrument-intro">${state.pins.length} deliberately kept trials—not a representative sample. Each result keeps its own photograph’s whole-image control.</p><div class="tray-comparison" style="--columns:${state.pins.length}">${state.pins.map(id=>{const row=state.records.get(id);return `<article class="comparison-card"><img src="/workshop/inputs/${id}" alt="Actual ${esc(labels[row.request.kind])}"><h3>${esc(labels[row.request.kind])}</h3><p class="trial-geometry">${esc(sourceTitle(row))} · ${row.request.bounds?'['+row.request.bounds.join(', ')+']':'whole image'}</p><p class="small">${esc(referenceText(sourceOf(row)))}</p>${['A','B'].map(a=>compactArmReadout(row,a)).join('')}<button data-restore="${id}">Return to this trial ↗</button></article>`;}).join('')}</div><p class="instrument-caption">Actual uncalibrated top-class scores, not accuracy or diagnostic certainty. A label change is not necessarily an improvement. All other accepted trials remain in the full trail and export.</p>`;
 $('#inspection-body').querySelectorAll('[data-restore]').forEach(b=>b.onclick=()=>restoreTrial(b.dataset.restore));
}
function bindInstruments(){
 $('#review-latest').onclick=()=>{const row=state.server?.rows.filter(r=>r.status==='completed').at(-1);if(row)restoreTrial(row.id);};
 $('#difference').onclick=differenceLens;$('#lookalikes').onclick=lookAlikes;$('#compare-tray').onclick=compareTray;
 $('#keep-trial').onclick=()=>{if(state.busy||state.pending)return;try{state.pins=keepTrial(state.pins,state.selected,[...state.records.values()]);renderTray('Trial kept. You can compare it below; the full trail stays intact.');if(!state.reduced&&!matchMedia('(prefers-reduced-motion:reduce)').matches)$('#keep-trial').animate([{transform:'scale(1)'},{transform:'scale(.94)'},{transform:'scale(1)'}],{duration:240});}catch(e){$('#tray-status').textContent=e.message;say(e.message,true);}};
 const tray=$('#challenge-tray');let dragging=null;
 tray.onclick=e=>{if(state.busy||state.pending)return;const b=e.target.closest('button');if(!b)return;if(b.dataset.open)return restoreTrial(b.dataset.open);const id=b.dataset.left||b.dataset.right||b.dataset.remove,previousIndex=state.pins.indexOf(id);if(b.dataset.remove)state.pins=state.pins.filter(id=>id!==b.dataset.remove);if(b.dataset.left)state.pins=reorderTrials(state.pins,b.dataset.left,-1);if(b.dataset.right)state.pins=reorderTrials(state.pins,b.dataset.right,1);renderTray('Tray updated. No model was run.');const focusId=trayFocusId(state.pins,id,previousIndex);(focusId?tray.querySelector(`[data-open="${focusId}"]`):$('#keep-trial'))?.focus();};
 tray.ondragstart=e=>{if(state.busy||state.pending){e.preventDefault();return;}const card=e.target.closest('[data-pin]');if(!card)return;dragging=card.dataset.pin;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',dragging);card.classList.add('dragging');};
 tray.ondragover=e=>{const card=e.target.closest('[data-pin]');if(!dragging||!card)return;e.preventDefault();tray.querySelectorAll('.drop-target').forEach(c=>c.classList.remove('drop-target'));card.classList.add('drop-target');};
 tray.ondrop=e=>{e.preventDefault();const target=e.target.closest('[data-pin]')?.dataset.pin;if(!dragging||!target||state.busy||state.pending)return;const from=state.pins.indexOf(dragging),to=state.pins.indexOf(target);if(from>=0&&to>=0){const next=[...state.pins];next.splice(from,1);next.splice(to,0,dragging);state.pins=next;}dragging=null;renderTray('Tray rearranged. Every score stays with its input.');};
 tray.ondragend=()=>{dragging=null;tray.querySelectorAll('.dragging,.drop-target').forEach(c=>c.classList.remove('dragging','drop-target'));};
 $('#inspection').addEventListener('close',()=>{state.dialogGeneration++;});
}
function bind(){
 $('#run-receipt-recover').onclick=recover;
 initializeToolPanels(document);
 document.addEventListener('click',event=>{const button=event.target.closest('[data-lab]');if(button&&!button.disabled)switchLab(button.dataset.lab);});
 bindInstruments();
 $('#choices').onclick=e=>{const b=e.target.closest('[data-case]');if(b&&!state.hydrating&&!state.picking&&!state.busy&&!state.pending)choose(b.dataset.case);};
 $('#source-select').onchange=e=>{if(!state.hydrating&&!state.picking&&!state.busy&&!state.pending)choose(e.target.value);};
 $('#browse-library').onclick=browseLibrary;
 $('#surprise-photo').onclick=async()=>{const generation=++state.sourceGeneration;try{const items=await loadLibrary();if(generation===state.sourceGeneration)await registerSource({library_id:surprisePhoto(items).id});}catch(error){say('Surprise me is unavailable: '+error.message+' No model was run.',true);}};
 $('#upload-photo').onclick=()=>$('#upload-file').click();
 $('#upload-file').onchange=async e=>{const file=e.target.files[0];e.target.value='';if(!file||state.hydrating||state.picking||state.busy||state.pending)return;state.sourceGeneration++;state.picking=true;updateActions();try{const payload=await uploadPayload(file);state.picking=false;await registerSource(payload);}catch(error){say('Your photo was not registered: '+error.message+' No model was run.',true);}finally{state.picking=false;updateActions();}};
 $('#bound-fields').innerHTML=['Left','Top','Right','Bottom'].map((n,i)=>`<label>${n}<input type="number" id="bound-${i}" min="0" step="1"></label>`).join('');
 $('#apply-bounds').onclick=()=>{const b=[0,1,2,3].map(i=>Number($('#bound-'+i).value)),c=current();if(b.every(Number.isInteger)&&b[0]>=0&&b[1]>=0&&b[2]<=c.image.width&&b[3]<=c.image.height&&b[2]-b[0]>=32&&b[3]-b[1]>=32){state.bounds=b;renderBounds();}else say('Use integer bounds inside the image, at least32×32 pixels.',true);};
 $('#center').onclick=()=>choose(state.caseId);$('#test').onclick=()=>execute('microscope');$('#sweep').onclick=()=>execute('sweep');$('#whole').onclick=()=>execute('whole');$('#stress').onclick=()=>execute('stress');$('#recover').onclick=recover;$('#stop').onclick=()=>{state.stop=true;say('Finishing the accepted pair, then stopping the remaining plan.');};
 const stage=$('#photo-wrap');let start=null;const point=e=>{const r=stage.getBoundingClientRect();return [clamp((e.clientX-r.left)/r.width,0,1),clamp((e.clientY-r.top)/r.height,0,1)];};
 stage.onpointerdown=e=>{if(state.hydrating||state.picking||state.busy||state.pending||!state.photo||e.button!==0)return;start=point(e);benchEditing=true;stage.setPointerCapture(e.pointerId);};stage.onpointermove=e=>{if(!start)return;state.bounds=rectangle(start,point(e),current().image.width,current().image.height);renderBounds();};stage.onpointerup=stage.onpointercancel=()=>{start=null;benchEditing=false;};
 $('#draft').onkeydown=e=>{if(state.hydrating||state.picking||state.busy||state.pending||!state.photo||!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;e.preventDefault();const c=current(),dx=e.key==='ArrowLeft'?-10:e.key==='ArrowRight'?10:0,dy=e.key==='ArrowUp'?-10:e.key==='ArrowDown'?10:0;if(e.shiftKey){const b=state.bounds;state.bounds=[b[0],b[1],clamp(b[2]+dx,b[0]+32,c.image.width),clamp(b[3]+dy,b[1]+32,c.image.height)];}else state.bounds=move(state.bounds,dx,dy,c.image.width,c.image.height);renderBounds();};
 $('#ledger').onclick=async e=>{const b=e.target.closest('[data-trial]');if(!b||state.busy||state.pending)return;try{if(!state.records.has(b.dataset.trial))await getRecord(b.dataset.trial);await restoreTrial(b.dataset.trial);}catch(e){say(e.message,true);}};
 $('#inputs').onclick=()=>inspect('inputs');$('#scores').onclick=()=>inspect('scores');$('#close-inspection').onclick=()=>$('#inspection').close();
 $('#motion').onclick=()=>{state.reduced=!state.reduced;document.body.classList.toggle('reduced',state.reduced);$('#motion').setAttribute('aria-pressed',String(state.reduced));remember();experiments?.render();};
 $('#export').onclick=async()=>{try{stashPageTools();const payload=await api('/workshop/export');payload.last_declared_plan=state.lastPlan;Object.assign(payload,experiments?.export(payload)||experimentExport(state,payload));payload.kept_trial_ids=[...state.pins];payload.source_metadata=payload.state.cases;payload.draft_source=state.photo?{id:state.caseId,sha256:state.photo.sha256,bounds:[...state.bounds]}:null;payload.paint_draft=state.paintDraft;payload.reel_session=state.reelSession;payload.experiment_drafts=state.experimentDrafts;payload.tile_draft=state.tileDraft;payload.comparison_session=state.comparisonSession;payload.tool_sessions=state.toolSessions;payload.tray_scope='User-selected inspection tray, not a representative sample. Complete results remain included.';const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='LeafLab_Actual_Image_Trials.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);say('Exported every accepted condition, declared experiment, source metadata and your kept IDs. No results were filtered out.');}catch(e){say(e.message,true);}};
}
async function init(){bind();try{state.data=await api('/presenter/data/demo-data.json');await refresh();let saved;try{saved=JSON.parse(sessionStorage.getItem(storage));}catch{}if(saved?.reduced)$('#motion').click();await choose(saved?.caseId&&state.server.cases.some(c=>c.id===saved.caseId)?saved.caseId:state.server.cases[0]?.id,saved?.bounds);
 for(const meta of state.server.rows){if(['completed','failed','custody_failed'].includes(meta.status))state.records.set(meta.id,await getRecord(meta.id));else state.pending=meta.id;}
 if(Array.isArray(saved?.lastPlan))state.lastPlan=saved.lastPlan;
 if(saved?.pending&&!state.records.has(saved.pending))state.pending=saved.pending;
 state.pins=restoreTray(saved?.pins,[...state.records.values()]);renderTray();
 if(saved?.selected&&state.records.has(saved.selected))show(state.records.get(saved.selected));else renderLedger();
 // Preserve declared work even if the optional instrument view fails to load.
 state.experiments=(Array.isArray(saved?.experiments)?saved.experiments:[]).slice(0,24).map(p=>restoreProtocol(p,state.server.cases)).filter(Boolean);
 state.experimentDraft=restoreProtocol(saved?.experimentDraft,state.server.cases);
 state.paintDraft=saved?.paintDraft??null;
 state.reelSession=saved?.reelSession??null;
 state.tileDraft=saved?.tileDraft??null;
 state.comparisonSession=saved?.comparisonSession??null;
 try{state.toolSessions=restoreToolSessions(saved?.toolSessions,state.server.cases,saved||{});}
 catch(error){try{state.toolSessions=restoreToolSessions(saved?.toolSessions,state.server.cases);}catch{state.toolSessions=Array.isArray(saved?.toolSessions)?structuredClone(saved.toolSessions):[];}say(error.message+' Existing display snapshots are retained for export.',true);}
 state.activeExperiment=Number.isInteger(saved?.activeExperiment)?saved.activeExperiment:null;
 state.selectedStep=state.experimentDraft?.steps.some(s=>s.id===saved?.selectedStep)?saved.selectedStep:state.experimentDraft?.steps[0]?.id;
 try{const {connectExperiments}=await import('./workshop-experiments.mjs');experiments=connectExperiments({state,current,names,remember,say,execute,recover,restoreTrial,choose});experiments.restoreSaved(saved);}catch(e){say('The additional instruments could not open. Existing workbench results are preserved. '+e.message,true);}
 try{const {connectPaint}=await import('./workshop-paint.mjs');painting=connectPaint({state,current,names,photo:()=>$('#photo'),execute,recover,remember,say,show,inspect});}catch(e){say('Pixel Reveal could not open. Existing tools and results are preserved. '+e.message,true);}
 try{const {connectReel}=await import('./workshop-reel.mjs');reel=connectReel({state,current,names,remember,show,inspect,restoreTrial});}catch(e){say('Response Reel could not open. Existing tools and results are preserved. '+e.message,true);}
 try{const {connectComparison}=await import('./workshop-reel.mjs');comparison=connectComparison({state,current,names,photo:()=>$('#photo'),remember,show,inspect,run:runComparison,recover,openTool:switchLab,checkStatus:refresh,getStatus:()=>$('#status').textContent,async getCatalog(){if(!state.catalog)state.catalog=referenceCatalog(await api('/api/demo/field-guide/catalog'),names());return state.catalog;}});}catch(e){say('Model Duel could not open. Existing tools and results are preserved. '+e.message,true);}
 try{const {connectTiles}=await import('./workshop-tiles.mjs');tiling=connectTiles({state,current,names,photo:()=>$('#photo'),execute,recover,remember,show,inspect,say});}catch(e){say('Tile Lab could not open. Existing tools and results are preserved. '+e.message,true);}
 for(const [kind] of labTools)$('#open-'+(kind==='bench'?'freeform':kind)).onclick=()=>switchLab(kind);
 state.hydrating=false;remember();updateActions();
 if(state.pending)say('An existing command needs recovery. No new request will be sent.',true);
 const verifiedArrival=await experiments?.openLink(location.hash||location.search);
 if(location.hash==='#paint')painting?.open();if(location.hash==='#reel')reel?.open();
 if(location.hash==='#tiles')tiling?.open();
 if(location.hash==='#compare')comparison?.open();
 if(location.hash==='#anatomy'){comparison?.open();comparison?.setMode('branches');}
 renderExecutionReceipt();
 document.addEventListener('click',()=>queueMicrotask(renderExecutionReceipt));
 const context=()=>{const source=current();return {...labContext(state,source,source?sourceURL(source):null),tool:activeTool(),scene:activeTool()==='compare'&&comparison?.getMode()==='branches'?'anatomy':'lab',nextAction:getNextAction()};};
 Object.defineProperty(window,'LEAFLAB_DEMO_LAB',{value:createLabBridge({getContext:context,open:switchLab,suspend:()=>reel?.pause(),async prepare(id){
  if(context().locked)throw new Error('Finish or recover this request before changing sources.');
  state.picking=true;updateActions();
  try{await refresh();const unresolved=state.server.rows.find(r=>['queued','running','admission_uncertain','custody_failed'].includes(r.status));if(unresolved){state.pending=unresolved.id;remember();throw new Error('Recover the accepted request before leaving this source.');}
   if(!state.server.cases.some(source=>source.id===id))throw new Error('The carried source is not registered in this image lab.');
   if(state.caseId!==id)await choose(id);if(state.caseId!==id||!state.photo||state.photo.sha256!==current().image.sha256)throw new Error('The exact carried photograph could not be decoded or its previous draft could not be saved.');
  }finally{state.picking=false;updateActions();}
 }})});
 document.body.dataset.ready='true';
 if(window.top===window){const {installNativeNavigation}=await import('./demo.mjs');await installNativeNavigation({engine:'lab',bridge:window.LEAFLAB_DEMO_LAB,persist:remember,verifiedArrival,async beforeLeave(){
  if(context().locked)throw new Error('Finish or recover the current request before leaving.');if(!stashPageTools())throw new Error('Keep this source or export the full draft cache before leaving.');await refresh();
  const unresolved=state.server.rows.find(r=>['queued','running','admission_uncertain','custody_failed'].includes(r.status));
  if(unresolved){state.pending=unresolved.id;remember();updateActions();throw new Error('Recover the accepted request before leaving this page.');}
 }});}
 $('#workshop-boot-failure').hidden=true;if(window.top!==window)$('main').inert=false;
 loadLibrary().catch(()=>{});
 }catch(e){say(e.message,true);}}
init();
