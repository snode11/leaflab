import {validatePhoto,descriptionView,savedDescriptionsView,copyRecorded} from './descriptions-view.mjs';

const root='/api/descriptions', key='leaflab.description.pending.v1';
const active=job=>['queued','running'].includes(job?.status);
const command=value=>typeof value==='string'&&/^[A-Za-z0-9_-]{1,128}$/.test(value);
const defaultRead=file=>new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error('The photo could not be read.'));reader.readAsDataURL(file);});
export function createDescriptions({api,main,notice=()=>{},isActive=()=>true,onOpen=()=>{},navigate=()=>{},newId=()=>crypto.randomUUID(),readFile=defaultRead,pendingStore,copyText=text=>navigator.clipboard.writeText(text)}){
  const state={screen:'describe',readiness:null,selection:null,job:null,busy:false,loading:false,pending:null,error:'',copyFallback:false,jobs:[],hasMore:false,cancelling:false};
  let mounted=true,epoch=0,trackedJob=null,polling=false,lastReadiness=0;
  let store=pendingStore;
  if(store===undefined){try{store=sessionStorage;}catch{store=null;}}
  try{const saved=store?.getItem(key);if(saved){const value=JSON.parse(saved);if(!value||typeof value!=='object'||Object.keys(value).sort().join(',')!=='command_id,kind,version'||value.version!==1||!['import','job'].includes(value.kind)||!command(value.command_id))throw Error('Invalid pending receipt');state.pending=value;}}catch{state.pending={kind:'unknown'};state.error='Browser storage could not be read. Keep this tab and inspect the saved records before submitting another request.';}
  function render(){
    if(!mounted||!isActive())return;
    const focused=typeof document!=='undefined'?document.activeElement:null;
    if(focused?.id==='description-copy'&&main.contains?.(focused))return;
    const inside=main.contains?.(focused),focusId=inside?focused?.id:null;
    const focusAction=inside&&focused?.dataset?.description?{action:focused.dataset.description,id:focused.dataset.id}:null;
    const details=Array.from(main.querySelectorAll('details')).map(item=>item.open);
    main.innerHTML=state.screen==='description-saved'?savedDescriptionsView(state):descriptionView(state);
    main.querySelectorAll('details').forEach((item,i)=>{item.open=details[i]||false;});
    if(focusId)main.querySelector('#'+focusId)?.focus();
    else if(focusAction)Array.from(main.querySelectorAll('[data-description]')).find(item=>item.dataset.description===focusAction.action&&item.dataset.id===focusAction.id)?.focus();
  }
  function fail(error){state.error=error.message||String(error);render();notice(state.error,true);}
  function ensureMutation(){if(state.pending)throw Error('Reconcile the pending request before another action.');if(state.busy||active(state.job)||active(trackedJob))throw Error('A local request is active. Wait or cancel it first.');}
  function savePending(kind,body,requestEpoch){
    const identity={version:1,kind,command_id:body.command_id};
    if(!store)throw Error('Browser storage is unavailable. A request cannot safely start.');
    try{store.setItem(key,JSON.stringify(identity));}catch{throw Error('Browser storage is unavailable. No request was sent.');}
    state.pending={...identity,epoch:requestEpoch};return state.pending;
  }
  function clearPending(pending){
    if(state.pending!==pending)return;
    try{store.removeItem(key);}catch{throw Error('The receipt was found, but browser storage could not be cleared. Keep this tab and reconcile before another request.');}
    state.pending=null;
  }
  function acceptReceipt(pending,response,requestEpoch){
    const record=pending.kind==='import'?response?.image:response?.job;
    if(pending.kind==='import'?(!record||typeof record.image_id!=='string'):(!record||typeof record.id!=='string'||record.command_id!==pending.command_id))throw Error('The saved receipt could not be confirmed.');
    clearPending(pending);
    if(pending.kind==='job')trackedJob=record;
    if(requestEpoch===epoch){if(pending.kind==='import')state.selection=record;else {state.job=record;state.copyFallback=false;}}
    return record;
  }
  async function lookup(pending,requestEpoch){
    if(!['import','job'].includes(pending.kind)||!command(pending.command_id))throw Error('The saved request identity needs manual inspection; no duplicate was sent.');
    try{return acceptReceipt(pending,await api(`${root}/${pending.kind==='import'?'imports':'jobs'}/by-command/${encodeURIComponent(pending.command_id)}`),requestEpoch);}
    catch{throw Error('The request could not be confirmed. Keep this tab and check its saved receipt again; do not submit a duplicate.');}
  }
  async function mutate(kind,path,body,requestEpoch){
    const pending=savePending(kind,body,requestEpoch);state.busy=true;state.error='';render();
    try{
      let response;
      try{response=await api(root+path,{method:'POST',body});}
      catch(error){if(Number.isInteger(error.status)&&error.status>=400&&error.status<500){clearPending(pending);throw error;}return await lookup(pending,requestEpoch);}
      return acceptReceipt(pending,response,requestEpoch);
    }catch(error){fail(error);throw error;}finally{state.busy=false;render();}
  }
  async function importFile(value){
    ensureMutation();const files=Array.isArray(value)||value?.[Symbol.iterator]?Array.from(value):[value];
    if(files.length!==1)throw Error('Choose exactly one photo.');
    const reason=validatePhoto(files[0]);if(reason)throw Error(reason);
    const requestEpoch=++epoch;state.busy=true;state.error='';render();
    try{const bytes=await readFile(files[0]);return await mutate('import','/import',{command_id:newId(),data_base64:bytes},requestEpoch);}
    catch(error){fail(error);throw error;}finally{state.busy=false;render();}
  }
  async function describe(){
    ensureMutation();if(!state.selection)throw Error('Choose a photo first.');
    if(!state.readiness?.can_describe)throw Error('The local description model is unavailable. Saved descriptions still work.');
    if(state.readiness.worker_busy)throw Error('Another local task is active. Wait for the worker.');
    return mutate('job','/jobs',{command_id:newId(),image_id:state.selection.image_id},++epoch);
  }
  async function reconcile(){
    if(!state.pending)return;const pending=state.pending,requestEpoch=epoch;state.busy=true;render();
    try{const receipt=await lookup(pending,requestEpoch);state.error='';return receipt;}catch(error){fail(error);throw error;}finally{state.busy=false;render();}
  }
  async function refreshReadiness(){const response=await api(root+'/readiness');state.readiness=response.readiness;lastReadiness=Date.now();}
  async function enter(screen='describe'){
    mounted=true;state.screen=screen;const currentEpoch=++epoch;state.loading=true;render();
    try{if(screen==='description-saved')await loadSaved();else {await refreshReadiness();const selected=state.job||trackedJob;if(selected?.id){const response=await api(root+'/jobs/'+encodeURIComponent(selected.id));if(currentEpoch===epoch){
      state.job=response.job;
      // Viewing history must not replace another request's active worker tracking.
      if(!active(trackedJob)||trackedJob.id===response.job.id)trackedJob=response.job;
    }}}}
    catch(error){fail(error);}finally{state.loading=false;render();}
  }
  function leave(){mounted=false;epoch++;}
  async function openSaved(id){
    const currentEpoch=++epoch;state.loading=true;render();
    try{const response=await api(root+'/jobs/'+encodeURIComponent(id));if(currentEpoch===epoch){state.job=response.job;state.copyFallback=false;state.screen='describe';onOpen();render();}return response.job;}
    finally{state.loading=false;render();}
  }
  async function loadSaved(more=false){
    const currentEpoch=epoch,offset=more?state.jobs.length:0;state.loading=true;render();
    try{const response=await api(`${root}/jobs?offset=${offset}&limit=20`);if(currentEpoch===epoch){state.jobs=more?[...state.jobs,...response.jobs]:response.jobs;state.hasMore=state.jobs.length<response.total;}}
    finally{state.loading=false;render();}
  }
  async function tick(){
    if(!mounted||!isActive()||polling||state.busy||state.loading)return;polling=true;const currentEpoch=epoch;
    try{const selected=state.job,tracked=trackedJob;const ids=[...new Set([active(selected)?selected.id:null,active(tracked)?tracked.id:null].filter(Boolean))];for(const id of ids){const response=await api(root+'/jobs/'+encodeURIComponent(id));if(currentEpoch===epoch){if(state.job?.id===id)state.job=response.job;if(trackedJob?.id===id)trackedJob=response.job;render();}}if(state.screen==='describe'&&Date.now()-lastReadiness>10000){await refreshReadiness();render();}}
    catch(error){if(currentEpoch===epoch)fail(error);}finally{polling=false;}
  }
  async function cancel(id=state.job?.id){
    if(!id||state.cancelling)return;const currentEpoch=epoch;state.cancelling=true;render();
    try{let response;try{response=await api(root+'/jobs/'+encodeURIComponent(id)+'/cancel',{method:'POST',body:{}});}catch{response=await api(root+'/jobs/'+encodeURIComponent(id));}if(currentEpoch===epoch&&state.job?.id===id){state.job=response.job;if(trackedJob?.id===id)trackedJob=response.job;}}
    finally{state.cancelling=false;render();}
  }
  async function copy(){const result=await copyRecorded(state.job,copyText);state.copyFallback=result.fallback;render();if(result.copied)notice('Description copied.');else{notice('Clipboard is unavailable. Select the text and copy it.');const field=main.querySelector('#description-copy');field?.focus();field?.select();}return result;}
  const guarded=fn=>Promise.resolve().then(fn).catch(fail);
  main.addEventListener('change',event=>{if(mounted&&isActive()&&event.target.id==='description-file')guarded(()=>importFile(Array.from(event.target.files)));});
  main.addEventListener('click',event=>{if(!mounted||!isActive())return;const target=event.target.closest?.('[data-description]');if(!target)return;event.preventDefault();const kind=target.dataset.description;guarded(()=>({describe,reconcile,copy,history:()=>navigate('description-saved'),'open-saved':()=>openSaved(target.dataset.id),cancel:()=>cancel(target.dataset.id),'refresh-saved':()=>loadSaved(),'more-saved':()=>loadSaved(true)})[kind]?.());});
  main.addEventListener('dragover',event=>{if(mounted&&isActive()&&event.target.closest?.('#description-drop'))event.preventDefault();});
  main.addEventListener('drop',event=>{if(!mounted||!isActive()||!event.target.closest?.('#description-drop'))return;event.preventDefault();guarded(()=>importFile(Array.from(event.dataTransfer.files)));});
  return {state,render,enter,leave,importFile,describe,reconcile,openSaved,loadSaved,tick,cancel,copy};
}
