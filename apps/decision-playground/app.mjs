import {loadTenViewReceipt} from '/presenter/ten-view-data.mjs';
import {loadBoundPhoto} from './photo.mjs';
import {output,rank,winnerRegions,nextTurn,normalizedBounds,observation,ownsBenchEscape} from './lab.mjs';
import * as ui from './render.mjs';

const root=document.querySelector('#app');
const state={data:null,context:null,caseId:'flowers-74',weight:.5,capture:0,expanded:false,observations:[],generation:0,captureGeneration:0,regions:null,reduced:false};
const cache=new Map();
const $=selector=>root.querySelector(selector);
const all=selector=>[...root.querySelectorAll(selector)];
const announce=message=>{$('#announcement').textContent=message;};
const title=id=>ui.name(state.data.flowers.classNames,id);

function sourceCase(id){return state.data.flowers.cases.find(item=>item.id===id);}
// Shared by the additive studio; the original root imports no extension code.
async function loadComparisonContext(id){
 if(!['flowers-74','flowers-4'].includes(id))throw new Error('No complete branch receipt for this source.');
 const photo=sourceCase(id);
 if(!cache.has(id)){
  const pending=(async()=>{
   const loadedPhoto=await loadBoundPhoto(photo.image);
   try{return {...await loadTenViewReceipt(id),loadedPhoto};}
   catch(error){loadedPhoto.dispose();throw error;}
  })().catch(error=>{if(cache.get(id)===pending)cache.delete(id);throw error;});
  cache.set(id,pending);
 }
 const saved=await cache.get(id);
 return {...photo,models:saved.result.models,views:saved.result.models.A.views,inputSha256:saved.result.input.sha256,
  receiptSha256:saved.receiptSha256,requestId:saved.result.request_id,loadedPhoto:saved.loadedPhoto};
}
function choiceButtons(){
 $('#photo-choices').innerHTML=['flowers-74','flowers-4'].map(id=>{
  const item=sourceCase(id);
  return `<button data-case="${id}" aria-pressed="${state.caseId===id}"><img src="${ui.esc(ui.photoURL(item.image.url))}" alt="Photograph ${item.imageId}"><span><strong>Photograph ${item.imageId}</strong><small>${id==='flowers-74'?'Recorded correction':'Recorded regression'}</small></span></button>`;
 }).join('');
}

async function selectCase(id,{weight=.5,capture=0,expanded=state.expanded}={}){
 if(!['flowers-74','flowers-4'].includes(id))return;
 const generation=++state.generation;
 state.caseId=id;state.context=null;state.regions=null;
 state.captureGeneration++;
 state.weight=weight;state.capture=capture;state.expanded=expanded;
 root.classList.add('is-loading');root.dataset.caseId=id;root.dataset.ready='false';
 choiceButtons();
 const photo=sourceCase(id);
 $('#original').alt=`Oxford Flowers 102 photograph ${photo.imageId}, source reference ${photo.reference.display_name}`;
 delete $('#original').dataset.source;
 $('#bench').inert=true;$('.balance-dock').inert=true;
 $('#photo-label').textContent=`PHOTOGRAPH ${photo.imageId} · ORIGINAL ${photo.image.width} × ${photo.image.height}`;
 $('#results').innerHTML='';$('#race').innerHTML='';$('#turn-map').innerHTML='';
 $('#mode-label').textContent='Reading this photo’s verified receipt';
 $('#load-state').textContent='Opening the exact recorded inputs and branch outputs. No model runs.';
 $('#decision-message').textContent='The new selection has no displayed result until its bound receipt passes.';
 $('#capture-drawer').hidden=true;$('#capture-popout').hidden=true;$('#image-stage').classList.remove('is-expanded');
 try{
  const saved=await loadComparisonContext(id);
  if(generation!==state.generation)return;
  $('#original').src=saved.loadedPhoto.url;
  await $('#original').decode();
  if(generation!==state.generation)return;
  $('#original').dataset.source=saved.loadedPhoto.source;
  state.context=saved;
  state.regions=Object.fromEntries(['A','B'].map(key=>{const b=state.context.models[key].branches;return [key,winnerRegions(b.overview_probabilities,b.detail_probabilities)];}));
  $('#turn-map').innerHTML=ui.turnMaps(state.context,state.regions,state.data.flowers.classNames);
  $('#capture-strip').innerHTML=ui.captures(state.context,state.capture);
  $('#photo-reference').innerHTML=`<div><small>Dataset reference—not inferred from the current mix</small><strong>${ui.esc(ui.name(state.data.flowers.classNames,photo.reference.class_id))}</strong></div><small>Oxford Flowers 102 · previously examined<br>Original photo and exact captured inputs</small>`;
  root.classList.remove('is-loading');root.dataset.ready='true';$('#load-state').textContent='';
  $('#bench').inert=false;$('.balance-dock').inert=false;
  setExpanded(state.expanded);updateScores();
  announce(`Photograph ${photo.imageId} ready. Both students use the same recorded inputs. ${weight===.5?'Actual saved 50/50 answers.':'Restored counterfactual mix.'}`);
 }catch(error){
  if(generation!==state.generation)return;
  root.classList.remove('is-loading');$('#bench').inert=false;$('.balance-dock').inert=false;
  $('#mode-label').textContent='No confirmed result';
  $('#load-state').innerHTML=`${ui.esc(error.message)} <button data-action="retry">Retry this saved receipt</button>`;
  $('#decision-message').textContent='No other photograph’s scores were substituted.';
 }
}

function setExpanded(expanded){
 state.expanded=Boolean(expanded);
 if(!state.context)return;
 $('#image-stage').classList.toggle('is-expanded',state.expanded);
 $('#capture-drawer').hidden=!state.expanded;
 all('[data-action="split"]').forEach(button=>button.setAttribute('aria-pressed',String(state.expanded)));
 selectCapture(state.capture,false);
 if(state.expanded){
  // An explicit unfold brings the image AND its newly exposed controls above
  // the fixed balance dock; otherwise the first tile row can be occluded.
  $('#bench').scrollIntoView({block:'start',behavior:state.reduced||matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
 }
 if(state.expanded&&!state.reduced&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
  all('[data-capture]').forEach((node,index)=>node.animate([{opacity:0,transform:'translateY(-28px) rotate(-4deg) scale(.85)'},{opacity:1,transform:'translateY(0) rotate(0) scale(1)'}],{duration:240,delay:index*14,easing:'cubic-bezier(.22,.7,.15,1)'}));
 }
}

async function selectCapture(index,focus=false){
 if(!state.context||!Number.isInteger(index)||index<0||index>9)return;
 const captureGeneration=++state.captureGeneration,context=state.context;
 state.capture=index;
 const view=state.context.views[index],bounds=normalizedBounds(view.bounds,state.context.image.width,state.context.image.height);
 const mark=$('#crop-bound');
 mark.style.left=bounds.left*100+'%';mark.style.top=bounds.top*100+'%';mark.style.width=bounds.width*100+'%';mark.style.height=bounds.height*100+'%';
 $('#bound-label').textContent=index?`Detail ${index} · recorded bounds`:'Whole photograph';
 $('#capture-popout').hidden=true;
 $('#capture-image').src='data:image/png;base64,'+view.data_base64;
 $('#capture-image').alt=`Exact 224 by 224 captured ${index?'detail '+index:'whole'} input`;
 $('#capture-caption').textContent=`${index?'Detail '+index:'Whole'} · actual 224 × 224 input`;
 $('#capture-note').textContent=`${index?'Detail '+index:'Whole'} · original bounds [${view.bounds.join(', ')}]. Tile selection locates pixels; the detail score still pools all nine.`;
 all('[data-capture]').forEach(button=>button.setAttribute('aria-pressed',String(Number(button.dataset.capture)===index)));
 root.dataset.capture=String(index);
 if(focus)$(`[data-capture="${index}"]`)?.focus({preventScroll:true});
 try{
  await $('#capture-image').decode();
  if(captureGeneration!==state.captureGeneration||context!==state.context)return;
  $('#capture-popout').hidden=!state.expanded;
  if(state.expanded&&!state.reduced&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
   $('#capture-popout').animate([{opacity:.3,transform:'translate(-26px,-12px) rotate(0deg) scale(.8)'},{opacity:1,transform:'translate(0,0) rotate(3deg) scale(1)'}],{duration:240,easing:'cubic-bezier(.22,.7,.15,1)'});
  }
 }catch{
  if(captureGeneration!==state.captureGeneration||context!==state.context)return;
  $('#capture-popout').hidden=true;
  $('#capture-note').textContent='This capture preview could not be decoded. Select it again to retry. No replacement pixels or individual-tile scores were substituted.';
 }
}

function updateScores(message=''){
 if(!state.context)return;
 const previous={A:root.dataset.winnerA,B:root.dataset.winnerB};
 const recorded=state.weight===.5,c=state.context;
 root.dataset.mode=recorded?'recorded':'counterfactual';root.dataset.weight=String(state.weight);
 $('#mode-label').textContent=recorded?'● Recorded final result · fixed 50/50':'◇ What-if calculation · no model executed';
 $('#mode-label').classList.toggle('is-scenario',!recorded);
 $('#results').innerHTML=ui.results(c,state.weight,state.data.flowers.classNames,state.data.references.flowers);
 $('#race').innerHTML=ui.race(c,state.weight,state.data.flowers.classNames);
 $('#balance').value=String(state.weight*1000);
 $('#balance').setAttribute('aria-valuetext',`${(state.weight*100).toFixed(2)} percent whole; ${((1-state.weight)*100).toFixed(2)} percent pooled details. ${recorded?'Recorded final result.':'Counterfactual calculation.'}`);
 $('#whole-percent').textContent=`${(state.weight*100).toFixed(1)}% whole`;
 $('#detail-percent').textContent=`${((1-state.weight)*100).toFixed(1)}% details`;
 all('[data-cursor]').forEach(node=>node.style.left=state.weight*100+'%');
 const a=rank(output(c.models.A,state.weight).values)[0],b=rank(output(c.models.B,state.weight).values)[0];
 const matches=key=>rank(output(c.models[key],state.weight).values)[0].id===c.reference.class_id;
 const explanation=recorded?(matches('A')&&!matches('B')?'The counterexample: ordinary teaching matches; view-matched teaching misses.':!matches('A')&&matches('B')?'This recorded correction has a lower B top score. Higher score is not the same as being right.':'The actual recorded final outputs, not a chosen best mix.'):'The sliders change arithmetic—not pixels, training or the saved study. Restore 50/50 to return to the real model outputs.';
 $('#decision-message').textContent=message||explanation;
 root.dataset.winnerA=String(a.id);root.dataset.winnerB=String(b.id);
 if(!state.reduced&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
  for(const [key,winner] of [['A',a],['B',b]])if(previous[key]&&previous[key]!==String(winner.id)){
   $(`[data-model="${key}"]`).animate([{opacity:.65,transform:'perspective(900px) rotateX(-7deg) translateY(6px)'},{opacity:1,transform:'perspective(900px) rotateX(0deg) translateY(0)'}],{duration:210,easing:'cubic-bezier(.22,.7,.15,1)'});
  }
 }
}

function setWeight(weight,message=''){
 if(!state.context||!Number.isFinite(weight))return;
 state.weight=Math.min(1,Math.max(0,weight));
 updateScores(message);
}

function jumpTurn(key,direction){
 if(!state.context)return;
 const b=state.context.models[key].branches;
 const turn=nextTurn(b.overview_probabilities,b.detail_probabilities,state.weight,direction);
 if(!turn){updateScores(`${key} has no further leading-class change toward ${direction===1?'the whole view':'the pooled details'}. A stable answer is a valid result.`);return;}
 setWeight(turn.weight,`${key} changes leader at ${(turn.boundary*100).toFixed(3)}% whole contribution: ${title(turn.from)} → ${title(turn.to)}. This is a calculated decision boundary, not an evaluated model improvement.`);
}

function renderObservations(){
 const slots=Array.from({length:4},(_,index)=>{
  const saved=state.observations[index];
  if(!saved)return `<div class="observation-empty"><span>${String(index+1).padStart(2,'0')}</span>Keep a state to compare it here.</div>`;
  const photo=sourceCase(saved.case_id);
  return `<article class="observation-card"><button data-restore="${index}" aria-label="Restore observation ${index+1}, photograph ${photo.imageId}"><img src="${ui.esc(ui.photoURL(photo.image.url))}" alt="Saved photograph ${photo.imageId}"><span><strong>${saved.mode==='recorded'?'Recorded 50/50':'What-if '+(saved.whole_weight*100).toFixed(1)+'% whole'}</strong><small>A · ${ui.esc(title(saved.models.A.winner))}<br>B · ${ui.esc(title(saved.models.B.winner))}</small></span></button><button class="remove-observation" data-remove="${index}" aria-label="Remove observation ${index+1}">Remove</button></article>`;
 });
 $('#observations').innerHTML=slots.join('');
}

function keep(){
 if(!state.context)return;
 if(state.observations.length===4){announce('Four observations already kept. Remove one before keeping another.');$('#decision-message').textContent='All four observation slots are full. Remove one below to keep this state.';return;}
 const record=observation(state.context,state.weight,state.capture);
 state.observations.push(record);renderObservations();announce('Observation kept with its photo, receipt and exact mix.');
}

function exportObservations(){
 if(!state.context)return;
 const records=state.observations.length?state.observations:[observation(state.context,state.weight,state.capture)];
 const payload={schema:'leaflab.decision-playground.session.v1',candidate:true,native_execution:false,observations:records,
  source:'Previously recorded byte-verified A17/B17 branch receipts. Custom mixtures are calculations, not benchmark predictions.'};
 const blob=new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');
 a.href=url;a.download='LeafLab_Decision_Playground_Observations.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 announce(`${records.length} source-bound observations exported.`);
}

function sheet(kind){
 if(!state.context)return;
 const c=state.context,d=$('#sheet'),body=$('#sheet-body');
 if(kind==='classes'){
  $('#sheet-title').textContent='All 102 competing classes';
  body.innerHTML=`<p>${state.weight===.5?'Actual recorded 50/50 outputs':'What-if calculated outputs'} · photograph ${c.imageId} · ${(state.weight*100).toFixed(3)}% whole. Ordered by the larger A/B score, not confidence in correctness.</p><table><thead><tr><th>Class</th><th>A raw score</th><th>B raw score</th><th>B−A</th></tr></thead><tbody>${ui.classRows(c,state.weight,state.data.flowers.classNames)}</tbody></table>`;
 }else if(kind==='source'){
  $('#sheet-title').textContent='This photo. These recorded branches.';
  const record=observation(c,state.weight,state.capture);
  body.innerHTML=`<p>Only the 50/50 output is the recorded final model. Every other mix is an explicit arithmetic scenario. Selecting an image tile does not create a per-tile prediction.</p><pre>${ui.esc(JSON.stringify({...record,models:Object.fromEntries(Object.entries(record.models).map(([key,v])=>[key,{winner:v.winner,reference_match:v.reference_match,score_vector_length:v.values.length}]))},null,2))}</pre><p>Photograph and training-reference examples: Oxford Flowers 102 / original photographers. Private educational use. Original rights retained.</p>`;
 }else{
  const study=state.data.flowers.study,contrast=study.contrasts['B-A'],interval=contrast.macroRecallInterval;
  $('#sheet-title').textContent='The study—not two selected photographs';
  body.innerHTML=`<p>The same Compact architecture and ten-view input procedure. A already uses global teacher guidance; B adds teacher guidance matched to each view. The teacher was used in training, not running in this prototype.</p><div class="study-figures"><div><strong>${ui.pct(study.arms.A.macroRecall.mean)}</strong><span>A · mean macro recall</span></div><div><strong>${ui.pct(study.arms.B.macroRecall.mean)}</strong><span>B · mean macro recall</span></div><div><strong>+${(contrast.mean_macro_difference*100).toFixed(2)} pp</strong><span>B−A · independently rounded</span></div></div><p>${study.population.photos.toLocaleString()} official-test photographs · ${study.population.classes} classes · seeds ${study.population.seeds.join(' / ')}. Mean over separate fits, not an ensemble.</p><p>${(interval.confidence*100).toFixed(2)}% conditional interval for the macro-recall difference: ${(interval.bounds[0]*100).toFixed(4)} to ${(interval.bounds[1]*100).toFixed(4)} percentage points.</p><h3>Gains and harms both count</h3><p>${contrast.seed_photo_totals.corrections.toLocaleString()} corrections and ${contrast.seed_photo_totals.regressions.toLocaleString()} regressions across ${study.population.pairedDecisions.toLocaleString()} seed–photograph comparisons—not that many independent photographs. The selected examples are illustrative, not representative.</p><h3>What this playground does not establish</h3><p>Custom mix changes are not trained, tested improvements. They do not establish why view-matched teaching helps. The relative-pairing control and unsuccessful adaptive/feature-transfer follow-ups remain separate studies. Better Tomato diagnosis or healthy/background rejection is not demonstrated by Flowers results.</p>`;
 }
 if(!d.open)d.showModal();
}

function bind(){
 new ResizeObserver(entries=>{
  const height=entries[0].target.getBoundingClientRect().height;
  document.documentElement.style.setProperty('--dock-height',height+'px');
 }).observe($('.balance-dock'));
 root.addEventListener('click',async event=>{
  const el=event.target.closest('button');if(!el)return;
  if(el.dataset.case){await selectCase(el.dataset.case);return;}
  if(el.dataset.capture!==undefined){selectCapture(Number(el.dataset.capture));return;}
  if(el.dataset.turnModel){jumpTurn(el.dataset.turnModel,Number(el.dataset.direction));return;}
  if(el.dataset.regionModel&&state.context){const region=state.regions[el.dataset.regionModel][Number(el.dataset.region)];setWeight((region.start+region.end)/2);return;}
  if(el.dataset.restore!==undefined){const saved=state.observations[Number(el.dataset.restore)];if(saved)await selectCase(saved.case_id,{weight:saved.whole_weight,capture:saved.selected_capture,expanded:true});return;}
  if(el.dataset.remove!==undefined){state.observations.splice(Number(el.dataset.remove),1);renderObservations();return;}
  const action=el.dataset.action;
  if(action==='split')setExpanded(!state.expanded);
  else if(action==='weight')setWeight(Number(el.dataset.weight));
  else if(action==='reset')setWeight(.5);
  else if(action==='keep')keep();
  else if(action==='export')exportObservations();
  else if(['classes','study','source'].includes(action))sheet(action);
  else if(action==='close')$('#sheet').close();
  else if(action==='retry')await selectCase(state.caseId);
  else if(action==='motion'){state.reduced=!state.reduced;document.documentElement.classList.toggle('reduced-motion',state.reduced);el.setAttribute('aria-pressed',String(state.reduced));el.textContent=state.reduced?'Motion reduced':'Reduce motion';}
  else if(action==='fullscreen'){try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}catch{announce('Fullscreen is unavailable in this browser.');}}
 });
 $('#balance').addEventListener('input',event=>setWeight(Number(event.target.value)/1000));
 $('#balance').addEventListener('keydown',event=>{
  const key=event.key;if(!['ArrowLeft','ArrowDown','ArrowRight','ArrowUp','Home','End','PageUp','PageDown'].includes(key))return;
  event.preventDefault();const sign=['ArrowLeft','ArrowDown','PageDown'].includes(key)?-1:1;
  setWeight(key==='Home'?0:key==='End'?1:state.weight+sign*((key.startsWith('Page')||event.shiftKey) ? .05 : .01));
 });
 $('#capture-strip').addEventListener('keydown',event=>{
  if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
  event.preventDefault();selectCapture(event.key==='Home'?0:event.key==='End'?9:Math.max(0,Math.min(9,state.capture+(event.key==='ArrowRight'?1:-1))),true);
 });
 document.addEventListener('keydown',event=>{
  if(ownsBenchEscape(event.key,state.expanded,Boolean(document.querySelector('dialog[open]')))){setExpanded(false);$('[data-action="split"]').focus({preventScroll:true});}
 });
}

async function boot(){
 try{
  const response=await fetch('/presenter/data/demo-data.json',{credentials:'same-origin'});
  if(!response.ok)throw new Error('The source-bound demo data could not be read.');
  const data=await response.json();
  if(data?.flowers?.classNames?.length!==102||!data.flowers.cases?.some(c=>c.id==='flowers-74')||!data.flowers.study)throw new Error('The retained data contract is incomplete.');
  state.data=data;root.innerHTML=ui.shell();bind();renderObservations();await selectCase('flowers-74');
  return {data,loadComparisonContext,selectCase,current:()=>({caseId:state.caseId,weight:state.weight,capture:state.capture})};
 }catch(error){root.innerHTML=`<div class="boot"><span class="wordmark">LeafLab</span><h1>The reference did not open.</h1><p>${ui.esc(error.message)}</p><p>No scores were substituted. Reload to retry the read-only source.</p></div>`;}
}
export const playgroundReady=boot();
