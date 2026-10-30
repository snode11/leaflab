import {playgroundReady} from './app.mjs';
import {winnerRegions,observation} from './lab.mjs';
import {cohort,changedCases,wall,appendSnapshot,challengeSession,classSelection} from './study.mjs';
import {esc,pct,name} from './render.mjs';
import * as view from './studio-render.mjs';

const base=await playgroundReady;
if(base)install(base);
function install(base){
 const nav=document.createElement('nav');nav.className='studio-nav';nav.setAttribute('aria-label','Extend this experiment');
 nav.innerHTML='<span>KEEP EXPLORING</span><button data-open-tool="wall">Carry the mix to two photos ↗</button><button data-open-tool="lens">Open the 102-flower lens ↗</button><small>The photo bench stays right here.</small>';
 document.querySelector('.intro').before(nav);
 document.body.insertAdjacentHTML('beforeend',view.extensionShell());
 const dialog=document.querySelector('#extension'),q=s=>dialog.querySelector(s);
 const S={tool:'wall',generation:0,contexts:null,regions:null,weight:.5,lens:null,lensPromise:null,ids:[76],focus:76,seed:'all',combine:false,outcome:'all',page:0,pins:[],scroll:{wall:0,lens:0},lastFocus:null};
 const names=base.data.flowers.classNames;
 const say=message=>{q('#extension-announce').textContent=message;};
 const motion=()=>!document.documentElement.classList.contains('reduced-motion')&&!matchMedia('(prefers-reduced-motion: reduce)').matches;
 function emphasize(node){if(node&&motion())node.animate([{opacity:.55,transform:'translateY(7px)'},{opacity:1,transform:'translateY(0)'}],{duration:200,easing:'cubic-bezier(.22,.7,.15,1)'});}
 function saveScroll(){S.scroll[S.tool]=q('.extension-scroll').scrollTop;}
 function close(){saveScroll();S.generation++;dialog.close();}
 dialog.addEventListener('cancel',()=>{saveScroll();S.generation++;});
 dialog.addEventListener('close',()=>S.lastFocus?.isConnected&&S.lastFocus.focus({preventScroll:true}));

 async function open(tool,trigger){
  if(!['wall','lens'].includes(tool))return;
  if(dialog.open)saveScroll();else S.lastFocus=trigger||document.activeElement;
  S.tool=tool;const generation=++S.generation;
  dialog.dataset.tool=tool;dialog.dataset.ready='false';
  q('#wall-tool').hidden=tool!=='wall';q('#lens-tool').hidden=tool!=='lens';
  dialog.setAttribute('aria-label',tool==='wall'?'Carry the same mix across two saved photographs':'Explore the retained Flowers class outcomes');
  dialog.removeAttribute('aria-labelledby');
  dialog.querySelectorAll('[data-tool]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tool===tool)));
  q('#extension-status').textContent=tool==='wall'?'Admitting both exact photographs and their recorded branch receipts…':'Reading verified class counts and reference photographs…';
  q('#wall-cases').hidden=true;q('#wall-consequence').hidden=true;
  q('#lens-tool').classList.add('tool-loading');q('[data-ext="save"]').disabled=true;
  if(!dialog.open)dialog.showModal();
  try{
   if(tool==='wall'){
    const contexts=await Promise.all(['flowers-74','flowers-4'].map(base.loadComparisonContext));
    if(generation!==S.generation||!dialog.open)return;
    S.contexts=contexts;S.regions=Object.fromEntries(contexts.map(c=>[c.id,Object.fromEntries(['A','B'].map(k=>[k,winnerRegions(c.models[k].branches.overview_probabilities,c.models[k].branches.detail_probabilities)]))]));
    q('#wall-cases').innerHTML=view.wallFrame(contexts);
    await Promise.all([...q('#wall-cases').querySelectorAll('img')].map(img=>img.decode()));
    if(generation!==S.generation||!dialog.open)return;
    for(const c of contexts)q(`[data-wall-rulers="${c.id}"]`).innerHTML=view.wallRulers(S.regions[c.id],names);
    renderWall();q('#wall-cases').hidden=false;q('#wall-consequence').hidden=false;
   }else{
    if(!S.lensPromise)S.lensPromise=loadLens().catch(error=>{S.lensPromise=null;throw error;});
    const lens=await S.lensPromise;if(generation!==S.generation||!dialog.open)return;
    S.lens=lens;renderLens(true);q('#lens-tool').classList.remove('tool-loading');
   }
   if(generation!==S.generation||!dialog.open)return;
   q('#extension-status').textContent='';q('[data-ext="save"]').disabled=S.pins.length>=4;dialog.dataset.ready='true';
   q('.extension-scroll').scrollTop=S.scroll[tool];say(tool==='wall'?'Both bound photographs ready. One control changes both calculations.':'All 102 classes available. The selected class and fitted run control the descriptive results.');
  }catch(error){
   if(generation!==S.generation||!dialog.open)return;
   q('#extension-status').innerHTML=`${esc(error.message)} <button data-ext="retry">Retry this tool</button>`;
   q('#lens-tool').classList.add('tool-loading');say('No replacement scores or counts were substituted.');
  }
 }
 async function loadLens(){
  const response=await fetch('/study-lens.json',{credentials:'same-origin'});
  if(!response.ok)throw new Error('The retained-study source could not be verified.');
  const data=await response.json();
  if(data.schema!=='leaflab.study-lens.v1'||data.classes?.length!==102||data.seeds?.join()!=='17,29,43'||!/^[a-f0-9]{64}$/.test(data.source?.sha256))throw new Error('Incomplete study identity.');
  for(const c of data.classes)if(c.name!==names[c.id]||c.reference?.split!=='train'||!c.reference.image_url.startsWith('/api/demo/field-guide/images/'))throw new Error('Class/reference identity mismatch.');
  const full=cohort(data,data.classes.map(c=>c.id),'all'),expected=base.data.flowers.study;
  if(full.photos!==6149||full.corrections!==1182||full.regressions!==417||['A','B'].some(k=>Math.abs(full.macro[k]-expected.arms[k].macroRecall.mean)>1e-12))throw new Error('Complete-study arithmetic disagrees with its bound source.');
  return data;
 }
 function renderWall(){
  if(!S.contexts)return;
  const values=wall(S.contexts,S.weight);dialog.dataset.wallWeight=String(S.weight);
  for(const row of values)q(`[data-wall-output="${row.caseId}"]`).innerHTML=view.wallResults(row,names);
  q('#wall-mode').textContent=S.weight===.5?'Actual recorded final outputs':'What-if calculation · not evaluated';
  q('#wall-readout').textContent=`${(S.weight*100).toFixed(2)}% whole + ${((1-S.weight)*100).toFixed(2)}% pooled details`;
  q('#wall-balance').value=String(S.weight*1000);
  q('#wall-balance').setAttribute('aria-valuetext',`${(S.weight*100).toFixed(2)} percent whole, applied to both saved photographs. ${S.weight===.5?'Recorded final results.':'What-if arithmetic.'}`);
  dialog.querySelectorAll('.wall-cursor').forEach(n=>n.style.left=S.weight*100+'%');
  const first=values[0].models.A.reference_match,second=values[1].models.B.reference_match;
  q('#wall-consequence').textContent=`Photo 74: A ${first?'matches':'misses'} the reference. Photo 4: B ${second?'matches':'still misses'} it. `+(second?'':'No balance of photo 4’s two saved B branches makes its source class the leader. ')+ 'This is a counterexample, not a population accuracy estimate.';
 }
 function setWall(weight){if(!S.contexts||!Number.isFinite(weight))return;S.weight=Math.max(0,Math.min(1,weight));renderWall();}
 function renderLens(field=false){
  if(!S.lens)return;
  const x=cohort(S.lens,S.ids,S.seed);
  dialog.dataset.lensIds=S.ids.join(',');dialog.dataset.lensSeed=String(S.seed);dialog.dataset.lensDifference=String(x.difference);
  q('#lens-seed').value=String(S.seed);q('#lens-add').checked=S.combine;q('#lens-outcome').value=S.outcome;
  if(field)q('#class-field').innerHTML=view.classTiles(S.lens,S.ids,S.focus,S.seed);
  q('#lens-focus').innerHTML=view.selectionHeading(S.lens,S.ids);
  q('#cohort-figures').innerHTML=view.cohortFigures(x);
  const lower=S.lens.classes.filter(c=>cohort(S.lens,[c.id],'all').difference<-1e-12).map(c=>c.id);
  if(S.seed!=='all'&&S.ids.length===lower.length&&S.ids.every(id=>lower.includes(id)))q('#cohort-figures').insertAdjacentHTML('beforeend',`<p class="subset-note">These five classes were selected by their lower three-fit mean. Individual fitted runs can differ; the values here are for seed ${S.seed}.</p>`);
  const full=base.data.flowers.study,c=full.contrasts['B-A'];
  q('#full-study-anchor').innerHTML=`<span>COMPLETE STUDY · MEAN MACRO RECALL<br><small>6,149 test photographs · all 102 classes · three fitted runs</small></span><strong>${pct(full.arms.A.macroRecall.mean)} <span>→</span> ${pct(full.arms.B.macroRecall.mean)}</strong><strong>+${(c.mean_macro_difference*100).toFixed(2)} pp</strong><small>Does not change with your selection</small>`;
  q('#confusion-paths').innerHTML=view.confusionHTML(S.lens,S.focus,S.seed);
  q('#confusion-paths').hidden=x.empty;
  renderLedger();
 }
 function renderLedger(){
  const records=changedCases(base.data.flowers.study.caseRecords,S.ids,S.seed,S.outcome);
  S.page=Math.min(Math.max(0,S.page),Math.max(0,Math.ceil(records.length/25)-1));
  q('#case-ledger').innerHTML=view.ledger(records,S.page,names);q('#case-fact').textContent='';
 }
 function chooseClass(id){
  if(!Number.isInteger(id)||!S.lens?.classes[id])return;
  const from=q(`[data-lens-class="${id}"] img`)?.getBoundingClientRect();
  const next=classSelection(S.ids,id,S.combine);S.focus=next.focus;S.ids=next.ids;S.page=0;
  // Preserve the reference image elements and their scroll position during selection.
  q('#class-field').querySelectorAll('[data-lens-class]').forEach(b=>{b.classList.toggle('is-focused',Number(b.dataset.lensClass)===S.focus);b.setAttribute('aria-pressed',String(S.ids.includes(Number(b.dataset.lensClass))));});
  renderLens(false);emphasize(q('.cohort-stage'));
  const image=q('#lens-focus>img'),to=image?.getBoundingClientRect();
  if(S.focus===id&&image&&from&&motion()&&from.top>=q('.extension-scroll').getBoundingClientRect().top&&from.bottom<=q('.extension-scroll').getBoundingClientRect().bottom){
   image.animate([{transform:`translate(${from.left-to.left}px,${from.top-to.top}px) scale(${from.width/to.width})`,opacity:.7},{transform:'translate(0,0) scale(1)',opacity:1}],{duration:260,easing:'cubic-bezier(.22,.7,.15,1)'});
  }
  say(`${names[id]} ${S.ids.includes(id)?'included':'removed'}. ${S.ids.length} classes in the current descriptive cohort.`);
 }
 function snapshots(){
  q('#snapshot-count').textContent=String(S.pins.length);
  q('[data-ext="save"]').disabled=S.pins.length>=4||dialog.dataset.ready!=='true';
  q('[data-ext="save"]').title=S.pins.length>=4?'Four saved challenges. Remove one to keep another.':'';
  q('#challenge-snapshots').innerHTML=S.pins.map((p,i)=>`<div class="challenge-pin"><button data-pin-restore="${i}"><span>${i+1}</span><div><strong>${p.kind==='wall'?'Two-photo challenge':p.ids.length+'-class lens'}</strong><small>${p.kind==='wall'?(p.weight*100).toFixed(2)+'% whole':p.seed==='all'?'Three-fit mean':'Seed '+p.seed}</small></div></button><button data-pin-remove="${i}" aria-label="Remove saved challenge ${i+1}">×</button></div>`).join('');
 }
 function snapshot(){
  if(S.tool==='wall'){
   if(!S.contexts)throw new Error('Both exact sources must be ready before keeping a challenge.');
   return {kind:'wall',weight:S.weight,native_execution:false,observations:S.contexts.map(c=>observation(c,S.weight,0))};
  }
  if(!S.lens)throw new Error('Study source is not ready.');
  return {kind:'lens',ids:[...S.ids],focused_class:S.focus,seed:S.seed,combine:S.combine,outcome:S.outcome,page:S.page,source_sha256:S.lens.source.sha256,source_path:S.lens.source.path,native_execution:false,summary:cohort(S.lens,S.ids,S.seed),changed_case_ids:changedCases(base.data.flowers.study.caseRecords,S.ids,S.seed,S.outcome).map(r=>r.id)};
 }
 function exportSession(){
  const payload=challengeSession(S.pins,dialog.dataset.ready==='true'?snapshot():null);
  const blob=new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='LeafLab_Extended_Playground_Session.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);say('Session exported with exact source identities and calculated values.');
 }
 async function openPhoto(id,weight=.5){
  if(!['flowers-74','flowers-4'].includes(id))return;
  close();await base.selectCase(id,{weight,capture:0,expanded:true});
 }
 document.querySelectorAll('[data-open-tool]').forEach(b=>b.addEventListener('click',()=>open(b.dataset.openTool,b)));
 dialog.addEventListener('click',async event=>{
  const el=event.target.closest('button');if(!el)return;
  try{
   if(el.dataset.tool){await open(el.dataset.tool);return;}
   if(el.dataset.lensClass!==undefined){chooseClass(Number(el.dataset.lensClass));return;}
   if(el.dataset.toClass!==undefined){S.combine=false;chooseClass(Number(el.dataset.toClass));return;}
   if(el.dataset.wallRegion){const c=el.closest('[data-wall-case]'),[key,index]=el.dataset.wallRegion.split(':'),r=S.regions[c.dataset.wallCase][key][Number(index)];setWall((r.start+r.end)/2);return;}
   if(el.dataset.openPhoto){await openPhoto(el.dataset.openPhoto,S.weight);return;}
   if(el.dataset.openRetained){const r=base.data.flowers.study.caseRecords.find(r=>r.id===el.dataset.openRetained);if(r?.seed===17&&[4,74].includes(r.image_id))await openPhoto('flowers-'+r.image_id);return;}
   if(el.dataset.caseFact){const r=base.data.flowers.study.caseRecords.find(r=>r.id===el.dataset.caseFact);q('#case-fact').textContent=`${r.id}: ${names[r.reference_class]}. A ${r.reference_match.baseline?'matched':'missed'} the source reference; B ${r.reference_match.candidate?'matched':'missed'} it. This exact fitted response/photo is not supplied for full replay. No predicted category or substitute image has been invented.`;return;}
   if(el.dataset.ledgerPage!==undefined){S.page=Number(el.dataset.ledgerPage);renderLedger();return;}
   if(el.dataset.outcome){S.outcome=el.dataset.outcome;S.page=0;q('#lens-outcome').value=S.outcome;renderLedger();q('.changed-ledger').scrollIntoView({block:'start',behavior:motion()?'smooth':'instant'});return;}
   if(el.dataset.pinRestore!==undefined){
    const p=S.pins[Number(el.dataset.pinRestore)];if(!p)return;
    if(p.kind==='wall')S.weight=p.weight;else{S.ids=[...p.ids];S.focus=p.focused_class;S.seed=p.seed;S.combine=p.combine;S.outcome=p.outcome;S.page=p.page;}
    await open(p.kind);say('Saved challenge restored with its original scope and source bindings.');return;
   }
   if(el.dataset.pinRemove!==undefined){S.pins.splice(Number(el.dataset.pinRemove),1);snapshots();return;}
   const action=el.dataset.ext;
   if(action==='close')close();
   else if(action==='retry')await open(S.tool);
   else if(action==='wall-reset')setWall(.5);
   else if(action==='all-classes'){S.ids=S.lens.classes.map(c=>c.id);S.page=0;renderLens(true);}
   else if(action==='lower-classes'){S.ids=S.lens.classes.filter(c=>cohort(S.lens,[c.id],'all').difference<-1e-12).map(c=>c.id);S.focus=S.ids[0];S.page=0;renderLens(true);}
   else if(action==='clear-classes'){S.ids=[];S.page=0;renderLens(true);}
   else if(action==='save'){S.pins=appendSnapshot(S.pins,snapshot());snapshots();say('Challenge kept. Its stored state will not change as you keep exploring.');}
   else if(action==='export')exportSession();
  }catch(error){q('#extension-status').textContent=error.message;say(error.message);}
 });
 q('#wall-balance').addEventListener('input',e=>setWall(Number(e.target.value)/1000));
 q('#wall-balance').addEventListener('keydown',e=>{
  if(!['Home','End','ArrowLeft','ArrowRight','ArrowUp','ArrowDown','PageUp','PageDown'].includes(e.key))return;
  e.preventDefault();const direction=['ArrowLeft','ArrowDown','PageDown'].includes(e.key)?-1:1;
  setWall(e.key==='Home'?0:e.key==='End'?1:S.weight+direction*((e.shiftKey||e.key.startsWith('Page')) ? .05 : .01));
 });
 q('#lens-seed').addEventListener('change',e=>{S.seed=e.target.value==='all'?'all':Number(e.target.value);S.page=0;renderLens(true);});
 q('#lens-add').addEventListener('change',e=>{S.combine=e.target.checked;});
 q('#lens-outcome').addEventListener('change',e=>{S.outcome=e.target.value;S.page=0;renderLedger();});
 q('#class-field').addEventListener('keydown',e=>{
  if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End'].includes(e.key))return;
  const b=e.target.closest('[data-lens-class]');if(!b)return;e.preventDefault();
  const columns=Math.max(1,getComputedStyle(q('#class-field')).gridTemplateColumns.split(' ').length),id=Number(b.dataset.lensClass);
  const delta={ArrowLeft:-1,ArrowRight:1,ArrowUp:-columns,ArrowDown:columns}[e.key];
  const next=e.key==='Home'?0:e.key==='End'?101:Math.max(0,Math.min(101,id+delta));
  q(`[data-lens-class="${next}"]`).focus();
 });
 // Neutral fallback for a broken reference thumbnail, never a different flower.
 dialog.addEventListener('error',e=>{if(e.target instanceof HTMLImageElement){e.target.classList.add('asset-unavailable');e.target.alt='Reference photograph unavailable';}},true);
 document.documentElement.dataset.extendedPlayground='ready';
}
