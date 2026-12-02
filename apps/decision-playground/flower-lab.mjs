import {draftPlan,actionState,sourceRows,exactRow,compactJournalExport,pixelComparison,captureComparison,branchBalance,draftFromRequest,experimentSteps,openingExample,preferredOpening} from './flower-lab-model.mjs';
import {createClient} from './flower-lab-service.mjs';
import {createEditor,modelDraft} from './flower-lab-editor.mjs';
import {resultMarkup,completedMarkup,lensMarkup,reelMarkup,historyMarkup,inspectionMarkup,captureSelectionMarkup,studyMarkup,inputName,balanceMarkup,balanceAnswersMarkup,batchMarkup,experimentPurpose,responseMeaningMarkup} from './flower-lab-view.mjs';
import {checkedSource,loadSourcePhoto,libraryItems,searchLibrary,surprisePhoto,sourceURL,uploadPayload} from './workshop-picker.mjs';
import {emptyMask,encodeMask,decodeMask} from './workshop-paint-model.mjs';
import {rectangle,key,measurementControlFor,escape as esc} from './workshop-model.mjs';
import {IDENTITY,SCATTER,tileOrder,tileGeometry} from './workshop-tiles-model.mjs';
import {capacityLabel} from './workshop-capacity.mjs';

const $=s=>document.querySelector(s),sessionKey='leaflab.flower-lab.workspace.'+location.port;
const state={names:[],fullStudy:null,source:null,photo:null,draft:null,selected:null,classId:76,loading:true,gesture:false,library:[],drafts:{},view:0,stage:'draft',stageImageKey:null,stageImageVersion:0,overviewWeight:50,playing:false,playTimer:null,playVersion:0,reduced:matchMedia('(prefers-reduced-motion:reduce)').matches,generation:0,reading:false,exporting:false};
const client=createClient({storageKey:'leaflab.flower-lab.pending.'+location.port,onChange:update});
const blank=source=>({mode:'original',bounds:rectangle([.25,.25],[.75,.75],source.image.width,source.image.height),mask:emptyMask(),paintMode:'keep',brush:16,erase:false,stress:'blur',focus:[.5,.5],order:[...IDENTITY],tileSelected:null,tileHover:0,scanIndex:0,windowView:'keep'});
const interactionBusy=()=>state.loading||state.reading||state.gesture||client.busy||Boolean(client.pending);
const locked=()=>interactionBusy()||!state.photo;
const editor=createEditor({canvas:$('#edit-canvas'),image:$('#source-photo'),cropBox:$('#crop-box'),preview:$('#preview-canvas'),stageLabel:$('#stage-label'),getDraft:()=>state.draft,getSource:()=>state.source,locked:()=>state.stage!=='draft'||state.loading||state.reading||!state.photo||client.busy||Boolean(client.pending),onChange:commit=>{if(commit){renderOptions({draw:false});save();}else update();},onGesture:value=>{state.gesture=value;if(value)stopPlayback();update();}});
const selected=()=>client.records.get(state.selected),sourceRecords=()=>state.source?sourceRows(client.server?.rows||[],state.source):[];
const baseline=()=>selected()?measurementControlFor(selected(),[...client.records.values()]):null;
function say(text,error=false){$('#run-status').textContent=text;$('#run-status').classList.toggle('error',error);}
function save(){if(!state.source||!state.draft)return;state.drafts[state.source.id]={sha:state.source.image.sha256,...state.draft,mask:encodeMask(state.draft.mask),classId:state.classId};
 try{sessionStorage.setItem(sessionKey,JSON.stringify({sourceId:state.source.id,selected:state.selected,classId:state.classId,drafts:state.drafts,reduced:state.reduced}));}catch{say('This tab could not save its draft. Completed model results remain on the local service.',true);}}
function restoreDraft(source){const saved=state.drafts[source.id];if(!saved||saved.sha!==source.image.sha256)return blank(source);
 try{const d={...blank(source),...saved,mask:decodeMask(saved.mask)};if(!['original','crop','paint','stress','duel','scan','zoom','tiles'].includes(d.mode)||!Array.isArray(d.bounds)||d.bounds.length!==4||!d.bounds.every(Number.isInteger)||d.bounds[0]<0||d.bounds[1]<0||d.bounds[2]>source.image.width||d.bounds[3]>source.image.height||d.bounds[2]-d.bounds[0]<32||d.bounds[3]-d.bounds[1]<32||!Array.isArray(d.focus)||d.focus.length!==2||!d.focus.every(v=>Number.isFinite(v)&&v>=0&&v<=1))throw new Error('Invalid saved draft');d.order=tileOrder(d.order);if(d.mode==='tiles')tileGeometry(source);d.tileSelected=null;d.scanIndex=Math.max(0,Math.min(8,Number.isInteger(d.scanIndex)?d.scanIndex:0));return d;}catch{return blank(source);}}
function declared(){if(!state.source||!state.draft)return [];return draftPlan(state.source,modelDraft(state.draft));}
const scanSizeIssue=()=>state.draft?.mode==='scan'&&(state.source.image.width<96||state.source.image.height<96);
const scanSizeMessage='Region Scanner needs at least 96 × 96 pixels: each of its nine regions must be at least 32 × 32. Choose a larger photo or another tool.';
function action(){try{if(scanSizeIssue())return {label:'Scanner needs a larger photo',detail:scanSizeMessage,disabled:true,cost:0,reused:0,phase:'unavailable'};return actionState(declared(),client.server,{busy:client.busy,pending:client.pending});}catch(error){return {label:'Edit the image first',detail:error.message,disabled:true,cost:0,reused:0,phase:'empty'};}}
function matchesDraft(){const row=selected();if(!row)return false;try{return declared().slice(state.draft.mode==='original'?0:2).some(r=>key(r)===key(row.request))&&row.source_sha256===state.source.image.sha256;}catch{return false;}}
function loadStageImages(mode,items,dimensions){
 const key=mode+':'+items.map(item=>item[1]).join(':'),stage=$('#'+mode+'-stage'),status=$('#'+mode+'-image-status');
 if(state.stageImageKey===key)return;
 const version=++state.stageImageVersion;state.stageImageKey=key;stage.dataset.imageState='loading';status.textContent='Loading exact recorded pixels…';
 const jobs=items.map(([selector,id])=>{const image=$(selector),src='/workshop/inputs/'+id;image.src=src;return image.decode().then(()=>{if(image.getAttribute('src')!==src||image.naturalWidth!==dimensions[0]||image.naturalHeight!==dimensions[1])throw new Error('Recorded image dimensions do not match.');});});
 Promise.all(jobs).then(()=>{if(version!==state.stageImageVersion||state.stageImageKey!==key)return;stage.dataset.imageState='ready';},()=>{if(version!==state.stageImageVersion||state.stageImageKey!==key)return;stage.dataset.imageState='error';status.textContent='Recorded pixels unavailable. Scores are retained, but no replacement image is shown.';});
}
function renderStage(){
 const row=selected(),saved=state.stage!=='draft'&&row?.status==='completed',pair=pixelComparison(row,baseline());
 if(state.stage==='pixels'&&!pair.available)state.stage='saved';
 document.body.dataset.stage=state.stage;$('.answers').dataset.stage=state.stage;
 $('#saved-stage').hidden=!saved||state.stage==='pixels';$('#pixel-stage').hidden=!saved||state.stage!=='pixels';
 $('#photo-canvas').style.visibility=saved?'hidden':'visible';$('#edit-canvas').tabIndex=saved?-1:0;
 $('#saved-controls').hidden=!saved||state.stage==='pixels';$('#pixel-controls').hidden=!saved||state.stage!=='pixels';
 $('.editor-instructions').hidden=saved;$('.tool-options').hidden=saved;$('.run-bar').hidden=saved;
 $('#show-saved').hidden=saved||row?.status!=='completed';
 $('#compare-pixels').hidden=!pair.available;$('#compare-pixels').disabled=interactionBusy();
 $('#back-draft').disabled=interactionBusy();$('#show-saved').disabled=interactionBusy();
 if(saved){
  $('#saved-stage-label').textContent=`COMPLETED ${inputName(row).toUpperCase()} · ${row.dimensions.join(' × ')} PX`;
  $('#saved-mode-note').textContent='Exact saved pixels · no new model run';
  if(state.stage==='pixels')loadStageImages('pixel',[['#pixel-before',pair.beforeId],['#pixel-after',pair.afterId]],row.dimensions);
  else loadStageImages('saved',[['#saved-photo',row.id]],row.dimensions);
 }else if(state.stageImageKey){state.stageImageKey=null;state.stageImageVersion++;}
}
function showDraft(){if(locked())return;stopPlayback();state.stage='draft';renderOptions();say('Editable draft restored. Nothing runs until you choose Run or Load.');}
function renderInspection(){if($('#inspection').hidden)return;$('#inspection-content').innerHTML=inspectionMarkup(selected(),state.names,state.view,baseline());$('#branch-calculator').innerHTML=balanceMarkup(selected(),state.names,state.overviewWeight);}
function renderBatch(){
 const section=$('#experiment-results'),d=state.draft;section.hidden=!d||!['duel','scan','zoom','tiles'].includes(d.mode)&&!(d.mode==='stress'&&d.stress==='sweep');if(section.hidden)return;
 const rows=sourceRecords(),controls='[data-batch-record],#batch-back';
 const planKey=JSON.stringify([state.source.id,state.source.image.sha256,d.mode,d.bounds,d.focus,d.order,d.stress]);
 const cache=JSON.stringify([planKey,state.selected,client.records.size,rows.map(r=>[r.id,r.status])]);
 if(state.batchKey!==cache){
  const active=document.activeElement,focused=section.contains(active)?active:null,previousList=section.querySelector('.batch-grid');
  const scrollLeft=state.batchPlanKey===planKey?previousList?.scrollLeft??0:0;
  state.batchKey=cache;state.batchPlanKey=planKey;
  try{section.innerHTML=batchMarkup(state.source,modelDraft(d),rows,client.records,state.names,state.selected);}catch(error){section.innerHTML=`<p>${esc(error.message)}</p>`;}
  const list=section.querySelector('.batch-grid');if(list)list.scrollLeft=scrollLeft;
  if(focused&&focused!==section){
   const replacement=focused===previousList?list:[...section.querySelectorAll(controls)].find(b=>focused.id?b.id===focused.id:b.dataset.batchRecord===focused.dataset.batchRecord);
   (replacement??section).focus({preventScroll:true});
  }
 }
 // Native disabled buttons would drop keyboard focus during the asynchronous read.
 section.querySelectorAll(controls).forEach(b=>b.setAttribute('aria-disabled',String(interactionBusy())));
}
let batchActivity=0;
function revealBatchResult(section,id,initialLeft){
 const list=section.querySelector('.batch-grid');
 if(section.hidden||section.contains(document.activeElement)||!list||list.scrollLeft!==initialLeft)return;
 const button=[...section.querySelectorAll('[data-batch-record]')].find(b=>b.dataset.batchRecord===id);
 if(!button)return;
 const left=list.getBoundingClientRect().left+list.clientLeft,right=left+list.clientWidth;
 const card=button.getBoundingClientRect();
 // Move only the horizontal strip; scrollIntoView may also move the page.
 if(card.left<left)list.scrollLeft+=card.left-left;
 else if(card.right>right)list.scrollLeft+=card.right-right;
}
function update(){
 if(!client.server)return;const act=action(),disabled=locked();
 const toolRun={duel:'Run Keep / Remove',scan:'Run 9 regions',zoom:'Run zoom ladder',tiles:'Run tile comparison'}[state.draft?.mode];
 const runButton=$('#run'),phase=client.activity.phase,loadingSaved=phase==='loading_saved'||phase==='reuse';
 runButton.disabled=disabled||act.disabled||state.stage!=='draft';runButton.dataset.intent=runButton.disabled?'':act.phase;
 runButton.textContent=state.gesture?'Finish the edit':client.busy?loadingSaved?'Loading saved responses…':'Following this request…':act.phase==='new'&&toolRun?toolRun+' · A + B':act.label;
 const planCount=act.cost?`${act.cost} new paired input${act.cost===1?'':'s'} · ${act.reused} saved input${act.reused===1?'':'s'} reused`:'0 new inputs · exact saved responses';
 $('#plan-detail').textContent=act.disabled?act.detail:planCount;
 $('#allowance').textContent=`${capacityLabel(client.server)} · CPU float32`;
 $('.runtime').dataset.busy=client.busy;
 $('.runtime').dataset.state=client.pending?'pending':client.server.ready?.ready?'ready':'unavailable';
 $('#runtime-state').textContent=client.busy?(phase==='running'?'Running A17 + B17':loadingSaved?'Loading exact saved answers':'Preparing / following request'):client.pending?'Existing request needs recovery':client.server.ready?.ready?'Local models ready · idle':'Local models unavailable';
 $('#recover').hidden=!client.pending||client.busy;$('#stop-batch').hidden=!client.busy;$('#choose-photo').disabled=interactionBusy();$('#restore-original').disabled=disabled;
 $('#photo-search').disabled=client.busy;$('#random-photo').disabled=interactionBusy();$('#own-photo').disabled=interactionBusy();$('#upload-photo').disabled=interactionBusy();
 for(const b of document.querySelectorAll('button[data-mode],#tool-options button,#tool-options input,#tool-options select'))b.disabled=disabled;
 if(state.draft){document.querySelectorAll('button[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(state.stage==='draft'&&b.dataset.mode===state.draft.mode)));
  const d=state.draft;$('#draft-title').textContent={duel:'Keep / Remove · same window',scan:`Region Scanner · preview ${(d.scanIndex||0)+1} of 9`,zoom:d.mode==='zoom'?`Zoom Ladder · ${experimentSteps(state.source,modelDraft(d)).length} scales`:'',tiles:'Tile Lab · intact + edited grid'}[d.mode]|| (d.mode==='original'?'Whole photograph':d.mode==='crop'?`Crop · ${d.bounds[2]-d.bounds[0]} × ${d.bounds[3]-d.bounds[1]} px`:d.mode==='paint'?`${d.paintMode==='keep'?'Keep':'Hide'} painted pixels`:d.stress==='sweep'?'Crop-position experiment':d.stress==='blur'?'Blur · radius 4 px':'Black-and-white');
 }
 const row=selected();$('#inspect').disabled=state.reading||client.busy||row?.status!=='completed';$('#completed-input').innerHTML=completedMarkup(row,state.source||{},state.stage==='draft'&&!matchesDraft());
 const purpose=experimentPurpose(state.draft,row,state.stage,matchesDraft());
 $('#experiment-purpose').textContent=purpose.question;$('#experiment-connection').textContent=purpose.connection;
 $('#edit-saved').hidden=!row||!['original','control','crop','keep','cover','tiles','paint_keep','paint_hide','blur','grayscale'].includes(row.request.kind);$('#edit-saved').disabled=disabled||row?.status!=='completed';
 if(client.busy)say(phase==='running'?'Accepted input is processing. Both model answers appear when the paired response completes.':phase==='queued'?'Input accepted and queued. Do not run it again.':loadingSaved?'Checking exact saved responses. No model is requested for this input.':'Checking and following the declared inputs. Previous answers stay attached to their recorded image.');
 const count=sourceRecords().length;$('#reel-count').textContent=`${count} records`;$('#reel-play').disabled=interactionBusy()||count<2;$('#export-records').disabled=client.busy||state.exporting;$('#export-records').textContent=state.exporting?'Exporting…':'Export scores ↓';
 $('#history-toggle').disabled=state.loading;$('#reel-strip').querySelectorAll('button').forEach(b=>b.disabled=interactionBusy());
 renderStage();renderBatch();
}
function renderOptions({draw=true}={}){
 if(!state.draft)return;const d=state.draft;
 document.body.dataset.stage=state.stage;document.body.dataset.tool=d.mode;
 const options={
  original:'<span>Choose a tool above. Your photograph and A/B model identities stay together.</span>',
  crop:'<span>Drag outside to draw; inside to move; corner to resize.</span><button id="crop-center">Centre crop</button><button id="undo-edit">Undo</button>',
  duel:`<span>Preview:</span><button data-window="keep" aria-pressed="${d.windowView!=='cover'}">Keep the window</button><button data-window="cover" aria-pressed="${d.windowView==='cover'}">Remove the window</button><button id="undo-edit">Undo</button>`,
  paint:`<button data-paint="keep" aria-pressed="${d.paintMode==='keep'}">Keep painted</button><button data-paint="hide" aria-pressed="${d.paintMode==='hide'}">Hide painted</button><label>Brush<input id="brush" type="range" min="4" max="40" value="${d.brush}" aria-label="Brush width"></label><button id="erase" aria-pressed="${d.erase}">Erase</button><button id="undo-edit">Undo</button><button id="clear-paint">Clear</button>`,
  scan:scanSizeIssue()?`<span>${scanSizeMessage}</span>`:'<span>Click a zone to preview its removal. Run tests all nine separately.</span><a href="#experiment-results">See all nine outcomes ↑</a>',
  zoom:'<span>Click or drag the crosshair. Each scale keeps the same focus.</span><button id="zoom-center">Centre focus</button><button id="undo-edit">Undo</button>',
  tiles:'<button id="tiles-scatter">Scatter tiles</button><button id="tiles-reset">Restore layout</button><button id="undo-edit">Undo</button><span>Drag to swap · or click two tiles.</span>',
  stress:`<label>Change<select id="stress-kind"><option value="blur">Blur · radius 4 px</option><option value="grayscale">Black-and-white</option><option value="sweep">Three-position crop sweep</option></select></label><span>${d.stress==='sweep'?'Draw the middle window. Three positions, no interpolated map.':'Preview only. Run to measure the real paired response.'}</span>`};
 $('#tool-options').innerHTML=options[d.mode];
 if(d.mode==='stress')$('#stress-kind').value=d.stress;
 const hint={original:'Choose a tool to change the input. Run or Load is always explicit.',crop:'Drag a rectangle. Arrows move it; Shift + arrows resize.',duel:'Draw one window. Compare keeping it with hiding the same region.',paint:'Drag to paint a manual guide. Arrows move the brush; Space paints.',scan:scanSizeIssue()?scanSizeMessage:'One grey-covered region at a time. Nine tests—not an attention or lesion map.',zoom:d.mode==='zoom'?`Move the focus. ${experimentSteps(state.source,modelDraft(d)).map(s=>s.shortLabel).join(' → ')} side lengths; minimum crop is 32 × 32 px.`:'',tiles:'Drag one tile onto another to swap. Arrows move; Space picks or places.'};
 if(d.mode==='tiles'){const {size,omitted}=tileGeometry(state.source);hint.tiles+=` ${size.join(' × ')} px grid; ${omitted[0]} edge column(s) and ${omitted[1]} edge row(s) omitted from both arrangements.`;}
 $('#gesture-hint').textContent=hint[d.mode]||(d.stress==='sweep'?'Draw the middle crop. Run explicitly tests up to three positions.':d.stress==='blur'?'Approximate blur preview. Native result uses fixed radius 4.':'Black-and-white preview. Run measures the transformed pixels.');
 $('#edit-canvas').setAttribute('aria-label',hint[d.mode]||'Image stress preview');
 if(draw)editor.render();update();
}
function renderResult(){const row=selected();$('#model-cards').innerHTML=resultMarkup(row,state.source,state.names,baseline());$('#response-meaning').innerHTML=responseMeaningMarkup(row,state.names);$('#lens').innerHTML=lensMarkup(row,baseline(),state.names,state.classId);$('#result-origin').textContent=row?.status==='completed'?'Recorded CPU result':row?'Recorded attempt':'No result yet';
 renderInspection();update();}
function renderReel(){const rows=sourceRecords();$('#reel-strip').innerHTML=reelMarkup(rows,state.selected);if(!$('#history').hidden)$('#history').innerHTML=historyMarkup(rows);update();}
function announceRecord(row){say(row.status==='completed'?'Saved input and both measured answers loaded. No model ran.':`Recorded attempt: ${row.status}. No completed answers or new model submission.${row.error?' '+row.error:''}`,['failed','custody_failed'].includes(row.status));}
async function openRecord(id,{announce=true,restoreInput=false,playback=false}={}){
 if(client.busy||state.loading||state.reading||state.gesture)return;const meta=sourceRecords().find(r=>r.id===id);if(!meta)return;if(!playback)stopPlayback();state.reading=true;update();
 try{const row=await client.read(id);if(row.source_sha256!==state.source.image.sha256)throw new Error('The result belongs to a different photograph.');
  const control=client.server.rows.find(r=>r.request.case_id===state.source.id&&r.source_sha256===state.source.image.sha256&&r.status==='completed'&&(row.request.kind==='tiles'?r.request.kind==='tiles'&&r.request.order.every((x,i)=>x===i):r.request.kind==='control'));
  if(control)await client.read(control.id);
  if(restoreInput){const r=row.request,d={...blank(state.source),...draftFromRequest(state.source,r)};if(r.kind==='cover')d.windowView='cover';state.draft=d;editor.resetHistory();renderOptions();}
  state.selected=row.id;state.view=0;state.overviewWeight=50;state.stage=restoreInput||row.status!=='completed'?'draft':'saved';renderResult();renderReel();save();if(announce)announceRecord(row);return row;
 }catch(error){say(error.message,true);}finally{state.reading=false;update();}
}
async function choose(source,{restoreId=null,restoreClassId=null,allowPending=false}={}){
 if(client.busy||client.pending&&!allowPending)return;save();stopPlayback();state.loading=true;const generation=++state.generation;update();$('#photo-dialog').close();
 let loaded;try{source=checkedSource(source,state.names);loaded=await loadSourcePhoto(source,state.names);if(generation!==state.generation){loaded.dispose();return;}
  const image=$('#source-photo');image.src=loaded.url;await image.decode();state.photo?.dispose();state.photo=loaded;state.source=source;state.draft=restoreDraft(source);state.selected=null;state.view=0;state.stage='draft';state.overviewWeight=50;
  const saved=state.drafts[source.id],followed=saved?.sha===source.image.sha256?(saved.classId??restoreClassId):null;
  const opening=openingExample(source);
  state.classId=Number.isInteger(followed)&&followed>=0&&followed<102?followed:source.reference?.class_id??opening?.classId??0;editor.resetHistory();
  $('#photo-canvas').style.setProperty('--ratio',source.image.width/source.image.height);$('#editor-empty').hidden=true;$('#source-title').textContent=opening?.title||source.title;
  $('#source-scope').textContent=opening?'Your photograph · selected opening example · reference label unknown':source.origin.kind==='upload'?'Your photograph · reference label unknown':source.origin.kind==='training_reference'?'Training reference · not unseen test evidence':'Reviewed test example · deliberately selected, not random';
  $('#source-credit').textContent=source.origin.credit||'Oxford Flowers 102';$('#inspection').hidden=true;renderOptions();renderResult();renderReel();
  const rows=sourceRecords(),first=rows.find(r=>r.id===restoreId)||rows.find(r=>r.request.kind==='control'&&r.status==='completed')||rows.find(r=>r.status==='completed');
  state.loading=false;const opened=first?await openRecord(first.id,{announce:false}):null;if(!first||opened?.status==='completed')say(first?'Saved starting result loaded. Both models are idle. Change the photo or edit its pixels.':'Photograph verified. Choose a tool or run the whole image on both students.');else if(opened)announceRecord(opened);save();
 }catch(error){loaded?.dispose();const image=$('#source-photo');if(state.photo?.url){image.src=state.photo.url;try{await image.decode();}catch{state.photo=null;}}else image.removeAttribute('src');say(error.message+' No model was run. The previous source and draft are retained.',true);}finally{state.loading=false;update();}
}
async function run(){const intent=$('#run').dataset.intent;if(locked()||state.stage!=='draft'||!['completed','new'].includes(intent))return;stopPlayback();const loadOnly=intent==='completed';
 const section=$('#experiment-results'),batchStart=section.hidden||section.contains(document.activeElement)?null:{activity:batchActivity,left:section.querySelector('.batch-grid')?.scrollLeft};
 try{const requests=declared(),current=action();if(loadOnly&&current.phase!=='completed')throw new Error('The saved result is unavailable or changed. No model was requested by this Load. Review the updated action.');if(current.disabled)return;
  const result=await client.run(requests,state.source,{loadOnly});const targets=requests.slice(state.draft.mode==='original'?0:2),row=[...targets].reverse().map(req=>exactRow([...client.records.values()],req,state.source)).find(r=>r?.status==='completed');
  if(row){state.selected=row.id;state.view=0;state.stage='saved';state.overviewWeight=50;renderResult();renderReel();
   if(batchStart?.activity===batchActivity)revealBatchResult(section,row.id,batchStart.left);
   $('.answers').classList.remove('flash');requestAnimationFrame(()=>$('.answers').classList.add('flash'));}
  say(result.stopped?(loadOnly?'Stopped loading saved responses. No models ran.':'Stopped after the accepted input. Completed responses remain in the Reel.'):result.computed.length?`${result.computed.length} new paired input${result.computed.length===1?'':'s'} completed · A17 + B17 · ${result.reused.length} exact records reused.`:'Exact saved comparison loaded. 0 new inputs; no models ran.');save();
 }catch(error){say(error.message+' No automatic retry.',true);renderReel();}finally{update();}}
function stopPlayback(){state.playVersion++;state.playing=false;clearTimeout(state.playTimer);$('#reel-play').textContent='Play saved';}
async function playNext(index,version){const rows=sourceRecords();if(!state.playing||version!==state.playVersion||client.busy||index>=rows.length){if(version===state.playVersion)stopPlayback();return;}await openRecord(rows[index].id,{announce:false,playback:true});if(!state.playing||version!==state.playVersion)return;$('#reel-play').textContent='Pause saved';$('#reel-strip [aria-pressed=true]')?.scrollIntoView({block:'nearest',inline:'center',behavior:state.reduced?'instant':'smooth'});state.playTimer=setTimeout(()=>playNext(index+1,version),1600);}
function renderLibrary(){const q=$('#photo-search').value.toLowerCase().trim();const reviewed=client.server.cases.filter(s=>s.origin?.kind!=='training_reference'&&(!q||`${s.title} ${openingExample(s)?.title||''}`.toLowerCase().includes(q))),items=searchLibrary(state.library,q);
 $('#photo-grid').innerHTML=reviewed.map(s=>`<button data-source="${esc(s.id)}"><img src="${esc(sourceURL(s))}" alt="${esc(openingExample(s)?.title||s.title)}"><b>${esc(openingExample(s)?.title||s.title)}</b><small>${s.origin.kind==='upload'?'Your upload · label unknown':'Reviewed example · selected'}</small></button>`).join('')+items.map(item=>`<button data-library="${esc(item.id)}"><img loading="lazy" src="${esc(item.image_url)}" alt="${esc(item.display_name)}"><b>${esc(item.display_name)}</b><small>Training reference · ${esc(item.id.replace('flower-reference-',''))}</small></button>`).join('');}
async function openPhotos(){if(interactionBusy())return;$('#photo-dialog').showModal();$('#photo-error').textContent='';
 try{if(!state.library.length)state.library=libraryItems(await client.api('/workshop/library'),state.names);renderLibrary();$('#photo-search').focus();}catch(error){$('#photo-error').textContent=error.message;}}
async function register(payload){if(interactionBusy())return;state.loading=true;update();try{const source=checkedSource(await client.api('/workshop/sources',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}),state.names);await client.refresh();state.loading=false;await choose(source);}catch(error){$('#photo-error').textContent=error.message;say(error.message,true);}finally{state.loading=false;update();}}
function setMode(mode){if(locked())return;if(mode==='tiles'){try{tileGeometry(state.source);}catch{say('Tile Lab needs a photograph at least 96 × 96 pixels. Choose a larger photo, or continue with this tool.',true);return;}}stopPlayback();state.stage='draft';state.draft.mode=mode;state.draft.tileSelected=null;renderOptions();save();say(scanSizeIssue()?scanSizeMessage:'Edit the draft, then choose Run or Load saved result. The displayed answers still belong to their saved input.');}

$('#run').onclick=run;$('#choose-photo').onclick=openPhotos;$('#close-photos').onclick=()=>$('#photo-dialog').close();$('#photo-search').oninput=renderLibrary;
$('#back-draft').onclick=showDraft;
$('#show-saved').onclick=()=>{if(locked())return;stopPlayback();state.stage='saved';update();say('Showing the exact completed input and its paired answers. Your draft is retained.');};
$('#compare-pixels').onclick=()=>{if(locked()||!pixelComparison(selected(),baseline()).available)return;stopPlayback();state.stage='pixels';$('#pixel-divider').value=50;$('#pixel-stage').style.setProperty('--divider','50%');update();say('Drag the divider to compare recorded pixels. Scores do not change and no models run.');};
$('#pixel-divider').oninput=e=>$('#pixel-stage').style.setProperty('--divider',Number(e.target.value)+'%');
function moveDivider(event){const r=$('#pixel-stage').getBoundingClientRect(),value=Math.round(Math.min(100,Math.max(0,(event.clientX-r.left)/r.width*100)));$('#pixel-divider').value=value;$('#pixel-stage').style.setProperty('--divider',value+'%');}
let dividerPointer=null;
$('#pixel-stage').onpointerdown=e=>{if(e.button!==0||state.stage!=='pixels'||$('#pixel-stage').dataset.imageState!=='ready'||e.target.closest('button'))return;e.preventDefault();dividerPointer=e.pointerId;$('#pixel-stage').setPointerCapture(e.pointerId);moveDivider(e);};
$('#pixel-stage').onpointermove=e=>{if(dividerPointer===e.pointerId&&state.stage==='pixels')moveDivider(e);};
$('#pixel-stage').onpointerup=$('#pixel-stage').onpointercancel=()=>{dividerPointer=null;};
for(const id of ['reload-saved','reload-pixels'])$('#'+id).onclick=()=>{if(locked())return;state.stageImageKey=null;update();};
$('#close-pixels').onclick=()=>{state.stage='saved';update();$('#compare-pixels').focus();};
$('#edit-saved').onclick=async()=>{if(locked())return;const row=await openRecord(state.selected,{restoreInput:true});if(!row)return;say('The saved input is now your editable draft. Change it, then explicitly Run—or Load it unchanged.');$('#edit-canvas').focus();};
$('.tool-bar').onclick=e=>{const b=e.target.closest('[data-mode]');if(b)setMode(b.dataset.mode);};
$('#restore-original').onclick=()=>{if(locked())return;state.stage='draft';state.draft.mode='original';renderOptions();save();say('Original pixels restored to the draft. Load the exact saved comparison or explicitly run it.');};
$('#tool-options').onclick=e=>{if(locked())return;const b=e.target.closest('button');if(!b)return;const d=state.draft;
 if(b.dataset.paint)editor.edit(d=>{d.paintMode=b.dataset.paint;});if(b.dataset.window)d.windowView=b.dataset.window;if(b.id==='erase')d.erase=!d.erase;if(b.id==='clear-paint')editor.clearPaint();if(b.id==='undo-edit')editor.undo();if(b.id==='crop-center')editor.edit(d=>{d.bounds=rectangle([.25,.25],[.75,.75],state.source.image.width,state.source.image.height);});if(b.id==='zoom-center')editor.edit(d=>{d.focus=[.5,.5];});if(['tiles-scatter','tiles-reset'].includes(b.id))editor.edit(d=>{d.order=[...(b.id==='tiles-scatter'?SCATTER:IDENTITY)];d.tileSelected=null;});renderOptions();save();};
$('#tool-options').oninput=e=>{if(locked())return;if(e.target.id==='brush'){state.draft.brush=Number(e.target.value);save();}};
$('#tool-options').onchange=e=>{if(locked())return;if(e.target.id==='stress-kind'){state.draft.stress=e.target.value;renderOptions();save();}};
$('#lens').onchange=e=>{if(e.target.id==='tracked-class'){state.classId=Number(e.target.value);$('#lens').innerHTML=lensMarkup(selected(),baseline(),state.names,state.classId);save();}};
const batchSection=$('#experiment-results');
for(const event of ['pointerdown','wheel','keydown','focusin'])batchSection.addEventListener(event,()=>{batchActivity++;},{passive:true});
batchSection.onclick=e=>{if(interactionBusy())return;if(e.target.closest('#batch-back')){showDraft();return;}const b=e.target.closest('[data-batch-record]');if(b)return openRecord(b.dataset.batchRecord);};
$('#inspect').onclick=()=>{
 if(selected()?.status!=='completed')return;
 stopPlayback();
 const section=$('#inspection');section.hidden=false;renderInspection();
 section.focus({preventScroll:true});section.scrollIntoView({block:'start',behavior:'instant'});
};
$('#close-inspection').onclick=()=>{$('#inspection').hidden=true;$('#inspect').focus();};
$('#inspection-content').onclick=e=>{
 const jump=e.target.closest('[data-inspect-target]');
 if(jump){const target=jump.dataset.inspectTarget==='calculator'?$('#branch-calculator'):$('#input-captures');target.tabIndex=-1;target.focus({preventScroll:true});target.scrollIntoView({block:'start',behavior:'instant'});return;}
 const b=e.target.closest('[data-capture]'),index=Number(b?.dataset.capture);
 if(!b||!Number.isInteger(index)||index<0||index>9||index===state.view)return;
 state.view=index;
 const row=selected(),control=baseline(),target=$('#capture-selection'),pair=target?captureComparison(row,control):null;
 if(pair){
  target.innerHTML=captureSelectionMarkup(row,pair,index);
  document.querySelectorAll('.capture-picker [data-capture]').forEach(button=>button.setAttribute('aria-pressed',String(button===b)));
  $('#capture-announcement').textContent=`${index?'Detail '+index:'Overview'}: ${pair.views[index].changed?'pixels changed':'same pixels'}.`;
 }else{
  $('#inspection-content').innerHTML=inspectionMarkup(row,state.names,index,control);
  $('#inspection-content [data-capture="'+index+'"]').focus({preventScroll:true});
 }
};
$('#branch-calculator').oninput=e=>{if(e.target.id!=='overview-weight')return;state.overviewWeight=Number(e.target.value);try{const mixed=branchBalance(selected(),state.overviewWeight);$('#overview-value').textContent=state.overviewWeight+'%';$('#detail-value').textContent=(100-state.overviewWeight)+'%';$('#balance-answers').innerHTML=balanceAnswersMarkup(mixed,selected(),state.names);$('#branch-calculator').querySelectorAll('[data-balance-preset]').forEach(button=>button.setAttribute('aria-pressed',String(Number(button.dataset.balancePreset)===state.overviewWeight)));}catch(error){say(error.message,true);}};
$('#branch-calculator').onclick=e=>{
 if(e.target.closest('[data-inspect-target]')){const target=$('#input-captures');target.focus({preventScroll:true});target.scrollIntoView({block:'start',behavior:'instant'});return;}
 const preset=e.target.closest('[data-balance-preset]'),reset=e.target.closest('#balance-reset');
 const value=reset?50:Number(preset?.dataset.balancePreset);
 if(!preset&&!reset||![0,50,100].includes(value))return;
 state.overviewWeight=value;$('#branch-calculator').innerHTML=balanceMarkup(selected(),state.names,value);
 $(reset?'#balance-reset':'#branch-calculator [data-balance-preset="'+value+'"]').focus();
};
$('#reel-strip').onclick=e=>{const b=e.target.closest('[data-record]');if(b)openRecord(b.dataset.record);};$('#history').onclick=e=>{const b=e.target.closest('[data-record]');if(b)openRecord(b.dataset.record);};
$('#reel-play').onclick=()=>{if(state.playing){stopPlayback();return;}state.playing=true;$('#reel-play').textContent='Pause saved';playNext(0,++state.playVersion);};$('#history-toggle').onclick=()=>{$('#history').hidden=!$('#history').hidden;if(!$('#history').hidden)$('#history').innerHTML=historyMarkup(sourceRecords());$('#history-toggle').textContent=$('#history').hidden?'All records':'Close records';};
$('#export-records').onclick=async()=>{if(state.exporting||client.busy)return;state.exporting=true;update();say('Preparing all recorded scores and traces; capture image bytes stay in the local journal.');try{const data=compactJournalExport(await client.api('/workshop/export')),blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='LeafLab-all-scores-and-traces.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);say('Exported all scores, requests and outcomes. Capture image bytes are not duplicated; originals remain in the local journal.');}catch(error){say(error.message,true);}finally{state.exporting=false;update();}};
$('#recover').onclick=async()=>{try{const row=await client.recover();if(row?.request.case_id===state.source?.id){state.selected=row.id;renderResult();renderReel();}say('Existing request recovered. No replacement was submitted.');}catch(error){say(error.message,true);}};
$('#stop-batch').onclick=()=>{client.stop=true;say(['loading_saved','reuse'].includes(client.activity.phase)?'The current saved response can finish loading. No further inputs will be submitted.':'The accepted input will finish; the remaining batch will not be submitted.');};
$('#identity-toggle').onclick=()=>{$('#identity').hidden=!$('#identity').hidden;$('#identity-toggle').setAttribute('aria-expanded',String(!$('#identity').hidden));};
let studyNavigationVersion=0;
$('#research-toggle').onclick=async()=>{
 const section=$('#research'),version=++studyNavigationVersion,generation=state.generation,record=state.selected;
 section.hidden=false;section.setAttribute('aria-busy','true');
 const originY=window.scrollY,events=['scroll','wheel','touchstart','pointerdown','keydown'];let moved=false;
 const cancelNavigation=()=>{moved=true;};for(const name of events)window.addEventListener(name,cancelNavigation,{passive:true});
 try{
  const study=await client.api('/study-lens.json');if(version!==studyNavigationVersion||section.hidden)return;
  const navigate=!moved&&window.scrollY===originY&&state.generation===generation&&state.selected===record&&!document.hidden;
  $('#study-content').innerHTML=studyMarkup(study,state.fullStudy);
  if(navigate){section.focus({preventScroll:true});section.scrollIntoView({block:'start',behavior:'instant'});}
 }catch(error){if(version===studyNavigationVersion&&!section.hidden)$('#study-content').textContent=error.message;}
 finally{for(const name of events)window.removeEventListener(name,cancelNavigation);if(version===studyNavigationVersion)section.setAttribute('aria-busy','false');}
};
$('#close-research').onclick=()=>{studyNavigationVersion++;$('#research').hidden=true;$('#research').setAttribute('aria-busy','false');$('#research-toggle').focus();};
$('#motion-toggle').onclick=()=>{state.reduced=!state.reduced;document.body.classList.toggle('reduced',state.reduced);$('#motion-toggle').setAttribute('aria-pressed',String(state.reduced));save();};
$('#photo-grid').onclick=e=>{const b=e.target.closest('button');if(!b||interactionBusy())return;if(b.dataset.source)choose(client.server.cases.find(s=>s.id===b.dataset.source));else if(b.dataset.library)register({library_id:b.dataset.library});};
$('#random-photo').onclick=()=>{if(!interactionBusy()&&state.library.length)register({library_id:surprisePhoto(state.library).id});};
$('#own-photo').onclick=$('#upload-photo').onclick=()=>{if(interactionBusy())return;stopPlayback();$('#photo-dialog').close();$('#upload-file').click();};
$('#upload-file').onchange=async e=>{
 const file=e.target.files[0];e.target.value='';if(!file||interactionBusy())return;
 stopPlayback();state.loading=true;update();say('Checking your photo. No models are running.');
 try{const payload=await uploadPayload(file);state.loading=false;await register(payload);}
 catch(error){$('#photo-error').textContent=error.message;say(error.message+' The previous photo and draft are unchanged. No model ran.',true);}
 finally{state.loading=false;update();}
};
window.addEventListener('beforeunload',()=>{save();});document.addEventListener('visibilitychange',()=>{if(document.hidden)stopPlayback();});
window.addEventListener('hashchange',()=>{
 if(location.hash!=='#opening'||state.loading&&document.body.dataset.ready!=='true')return;
 if(interactionBusy()){history.replaceState(null,'',location.pathname+location.search);say('Finish or recover the current action before opening another example. Your work is unchanged.',true);return;}
 return initialize();
});

async function initialize(){state.loading=true;$('#reconnect').hidden=true;try{
 // Read-only entry obtains the existing path-scoped cookie; no secret is read.
 const entry=await fetch('/workshop',{credentials:'same-origin'});if(!entry.ok)throw new Error('The local model service could not be opened.');
 const data=await client.api('/presenter/data/demo-data.json');state.names=data.flowers.classNames;if(state.names.length!==102)throw new Error('The 102-class vocabulary is unavailable.');
 const full=data.flowers.study,sourcePath=full?.sourceUrl?.startsWith('/retained/')?full.sourceUrl.slice('/retained/'.length):null;
 state.fullStudy=full?{population:full.population,arms:full.arms,contrasts:full.contrasts,source:data.sources?.[sourcePath]}:null;
 await client.refresh();
 client.server.cases=client.server.cases.map(s=>checkedSource(s,state.names));let saved={};try{saved=JSON.parse(sessionStorage.getItem(sessionKey)||'{}');}catch{}
 state.drafts=saved.drafts||{};state.reduced=saved.reduced??state.reduced;document.body.classList.toggle('reduced',state.reduced);$('#motion-toggle').setAttribute('aria-pressed',String(state.reduced));
 const resumed=client.server.cases.find(s=>s.id===saved.sourceId),opening=preferredOpening(client.server.cases,client.server.rows);
 const startAtOpening=opening&&!client.pending&&(!resumed||location.hash==='#opening');
 let source=(startAtOpening?opening.source:resumed)||client.server.cases.find(s=>s.id==='flowers-74')||client.server.cases[0];state.loading=false;
 await choose(source,{restoreId:startAtOpening?opening.record.id:saved.selected,restoreClassId:source.id===saved.sourceId?saved.classId:null,allowPending:true});
 if(startAtOpening&&!(state.photo&&state.source?.id===opening.source.id&&selected()?.id===opening.record.id&&selected()?.status==='completed')){
  const alternatives=client.server.cases.filter(s=>s.id!==opening.source.id);
  source=alternatives.find(s=>s.id===saved.sourceId)||alternatives.find(s=>s.id==='flowers-74')||alternatives[0];
  if(!source)throw new Error('The opening photograph or its saved answers could not be verified. Choose another photo; no model was run.');
  await choose(source,{restoreId:source.id===saved.sourceId?saved.selected:null,restoreClassId:source.id===saved.sourceId?saved.classId:null,allowPending:true});
  if(state.source?.id===source.id&&state.photo)say('The selected opening example is unavailable. Your fallback photograph is open; no model was run.',true);
 }
 if(location.hash==='#opening'&&state.source?.id===source.id)history.replaceState(null,'',location.pathname+location.search);
 if(client.pending)say('An existing accepted request needs recovery. Your verified photo and draft are preserved; no new model work was started.',true);document.body.dataset.ready='true';
 }catch(error){say(error.message,true);$('#reconnect').hidden=false;$('#editor-empty').textContent='Local service unavailable. Your existing demo and results are unchanged.';$('#runtime-state').textContent='Connection unavailable';}finally{state.loading=false;update();}}
$('#reconnect').onclick=initialize;
initialize();
