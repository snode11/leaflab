import {findView,understandView,savedView} from './assistant-view.mjs';
import {escape as e} from './view.mjs';
const enc=encodeURIComponent,live=j=>j&&['queued','running'].includes(j.status);
export function createAssistant({api,main,notice,isActive=()=>true,navigate=()=>{},buildCollection=()=>{},newId=()=>crypto.randomUUID()}){
 const state={page:'find',collections:[],collectionId:'source',items:[],offset:0,hasMore:false,query:'',result:null,resultJob:null,item:null,description:null,descriptionJob:null,saved:[],selectedSaved:null,readiness:{},activeJob:null,jobQuery:null,jobCollection:null,jobItem:null,loading:false,submitting:false,uncertain:null,error:null};
 let pageEpoch=0,itemEpoch=0,collectionEpoch=0,polling=false;
 const post=(path,body)=>api(path,{method:'POST',body});
 const editing=()=>main.querySelector(':focus')?.matches('input,textarea,select');
 function render(){
  if(!isActive()||editing())return;
  main.classList.remove('evidence-workspace','workbench');main.classList.add('assistant-workspace');
  main.innerHTML=state.page==='saved'?savedView(state):state.page==='understand'?understandView(state):findView(state);
 }
 async function loadItems(offset=0){
  const epoch=++collectionEpoch;const id=state.collectionId;
  const data=await api('/api/assistant/collections/'+enc(id)+'/items?offset='+offset+'&limit=12');
  if(epoch!==collectionEpoch||id!==state.collectionId)return;
  const items=Array.isArray(data)?data:(data.items||[]);
  state.items=offset?[...state.items,...items]:items;state.offset=offset;
  state.hasMore=data.has_more??(data.total!==undefined?offset+items.length<data.total:items.length===12);
 }
 async function enter(page){
  const epoch=++pageEpoch;state.page=page;state.error=null;state.loading=true;render();
  try{
   if(page==='saved'){
    const data=await api('/api/assistant/saved');if(epoch!==pageEpoch)return;state.saved=Array.isArray(data)?data:(data.saved||[]);
   }else{
    const [collections,readiness,jobs]=await Promise.all([api('/api/assistant/collections'),api('/api/assistant/readiness'),api('/api/assistant/jobs')]);
    if(epoch!==pageEpoch)return;
    state.collections=Array.isArray(collections)?collections:(collections.collections||[]);state.readiness=readiness;
    if(!state.collections.some(x=>x.id===state.collectionId))state.collectionId=state.collections[0]?.id||'source';
    const active=(Array.isArray(jobs)?jobs:(jobs.jobs||[])).find(live);
    if(active&&!state.activeJob){
     state.activeJob=active;
     if(active.kind==='find'&&!state.query)state.query=active.request.query_text||'Similar images';
     capture(active.request,active.kind);
    }
    if(page==='find')await loadItems();
   }
  }catch(error){if(epoch===pageEpoch){state.error=error.message;notice(error.message,true);}}
  finally{if(epoch===pageEpoch){state.loading=false;render();}}
 }
 function leave(){pageEpoch++;itemEpoch++;collectionEpoch++;}
 function capture(request,kind){
  if(kind==='find'){state.jobQuery=request?.query_text??state.query;state.jobCollection=request?.collection_id||state.collectionId;}
  else state.jobItem=request?.item_id||state.item?.id;
 }
 function assertIdle(){if(state.submitting||live(state.activeJob))throw Error('Another request is active. Wait for it to finish or cancel it.');if(state.uncertain)throw Error('Confirm the pending request before starting another.');}
 async function submit(kind,request){
  assertIdle();const body={command_id:newId(),...request};state.submitting=true;state.uncertain={command_id:body.command_id,kind,request};state.error=null;capture(request,kind);render();
  try{
   const job=await post('/api/assistant/'+(kind==='find'?'find':'describe'),body);state.uncertain=null;state.activeJob=job;
   if(!live(job))acceptJob(job);return job;
  }catch(error){if(error.status>=400&&error.status<500)state.uncertain=null;state.error=error.message;throw error;}
  finally{state.submitting=false;render();}
 }
 async function search(){
  if(!state.query.trim())throw Error('Describe the images you want to find.');
  return submit('find',{collection_id:state.collectionId,query_text:state.query});
 }
 async function findSimilar(id=state.item?.id){
  if(!id)throw Error('Choose an image first.');state.query='Similar images';
  return submit('find',{collection_id:state.collectionId,image_id:id});
 }
 async function describe(){if(!state.item)throw Error('Choose an image first.');return submit('describe',{item_id:state.item.id});}
 async function openItem(id){
  const epoch=++itemEpoch;const item=await api('/api/assistant/items/'+enc(id));if(epoch!==itemEpoch)return;
  if(state.item?.id!==id){state.description=null;state.descriptionJob=null;}
  state.item=item;render();return item;
 }
 function acceptJob(job){
  if(job.status==='completed'&&job.result){
   if(job.kind==='find'&&state.jobQuery===state.query&&(!state.jobCollection||state.jobCollection===state.collectionId)){state.result=job.result;state.resultJob=job.id;}
   if(job.kind==='describe'&&state.jobItem===state.item?.id){state.description=job.result;state.descriptionJob=job.id;}
   state.error=null;
  }else if(!live(job))state.error=job.error||({cancelled:'Request cancelled. Your saved results are available.',interrupted:'Request interrupted. Start a new request when ready.'}[job.status]||'The request could not finish.');
  if(!live(job))state.activeJob=null;
 }
 async function tick(){
  if(polling||!state.activeJob)return;polling=true;const id=state.activeJob.id;
  try{const job=await api('/api/assistant/jobs/'+enc(id));if(state.activeJob?.id!==id)return;state.activeJob=job;acceptJob(job);render();}
  catch(error){state.error=error.message;render();}finally{polling=false;}
 }
 async function reconcile(){
  const data=await api('/api/assistant/jobs');const jobs=Array.isArray(data)?data:(data.jobs||[]);
  const job=state.uncertain&&jobs.find(j=>j.command_id===state.uncertain.command_id);
  if(job){state.uncertain=null;state.activeJob=job;acceptJob(job);}render();return job;
 }
 async function cancel(){if(!state.activeJob)return;const job=await post('/api/assistant/jobs/'+enc(state.activeJob.id)+'/cancel',{});state.activeJob=job;acceptJob(job);render();}
 async function setCollection(id){collectionEpoch++;itemEpoch++;state.collectionId=id;state.items=[];state.result=null;state.resultJob=null;state.item=null;state.description=null;state.descriptionJob=null;await loadItems();render();}
 async function saveResult(searchOnly=false){
  const job=searchOnly?state.resultJob:(state.descriptionJob||state.resultJob);if(!job)throw Error('Complete a search or description before saving.');
  const body={command_id:newId(),job_id:job};if(!searchOnly&&state.item)body.item_id=state.item.id;
  const saved=await post('/api/assistant/saved',body);state.saved=[saved,...state.saved.filter(x=>x.id!==saved.id)];state.selectedSaved=saved;notice('Reference saved. Open Saved to read or export it.');return saved;
 }
 async function openSaved(id){const epoch=++itemEpoch;const saved=await api('/api/assistant/saved/'+enc(id));if(epoch!==itemEpoch)return;state.selectedSaved=saved;render();}
 main.addEventListener('input',event=>{if(event.target.id==='ai-query')state.query=event.target.value;});
 main.addEventListener('change',event=>{if(event.target.id==='ai-collection')setCollection(event.target.value).catch(failed);});
 main.addEventListener('submit',event=>{if(event.target.id!=='ai-search-form')return;event.preventDefault();main.querySelector('#ai-query')?.blur();search().catch(failed);});
 function failed(error){state.error=error.message;notice(error.message,true);render();}
 main.addEventListener('click',event=>{
  const button=event.target.closest('[data-assistant]');if(!button)return;
  const name=button.dataset.assistant,id=button.dataset.id;let operation;
  if(name==='open'){const origin=state.page;operation=openItem(id).then(item=>{if(item&&origin==='saved'&&state.page==='saved')navigate('find');});}
  if(name==='similar'){operation=findSimilar(id);navigate('find');}
  if(name==='understand'){operation=openItem(id).then(()=>navigate('understand'));}
  if(name==='find')navigate('find');
  if(name==='describe')operation=describe();
  if(name==='save')operation=saveResult();
  if(name==='save-search')operation=saveResult(true);
  if(name==='build-collection'&&state.result)operation=Promise.resolve().then(()=>buildCollection(state.result.query));
  if(name==='build-example'&&state.item)operation=Promise.resolve().then(()=>buildCollection({collection_id:state.collectionId,image_id:state.item.id}));
  if(name==='open-saved')operation=openSaved(id);
  if(name==='cancel')operation=cancel();
  if(name==='reconcile')operation=reconcile();
  if(name==='more')operation=loadItems(state.offset+12).then(render);
  if(name==='choose-image'){state.error=null;notice('Choose an image below, then select Find similar.');main.querySelector('.ai-photo-button')?.focus();}
  operation?.catch(failed);
 });
 return {state,enter,leave,render,search,findSimilar,describe,openItem,tick,reconcile,cancel,setCollection,saveResult,openSaved};
}
