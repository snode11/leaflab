import {IDENTITY,SCATTER,tileOrder,swapTiles,tileGeometry,tilePlan,tileSnapshot,restoreTiles,tileComparison,loadTileControl} from './workshop-tiles-model.mjs';
import {labNavigation,recallToolSession,stashToolSession} from './workshop-navigation.mjs';
import {key,planAvailability,escape as esc} from './workshop-model.mjs';
import {commandPlanState,executionActivity,workshopNextAction} from './workshop-execution.mjs';
import {capacityLabel} from './workshop-capacity.mjs';
const pct=p=>(p*100).toFixed(2)+'%';
export function tileMarkup(order=IDENTITY){const arranged=tileOrder(order);return `<header class="tile-header"><div><p class="eyebrow">TILE LAB / SAME PIXELS · DIFFERENT ARRANGEMENT</p><h2 id="tile-title">Can you disrupt the answer?</h2><p>Drag two pieces to swap them. Then test the layout with both frozen students.</p></div><button id="tile-close">Close ×</button></header>${labNavigation('tiles')}
<div class="tile-layout"><section class="tile-workspace"><div class="tile-bar"><strong id="tile-draft-tag">Draft layout · no model answer</strong><div><button id="tile-undo">Undo ↶</button><button id="tile-restore">Restore whole</button><button id="tile-scatter">Scatter ↔</button></div></div><div class="tile-command"><div><p id="tile-status" role="status" aria-live="polite">Move a piece. Make a layout the model has not seen.</p><p id="tile-cost"></p></div><button id="tile-recover" hidden>Recover existing request</button><button id="tile-stop" hidden>Stop after this pair</button><button id="tile-run" class="primary" aria-describedby="tile-cost" disabled>Test this layout ↗</button></div><div id="tile-grid" role="group" aria-label="Arrange nine source image tiles" aria-describedby="tile-help">${IDENTITY.map(i=>{const slot=arranged.indexOf(i);return `<button type="button" data-origin="${i}" data-tile-slot="${slot}" style="transform:translate(${slot%3*100}%,${Math.floor(slot/3)*100}%)" aria-label="Source tile ${i+1} in position ${slot+1}"><canvas></canvas><span>${i+1}</span></button>`;}).join('')}</div><p id="tile-help">Drag a tile onto another, or click two pieces. Arrows move focus · Enter selects. No model runs while you arrange.</p><p id="tile-geometry" class="tile-geometry"></p></section>
<aside class="tile-response"><div class="tile-control"><canvas id="tile-intact" aria-label="Intact grid-ready source control preview"></canvas><div><strong>Intact grid control</strong><p id="tile-control-status">Separate measurement required.</p><span>Same pixels, before rearrangement.</span></div></div><div id="tile-results"></div></aside></div>
<footer class="tile-footer"><p><strong>Layout sensitivity—not a new accuracy test.</strong> Raw, uncalibrated 102-class scores. Rearranged-image truth is unknown.</p><label>Saved layouts<select id="tile-history"><option value="">Choose a measured layout…</option></select></label><button id="tile-inspect" disabled>Actual inputs ↗</button><button id="tile-scores" disabled>All 102 scores ↗</button><button data-lab="reel">Follow in Response Reel →</button></footer>`;}

export function tileReadout(row,control,names,draft,tracked=null){
 if(!row)return '<div class="tile-empty"><span>THE TWO ACTUAL ANSWERS</span><h3>Make a change.<br>Test its effect.</h3><p>No measured layout yet. Drafts have no prediction.</p></div>';
 if(row.status!=='completed')return `<div class="tile-empty" role="status"><h3>${row.status==='failed'?'This layout failed.':'This layout is not complete.'}</h3><p>${esc(row.error||'The exact request remains owned. No answer was substituted.')}</p></div>`;
 let comparison;try{comparison=tileComparison(row,control,tracked??control?.result?.models?.B?.prediction?.class_id);}catch(error){return `<p role="status">${esc(error.message)} The measured receipt is preserved.</p>`;}
 const matched=draft&&key(draft)===key(row.request),classId=tracked??control.result.models.B.prediction.class_id;
 return `<div class="tile-measured"><strong>${matched?'Measured layout · response received':'Previous measured layout · not this draft'}</strong><span>input ${esc((row.input_sha256||row.id||'').slice(0,12))}</span>${row.id?`<img src="/workshop/inputs/${esc(row.id)}" alt="Exact submitted tile arrangement">`:''}</div>${['A','B'].map(arm=>{const p=comparison[arm];return `<article class="tile-answer ${arm.toLowerCase()}"><div><small>${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'} TEACHING</small><h3>${esc(names[p.winner])}</h3><strong>${pct(p.score)}</strong><span>uncalibrated top-class score</span></div><div class="tile-class-change"><span>Track ${esc(names[classId])}</span><b>${p.delta>=0?'+':''}${p.delta.toFixed(2)} pp</b><div class="tile-rule"><i style="width:${p.tracked*100}%"></i><em style="left:${p.baseline*100}%"></em></div><p>${pct(p.baseline)} intact → ${pct(p.tracked)} layout</p></div></article>`;}).join('')}`;
}

/** Draft/display only. The parent retains all native admission/custody ownership. */
export function connectTiles({state,current,names,photo,execute,recover,remember,show,inspect,say}){
 const root=document.querySelector('#tile-lab'),trigger=document.querySelector('#open-tiles');
 let source=null,order=[...IDENTITY],undo=[],picked=null,drag=null,last=null,historyKey='',cardsKey='',ignoreClick=0,pixelGeneration=0,pixelId='',pixelLoading=false,pixelError='',controlPixels=null;
 let guidePlans=null,guideDisplayValid=false;
 const $=id=>root.querySelector('#'+id),locked=()=>state.hydrating||state.picking||state.busy||Boolean(state.pending);
 const rows=()=>[...state.records.values()].filter(r=>r.request.kind==='tiles'&&r.request.case_id===source?.id&&r.source_sha256===source?.image.sha256);
 const baseline=()=>rows().find(r=>r.status==='completed'&&r.request.order.every((v,i)=>v===i));
 const draft=()=>tilePlan(source,order).at(-1);
 function drawSource(image){
  const geometry=tileGeometry(source),[tw,th]=geometry.tileSize;
  for(const button of root.querySelectorAll('[data-origin]')){const i=Number(button.dataset.origin),c=button.querySelector('canvas');c.width=tw;c.height=th;c.getContext('2d').drawImage(image,i%3*tw,Math.floor(i/3)*th,tw,th,0,0,tw,th);}
  const c=$('tile-intact');[c.width,c.height]=geometry.size;c.getContext('2d').drawImage(image,0,0,...geometry.size,0,0,...geometry.size);
 }
 async function ensureControlPixels(control){
  if(!control||pixelId===control.id)return;
  const generation=++pixelGeneration,selectedSource=structuredClone(source);pixelId=control.id;pixelLoading=true;pixelError='';controlPixels=null;
  try{
   const image=await loadTileControl(selectedSource,control,{
    async decode(url){const image=new Image();image.src=url;await image.decode();return image;},
    rgb(image){const canvas=document.createElement('canvas');canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);const data=ctx.getImageData(0,0,canvas.width,canvas.height).data,result=new Uint8Array(canvas.width*canvas.height*3);for(let i=0,j=0;i<data.length;i+=4){result[j++]=data[i];result[j++]=data[i+1];result[j++]=data[i+2];}return result;},
    async hash(rgb){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',rgb)),v=>v.toString(16).padStart(2,'0')).join('');}
   });
   if(generation!==pixelGeneration||!root.open||source?.id!==selectedSource.id||source.image.sha256!==selectedSource.image.sha256)return;
   controlPixels=image;drawSource(image);root.dataset.gridVerified='true';
  }catch(error){if(generation===pixelGeneration&&root.open){pixelError=error.message;root.dataset.gridVerified='false';}}
  finally{if(generation===pixelGeneration&&root.open){pixelLoading=false;refresh();}}
 }
 function save(){if(!source)return {ok:true};const status=stashToolSession(state,'tiles',source,tileSnapshot(source,order));if(status.ok)remember();else{if(root.open)$('tile-status').textContent=status.reason;say?.(status.reason,true);}return status;}
 function arrange(){
  if(!source||!root.open)return;
  for(const button of $('tile-grid').querySelectorAll('[data-origin]')){
   const origin=Number(button.dataset.origin),slot=order.indexOf(origin);button.dataset.tileSlot=String(slot);
   button.style.transform=`translate(${slot%3*100}%,${Math.floor(slot/3)*100}%)`;
   button.classList.toggle('is-picked',picked===slot);button.setAttribute('aria-pressed',String(picked===slot));
   button.setAttribute('aria-label',`Source tile ${origin+1} in position ${slot+1}`);
  }
 }
 function change(next,keepUndo=true){if(keepUndo){undo.push([...order]);if(undo.length>32)undo.shift();}order=tileOrder(next);picked=null;save();arrange();refresh();$('tile-status').textContent='Draft rearranged. Test this exact layout to receive an answer.';}
 function refresh(){
  trigger.disabled=locked()||!state.photo;if(!root.open||!source)return;
  const disabled=locked()||Boolean(drag),p=tilePlan(source,order),available=planAvailability(p,state.server),request=p.at(-1);
  guidePlans=p;
  for(const node of root.querySelectorAll('.lab-navigation button,[data-origin],#tile-scatter,#tile-restore,#tile-history,.tile-footer [data-lab]'))node.disabled=disabled;
  const command=commandPlanState(p,state.server.rows);
  $('tile-undo').disabled=disabled||!undo.length;$('tile-run').disabled=disabled||!available.allowed||command.blocked;
  $('tile-run').textContent=state.busy?'Request in progress…':command.phase==='failed'?'Recorded failure · see history':command.phase==='pending'?'Recover existing request':command.phase==='completed'?'Load completed layout ↗':command.phase==='recorded'?'Review recorded attempts ↗':'Run layout · A17 + B17 ↗';
  $('tile-cost').textContent=state.pending?'Recover the existing request before another Run.':state.busy?'Current plan in progress; no second Run.':!available.allowed?available.reason:command.blocked?'Inspect the recorded attempt; no automatic retry.':available.cost===0?'0 new inputs · saved A17 + B17 responses; no models run.':`${available.cost} new paired ${available.cost===1?'input':'inputs'} · A17 + B17 · local CPU · ${capacityLabel(state.server)}. Completed inputs are reused.`;
  $('tile-recover').hidden=!state.pending;$('tile-stop').hidden=!state.busy;
  const exact=rows().find(row=>key(row.request)===key(request));if(exact)last=exact;
  const row=last?state.records.get(last.id)||last:null,control=baseline(),matched=row?.status==='completed'&&key(row.request)===key(request);
  if(control)void ensureControlPixels(control);
  if(control&&!controlPixels)$('tile-run').disabled=true;
  $('tile-draft-tag').textContent=pixelLoading?'Loading exact grid pixels…':pixelError?'Exact grid pixels unavailable':matched&&controlPixels?'Measured layout · exact saved pixels':state.busy?executionActivity(state).title:'Draft layout · no model answer';
  if(state.busy)$('tile-status').textContent=executionActivity(state).title+'. Previous scores remain bound to their own input.';
  $('tile-control-status').textContent=pixelError?'Recorded control pixels unavailable.':controlPixels?'Exact intact-grid PNG verified.':control?'Loading the exact native control PNG.':'Intact-grid measurement will run first.';
  if(pixelError)$('tile-cost').textContent=pixelError;
  const signature=JSON.stringify([row?.id,row?.status,control?.id,key(request)]);
  guideDisplayValid=false;if(matched&&controlPixels){try{tileComparison(row,control,source.reference?.class_id??control?.result?.models?.B?.prediction?.class_id);guideDisplayValid=true;}catch{}}
  if(signature!==cardsKey){cardsKey=signature;$('tile-results').innerHTML=tileReadout(row,control,names(),request,source.reference?.class_id??null);}
  $('tile-inspect').disabled=$('tile-scores').disabled=disabled||row?.status!=='completed';
  const list=rows(),fingerprint=list.map(row=>row.id+row.status).join('|');
  if(fingerprint!==historyKey){historyKey=fingerprint;$('tile-history').innerHTML='<option value="">Choose a measured layout…</option>'+list.map(row=>`<option value="${row.id}">${row.request.order.every((n,i)=>n===i)?'Intact grid':'Rearranged'} · ${esc(row.status)} · ${row.id.slice(0,8)}</option>`).join('');}
  $('tile-history').value=row?.id||'';
 }
 function cleanDrag(){if(drag){drag.node.style.translate='';drag.node.classList.remove('is-dragging');}drag=null;root.querySelectorAll('.is-target').forEach(n=>n.classList.remove('is-target'));}
 function slotAt(x,y){const r=$('tile-grid').getBoundingClientRect();if(x<r.left||x>=r.right||y<r.top||y>=r.bottom)return null;return Math.floor((y-r.top)/r.height*3)*3+Math.floor((x-r.left)/r.width*3);}
 function restoreRow(id){
  if(locked())return;const row=rows().find(r=>r.id===id);if(!row)return;
  try{order=tileOrder(row.request.order);undo=[];picked=null;last=row;show(row);save();arrange();refresh();$('tile-status').textContent='Reopened the exact accepted tile order and response. No model ran.';}catch(error){$('tile-status').textContent=error.message;}
 }
 function close(){cleanDrag();picked=null;pixelGeneration++;if(root.open){save();root.close();}}
 function open(){
  if(locked()||!state.photo)return;
  try{const nextSource=structuredClone(current());if(state.photo.sha256!==nextSource.image.sha256)return;const geometry=tileGeometry(nextSource),nextOrder=restoreTiles(recallToolSession(state.toolSessions,'tiles',nextSource,state.tileDraft),nextSource)||[...IDENTITY];
   const status=stashToolSession(state,'tiles',nextSource,tileSnapshot(nextSource,nextOrder));if(!status.ok){say?.(status.reason,true);return status;}
   source=nextSource;order=nextOrder;undo=[];picked=null;last=null;historyKey=cardsKey='';pixelGeneration++;pixelId='';pixelLoading=false;pixelError='';controlPixels=null;root.dataset.gridVerified='false';
   root.innerHTML=tileMarkup(order);root.style.setProperty('--tile-aspect',String(geometry.size[0]/geometry.size[1]));
   const [tw,th]=geometry.tileSize;drawSource(photo());
   $('tile-geometry').textContent=`${geometry.size.join(' × ')} grid · ${tw} × ${th} exact-pixel tiles · omit ${geometry.omitted[0]} right / ${geometry.omitted[1]} bottom edge pixels. No resizing. Whole-photo label is not verified rearranged-image truth.`;
   last=rows().find(r=>r.id===state.selected)||null;if(!root.open)root.showModal();root.scrollTop=0;bind();save();arrange();refresh();root.querySelector('[data-tile-slot="0"]').focus();
  }catch(error){source=null;say?.(error.message+' Existing tools remain available.',true);}
 }
 function bind(){
  const grid=$('tile-grid');$('tile-close').onclick=close;
  grid.onpointerdown=event=>{const node=event.target.closest('[data-origin]');if(!node||locked()||event.button!==0)return;drag={node,slot:Number(node.dataset.tileSlot),x:event.clientX,y:event.clientY,id:event.pointerId,moved:false};node.setPointerCapture(event.pointerId);};
  grid.onpointermove=event=>{if(!drag||event.pointerId!==drag.id)return;const dx=event.clientX-drag.x,dy=event.clientY-drag.y;if(Math.hypot(dx,dy)>5)drag.moved=true;if(!drag.moved)return;drag.node.classList.add('is-dragging');drag.node.style.translate=`${dx}px ${dy}px`;grid.querySelectorAll('.is-target').forEach(n=>n.classList.remove('is-target'));const slot=slotAt(event.clientX,event.clientY);if(slot!==null&&slot!==drag.slot)grid.querySelector(`[data-tile-slot="${slot}"]`)?.classList.add('is-target');};
  grid.onpointerup=event=>{if(!drag||event.pointerId!==drag.id)return;const {slot,moved}=drag,to=slotAt(event.clientX,event.clientY);cleanDrag();if(moved){ignoreClick=performance.now()+300;if(to!==null&&to!==slot)change(swapTiles(order,slot,to));}refresh();};
  grid.onpointercancel=()=>{cleanDrag();refresh();};
  grid.onclick=event=>{const node=event.target.closest('[data-origin]');if(!node||locked()||drag||performance.now()<ignoreClick)return;const slot=Number(node.dataset.tileSlot);if(picked===null){picked=slot;arrange();$('tile-status').textContent='Piece selected. Choose another piece to swap.';}else if(picked===slot){picked=null;arrange();}else{change(swapTiles(order,picked,slot));}};
  grid.onkeydown=event=>{const node=event.target.closest('[data-origin]');if(!node||locked()||drag)return;const slot=Number(node.dataset.tileSlot),offset={ArrowLeft:-1,ArrowRight:1,ArrowUp:-3,ArrowDown:3}[event.key];if(offset){event.preventDefault();grid.querySelector(`[data-tile-slot="${Math.max(0,Math.min(8,slot+offset))}"]`)?.focus();}if(event.key==='Escape'){event.preventDefault();event.stopPropagation();picked=null;arrange();}};
  $('tile-undo').onclick=()=>{if(!locked()&&!drag&&undo.length)change(undo.pop(),false);};
  $('tile-restore').onclick=()=>{if(!locked()&&!drag)change([...IDENTITY]);};
  $('tile-scatter').onclick=()=>{if(!locked()&&!drag)change([...SCATTER]);};
  $('tile-run').onclick=async()=>{if(locked()||drag)return;const declared=tilePlan(source,order);save();await execute('tiles',null,declared);if(root.open){refresh();$('tile-status').textContent=state.pending?'Recover the existing request before another layout.':'Actual responses retained. Move another piece, or follow this layout in Response Reel.';}};
  $('tile-recover').onclick=recover;$('tile-stop').onclick=()=>{state.stop=true;$('tile-status').textContent='Finishing this accepted pair, then stopping the plan.';};
  $('tile-history').onchange=event=>restoreRow(event.target.value);
  for(const [id,kind]of[['tile-inspect','inputs'],['tile-scores','scores']])$(id).onclick=()=>{if(!locked()&&last?.status==='completed'){show(last);inspect(kind);}};
 }
 root.addEventListener('cancel',()=>{cleanDrag();picked=null;pixelGeneration++;save();});
 root.addEventListener('close',()=>{
  if(root.open)return;const row=last?(state.records.get(last.id)||last):null,control=baseline();let displayed=false;
  try{tileComparison(row,control,source?.reference?.class_id??control?.result?.models?.B?.prediction?.class_id);displayed=true;}catch{}
  if(displayed)show(row);trigger.focus();
 });trigger.onclick=open;
 function getNextAction(){
  const row=last?(state.records.get(last.id)||last):null,exact=row&&guidePlans&&key(row.request)===key(guidePlans.at(-1));
  const button=$('tile-run'),recovery=$('tile-recover');
  return workshopNextAction(state,source,'tiles',{plans:guidePlans,current:row,displayed:guideDisplayValid,
   gesture:Boolean(drag)||picked!==null,editHint:'Drop the dragged tile, or select the second tile to finish the swap. No model runs while arranging.',
   loading:pixelLoading?'pixels':null,issue:pixelError?'pixels':exact&&row.status==='completed'&&!guideDisplayValid&&!pixelLoading?'receipt':null,
   selection:[order,picked,Boolean(drag),pixelGeneration,Boolean(controlPixels)],
   runEnabled:root.open&&Boolean(button)&&!button.disabled&&!button.hidden,
   recoverAvailable:root.open&&Boolean(recovery)&&!recovery.hidden&&!recovery.disabled});
 }
 return {open,close,refresh,restoreRow,getNextAction,stash:()=>root.open?save():{ok:true},notify(message){if(root.open)$('tile-status').textContent=message;}};
}
