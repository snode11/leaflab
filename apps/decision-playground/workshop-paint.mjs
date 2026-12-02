import {GRID,emptyMask,stroke,decodeMask,encodeMask,coverage,paintPlan,paintSnapshot,restorePaint,paintKinds} from './workshop-paint-model.mjs';
import {key,planAvailability,escape as esc,clamp,candidateClasses} from './workshop-model.mjs';
import {labNavigation,recallToolSession,stashToolSession} from './workshop-navigation.mjs';
import {commandPlanState,executionActivity,workshopNextAction} from './workshop-execution.mjs';
import {capacityLabel} from './workshop-capacity.mjs';

const pct=v=>(v*100).toFixed(2)+'%';
export function paintPreviewLabel(row,draft,holding=false){
 if(holding)return 'Original · display only';
 return row?.status==='completed'&&draft&&key(row.request)===key(draft)?'Tested mask · response below':'Draft input · no model answer';
}
export function paintMarkup(){return `<header class="paint-header"><div><p class="eyebrow">PIXEL REVEAL / SAME PHOTO · SAME TWO STUDENTS</p><h2 id="paint-title">Paint what the model can see.</h2></div><button id="paint-close" aria-label="Close Pixel Reveal">Close ×</button></header>${labNavigation('paint')}
<div class="paint-toolbar"><div class="paint-modes" aria-label="Choose what reaches the models"><button data-paint-kind="paint_keep" aria-pressed="true">Keep painted</button><button data-paint-kind="paint_hide" aria-pressed="false">Hide painted</button></div><label class="paint-brush">Brush <input id="paint-size" type="range" min="8" max="96" step="1" value="32" aria-label="Brush diameter"><output id="paint-size-value">12.5% width</output></label><label class="paint-erase"><input id="paint-erase" type="checkbox"> Erase paint</label><button id="paint-undo">Undo ↶</button><button id="paint-clear">Clear</button></div>
<div class="paint-stage"><section class="paint-source-pane"><div class="paint-pane-title"><strong>01 / Paint on the original</strong><span id="paint-source-name"></span></div><div class="paint-image-well"><canvas id="paint-canvas" tabindex="0" role="group" aria-label="Manual paint selection. Arrow keys move the brush; Space stamps; Control or Command Z undoes." aria-describedby="paint-help"></canvas><span id="paint-cursor" hidden></span><span class="paint-image-tag">DRAWING GUIDE · MANUAL SELECTION</span></div><p id="paint-help">Drag to paint. Arrows move the brush · Space paints · Ctrl/⌘ Z undoes.</p></section>
<section class="paint-preview-pane"><div class="paint-pane-title"><strong>02 / What will be submitted</strong><span id="paint-visible">0% visible</span></div><div class="paint-image-well"><canvas id="paint-preview" aria-label="Draft input preview"></canvas><span id="paint-preview-tag" class="paint-image-tag">Draft input · no model answer</span><button id="paint-hold" class="paint-hold">Hold original</button></div><p id="paint-preview-note">Original canvas. Grey replaces pixels; no image is generated.</p></section></div>
<div class="paint-command"><div><p id="paint-status" role="status" aria-live="polite">Paint part of the photograph, then test it with both frozen students.</p><p id="paint-cost"></p></div><button id="paint-recover" hidden>Recover existing request</button><button id="paint-stop" hidden>Stop after this pair</button><button id="paint-run" class="primary" aria-describedby="paint-cost" disabled>Test painted view ↗</button></div>
<div id="paint-results"></div><footer class="paint-footer"><div><strong>Manual mask, not segmentation or attention.</strong><span>Closed 102-class scores—not certainty. Grey fill is out of distribution; transformed truth is unknown.</span></div><label>Saved painted views<select id="paint-history"><option value="">Choose an actual recorded input…</option></select></label><div class="paint-inspection-actions"><button id="paint-inspect" disabled>Actual inputs ↗</button><button id="paint-scores" disabled>All 102 scores ↗</button></div></footer>`;}

export function paintCards(row,control,names,draft){
 if(!row)return '<div class="paint-empty"><span>03 / THE MEASURED ANSWERS WILL APPEAR HERE</span><p>Choose the pixels. Test once. Compare what each student actually returned.</p></div>';
 if(row.status!=='completed')return `<div class="paint-empty" role="status"><strong>${esc(row.status==='failed'?'This input failed':'This exact input is not complete')}</strong><p>${esc(row.error||'The existing request stays owned. No scores have been substituted.')}</p></div>`;
 candidateClasses(row,null);
 const matched=Boolean(draft&&key(row.request)===key(draft));
 const aligned=control?.status==='completed'&&control.request.kind==='control'&&row.request.case_id===control.request.case_id&&row.source_sha256===control.source_sha256;
 if(aligned)candidateClasses(control,null);
 return `<div class="paint-measured-context" data-match="${matched}"><strong>${matched?'Recorded painted input':'Previous measured mask · not this draft'}</strong><span>${row.request.kind==='paint_keep'?'Keep painted':'Hide painted'} · input ${esc(row.input_sha256?.slice(0,12)||row.id.slice(0,12))} · no scores for untested pixels</span></div><div class="paint-answer-pair">${['A','B'].map(arm=>{
  const model=row.result.models[arm],p=model.prediction;
  if(!Number.isInteger(p.class_id)||p.class_id<0||p.class_id>=102)throw new Error('The recorded winning class is invalid.');
  const base=aligned&&model.model?.checkpoint_sha256===control.result.models[arm].model?.checkpoint_sha256?control.result.models[arm].prediction:null;
  const before=base?.probabilities[base.class_id],after=base?p.probabilities[base.class_id]:null,delta=base?(after-before)*100:null;
  return `<article class="paint-answer ${arm.toLowerCase()}"><div class="paint-answer-top"><div><small>${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'} TEACHING</small><h3>${esc(names[p.class_id])}</h3></div><div><strong>${pct(p.probabilities[p.class_id])}</strong><span>raw top-class score</span></div></div>${base?`<div class="paint-baseline"><div><span>Whole-image class: <b>${esc(names[base.class_id])}</b></span><strong>${delta>=0?'+':''}${delta.toFixed(2)} pp</strong></div><div class="paint-score-rule"><i style="width:${after*100}%"></i><b style="left:${before*100}%"></b></div><p>${pct(before)} whole → ${pct(after)} painted · ${p.class_id===base.class_id?'label held':'label changed'}</p></div>`:'<p class="paint-baseline">Control unavailable · no comparison invented.</p>'}</article>`;
 }).join('')}</div>`;
}

/** Owns display/drafts only. The parent remains the sole native command owner. */
export function connectPaint({state,current,names,photo,execute,recover,remember,say,show,inspect}){
 const root=document.querySelector('#paint-lab'),trigger=document.querySelector('#open-paint');
 let source=null,mask=emptyMask(),kind='paint_keep',brush=32,undo=[],drag=null,cursor=[128,128],holding=false,frame=0,last=null,historyKey='',resultKey='',dirty=true;
 let guidePlans=null,guideDisplayValid=false,guideRevision=0;
 const $=id=>root.querySelector('#'+id),locked=()=>state.hydrating||state.picking||state.busy||Boolean(state.pending);
 const rows=()=>[...state.records.values()].filter(row=>paintKinds.includes(row.request.kind)&&row.request.case_id===source?.id&&row.source_sha256===source?.image.sha256);
 const control=()=>[...state.records.values()].find(row=>row.request.case_id===source?.id&&row.source_sha256===source?.image.sha256&&row.request.kind==='control'&&row.status==='completed');
 function save(){if(!source)return {ok:true};const status=stashToolSession(state,'paint',source,paintSnapshot(source,mask,kind,brush));if(status.ok)remember();else{if(root.open)$('paint-status').textContent=status.reason;say?.(status.reason,true);}return status;}
 function schedule(){dirty=true;if(!root.open||frame)return;frame=requestAnimationFrame(()=>{frame=0;if(root.open&&dirty){dirty=false;draw();}});}
 function draw(){
  const original=photo();if(!original?.naturalWidth||!source||state.photo?.sha256!==source.image.sha256)return;
  const a=$('paint-canvas'),b=$('paint-preview'),w=a.width,h=a.height,ctx=a.getContext('2d'),out=b.getContext('2d');
  const image=document.createElement('canvas');image.width=w;image.height=h;const imageContext=image.getContext('2d');imageContext.drawImage(original,0,0,w,h);
  ctx.clearRect(0,0,w,h);ctx.drawImage(image,0,0);
  const selection=document.createElement('canvas');selection.width=selection.height=GRID;const m=selection.getContext('2d'),pixels=m.createImageData(GRID,GRID);
  for(let i=0;i<mask.length;i++){const p=i*4;pixels.data[p]=164;pixels.data[p+1]=131;pixels.data[p+2]=198;pixels.data[p+3]=mask[i]?255:0;}
  m.putImageData(pixels,0,0);ctx.globalAlpha=.42;ctx.imageSmoothingEnabled=false;ctx.drawImage(selection,0,0,w,h);ctx.globalAlpha=1;
  out.clearRect(0,0,w,h);out.globalCompositeOperation='source-over';out.drawImage(image,0,0);
  if(!holding){
   if(kind==='paint_hide'){for(let i=0;i<mask.length;i++)pixels.data[i*4+3]=mask[i]?0:255;m.putImageData(pixels,0,0);}
   out.globalCompositeOperation='destination-in';out.imageSmoothingEnabled=false;out.drawImage(selection,0,0,w,h);
   out.globalCompositeOperation='destination-over';out.fillStyle='#808080';out.fillRect(0,0,w,h);out.globalCompositeOperation='source-over';
  }
  const c=coverage(mask,source.image.width,source.image.height),visible=kind==='paint_keep'?c.selected:c.total-c.selected;
  $('paint-visible').textContent=`${pct(visible/c.total)} of source pixels visible`;
  let request=null;try{request=paintPlan(source,mask,kind).at(-1);}catch{}
  $('paint-preview-tag').textContent=paintPreviewLabel(last,request,holding);
  $('paint-preview-note').textContent=`${source.image.width} × ${source.image.height} original canvas · manual 256² selection · grey 128 fill. Preview only until explicitly tested.`;
 }
 function cursorAt(point){
  cursor=point;const canvas=$('paint-canvas'),ring=$('paint-cursor'),r=canvas.getBoundingClientRect(),well=canvas.parentElement.getBoundingClientRect();
  ring.hidden=false;ring.style.left=(r.left-well.left+point[0]/GRID*r.width)+'px';ring.style.top=(r.top-well.top+point[1]/GRID*r.height)+'px';ring.style.width=ring.style.height=(brush/GRID*r.width)+'px';
 }
 function point(event){const r=$('paint-canvas').getBoundingClientRect();if(!r.width||!r.height)return null;return [clamp((event.clientX-r.left)/r.width*GRID,0,GRID),clamp((event.clientY-r.top)/r.height*GRID,0,GRID)];}
 function rememberUndo(){undo.push(mask.slice());if(undo.length>24)undo.shift();}
 function change(next){mask=next;guideRevision++;save();schedule();refresh();}
 function stamp(from,to){change(stroke(mask,from,to,brush/2,!$('paint-erase').checked,source.image.width/source.image.height));}
 function refresh(){
  trigger.disabled=locked()||!state.photo;if(!root.open||!source)return;
  const disabled=locked();for(const node of root.querySelectorAll('[data-paint-kind],#paint-size,#paint-erase,#paint-clear,#paint-history,.lab-navigation button'))node.disabled=disabled||Boolean(drag);
  $('paint-undo').disabled=disabled||Boolean(drag)||!undo.length;
  $('paint-canvas').setAttribute('aria-disabled',String(disabled));$('paint-recover').hidden=!state.pending;$('paint-stop').hidden=!state.busy;
  $('paint-size-value').value=(brush/GRID*100).toFixed(1)+'% width';
  root.querySelectorAll('[data-paint-kind]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.paintKind===kind)));
  let plans=null;try{plans=paintPlan(source,mask,kind);}catch{}
  guidePlans=plans;
  const available=plans?planAvailability(plans,state.server):null,cost=available?.cost||0;
  const command=commandPlanState(plans,state.server.rows);
  $('paint-run').disabled=disabled||Boolean(drag)||!available?.allowed||command.blocked;
  $('paint-run').textContent=state.busy?'Request in progress…':command.phase==='failed'?'Recorded failure · see history':command.phase==='pending'?'Recover existing request':command.phase==='completed'?'Load completed painted input ↗':command.phase==='recorded'?'Review recorded attempts ↗':'Run painted input · A17 + B17 ↗';
  $('paint-cost').textContent=state.pending?'Recover the existing request before another Run.':state.busy?'Current plan in progress; no second Run.':available&&!available.allowed?available.reason:command.blocked&&plans?'Inspect the recorded attempt; no automatic retry.':plans?cost===0?'0 new inputs · saved A17 + B17 responses; no models run.':`${cost} new paired ${cost===1?'input':'inputs'} · A17 + B17 · local CPU · ${capacityLabel(state.server)}. Completed inputs are reused.`:'Paint part of the photo. Empty or full selections are not submitted.';
  const request=plans?.at(-1),matched=request?rows().find(r=>key(r.request)===key(request)):null;
  if(matched)last=matched;
  const display=last&&state.records.get(last.id)||last,signature=JSON.stringify([display?.id,display?.status,request?key(request):null]);
  root.dataset.measured=String(display?.status==='completed');
  $('paint-preview-tag').textContent=paintPreviewLabel(display,request,holding);
  if(signature!==resultKey){resultKey=signature;guideDisplayValid=false;try{$('paint-results').innerHTML=paintCards(display,control(),names(),request);guideDisplayValid=display?.status==='completed';}catch(error){$('paint-results').innerHTML=`<p role="alert">Recorded scores unavailable: ${esc(error.message)} No values were substituted.</p>`;}}
  // Keyboard and pointer edits share the result's exact-input status.
  if(state.busy)$('paint-status').textContent=executionActivity(state).title+'. Previous scores remain bound to their own input.';
  else if(state.pending)$('paint-status').textContent='Recover the exact accepted request before testing another draft.';
  else if(request&&command.blocked)$('paint-status').textContent='Inspect the recorded attempt; no automatic retry.';
  else if(matched?.status==='completed')$('paint-status').textContent=guideDisplayValid?'Recorded response for this exact painted input. Editing runs no model.':'Recorded scores unavailable. Inspect the stored attempt.';
  else if(command.phase==='completed')$('paint-status').textContent='Saved input available. Load its recorded response; no model will run.';
  else if(!request)$('paint-status').textContent='Paint part of the photograph. Empty or full selections are not submitted.';
  else if(display?.status==='completed')$('paint-status').textContent='Draft changed. Previous scores belong to the recorded mask, not this draft.';
  else $('paint-status').textContent='Manual shape ready. Run painted input to measure it, or keep editing.';
  $('paint-inspect').disabled=$('paint-scores').disabled=disabled||display?.status!=='completed';
  const history=rows(),fingerprint=history.map(r=>r.id+':'+r.status).join('|');
  if(fingerprint!==historyKey){historyKey=fingerprint;$('paint-history').innerHTML='<option value="">Choose an actual recorded input…</option>'+history.map(r=>`<option value="${esc(r.id)}">${r.request.kind==='paint_keep'?'Keep':'Hide'} · ${esc(r.status)} · ${esc(r.id.slice(0,8))}</option>`).join('');}
  $('paint-history').value=display?.id||'';
 }
 function restoreRow(id){
  if(locked())return;const row=rows().find(r=>r.id===id);if(!row)return;
  mask=decodeMask(row.request.mask);guideRevision++;kind=row.request.kind;last=row;undo=[];show(row);save();schedule();refresh();$('paint-status').textContent='Reopened the exact recorded mask and response. No model ran.';
 }
 function open(){
  if(locked()||!state.photo)return;const nextSource=structuredClone(current());if(state.photo.sha256!==nextSource.image.sha256)return;
  const saved=restorePaint(recallToolSession(state.toolSessions,'paint',nextSource,state.paintDraft),nextSource),nextMask=saved?.mask||emptyMask(),nextKind=saved?.kind||'paint_keep',nextBrush=saved?.brush||32;
  const status=stashToolSession(state,'paint',nextSource,paintSnapshot(nextSource,nextMask,nextKind,nextBrush));if(!status.ok){say?.(status.reason,true);return status;}
  source=nextSource;mask=nextMask;guideRevision++;guidePlans=null;guideDisplayValid=false;kind=nextKind;brush=nextBrush;undo=[];last=null;historyKey=resultKey='';
  root.innerHTML=paintMarkup();const scale=Math.min(1,1024/source.image.width,1024/source.image.height);
  for(const id of ['paint-canvas','paint-preview']){$(id).width=Math.round(source.image.width*scale);$(id).height=Math.round(source.image.height*scale);}
  $('paint-source-name').textContent=source.id;$('paint-size').value=brush;
  const selected=rows().find(r=>r.id===state.selected);if(selected)last=selected;
  if(!root.open)root.showModal();root.scrollTop=0;bind();save();schedule();refresh();$('paint-canvas').focus();
 }
 function bind(){
  const canvas=$('paint-canvas');
  $('paint-close').onclick=close;
  root.querySelectorAll('[data-paint-kind]').forEach(button=>button.onclick=()=>{if(locked()||drag)return;kind=button.dataset.paintKind;holding=false;save();schedule();refresh();});
  $('paint-size').oninput=e=>{brush=Number(e.target.value);save();cursorAt(cursor);refresh();};
  $('paint-clear').onclick=()=>{if(locked()||drag)return;rememberUndo();change(emptyMask());};
  $('paint-undo').onclick=()=>{if(locked()||drag||!undo.length)return;change(undo.pop());};
  canvas.onpointerdown=event=>{if(locked()||event.button!==0)return;const p=point(event);if(!p)return;rememberUndo();drag={point:p,id:event.pointerId};canvas.setPointerCapture(event.pointerId);cursorAt(p);stamp(p,p);};
  canvas.onpointermove=event=>{const p=point(event);if(!p)return;cursorAt(p);if(drag&&drag.id===event.pointerId){stamp(drag.point,p);drag.point=p;}};
  canvas.onpointerup=event=>{if(!drag||drag.id!==event.pointerId)return;const p=point(event);if(p)stamp(drag.point,p);drag=null;save();refresh();};
  canvas.onpointercancel=()=>{if(!drag)return;drag=null;if(undo.length)change(undo.pop());refresh();};
  canvas.onpointerleave=()=>{if(!drag)$('paint-cursor').hidden=true;};
  canvas.onkeydown=event=>{
   if(locked()||drag)return;
   if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='z'){event.preventDefault();$('paint-undo').click();return;}
   const dx=event.key==='ArrowLeft'?-6:event.key==='ArrowRight'?6:0,dy=event.key==='ArrowUp'?-6:event.key==='ArrowDown'?6:0;
   if(dx||dy){event.preventDefault();cursorAt([clamp(cursor[0]+dx,0,GRID),clamp(cursor[1]+dy,0,GRID)]);}
   if(event.code==='Space'){event.preventDefault();rememberUndo();stamp(cursor,cursor);}
  };
  const hold=$('paint-hold'),setHolding=value=>{holding=value;hold.setAttribute('aria-pressed',String(value));schedule();};
  hold.onpointerdown=event=>{hold.setPointerCapture(event.pointerId);setHolding(true);};hold.onpointerup=hold.onpointercancel=()=>setHolding(false);
  hold.onkeydown=e=>{if([' ','Enter'].includes(e.key)){e.preventDefault();setHolding(true);}};hold.onkeyup=e=>{if([' ','Enter'].includes(e.key)){e.preventDefault();setHolding(false);}};hold.onblur=()=>setHolding(false);
  $('paint-run').onclick=async()=>{if(locked()||drag)return;let plans;try{plans=paintPlan(source,mask,kind);const available=planAvailability(plans,state.server);if(!available.allowed)throw new Error(available.reason);}catch(error){$('paint-status').textContent=error.message;return;}save();await execute('paint',null,plans);if(root.open){refresh();$('paint-status').textContent=state.pending?'Recover the exact accepted request before testing another draft.':rows().some(r=>key(r.request)===key(plans.at(-1))&&r.status==='completed')?'Both responses received. Edit the shape, or switch Keep / Hide.':'This input did not complete. Its attempt remains in the full trail.';}};
  $('paint-recover').onclick=recover;$('paint-stop').onclick=()=>{state.stop=true;$('paint-status').textContent='Finishing the accepted pair, then stopping the rest of the plan.';};
  $('paint-history').onchange=e=>restoreRow(e.target.value);
  $('paint-inspect').onclick=()=>{if(locked()||last?.status!=='completed')return;show(last);inspect('inputs');};
  $('paint-scores').onclick=()=>{if(locked()||last?.status!=='completed')return;show(last);inspect('scores');};
 }
 trigger.onclick=open;
 function close(){if(drag){drag=null;if(undo.length)mask=undo.pop();save();}if(root.open)root.close();}
 root.addEventListener('cancel',()=>{if(drag){drag=null;if(undo.length)mask=undo.pop();save();}});
 root.addEventListener('close',()=>{if(root.open)return;if(frame){cancelAnimationFrame(frame);frame=0;}holding=false;drag=null;const row=last?(state.records.get(last.id)||last):null;if(guideDisplayValid&&row?.status==='completed')show(row);trigger.focus();});
 function getNextAction(){
  const row=last?(state.records.get(last.id)||last):null,request=guidePlans?.at(-1),exact=row&&request&&key(row.request)===key(request);
  const button=$('paint-run'),recovery=$('paint-recover');
  return workshopNextAction(state,source,'paint',{plans:guidePlans,current:row,displayed:guideDisplayValid,
   mode:holding?'original':'paint',gesture:Boolean(drag),selection:[kind,brush,cursor,holding,guideRevision,Boolean($('paint-erase')?.checked)],
   issue:exact&&row.status==='completed'&&!guideDisplayValid?'receipt':null,
   runEnabled:root.open&&Boolean(button)&&!button.disabled&&!button.hidden,
   recoverAvailable:root.open&&Boolean(recovery)&&!recovery.hidden&&!recovery.disabled});
 }
 return {open,close,refresh,restoreRow,getNextAction,stash:()=>root.open?save():{ok:true}};
}
