import {collectionView,investigationView,practiceView,cropBox,pointerBox} from './evidence-view.mjs';
import {escape as e} from './view.mjs';
export function practiceReveal(record){
 if(!record?.reveal)return null;
 return {answer:record.unsure?'unsure':record.guess,item:{...record.reveal,id:record.item_id||record.reveal.id,dataset_label:record.reveal.dataset_label||record.reveal.label_id}};
}
export function referenceCards(record){return Array.isArray(record?.cards)?record.cards:[];}
export function runPayload(itemId,model,box,investigationId,commandId){
 if(box&&!investigationId)throw new Error('Analyze the original with this model before comparing a crop.');
 return {command_id:commandId,item_id:itemId,model_id:model,box,...(investigationId?{investigation_id:investigationId}:{})};
}
export function createEvidenceWorkspace({api,main,notice,navigate,isActive=()=>true}){
 const state={page:'collection',data:null,query:'',filter:'all',offset:0,item:null,model:'compact',box:[.2,.2,.8,.8],references:[],runs:[],busy:false,challenge:null,reveal:null,practiceHistory:[],investigations:new Map(),request:0,activeRun:null,note:'',review:null};
 const post=(path,body={})=>api(path,{method:'POST',body});
 const enc=encodeURIComponent, base='/api/evidence';
 function busyError(error){notice(error.message||'Could not complete this action. Saved evidence is retained.',true);}
 function remember(){
  if(state.page!=='investigate')return;
  const form=main.querySelector('#evidence-review');
  if(form){state.note=form.elements.note.value;state.review=form.elements.status.value;}
 }
 function render(){
  if(!isActive())return;
  main.classList.add('evidence-workspace');
  if(state.page==='practice')main.innerHTML=practiceView(state.challenge,state.reveal,state.practiceHistory);
  else if(state.page==='investigate'&&state.item){
   main.innerHTML=investigationView({...state.item,review_status:state.review||state.item.review_status},state);
   main.querySelector('#evidence-review').elements.note.value=state.note;
   syncCrop();
   main.querySelector('#lens-original').addEventListener('load',()=>{try{syncCrop();}catch{}},{once:true});
  }else if(state.data)main.innerHTML=collectionView(state.data,state);
  else main.innerHTML='<section class="lens-empty" role="status"><p class="eyebrow">EVIDENCE LENS</p><h1>Opening the existing collection…</h1><p>Reading local metadata. No model is loaded.</p></section>';
 }
 async function loadCollection(request=++state.request){
  const params=new URLSearchParams({q:state.query,offset:String(state.offset),limit:'24'});
  if(state.filter==='model_disagreement')params.set('disagreement','1');
  if(state.filter==='missing_predictions')params.set('missing_predictions','1');
  if(state.filter==='crop_sensitive')params.set('crop_sensitive','1');
  if(['pending','reviewed','needs_expert'].includes(state.filter))params.set('review_status',state.filter);
  const data=await api(base+'/collection?'+params);
  if(request!==state.request)return;
  state.data=data;render();
 }
 async function detail(id){
  const data=await api(base+'/items/'+enc(id));
  state.item=data;
  state.runs=(data.runs||[]).map(normalizeRun);
  const live=state.runs.find(r=>['queued','running'].includes(r.status));
  if(live){state.activeRun=live.id;state.busy=true;}
  for(const r of state.runs)if(!r.crop&&r.investigation_id&&r.status==='completed')state.investigations.set(id+':'+r.model,r.investigation_id);
  try{const refs=await api(base+'/items/'+enc(id)+'/references');state.references=referenceCards(refs);state.referenceMessage=refs.message||(refs.status==='unavailable'?'Analyze the original to retrieve source-training examples.':null);}
  catch{state.references=[];state.referenceMessage='References unavailable. Original records remain available.';}
 }
 function normalizeRun(r){return {...r,model:r.model_id||r.model,crop:r.box??r.crop??null};}
 async function open(id){
  remember();const request=++state.request;state.note='';state.review=null;state.references=[];state.runs=[];state.box=[.2,.2,.8,.8];
  await detail(id);if(request!==state.request||!isActive())return;
  state.page='investigate';navigate('investigate');render();main.focus();
 }
 async function enter(page){
  remember();state.page=page;const request=++state.request;
  if(page==='collection'||page==='review'){
   state.filter=page==='review'?'pending':'all';state.offset=0;state.data=null;render();
   try{await loadCollection(request);}catch(error){
    if(request!==state.request||!isActive())return;
    main.innerHTML='<section class="lens-empty"><h1>Collection unavailable</h1><p>'+e(error.message)+'</p><p>Existing case records are still available under Saved cases. No images were imported or changed.</p></section>';throw error;
   }
  }else{if(page==='practice'){
   const history=await api(base+'/practice');if(request!==state.request||!isActive())return;
   state.practiceHistory=history.attempts||[];state.challenge=null;state.reveal=null;
  }render();}
 }
 async function startPractice(){
  const request=++state.request;
  const challenge=await post(base+'/practice',{});
  if(request!==state.request||!isActive())return;
  state.challenge=challenge;state.reveal=null;state.page='practice';navigate('practice');render();main.focus();
 }
 async function run(box){
  remember();if(state.busy)throw Error('An investigation is already running. Wait for its result.');
  const model=main.querySelector('#evidence-model')?.value||state.model;state.model=model;
  const key=state.item.id+':'+model;
  const body=runPayload(state.item.id,model,box,box?state.investigations.get(key):null,crypto.randomUUID());
  const result=await post(base+'/runs',body);
  if(result.investigation_id)state.investigations.set(key,result.investigation_id);
  state.activeRun=result.id;state.busy=true;state.runs.push(normalizeRun({...result,...body}));render();
  notice('Local analysis started. Original research records stay unchanged.');
 }
 function syncCrop(){
  const form=main.querySelector('#evidence-crop');if(!form)return;
  const box=cropBox(Object.fromEntries(new FormData(form)));state.box=box;
  const overlay=main.querySelector('#lens-crop-overlay');
  Object.assign(overlay.style,{left:box[0]*100+'%',top:box[1]*100+'%',width:(box[2]-box[0])*100+'%',height:(box[3]-box[1])*100+'%'});
  const original=main.querySelector('#lens-original'),preview=main.querySelector('#lens-selected-preview'),image=preview?.querySelector('img');
  if(preview&&image){
   const dx=box[2]-box[0],dy=box[3]-box[1];
   if(original.naturalWidth&&original.naturalHeight){const ratio=dx*original.naturalWidth/(dy*original.naturalHeight);preview.style.aspectRatio=String(ratio);preview.style.width=Math.min(100,130*ratio)+'px';}
   Object.assign(image.style,{width:100/dx+'%',height:100/dy+'%',left:-box[0]*100/dx+'%',top:-box[1]*100/dy+'%'});
  }
 }
 let actionBusy=false,polling=false;
 main.addEventListener('click',async event=>{
  const button=event.target.closest('[data-evidence]');
  if(!button||button.disabled||actionBusy)return;
  actionBusy=true;button.disabled=true;
  try{
   const action=button.dataset.evidence;
   if(action==='open')await open(button.dataset.id);
   if(action==='back'||action==='clear'){state.query='';navigate('collection');await enter('collection');}
   if(action==='practice'){navigate('practice');await enter('practice');}
   if(action==='practice-start')await startPractice();
   if(action==='practice-open'){
    const previous=state.practiceHistory.find(h=>h.id===button.dataset.id);
    if(!previous)throw Error('Practice record unavailable. Reopen Practice.');
    state.challenge=previous;state.reveal=practiceReveal(previous);render();main.focus();
   }
   if(action==='previous'||action==='next'){state.offset=Math.max(0,state.offset+(action==='next'?24:-24));await loadCollection();main.focus();}
   if(action==='original')await run(null);
   if(action==='references'){
    remember();const refs=await api(base+'/items/'+enc(state.item.id)+'/references');state.references=referenceCards(refs);
    state.referenceMessage=refs.message||'Analyze the original to retrieve source-training examples.';render();
    if(!state.references.length)notice(state.referenceMessage);
   }
   if(action==='export'){
    const record=await api(base+'/items/'+enc(state.item.id)+'/export');
    const blob=new Blob([JSON.stringify(record,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob);
    const link=document.createElement('a');link.href=url;link.download='leaflab-review-'+state.item.id+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    notice('Review report downloaded. Review its notes before sharing.');
   }
  }catch(error){busyError(error);}finally{actionBusy=false;button.disabled=false;}
 });
 main.addEventListener('submit',async event=>{
  const form=event.target;
  if(!['evidence-search','evidence-review','evidence-crop','evidence-answer'].includes(form.id))return;
  event.preventDefault();if(actionBusy)return;actionBusy=true;
  const button=form.querySelector('[type=submit]');button.disabled=true;
  try{
   const values=Object.fromEntries(new FormData(form));
   if(form.id==='evidence-search'){state.query=values.query;state.filter=values.filter;state.offset=0;await loadCollection();}
   if(form.id==='evidence-review'){
    remember();await post(base+'/reviews',{item_id:state.item.id,status:values.status});
    if(values.note.trim())await post(base+'/notes',{item_id:state.item.id,note:values.note});
    state.note='';await detail(state.item.id);render();notice('Review saved. Original labels and predictions were not changed.');
   }
   if(form.id==='evidence-crop'){syncCrop();await run(state.box);}
   if(form.id==='evidence-answer'){
    const answer=await post(base+'/practice/'+enc(state.challenge.id)+'/answer',{answer:values.answer});
    state.reveal=practiceReveal(answer);render();notice('Answer recorded before the reveal.');
   }
  }catch(error){busyError(error);}finally{actionBusy=false;button.disabled=false;}
 });
 function changed(event){
  if(event.target.closest('#evidence-crop')&&event.target.id!=='evidence-model')try{syncCrop();}catch{/* Submission gives the validation message. */}
  if(event.target.id==='evidence-model')state.model=event.target.value;
 }
 main.addEventListener('input',changed);
 main.addEventListener('change',changed);
 let drag=null;
 main.addEventListener('pointerdown',event=>{
  const stage=event.target.closest('#lens-crop-stage');if(!stage||event.button!==0)return;
  drag={start:{x:event.clientX,y:event.clientY},rect:stage.getBoundingClientRect(),stage,id:event.pointerId};
  stage.setPointerCapture(event.pointerId);event.preventDefault();
 });
 main.addEventListener('pointermove',event=>{
  if(!drag||drag.id!==event.pointerId)return;
  const box=pointerBox(drag.start,{x:event.clientX,y:event.clientY},drag.rect);
  const form=main.querySelector('#evidence-crop');if(!form)return;
  ['left','top','right','bottom'].forEach((key,i)=>form.elements[key].value=(box[i]*100).toFixed(1));
  try{syncCrop();}catch{/* Ignore a zero-size rectangle until the pointer moves. */}
 });
 const release=()=>{drag=null;};main.addEventListener('pointerup',release);main.addEventListener('pointercancel',release);
 async function tick(){
  if(!state.activeRun||polling)return;polling=true;
  try{
   const row=normalizeRun(await api(base+'/runs/'+enc(state.activeRun)));
   state.runs=state.runs.map(r=>r.id===row.id?row:r);
   if(!['queued','running'].includes(row.status)){
    state.activeRun=null;state.busy=false;remember();
    if(isActive()&&state.item&&state.page==='investigate'){await detail(state.item.id);render();}
    notice(row.status==='completed'?'Investigation saved. Compare the original and crop history.':'Investigation did not complete. The recorded attempt is retained.',row.status!=='completed');
   }
  }catch{/* No blind retry of a creation request; next interaction exposes lost connection. */}
  finally{polling=false;}
 }
 return {enter,open,render,tick,state,leave(){remember();state.request++;state.page=null;}};
}
