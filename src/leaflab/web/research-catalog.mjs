import {escape as e} from './view.mjs';
import {renderValueBars} from './botanical-viz.mjs';

const text=value=>typeof value==='string'&&value.length>0;
const pin=value=>text(value?.path)&&Number.isSafeInteger(value.bytes)&&value.bytes>0&&typeof value.sha256==='string'&&/^[a-f0-9]{64}$/.test(value.sha256);
const units=['%','percentage_points','count','ms','seconds'];
const taskName={all:'All research',tomato:'Tomato',flowers:'Flowers102',historical:'Historical / archive'};
const exact=value=>'<pre>'+e(JSON.stringify(value,null,2))+'</pre>';

function requireCatalog(value){
 if(value?.schema!=='leaflab_research_catalog_v1'||value.status!=='complete'||value.live_inference!==false||value.pooled_leaderboard!==false||
    !pin(value.source)||!Array.isArray(value.studies)||!text(value.title)||!text(value.scope))throw Error('The source-bound research catalog is unavailable.');
 const ids=new Set();
 for(const study of value.studies){
  if(!text(study.id)||ids.has(study.id)||!['tomato','flowers','historical'].includes(study.task)||!text(study.title)||!text(study.date)||!text(study.stage)||!text(study.status)||!text(study.population)||!text(study.claim)||
     !Array.isArray(study.limitations)||!study.limitations.every(text)||!Array.isArray(study.sources)||!study.sources.every(source=>text(source?.id)&&text(source?.path)&&(source.bytes===undefined||pin(source)))||!Array.isArray(study.metrics))throw Error('The research catalog record is incomplete.');
  ids.add(study.id);
  for(const metric of study.metrics){
   if(!text(metric.id)||!text(metric.label)||typeof metric.value!=='number'||!Number.isFinite(metric.value)||!units.includes(metric.unit)||
      !text(metric.arm)||!text(metric.split)||!text(metric.population)||!text(metric.locator)||!text(metric.source_id)||(study.sources.length&&!study.sources.some(source=>source.id===metric.source_id)))throw Error('A source-bound research metric is unavailable.');
  }
 }
 return value;
}
function metricGroups(study){
 const groups=new Map();
 for(const metric of study.metrics){const key=JSON.stringify([metric.unit,metric.split,metric.population]);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(metric);}
 return [...groups.values()].map(metrics=>renderValueBars({title:metrics[0].unit==='ms'||metrics[0].unit==='seconds'?'Historical measured runtime':'Retained outcomes · '+metrics[0].split,
  unit:metrics[0].unit,tableOpen:true,scope:metrics[0].population+' · '+metrics[0].split,rows:metrics.map(metric=>({id:metric.id,label:metric.label+' · '+metric.arm,value:metric.value}))})).join('');
}
export function renderResearchCatalog(state={}){
 const heading='<div class="catalog-heading"><div><p class="eyebrow">THE RESEARCH JOURNEY</p><h1>Every step matters.</h1><p>Positive results, negative findings, and the controls that connect them. Separate populations. No universal ranking.</p></div><button type="button" data-page="completed-studies">Open the three current studies ↗</button></div>';
 if(state.loading)return '<section class="research-catalog">'+heading+'<p role="status" aria-live="polite">Reading retained research metadata… No model runs.</p></section>';
 if(state.error)return '<section class="research-catalog">'+heading+'<section class="panel" role="alert"><h2>Research catalog unavailable</h2><p>'+e(state.error)+'</p><button data-catalog-reload type="button">Retry saved metadata</button></section></section>';
 let envelope;try{envelope=requireCatalog(state.envelope);}catch(error){return '<section class="research-catalog">'+heading+'<p role="alert">'+e(error.message)+'</p></section>';}
 const task=Object.hasOwn(taskName,state.task)?state.task:'all',studies=envelope.studies.filter(study=>task==='all'||study.task===task);
 const selected=studies.find(study=>study.id===state.selectedId)||studies[0];
 const nav='<div class="catalog-toolbar"><label>Research track<select data-catalog-task>'+Object.entries(taskName).map(([id,label])=>'<option value="'+id+'"'+(id===task?' selected':'')+'>'+label+'</option>').join('')+'</select></label><p>'+studies.length+' retained stages in this view</p><div class="completed-exports"><a class="completed-download" href="/api/research-catalog/export?format=json" download>Full catalog JSON</a><a class="completed-download" href="/api/research-catalog/export?format=csv" download>Full catalog CSV</a></div></div><p class="hint">Downloads include all studies and stages, independent of display filters.</p>';
 const journey='<ol class="research-journey" aria-label="Ordered completed research stages">'+studies.map((study,i)=>'<li><button type="button" data-catalog-select="'+e(study.id)+'" aria-pressed="'+(selected?.id===study.id)+'" aria-controls="catalog-detail"><span class="journey-number">'+String(i+1).padStart(2,'0')+'</span><span><small>'+e(study.date+' · '+taskName[study.task])+'</small><strong>'+e(study.title)+'</strong><span class="journey-status">'+e(study.status.replaceAll('_',' '))+'</span></span><span aria-hidden="true">↗</span></button></li>').join('')+'</ol>';
 const detail=selected?'<article class="panel catalog-detail" id="catalog-detail" aria-live="polite"><p class="eyebrow">'+e(selected.stage+' / '+selected.task)+'</p><h2>'+e(selected.title)+'</h2><p class="catalog-population">'+e(selected.population)+'</p><p class="catalog-claim">'+e(selected.claim)+'</p>'+metricGroups(selected)+
  (selected.metrics.length?'':'<p>No scalar outcome is declared for this stage. Its finding is retained as text, not an invented zero.</p>')+
  '<ul class="completed-limitations">'+selected.limitations.map(value=>'<li>'+e(value)+'</li>').join('')+'</ul>'+
  (['tomato_case','flowers_fixed','flowers_adaptive'].includes(selected.linked_study_id)?'<button data-catalog-current="'+selected.linked_study_id+'" type="button">Open complete current study →</button>':'')+
  '<details><summary>Sources, metric locators &amp; exact record</summary>'+exact({sources:selected.sources,metrics:selected.metrics,claim:selected.claim,limitations:selected.limitations})+'</details></article>':'<section class="panel"><h2>No retained stages in this view</h2></section>';
 return '<section class="research-catalog">'+heading+nav+'<div class="catalog-layout">'+journey+detail+'</div><details><summary>Catalog provenance &amp; scope</summary><p>'+e(envelope.scope)+'</p>'+exact(envelope.source)+'</details></section>';
}

export function renderMethodsAndEvidence(){
 return '<section class="methods-evidence"><header class="botanical-hero photographic-hero"><div><p class="eyebrow">METHODS &amp; EVIDENCE</p><h1>Transparent by design</h1><p>What the models see, how the studies differ,<br>and where the evidence stops.</p><div class="hero-actions"><button class="hero-primary" type="button" data-page="recognize">Try the live demo →</button><button class="hero-secondary" type="button" data-page="completed-studies">Inspect the studies</button></div></div></header>'+
  '<div class="method-cards"><article class="panel"><span class="method-number">01</span><h2>One explicit task</h2><p>Tomato is the live default. Flowers uses the fixed Study 1 B17 Compact checkpoint. No automatic task routing, ensemble or cloud fallback.</p><button type="button" data-page="recognize">Try the live demo →</button></article>'+
  '<article class="panel"><span class="method-number">02</span><h2>Captured inputs, not explanations</h2><p>The Flowers model uses one overview and nine detail inputs. Final probabilities are 0.5 overview + 0.5 pooled detail. Crop boundaries and mixture weights do not explain biological causes.</p></article>'+
  '<article class="panel"><span class="method-number">03</span><h2>Separate evidence, shared care</h2><p>Live predictions are uncalibrated closed-set outputs. Saved Tomato development, Flowers official test, and adaptive exposed validation are not interchangeable populations.</p><button type="button" data-page="research-catalog">Follow the research journey →</button></article></div>'+
  '<section class="panel evidence-boundaries"><p class="eyebrow">READINESS &amp; CLAIM BOUNDARIES</p><h2>Visible limits are part of the result.</h2><p>No verified diagnosis, healthy/unknown-image screening, field performance or causal attention claim. A visual redesign changes none of these limits.</p><details><summary>Retained demo verification exceptions · D11 / D21 / D24</summary><dl><dt>D11 · numerical compatibility</dt><dd>The strict CPU raw-logit comparison did not fully pass. No tolerance, weights or historical reference was changed.</dd><dt>D21 · physical readability</dt><dd>Physical projector and true 200% human-readability acceptance remain unverified.</dd><dt>D24 · human rehearsal</dt><dd>Genuine video and timed human rehearsal are not verified.</dd></dl><p>Source: outputs/final_demo/20261021/readiness.md. These details are provenance, not new scientific clearance.</p></details></section>'+
  '<div class="evidence-links"><button type="button" data-page="completed-studies">Current studies &amp; full exports ↗</button><button type="button" data-page="audit">Earlier evidence audit ↗</button><button type="button" data-page="research-catalog">All completed research ↗</button></div></section>';
}

export function createResearchCatalog({api,main,isActive,navigate=()=>{}}){
 const state={envelope:null,task:'all',selectedId:null,loading:false,error:'',page:'research-catalog'};let epoch=0;
 function render(){if(isActive())main.innerHTML=state.page==='methods'?renderMethodsAndEvidence():renderResearchCatalog(state);}
 async function enter(page='research-catalog'){
  const stamp=++epoch;state.page=page;if(page==='methods'){state.loading=false;render();return;}
  state.loading=true;state.error='';render();
  try{const value=requireCatalog(await api('/api/research-catalog'));if(stamp===epoch)state.envelope=value;}
  catch(error){if(stamp===epoch)state.error=error.message||'Research catalog unavailable.';}
  finally{if(stamp===epoch){state.loading=false;render();}}
 }
 function leave(){epoch++;state.loading=false;}
 function chooseTask(task){if(!Object.hasOwn(taskName,task))return;state.task=task;state.selectedId=null;render();main.querySelector('[data-catalog-task]')?.focus({preventScroll:true});}
 function chooseStudy(id){if(!state.envelope?.studies.some(study=>study.id===id&&(state.task==='all'||study.task===state.task)))return;state.selectedId=id;render();main.querySelector('[data-catalog-select][aria-pressed="true"]')?.focus({preventScroll:true});}
 main.addEventListener('change',event=>{if(isActive()&&event.target.dataset.catalogTask!==undefined)chooseTask(event.target.value);});
 main.addEventListener('click',event=>{
  if(!isActive())return;const button=event.target.closest('[data-catalog-select],[data-catalog-reload],[data-catalog-current]');if(!button)return;
  if(button.dataset.catalogSelect)chooseStudy(button.dataset.catalogSelect);
  else if(button.dataset.catalogReload!==undefined)void enter();
  else if(button.dataset.catalogCurrent)navigate(button.dataset.catalogCurrent);
 });
 return {state,enter,leave,render,chooseTask,chooseStudy};
}
