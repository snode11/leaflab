/* Adapted authored presenter UI. Saved evidence remains immutable; live operations
 * are explicit and share one serial NativeClient. No training runs in this app. */
import {PresenterSession} from './presenter-session.mjs';
import {PresenterDisplayStore} from './presenter-display-session.mjs';
import {prepareNativeImage,MODEL_PINS} from './native-client.js';
import {pixelPoint,regionFromDrag,moveRegion,resizeRegion} from './crop-geometry.mjs';
import {renderLiveImage,renderLiveTomato,renderLiveFlowers,presenterNextAction} from './presenter-view.mjs';
import {TenViewInstrument} from './ten-view.mjs';
import {TEN_VIEW_RECEIPTS,loadTenViewReceipt,validateTenViewResult} from './ten-view-data.mjs';
import {renderJourneyHandoff,shouldFocusBranchEntry,branchReceiptTitle} from './journey.mjs';
import {WorkbenchNavigation,renderWorkbenchTabs,renderWorkbenchTools,acceptEvidenceMessage,evidenceRoute,sameEvidenceDestination} from './workbench.mjs';
await (async() => {
  'use strict';
  const D = window.LEAFLAB_DATA;
  const root = document.getElementById('app');
  const drawer = document.getElementById('drawer');
  if (!D?.tomato?.cases?.length || !D?.flowers?.cases?.length) {
    root.innerHTML = '<main class="boot"><h1>LeafLab</h1><p>The saved records are unavailable. Keep the complete demo folder together and start RUN_LEAFLAB.py.</p></main>';
    return;
  }
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const pct = (value, decimals=2) => (Number(value) * 100).toFixed(decimals) + '%';
  const pp = (value, decimals=2) => (Number(value) >= 0 ? '+' : '−') + Math.abs(Number(value) * 100).toFixed(decimals);
  const titleCase = (s) => String(s || '').replace(/^./, c => c.toUpperCase());
  const icons = {
    leaf:'<path d="M5 19c0-9 5-14 15-14 0 9-5 14-13 12M5 21l10-12"/>',
    flower:'<path d="M12 9c-7-8-12 4-4 5-6 7 6 12 8 4 9 0 7-12 0-9 3-8-8-8-7-1"/><circle cx="12" cy="13" r="2"/>',
    arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
    diagonal:'<path d="M6 18 18 6M6 6h12v12"/>',
    close:'<path d="m6 6 12 12M6 18 18 6"/>',
    book:'<path d="M4 4h7l1 2 1-2h7v16h-7l-1 1-1-1H4V4Zm8 2v15M7 8h2m-2 4h2m6-4h2m-2 4h2"/>',
    reset:'<path d="M4 10a8 8 0 1 1 1 8M4 4v6h6"/>',
    fullscreen:'<path d="M8 4H4v4m12-4h4v4M4 16v4h4m8 0h4v-4"/>',
    check:'<path d="m5 12 4 4L19 6"/>',
    minus:'<path d="M6 12h12"/>',
    eye:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
    crop:'<path d="M6 2v16h16M2 6h16v16"/>',
    info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v1"/>',
    keyboard:'<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M6 9h1m3 0h1m3 0h1m3 0h1M6 13h1m3 0h1m3 0h1m3 0h1M7 16h10"/>',
    upload:'<path d="M12 16V3m-5 5 5-5 5 5M4 16v5h16v-5"/>'
  };
  const icon = (name, size=18) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.arrow}</svg>`;
  const selectedTomato = D.tomato.cases.find(c => c.id === 'T013') || D.tomato.cases[0];
  const baseVariants = ['original','earlier-crop','crop'].map(id => selectedTomato.variants.find(v => v.id === id)).filter(Boolean);
  const flowerCases = ['flowers-74','flowers-4','flowers-254'].map(id => D.flowers.cases.find(c=>c.id===id)).filter(Boolean);
  const state = {task:'tomato', view:0, flower:0, compared:false, reduced:false, native:null};
  let selectionEpoch = 0;
  let toastTimer;
  let lastFocus;
  let drawerType;
  const session = new PresenterSession();
  const nativeDisplayEntry=window.top===window&&window.location?.pathname?.startsWith('/demo-presenter/');
  let displayStore=null,displayRestored=null,displayError=null;
  const workbench=new WorkbenchNavigation();
  const evidencePanel=document.getElementById('evidence-workspace'),evidenceFrame=document.getElementById('evidence-frame');
  let evidenceReady=false,evidenceTimer=null,evidenceRequested=null,evidenceAcknowledged=null,imageReturnFocus='tool-crop';
  const imageScroll=new Map();
  // Additive instrument: it reads the current completed pair; it never submits.
  let tenViewOpen=false,tenViewFocusPending=false;
  const tenReceipts=new Map();
  const tenView=new TenViewInstrument({classNames:D.flowers.classNames,onClose:()=>{workbench.select('compare');tenViewOpen=false;tenViewFocusPending=false;render();root.querySelector('[data-focus="ten-view"]')?.focus({preventScroll:true});},onRetry:()=>{if(!isReplay())return;tenReceipts.delete(fcase().id);render();}});
  let pointerGesture = null, deferredRender = false;
  let lastRevealKey = '';
  const isReplay = () => session.getSnapshot()[state.task].replay;
  const nativeRow = () => session.getSnapshot()[state.task];
  const canPullApart=()=>session.getSnapshot().flowers.replay?state.compared:session.isCurrent('flowers','pair')&&!session.busy;
  function activeCompletion(){
    const row=nativeRow();
    if(state.task==='flowers')return row.pair;
    if(row.crop?.capture.photoVersion===row.selectionVersion)return row.crop;
    return row.original||row.crop;
  }
  const imageCache = new Map();
  const tcase = () => selectedTomato;
  const tview = () => baseVariants[state.view];
  const fcase = () => flowerCases[state.flower];
  const isLive = () => !isReplay() && Boolean(activeCompletion());
  const topScore = p => p.probabilities?.[p.class_id] ?? p.topScore ?? 0;
  const announcement = s => { document.getElementById('announcement').textContent = s; };
  const toast = s => {
    const node=document.getElementById('toast');node.textContent=s;node.hidden=false;
    clearTimeout(toastTimer);toastTimer=setTimeout(()=>node.hidden=true,5500);
  };
  const clearToast = () => {
    clearTimeout(toastTimer);
    document.getElementById('toast').hidden=true;
  };
  const photo = (src, alt, attrs='') => `<img src="${esc(src)}" alt="${esc(alt)}" ${attrs}>`;
  const topBadge = (match, unknown=false) => `<span class="match-badge ${unknown?'neutral':match?'match':'miss'}">${icon(unknown?'minus':match?'check':'minus',12)}${unknown?'No source label':match?'Matches source label':'Doesn’t match source label'}</span>`;
  const imageFor = () => {
    if(isReplay())return state.task==='tomato'?tview().input:fcase().image;
    const candidate=nativeRow().candidate;
    return candidate?{url:candidate.image.preview,sha256:candidate.image.sha256,width:candidate.width,height:candidate.height}:state.task==='tomato'?tcase().sourceImage:fcase().image;
  };
  function tenViewContext(){
    const replay=isReplay(),row=nativeRow(),done=row.pair;
    const c=fcase(),saved=tenReceipts.get(c.id);
    const current=!replay&&done&&session.isCurrent('flowers','pair');
    const image=replay?c.image:row.candidate?{url:row.candidate.image.preview,sha256:row.candidate.image.sha256,width:row.candidate.width,height:row.candidate.height}:c.image;
    const context={image,photoId:replay?c.id:'own-photo',title:replay?'Photograph '+c.imageId:row.candidate?.image.name||'Current photograph',reference:replay?c.reference:current?done.capture.candidate.source?.reference||null:null,evidenceLabel:replay?'Stored CPU receipt · no new inference':'Completed CPU pair · no new inference',requestId:replay?saved?.result?.request_id:current?done.envelope.requestId:null};
    if(replay){
      if(!state.compared)return {...context,unavailableReason:'Reveal the saved student comparison first.'};
      if(saved?.result)return {...context,result:saved.result};
      return {...context,loading:Boolean(TEN_VIEW_RECEIPTS[c.id]&&!saved?.error),unavailableKind:!TEN_VIEW_RECEIPTS[c.id]?'missing-receipt':saved?.error?'read-failed':null,unavailableReason:saved?.error||(!TEN_VIEW_RECEIPTS[c.id]?'No bound branch receipt for this photograph in the portable pack. Its existing student comparison remains available.':'Reading the exact stored CPU receipt. No new model runs.')};
    }
    if(!current)return {...context,unavailableReason:'Run A17 + B17 on this exact photograph first. Previous scores are not assigned to a new photograph.'};
    try{return {...context,result:validateTenViewResult(done.envelope.result,image.sha256)};}
    catch(error){return {...context,unavailableReason:error.message};}
  }
  async function ensureTenViewReceipt(){
    if(!isReplay()||!state.compared||!TEN_VIEW_RECEIPTS[fcase().id])return;
    const id=fcase().id;if(tenReceipts.has(id))return;
    tenReceipts.set(id,{loading:true});
    try{tenReceipts.set(id,await loadTenViewReceipt(id));}
    catch(error){tenReceipts.set(id,{error:error.message});}
    if(tenViewOpen&&state.task==='flowers'&&isReplay()&&fcase().id===id)render();
  }
  const viewNames = ['Whole photograph','Wider view','Close view'];
  const fetchImage = src => {
    const cacheable=!src.startsWith('data:');
    if(cacheable&&imageCache.has(src))return imageCache.get(src);
    const p=new Promise((resolve,reject)=>{const im=new Image();im.onload=()=>resolve(im);im.onerror=()=>reject(new Error('This image could not be opened. The last completed view is still shown.'));im.src=src;});
    if(cacheable)imageCache.set(src,p);
    p.catch(()=>{if(cacheable&&imageCache.get(src)===p)imageCache.delete(src);});return p;
  };
  async function prepareSupplied(task){
    const sourceCase=task==='tomato'?tcase():fcase();
    const asset=task==='tomato'?sourceCase.sourceImage:sourceCase.image;
    const sourceId=sourceCase.id,reference=sourceCase.reference;
    const current=session.getSnapshot()[task];
    if(current.candidate?.source?.id===sourceId&&current.candidate.image.sha256===asset.sha256&&!current.inputError&&!current.reading)return;
    const token=session.beginSelection(task);
    try{
      const response=await fetch(asset.url,{credentials:'same-origin'});
      if(!response.ok)throw new Error('The exact supplied photograph is unavailable.');
      const blob=await response.blob();
      const prepared=await prepareNativeImage(new File([blob],sourceId+'.'+(blob.type==='image/png'?'png':'jpg'),{type:blob.type}));
      if(prepared.sha256!==asset.sha256)throw new Error('The supplied photograph differs from its retained identity.');
      const image=await fetchImage(prepared.preview);
      if(image.naturalWidth!==asset.width||image.naturalHeight!==asset.height)throw new Error('Oriented source dimensions differ from the retained photograph.');
      session.acceptSelection(task,token,{image:prepared,width:image.naturalWidth,height:image.naturalHeight,source:{kind:'supplied',id:sourceId,sha256:asset.sha256,reference}});
    }catch{session.failSelection(task,token);toast('The exact supplied photograph could not be prepared. Previous results remain separate; no model ran.');}
  }
  async function choose(options={}) {
    const {task=state.task,view=state.view,flower=state.flower}=options;
    const explicitView=Object.hasOwn(options,'view'),explicitFlower=Object.hasOwn(options,'flower');
    const epoch=++selectionEpoch;state.task=task;state.view=view;state.flower=flower;
    if(isReplay()){
      const asset=task==='tomato'?baseVariants[view].input:flowerCases[flower].image;
      try{await fetchImage(asset.url);render();announcement('Explicit saved replay selected. No model ran.');}catch{toast('This exact saved photograph is unavailable.');}
    }else{
      render();void session.check(task);
      const current=session.getSnapshot()[task];
      if(explicitView||explicitFlower||!current.candidate||current.inputError)await prepareSupplied(task);
      if(epoch!==selectionEpoch||state.task!==task||isReplay())return;
      if(task==='tomato'&&explicitView&&session.getSnapshot().tomato.candidate&&!session.getSnapshot().tomato.inputError){commitCropDraft(view===0?null:baseVariants[view].region);}
      announcement('Candidate selected. No inference was made; use the labelled Run or Compare action.');
    }
  }
  function nativeStatus(){
    const snapshot=session.getSnapshot(),row=nativeRow(),job=snapshot.working||snapshot.pending;
    return row.reading?'Reading candidate image; previous output retained.':row.inputError||row.error||(job?(job.status||'Unresolved')+' · '+job.task+' · '+(job.requestId||'metadata check'):row.ready?'Local metadata available. Models run only on an explicit action.':row.reason);
  }
  function progressOnly(){
    const node=document.getElementById('session-status');if(node)node.textContent=nativeStatus();
    for(const [action,kind]of [['run-original','original'],['run-crop','crop'],['compare','pair']]){
      const button=root.querySelector('[data-action="'+action+'"]');if(button&&!isReplay())button.disabled=!session.canRun(state.task,kind);
    }
  }
  function focusWorkspace(){document.getElementById('workspace')?.focus({preventScroll:true});}
  function rememberImage(){
    if(workbench.evidenceOpen)return;
    imageReturnFocus=document.activeElement?.dataset?.focus||'tool-'+workbench.current.id;
    imageScroll.clear();for(const selector of ['#result-surface','.tv-stage','.tv-scores']){const node=root.querySelector(selector);if(node)imageScroll.set(selector,node.scrollTop);}
  }
  function evidenceLoading(failed=false){
    const status=document.getElementById('evidence-status');if(!status)return;
    status.hidden=false;status.querySelector('h2').textContent=failed?'The evidence reader did not open.':'Opening the retained evidence…';
    status.querySelector('p').textContent=failed?'Your image work is still retained. Retry this saved reader or return to your image. No model request was made.':'Your photograph, crop and completed results stay in the workbench.';
    document.getElementById('evidence-retry').hidden=!failed;
  }
  function sendEvidence(path,retry=false){
    if(!evidenceFrame||!evidenceRoute(path))return;
    if(evidenceReady&&!retry&&sameEvidenceDestination(path,evidenceAcknowledged)){
      clearTimeout(evidenceTimer);evidenceRequested=null;
      document.getElementById('evidence-status').hidden=true;evidenceFrame.hidden=false;return;
    }
    evidenceRequested=path;evidenceLoading();evidenceFrame.hidden=true;
    clearTimeout(evidenceTimer);evidenceTimer=setTimeout(()=>{if(evidenceRequested)evidenceLoading(true);},12000);
    if(evidenceReady&&!retry)evidenceFrame.contentWindow.postMessage({type:'leaflab:evidence-navigate',path},window.location.origin);
    else{evidenceReady=false;evidenceAcknowledged=null;evidenceFrame.src='/contact/?workbench=1#'+path;}
  }
  function sendEvidenceMotion(){if(evidenceReady)evidenceFrame?.contentWindow.postMessage({type:'leaflab:evidence-motion',reduced:state.reduced},window.location.origin);}
  function syncEvidence(){
    if(!evidencePanel)return;evidencePanel.hidden=!workbench.evidenceOpen;
    if(workbench.evidenceOpen){
      document.getElementById('evidence-heading').textContent=workbench.current.label;
      document.getElementById('evidence-return').textContent='← Return to '+(workbench.imageTool==='crop'?'my Tomato image':workbench.imageTool==='branches'?'my Flowers branches':'my Flowers comparison');
    }
  }
  function openEvidence(path){
    if(!evidenceRoute(path))return;rememberImage();
    workbench.open(path);if(drawer.open)closeDrawer();render();sendEvidence(path);
  }
  async function selectTool(id,{returning=false}={}){
    if(!returning)rememberImage();const tool=workbench.select(id);
    if(tool.kind==='evidence'){if(drawer.open)closeDrawer();render();sendEvidence(tool.path);return;}
    tenViewFocusPending=false;
    if(tool.id==='branches'){
      if(!canPullApart()){workbench.select('compare');tenViewOpen=false;await choose({task:'flowers'});toast('Compare a Flowers photograph first, then pull apart that same completed answer. No model runs automatically.');return;}
      if(state.task!=='flowers')await choose({task:'flowers'});
      focusWorkspace();tenViewOpen=true;tenViewFocusPending=true;render();return;
    }
    tenViewOpen=false;await choose({task:tool.workspace});
  }
  async function returnToImage(){
    const tool=workbench.returnToImage();await selectTool(tool.id,{returning:true});
    for(const [selector,top]of imageScroll){const node=root.querySelector(selector);if(node)node.scrollTop=top;}
    root.querySelector('[data-focus="'+CSS.escape(imageReturnFocus)+'"]')?.focus({preventScroll:true});
    announcement('Returned to the same photograph and completed results. No model ran.');
  }
  window.addEventListener('message',event=>{
    const message=acceptEvidenceMessage(event,evidenceFrame?.contentWindow,window.location?.origin);if(!message)return;
    if(message.type==='leaflab:evidence-return'){void returnToImage();return;}
    const justReady=message.type==='leaflab:evidence-ready';if(justReady){evidenceReady=true;sendEvidenceMotion();}
    if(evidenceRequested&&!sameEvidenceDestination(evidenceRequested,message.path)){if(justReady)sendEvidence(evidenceRequested);return;}
    clearTimeout(evidenceTimer);evidenceRequested=null;evidenceAcknowledged=message.path;
    const status=document.getElementById('evidence-status');if(status)status.hidden=true;if(evidenceFrame)evidenceFrame.hidden=false;
    if(workbench.evidenceOpen){workbench.open(message.path);render();}
  });
  document.getElementById('evidence-return')?.addEventListener('click',()=>void returnToImage());
  document.getElementById('evidence-retry')?.addEventListener('click',()=>sendEvidence(workbench.current.path,true));
  session.subscribe(()=>{
    if(pointerGesture||document.activeElement?.closest('.coordinate-fields input')){deferredRender=true;progressOnly();return;}
    render();if(drawerType==='native')updateNativeDrawer();
  });
  function render() {
    // An explicit task/mode change cancels only the local pointer gesture.
    // Session progress defers this render while a live gesture owns the image.
    if(pointerGesture)pointerGesture=null;
    const active=document.activeElement;
    const transferBranchFocus=!workbench.evidenceOpen&&shouldFocusBranchEntry(tenViewFocusPending,active?.id,drawer.open);
    const focusKey=active?.closest('[data-action]')?.getAttribute('data-focus') || active?.id;
    const completion=activeCompletion();state.native=completion?normalizeNative(completion):null;
    const live=isLive(),replay=isReplay(),snapshot=session.getSnapshot();
    const mode=workbench.evidenceOpen?'Saved study · no new run':replay?'Saved replay':snapshot.pending?'Known request unresolved':live?(state.native.previous?'Candidate · previous result held':'Live CPU result'):'Native controls · no result yet';
    const revealKey=replay?state.task+':'+state.view+':'+state.flower+':'+state.compared:completion?.envelope.requestId||'';
    const reveal=revealKey&&lastRevealKey!==revealKey&&!state.reduced&&!matchMedia('(prefers-reduced-motion: reduce)').matches&&!document.hidden;lastRevealKey=revealKey;
    root.innerHTML=`<div class="shell ${workbench.evidenceOpen?'evidence-open':''} ${state.reduced?'reduced-motion':''} ${reveal?'result-reveal':''}">
      <header class="masthead">
        <div class="brand"><span class="brand-word">LeafLab</span><span class="brand-tag">The image<br>workbench</span></div>
        <nav class="task-tabs" aria-label="Connected workspaces" role="tablist">${renderWorkbenchTabs(workbench)}</nav>
        <div class="mast-actions"><span class="mode-pill ${live?'live':''}" title="${replay?'Exact stored outputs; no model runs in replay.':live?'Completed CPU outputs retain their own input binding.':'Readiness is metadata only. Native jobs require an explicit action.'}">${esc(mode)}</span><button class="text-button" data-action="drawer" data-value="research" data-focus="research">${icon('book',17)}Research</button><button class="icon-button" data-action="drawer" data-value="help" aria-label="Keyboard and presenter controls">${icon('keyboard',17)}</button></div>
      </header>
      ${renderWorkbenchTools(workbench)}
      <div class="workspace-heading"><h1>${state.task==='tomato'?'Change the view.':tenViewOpen?'Follow the answer.':'Change the teaching.'}<span>${state.task==='tomato'?'Three-category leaf recognition':tenViewOpen?'Whole → nine details → together':'What does a better lesson change?'}</span><small id="session-status" role="status" aria-live="polite">${esc(replay?'Explicit saved replay. No native model runs.':nativeStatus())}</small></h1><div class="scope">${icon(state.task==='tomato'?'crop':'flower',17)}<span>${state.task==='tomato'?'<strong>Fixed model</strong> · different input pixels':'<strong>Same photo</strong> · two trained students'}</span></div></div>
      <main class="workspace" id="workspace" tabindex="-1" aria-label="Image workbench">${state.task==='flowers'&&tenViewOpen?tenView.render(tenViewContext()):renderImage()+(state.task==='tomato'?renderTomato():renderFlowers())}</main>
      ${renderTray()}
      <footer class="status-bar"><div class="status-left"><span>${workbench.evidenceOpen?'Retained studies · original populations and limitations stay separate':replay?'Exact saved inputs & outputs · no live training':'Actual experiments · weights stay fixed · no teacher'}</span><button data-action="${workbench.evidenceOpen?'image-return':'drawer'}" data-value="receipt" data-focus="receipt">${workbench.evidenceOpen?'Return to my image':'Source & scores'} ${icon('diagonal',10)}</button></div><div class="status-right"><button data-action="drawer" data-value="native" data-focus="native">Local model</button><button data-action="reset" data-focus="reset" title="Reset presenter workspace">Reset <kbd>R</kbd></button><button data-action="motion" data-focus="motion" aria-pressed="${state.reduced}">${state.reduced?'Motion off':'Reduce motion'}</button><button data-action="fullscreen" data-focus="fullscreen">Full screen <kbd>F</kbd></button></div></footer>
    </div>`;
    syncEvidence();
    root.querySelectorAll('img').forEach(im=>im.addEventListener('error',()=>{im.alt='Declared image unavailable';toast('A declared image is missing. Its recorded result has not been replaced. Open Source & scores for the binding.');},{once:true}));
    requestAnimationFrame(fitImage);
    if(focusKey){const candidates=[...root.querySelectorAll('[data-focus],[id]')];candidates.find(n=>n.dataset.focus===focusKey||n.id===focusKey)?.focus({preventScroll:true});}
    bindDrag();bindCrop();
    if(state.task==='flowers'&&tenViewOpen){
      tenView.bind(document.getElementById('workspace'));
      const stage=root.querySelector('.tv-stage');
      if(tenViewFocusPending&&stage){if(transferBranchFocus)stage.focus({preventScroll:true});tenViewFocusPending=false;}
    }
    if(state.task==='flowers'&&isReplay()&&state.compared)void ensureTenViewReceipt();
  }
  function renderSavedImage() {
    const live=isLive(), img=imageFor(), tomato=state.task==='tomato';
    const current=tomato?tview():fcase();
    const reference=live?null:tomato?tcase().reference:fcase().reference;
    const refName=reference?.display_name;
    const close=baseVariants.find(v=>v.id==='crop');
    const region=close?.region;
    const crop=tomato&&!live&&state.view===0&&region?`<div class="crop-frame" draggable="true" data-drag-view="2" style="left:${region[0]/tcase().sourceImage.width*100}%;top:${region[1]/tcase().sourceImage.height*100}%;width:${(region[2]-region[0])/tcase().sourceImage.width*100}%;height:${(region[3]-region[1])/tcase().sourceImage.height*100}%"><span class="crop-frame-label">RECORDED CLOSE VIEW</span><button class="crop-action" data-action="view" data-value="2" data-focus="close-view">Try close view ${icon('diagonal',15)}</button></div>`:'';
    const caption=live?'Your file · completed local run':tomato?`${tcase().id} · ${viewNames[state.view]}`:`Photograph ${fcase().imageId} · ${titleCase(refName)}`;
    return `<section class="image-surface" aria-label="Current photograph"><div class="surface-top"><span>${esc(caption)}</span><span class="image-id">${live?'OWN INPUT':tomato?'PLANTSEG':'OXFORD FLOWERS 102'}</span></div>
      <div class="photo-stage" id="photo-stage"><div class="photo-wrap ${!tomato&&!live?'draggable':''}" id="photo-wrap" ${!tomato&&!live?'draggable="true" data-drag-flower="true"':''}>${photo(img.url,live?`Uploaded photograph: ${state.native.name}`:tomato?`Exact ${viewNames[state.view].toLowerCase()} of Tomato T013, source label Leaf mold`:`Oxford Flowers photograph ${fcase().imageId}, source label ${refName}`,'class="photo-main" draggable="false" id="main-photo"')}${crop}${!tomato?`<div class="source-tag"><span>${live?'Your photograph · source label unknown':`Source label · <strong>${esc(titleCase(refName))}</strong>`}</span><span>${live?'NO AUTOMATIC GROUND TRUTH':'IDENTICAL BYTES → A17 + B17'}</span></div>`:''}</div>
      ${tomato&&!live&&state.view>0?`<button class="context-thumb" data-action="view" data-value="0" aria-label="Return to whole photograph">${photo(tcase().sourceImage.url,'Whole photograph for context')}<span>↖ Whole photograph</span></button>`:''}
      </div>
      <div class="view-note"><span>${live?`SHA ${esc(img.sha256.slice(0,12))} · same submitted bytes`:tomato?`${img.width} × ${img.height} px · ${state.view===0?'whole source image':`exact saved crop [${current.region.join(', ')}]`}`:'Same Compact102 architecture · teacher used during earlier training'}</span><span class="record">${live?esc(state.native.requestId.slice(0,12)):tomato?'THREE RECORDED VIEWS':'SEED 17 · TWO FIXED CHECKPOINTS'}</span><button data-action="drawer" data-value="pixels">${tomato?'See model inputs':'How the teaching differs'}</button></div></section>`;
  }
  function renderSavedTomato() {
    const live=isLive(), variant=live?state.native.record:tview(), p=variant.prediction;
    const reference=live?null:tcase().reference;
    const cropTruthUnknown=!live&&state.view>0;
    const match=reference&&!cropTruthUnknown?p.label===reference.label:null;
    const original=baseVariants[0].prediction;
    const scores=p.probabilities;
    const classNames=D.tomato.classNames;
    const displayClass=(item,i)=>typeof item==='string'?item.replaceAll('_',' '):item.display_name || item.name || item.label || ['Early blight','Late blight','Leaf mold'][i];
    return `<section class="result-surface" id="result-surface" aria-label="Tomato model response"><div class="result-topline"><span class="eyebrow">The model returned</span><span class="model-chip">COMPACT · FROZEN</span></div>
      <div class="result-sheet">
      ${!live&&state.view>0?`<div class="change-receipt"><div><small>WHOLE PHOTO</small>${esc(original.display_name)}</div><span class="arrow">→</span><div><small>${esc(viewNames[state.view].toUpperCase())}</small>${esc(p.display_name)}</div></div>`:''}
      <span class="eyebrow">${live?'Completed CPU inference':state.view===0?'Whole photograph':viewNames[state.view]}</span><div class="prediction-top"><h2>${esc(p.display_name)}</h2><span class="prediction-score">${pct(topScore(p))}<small>raw score</small></span></div>
      ${topBadge(match,!reference||cropTruthUnknown)}
      <div class="score-list" aria-label="All three raw class scores">${scores.map((s,i)=>`<div class="score-row ${i===p.class_id?'is-top':''} ${reference&&i===2?'is-source':''}"><div class="score-row-head"><b>${esc(titleCase(displayClass(classNames[i],i)))}</b><span>${pct(s,2)}</span></div><div class="bar-track"><span style="width:${s*100}%"></span></div></div>`).join('')}</div>
      <div class="source-row">${reference?`Whole-photo source label: <strong>${esc(reference.display_name)}</strong> · PlantSeg${cropTruthUnknown?' · crop truth unknown':''}`:'This upload has no verified source label.'}</div><p class="score-meaning">Uncalibrated, closed-set scores across three studied categories. A high score is not diagnostic certainty.</p></div>
      <div class="insight"><h3>${live?'An answer to examine.':state.view===2?'A different answer. Crop truth unknown.':state.view===1?'A wider crop. Same answer.':'A closer look can change the answer.'}</h3><p>${live?'The frozen recognizer returned this result. No teaching or model update took place.':state.view===0?'Try the marked close view. Its recorded pixels and result will appear together.':state.view===2?'The saved answer changed from Early to Late blight. The whole-photo source is Leaf mold; no independent crop diagnosis was supplied.':'The saved wider crop still returns Early blight. The whole-photo reference is retained; crop truth remains unknown.'}</p></div></section>`;
  }
  function modelCard(letter, entry, reference, live) {
    const p=entry.prediction;
    const refs=D.references.flowers.filter(r=>r.class_id===p.class_id);
    const ref=refs[0];
    const match=reference?p.class_id===reference.class_id:null;
    return `<article class="student-result ${letter.toLowerCase()}"><div class="student-title"><strong>${letter==='A'?'Ordinary teaching':'Corresponding views'}</strong><span class="model-chip">${letter}17</span></div><div class="student-prediction"><h2>${esc(titleCase(p.display_name))}</h2>${ref?`<button data-action="reference" data-value="${esc(ref.id)}" aria-label="Open ${esc(p.display_name)} training class reference">${photo(ref.image.url,`${p.display_name}, training class reference`,'class="class-reference"')}</button>`:''}</div><div class="student-meta">${topBadge(match,!reference)}<span class="raw-score">${pct(topScore(p))} raw score</span></div>${ref?'<p class="reference-caption">Training class reference ↗</p>':'<p class="reference-caption">No class-reference photo loaded</p>'}</article>`;
  }
  function renderSavedFlowers() {
    const live=isLive(), c=live?state.native.record:fcase(), revealed=live||state.compared;
    return `<section class="result-surface" id="result-surface" aria-label="Two trained student results"><div class="result-topline"><span class="eyebrow">One image. Two answers.</span><span class="model-chip">A17 ↔ B17</span></div>
      ${revealed?`<div class="pair-results">${modelCard('A',c.models.A,live?null:c.reference,live)}${modelCard('B',c.models.B,live?null:c.reference,live)}<p class="pair-footnote">${live?'Your image has no automatic ground truth.':c.outcome==='regression'?'A is right here; B is wrong. Better on average does not mean every photograph improves.':c.imageId===74?'B corrects this example with a lower top score. Scores from different answers are not a correctness ranking.':'B corrects this selected example. One photograph cannot establish the whole-study result.'}</p></div>`:
      `<div class="empty-pair"><div class="pair-symbol" aria-hidden="true"><div class="student"><b>A</b><small>Ordinary lesson</small></div><span>↔</span><div class="student"><b>B</b><small>Matched views</small></div></div><h2>Give both students<br>the same photograph.</h2><p>The architecture stays the same. Their earlier teacher guidance differs. See both saved answers together.</p><button class="primary purple" data-action="compare" data-focus="compare">Compare students ${icon('arrow',18)}</button><span class="drag-hint">Or drag this flower into this space</span></div>`}
      ${revealed?`<button class="study-link" data-action="drawer" data-value="study" data-focus="study"><div><strong>${pct(D.flowers.study.arms.A.macroRecall.mean)} → ${pct(D.flowers.study.arms.B.macroRecall.mean)}</strong><small>Mean macro recall · all 6,149 test photographs</small></div><span class="study-cta">Whole study ↗</span></button>`:`<div class="insight flower"><h3>Training leaves a visible difference.</h3><p>Two completed models. No teacher, optimizer or live training runs during this comparison.</p></div>`}</section>`;
  }
  function renderSavedTray() {
    const tomato=state.task==='tomato';
    return `<section class="tray" aria-label="${tomato?'Choose a recorded view':'Choose a selected example'}"><div class="tray-heading"><h2>${tomato?'The view tray':'The flower tray'}</h2><p>${tomato?'One leaf. Three real inputs.':'Selected, previously examined.'}</p></div><div class="tray-options">${tomato?baseVariants.map((v,i)=>`<button class="photo-option" aria-pressed="${!isLive()&&state.view===i}" data-action="view" data-value="${i}" data-focus="view-${i}" draggable="true" data-drag-view="${i}">${photo(v.input.url,viewNames[i],'draggable="false"')}<span><strong>${viewNames[i]}</strong><small>${v.input.width} × ${v.input.height} px</small></span><kbd>${i+1}</kbd></button>`).join(''):flowerCases.map((c,i)=>`<button class="photo-option flower" aria-pressed="${!isLive()&&state.flower===i}" data-action="flower" data-value="${i}" data-focus="flower-${i}">${photo(c.image.url,`Flower ${c.imageId}`,'draggable="false"')}<span><strong>${titleCase(c.outcome)}</strong><small>Photograph ${c.imageId}</small></span><kbd>${i+1}</kbd></button>`).join('')}</div><div class="tray-aside">${tomato?'Recorded views only. The crop is an input change, not a lesion detector.':'Corrections and regressions are selected examples, not a representative sample.'}<br><button data-action="drawer" data-value="${tomato?'tomato-screen':'study'}">${tomato?'Open the full public-photo screen':'See the whole study'} ↗</button></div></section>`;
  }
  function renderImage(){return isReplay()?renderSavedImage():renderLiveImage({task:state.task,session,fallback:imageFor(),icon});}
  function renderTomato(){
    const replay=isReplay(),content=replay?renderSavedTomato():renderLiveTomato({session,icon,classLabel:i=>classLabel('tomato',i)});
    const handoff=renderJourneyHandoff({task:'tomato',replay,completed:replay?state.view>0:session.isCurrent('tomato','crop')});
    return handoff?content.replace(/<div class="insight">[\s\S]*?<\/div><\/section>$/,handoff+'</section>'):content;
  }
  function renderFlowers(){
    const studyButton=`<button class="study-link" data-action="drawer" data-value="study"><div><strong>${pct(D.flowers.study.arms.A.macroRecall.mean)} → ${pct(D.flowers.study.arms.B.macroRecall.mean)}</strong><small>Whole study ·6,149 photos ·3 fitted seeds, separate from this pair</small></div><span class="study-cta">Whole study ↗</span></button>`;
    const content=isReplay()?renderSavedFlowers():renderLiveFlowers({session,modelCard,icon,studyButton});
    if(!(isReplay()?state.compared:session.isCurrent('flowers','pair')))return content;
    const launch='<button class="primary purple ten-view-launch" data-action="ten-view" data-focus="ten-view">Pull apart this answer <span>Whole · nine details · together →</span></button>';
    return content.replace('<button class="study-link"',launch+'<button class="study-link"');
  }
  function renderTray(){
    return renderSavedTray().replace('Recorded views only. The crop is an input change, not a lesion detector.',isReplay()?'Recorded views only. Crop truth is unknown.':'Preset bounds are starting points. Draw or move any valid crop; then explicitly run it.').replace('The view tray',isReplay()?'The saved view tray':'Draft starting points').replace('One leaf. Three real inputs.',isReplay()?'Three retained inputs. No new inference.':'One original. Freely editable crop.').replace('</section>',`<div class="mode-controls"><button type="button" class="secondary" data-action="${isReplay()?'native-mode':'replay'}">${isReplay()?'Use real controls':'Saved replay · explicit'}</button>${session.getSnapshot().pending?'<button type="button" class="secondary" data-action="native-recover">Recover known ID</button>':''}</div></section>`);
  }
  function fitImage() {
    const stage=document.getElementById('photo-stage'), wrap=document.getElementById('photo-wrap');
    if(!stage||!wrap)return;
    const img=imageFor(), cs=getComputedStyle(stage);
    const width=stage.clientWidth-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight),height=stage.clientHeight-parseFloat(cs.paddingTop)-parseFloat(cs.paddingBottom);
    const ratio=img.width/img.height;
    const w=Math.min(width,height*ratio);wrap.style.width=`${Math.max(0,w)}px`;wrap.style.height=`${Math.max(0,w/ratio)}px`;
  }
  window.addEventListener('resize',fitImage);
  function bindDrag(){
    root.querySelectorAll('[data-drag-view],[data-drag-flower]').forEach(el=>{
      el.addEventListener('dragstart',e=>{e.dataTransfer.effectAllowed='copy';e.dataTransfer.setData('text/plain',el.dataset.dragView!==undefined?`leaflab-view:${el.dataset.dragView}`:'leaflab-flower');root.querySelector('#result-surface')?.classList.add('drag-target');});
      el.addEventListener('dragend',()=>root.querySelector('#result-surface')?.classList.remove('drag-target'));
    });
    const target=root.querySelector('#result-surface');
    if(!target)return;
    target.addEventListener('dragover',e=>{if(e.dataTransfer.types.includes('text/plain')){e.preventDefault();e.dataTransfer.dropEffect='copy';target.classList.add('drag-target');}});
    target.addEventListener('drop',e=>{e.preventDefault();target.classList.remove('drag-target');const text=e.dataTransfer.getData('text/plain');if(text==='leaflab-flower'&&state.task==='flowers'){if(isReplay()){state.compared=true;render();announcement('Explicit saved comparison shown.');}else announcement('Flower candidate selected. Press Compare for actual inference.');}else if(/^leaflab-view:[012]$/.test(text)&&state.task==='tomato')choose({view:Number(text.slice(-1))});});
  }
  function commitCropDraft(region){
    const previous=session.getSnapshot().tomato.draft;
    const unchanged=region===null?previous===null:Array.isArray(previous)&&Array.isArray(region)&&region.length===previous.length&&region.every((value,i)=>value===previous[i]);
    if(unchanged)return false;
    session.setDraft(region);return true;
  }
  function bindCrop(){
    if(state.task!=='tomato'||isReplay())return;
    const surface=document.getElementById('photo-wrap'),row=nativeRow(),candidate=row.candidate;
    if(!surface||!candidate||row.reading||row.inputError)return;
    surface.addEventListener('pointerdown',event=>{
      if(pointerGesture||event.button!==0||event.target.closest('button,a,input'))return;
      const point=pixelPoint(event.clientX,event.clientY,surface.getBoundingClientRect(),candidate.width,candidate.height);
      const moving=event.target.closest('.free-crop-frame')&&row.draft;
      pointerGesture={id:event.pointerId,surface,point,mode:moving?'move':'draw',initial:row.draft?[...row.draft]:null,current:moving?[...row.draft]:null};
      surface.setPointerCapture(event.pointerId);event.preventDefault();
      const frame=document.getElementById('free-crop-frame');if(frame&&pointerGesture.mode==='draw')frame.hidden=true;
      // Keep the accepted rectangle until a valid gesture commits on release.
    });
    surface.addEventListener('pointermove',event=>{
      const gesture=pointerGesture;if(!gesture||gesture.id!==event.pointerId)return;
      const point=pixelPoint(event.clientX,event.clientY,surface.getBoundingClientRect(),candidate.width,candidate.height);
      const bounds=gesture.mode==='move'?moveRegion(gesture.initial,point.x-gesture.point.x,point.y-gesture.point.y,candidate.width,candidate.height):regionFromDrag(gesture.point,point,candidate.width,candidate.height);
      gesture.current=bounds;
      let frame=document.getElementById('free-crop-frame');
      if(!bounds){if(frame)frame.hidden=true;return;}
      if(!frame){surface.insertAdjacentHTML('beforeend','<div class="crop-frame free-crop-frame" id="free-crop-frame"><span class="crop-frame-label">DRAFT · NO PREDICTION</span></div>');frame=document.getElementById('free-crop-frame');}
      frame.querySelector('.crop-frame-label').textContent='Draft · no prediction';
      frame.setAttribute('aria-label','Crop preview, no prediction. Release to apply the draft.');
      frame.hidden=false;Object.assign(frame.style,{left:bounds[0]/candidate.width*100+'%',top:bounds[1]/candidate.height*100+'%',width:(bounds[2]-bounds[0])/candidate.width*100+'%',height:(bounds[3]-bounds[1])/candidate.height*100+'%'});
    });
    const finish=event=>{
      const gesture=pointerGesture;if(!gesture||gesture.id!==event.pointerId)return;pointerGesture=null;
      try{if(gesture.current)commitCropDraft(gesture.current);else toast('Crop drafts must be at least32×32 pixels. No model ran.');}finally{deferredRender=false;render();document.getElementById('free-crop-frame')?.focus({preventScroll:true});}
    };
    surface.addEventListener('pointerup',finish);surface.addEventListener('pointercancel',event=>{if(pointerGesture?.id===event.pointerId){pointerGesture=null;deferredRender=false;render();}});
    const frame=document.getElementById('free-crop-frame');
    frame?.addEventListener('keydown',event=>{
      const directions={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]},delta=directions[event.key];if(!delta)return;
      event.preventDefault();event.stopPropagation();const step=event.shiftKey?10:1,bounds=nativeRow().draft;
      if(bounds){commitCropDraft((event.altKey?resizeRegion:moveRegion)(bounds,delta[0]*step,delta[1]*step,candidate.width,candidate.height));document.getElementById('free-crop-frame')?.focus({preventScroll:true});}
    });
  }
  const sourceLink=(url,label,note='source')=>`<a href="${esc(url)}" target="_blank" rel="noopener">${esc(label)}<span>${esc(note)} ↗</span></a>`;
  function openDrawer(type, htmlOverride){
    drawerType=type;lastFocus=document.activeElement;
    const content=htmlOverride||drawerContent(type);
    if(type==='receipt'&&!isReplay()&&state.native?.previous){
      content.body='<p class="note warning">Previous completed experiment, not a prediction for the current photograph or draft. Its original input binding is retained below.</p>'+content.body;
    }
    drawer.innerHTML=`<div class="drawer-head"><h2 id="drawer-title">${esc(content.title)}</h2><button class="icon-button" data-action="close" aria-label="Back to photo">${icon('close',19)}</button></div><div class="drawer-body">${content.body}<div class="drawer-buttons"><button class="primary" data-action="close">Back to photo ${icon('arrow',17)}</button></div></div>`;
    if(!drawer.open)drawer.showModal();drawer.scrollTop=0;
    drawer.querySelector('[data-action="close"]')?.focus();
    if(type==='native')initNative();
  }
  function closeDrawer(){drawer.close();drawerType=null;const target=lastFocus?.isConnected?lastFocus:root.querySelector('[data-focus="'+CSS.escape(lastFocus?.dataset?.focus||'')+'"]')||document.getElementById('workspace');target?.focus({preventScroll:true});}
  function teachingExplanation(){
    return {title:'A different lesson, earlier in training',body:`<p class="eyebrow">Teaching explanation · not live training</p><div class="drawer-lead">The same small architecture.<br>A more specific lesson.</div><h3>A · ordinary teaching</h3><p>Both recipes include the supervised class lesson. Ordinary distillation also guides the fused student answer with a global teacher target.</p><h3>B · corresponding-view teaching</h3><p>B retains that global lesson and adds teacher targets for corresponding student views. The student can learn from more specific views during earlier training. The weights in A17 and B17 were fitted separately.</p><div class="note">In the workbench, both students receive the same photograph and return their own completed predictions. Changing the photograph does not retrain either student. No teacher runs during inference.</div><h3>What the retained pictures can show</h3><p>The pack includes ten actual 224 × 224 student captures from a separate historical B17 input. They are not captures of photographs 74, 4 or 254, and are not individually scored predictions. Exact missing teacher-view pixels remain unavailable.</p><button class="secondary" data-action="drawer" data-value="historical-captures">Open that separate retained input ${icon('arrow',15)}</button><div class="source-links">${sourceLink('/contact/#/tomato/light-table?tool=teaching','Explore teaching in the preserved app')}${sourceLink('/retained/evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md','Fixed-study methods')}${sourceLink('/retained/evidence/native-demo/native-example-checks.json','A17 / B17 native output identities')}</div>`};
  }
  function drawerContent(type){
    if(type==='receipt'&&state.task==='flowers'&&tenViewOpen){
      const ctx=tenViewContext(),r=ctx.result;
      if(!r)return {title:branchReceiptTitle(ctx),body:`<p>${esc(ctx.unavailableReason)}</p><p>No scores have been substituted.</p>`};
      const selected=tenView.mode==='overview'?'Whole':tenView.mode==='detail'?'Nine details':'Together';
      return {title:'This photograph, these measured branches',body:`<p class="eyebrow">${esc(ctx.evidenceLabel)}</p><p>The instrument is showing <strong>${esc(selected)}</strong>. It selects an existing output; it does not run a model or change the combination.</p><div class="receipt-code">Photograph SHA-256\n${esc(ctx.image.sha256)}\n\nCompleted request\n${esc(r.request_id)}</div>${['A','B'].map(k=>{const m=r.models[k];return `<h3>${k}17 · ${k==='A'?'ordinary teaching':'corresponding-view teaching'}</h3><div class="receipt-code">${esc(m.model.id)}\n${esc(m.model.checkpoint_sha256)}</div>${[['Whole',m.branches.overview_probabilities],['Nine details · pooled',m.branches.detail_probabilities],['Together · recorded final',m.prediction.probabilities]].map(([label,values])=>`<details><summary>${label}: all 102 scores</summary><div class="score-vector"><table><thead><tr><th>Class</th><th>Raw score</th></tr></thead><tbody>${values.map((v,i)=>`<tr><td>${esc(classLabel('flowers',i))}</td><td>${v}</td></tr>`).join('')}</tbody></table></div></details>`).join('')}`;}).join('')}<div class="note">The nine detail inputs produce one pooled detail vector. Individual tile predictions and attention weights are not present. The final vector is the recorded equal mean of the whole-view and detail probabilities. Scores are uncalibrated and closed-set.</div><button class="secondary" data-action="export">Export this exact branch binding</button>`};
    }
    const s=D.flowers.study, c=s.contrasts['B-A'];
    if(type==='receipt'&&!isReplay()&&!isLive()){
      const candidate=nativeRow().candidate,pending=session.getSnapshot().pending;
      return {title:'No completed experiment',body:`<p>The current photograph has no completed local result. Saved predictions are available only through explicitly selected saved replay.</p><div class="receipt-code">${candidate?'Current candidate: '+esc(candidate.image.name)+'\nInput SHA-256: '+esc(candidate.image.sha256):'No verified candidate image yet.'}${pending?'\nUnresolved request: '+esc(pending.requestId):''}</div><p>Drafts remain unscored. This export records candidate, draft and known request ownership, not an invented model answer.</p><button class="secondary" data-action="export">Export current experiment</button>`};
    }
    if(type==='study')return {title:'What changed across the study?',body:`<p class="eyebrow">Completed official test · A versus B</p><div class="drawer-lead">A better lesson helped<br>the compact recognizer.</div><div class="evidence-number">${pp(c.mean_macro_difference)}<small>percentage points</small></div><p class="interval">Mean macro recall · 98.75% conditional basic interval<br>[${pp(c.macroRecallInterval.bounds[0],4)}, ${pp(c.macroRecallInterval.bounds[1],4)}] pp</p><div class="study-chart" aria-label="Mean macro recall, zero to one hundred percent">${['A','B'].map(k=>`<div class="study-chart-row ${k.toLowerCase()}"><span>${k==='A'?'A · ordinary':'B · matched'}</span><div class="bar-track"><span style="width:${s.arms[k].macroRecall.mean*100}%"></span></div><strong>${pct(s.arms[k].macroRecall.mean,4)}</strong></div>`).join('')}<div class="chart-axis"><span>0%</span><span>100%</span></div></div><p><strong>6,149 photographs · 102 classes · 3 separately fitted seeds.</strong> Macro recall averages the recall of each class. It is different from overall accuracy; the three seeds are not an ensemble.</p><div class="gain-harm"><div><strong>${c.seed_photo_totals.corrections.toLocaleString()}</strong><span>corrections · A wrong → B right</span></div><div><strong>${c.seed_photo_totals.regressions.toLocaleString()}</strong><span>regressions · A right → B wrong</span></div></div><p>These are <strong>seed–photograph outcomes</strong> across 18,447 paired decisions. The same photograph occurs under three seeds; these counts are not unique independent photographs.</p><div class="note">The selected photograph in the workbench is one seed-17 example. The study above comes from the completed evaluation, not from these three demonstration photographs.</div><h3>The boundary of the claim</h3><p>Corresponding-view teacher guidance improved the compact recognizer on average in this Flowers study. It does not show a measured gain for Tomato or establish field diagnosis.</p><h4>Other completed comparisons stay visible</h4><table><thead><tr><th>Contrast</th><th>Mean macro change</th><th>98.75% interval</th></tr></thead><tbody>${['C-B','C-D'].map(k=>{const x=s.contrasts[k];return `<tr><td>${k} · ${k==='C-B'?'add relative term':'pairing control'}</td><td>${pp(x.mean_macro_difference,4)} pp</td><td>[${pp(x.macroRecallInterval.bounds[0],4)}, ${pp(x.macroRecallInterval.bounds[1],4)}]</td></tr>`;}).join('')}</tbody></table><p>C−D did not pass the directional/all-seed rule. This does not establish the pairing-specific mechanism or equivalence. The adaptive study did not meet all four benefit criteria; the later feature-transfer experiment was negative and was not promoted.</p><div class="source-links">${sourceLink('/contact/#/flowers/phases/fixed?population=canonical&contrast=b-a','Explore gains, harms and all classes','retained tool')}${sourceLink(s.reportUrl,'Official-test findings')}${sourceLink(s.sourceUrl,'Exact analysis JSON')}${sourceLink('/retained/replay/teaching/b-a-correction.json','All 1,182 correction records','JSON')}${sourceLink('/retained/replay/teaching/b-a-regression.json','All 417 regression records','JSON')}</div><button class="secondary" data-action="drawer" data-value="negative">Open the negative findings ${icon('arrow',15)}</button>`};
    if(type==='negative')return {title:'The findings that set the limits',body:`<p>The positive A→B result stands alongside the control and follow-up results. These populations and protocols must stay separate.</p><h3>Pairing control</h3><p>C−D was +0.1764 percentage points in mean macro recall; its 98.75% interval was [−0.0692, +0.4194]. The directional/all-seed rule failed. This does not prove the proposed pairing-specific mechanism.</p><h3>Adaptive teaching</h3><p>Twelve fixed runs, three original continuations and nine cost matches were completed. The four benefit criteria were not all met. Near-zero measurement-qualified feedback is not near-zero classification accuracy.</p><h3>Supplementary Bridge comparisons</h3><p>VM/REL validation comparisons remain supplementary. They do not repair the original failed adaptive gates or provide a new official-test confirmation.</p><h3>Feature transfer</h3><p>F−C was −0.457516 percentage points on average, with a 95% interval [−1.111111, +0.196078]. All three seeds were negative. The branch was not promoted.</p><div class="source-links">${sourceLink('/retained/evidence/reports/FLOWERS102_FINAL_TEST_FINDINGS.md','Fixed study and pairing control')}${sourceLink('/retained/evidence/reports/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md','Adaptive study findings')}${sourceLink('/retained/evidence/reports/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md','Supplementary Bridge')}${sourceLink('/retained/evidence/feature-transfer/feature-transfer-report.md','Feature-transfer final report')}</div>`};
    if(type==='research')return {title:'The research behind the image',body:`<p>The workbench connects a practical input problem with a controlled teaching study. These links keep the existing LeafLab instruments and full records available.</p><div class="source-links">${sourceLink('/tools/','Open the preserved A-092 app','existing tools')}${sourceLink('/contact/#/tomato/light-table','Tomato image tools','existing route')}${sourceLink('/contact/#/tomato/light-table?tool=teaching','Flowers teaching inputs','existing route')}${sourceLink('/contact/#/flowers/phases/fixed?population=canonical&contrast=b-a','Flowers study comparison','existing route')}${sourceLink('/docs/PRESENTER_SCRIPT.md','Five-minute presenter script','operated research route')}${sourceLink('/docs/PRESENTATION_RUN_OF_SHOW.md','Three-member run of show','23 minutes')}</div><h3>Stay with this photograph</h3><div class="drawer-buttons"><button class="secondary" data-action="drawer" data-value="study">Whole Flowers study</button><button class="secondary" data-action="drawer" data-value="negative">Negative findings</button><button class="secondary" data-action="drawer" data-value="receipt">Current source & scores</button><button class="secondary" data-action="drawer" data-value="pixels">Model input / teaching</button></div><h3>What is happening here?</h3><p><strong>Saved replay:</strong> exact supplied input pixels and stored model outputs. <strong>Native execution:</strong> available only in an admitted local installation with the original frozen weights. <strong>Illustration:</strong> the explanation of how lessons differ. <strong>Proposed:</strong> any calibration or rejection extension; none is measured here.</p><p>Photographs and reference images retain their original source rights. This package is for private educational review. Class references are training examples, not nearest neighbours, attention maps or diagnostic standards.</p><div class="source-links">${sourceLink('/docs/PRESERVATION_MAP.md','What was kept, changed and moved')}${sourceLink('data/asset-bindings.json','Exact photograph hashes and source bindings','manifest')}${sourceLink('/docs/DECISIONS_AND_NEXT_EXPERIMENT.md','Build decisions and next experiment','proposal')}</div>`};
    if(type==='tomato-screen')return {title:'The wider Tomato evidence',body:`<p>The close-view example was selected to make input sensitivity visible. It is not a new or representative evaluation.</p><h3>Public photographs: 5 of 10 matched</h3><table><thead><tr><th>Source category</th><th>Matches</th></tr></thead><tbody><tr><td>Late blight</td><td>4 / 7</td></tr><tr><td>Early blight</td><td>1 / 1</td></tr><tr><td>Leaf mold</td><td>0 / 2</td></tr></tbody></table><p>This small public diagnostic screen mixes different source-label strengths. It does not establish field accuracy.</p><h3>Background changes: zero label flips</h3><p>Twelve exposed photographs, 36 recorded inputs, and no top-label flips. That separate result is preserved; it is not the crop comparison shown on this workbench.</p><h3>Historical development comparison</h3><p>The compact model matched 133 of 138 source labels; Qwen A43 matched 121 of 138. These were exposed development photographs under different input pipelines. They are not an identical-input causal comparison or a field benchmark.</p><div class="source-links">${sourceLink('/contact/#/tomato/public-check','Open all ten public photographs','retained tool')}${sourceLink('/retained/evidence/frozen-source-data/tomato_public/summary.json','Public screen summary','JSON')}${sourceLink('/retained/evidence/frozen-source-data/tomato_context/summary.json','Background screen summary','JSON')}${sourceLink(tcase().sourceUrl,'Original / crop records','JSON')}</div>`};
    if(type==='teaching')return teachingExplanation();
    if(type==='pixels'&&!isReplay()&&state.task==='flowers'){
      const done=nativeRow().pair;
      const historical='<button class="secondary" data-action="drawer" data-value="teaching">Historical teaching explanation · separate</button>';
      if(!done||!session.isCurrent('flowers','pair'))return {title:'No current Flowers capture receipt',body:'<p>This candidate has no matching completed native pair. A draft or changed photograph is not assigned another request’s captures. Any previous pair remains retained under its own source receipt.</p>'+historical};
      const candidate=done.capture.candidate,pair=done.result,views=pair.models.B.views;
      return {title:'Actual Flowers input receipt',body:`<p class="eyebrow">Current completed native pair · A17 + B17</p><p>These ten captures belong to this exact request and original input. Returned A/B capture equality was checked by the adapter. They are student preprocessing pixels, not teacher images, attention or individual view predictions.</p>${photo(candidate.image.preview,'Exact original photograph for this completed native pair','class="photo-enlargement"')}<div class="receipt-code">Request: ${esc(done.envelope.requestId)}\nOriginal input SHA-256: ${esc(candidate.image.sha256)}\nOriented original: ${candidate.width} × ${candidate.height} px\nA checkpoint: ${esc(pair.models.A.model.checkpoint_sha256)}\nB checkpoint: ${esc(pair.models.B.model.checkpoint_sha256)}</div><div class="capture-grid">${views.map((view,i)=>`<figure>${photo('data:'+view.mime+';base64,'+view.data_base64,'Actual native pair '+view.kind+' capture '+i)}<figcaption>${i===0?'OVERVIEW':'DETAIL '+i} · ${view.width}×${view.height}</figcaption></figure>`).join('')}</div>${historical}`};
    }
    if(type==='pixels'&&!isReplay()&&!isLive())return {title:'Candidate input · no completed inference',body:'<p>A draft has no model captures or prediction. Run the whole photograph first, then explicitly run a crop. No saved model pixels were assigned to this candidate.</p>'};
    if(type==='pixels'){
      if(state.task==='tomato'&&isLive()){
        const r=state.native.record, views=r.views||[];
        return {title:'Your input to the frozen recognizer',body:`<p>The live result belongs to these exact submitted bytes. The model weights did not change.</p>${photo(state.native.image.url,'Exact native input','class="photo-enlargement"')}<div class="receipt-code">Input SHA-256\n${esc(state.native.image.sha256)}\nRequest: ${esc(state.native.requestId)}</div><h3>Preprocessing captures</h3>${views.length?`<div class="capture-grid">${views.map((v,i)=>`<figure>${photo('data:'+v.mime+';base64,'+v.data_base64,'Actual native student input '+i)}<figcaption>VIEW ${String(i+1).padStart(2,'0')}</figcaption></figure>`).join('')}</div>`:'<p>This native endpoint did not return view pixels. They are unavailable here; no saved photograph or illustrative pixels are substituted.</p>'}<p>These are input pixels, not learned attention, lesion masks or individual view predictions.</p>`};
      }
      if(state.task==='tomato'&&!isLive()){
        const v=tview();
        const views=Array.isArray(v.views)?v.views:[];
        return {title:'What entered the recognizer',body:`<p class="eyebrow">Exact saved input · ${esc(viewNames[state.view])}</p><p>The selected image is ${v.input.width} × ${v.input.height} pixels${v.region?` from bounds [${v.region.join(', ')}] in the 828 × 500 source photograph`:'.'}. The trained checkpoint stays fixed.</p>${photo(v.input.url,'Exact selected input','class="photo-enlargement"')}<h3>Ten model input captures</h3><p>These retained 224 × 224 preprocessing captures belong to this exact saved input. They show pixels submitted to the compact model. They are not attention maps, individual view predictions, or lesion masks.</p>${views.length?`<div class="capture-grid">${views.map((v,i)=>{const src=v.image?.url||v.url||v.asset?.url||v.input?.url;return src?`<figure>${photo(src,`Actual input capture ${i+1}`)}<figcaption>VIEW ${String(i+1).padStart(2,'0')}</figcaption></figure>`:'';}).join('')}</div>`:'<p>Open the source record for the retained model input captures.</p>'}<div class="receipt-code">Checkpoint: ${esc(v.model.checkpoint_sha256)}\nPreprocessing: ${esc(v.model.preprocessing_id)}\nInput: ${esc(v.input.sha256)}</div><div class="source-links">${sourceLink(v.sourceUrl,'Read the exact saved record')}</div>`};
      }
      return teachingExplanation();
    }
    if(type==='historical-captures'){
      const e=D.flowers.preprocessingExample,vs=e?.views||e?.captures||[];
      return {title:'A separate retained student-input example',body:`<div class="note warning">These images are from the separate historical B17 capture, not the flower selected in the workbench. They show student input pixels, not attention, teacher pixels or individual predictions.</div><div class="capture-grid">${vs.map((v,i)=>{const src=v.image?.url||v.url||v.asset?.url||v.input?.url;return src?`<figure>${photo(src,`Separate historical student capture ${i+1}`)}<figcaption>VIEW ${String(i+1).padStart(2,'0')}</figcaption></figure>`:'';}).join('')}</div><p>The original photograph and exact teacher captures are not supplied for this retained example. No replacement images were generated.</p><div class="source-links">${sourceLink('/contact/#/tomato/light-table?tool=teaching','Open the original teaching instrument')}</div>`};
    }
    if(type==='receipt'&&!isReplay()&&!isLive())return {title:'Candidate only · no native result',body:`<p>No admitted native result exists for this candidate. Saved replay is a separate explicit mode; a draft is not assigned a stored prediction.</p><p>${esc(nativeStatus())}</p>`};
    if(type==='receipt'){
      const live=isLive();
      const record=live?state.native.record:state.task==='tomato'?tview():fcase();
      const img=live?state.native.image:imageFor();
      const models=state.task==='tomato'?[['Compact',record]]:[['A17',record.models.A],['B17',record.models.B]];
      return {title:'This image, these exact results',body:`<p class="eyebrow">${live?'Completed local CPU inference':'Saved replay · previously recorded execution'}</p><p>${live&&state.native.previous?'This is a previous completed input, not the current draft or candidate. ':''}The completed image, input hash, model identity and score vector are bound together. The workbench never assigns a saved result to a new upload.</p><div class="receipt-code">Input SHA-256\n${esc(img.sha256)}\n\nRequest\n${esc(live?state.native.requestId:record.requestId)}\n\n${live?'Native execution':'Replay only; no model executed in this workbench'}</div>${models.map(([label,m])=>`<h3>${label}</h3><div class="receipt-code">${esc(m.model?.id || 'Native admitted model')}\nCheckpoint SHA-256\n${esc(m.model?.checkpoint_sha256 || 'See exported native record')}\nPreprocessing: ${esc(m.model?.preprocessing_id || 'See native record')}</div><details><summary>Complete ${m.prediction.probabilities.length}-class raw score vector</summary><div class="score-vector"><table><thead><tr><th>Class</th><th>Raw probability</th></tr></thead><tbody>${m.prediction.probabilities.map((v,i)=>`<tr><td>${esc(classLabel(state.task,i))}</td><td>${esc(v)}</td></tr>`).join('')}</tbody></table></div></details>`).join('')}<div class="note">Scores are uncalibrated and closed-set. Class-reference photographs are fixed training examples, not retrieved neighbours or an explanation of model attention.</div><div class="drawer-buttons"><button class="secondary" data-action="export">Export current binding ${icon('diagonal',15)}</button></div><div class="source-links">${!live?sourceLink(record.sourceUrl||tcase().sourceUrl,'Read the original supplied result'):''}${sourceLink('data/asset-bindings.json','Asset SHA-256 manifest','JSON')}</div>`};
    }
    if(type==='help')return {title:'Operate a real input investigation',body:`<ol><li>Run the whole Tomato photograph to pin its actual answer.</li><li>Draw a crop on the original. Move it with the pointer or focused arrow keys; Alt+arrows resize, Shift uses10px.</li><li>Run the crop. Compare its actual returned pixels and all three raw scores with the original.</li><li>Adjust the draft and run another crop. The old completion stays labelled previous.</li><li>Switch to Flowers and explicitly Compare A17 + B17. Try both a correction and the regression.</li><li>Open the whole study and negative findings; return to the same input.</li></ol><p>Own JPEG/PNG/WebP photos are supported. Their labels are unknown. Crop truth is also unknown; the whole-photo source label is not a crop diagnosis.</p><div class="shortcut-list"><kbd>T / G</kbd><span>Tomato / Flowers</span><kbd>1 /2 /3</kbd><span>Choose draft starting bounds or a supplied flower; no inference</span><kbd>Arrows</kbd><span>Move the focused crop; Alt resizes, Shift uses10px</span><kbd>Tab</kbd><span>Reach all controls; Space/Enter activates only the focused native button</span><kbd>Esc</kbd><span>Close the research drawer</span></div><p>Saved replay must be explicitly chosen. Startup, selection, drawing, detours and replay never submit a model job. Uncertain work is recovered with GET on its known ID, never a duplicate POST.</p>`};
    if(type==='native')return {title:'Use the admitted local model',body:`<p>Run a new photograph only when LeafLab’s authenticated native installation has the original admitted frozen weights. This portable package carries real saved results; it does not contain the model weights.</p><div class="quality-line"><strong>Task: ${state.task==='tomato'?'Tomato · 3 classes':'Flowers · A17 and B17'}</strong><span id="native-readiness">Checking the local service…</span></div><label class="native-upload"><span>${icon('upload',24)}</span><span>Choose one image<br><input type="file" id="native-file" accept="image/jpeg,image/png,image/webp"></span></label><div id="native-preview-area"></div><p class="native-state" id="native-state">The current completed result stays in the workbench while a new request is prepared.</p><div class="native-actions"><button class="primary" id="native-run" data-action="native-run" disabled>Run frozen model ${icon('arrow',16)}</button><button class="secondary" id="native-recover" data-action="native-recover" hidden>Recover same request</button></div><p class="native-progress" id="native-progress"></p><div class="note">No source label is inferred for your upload. A failed or interrupted run never becomes a fabricated success. Return explicitly to a supplied tray example to use saved replay.</div><div class="source-links">${sourceLink('/docs/INTEGRATION.md','Exact native installation and required assets')}${sourceLink('/retained/evidence/native-demo/PINNED_ASSET_MANIFEST.json','Pinned original model identities','manifest')}</div>`};
    return {title:'LeafLab',body:'<p>This record is unavailable.</p>'};
  }
  function classLabel(task,i){
    const item=(task==='tomato'?D.tomato.classNames:D.flowers.classNames)[i];
    if(typeof item==='string')return item.replaceAll('_',' ');
    return item?.display_name||item?.name||item?.label||`Class ${i}`;
  }
  function showReference(id){
    const ref=[...D.references.tomato,...D.references.flowers].find(x=>x.id===id);if(!ref)return;
    openDrawer('reference',{title:titleCase(ref.display_name),body:`<p class="eyebrow">Training class reference</p>${photo(ref.image.url,`${ref.display_name} training reference`,'class="photo-enlargement"')}<p>${esc(ref.credit)}. This is a fixed example of the predicted category. It is not a nearest neighbour, an attention map, or evidence of why this model returned that category.</p><div class="receipt-code">${esc(ref.id)}\nSplit: ${esc(ref.split)}\nSHA-256: ${esc(ref.image.sha256)}</div><p>${esc(ref.rights)}</p>`});
  }
  function exportBinding(){
    if(state.task==='flowers'&&tenViewOpen){
      const context=tenViewContext(),payload={schema:'leaflab.ten-view-binding.v1',display_mode:isReplay()?'saved_replay':'completed_native_pair',view:tenView.mode,image:context.image,reference:context.reference,request_id:context.requestId,result:context.result||null,unavailable_reason:context.unavailableReason||null,limitations:['No inference is triggered by this instrument.','Detail probabilities belong to all nine pooled detail views; no per-tile scores are available.','Together displays the recorded fixed 50/50 probability fusion.','Raw scores are closed-set and uncalibrated; own-photo truth remains unknown.']};
      const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='leaflab-ten-view-binding.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);toast('The measured branch vectors and exact current binding were exported.');return;
    }
    if(!isReplay()){const payload=session.export(state.task),url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='leaflab-'+state.task+'-experiment-binding.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);toast('Current candidate, actual completed inputs and request bindings exported; drafts remain unscored.');return;}
    const record=isLive()?state.native:state.task==='tomato'?{mode:'saved_replay',source:tcase().sourceUrl,reference:tcase().reference,record:tview()}:fcase();
    const payload={schema:'leaflab.presenter-binding.v1',task:state.task,mode:isLive()?'live_inference':'saved_replay',image:imageFor(),record};
    const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=`leaflab-${state.task}-${isLive()?'native':state.task==='tomato'?tview().id:fcase().imageId}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);toast('The exact current binding was exported as JSON.');
  }
  function updateNativeDrawer(){
    if(drawerType!=='native')return;
    const row=nativeRow(),snapshot=session.getSnapshot();
    const readiness=document.getElementById('native-readiness');if(readiness)readiness.textContent=row.checking?'Checking metadata…':row.ready?'Metadata available · no eager model load':'Native unavailable';
    const status=document.getElementById('native-state');if(status)status.textContent=nativeStatus();
    const run=document.getElementById('native-run');if(run)run.disabled=!session.canRun(state.task,state.task==='tomato'?'original':'pair');
    const recover=document.getElementById('native-recover');if(recover){recover.hidden=!snapshot.pending;recover.disabled=session.running;}
    const progress=document.getElementById('native-progress');if(progress)progress.textContent=snapshot.pending?'Known request '+snapshot.pending.requestId+' · recovery is GET-only.':'';
  }
  async function initNative(){await session.check(state.task);updateNativeDrawer();}
  async function prepareUpload(file){
    if(!file)return;const task=state.task,epoch=++selectionEpoch,token=session.beginSelection(task);
    try{
      const prepared=await prepareNativeImage(file),image=await fetchImage(prepared.preview);
      const accepted=session.acceptSelection(task,token,{image:prepared,width:image.naturalWidth,height:image.naturalHeight,source:null});
      if(accepted&&epoch===selectionEpoch&&state.task===task){session.setReplay(task,false);state.compared=false;render();announcement('Own photograph prepared. Its source label is unknown. No inference was made.');}
      updateNativeDrawer();
    }catch{session.failSelection(task,token);toast('The new file could not be prepared; prior completed outputs remain bound to their earlier input.');}
  }
  function normalizeNative(done){
    const envelope=done.envelope,result=envelope.result,record=envelope.task==='tomato'?result.demo_result:result;
    const input=envelope.task==='tomato'?result.input:{sha256:envelope.image.sha256,width:result.input.width,height:result.input.height,mime:envelope.image.mime,data_base64:envelope.image.encoded};
    return {task:envelope.task,kind:done.capture.kind,requestId:envelope.requestId,name:done.capture.candidate.image.name,image:{url:'data:'+input.mime+';base64,'+input.data_base64,sha256:input.sha256,width:input.width,height:input.height},record,envelope,previous:!session.isCurrent(envelope.task,done.capture.kind),region:done.capture.region};
  }
  async function runNative(kind){
    if(pointerGesture){toast('Finish the crop draft before running.');return;}
    focusWorkspace();
    try{
      if(kind==='recover')await session.recover();
      else if(kind==='crop')await session.runCrop();
      else if(state.task==='flowers')await session.compareFlowers();
      else await session.runOriginal();
      clearToast();
      announcement('Actual native request completed. Its own pixels, request ID and scores are retained.');
      if(drawerType==='native')updateNativeDrawer();
    }catch(error){toast(session.getSnapshot()[state.task].error||error.message||'The native run could not complete. No saved result was substituted.');updateNativeDrawer();}
  }
  async function fullscreen(){try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}catch{toast('Full screen is unavailable here. Use your browser’s full-screen command.');}}
  function reset(){workbench.select('crop');tenViewOpen=false;selectionEpoch++;state.task='tomato';state.view=0;state.flower=0;state.compared=false;session.setReplay('tomato',false);if(drawer.open)closeDrawer();void choose({task:'tomato',view:0});announcement('Tomato original selected. Completed outputs and unresolved request IDs are preserved; no inference ran.');}
  function action(el){
    const act=el.dataset.action,v=el.dataset.value;
    if(act==='tool')return selectTool(v);
    if(act==='workspace'){const id=workbench.tools[v];return id?selectTool(id):undefined;}
    if(act==='image-return')return returnToImage();
    if(act==='ten-view'){
      if(!canPullApart())return;
      if(state.task!=='flowers')return choose({task:'flowers'}).then(()=>action({dataset:{action:'ten-view'}}));
      workbench.select('branches');
      if(isReplay()&&tenReceipts.get(fcase().id)?.error)tenReceipts.delete(fcase().id);
      focusWorkspace();tenViewOpen=true;tenViewFocusPending=true;render();announcement('Pull apart the recorded answer. Drag across three fixed views; no model or training runs.');return;
    }
    if(act==='journey-flowers'){
      workbench.select('compare');
      const replay=isReplay();tenViewOpen=false;session.setReplay('flowers',replay);
      return choose({task:'flowers'}).then(()=>{focusWorkspace();announcement('Tomato inputs and results are retained. Flowers compares two differently taught students; '+(replay?'saved replay continues.':'Compare remains an explicit local CPU action.'));});
    }
    if(act==='task'){workbench.select(v==='flowers'?'compare':'crop');tenViewOpen=false;tenViewFocusPending=false;return choose({task:v});}
    else if(act==='view')return choose({task:'tomato',view:Number(v)});
    else if(act==='flower')return choose({task:'flowers',flower:Number(v)});
    else if(act==='compare'){if(isReplay()){state.compared=true;render();announcement('Both saved students explicitly revealed; no model ran.');}else void runNative('pair');}
    else if(act==='drawer'){if(v==='research')return openEvidence('/research');openDrawer(v);}
    else if(act==='close')closeDrawer();
    else if(act==='reset')reset();
    else if(act==='motion'){state.reduced=!state.reduced;document.documentElement.classList.toggle('reduced-motion',state.reduced);sendEvidenceMotion();render();}
    else if(act==='fullscreen')fullscreen();
    else if(act==='reference')showReference(v);
    else if(act==='export')exportBinding();
    else if(act==='run-original'||act==='native-run'){session.setReplay(state.task,false);return runNative('original');}
    else if(act==='run-crop')return runNative('crop');
    else if(act==='check-native')void session.check(state.task);
    else if(act==='replay'){selectionEpoch++;session.setReplay(state.task,true);state.compared=false;render();announcement('Saved replay explicitly selected. No model ran.');}
    else if(act==='native-mode'){session.setReplay(state.task,false);if(nativeRow().candidate)render();else void choose({task:state.task});}
    else if(act==='center-crop'){
      const candidate=nativeRow().candidate;if(!candidate)return;
      try{commitCropDraft([Math.floor(candidate.width/4),Math.floor(candidate.height/4),Math.ceil(candidate.width*3/4),Math.ceil(candidate.height*3/4)]);}catch(error){toast(error.message);}
    }
    else if(act==='apply-bounds'){
      const values=['left','top','right','bottom'].map(name=>{const value=document.getElementById('crop-'+name).value;return value.trim()?Number(value):NaN;});
      try{const changed=commitCropDraft(values);announcement(changed?'Crop draft applied. No inference was made.':'Crop bounds unchanged. No inference was made.');}catch(error){toast(error.message);}
    }
    else if(act==='native-recover')void runNative('recover');
    else if(act==='native-show'){session.setReplay(state.task,false);render();closeDrawer();}
  }
  root.addEventListener('change',event=>{if(event.target.id==='experiment-file')void prepareUpload(event.target.files[0]);});
  root.addEventListener('focusout',()=>{queueMicrotask(()=>{if(deferredRender&&!pointerGesture&&!document.activeElement?.closest('.coordinate-controls')){deferredRender=false;render();}});});
  root.addEventListener('dragover',event=>{if(event.dataTransfer?.types.includes('Files'))event.preventDefault();});
  root.addEventListener('drop',event=>{if(event.dataTransfer?.files.length){event.preventDefault();if(event.dataTransfer.files.length===1)void prepareUpload(event.dataTransfer.files[0]);else{session.failSelection(state.task,session.beginSelection(state.task));toast('Choose one photograph at a time. No model ran.');}}});
  function evidenceLink(e){const href=e.target.closest('a[href]')?.getAttribute?.('href');if(!href?.startsWith('/contact/#/'))return false;const path=href.slice('/contact/#'.length);if(!evidenceRoute(path))return false;e.preventDefault();openEvidence(path);return true;}
  root.addEventListener('click',e=>{const el=e.target.closest('[data-action]');if(el)return action(el);evidenceLink(e);});
  drawer.addEventListener('click',e=>{const el=e.target.closest('[data-action]');if(el)action(el);else if(evidenceLink(e))return;else if(e.target===drawer&&e.clientX<drawer.getBoundingClientRect().left)closeDrawer();});
  drawer.addEventListener('change',e=>{if(e.target.id==='native-file')prepareUpload(e.target.files[0]);});
  drawer.addEventListener('cancel',()=>{drawerType=null;});
  document.addEventListener('keydown',e=>{
    if(e.altKey||e.ctrlKey||e.metaKey||e.repeat||drawer.open||e.target.closest('input,textarea,select,[contenteditable]'))return;
    const key=e.key.toLowerCase();
    if(e.target.closest('[role="tab"]')&&['arrowleft','arrowright','home','end'].includes(key)){
      e.preventDefault();const steps=['tomato','flowers','research'],index=steps.indexOf(workbench.workspace);
      const step=key==='home'?steps[0]:key==='end'?steps.at(-1):steps[(index+(key==='arrowleft'?-1:1)+steps.length)%steps.length];
      Promise.resolve(action({dataset:{action:'workspace',value:step}})).then(()=>root.querySelector(`[data-workspace="${step}"]`)?.focus({preventScroll:true}));return;
    }
    if(key==='t'){e.preventDefault();action({dataset:{action:'task',value:'tomato'}});}
    else if(key==='g'){e.preventDefault();action({dataset:{action:'task',value:'flowers'}});}
    else if(['1','2','3'].includes(key)&&!workbench.evidenceOpen){e.preventDefault();if(tenViewOpen&&state.task==='flowers')tenView.setMode(['overview','detail','fused'][Number(key)-1]);else if(state.task==='tomato')choose({view:Number(key)-1});else choose({flower:Number(key)-1});}
    else if(key==='r'){e.preventDefault();reset();}
    else if(key==='f'){e.preventDefault();fullscreen();}
  });
  if(nativeDisplayEntry){
    try{
      displayStore=new PresenterDisplayStore(window.sessionStorage);
      const sources=D.tomato.cases.map(item=>({kind:'supplied',id:item.id,sha256:item.sourceImage.sha256,reference:item.reference}));
      displayRestored=await displayStore.restore(session,{sources});if(displayRestored)state.view=displayRestored.view;
    }catch(error){displayError=error.message;session.patch('tomato',{error:displayError});}
  }
  function preserveDisplaySession(){
    if(!nativeDisplayEntry)return;
    if(displayError||!displayStore)throw new Error(displayError||'Keep this page and export its source/results; native display storage is unavailable.');
    displayStore.save(session,state.view);
  }
  if(nativeDisplayEntry)window.addEventListener('beforeunload',event=>{try{preserveDisplaySession();}catch(error){toast(error.message);event.preventDefault();event.returnValue='';}});
  render();
  void session.check('tomato');void session.check('flowers');if(!displayRestored&&!displayError)void prepareSupplied('tomato');
  [...baseVariants.map(v=>v.input.url),...flowerCases.map(c=>c.image.url)].forEach(src=>fetchImage(src).catch(()=>{}));
  function executionContext(){
    const snapshot=session.getSnapshot(),task=state.task,row=snapshot[task],candidate=row.candidate,done=activeCompletion();
    const kind=done?.capture.kind,current=done?session.isCurrent(task,kind):false;
    const working=snapshot.working?.task===task?snapshot.working:null,pending=snapshot.pending?.task===task?snapshot.pending:null;
    const execution=working?(working.status==='checking'?'preparing':working.status):pending?'uncertain':row.reading?'preparing':row.inputError||row.error?'failed':done?current?'completed':'previous':'idle';
    const supplied=candidate?.source?.id,photo=task==='tomato'?D.tomato.cases.find(c=>c.id===supplied):D.flowers.cases.find(c=>c.id===supplied);
    const image=task==='tomato'?photo?.sourceImage:photo?.image;
    const source=candidate?Object.freeze({caseId:supplied||'upload-'+candidate.image.sha256,sourceHash:candidate.image.sha256,title:candidate.image.name,imageURL:image?.sha256===candidate.image.sha256?image.url:undefined}):null;
    const models=(task==='tomato'?[{...MODEL_PINS.tomato,name:'Tomato Compact · three classes'}]:[{...MODEL_PINS.A,name:'A17 · Ordinary teaching'},{...MODEL_PINS.B,name:'B17 · View-matched teaching'}]).map(model=>Object.freeze({...model,available:row.ready===true}));
    return Object.freeze({mode:row.replay?'saved':'native',execution,ready:row.ready,checking:row.checking,loading:row.reading,verified:Boolean(candidate&&!row.reading&&!row.inputError),source,models:Object.freeze(models),reason:row.reason,error:row.inputError||row.error,
      result:done?Object.freeze({requestId:done.envelope.requestId,kind,current,inputSha256:done.capture.candidate.image.sha256,region:done.capture.region?Object.freeze([...done.capture.region]):null}):null,
      nextAction:presenterNextAction({session,task,view:state.view,tool:workbench.current.id,inspecting:workbench.evidenceOpen||drawer.open,editing:Boolean(pointerGesture)})});
  }
  /* Read-only inspection hook for source/data checks; it does not operate the UI. */
  Object.defineProperty(window,'LEAFLAB_WORKBENCH',{value:Object.freeze({getState:()=>({workspace:workbench.workspace,tool:workbench.current.id,evidencePath:workbench.evidenceOpen?workbench.current.path:null,task:state.task,view:state.view,flower:state.flower,replay:isReplay(),draft:session.getSnapshot().tomato.draft,busy:session.busy,pending:session.getSnapshot().pending?.requestId||null,tenView:tenViewOpen?{mode:tenView.mode,available:Boolean(state.task==='flowers'&&tenViewContext().result)}:null,native:state.native?{task:state.native.task,requestId:state.native.requestId,previous:state.native.previous}:null,context:executionContext()}),preserveDisplaySession,schema:D.schema}),writable:false});
})();
