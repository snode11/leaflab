import {inspectorView,savedReportsView,filteredRows,OUTCOMES} from './inspector-view.mjs';
const enc=encodeURIComponent;
export function createInspector({api,main,notice,isActive=()=>true,onOpen=()=>{},newId=()=>crypto.randomUUID(),download=url=>{const a=document.createElement('a');a.href=url;a.download='';document.body.append(a);a.click();a.remove();}}){
 const state={screen:'inspector',snapshot:null,sourceId:'plantcity',outcome:'',labelId:'',query:'',selectedIds:[],activeId:null,pageSize:24,page:0,title:'',reports:[],savedReport:null,pending:null,saving:false,loading:false,error:null,includeImages:false,missingPreviews:[]};
 let epoch=0;
 const view=()=>({source_id:state.sourceId,outcome:state.outcome,label_id:state.labelId,query:state.query,selected_ids:[...state.selectedIds]});
 function render(){
  if(!isActive())return;
  const focus=main.querySelector(':focus'),key=focus?.dataset?.inspector,id=focus?.dataset?.id;
  main.classList.remove('evidence-workspace','workbench','assistant-workspace');main.classList.add('inspector-workspace');
  main.innerHTML=state.screen==='inspector-reports'?savedReportsView(state):inspectorView(state);
  if(key)Array.from(main.querySelectorAll?.('[data-inspector]')||[]).find(n=>n.dataset.inspector===key&&n.dataset.id===id)?.focus({preventScroll:true});
 }
 async function enter(page='inspector'){
  const stamp=++epoch;state.screen=page;state.loading=true;state.error=null;render();
  try{if(page==='inspector-reports'){const value=await api('/api/inspector/reports');if(stamp===epoch)state.reports=value.reports||[];}
   else if(!state.snapshot){const value=await api('/api/inspector/comparison');if(stamp===epoch){state.snapshot=value;if(!value.sources.some(x=>x.source_id===state.sourceId))state.sourceId=value.sources[0].source_id;}}
  }catch(error){if(stamp===epoch){state.error=error.message;notice(error.message,true);}}
  finally{if(stamp===epoch){state.loading=false;render();}}
 }
 function leave(){epoch++;state.loading=false;}
 function assertEditable(){if(state.saving)throw Error('Wait for this save to finish.');}
 function setFilter(kind,value){assertEditable();if(kind==='sourceId'&&!state.snapshot?.sources.some(x=>x.source_id===value))throw Error('Unknown source.');if(kind==='outcome'&&value&&!OUTCOMES[value])throw Error('Unknown outcome.');if(kind==='labelId'&&value&&!state.snapshot?.labels.includes(value))throw Error('Unknown class.');if(!['sourceId','outcome','labelId','query'].includes(kind)||typeof value!=='string'||(kind==='query'&&value.length>128))throw Error('Invalid filter.');state[kind]=value;state.page=0;state.activeId=null;render();}
 function toggleSelected(id){assertEditable();if(!state.snapshot?.rows.some(r=>r.image_id===id))throw Error('Unknown case.');if(state.selectedIds.includes(id))state.selectedIds=state.selectedIds.filter(x=>x!==id);else{if(state.selectedIds.length>=24)throw Error('Keep at most 24 examples.');state.selectedIds.push(id);}render();}
 function acceptReport(report){state.savedReport=report;state.snapshot=report.snapshot;state.title=report.title;const v=report.view;state.sourceId=v.source_id;state.outcome=v.outcome;state.labelId=v.label_id;state.query=v.query;state.selectedIds=[...v.selected_ids];state.activeId=filteredRows(state)[0]?.image_id||null;state.page=0;state.screen='inspector';state.loading=false;state.error=null;}
 async function openSaved(id){assertEditable();const stamp=++epoch;const report=await api('/api/inspector/reports/'+enc(id));if(stamp!==epoch)return;acceptReport(report);onOpen();render();return report;}
 async function reconcile(expectedEpoch=epoch){
  const pending=state.pending;if(!pending)return state.savedReport;
  const report=await api('/api/inspector/reports/by-command/'+enc(pending.command_id));
  if(state.pending===pending){state.pending=null;if(expectedEpoch===epoch)acceptReport(report);render();}return report;
 }
 async function retryPending(){
  assertEditable();const pending=state.pending,stamp=epoch;if(!pending)return state.savedReport;
  state.saving=true;render();
  try{
   try{return await reconcile(stamp);}catch(error){if(error.status!==404)throw error;}
   if(state.pending!==pending)throw Error('Pending request changed.');
   const report=await api('/api/inspector/reports',{method:'POST',body:pending});state.pending=null;if(stamp===epoch)acceptReport(report);return report;
  }finally{state.saving=false;render();}
 }
 async function save(){
  assertEditable();if(state.pending)throw Error('Check the pending save before saving again.');if(!state.snapshot)throw Error('Comparison evidence is unavailable.');
  const title=state.title||'Qwen 4B · before and after fine-tuning';
  if(state.savedReport&&title===state.savedReport.title&&Object.entries(view()).every(([key,value])=>JSON.stringify(value)===JSON.stringify(state.savedReport.view[key])))return state.savedReport;
  const body={command_id:newId(),title,view:view()},stamp=epoch;state.pending=body;state.saving=true;state.error=null;render();
  try{const report=await api('/api/inspector/reports',{method:'POST',body});state.pending=null;if(stamp===epoch)acceptReport(report);notice('Comparison saved on this device.');return report;}
  catch(error){if(error.status>=400&&error.status<500){state.pending=null;throw error;}
   try{return await reconcile(stamp);}catch{state.error='Save could not be confirmed. Check the pending request; no duplicate was submitted.';throw Error(state.error);}
  }finally{state.saving=false;render();}
 }
 async function exportReport(format){if(!['html','csv','json'].includes(format))throw Error('Unknown export format.');const report=await save();download('/api/inspector/reports/'+enc(report.id)+'/export?format='+format+'&include_images='+(format==='html'&&state.includeImages?'1':'0'));}
 function fail(error){state.error=error.message;notice(error.message,true);render();}
 main.addEventListener('input',event=>{if(!isActive())return;if(event.target.id==='inspector-title')state.title=event.target.value;});
 main.addEventListener('change',event=>{if(isActive()&&event.target.id==='inspector-include-images')state.includeImages=event.target.checked;});
 main.addEventListener('submit',event=>{if(event.target.id!=='inspector-filter-form')return;event.preventDefault();try{state.labelId=main.querySelector('#inspector-label').value;setFilter('query',main.querySelector('#inspector-query').value);}catch(error){fail(error);}});
 main.addEventListener('error',event=>{const id=event.target.dataset?.inspectorPreview;if(!id)return;if(!state.missingPreviews.includes(id))state.missingPreviews.push(id);const out=document.createElement('div');out.className='inspector-no-photo';out.textContent='Preview unavailable · metadata only';event.target.replaceWith(out);},true);
 main.addEventListener('click',event=>{const node=event.target.closest('[data-inspector]');if(!node||node.disabled||!isActive())return;const action=node.dataset.inspector,id=node.dataset.id;try{let op;
  if(action==='source')setFilter('sourceId',id);if(action==='outcome')setFilter('outcome',id);
  if(action==='case'){state.activeId=id;render();main.querySelector('.inspector-detail')?.scrollIntoView({block:'nearest'});}
  if(action==='select')toggleSelected(id);if(action==='previous'){state.page=Math.max(0,(Number(state.page)||0)-1);state.activeId=null;render();}if(action==='next'){state.page=(Number(state.page)||0)+1;state.activeId=null;render();}
  if(action==='save')op=save();if(action==='export')op=exportReport(id);if(action==='open-report')op=openSaved(id);if(action==='reconcile')op=reconcile();if(action==='retry-save')op=retryPending();if(action==='refresh-reports')op=enter('inspector-reports');
  if(action==='reload'){state.snapshot=null;state.savedReport=null;op=enter('inspector');}op?.catch(fail);
 }catch(error){fail(error);}});
 return {state,render,enter,leave,setFilter,toggleSelected,openSaved,save,reconcile,retryPending,exportReport};
}
