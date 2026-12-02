import {SCENES,WORKSPACES,demoDestinations,demoEntryURL,executionSummary,presentNextAction,sceneSpec,pageScene,pageURL,readPageMemory,rememberPage,pageRequest} from './demo-model.mjs';

const guideTargets=Object.freeze({
 'tomato-whole':'#app button[data-action="run-original"]','tomato-crop':'#app button[data-action="run-crop"]','tomato-draw':'#app button[data-action="center-crop"]','tomato-recover':'#app .tray .mode-controls [data-action="native-recover"]','tomato-check':'#app .image-surface [data-action="check-native"]','tomato-replay':'#app .mode-controls [data-action="replay"]','tomato-native':'#app .mode-controls [data-action="native-mode"]','tomato-editor':'#app #free-crop-frame',
 'bench-whole':'#whole','bench-region':'#test','bench-editor':'#draft',
 'paint-run':'#paint-run','paint-editor':'#paint-canvas','paint-recover':'#paint-recover',
 'tiles-run':'#tile-run','tiles-editor':'#tile-grid [data-origin]','tiles-recover':'#tile-recover',
 'experiment-run':'#experiment-lab [data-action="run"]','experiment-editor':'#experiment-lab [data-guide-editor]','experiment-recover':'#experiment-lab [data-action="recover"]',
 'compare-run':'#md-run','compare-editor':'#md-editor','compare-edit':'#md-edit','compare-recover':'#md-recover','capture-strip':'#md-capture-strip [data-md-capture]',
 'reel-play':'#reel-play','reel-inspect':'#reel-inspect','choose-source':'#demo-source'
});
function availableGuideTarget(node){
 if(!node?.isConnected||node.disabled||node.hidden||node.inert||node.matches?.(':disabled')||node.closest?.('[hidden],[inert],[aria-disabled="true"]')||!node.getClientRects?.().length)return false;
 const style=node.ownerDocument?.defaultView?.getComputedStyle(node);return !style||!['hidden','collapse'].includes(style.visibility)&&style.display!=='none';
}
/** Explicit clicks only; delegates to existing controls, never to a model API. */
export async function dispatchNextAction(displayed,{engine,readContext,resolveControl,navigate,focusControl}){
 const fresh=presentNextAction(readContext(),engine);
 if(!displayed?.action||!fresh?.action||fresh.key!==displayed.key)throw new Error('The step changed. Review the current action before continuing.');
 const action=fresh.action;
 if(action.kind==='tool')return navigate('lab',{tool:action.id});
 if(action.kind==='scene')return navigate(action.id,{});
 if(!guideTargets[action.id])throw new Error('This action is not available.');
 const target=resolveControl(guideTargets[action.id]);if(!availableGuideTarget(target))throw new Error('That control is not available yet. Review the current action.');
 if(action.kind==='focus')return focusControl(target);
 target.click();
}

const labels={tomato:'Image experiment','tomato-evidence':'Tomato evidence',lab:'Image experiments',anatomy:'Inside the answer',flowers:'Saved teaching comparison',branches:'Saved ten-view example',study:'Whole Flowers study',mixer:'Saved branch calculator'};
const sceneButton=scene=>'<button data-scene="'+scene+'" data-view-task="'+SCENES[scene].task+'">'+labels[scene]+'</button>';
const primary=['flowers','tomato'].flatMap(task=>demoDestinations(task).primary.map(d=>d.id==='compare'?'<button id="demo-duel" hidden>Compare changes</button>':sceneButton(d.id))).join('');
const secondary=[...WORKSPACES.tomato.scenes,...WORKSPACES.flowers.scenes].filter(scene=>demoDestinations(SCENES[scene].task).secondary.some(d=>d.id===scene)).map(sceneButton).join('');
const safe=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const markup='<div class="demo-header"><span class="demo-brand">LeafLab<span>THE SEEING &amp;<br>TEACHING LAB</span></span><nav class="demo-workspaces" aria-label="Presentation workspace"><button data-workspace="flowers">Flowers<span>A17 + B17 · frozen students</span></button></nav><div class="demo-settings"><button id="demo-models" aria-expanded="false" aria-controls="demo-model-panel">Models &amp; status</button><button id="demo-motion" aria-pressed="false">Reduce motion</button><details id="demo-more"><summary>More ↗</summary><div>'+secondary+'<button id="demo-export">Export all image trials ↗</button><a href="/contact/#/research" target="_blank" rel="noopener">Research &amp; records ↗</a><button data-workspace="tomato">Tomato<span>Previous leaf-recognition task</span></button><a href="/presenter/" target="_blank" rel="noopener">Preserved presenter ↗</a></div></details></div></div><div class="demo-toolbar"><nav id="demo-views" aria-label="Workspace views">'+primary+'</nav><button id="demo-source" title="Choose a photograph"><img id="demo-source-image" alt="" hidden><span><strong id="demo-source-title">Opening the source…</strong><span id="demo-mode">No automatic inference</span></span></button></div><section id="demo-model-panel" aria-label="Models and current execution" hidden><div><h2 id="demo-model-title">No models running</h2><div id="demo-model-list"></div></div><div><p id="demo-model-description"></p><p id="demo-model-allowance"></p></div></section><div id="demo-feedback" role="status" hidden><span></span><button id="demo-saved-example" hidden>Open saved teaching example</button><button id="demo-dismiss">Keep current work</button></div>';

/** Common navigation on the ACTUAL engine page. No application iframe or model call. */
export async function installNativeNavigation({engine,bridge,beforeLeave=async()=>{},persist=()=>{},verifiedArrival=false}){
 if(window.top!==window||document.querySelector('#native-navigation'))return;
 document.documentElement.classList.add('leaflab-native');
 document.body.classList.add('leaflab-native','demo-embedded','native-'+engine);
 const css=href=>{if(![...document.querySelectorAll('link[rel=stylesheet]')].some(link=>new URL(link.href).pathname===href)){const link=document.createElement('link');link.rel='stylesheet';link.href=href;document.head.append(link);}};
 css('/demo-embedded.css');css('/demo.css');
 const header=document.createElement('header');header.id='native-navigation';header.innerHTML=markup;document.body.prepend(header);
 if(window.ResizeObserver)new ResizeObserver(()=>document.documentElement.style.setProperty('--native-chrome-height',header.getBoundingClientRect().height+'px')).observe(header);
 const $=selector=>header.querySelector(selector),key='leaflab.native-pages.'+location.port;
 let memory;try{memory=readPageMemory(sessionStorage.getItem(key));}catch{memory=readPageMemory(null);}
 let busy=false,unconfirmed=false,lastError=null,scene=engine==='lab'?'lab':engine==='mixer'?'mixer':'tomato',lastStamp='',pickerOpen=false,pickerIdentity='';
 const picker=document.querySelector('.source-picker');if(picker)picker.id='native-photo-picker';
 $('#demo-source').setAttribute('aria-controls','native-photo-picker');
 function setPicker(open){pickerOpen=Boolean(open)&&engine==='lab';document.body.classList.toggle('native-source-picker-open',pickerOpen);$('#demo-source').setAttribute('aria-expanded',String(pickerOpen));}
 setPicker(false);
 const root=()=>engine==='lab'?document.querySelector('main'):document.querySelector('#app');
 const context=()=>{const c=bridge.getContext();return {...c,scene:c.scene&&Object.hasOwn(SCENES,c.scene)&&sceneSpec(c.scene).frame===engine?c.scene:engine==='lab'?'lab':engine==='mixer'?'mixer':scene};};
 const save=()=>{sessionStorage.setItem(key,JSON.stringify(memory));};
 function error(value){lastError=value;$('#demo-feedback').hidden=!value;$('#demo-feedback span').textContent=value?.message||'';$('#demo-saved-example').hidden=value?.code!=='saved-source-required';}
 function setOperable(){
  const c=context();if(root())root().inert=busy||unconfirmed&&!c.locked;
  header.querySelectorAll('button[data-scene],button[data-workspace]').forEach(button=>button.disabled=busy||Boolean(c.locked));
  $('#demo-export').disabled=engine!=='lab'||busy||document.querySelector('#export')?.disabled!==false;
  $('#demo-duel').disabled=busy||Boolean(c.locked);
  const nativeTomato=engine==='story'&&c.task==='tomato'&&c.mode==='native'&&c.scene==='tomato';
  $('#demo-source').disabled=engine!=='lab'&&!nativeTomato||busy||Boolean(c.locked);$('#demo-source').title=engine==='lab'?'Choose a photograph':nativeTomato?'Choose an own photograph for the current native Tomato input. No model runs on selection.':'This saved view keeps its recorded source. Open Image experiments to choose another photo.';
  $('#demo-source').setAttribute('aria-controls',nativeTomato?'experiment-file':'native-photo-picker');
  if(engine!=='lab')$('#demo-source').removeAttribute('aria-expanded');
 }
 function render(){
  const c=context();if(pickerOpen&&pickerIdentity!==c.caseId+':'+c.sourceHash)setPicker(false);if(!busy&&!unconfirmed&&c.verified!==false&&!c.locked){
   const actual=c.scene;if(Object.hasOwn(SCENES,actual)&&sceneSpec(actual).task===c.task&&sceneSpec(actual).frame===engine)scene=actual;
   try{const next=rememberPage(memory,engine,scene,c),stamp=JSON.stringify(next);if(stamp!==lastStamp){memory=next;save();lastStamp=stamp;}}catch{}
  }
  const task=c.task||sceneSpec(scene).task;
  $('button[data-workspace="flowers"] span').textContent=task==='tomato'?'Return to Flowers presentation':'A17 + B17 · frozen students';
  const motionControl=document.querySelector('#motion,[data-action="motion"]'),reduced=motionControl?.getAttribute('aria-pressed')==='true';document.documentElement.classList.toggle('demo-reduced',reduced);$('#demo-motion').setAttribute('aria-pressed',String(reduced));
  const modelInfo=executionSummary({...c,task},engine);$('#demo-model-title').textContent=modelInfo.title;$('#demo-model-list').innerHTML=modelInfo.models.map(m=>'<div><strong>'+safe(m.name)+'</strong><span>'+safe(m.availability)+'</span></div>').join('');$('#demo-model-description').textContent=modelInfo.description;$('#demo-model-allowance').textContent=modelInfo.allowance;
  if(engine==='lab')for(const tool of ['bench','paint','duel','scan','zoom','tiles','reel','compare']){const button=document.querySelector('#open-'+(tool==='bench'?'freeform':tool));if(button){if(c.tool===tool)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');}}
  header.querySelectorAll('button[data-workspace]').forEach(button=>{if(button.dataset.workspace===task)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');});
  header.querySelectorAll('button[data-scene]').forEach(button=>{button.hidden=button.dataset.viewTask!==task;if(button.dataset.scene===scene&&!(scene==='lab'&&c.tool==='compare'))button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');});
  $('#demo-duel').hidden=task!=='flowers';if(engine==='lab'&&c.tool==='compare'&&c.scene!=='anatomy')$('#demo-duel').setAttribute('aria-current','page');else $('#demo-duel').removeAttribute('aria-current');
  $('#demo-views').setAttribute('aria-label',(WORKSPACES[task]?.label||'Current')+' views');
  $('#demo-source-title').textContent=unconfirmed?'Source/view not confirmed':c.scene==='study'?'Whole Flowers study':c.title||c.caseId||'Source unavailable';
  $('#demo-mode').textContent=modelInfo.title;header.dataset.execution=c.execution||'idle';header.dataset.displayMode=c.mode||(engine==='lab'?'native':'saved');
  const img=$('#demo-source-image');let url;try{const checked=new URL(c.imageURL,location.origin);if(c.imageURL&&checked.origin===location.origin&&['http:','https:'].includes(checked.protocol))url=checked.href;}catch{}
  if(url&&c.scene!=='study'){if(img.src!==url)img.src=url;img.hidden=false;img.onerror=()=>img.hidden=true;}else{img.hidden=true;img.removeAttribute('src');}
  if(!busy&&!unconfirmed&&!c.locked)history.replaceState(null,'','#'+(engine==='lab'?scene==='anatomy'?'anatomy':c.tool||'bench':scene));
  setOperable();renderActionState(c);
 }
 function resolveGuideTarget(selector){return [...document.querySelectorAll(selector)].find(availableGuideTarget);}
 function renderActionState(c){
  // Guidance belongs to the real editor. This shared layer can emphasize an
  // existing available control, but creates no proxy button or inference path.
  const next=presentNextAction({...c,busy,unconfirmed},engine);
  document.body.removeAttribute('data-action-phase');
  document.querySelectorAll('[data-demo-primary]').forEach(node=>node.removeAttribute('data-demo-primary'));
  if(!next)return;
  document.body.setAttribute('data-action-phase',next.phase);
  if(next.action?.kind!=='control'||!['ready','edit','recover'].includes(next.phase))return;
  const selector=guideTargets[next.action.id],target=selector&&resolveGuideTarget(selector);
  target?.setAttribute('data-demo-primary','true');
 }
 async function go(target,options={}){
  if(busy)return;const previous=context(),oldScene=scene;
  try{
   if(previous.locked)throw new Error('Finish or recover the existing request before leaving this image.');
   if(!options.arriving&&!unconfirmed&&previous.verified!==false)memory=rememberPage(memory,engine,previous.scene,previous);
   const request=pageRequest(memory,target,previous,{...options,arriving:options.arriving||unconfirmed}),destination=sceneSpec(target);
   busy=true;setOperable();
   if(destination.frame!==engine){
    await beforeLeave();if(context().locked)throw new Error('An existing request needs recovery before leaving.');
    persist();bridge.suspend?.();memory.handoff=request;save();location.assign(pageURL(target,request.tool));return;
   }
   try{
    await bridge.open(request);const after=context();
    if(after.locked||after.task!==destination.task||after.scene!==target||destination.task==='flowers'&&after.caseId!==request.caseId||request.sourceHash&&after.sourceHash!==request.sourceHash||request.tool&&after.tool!==request.tool||request.view!==undefined&&after.view!==request.view||request.branchMode&&after.branchMode!==request.branchMode||after.verified===false)throw new Error('The requested exact source, view or tool was not confirmed. No different result was substituted.');
    scene=target;unconfirmed=false;memory=rememberPage(memory,engine,target,after);memory.handoff=null;save();error(null);
    history.replaceState(null,'','#'+(engine==='lab'?target==='anatomy'?'anatomy':after.tool||request.tool:target));
   }catch(failure){
    unconfirmed=true;
    if(!options.arriving&&!context().locked){try{
     const restore={scene:oldScene,...(previous.task==='flowers'?{caseId:previous.caseId,sourceHash:previous.sourceHash}:{}),...(engine==='lab'?{tool:previous.tool}:{}),...(previous.view!==undefined?{view:previous.view}:{}),...(previous.branchMode?{branchMode:previous.branchMode}:{})};
     await bridge.open(restore);const restored=context();if(restored.caseId!==previous.caseId||previous.sourceHash&&restored.sourceHash!==previous.sourceHash||restore.tool&&restored.tool!==restore.tool||restore.view!==undefined&&restored.view!==restore.view||restore.branchMode&&restored.branchMode!==restore.branchMode||restored.locked)throw new Error('Previous page not confirmed');scene=oldScene;unconfirmed=false;
    }catch{failure.message+=' Rejoin a view above; this content is unconfirmed.';}}
    throw failure;
   }
  }catch(failure){if(options.arriving)unconfirmed=true;error(failure);}
  finally{busy=false;render();}
 }
 header.addEventListener('click',event=>{
  const workspace=event.target.closest('button[data-workspace]'),view=event.target.closest('button[data-scene]');
  if(workspace&&!workspace.disabled){$('#demo-more').open=false;render();void go(memory.last[workspace.dataset.workspace]);}
  else if(view&&!view.disabled){$('#demo-more').open=false;void go(view.dataset.scene,view.dataset.scene==='lab'&&memory.lab?.tool==='compare'?{tool:'bench'}:{});}
 });
 $('#demo-saved-example').onclick=()=>{if(lastError?.scene)void go(lastError.scene,{savedExample:true});};
 $('#demo-duel').onclick=()=>{if(!$('#demo-duel').disabled)void go('lab',{tool:'compare'});};
 $('#demo-dismiss').onclick=()=>error(null);
 $('#demo-models').onclick=()=>{const panel=$('#demo-model-panel');panel.hidden=!panel.hidden;$('#demo-models').setAttribute('aria-expanded',String(!panel.hidden));};
 $('#demo-source').onclick=()=>{const c=context();if(c.locked||busy)return;if(engine==='story'&&c.task==='tomato'&&c.mode==='native'&&c.scene==='tomato'){document.querySelector('#experiment-file')?.click();return;}if(engine==='lab'){pickerIdentity=c.caseId+':'+c.sourceHash;setPicker(!pickerOpen);if(pickerOpen){document.querySelector('.source-picker')?.scrollIntoView({block:'center',behavior:document.documentElement.classList.contains?.('demo-reduced')?'instant':'smooth'});document.querySelector('#source-select')?.focus({preventScroll:true});}}};
 $('#demo-export').onclick=()=>{const control=document.querySelector('#export');if(engine==='lab'&&!busy&&control&&!control.disabled)control.click();};
 $('#demo-motion').onclick=()=>{const control=document.querySelector('#motion,[data-action="motion"]');control?.click();const reduced=control?.getAttribute('aria-pressed')==='true';document.documentElement.classList.toggle('demo-reduced',reduced);$('#demo-motion').setAttribute('aria-pressed',String(reduced));};
 document.addEventListener('click',event=>{
  if(engine!=='story'||context().scene!=='study'||!memory.lab||!event.target.closest?.('#drawer[data-native-page="true"] [data-action="close"]'))return;
  event.preventDefault();event.stopImmediatePropagation();
  return go('lab',{tool:memory.lab.tool||'bench'});
 },true);
 document.addEventListener('keydown',event=>{
  if(event.altKey||event.ctrlKey||event.metaKey||event.target.closest('input,textarea,select,[contenteditable]'))return;
  const key=event.key.toLowerCase();
  if(key==='t'||key==='g'){event.preventDefault();event.stopImmediatePropagation();render();void go(memory.last[key==='t'?'tomato':'flowers']);}
  else if(header.contains(event.target)&&['ArrowLeft','ArrowRight','Home','End'].includes(event.key))event.stopImmediatePropagation();
  else if(engine==='story'&&key==='r'){event.preventDefault();event.stopImmediatePropagation();}
 },true);
 // Read committed UI state after the owner handles an interaction. The timer
 // remains a fallback for asynchronous/native status, never an action trigger.
 let interactionRefreshQueued=false;
 const refreshAfterInteraction=()=>{if(interactionRefreshQueued)return;interactionRefreshQueued=true;(window.requestAnimationFrame?.bind(window)||queueMicrotask)(()=>{interactionRefreshQueued=false;if(!busy)render();});};
 for(const type of ['click','input','change','pointerdown','pointerup','keydown'])document.addEventListener(type,refreshAfterInteraction,true);
 window.addEventListener('pagehide',()=>{bridge.suspend?.();persist();});
 try{const initial=verifiedArrival&&engine==='lab'?{scene:'lab',tool:context().tool}:pageScene(location.hash,engine);await go(initial.scene,{arriving:true,verifiedArrival,...(initial.tool?{tool:initial.tool}:{})});}catch(failure){unconfirmed=true;error(failure);}
 render();setInterval(()=>{if(!busy)render();},450);
 Object.defineProperty(window,'LEAFLAB_NATIVE_NAV',{value:Object.freeze({getContext:()=>({...context(),unconfirmed,busy}),go,refresh:render,getMemory:()=>structuredClone(memory)})});
}

if(typeof document!=='undefined'&&document.documentElement.dataset.leaflabEntry==='true')location.replace(demoEntryURL(location.hash));
