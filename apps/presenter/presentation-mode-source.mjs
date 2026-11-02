/* Additive entry for the isolated saved presentation. No result or transport API. */
import {METHOD_LABELS,stopAt,adjacentStop,renderPresentationTrail} from './presentation-trail.mjs';

const cancelled=()=>new Error('Presentation transition cancelled. Existing results remain retained.');
const evidenceObservers=new WeakMap();

/** UI-only compatibility for the immutable saved packet's older inspector.
 * New source has this behavior already. No scores, records or model API change.
 */
export function installLegacyTenViewUsage(Instrument){
 const proto=Instrument?.prototype;if(!proto||typeof proto.nextAction==='function'||proto.clearUsageInstalled)return false;
 const modes=['overview','detail','fused'],labels={overview:'Whole',detail:'Nine details',fused:'Together'},render=proto.render,bind=proto.bind,setMode=proto.setMode;
 proto.clearUsageInstalled=true;proto.nextAction=function(){return `Click photo → ${labels[modes[(modes.indexOf(this.mode)+1)%3]]} · or drag to choose`;};
 proto.render=function(context){return render.call(this,context).replace('<span class="model-chip">A17 ↔ B17</span>','<span class="model-chip">Saved A17 + B17 · No models running</span>').replace('<p>↔ Drag the photograph · or use 1 / 2 / 3</p>',`<p data-ten-next>${this.nextAction()}</p>`).replace('class="sr-only" role="status" aria-live="polite" aria-atomic="true" data-ten-announcement','class="tv-action-status" role="status" aria-live="polite" aria-atomic="true" data-ten-announcement');};
 proto.setMode=function(mode){const previous=this.mode;setMode.call(this,mode);if(!modes.includes(mode)||!this.hasResult()||!this.workspace?.isConnected)return;const next=this.workspace.querySelector('[data-ten-next]');if(next)next.textContent=this.nextAction();const note=this.workspace.querySelector('[data-ten-announcement]');if(previous===mode&&note)note.textContent=`Already showing ${labels[mode]}. ${this.nextAction()}. No models ran.`;};
 proto.bind=function(workspace){bind.call(this,workspace);if(!this.hasResult())return;const stage=workspace.querySelector('.tv-stage');if(!stage||stage.clearUsageBound)return;stage.clearUsageBound=true;stage.setAttribute('role','button');stage.setAttribute('aria-label','Click photo for the next saved view. Drag or use the named buttons to choose. No models running.');let drag=null,suppress=false;
  const stop=e=>{e.preventDefault();e.stopImmediatePropagation();},advance=()=>this.setMode(modes[(modes.indexOf(this.mode)+1)%3]);
  stage.addEventListener('click',e=>{stop(e);if(suppress){suppress=false;return;}advance();},true);
  stage.addEventListener('pointerdown',e=>{if(e.button!==0)return;stop(e);suppress=false;drag={id:e.pointerId,x:e.clientX,moved:false};stage.focus({preventScroll:true});stage.setPointerCapture(e.pointerId);},true);
  stage.addEventListener('pointermove',e=>{if(drag?.id!==e.pointerId)return;stop(e);if(drag.moved||Math.abs(e.clientX-drag.x)>=8){drag.moved=true;stage.classList.add('is-dragging');this.selectPosition(e.clientX);}},true);
  const finish=e=>{if(drag?.id!==e.pointerId)return;stop(e);suppress=drag.moved;drag=null;stage.classList.remove('is-dragging');if(stage.hasPointerCapture(e.pointerId))stage.releasePointerCapture(e.pointerId);};
  stage.addEventListener('pointerup',finish,true);stage.addEventListener('pointercancel',finish,true);
  stage.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){stop(e);advance();}},true);
 };
 return true;
}
async function prepareSavedUsage(){const {TenViewInstrument}=await import('./ten-view.mjs');installLegacyTenViewUsage(TenViewInstrument);}

/** Report actual visible work; a child's Back control is not parent navigation. */
export function visibleSavedScene(state,document){
 if(!state||state.evidencePath)return null;
 const drawer=document.querySelector('#drawer');
 if(state.task==='tomato')return drawer?.open&&document.querySelector('#drawer-title')?.textContent==='The wider Tomato evidence'?'tomato-evidence':'tomato';
 if(state.task==='flowers')return drawer?.open&&document.querySelector('#drawer .study-chart')?'study':state.tool==='branches'?'branches':'flowers';
 return null;
}

/** Readability only. No frame messages, data changes or remote style sources. */
export function installEvidenceReadability(frame,origin,href){
 try{
  const doc=frame?.contentDocument;
  if(!doc?.head||doc.location?.origin!==origin||new URL(href).origin!==origin)return false;
  if(!doc.querySelector('#leaflab-readable-style')){const link=doc.createElement('link');link.id='leaflab-readable-style';link.rel='stylesheet';link.href=href;doc.head.append(link);}
  doc.documentElement.classList.add('presentation-evidence');
  if(doc.body&&doc.defaultView?.getComputedStyle){
   const floor=()=>doc.querySelectorAll('body *').forEach(node=>{if([...node.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())&&parseFloat(doc.defaultView.getComputedStyle(node).fontSize)<16)node.classList.add('presentation-type-floor');});
   floor();if(!evidenceObservers.has(doc)){const observer=new doc.defaultView.MutationObserver(floor);observer.observe(doc.body,{subtree:true,childList:true});evidenceObservers.set(doc,observer);}
  }
  return true;
 }catch{return false;}
}

export class SavedPresentationBridge {
 constructor({document,readState,readData,MutationObserver}){Object.assign(this,{document,readState,readData,MutationObserver});this.studySelection=null;}
 state(){
  const state=this.readState();
  if(!state)throw new Error('The saved presenter engine is unavailable. No other result was substituted.');
  if(state.busy||state.pending)throw new Error('An unresolved request is retained. Return to the full workbench; presentation never resets its ownership.');
  return state;
 }
 imageIs(url){const image=this.document.querySelector('#main-photo');return Boolean(image&&image.getAttribute('src')===url&&image.complete&&image.naturalWidth>0);}
 async click(selector,accept,signal){
  this.state();if(signal?.aborted)throw cancelled();if(accept())return;
  const button=this.document.querySelector(selector);
  if(!button||button.disabled||button.getAttribute('aria-disabled')==='true'||button.isConnected===false)throw new Error('The required saved control is unavailable. Existing results remain retained.');
  if(!allowsSavedAction(button.dataset.action,button.dataset.value,this.state()))throw new Error('Saved mode is required before this comparison. No native action was invoked.');
  const oldToast=this.document.querySelector('#toast'),previousError=oldToast&&!oldToast.hidden?oldToast.textContent:null;
  await new Promise((resolve,reject)=>{
   let settled=false;
   const finish=error=>{if(settled)return;settled=true;observer.disconnect();this.document.removeEventListener('load',check,true);this.document.removeEventListener('error',imageError,true);signal?.removeEventListener('abort',abort);error?reject(error):resolve();};
   const check=()=>{try{
    this.state();if(accept()){finish();return;}
    if(this.state().tool==='branches'&&this.document.querySelector('.tv-unavailable-copy:not(.tv-loading-copy)'))throw new Error('The required saved branch receipt is unavailable. The final comparison is retained; no scores were substituted.');
    const toast=this.document.querySelector('#toast');
    if(toast&&!toast.hidden&&toast.textContent!==previousError&&/saved photograph is unavailable|declared image is missing/i.test(toast.textContent))throw new Error('The declared saved image is unavailable. The previous result has not been replaced.');
   }catch(error){finish(error);}};
   const imageError=event=>{if(event.target?.tagName==='IMG')finish(new Error('The declared saved image is unavailable. The previous result has not been replaced.'));};
   const abort=()=>finish(cancelled()),observer=new this.MutationObserver(check);
   observer.observe(this.document.body,{subtree:true,childList:true,attributes:true,characterData:true});
   this.document.addEventListener('load',check,true);this.document.addEventListener('error',imageError,true);signal?.addEventListener('abort',abort,{once:true});
   try{button.click();check();}catch(error){finish(error);}
  });
 }
 async tool(id,signal){
  const workspace=id==='crop'?'tomato':'flowers';
  await this.click(`[data-action="workspace"][data-value="${workspace}"]`,()=>this.state().workspace===workspace,signal);
  await this.click(`[data-action="tool"][data-value="${id}"]`,()=>{const state=this.state();return state.tool===id&&!state.evidencePath&&(id!=='branches'||Boolean(state.tenView?.available&&this.document.querySelector('.tv-stage')));},signal);
 }
 async replay(signal){await this.click('[data-action="replay"]',()=>this.state().replay===true,signal);}
 async open(index,{signal}={}){
  const stop=stopAt(index),data=this.readData();this.state();
  const tomato=data?.tomato?.cases?.find(item=>item.id==='T013');
  const variants=['original','earlier-crop','crop'].map(id=>tomato?.variants?.find(item=>item.id===id));
  const cases=['flowers-74','flowers-4','flowers-254'].map(id=>data?.flowers?.cases?.find(item=>item.id===id)).filter(Boolean);
  const flower=cases.findIndex(item=>item.id===stop.caseId),photo=cases[flower];
  if(stop.task==='tomato'&&!variants.every(item=>typeof item?.input?.url==='string'))throw new Error('The required saved photograph or crop is unavailable. No other photo was substituted.');
  if(stop.task==='flowers'&&(!photo||photo.imageId!==(stop.caseId==='flowers-74'?74:4)||photo.outcome!==(stop.caseId==='flowers-74'?'correction':'regression')))throw new Error('The required saved photograph is unavailable. No other indexed case was substituted.');
  if(this.document.querySelector('#drawer')?.open)await this.click('[data-action="close"]',()=>!this.document.querySelector('#drawer')?.open,signal);
  await this.tool(stop.task==='tomato'?'crop':'compare',signal);await this.replay(signal);
  if(stop.task==='tomato'){
   await this.click(`[data-action="view"][data-value="${stop.view}"]`,()=>{const state=this.state();return state.task==='tomato'&&state.replay&&state.view===stop.view&&this.imageIs(variants[stop.view].input.url);},signal);
   return;
  }
  await this.click(`[data-action="flower"][data-value="${flower}"]`,()=>{const state=this.state();return state.task==='flowers'&&state.replay&&state.flower===flower&&this.imageIs(photo.image.url);},signal);
  await this.click('[data-action="compare"]',()=>Boolean(this.document.querySelector('.pair-results .student-result.a')&&this.document.querySelector('.pair-results .student-result.b')),signal);
  if(index===3){
   await this.click('[data-action="ten-view"]',()=>Boolean(this.state().tenView?.available&&this.document.querySelector('.tv-stage')),signal);
   await this.click('[data-ten-mode="overview"]',()=>this.state().tenView?.mode==='overview',signal);
  }
  if(stop.drawer){
   this.studySelection={flower,url:photo.image.url};
   await this.click('[data-action="drawer"][data-value="study"]',()=>Boolean(this.document.querySelector('#drawer')?.open&&this.document.querySelector('#drawer .study-chart')&&this.document.querySelector('#drawer .gain-harm')),signal);
  }
 }
 async returnFromStudy({signal}={}){
  if(!this.studySelection)throw new Error('The exact study return is unavailable. No different photograph was selected.');
  await this.click('[data-action="close"]',()=>!this.document.querySelector('#drawer')?.open,signal);
  const state=this.state();
  if(!state.replay||state.task!=='flowers'||state.flower!==this.studySelection.flower||!this.imageIs(this.studySelection.url))throw new Error('The exact study photograph is unavailable. No different result was substituted.');
 }
 async scene(scene,caseId='flowers-74',{signal,view:requestedView,branchMode}={}){
  if(!['tomato','tomato-evidence','flowers','branches','study'].includes(scene))throw new Error('Unknown saved scene.');
  this.state();const data=this.readData();
  if(scene==='tomato'||scene==='tomato-evidence'){
   const before=this.state(),view=[0,1,2].includes(requestedView)?requestedView:[0,1,2].includes(before.view)?before.view:0;
   const source=data?.tomato?.cases?.find(c=>c.id==='T013'),variant=source?.variants?.find(v=>v.id===['original','earlier-crop','crop'][view]);
   if(typeof variant?.input?.url!=='string')throw new Error('The retained Tomato source is unavailable.');
   if(this.document.querySelector('#drawer')?.open)await this.click('[data-action="close"]',()=>!this.document.querySelector('#drawer')?.open,signal);
   await this.tool('crop',signal);await this.replay(signal);
   await this.click(`[data-action="view"][data-value="${view}"]`,()=>{const state=this.state();return state.task==='tomato'&&state.replay&&state.view===view&&this.imageIs(variant.input.url);},signal);
   if(scene==='tomato-evidence')await this.click('[data-action="drawer"][data-value="tomato-screen"]',()=>Boolean(this.document.querySelector('#drawer')?.open),signal);
   return;
  }
  const cases=['flowers-74','flowers-4','flowers-254'].map(id=>data?.flowers?.cases?.find(c=>c.id===id)).filter(Boolean),index=cases.findIndex(c=>c.id===caseId),photo=cases[index];
  if(!['flowers-74','flowers-4'].includes(caseId)||!photo||photo.imageId!==(caseId==='flowers-74'?74:4)||typeof photo.image?.url!=='string')throw new Error('No retained teaching/branch source for this photograph.');
  if(scene==='branches'&&this.state().task==='flowers'&&this.state().flower===index&&this.state().tenView?.available&&this.document.querySelector('.tv-stage')){
   if(['overview','detail','fused'].includes(branchMode))await this.click('[data-ten-mode="'+branchMode+'"]',()=>this.state().tenView?.mode===branchMode,signal);
   return;
  }
  if(this.document.querySelector('#drawer')?.open)await this.click('[data-action="close"]',()=>!this.document.querySelector('#drawer')?.open,signal);
  await this.tool('compare',signal);await this.replay(signal);
  await this.click(`[data-action="flower"][data-value="${index}"]`,()=>{const state=this.state();return state.task==='flowers'&&state.replay&&state.flower===index&&this.imageIs(photo.image.url);},signal);
  await this.click('[data-action="compare"]',()=>Boolean(this.document.querySelector('.pair-results .student-result.a')&&this.document.querySelector('.pair-results .student-result.b')),signal);
  if(scene==='branches'){
   await this.click('[data-action="ten-view"]',()=>Boolean(this.state().tenView?.available&&this.document.querySelector('.tv-stage')),signal);
   const mode=['overview','detail','fused'].includes(branchMode)?branchMode:'overview';
   await this.click('[data-ten-mode="'+mode+'"]',()=>this.state().tenView?.mode===mode,signal);
  }
  if(scene==='study')await this.click('[data-action="drawer"][data-value="study"]',()=>Boolean(this.document.querySelector('#drawer')?.open&&this.document.querySelector('#drawer .study-chart')&&this.document.querySelector('#drawer .gain-harm')),signal);
 }
}

/** Native navigation never chooses replay or submits an experiment on arrival.
 * Explicit saved destinations still use the preserved saved-scene adapter. */
export class NativePresenterBridge extends SavedPresentationBridge {
 constructor(options){super(options);this.opening=false;}
 getContext(){
  const state=this.readState();if(!state)return {locked:true,verified:false};
  const actual=state.context||{},mode=state.replay?'saved':'native';
  if(mode==='native'){
   const source=actual.source||{};
   return {...actual,...source,task:state.task,mode,scene:visibleSavedScene(state,this.document),view:state.view,branchMode:state.tenView?.mode,locked:this.opening||Boolean(state.busy||state.pending),imageURL:source.imageURL?new URL(source.imageURL,this.document.baseURI).pathname:undefined};
  }
  const data=this.readData(),cases=['flowers-74','flowers-4','flowers-254'].map(id=>data?.flowers?.cases?.find(c=>c.id===id)).filter(Boolean);
  const photo=state.task==='flowers'?cases[state.flower]:data?.tomato?.cases?.find(c=>c.id==='T013');
  const image=state.task==='flowers'?photo?.image:photo?.variants?.find(v=>v.id===['original','earlier-crop','crop'][state.view])?.input;
  return {...actual,task:state.task,mode,scene:visibleSavedScene(state,this.document),caseId:photo?.id,sourceHash:image?.sha256,title:state.task==='tomato'?'T013 · saved Tomato':'Photograph '+photo?.imageId+' · saved Flowers',imageURL:image?.url?new URL(image.url,this.document.baseURI).pathname:undefined,verified:Boolean(photo&&image),locked:this.opening||Boolean(state.busy||state.pending),view:state.view,branchMode:state.tenView?.mode};
 }
 async settleInput(){
  if(!this.readState()?.context?.loading)return;
  await new Promise((resolve,reject)=>{
   const observer=new this.MutationObserver(()=>{try{const state=this.state();if(!state.context?.loading){observer.disconnect();resolve();}}catch(error){observer.disconnect();reject(error);}});
   observer.observe(this.document.body,{subtree:true,childList:true,attributes:true});
   if(!this.readState()?.context?.loading){observer.disconnect();resolve();}
  });
 }
 async open({scene,caseId,sourceHash,view,branchMode}){
  if(!['tomato','tomato-evidence','flowers','branches','study'].includes(scene))throw new Error('Unknown presenter destination.');
  if(this.opening)throw new Error('A presenter view is still opening.');this.state();this.opening=true;
  try{
   if(scene==='tomato'||scene==='tomato-evidence'){
    if(this.document.querySelector('#drawer')?.open)await this.click('[data-action="close"]',()=>!this.document.querySelector('#drawer')?.open);
    await this.tool('crop');await this.settleInput();
    // Saved presets may be rejoined only while the user is already in replay.
    // A native upload/draft is never replaced by a remembered saved view.
    if(this.readState().replay&&[0,1,2].includes(view))await this.scene('tomato',undefined,{view});
    if(scene==='tomato-evidence')await this.click('[data-action="drawer"][data-value="tomato-screen"]',()=>Boolean(this.document.querySelector('#drawer')?.open));
   }else{
    const photo=this.readData()?.flowers?.cases?.find(c=>c.id===caseId);
    if(sourceHash&&photo?.image?.sha256!==sourceHash)throw new Error('The exact saved photograph hash does not match.');
    await this.scene(scene,caseId,{branchMode});
   }
  }finally{this.opening=false;}
  return this.getContext();
 }
}

/** A capture guard on the new guided entry, not a change to the old engine. */
export function allowsSavedAction(action,value,state){
 if(['run-original','run-crop','native-run','native-mode','native-recover','native-show','check-native','reset'].includes(action))return false;
 if(action==='compare')return state?.replay===true&&state.task==='flowers';
 if(action==='drawer'&&value==='native')return false;
 return true;
}

export class PresentationMode {
 constructor({document,bridge}){
  this.document=document;this.bridge=bridge;this.index=0;this.target=0;this.busy=false;this.error='';this.exploring=false;this.returned=false;this.controller=null;
  this.rail=document.createElement('aside');this.rail.id='presentation-trail';this.rail.className='presentation-trail';this.rail.setAttribute('aria-label','Presentation route · saved evidence');
  document.body.classList.add('presentation-active','presentation-preparing');document.body.prepend(this.rail);
  this.click=event=>{
   const step=event.target.closest('[data-presentation-stop]'),control=event.target.closest('[data-presentation-action]');
   if(step){event.preventDefault();void this.go(Number(step.dataset.presentationStop));return;}
   if(control){event.preventDefault();const action=control.dataset.presentationAction;
    if(action==='next')void(this.index===5?this.finish():this.go(adjacentStop(this.index,1)));
    if(action==='previous')void this.go(this.error?this.index:adjacentStop(this.index,-1));
    if(action==='retry')void this.go(this.target);
    if(action==='cancel'){this.controller?.abort();}
    if(action==='finish')void this.finish();
    if(action==='explore'){if(this.exploring)void this.go(this.index);else{this.exploring=true;document.body.classList.add('presentation-exploring');this.paint();}}
    return;
   }
   if(this.exploring)return;
   const element=event.target.closest('[data-action]');
   if(element&&!this.busy){
    const {action,value}=element.dataset;
    const target=action==='journey-flowers'?2:action==='ten-view'?3:action==='tool'?{crop:0,compare:2,branches:3}[value]:['task','workspace'].includes(action)?{tomato:0,flowers:2}[value]:undefined;
    if(target!==undefined){event.preventDefault();event.stopImmediatePropagation();void this.go(target);return;}
   }
   if(element?.dataset.action==='flower'&&this.routeFlowerChoice(element.dataset.value,event))return;
   if(element&&!allowsSavedAction(element.dataset.action,element.dataset.value,this.bridge.readState())){event.preventDefault();event.stopImmediatePropagation();this.error='Native controls are outside this saved route. Choose Explore / full workbench to leave presentation mode deliberately.';this.paint();}
  };
  this.key=event=>{
   if(this.exploring||event.altKey||event.ctrlKey||event.metaKey||event.repeat||event.target.closest('input,textarea,select,[contenteditable]'))return;
   const key=event.key.toLowerCase();
   if(['r','t','g'].includes(key)){event.preventDefault();event.stopImmediatePropagation();if(key==='t')void this.go(0);else if(key==='g')void this.go(2);return;}
   const state=this.bridge.readState();
   if(['1','2','3'].includes(key)&&state?.task==='flowers'&&!state.tenView&&this.routeFlowerChoice(String(Number(key)-1),event))return;
   if(!event.target.closest('[data-presentation-stop]'))return;
   const target={arrowleft:adjacentStop(this.index,-1),arrowright:adjacentStop(this.index,1),home:0,end:5}[key];
   if(target!==undefined){event.preventDefault();event.stopImmediatePropagation();void this.go(target);}
  };
  this.drop=event=>{if(!this.exploring&&event.dataTransfer?.types?.includes('Files')){event.preventDefault();event.stopImmediatePropagation();}};
  this.imageLoaded=event=>{if(['main-photo','evidence-frame'].includes(event.target?.id))this.enhance();};
  document.addEventListener('click',this.click,true);document.addEventListener('keydown',this.key,true);document.addEventListener('drop',this.drop,true);document.addEventListener('load',this.imageLoaded,true);
  this.enhancer=new document.defaultView.MutationObserver(()=>this.enhance());this.enhancer.observe(document.body,{subtree:true,childList:true});this.paint();
 }
 flowerIds(){const cases=this.bridge.readData?.()?.flowers?.cases;return ['flowers-74','flowers-4','flowers-254'].filter(id=>cases?.some(item=>item.id===id));}
 routeFlowerChoice(value,event){
  const id=this.flowerIds()[Number(value)],active=stopAt(this.busy?this.target:this.index);
  if(id&&id===active.caseId)return false;
  event.preventDefault();event.stopImmediatePropagation();
  const target={'flowers-74':2,'flowers-4':4}[id];
  if(target!==undefined&&!this.busy)void this.go(target);
  else{this.error='This guided stop keeps its exact photograph and claim together. Choose the Counterexample stop for Photograph 4, or Explore / full workbench for any retained case.';this.paint();}
  return true;
 }
 paint(){
  const notesOpen=Boolean(this.rail.querySelector('details')?.open);
  this.rail.innerHTML=renderPresentationTrail({index:this.busy?this.target:this.index,busy:this.busy,error:this.error,exploring:this.exploring,returned:this.returned,notesOpen});
  const app=this.document.querySelector('#app');if(app)app.inert=!this.exploring&&(this.busy||Boolean(this.error));
 }
 enhance(){
  if(this.exploring)installEvidenceReadability(this.document.querySelector('#evidence-frame'),this.document.defaultView.location?.origin,new URL('./presentation.css',import.meta.url).href);
  for(const [key,selector]of [['A','.student-result.a .student-title>strong,.tv-card-a .tv-card-top>strong'],['B','.student-result.b .student-title>strong,.tv-card-b .tv-card-top>strong']]){
   this.document.querySelectorAll(selector).forEach(node=>{if(node.textContent!==METHOD_LABELS[key])node.textContent=METHOD_LABELS[key];});
  }
  this.syncTomatoCue();
  const cases=this.flowerIds();
  if(cases.length)this.document.querySelectorAll('[data-action="flower"]').forEach(button=>{
   const id=cases[Number(button.dataset.value)],blocked=!this.exploring&&!['flowers-74','flowers-4'].includes(id);
   if(blocked){
    button.disabled=true;button.dataset.presentationCaseBlocked='true';button.title='Explore / full workbench for this retained photograph.';
    if(!button.querySelector('.presentation-case-note')){const note=this.document.createElement('small');note.className='presentation-case-note';note.textContent='Explore for this photo';(button.querySelector('span')||button).append(note);}
   }else if(button.dataset.presentationCaseBlocked){button.disabled=false;delete button.dataset.presentationCaseBlocked;button.title='';button.querySelector('.presentation-case-note')?.remove();}
  });
  const drawer=this.document.querySelector('#drawer');
  if(this.index===5&&drawer?.open&&drawer.querySelector('.study-chart')&&!drawer.querySelector('[data-presentation-action="finish"]')){
   const button=this.document.createElement('button');button.className='presentation-next presentation-modal-return';button.dataset.presentationAction='finish';button.textContent='Return to this photograph · resume slide 42 →';drawer.querySelector('.drawer-body')?.append(button);
  }
 }
 syncTomatoCue(){
  if(this.busy||this.error||this.exploring||stopAt(this.index).task!=='tomato')return;
  const state=this.bridge.readState(),ids=['original','earlier-crop','crop'];
  if(state?.task!=='tomato'||!state.replay||state.evidencePath||!ids[state.view])return;
  const source=this.bridge.readData?.()?.tomato?.cases?.find(item=>item.id==='T013');
  const url=source?.variants?.find(item=>item.id===ids[state.view])?.input?.url,index=state.view===0?0:1;
  if(url&&this.bridge.imageIs?.(url)&&index!==this.index){this.index=index;this.target=index;this.error='';this.returned=false;this.paint();}
 }
 async go(index){
  if(this.busy)return false;stopAt(index);this.target=index;this.busy=true;this.error='';this.returned=false;this.exploring=false;
  this.document.body.classList.remove('presentation-exploring');this.controller=new AbortController();this.paint();
  try{await this.bridge.open(index,{signal:this.controller.signal});this.index=index;this.document.body.classList.remove('presentation-preparing');return true;}
  catch(error){this.error=error.message;return false;}
  finally{this.busy=false;this.controller=null;this.paint();this.enhance();this.rail.querySelector(`[data-presentation-stop="${this.index}"]`)?.focus({preventScroll:true});}
 }
 async finish(){
  if(this.busy)return false;try{await this.bridge.returnFromStudy();this.returned=true;this.error='';this.paint();return true;}catch(error){this.error=error.message;this.paint();return false;}
 }
 dispose(){this.controller?.abort();this.enhancer.disconnect();this.document.removeEventListener('click',this.click,true);this.document.removeEventListener('keydown',this.key,true);this.document.removeEventListener('drop',this.drop,true);this.document.removeEventListener('load',this.imageLoaded,true);this.rail.remove();const app=this.document.querySelector('#app');if(app)app.inert=false;this.document.body.classList.remove('presentation-active','presentation-preparing','presentation-exploring');}
}

// Only the new staged entry imports this module. Prepare the saved-mode shell
// before loading the unchanged engine, so native-unavailable is not the opening.
if(typeof window!=='undefined'&&typeof document!=='undefined'){
 const bridge=new SavedPresentationBridge({document,readState:()=>window.LEAFLAB_WORKBENCH?.getState(),readData:()=>window.LEAFLAB_DATA,MutationObserver:window.MutationObserver});
 let embedded=false;try{embedded=window.parent!==window&&window.parent.location.origin===window.location.origin&&window.parent.document.documentElement.dataset.leaflabDemo==='true'&&window.frameElement?.dataset.demoFrame==='story';}catch{}
 if(embedded){
  document.body.classList.add('presentation-active','demo-embedded');let transitioning=false;
  const context=()=>{const state=window.LEAFLAB_WORKBENCH?.getState(),data=window.LEAFLAB_DATA;if(!state)return {locked:true};
   const cases=['flowers-74','flowers-4','flowers-254'].map(id=>data.flowers.cases.find(c=>c.id===id)).filter(Boolean),photo=state.task==='flowers'?cases[state.flower]:data.tomato.cases.find(c=>c.id==='T013');
   const image=state.task==='flowers'?photo?.image:photo?.variants?.find(v=>v.id==='original')?.input;
   return {task:state.task,scene:visibleSavedScene(state,document),caseId:photo?.id,sourceHash:image?.sha256,title:state.task==='tomato'?'T013 · Tomato':`Photograph ${photo?.imageId} · Flowers`,imageURL:image?.url?new URL(image.url,document.baseURI).pathname:undefined,locked:transitioning||Boolean(state.busy||state.pending),branchMode:state.tenView?.mode};};
  try{await prepareSavedUsage();await import('./app.js');await bridge.scene('tomato');
   Object.defineProperty(window,'LEAFLAB_DEMO_STORY',{value:Object.freeze({getContext:context,async open({scene,caseId,sourceHash}){if(transitioning)throw new Error('Saved scene opening.');if(['flowers','branches','study'].includes(scene)&&sourceHash&&window.LEAFLAB_DATA.flowers.cases.find(c=>c.id===caseId)?.image?.sha256!==sourceHash)throw new Error('The carried photograph hash does not match this saved source.');transitioning=true;try{await bridge.scene(scene,caseId);}finally{transitioning=false;}return context();}})});
  }catch(error){document.body.dataset.demoError=error.message;}
 }else if(window.top===window&&location.pathname.startsWith('/demo-presenter/')){
  document.body.classList.add('presentation-active');
  const drawer=document.querySelector('#drawer'),showModal=drawer.showModal.bind(drawer),close=drawer.close.bind(drawer);
  drawer.showModal=()=>{if(drawer.querySelector('.study-chart')||drawer.querySelector('#drawer-title')?.textContent==='The wider Tomato evidence'){
   drawer.dataset.nativePage='true';drawer.setAttribute('role','region');drawer.removeAttribute('aria-modal');document.body.classList.add('native-evidence');drawer.show();
  }else showModal();};
  const resetDrawer=()=>{delete drawer.dataset.nativePage;drawer.removeAttribute('role');document.body.classList.remove('native-evidence');};
  drawer.close=()=>{close();resetDrawer();};drawer.addEventListener('close',resetDrawer);
  try{
   await import('./app.js');
   const nativeBridge=new NativePresenterBridge({document,readState:()=>window.LEAFLAB_WORKBENCH?.getState(),readData:()=>window.LEAFLAB_DATA,MutationObserver:window.MutationObserver});
   const api=Object.freeze({getContext:()=>nativeBridge.getContext(),open:request=>nativeBridge.open(request)});
   Object.defineProperty(window,'LEAFLAB_DEMO_STORY',{value:api});
   const {installNativeNavigation}=await import('/demo.mjs');await installNativeNavigation({engine:'story',bridge:api,beforeLeave:async()=>window.LEAFLAB_WORKBENCH.preserveDisplaySession()});
  }catch(error){document.body.dataset.demoError=error.message;}
 }else{
  const presentation=new PresentationMode({document,bridge});
  try{await prepareSavedUsage();await import('./app.js');await presentation.go(0);}
  catch{presentation.busy=false;presentation.error='The saved workbench could not open. Keep the preserved entry and evidence together; no model ran.';presentation.paint();}
 }
}
