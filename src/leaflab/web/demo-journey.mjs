import {escape as e,label} from './view.mjs';
import {coverageTable} from './guidance-demo-stats.mjs';

const steps=['Choose a leaf','Model answer','Review decision','Visual evidence','Compare results'];
const names=['Early blight','Late blight','Leaf mold'];
const pageSize=12;
const img=sha=>'/api/guidance/images/'+encodeURIComponent(sha);
const number=(v,d=3)=>typeof v==='number'&&Number.isFinite(v)?v.toFixed(d):'Unavailable';
const btn=(text,action,id='',extra='')=>`<button type="button" data-demo="${action}" data-id="${e(id)}" ${extra}>${e(text)}</button>`;
const decision=value=>value==='review'?'Send for review':value==='retain'?'Keep model answer':'Decision unavailable';
const decisionNote=value=>value==='review'?'The saved student flags this answer for a person to check.':value==='retain'?'The saved student does not flag this answer. That is not a guarantee it is correct.':'No valid review decision was recorded for this leaf.';
const condition=value=>({confidence:'Classifier confidence',labels_only:'Labels-only student',qwen:'Qwen-guided',gemma:'Gemma-guided',pixtral:'Pixtral-guided',qwen_shuffled:'Qwen · shuffled control',gemma_shuffled:'Gemma · shuffled control',pixtral_shuffled:'Pixtral · shuffled control'}[value]||label(value));
function rows(s){return(s.report?.items||[]).filter(r=>(!s.source||r.source===s.source)&&
 (s.filter==='errors'?!r.correct:s.filter==='review'?r.primary.decision==='review':s.filter==='missed'?!r.correct&&r.primary.decision==='retain':true));}
function selected(s){return s.report?.items?.find(r=>r.sample_id===s.selectedId);}
function image(r,cls=''){return `<img class="${cls}" src="${img(r.image_sha256)}" alt="Saved leaf from ${e(r.source||'the reference set')}" loading="lazy">`;}
function gallery(s){
 const all=rows(s),offset=Math.min(Math.max(0,s.offset||0),Math.max(0,Math.ceil(all.length/pageSize)-1)*pageSize),page=all.slice(offset,offset+pageSize);
 return `<div class="demo-section-heading"><div><h2>Choose a leaf</h2><p>Start with a saved example. Every step will follow this same photo.</p></div><span class="chip">${s.report.items.length} saved cases</span></div>
 <form id="demo-filter" class="demo-filters"><label class="field">Show<select name="kind">${[['all','All leaves'],['errors','Classifier errors'],['review','Student requests review'],['missed','Errors still accepted']].map(([v,t])=>`<option value="${v}" ${v===(s.filter||'all')?'selected':''}>${t}</option>`).join('')}</select></label>
 <label class="field">Dataset source<select name="source"><option value="">All sources</option>${[...new Set(s.report.items.map(r=>r.source))].sort().map(source=>`<option value="${e(source)}" ${source===s.source?'selected':''}>${e(source)}</option>`).join('')}</select></label><button>Apply filters</button>${s.filter!=='all'&&s.filter||s.source?btn('Clear filters','clear'):''}</form>
 <p class="hint">Filters help you browse; they do not select an evaluation set. Dataset labels are recorded annotations, not a new diagnosis.</p>
 ${page.length?`<div class="demo-gallery">${page.map(r=>`<button class="demo-leaf" type="button" data-demo="choose" data-id="${e(r.sample_id)}" aria-label="Review saved leaf ${e(r.sample_id)}" ${r.sample_id===s.selectedId?'aria-current="true"':''}>${image(r)}<span><strong>${e(names[r.predicted_label]||'Unknown answer')}</strong><small>${e(r.source)} · ${r.role==='calibration'?'Calibration':'Tune'}</small><span class="demo-case-tag">${r.correct?'Matches dataset label':'Differs from dataset label'}</span><span class="demo-leaf-action">Review this leaf →</span></span></button>`).join('')}</div>
 <div class="demo-pagination">${btn('Previous leaves','previous','',offset===0?'disabled':'')}<span>${offset+1}–${offset+page.length} of ${all.length}</span>${btn('More leaves','next','',offset+pageSize>=all.length?'disabled':'')}</div>`:
 `<div class="demo-empty"><h3>No matching leaves</h3><p>Try a different source or clear the filters.</p>${btn('Clear filters','clear')}</div>`}`;
}
function original(r){return `<div class="demo-pair"><figure class="demo-photo">${image(r)}<figcaption>Original saved photo · ${e(r.source)}</figcaption></figure><section class="demo-answer"><p class="eyebrow">UNCHANGED CLASSIFIER</p><h2>Model answer</h2><p class="demo-verdict">${e(names[r.predicted_label]||'Unavailable')}</p><p>The reliability student does not change this class prediction.</p><div class="demo-scores">${names.map((name,i)=>`<div><span>${name}</span><strong>${number(r.probabilities?.[i])}</strong><meter min="0" max="1" value="${Number.isFinite(r.probabilities?.[i])?r.probabilities[i]:0}" aria-label="${name} uncalibrated model score"></meter></div>`).join('')}</div><p class="hint">Model scores, not calibrated disease probabilities.</p><details><summary>Check against the recorded dataset label</summary><p><strong>${e(names[r.label]||'Unavailable')}</strong> · ${r.correct?'The classifier matches.':'The classifier differs.'}</p><p class="hint">This annotation is available for the saved example. A new uploaded photo does not have a verified label.</p></details></section></div>`;}
function review(r,report){return `<div class="demo-pair"><figure class="demo-photo">${image(r)}<figcaption>Same leaf · same classifier answer</figcaption></figure><section class="demo-answer"><p class="eyebrow">SEPARATE RELIABILITY STUDENT</p><h2>Review decision</h2><p class="demo-verdict">${decision(r.primary?.decision)}</p><p>${decisionNote(r.primary?.decision)}</p><dl class="demo-facts"><div><dt>Classifier answer</dt><dd>${e(names[r.predicted_label]||'Unavailable')}</dd></div><div><dt>Training guidance</dt><dd>${e(condition(report.primary_condition))}</dd></div><div><dt>Recorded error score</dt><dd>${number(r.primary?.error_score)}</dd></div></dl><p class="hint">An uncalibrated ranking score, not the probability the answer is wrong. These are saved development outputs; no VLM is running.</p><details><summary>How the student is trained</summary><p>Dataset labels supervise classifier errors. Teacher-provided regional and reference evidence guides training. The classifier remains frozen; teachers are not called while browsing this demo.</p></details></section></div>`;}
function evidence(r){return `<div class="demo-section-heading"><div><h2>Visual evidence</h2><p>Compare this leaf with the actual source-training references used by the student.</p></div></div><div class="demo-evidence"><figure class="demo-photo">${image(r)}<figcaption>Selected leaf</figcaption></figure><section><h3>Actual reference leaves</h3><div class="demo-references">${(r.references||[]).map(ref=>`<figure>${image(ref)}<figcaption>${e(names[ref.label]||'Unknown reference')}</figcaption></figure>`).join('')||'<p>No reference images were recorded for this example.</p>'}</div><p class="hint">Reference similarity is supporting context, not proof of disease or correctness.</p><details><summary>Regional attention — not lesion localisation</summary><p>The weights describe student attention over query quadrants, separately for each reference class. They are not disease masks or a causal explanation.</p><div class="table-wrap"><table><thead><tr><th>Reference</th><th>Top left</th><th>Top right</th><th>Bottom left</th><th>Bottom right</th></tr></thead><tbody>${names.map((name,c)=>`<tr><th>${name}</th>${[0,1,2,3].map(i=>`<td>${Number.isFinite(r.primary?.attention?.[c*4+i])?number(100*r.primary.attention[c*4+i],1)+'%':'Unavailable'}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details></section></div>`;}
function comparison(s,r){
 let table;try{table=coverageTable(s.report,s.coverage||90);}catch{return '<h2>Saved comparison unavailable</h2><p>Complete valid saved scores are required. No results have been invented.</p>';}
 const byName=Object.fromEntries(table.map(x=>[x.condition,x]));
 const paired=['qwen','gemma','pixtral'].filter(k=>byName[k]&&byName[k+'_shuffled']&&byName.labels_only);
 const noGain=paired.length&&paired.every(k=>byName[k].accepted===byName[k+'_shuffled'].accepted&&byName[k].accepted===byName.labels_only.accepted&&byName[k].errors>=byName[k+'_shuffled'].errors&&byName[k].errors>=byName.labels_only.errors);
 return `<div class="demo-section-heading"><div><h2>Compare results</h2><p>Does guidance help beyond a simpler student? Compare the complete saved Calibration set.</p></div></div><div class="demo-result-note"><strong>${noGain?'No advantage over matched controls at this workload.':'Compare the trade-off, not just one example.'}</strong><p>${noGain?'The guided variants shown here keep no fewer wrong answers than their labels-only and shuffled controls.':'These development comparisons are descriptive; they do not establish an independent performance gain.'}</p></div>
 <form id="demo-coverage" class="demo-filters"><label class="field">Requested answer coverage (%)<input name="coverage" type="number" min="1" max="100" step="1" value="${s.coverage||90}" required></label><button>Compare saved scores</button></form><p class="hint">All saved Calibration cases · not an independent test. Gallery filters do not affect this table. Equal scores are kept together, so actual coverage may be higher. This explorer does not change the stored decisions shown in earlier steps.</p>
 ${table.length?`<div class="table-wrap"><table class="demo-results"><caption>Review workload and errors at the same requested coverage</caption><thead><tr><th>Condition</th><th>Coverage</th><th>Answers kept</th><th>Wrong answers kept</th><th>Sent for review</th></tr></thead><tbody>${table.map(x=>`<tr><th>${e(condition(x.condition))}</th><td>${number(x.coverage*100,1)}%</td><td>${x.accepted} / ${x.total}</td><td>${x.errors}</td><td>${x.review}</td></tr>`).join('')}</tbody></table></div>`:'<p>No Calibration rows are available.</p>'}
 <details><summary>Compare all students on the selected leaf</summary><p>Individual saved scores are not the pooled comparison above.</p><div class="table-wrap"><table><thead><tr><th>Student</th><th>Error score</th><th>Stored decision</th></tr></thead><tbody>${Object.entries(r.conditions||{}).map(([k,v])=>`<tr><th>${e(condition(k))}</th><td>${number(v.error_score)}</td><td>${decision(v.decision)}</td></tr>`).join('')}</tbody></table></div></details>
 <div class="demo-export"><div><h3>Keep the complete evidence</h3><p>Export includes all Tune and Calibration cases, not just the current filter.</p></div><a class="demo-link primary" href="/api/guidance/report" download="leaflab-guided-results.json">Export all ${s.report.items.length} cases</a></div>`;
}
export function demoJourneyView(s){
 const r=selected(s),step=r?Math.max(1,Math.min(5,s.step||1)):1;
 const header=`<header class="demo-heading"><div><p class="eyebrow">LEAFLAB · GUIDED DEMO</p><h1>Can we trust this answer?</h1><p>Follow one leaf from prediction to review, then check the results.</p></div><span class="demo-saved">${s.report?.kind==='generated'?'Generated example':'Saved development run'} · no inference</span></header>`;
 let body;
 if(s.loading)body='<section class="panel demo-empty" role="status"><h2>Loading saved demo…</h2><p>Reading preserved results. No model is running.</p></section>';
 else if(s.error)body=`<section class="panel demo-empty" role="alert"><h2>Could not load the demo</h2><p>${e(s.error)}</p>${btn('Try again','retry','','class="primary"')}</section>`;
 else if(!s.report)body=`<section class="panel demo-empty"><h2>No saved student run is available</h2><p>The app needs an admitted development report. Your existing photo checks and saved work are still available.</p>${btn('Try again','retry')}${btn('Check a leaf instead','live')}</section>`;
 else body=`<nav class="demo-steps" aria-label="Demo steps">${steps.map((text,i)=>`<button type="button" data-demo="step" data-id="${i+1}" ${i+1===step?'aria-current="step"':''} ${!r&&i>0?'disabled':''}><span>${i+1}</span>${text}</button>`).join('')}</nav>
 ${step>1?`<div class="demo-context">${image(r)}<div><strong>${e(r.source)} · saved leaf</strong><small>${r.role==='calibration'?'Calibration':'Tune'} · ${e(r.sample_id)}</small></div>${btn('Change leaf','step','1')}</div>`:''}
 <section class="panel demo-stage">${step===1?gallery(s):step===2?original(r):step===3?review(r,s.report):step===4?evidence(r):comparison(s,r)}
 ${step>1?`<div class="demo-step-actions">${btn('← '+steps[step-2],'step',step-1)}<span>Step ${step} of 5</span>${step<5?btn(steps[step]+' →','step',step+1,'class="primary"'):btn('Review another leaf','step','1','class="primary"')}</div>`:''}</section>
 <div class="demo-boundary"><p><strong>Saved demo, not a diagnosis.</strong> Original classifiers are unchanged. Guided decisions for new uploads are not integrated yet.</p>${btn('Try your own photo →','live')}</div>`;
 return `<section class="demo-journey">${header}<div class="demo-boundary"><p><strong>What did adaptation teach the model?</strong> Inspect disease, background and answer-order controls in the new evidence audit.</p><button data-page="audit">Open evidence audit →</button></div>${body}</section>`;
}

export function createDemoJourney({api,main,notice=()=>{},isActive=()=>true,navigate=()=>{}}){
 const state={report:null,loading:false,loaded:false,error:'',step:1,selectedId:null,filter:'all',source:'',offset:0,coverage:90};let epoch=0;
 function render(){if(isActive())main.innerHTML=demoJourneyView(state);}
 function focus(){main.querySelector('h2')?.setAttribute('tabindex','-1');main.querySelector('h2')?.focus({preventScroll:true});main.scrollIntoView?.({block:'start'});}
 async function load(){const stamp=++epoch;state.loading=true;state.error='';render();
  try{const value=await api('/api/guidance/report');if(stamp!==epoch)return;
   state.report=value.status==='available'?value.report:null;state.loaded=true;
   if(!selected(state)){state.selectedId=null;state.step=1;}
  }catch(error){if(stamp===epoch){state.error=error.message;state.report=null;state.loaded=false;}}
  finally{if(stamp===epoch){state.loading=false;render();}}
 }
 async function enter(){if(state.loaded){render();return;}return load();}
 function choose(id){if(!state.report?.items?.some(r=>r.sample_id===id))return;state.selectedId=id;state.step=2;render();focus();}
 function go(value){const next=Number(value);if(!Number.isInteger(next)||next<1||next>5||next>1&&!selected(state))return;state.step=next;render();focus();}
 main.addEventListener('click',event=>{if(!isActive())return;const button=event.target.closest('[data-demo]');if(!button||button.disabled)return;
  const action=button.dataset.demo;
  if(action==='choose')choose(button.dataset.id);
  if(action==='step')go(button.dataset.id);
  if(action==='retry')load();
  if(action==='live')Promise.resolve(navigate('testbench')).catch(err=>notice(err.message,true));
  if(action==='clear'){state.filter='all';state.source='';state.offset=0;render();focus();}
  if(action==='previous'||action==='next'){state.offset=Math.max(0,Math.min(Math.max(0,Math.ceil(rows(state).length/pageSize)-1)*pageSize,state.offset+(action==='next'?pageSize:-pageSize)));render();focus();}
 });
 main.addEventListener('submit',event=>{if(!isActive()||!['demo-filter','demo-coverage'].includes(event.target.id))return;event.preventDefault();const data=new FormData(event.target);
  if(event.target.id==='demo-filter'){state.filter=['all','errors','review','missed'].includes(data.get('kind'))?data.get('kind'):'all';state.source=String(data.get('source')||'');state.offset=0;}
  else{const value=Number(data.get('coverage'));if(!Number.isInteger(value)||value<1||value>100){notice('Choose coverage from 1 to 100%.',true);return;}state.coverage=value;}
  render();focus();
 });
 return {state,render,enter,choose,go,leave(){epoch++;state.loading=false;}};
}
