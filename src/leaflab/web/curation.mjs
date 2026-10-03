import {curationView} from './curation-view.mjs';
const enc=encodeURIComponent,live=j=>j&&['queued','running'].includes(j.status);
export function createCuration({api,main,notice,isActive=()=>true,newId=()=>crypto.randomUUID()}){
 const state={query:'',imageId:null,collectionId:'source',count:12,methodId:'search_order',collections:[],saved:[],result:null,resultJob:null,selectedSaved:null,title:'',activeJob:null,submitting:false,uncertain:null,error:null};
 let epoch=0,selectionEpoch=0,polling=false;
 const post=(path,body)=>api(path,{method:'POST',body});
 const editing=()=>main.querySelector(':focus')?.matches('input,textarea,select');
 function render(){if(isActive()&&!editing()){main.classList.remove('evidence-workspace','workbench');main.classList.add('assistant-workspace');main.innerHTML=curationView(state);}}
 function request(){return {collection_id:state.collectionId,count:state.count,method_id:state.methodId,...(state.imageId?{image_id:state.imageId}:{query_text:state.query})};}
 function matches(r){const q=request();return r&&Object.keys(q).every(k=>q[k]===r[k])&&Object.keys(r).length===Object.keys(q).length;}
 function assertIdle(){if(state.submitting||live(state.activeJob))throw Error('Another request is active. Wait or cancel it first.');if(state.uncertain)throw Error('Confirm the pending request before starting another.');}
 function seed(q){assertIdle();epoch++;selectionEpoch++;state.collectionId=q.collection_id||'source';state.imageId=q.image_id||null;state.query=q.query_text||'';state.result=null;state.resultJob=null;state.selectedSaved=null;state.title='';render();}
 function acceptJob(j){
  if(j.status==='completed'&&j.result&&matches(j.request||j.result.query)){state.result=j.result;state.resultJob=j.id;state.selectedSaved=null;state.title='';state.error=null;}
  else if(!live(j)&&j.status!=='completed')state.error=({cancelled:'Collection request cancelled. Saved selections remain available.',interrupted:'Request interrupted. Nothing will restart automatically.'}[j.status])||j.error||'The collection could not be built.';
  state.activeJob=live(j)?j:null;
 }
 async function enter(){const stamp=++epoch;try{
  const [libraries,records,jobs]=await Promise.all([api('/api/assistant/collections'),api('/api/curation/collections'),api('/api/curation/jobs')]);if(stamp!==epoch)return;
  state.collections=libraries.collections||[];state.saved=records.collections||[];
  const pending=(jobs.jobs||[]).find(live);if(pending&&!state.activeJob){state.activeJob=pending;if(!state.query&&!state.imageId){const q=pending.request;state.query=q.query_text||'';state.imageId=q.image_id||null;state.collectionId=q.collection_id;state.count=q.count;state.methodId=q.method_id;}}
 }catch(error){if(stamp===epoch){state.error=error.message;notice(error.message,true);}}finally{if(stamp===epoch)render();}}
 function leave(){epoch++;selectionEpoch++;}
 async function write(path,body,kind){
  assertIdle();state.submitting=true;state.error=null;state.uncertain={kind,command_id:body.command_id,body};render();
  try{const data=await post(path,body);state.uncertain=null;return data;}
  catch(error){if(error.status>=400&&error.status<500)state.uncertain=null;state.error=error.message;throw error;}
  finally{state.submitting=false;render();}
 }
 async function build(){assertIdle();if(!state.imageId&&!state.query.trim())throw Error('Type a visual request or choose an example in Find.');
  const body={command_id:newId(),...request()};const stamp=++selectionEpoch;
  const job=await write('/api/curation/build',body,'build');state.activeJob=job;
  if(stamp===selectionEpoch)acceptJob(job);render();return job;
 }
 function acceptSaved(row){state.selectedSaved=row;state.result=row.result;state.resultJob=row.job_id;state.title=row.title;state.saved=[row,...state.saved.filter(r=>r.id!==row.id)];
  const q=row.result.query;state.query=q.query_text||'';state.imageId=q.image_id||null;state.collectionId=q.collection_id;state.count=q.count;state.methodId=q.method_id;
 }
 async function save(edits=state.result?.selection.manual_edits){
  assertIdle();if(!state.resultJob||!state.result)throw Error('Build a collection before saving.');const stamp=selectionEpoch;
  const body={command_id:newId(),job_id:state.resultJob,title:state.title||'My image collection',locked_ids:[...(edits?.locked_ids||[])],excluded_ids:[...(edits?.excluded_ids||[])]};
  if(state.selectedSaved)body.parent_revision_id=state.selectedSaved.id;
  const row=await write('/api/curation/collections',body,'save');if(stamp===selectionEpoch){acceptSaved(row);notice('Collection saved on this device.');}render();return row;
 }
 async function edit(kind,id){assertIdle();const s=state.result?.selection;if(!s?.selected_ids.includes(id))throw Error('Choose an image in the current collection.');
  const locked=new Set(s.manual_edits?.locked_ids||[]),excluded=new Set(s.manual_edits?.excluded_ids||[]);
  if(kind==='keep'){if(locked.has(id))locked.delete(id);else locked.add(id);}
  else if(kind==='replace'){if(locked.has(id))throw Error('Unkeep this image before replacing it.');excluded.add(id);}
  else throw Error('Unknown collection edit.');
  return save({locked_ids:[...locked],excluded_ids:[...excluded]});
 }
 async function openSaved(id){assertIdle();const stamp=++selectionEpoch;const row=await api('/api/curation/collections/'+enc(id));if(stamp!==selectionEpoch)return;acceptSaved(row);render();return row;}
 async function undo(){const id=state.selectedSaved?.parent_revision_id;if(id)return openSaved(id);if(state.selectedSaved&&state.result?.selection.user_modified)return save({locked_ids:[],excluded_ids:[]});}
 async function tick(){if(polling||!state.activeJob)return;polling=true;const id=state.activeJob.id;
  try{const job=await api('/api/curation/jobs/'+enc(id));if(state.activeJob?.id===id){acceptJob(job);render();}}
  catch(error){state.error=error.message;render();}finally{polling=false;}}
 async function reconcile(){const pending=state.uncertain;if(!pending)return;
  const data=await api('/api/curation/'+(pending.kind==='build'?'jobs':'collections'));if(state.uncertain!==pending)return;
  const found=(data.jobs||data.collections||[]).find(r=>r.command_id===pending.command_id);
  if(found){state.uncertain=null;if(pending.kind==='build')acceptJob(found);else acceptSaved(found);}render();return found;
 }
 async function cancel(){if(!state.activeJob)return;const job=await post('/api/curation/jobs/'+enc(state.activeJob.id)+'/cancel',{});acceptJob(job);render();}
 const failed=error=>{state.error=error.message;notice(error.message,true);render();};
 main.addEventListener('input',event=>{if(event.target.id==='curation-query')state.query=event.target.value;if(event.target.id==='curation-title')state.title=event.target.value;});
 main.addEventListener('change',event=>{if(event.target.id==='curation-size')state.count=Number(event.target.value);if(event.target.id==='curation-method')state.methodId=event.target.value;if(event.target.id==='curation-library'){state.collectionId=event.target.value;state.imageId=null;state.result=null;state.selectedSaved=null;state.resultJob=null;selectionEpoch++;render();}});
 main.addEventListener('submit',event=>{if(event.target.id!=='curation-form')return;event.preventDefault();main.querySelector('#curation-query')?.blur();build().catch(failed);});
 main.addEventListener('click',event=>{const node=event.target.closest('[data-curation]');if(!node)return;const name=node.dataset.curation,id=node.dataset.id;if(name==='build')return;let op;
  if(name==='save')op=save();if(name==='keep'||name==='replace')op=edit(name,id);if(name==='undo')op=undo();if(name==='open-saved')op=openSaved(id);if(name==='cancel')op=cancel();if(name==='reconcile')op=reconcile();
  if(name==='clear-image'){state.imageId=null;state.query='';render();}op?.catch(failed);
 });
 return {state,seed,enter,leave,render,build,tick,reconcile,cancel,save,edit,openSaved,undo};
}
