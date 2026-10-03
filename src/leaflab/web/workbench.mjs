import {decisionView,labView,reportsView,transformFromFields} from './workbench-view.mjs';
import {escape as e} from './view.mjs';
const enc=encodeURIComponent;
const live=run=>run&&['queued','running'].includes(run.status);
export function createWorkbench({api,main,notice,isActive=()=>true,navigate=()=>{},newId=()=>crypto.randomUUID()}){
 const state={page:'decision',snapshot:null,dataset:'plantcity',execution:'all',order:'recorded',collection:null,query:'',offset:0,item:null,model:'compact',transform:{kind:'blur',radius:1},preview:null,previewBusy:false,runs:[],history:[],selectedRun:null,activeRun:null,submitting:false,uncertain:null,loading:false,error:null};
 let epoch=0,itemEpoch=0,previewEpoch=0,polling=false,collectionEpoch=0,historyEpoch=0,pendingPaint=false;
 Object.assign(state,{historyOffset:0,historyTotal:0,runOffset:0,runTotal:0});
 const editing=()=>main.querySelector(':focus')?.matches('input,select,textarea');
 const post=(path,body)=>api(path,{method:'POST',body});
 function render(){
  if(!isActive())return;
  main.classList.remove('evidence-workspace');main.classList.add('workbench');
  if(state.error){main.innerHTML='<section class="wb-empty" role="alert"><h1>Workspace unavailable</h1><p>'+e(state.error)+'</p><p>Saved records are retained. Try again or open Tools.</p><button data-workbench="reload">Try again</button></section>';return;}
  if(state.loading){main.innerHTML='<section class="wb-empty" role="status"><h1>Opening '+(state.page==='lab'?'your image library':'recorded evidence')+'…</h1><p>Reading local records. No model is running.</p></section>';return;}
  main.innerHTML=state.page==='lab'?labView(state):state.page==='reports'?reportsView(state.snapshot,state):decisionView(state.snapshot,state);
 }
 async function loadDecision(){const snapshot=await api('/api/workbench/decision');return snapshot;}
 async function loadHistory(offset=0){
  const request=++historyEpoch;
  const data=await api('/api/workbench/runs?offset='+offset+'&limit=50');
  if(request!==historyEpoch||!isActive())return;
  state.history=data.runs||[];state.historyOffset=offset;state.historyTotal=data.total??state.history.length;
  const active=state.history.find(live);if(active)state.activeRun=active.id;
 }
 async function loadCollection(){
  const request=++collectionEpoch;
  const result=await api('/api/evidence/collection?'+new URLSearchParams({q:state.query,split:'train',offset:String(state.offset),limit:'6'}));
  if(request!==collectionEpoch)return false;
  state.collection=result;return true;
 }
 async function enter(page){
  const request=++epoch;state.page=page;state.error=null;state.loading=true;render();
  try{
   if(page==='decision'||page==='reports'){
    const snapshot=await loadDecision();if(request!==epoch||!isActive())return;state.snapshot=snapshot;
    if(!snapshot.datasets?.some(d=>d.id===state.dataset))state.dataset=snapshot.datasets?.[0]?.id||'';
   }
   if(page==='lab'){
    await loadCollection();if(request!==epoch||!isActive())return;
    await loadHistory();if(request!==epoch||!isActive())return;
    if(!state.item&&state.collection?.items?.length)await openItem(state.collection.items[0].id);
    else if(state.item)await openItem(state.item.id);
   }
   if(page==='reports'){
    await loadHistory();if(request!==epoch||!isActive())return;
   }
  }catch(error){if(request!==epoch||!isActive())return;state.error=error.message;notice(error.message,true);}
  finally{if(request===epoch){state.loading=false;render();}}
 }
 function leave(){epoch++;itemEpoch++;collectionEpoch++;historyEpoch++;previewEpoch++;state.previewBusy=false;pendingPaint=false;}
 async function openItem(id,offset=0){
  const request=++itemEpoch;previewEpoch++;state.preview=null;state.previewBusy=false;
  const [item,records]=await Promise.all([api('/api/evidence/items/'+enc(id)),api('/api/workbench/runs?item_id='+enc(id)+'&offset='+offset+'&limit=50')]);
  if(request!==itemEpoch||!isActive())return;
  if(item.split!=='train'||item.source==='saved_case'||item.provenance?.kind!=='admitted_source')throw Error('Choose an admitted source-training image. Saved uploads remain in Image Library.');
  state.item=item;state.runs=records.runs||[];state.selectedRun=state.runs[0]?.id||null;
  state.runOffset=offset;state.runTotal=records.total??state.runs.length;
  const active=state.runs.find(live);if(active)state.activeRun=active.id;
  render();
 }
 function setExecution(value){if(!['all','local_cpu','recorded_only'].includes(value))return;state.execution=value;render();}
 function setTransform(value){state.transform=structuredClone(value);state.draft=null;previewEpoch++;state.preview=null;state.previewBusy=false;render();}
 function readTransform(){
  const form=main.querySelector('#wb-transform-form');if(!form)return state.draft?transformFromFields(state.draft):structuredClone(state.transform);
  return transformFromFields(Object.fromEntries(new FormData(form)));
 }
 async function preview(){
  if(!state.item)throw Error('Select an existing image first.');
  const request=++previewEpoch,selected=state.item.id,transform=readTransform();state.transform=transform;state.previewBusy=true;render();
  try{
   const result=await post('/api/workbench/preview',{item_id:selected,transform});
   if(request!==previewEpoch||selected!==state.item?.id||!isActive())return;
   state.preview=result;
  }finally{if(request===previewEpoch){state.previewBusy=false;render();}}
 }
 function acceptRun(run,select=false){
  if(state.item?.id===run.item_id){state.runs=[run,...state.runs.filter(r=>r.id!==run.id)];if(select)state.selectedRun=run.id;}
  state.history=[run,...state.history.filter(r=>r.id!==run.id)];
  if(live(run))state.activeRun=run.id;else if(state.activeRun===run.id)state.activeRun=null;
 }
 async function run(){
  if(state.submitting||state.activeRun)throw Error('A local test is already active. Wait for its recorded outcome.');
  if(state.uncertain)throw Error('Confirm the previous submission in saved runs before starting another test.');
  if(!state.item)throw Error('Select an existing image first.');
  const transform=readTransform(),body={command_id:newId(),item_id:state.item.id,model_id:state.model,transform};
  if(JSON.stringify(transform)!==JSON.stringify(state.transform)){state.preview=null;previewEpoch++;}
  state.transform=transform;state.submitting=true;state.uncertain=body;render();
  try{const result=await post('/api/workbench/runs',body);acceptRun(result,true);state.runTotal++;state.historyTotal++;state.uncertain=null;notice('Test saved. The original and transformed view run on one local CPU worker.');return result;}
  catch(error){if(error.status>=400&&error.status<500)state.uncertain=null;else notice('Submission could not be confirmed. Check saved runs before another test.',true);throw error;}
  finally{state.submitting=false;render();}
 }
 async function reconcile(){
  let found=null,offset=0,data;
  do{
   data=await api('/api/workbench/runs?offset='+offset+'&limit=50');
   if(!offset){state.history=data.runs||[];state.historyOffset=0;state.historyTotal=data.total??state.history.length;}
   found=state.uncertain&&(data.runs||[]).find(r=>r.command_id===state.uncertain.command_id);offset+=50;
  }while(state.uncertain&&!found&&data.has_more&&offset<=(data.total||0));
  if(found){acceptRun(found,true);state.uncertain=null;notice('The saved submission was recovered. No inference was repeated.');}
  else if(state.uncertain)notice('No matching saved command is visible yet. Submission remains uncertain; no automatic retry was made.',true);
  state.activeRun=state.history.find(live)?.id||null;render();
 }
 async function tick(){
  if(!state.activeRun||polling)return;polling=true;
  try{const run=await api('/api/workbench/runs/'+enc(state.activeRun));acceptRun(run);if(isActive()){if(editing())pendingPaint=true;else render();}}
  catch{/* Keep the active identity. Only explicit actions show reconnect errors. */}
  finally{polling=false;}
 }
 async function go(page){leave();state.page=page;navigate(page);await enter(page);main.focus?.();}
 async function search(query,offset=0){state.query=query;state.offset=offset;await loadCollection();render();}
 async function action(name,id){
  if(name==='go-lab')await go('lab');
  else if(name==='reload')await enter(state.page);
  else if(name==='item')await openItem(id);
  else if(name==='previous'||name==='next')await search(state.query,Math.max(0,state.offset+(name==='next'?6:-6)));
  else if(name==='clear-search')await search('');
  else if(name==='run')await run();
  else if(name==='reconcile')await reconcile();
  else if(name==='select-run'){state.selectedRun=id;render();}
  else if(name==='refresh-history')await enter('reports');
  else if(name==='history-next'||name==='history-previous'){await loadHistory(Math.max(0,state.historyOffset+(name==='history-next'?50:-50)));render();}
  else if(name==='runs-next'||name==='runs-previous')await openItem(state.item.id,Math.max(0,state.runOffset+(name==='runs-next'?50:-50)));
  else if(name==='history-item'){
   const saved=state.history.find(r=>r.id===id);if(!saved)return;
   await go('lab');await openItem(saved.item_id);if(!state.runs.some(r=>r.id===id))state.runs.push(saved);state.selectedRun=id;render();
  }
 }
 main.addEventListener('click',async event=>{
  const b=event.target.closest('[data-workbench]');if(!b||b.disabled||!isActive())return;
  b.disabled=true;try{await action(b.dataset.workbench,b.dataset.id);}catch(error){notice(error.message,true);}finally{b.disabled=false;}
 });
 main.addEventListener('submit',async event=>{
  const form=event.target;if(!['wb-search-form','wb-transform-form'].includes(form.id))return;
  event.preventDefault();const b=form.querySelector('[type=submit]');if(b?.disabled)return;if(b)b.disabled=true;
  try{if(form.id==='wb-search-form')await search(new FormData(form).get('query')||'');else await preview();}
  catch(error){notice(error.message,true);}finally{if(b)b.disabled=false;}
 });
 main.addEventListener('change',event=>{
  const el=event.target;
  if(el.id==='wb-dataset'){state.dataset=el.value;render();}
  if(el.id==='wb-execution')setExecution(el.value);
  if(el.id==='wb-order'){state.order=el.value;render();}
  if(el.id==='wb-model'&&['compact','dino'].includes(el.value))state.model=el.value;
  if(el.id==='wb-transform')setTransform(el.value==='crop'?{kind:'crop',box:[.2,.2,.8,.8]}:el.value==='brightness'?{kind:'brightness',factor:1.1}:{kind:'blur',radius:1});
 });
 main.addEventListener('input',event=>{
  if(!event.target.closest('#wb-transform-form')||event.target.id==='wb-transform')return;
  state.draft=Object.fromEntries(new FormData(event.target.closest('#wb-transform-form')));
  previewEpoch++;state.preview=null;state.previewBusy=false;
  // Do not replace an in-progress form or run a request while typing.
  const image=main.querySelector('.wb-image-pair figure:nth-child(2) img');
  if(image){image.hidden=true;const caption=main.querySelector('.wb-image-pair figure:nth-child(2) figcaption');if(caption)caption.textContent='Parameters changed — preview again';}
 });
 main.addEventListener('focusout',()=>{if(pendingPaint)queueMicrotask(()=>{if(!editing()){pendingPaint=false;render();}});});
 return {state,render,enter,leave,openItem,setExecution,setTransform,preview,run,reconcile,tick,loadHistory};
}
