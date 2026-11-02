import {escape as esc} from './workshop-model.mjs';
import {restoreProtocol} from './workshop-protocols.mjs';
import {paintSnapshot,restorePaint} from './workshop-paint-model.mjs';
import {tileSnapshot,restoreTiles} from './workshop-tiles-model.mjs';
import {reelSnapshot,comparisonSnapshot} from './workshop-reel-model.mjs';
export const labTools=[['bench','Image bench'],['paint','Pixel Reveal'],['duel','Keep / Remove'],['scan','Region Scanner'],['zoom','Zoom Ladder'],['tiles','Tile Lab'],['reel','Response Reel'],['compare','Model Duel']];
/** Ordinary page sections; compatibility names do NOT open the dialog top layer. */
export function initializeToolPanels(document){
 const roots=[...document.querySelectorAll('[data-lab-panel]')];
 for(const root of roots){
  if(root.dataset.pagePanelReady)continue;root.dataset.pagePanelReady='true';document.querySelector('main')?.append(root);
  root.setAttribute('role','region');root.setAttribute('tabindex','-1');root.removeAttribute('aria-modal');root.hidden=true;
  Object.defineProperty(root,'open',{configurable:true,get:()=>root.hasAttribute('open')});
  root.close=()=>{if(!root.open)return;root.removeAttribute('open');root.hidden=true;if(document.body.dataset.labTool===root.dataset.labPanel)document.body.dataset.labTool='bench';root.dispatchEvent(new Event('close'));};
  root.showModal=()=>{for(const other of roots)if(other!==root&&other.open)other.close();root.hidden=false;root.setAttribute('open','');document.body.dataset.labTool=root.dataset.labPanel;root.scrollIntoView?.({block:'start',behavior:'instant'});root.focus?.({preventScroll:true});};
 }
}
export function labNavigation(active,locked=false){
 if(!labTools.some(([id])=>id===active))throw new Error('Unknown lab tool.');
 return `<nav class="lab-navigation" aria-label="Same photograph · switch tools">${labTools.map(([id,label])=>`<button type="button" data-lab="${id}"${id===active?' aria-current="page"':''}${locked?' disabled':''}>${esc(label)}</button>`).join('')}<span>Same photo · no automatic runs</span></nav>`;
}
function validEntry(entry,sources){
 const protocol=restoreProtocol(entry?.protocol,sources);if(!protocol)return null;
 return {protocol,selectedStep:protocol.steps.some(s=>s.id===entry.selectedStep)?entry.selectedStep:protocol.steps[0]?.id};
}
const stamp=protocol=>JSON.stringify([protocol.kind,protocol.case_id,protocol.source_sha256]);
export function rememberDraft(cache,protocol,selectedStep,sources){
 const entry=validEntry({protocol,selectedStep},sources);if(!entry)throw new Error('This draft does not match the registered source.');
 const next=(Array.isArray(cache)?cache:[]).map(e=>validEntry(e,sources)).filter(Boolean);
 const index=next.findIndex(e=>stamp(e.protocol)===stamp(entry.protocol));
 if(index<0){if(next.length>=48)throw new Error('48 draft slots are full. Export them before creating another; no draft was removed.');next.push(entry);}else next[index]=entry;
 return structuredClone(next);
}
export function recallDraft(cache,kind,source){
 const wanted=JSON.stringify([kind,source.id,source.image.sha256]);
 for(const candidate of Array.isArray(cache)?cache:[]){const entry=validEntry(candidate,[source]);if(entry&&stamp(entry.protocol)===wanted)return structuredClone(entry);}
 return null;
}

// Display-only snapshots. A full cache refuses a new slot; it never evicts work.
export const TOOL_SESSION_LIMIT=128;
export const TOOL_SESSION_BYTES=1600*1024;
const toolFields={paint:'paintDraft',tiles:'tileDraft',reel:'reelSession',compare:'comparisonSession'},cleanCaches=new WeakSet();
const exactKeys=(value,keys)=>value&&Object.keys(value).sort().join(',')===[...keys].sort().join(',');
function sessionSource(source){
 const {id,image}=source||{};
 if(typeof id!=='string'||id.length>180||!/^[a-zA-Z0-9_.-]+$/.test(id)||!/^[a-f0-9]{64}$/.test(image?.sha256||'')||![image.width,image.height].every(Number.isSafeInteger)||Math.min(image.width,image.height)<32||image.width*image.height>20_000_000)throw Error('An exact source photograph is required for the display session.');
 return {id,image:{sha256:image.sha256,width:image.width,height:image.height}};
}
const sessionKey=(tool,source)=>JSON.stringify([tool,source.id,source.image.sha256]);
function cleanSession(tool,source,value){
 if(!Object.hasOwn(toolFields,tool))throw Error('Unknown display session tool.');
 if(tool==='paint'){const saved=restorePaint(value,source);if(saved)return paintSnapshot(source,saved.mask,saved.kind,saved.brush);}
 if(tool==='tiles'){const saved=restoreTiles(value,source);if(saved)return tileSnapshot(source,saved);}
 if(tool==='reel'&&exactKeys(value,['schema','case_id','source_sha256','selected','classId'])&&value.schema==='leaflab.response-reel.v1'&&value.case_id===source.id&&value.source_sha256===source.image.sha256)return reelSnapshot(source,value.selected,value.classId);
 if(tool==='compare'){
  const required=['schema','case_id','source_sha256','selected','classId','bounds','mode','alpha','rack'],allowed=[...required,'editing','referenceId','layout'];
  if(value&&required.every(k=>Object.hasOwn(value,k))&&Object.keys(value).every(k=>allowed.includes(k))&&value.schema==='leaflab.model-duel.v1'&&value.case_id===source.id&&value.source_sha256===source.image.sha256)return comparisonSnapshot(source,value);
 }
 throw Error('The display session does not match this exact source or snapshot schema.');
}
function boundedSessions(cache){
 if(cache.length>TOOL_SESSION_LIMIT)throw Error('All 128 display session slots are full. No saved draft was removed; keep this source or export before adding another.');
 if(new TextEncoder().encode(JSON.stringify(cache)).length>TOOL_SESSION_BYTES)throw Error('The display session cache is full. No saved draft was removed; keep this source or export before adding another.');
 cleanCaches.add(cache);return cache;
}
export function rememberToolSession(cache,tool,source,value){
 source=sessionSource(source);const session=cleanSession(tool,source,value),prior=cleanCaches.has(cache)?cache:restoreToolSessions(cache),next=[...prior],key=sessionKey(tool,source),index=next.findIndex(e=>sessionKey(e.tool,e.source)===key),entry={tool,source,session};
 if(index<0)next.push(entry);else next[index]=entry;
 return boundedSessions(next);
}
export function recallToolSession(cache,tool,source,legacy=null){
 try{
  const target=sessionSource(source),entry=(Array.isArray(cache)?cache:[]).find(e=>e?.tool===tool&&e.source?.id===target.id&&e.source?.image?.sha256===target.image.sha256);
  if(entry){if(entry.source.image.width!==target.image.width||entry.source.image.height!==target.image.height)return null;return cleanSession(tool,target,entry.session);}
  return legacy?cleanSession(tool,target,legacy):null;
 }catch{return null;}
}
export function restoreToolSessions(cache,sources,legacy={}){
 let next=[];if(Array.isArray(cache)&&cache.length>TOOL_SESSION_LIMIT)boundedSessions(cache);
 for(const entry of Array.isArray(cache)?cache:[]){
  try{
   if(!exactKeys(entry,['tool','source','session'])||!exactKeys(entry.source,['id','image'])||!exactKeys(entry.source.image,['sha256','width','height']))continue;
   const source=sessionSource(entry.source),registered=sources?.find(s=>s.id===source.id&&s.image?.sha256===source.image.sha256&&s.image.width===source.image.width&&s.image.height===source.image.height);
   if(sources&&!registered)continue;
   next=rememberToolSession(boundedSessions(next),entry.tool,registered||source,entry.session);
  }catch(error){if(/full/.test(error.message))throw error;}
 }
 for(const [tool,field]of Object.entries(toolFields)){
  const value=legacy?.[field],source=sources?.find(s=>s.id===value?.case_id&&s.image?.sha256===value?.source_sha256);
  if(!source||next.some(e=>sessionKey(e.tool,e.source)===sessionKey(tool,source)))continue;
  let session;try{session=cleanSession(tool,source,value);}catch{continue;}
  next=rememberToolSession(boundedSessions(next),tool,source,session);
 }
 return boundedSessions(next);
}
/** Atomic status lets the source/navigation owner refuse a lossy departure. */
export function stashToolSession(state,tool,source,value){
 try{
  let next=cleanCaches.has(state.toolSessions)?state.toolSessions:restoreToolSessions(state.toolSessions);
  const sources=state.server?.cases||[source];
  for(const [legacyTool,field]of Object.entries(toolFields)){
   const legacy=state[field],oldSource=sources.find(s=>s.id===legacy?.case_id&&s.image?.sha256===legacy?.source_sha256);
   if(!oldSource||next.some(e=>sessionKey(e.tool,e.source)===sessionKey(legacyTool,oldSource)))continue;
   let saved;try{saved=cleanSession(legacyTool,oldSource,legacy);}catch{continue;}
   next=rememberToolSession(next,legacyTool,oldSource,saved);
  }
  next=rememberToolSession(next,tool,source,value);state.toolSessions=next;state[toolFields[tool]]=structuredClone(next.find(e=>sessionKey(e.tool,e.source)===sessionKey(tool,source)).session);return {ok:true};
 }catch(error){return {ok:false,reason:error.message};}
}
