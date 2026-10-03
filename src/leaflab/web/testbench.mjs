import {testbenchView,savedTestsView,validateSelection,ready} from './testbench-view.mjs';
const root='/api/testbench', enc=encodeURIComponent;
const active=run=>['queued','running'].includes(run?.status);
const fileBase64=file=>new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error('Could not read this file.'));reader.readAsDataURL(file);});
async function previewBlob(url){const response=await fetch(url,{credentials:'same-origin'});if(!response.ok)throw Error('Recorded preview unavailable.');const blob=await response.blob();if(blob.type!=='image/jpeg'||blob.size>2*1024**2)throw Error('Preview exceeded its display bounds.');return {mime:'image/jpeg',image_base64:await fileBase64(blob)};}
function downloadFile(url){const link=document.createElement('a');link.href=url;link.download='';document.body.append(link);link.click();link.remove();}
export function createTestbench({api,main,notice=()=>{},isActive=()=>true,onOpen=()=>{},newId=()=>crypto.randomUUID(),readFile=fileBase64,download=downloadFile,loadPreview=null}){
 const state={screen:'testbench',capabilities:null,models:[],selection:{case_id:null,images:[]},run:null,samples:[],sampleIds:[],rejected:[],order:'differences',busy:false,loading:false,error:'',pending:null,includeImages:false,preview:null,runs:[],hasMore:false};
 let epoch=0,previewEpoch=0,polling=false,initialized=false,mounted=true;
 function clearPreview(){previewEpoch++;if(state.preview?.url)URL.revokeObjectURL(state.preview.url);state.preview=null;}
 function reveal(selector){if(mounted&&isActive())main.querySelector(selector)?.scrollIntoView?.({block:'start',behavior:'instant'});}
 function render(){if(mounted&&isActive()){
  const before=main.querySelector(':focus'),key=before?.id,data=before?.dataset||{};
  main.classList.remove('evidence-workspace','inspector-workspace','workbench','assistant-workspace');main.classList.add('testbench-page');main.innerHTML=state.screen==='testbench-saved'?savedTestsView(state):testbenchView(state);
  if(before)Array.from(main.querySelectorAll('input,select,button,summary')).find(node=>key?node.id===key:data.bench?node.dataset.bench===data.bench&&node.dataset.id===data.id&&node.dataset.view===data.view:data.benchSample?node.dataset.benchSample===data.benchSample:data.benchModel&&node.dataset.benchModel===data.benchModel)?.focus({preventScroll:true});
 }}
 function guard(){if(state.busy||state.pending)throw Error('Finish or reconcile the active request first.');}
 function running(){return active(state.run)||(state.run?.children||[]).some(active);}
 function acceptImport(value){const images=value.images||[value.image];if(!value.case_id||images.some(i=>!i?.image_id))throw Error('Import receipt was incomplete.');state.selection={case_id:value.case_id,images:[...state.selection.images.filter(i=>!images.some(n=>n.image_id===i.image_id)),...images]};}
 function accept(value,pending){if(pending.kind==='import')acceptImport(value);else if(pending.kind==='qwen'){if(epoch===pending.epoch&&state.run?.id===pending.parent){state.run={...state.run,children:[...(state.run.children||[]).filter(c=>c.id!==value.run.id),value.run]};}}else if(epoch===pending.epoch){clearPreview();state.run=value.run;}state.pending=null;}
 async function lookup(pending){return api(`${root}/${pending.kind==='import'?'imports':'runs'}/by-command/${enc(pending.body.command_id)}`);}
 async function submit(path,body,kind,parent=null){const pending={path,body,kind,parent,epoch};state.pending=pending;
  try{const value=await api(path,{method:'POST',body});accept(value,pending);return value;}
  catch(error){if(error.status&&error.status<500){state.pending=null;throw error;}
   try{const value=await lookup(pending);accept(value,pending);return value;}catch{throw Error('Request outcome is not confirmed. Use Check pending request; no duplicate will be submitted.');}}
 }
 async function work(fn){guard();state.busy=true;state.error='';render();try{return await fn();}catch(error){state.error=error.message;throw error;}finally{state.busy=false;render();}}
 async function enter(screen='testbench'){mounted=true;const mine=++epoch;state.screen=screen;state.loading=true;render();try{const caps=await api(`${root}/capabilities`);if(epoch!==mine)return;state.capabilities=caps;if(!initialized){state.models=['compact','dino'].every(m=>ready(caps.models?.[m]))?['compact','dino']:[];initialized=true;}if(screen==='testbench-saved')await loadSaved(false);}finally{if(epoch===mine){state.loading=false;render();}}}
 function leave(){epoch++;mounted=false;clearPreview();main.classList.remove('testbench-page');}
 async function samples(){const mine=epoch;const value=await api(`${root}/samples?offset=0&limit=20`);if(epoch===mine){state.samples=value.items||[];render();}}
 async function selectSamples(ids){if(!Array.isArray(ids)||!ids.length||ids.length>8)throw Error('Choose 1–8 samples.');return work(async()=>{state.selection={case_id:null,images:[]};state.rejected=[];await submit(`${root}/samples`,{command_id:newId(),batch_id:newId(),item_ids:[...ids]},'import');state.samples=[];state.sampleIds=[];});}
 async function importFiles(files){guard();const check=validateSelection([...files]);return work(async()=>{const batch=newId();state.selection={case_id:null,images:[]};state.rejected=check.rejected;state.samples=[];
   for(const file of check.accepted){try{const data=await readFile(file);await submit(`${root}/import`,{command_id:newId(),batch_id:batch,filename:file.name,data_base64:data},'import');}catch(error){if(state.pending)throw error;state.rejected.push({filename:file.name,reason:error.message});}render();}
  });}
 async function run(){return work(async()=>{if(!state.selection.images.length||!state.models.length)throw Error('Choose images and at least one available model.');if(state.models.some(m=>!ready(state.capabilities?.models?.[m])))throw Error('A selected model is unavailable.');if(running())throw Error('Finish the active test first.');
  const body={command_id:newId(),case_id:state.selection.case_id,image_ids:state.selection.images.map(i=>i.image_id),models:['compact','dino'].filter(m=>state.models.includes(m))};await submit(`${root}/runs`,body,'run');
 });}
 async function reconcile(){if(state.busy)throw Error('A request is active.');if(!state.pending)return;state.busy=true;const pending=state.pending;try{accept(await lookup(pending),pending);state.error='';}catch(error){state.error=error.status===404?'No saved receipt was found yet. The uncertain command remains locked; reconnect before taking further action.':error.message;throw Error(state.error);}finally{state.busy=false;render();}}
 async function compareQwen(imageId){if(!state.capabilities?.qwen?.runtime_verified||!ready(state.capabilities.qwen))throw Error('Live Qwen is unavailable.');return work(async()=>{if(!state.run||!state.run.images.some(i=>i.image_id===imageId)||running())throw Error('Finish the active test and choose one recorded original.');await submit(`${root}/runs/${enc(state.run.id)}/qwen`,{command_id:newId(),image_id:imageId},'qwen',state.run.id);});}
 async function cancel(id){return work(async()=>{await api(`${root}/runs/${enc(id)}/cancel`,{method:'POST',body:{}});notice('Cancellation requested. Completed results remain saved.');await tick(true);});}
 async function openSaved(id){const mine=++epoch;clearPreview();state.loading=true;state.includeImages=false;try{let value=await api(`${root}/runs/${enc(id)}`);if(value.run?.parent_run_id)value=await api(`${root}/runs/${enc(value.run.parent_run_id)}`);if(epoch!==mine)return;state.run=value.run;state.screen='testbench';onOpen();}finally{if(epoch===mine){state.loading=false;render();reveal('.bench-results');}}}
 async function loadSaved(more=false){const mine=epoch;const offset=more?state.runs.length:0;const value=await api(`${root}/runs?offset=${offset}&limit=20`);if(epoch!==mine)return;state.runs=more?[...state.runs,...value.runs]:value.runs;state.hasMore=state.runs.length<value.total;render();}
 async function preview(imageId,viewId){if(!state.run)return;const mine=++previewEpoch,runId=state.run.id;const url=`${root}/runs/${enc(runId)}/preview?image_id=${enc(imageId)}&view_id=${enc(viewId)}`;
  const value=await (loadPreview||api)(url);if(mine!==previewEpoch||runId!==state.run?.id){if(value.url)URL.revokeObjectURL(value.url);return;}if(state.preview?.url)URL.revokeObjectURL(state.preview.url);state.preview={...value,view_id:viewId};render();reveal('.bench-preview');}
 async function tick(force=false){if(polling||!state.run||(!force&&!running()))return;polling=true;const id=state.run.id,mine=epoch;
  try{const value=await api(`${root}/runs/${enc(id)}`);if(state.run?.id!==id||epoch!==mine)return;state.run=value.run;if(!globalThis.document?.activeElement?.matches?.('input,textarea,select')&&!main.querySelector('details[open]'))render();}catch(error){if(isActive())notice(error.message,true);}finally{polling=false;}}
 function exportRun(format){if(!state.run||!['json','html'].includes(format))throw Error('Open a saved test first.');download(`${root}/runs/${enc(state.run.id)}/export?format=${format}&include_images=${state.includeImages?'1':'0'}`);}
 async function rename(title){if(!state.run)return;const id=state.run.id;const value=await api(`${root}/runs/${enc(id)}`,{method:'PATCH',body:{title}});if(state.run?.id===id){state.run=value.run;render();}}
 function report(promise){Promise.resolve(promise).catch(error=>{state.error=error.message;notice(error.message,true);render();});}
 main.addEventListener('click',event=>{const button=event.target.closest('[data-bench]');if(!button||button.disabled||!isActive())return;const {bench,id,view}=button.dataset;try{switch(bench){
  case 'run':report(run());break;case 'samples':report(samples());break;case 'sample':report(selectSamples([id]));break;case 'import-samples':report(selectSamples(state.sampleIds));break;case 'clear':guard();state.selection={case_id:null,images:[]};state.rejected=[];render();break;
  case 'reconcile':report(reconcile());break;case 'qwen':report(compareQwen(id));break;case 'cancel':case 'cancel-child':report(cancel(id));break;
  case 'preview':report(preview(id,view));break;case 'close-preview':clearPreview();render();break;case 'open-run':report(openSaved(id));break;case 'export':exportRun(id);break;
  case 'refresh-saved':report(loadSaved(false));break;case 'more-saved':report(loadSaved(true));break;
 }}catch(error){notice(error.message,true);}});
 main.addEventListener('change',event=>{if(!isActive())return;const node=event.target;if(node.dataset.benchSample&&!state.busy){state.sampleIds=state.sampleIds.filter(x=>x!==node.dataset.benchSample);if(node.checked&&state.sampleIds.length<8)state.sampleIds.push(node.dataset.benchSample);render();}if(node.id==='bench-files')report(importFiles(node.files));if(node.dataset.benchModel&&!state.busy){state.models=state.models.filter(m=>m!==node.dataset.benchModel);if(node.checked)state.models.push(node.dataset.benchModel);render();}if(node.id==='bench-order'){state.order=node.value;render();}if(node.id==='bench-include-images')state.includeImages=node.checked;});
 main.addEventListener('submit',event=>{if(event.target.id!=='bench-title-form')return;event.preventDefault();report(rename(event.target.elements.title.value));});
 main.addEventListener('dragover',event=>{if(isActive()&&event.target.closest('#bench-drop'))event.preventDefault();});
 main.addEventListener('drop',event=>{if(isActive()&&event.target.closest('#bench-drop')){event.preventDefault();report(importFiles(event.dataTransfer.files));}});
 return {state,render,enter,leave,samples,selectSamples,importFiles,run,reconcile,compareQwen,openSaved,preview,tick,exportRun,rename,cancel};
}
export const loadTestbenchPreview=previewBlob;
