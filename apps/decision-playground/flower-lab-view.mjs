import {escape as esc,key,measurementControlFor} from './workshop-model.mjs';
import {commonLens,labels,branchBalance,experimentSteps,exactRow,captureComparison} from './flower-lab-model.mjs';
const pct=v=>(v*100).toFixed(2)+'%';
export const inputName=row=>labels[row?.request?.kind]||row?.request?.kind||'Recorded input';
const armName=a=>a==='A'?'Ordinary teaching':'View-matched teaching';
export function resultMarkup(row,source,names,baseline){
 if(!row||row.status!=='completed'){
  const status={failed:'This recorded attempt failed.',queued:'This input is queued.',running:'This input is still processing.',admission_uncertain:'This request needs recovery.',custody_failed:'This receipt needs attention.'}[row?.status]||'No completed answer yet.';
  return `<div class="empty-answer"><h3>${row?status:'Your image is ready.'}</h3><p>${row?'No answer is substituted and no automatic retry is made. The recorded attempt remains in the Response Reel.':'Choose a tool or run the whole photo. Both students will see the same input.'}</p>${row?.error?`<p class="record-error">${esc(row.error)}</p>`:''}</div>`;
 }
 const whole=['original','control'].includes(row.request.kind);
 return ['A','B'].map(a=>{const p=row.result.models[a].prediction,base=baseline?.result.models[a].prediction;
  const note=whole?(source.reference?`${p.class_id===source.reference.class_id?'Matches':'Differs from'} whole-photo reference`:'Reference label unknown'):
   base?(p.class_id===base.class_id?'Top label held':`Changed from ${names[base.class_id]}`):row.request.kind==='tiles'?'No matching intact-grid control':'No matching whole-image control';
  return `<article class="answer-card ${a.toLowerCase()}"><div class="arm-heading">${armName(a)} · ${a}17</div><h3>${esc(names[p.class_id])}</h3><div class="answer-score" aria-label="Top-class score ${(p.probabilities[p.class_id]*100).toFixed(2)} percent, not confidence">${(p.probabilities[p.class_id]*100).toFixed(2)}<span>%</span><small>Top-class score</small></div><span class="outcome-label">${esc(note)}</span></article>`;
 }).join('');
}
export function completedMarkup(row,source,isDraft){
 if(!row)return '<p>No completed response for this photograph yet.</p>';
 const request=row.request,dimensions=row.dimensions?.join(' × ')||'Unavailable',ref=source.reference?.display_name;
 return `<img src="/workshop/inputs/${esc(row.id)}" alt="Exact recorded ${esc(inputName(row))}" onerror=""><div><strong>${esc(inputName(row))}</strong><small>${esc(dimensions)} px · request ${esc(row.id.slice(0,8))}</small><small>${ref?`Whole-photo reference: ${esc(ref)}. Not crop truth.`:'Reference label unknown.'}</small>${isDraft?'<small class="draft-warning">Answers belong to this saved input, not your new draft.</small>':''}</div>`;
}
export function lensMarkup(row,baseline,names,classId){
 if(row?.status!=='completed')return '';
 const controlLabel=row.request.kind==='tiles'?'Intact tile control':'Whole image';
 const edited=!['original','control'].includes(row.request.kind);let comparison=null,reason='';
 if(edited){try{comparison=commonLens(row,baseline,classId);}catch(error){reason=error.message;}}
 const scores=['A','B'].map(a=>({a,after:row.result.models[a].prediction.probabilities[classId],before:comparison?.[a].before,delta:comparison?.[a].delta}));
 const tracks=scores.map(({a,after,before})=>{
  const numbers=before===undefined?pct(after):`<span class="track-before"><span class="track-reading-label">${controlLabel}: </span>${pct(before)}</span> <span class="track-arrow" aria-hidden="true">→</span> <strong class="track-after"><span class="track-reading-label">Edited input: </span>${pct(after)}</strong>`;
  return `<div class="score-track ${a.toLowerCase()}"><b>${a}${comparison?'17':''}</b><div class="track-rail" aria-hidden="true" style="--score:${after*100}%;--before:${(before??0)*100}%"><div class="track-bar"></div>${before!==undefined?`<i class="track-baseline" title="${controlLabel} score"></i>`:''}<i class="track-dot"></i></div><span class="track-number">${numbers}</span></div>`;
 }).join('');
 return `<div class="lens-title"><label for="tracked-class">Follow one class</label><select id="tracked-class" aria-label="Class score to compare">${names.map((name,i)=>`<option value="${i}"${i===classId?' selected':''}>${esc(name)}</option>`).join('')}</select></div><div class="lens-tracks${comparison?' lens-tracks-comparison':''}">${tracks}<div class="lens-scale"><span>0</span><span>100%</span></div></div>${comparison?`<div class="lens-deltas">${scores.map(s=>`<span>${s.a}17 <b>${s.delta>=0?'+':''}${s.delta.toFixed(2)} pp</b></span>`).join('')}</div><p class="lens-legend">│ ${controlLabel} → ● Edited input · same named class</p>`:`<p class="lens-legend">${edited?esc(reason):'Same input, same class scale. Edit the photo to compare before and after.'}</p>`}`;
}
export function reelMarkup(rows,selected){return rows.length?rows.map((row,index)=>`<button class="reel-item" data-record="${esc(row.id)}" aria-pressed="${row.id===selected}" aria-label="${esc(inputName(row))}, ${row.status}, record ${index+1}">${row.status==='completed'?`<img loading="lazy" src="/workshop/inputs/${esc(row.id)}" alt="">`:'<span class="failed-thumb">!</span>'}<span>${esc(inputName(row))}<small>${String(index+1).padStart(2,'0')} · ${row.status==='completed'?'Saved response':esc(row.status)}</small></span></button>`).join(''):'<p>No recorded inputs for this photo yet. Your first completed experiment will appear here.</p>';
}
export function historyMarkup(rows){return `<p>All ${rows.length} records for this source; no favorable-outcome filter.</p><table><thead><tr><th>Input</th><th>Geometry / edit</th><th>State</th><th>Request</th><th></th></tr></thead><tbody>${rows.map(r=>`<tr><td>${esc(inputName(r))}</td><td>${r.request.bounds?esc(r.request.bounds.join(', ')):r.request.mask?'Manual mask':r.request.order?'Recorded tile order':'Whole frame'}</td><td>${esc(r.status)}</td><td>${esc(r.id.slice(0,8))}</td><td><button data-record="${esc(r.id)}">Open</button></td></tr>`).join('')}</tbody></table>`;}

export function batchMarkup(source,draft,rows,receipts,names,selected){
 const title={duel:'Keep / Remove outcomes',scan:'Region Scanner outcomes',zoom:'Zoom Ladder outcomes',tiles:'Tile Lab outcomes',stress:'Crop sweep outcomes'}[draft.mode]||'Experiment outcomes';
 const steps=experimentSteps(source,draft).map(step=>({step,row:step.request?exactRow(rows,step.request,source):null}));
 const measured=steps.filter(({row})=>row?.status==='completed').length;
 const cards=steps.map(({step,row})=>{
  const completed=row?.status==='completed',full=completed?receipts.get(row.id):null;
  const thumb=completed?`<img loading="lazy" src="/workshop/inputs/${esc(row.id)}" alt="">`:'<span class="step-placeholder" aria-hidden="true">—</span>';
  const status=step.skipped?'Unavailable at this source size':completed?'Recorded · select to inspect':row?row.status:'Not measured · no answer yet';
  const answers=full?.status==='completed'&&full.id===row.id&&exactRow([full],step.request,source)?['A','B'].map(arm=>{
   const p=full.result.models[arm].prediction;
   return `<span class="step-answer ${arm.toLowerCase()}"><span>${arm}17 · ${esc(names[p.class_id])}</span><strong>${pct(p.probabilities[p.class_id])}</strong></span>`;
  }).join(''):`<small class="step-status">${esc(status)}</small>`;
  return `<button type="button" class="batch-step" ${completed?`data-batch-record="${esc(row.id)}"`:'disabled'} aria-pressed="${completed&&row.id===selected}"><span class="step-heading">${thumb}<b>${esc(step.label)}</b></span><span class="step-mark" aria-hidden="true">✓</span>${answers}</button>`;
 });
 return `<div class="batch-heading"><h2>${title} <small>${measured} of ${steps.length} measured</small></h2><button type="button" id="batch-back">Edit this experiment</button></div><div class="batch-grid" role="group" aria-label="All experiment positions" tabindex="0">${cards.join('')}</div><p class="batch-scope">Unmeasured positions are not predictions. Score changes do not establish accuracy gains or explain causes.</p>`;
}

const captureName=i=>i?'Detail '+i:'Overview';
const captureURL=view=>`data:${esc(view.mime)};base64,${esc(view.data_base64)}`;
function submittedFigure(row,view,index,extra=''){
 const [w,h]=row.dimensions,b=view.bounds;
 const boundsStyle=`left:${b[0]/w*100}%;top:${b[1]/h*100}%;width:${(b[2]-b[0])/w*100}%;height:${(b[3]-b[1])/h*100}%`;
 return `<figure class="submitted-figure">
   <p class="eyebrow">EXACT SUBMITTED INPUT</p>
   <div class="input-geometry" style="--ratio:${w/h}"><img src="/workshop/inputs/${esc(row.id)}" alt="Actual submitted input"><div class="view-bounds" style="${boundsStyle}"></div></div>
   <figcaption><strong>${captureName(index)} · bounds [${b.join(', ')}]</strong><br>${w} × ${h} px input · ${esc(inputName(row))}</figcaption>
   ${extra}
  </figure>`;
}

export function captureSelectionMarkup(row,pair,index){
 const {before,after,changed}=pair.views[index],name=captureName(index);
 const plate=(view,phase,label)=>`<figure class="capture-plate ${phase}" data-capture-phase="${phase}"><figcaption><span>${phase==='before'?'Before edit':'After edit'}</span><strong>${esc(label)}</strong></figcaption><img src="${captureURL(view)}" width="224" height="224" alt="${name} ${phase} the edit"></figure>`;
 return `<div class="capture-match-heading"><h3>${name} <span>· same region, 224 × 224 captures</span></h3><p class="capture-change" data-changed="${changed}">${changed?'Pixels changed':'Same pixels'}</p></div>
 <div class="capture-match-grid">${submittedFigure(row,after,index)}<div class="capture-pair" role="group" aria-label="${name} before and after the edit">${plate(before,'before','Whole photo')}<span class="capture-arrow" aria-hidden="true">→</span>${plate(after,'after',inputName(row))}</div></div>`;
}

export function inspectionMarkup(row,names,selectedView=0,control=null){
 if(row?.status!=='completed')return '<p>Select a completed input first.</p>';
 const a=row.result.models.A,pair=captureComparison(row,control);
 const captureButton=(capture,i)=>`<button class="${i?'detail-capture':'overview-capture'}" data-capture="${i}" aria-pressed="${i===selectedView}"><img src="${captureURL(capture)}" alt=""><span>${captureName(i)}</span></button>`;
 const paired=()=>`<div class="capture-matcher">
  <div class="capture-selector-heading"><h3>Choose a view to compare</h3><p><strong>${pair.changedCount} of ${pair.views.length}</strong> input views changed${pair.changedCount?' <span>· marked with a dot</span>':''}</p></div>
  <div class="capture-picker" role="group" aria-label="Overview and nine detail captures">${pair.views.map(({after,changed},i)=>`<button data-capture="${i}" aria-pressed="${i===selectedView}" aria-label="${captureName(i)} · ${changed?'pixels changed':'same pixels'}"><img src="${captureURL(after)}" alt="">${changed?'<i aria-hidden="true"></i>':''}<span>${captureName(i)}</span></button>`).join('')}</div>
  <div id="capture-selection">${captureSelectionMarkup(row,pair,selectedView)}</div>
  <p id="capture-announcement" class="capture-announcement" role="status"></p>
  <p class="capture-scope">Both students saw the same captures for each input. <strong>No per-view prediction or model run.</strong></p>
 </div>`;
 const solo=()=>`<div class="capture-composition">
  ${submittedFigure(row,a.views[selectedView],selectedView,captureButton(a.views[0],0))}
  <section class="detail-sheet" aria-label="Captured detail contact sheet">
   <p class="eyebrow">WHAT BOTH STUDENTS SAW</p><h3>Nine detail crops</h3>
   <p>Select a crop to see its exact location.</p>
   <div class="capture-strip" role="group" aria-label="Nine actual detail captures">${a.views.slice(1).map((capture,i)=>captureButton(capture,i+1)).join('')}</div>
   <p class="inspect-caption">Actual 224 × 224 captures. Selection only highlights geometry; it does not rerun a model or explain causation.</p>
  </section>
 </div>`;
 return `${pair?paired():solo()}
 <div class="branch-info">
  <div class="pooling-note"><span class="pooling-symbol" aria-hidden="true">Σ</span><div><h3>Nine details, one pooled branch</h3><p>The model weights and sums the detail logits before Softmax. The overview and pooled-detail probabilities then combine 50/50. These are not nine separate predictions.</p></div></div>
  <div class="branch-comparison">${['A','B'].map(arm=>{const model=row.result.models[arm];return `<div class="branch-row ${arm.toLowerCase()}"><b>${arm}17 · ${armName(arm)}</b><span>${['overview','detail'].map(k=>{const p=model.branches[k+'_probabilities'],id=p.indexOf(Math.max(...p));return `${k==='overview'?'Overview':'Pooled details'}: ${esc(names[id])} ${pct(p[id])}`;}).join('<br>')}</span><strong>50/50 final: ${esc(names[model.prediction.class_id])}</strong></div>`;}).join('')}</div>
 </div>
 <details class="receipt-details"><summary>Exact input and model receipt</summary><dl><dt>Request</dt><dd>${esc(row.id)}</dd><dt>Source SHA256</dt><dd>${esc(row.source_sha256)}</dd><dt>Submitted SHA256</dt><dd>${esc(row.input_sha256)}</dd><dt>A checkpoint</dt><dd>${esc(row.result.models.A.model.checkpoint_sha256)}</dd><dt>B checkpoint</dt><dd>${esc(row.result.models.B.model.checkpoint_sha256)}</dd><dt>Execution</dt><dd>2 student forwards · 0 teacher forwards · local CPU. Opening this receipt runs neither model.</dd></dl></details>`;
}

export function balanceMarkup(row,names,overviewPercent=50){
 let mixed;try{mixed=branchBalance(row,overviewPercent);}catch(error){return `<p class="calculator-unavailable">${esc(error.message)}</p>`;}
 return `<div class="balance-heading"><div><p class="eyebrow">STORED-SCORE CALCULATOR · NO MODEL RUN</p><h3>What if the overview had more say?</h3></div><button id="balance-reset">Reset to deployed 50/50</button></div><div class="balance-control"><label for="overview-weight">Overview <b id="overview-value">${overviewPercent}%</b></label><input id="overview-weight" type="range" min="0" max="100" step="1" value="${overviewPercent}" aria-label="Overview weight in stored-score calculation"><span>Pooled details <b id="detail-value">${100-overviewPercent}%</b></span></div><div id="balance-answers">${balanceAnswersMarkup(mixed,row,names)}</div><p class="calculator-scope">Only the arithmetic changes. Main model results stay fixed. A label change here is not a measured accuracy gain, new inference or training.</p>`;
}

export function balanceAnswersMarkup(mixed,row,names){
 return `<p class="balance-state">${mixed.recorded?'50/50 · recorded deployment balance':'What-if calculation · not the deployed model'}</p><div class="balance-cards">${['A','B'].map(arm=>{const result=mixed[arm],label=result.winner===null?'Tied top classes':names[result.winner],original=row.result.models[arm].prediction;return `<article class="balance-card ${arm.toLowerCase()}"><span class="model-key ${arm.toLowerCase()}">${arm}</span><div><h4>${esc(label)}</h4><p>Recorded: ${esc(names[original.class_id])} · ${pct(original.probabilities[original.class_id])}</p></div><strong>${pct(result.score)}</strong></article>`;}).join('')}</div>`;
}

function studyContrastsMarkup(study,full,means,seedRows){
 try{
  const population=full?.population,source=full?.source;
  if(!source||source.path!==study.source.path||source.sha256!==study.source.sha256||!/^[a-f0-9]{64}$/.test(source.sha256)
   ||population?.photos!==6149||population.classes!==102||population.pairedDecisions!==population.photos*study.seeds.length
   ||JSON.stringify(population.seeds)!==JSON.stringify(study.seeds))throw new Error('The full-study population or source binding is missing.');
  for(const arm of ['A','B','C','D']){
   const mean=full.arms?.[arm]?.macroRecall?.mean;
   if(!Number.isFinite(mean)||mean<0||mean>1||arm in means&&Math.abs(mean-means[arm]/100)>1e-10)throw new Error('The arm means do not match the complete-test projection.');
  }
  const contrasts=['B-A','C-A','C-B','C-D'].map(name=>{
   const row=full.contrasts?.[name],interval=row?.macroRecallInterval,totals=row?.seed_photo_totals,[candidate,baseline]=name.split('-');
   const difference=full.arms[candidate].macroRecall.mean-full.arms[baseline].macroRecall.mean;
   if(!Number.isFinite(row?.mean_macro_difference)||Math.abs(row.mean_macro_difference-difference)>1e-10
    ||interval?.method!=='basic'||interval.confidence!==.9875||!Number.isFinite(interval.point)||Math.abs(interval.point-difference)>1e-10
    ||!Array.isArray(interval.bounds)||interval.bounds.length!==2||!Array.from(interval.bounds).every(v=>Number.isFinite(v)&&v>=-1&&v<=1)||interval.bounds[0]>interval.bounds[1]
    ||!['corrections','regressions'].every(k=>Number.isSafeInteger(totals?.[k])&&totals[k]>=0&&totals[k]<=population.pairedDecisions)
    ||totals.net_correct!==totals.corrections-totals.regressions)throw new Error('One of the four contrasts is incomplete or incompatible.');
   if(name==='B-A'&&['corrections','regressions'].some(k=>totals[k]!==seedRows.reduce((sum,s)=>sum+s[k],0)))throw new Error('The A/B gains and harms differ from the complete-test counts.');
   return {name,difference,interval,totals};
  });
  const count=n=>n.toLocaleString('en-US'),pp=n=>(n*100).toFixed(4),relative=contrasts.find(c=>c.name==='C-D').interval.bounds;
  return `<details class="study-contrasts"><summary>Four teaching contrasts · gains and harms</summary><p>A: ordinary teaching. B: adds view-matched guidance. C: adds relative guidance to B. D: retains B and disrupts only the relative teacher pairings. Only A17 and B17 run in this image workspace.</p><div class="study-table-scroll"><table><thead><tr><th>Contrast</th><th>Mean macro recall change</th><th>98.75% individual interval</th><th>Corrections</th><th>Regressions</th></tr></thead><tbody>${contrasts.map(c=>`<tr data-contrast="${c.name}"><th scope="row">${c.name.replace('-',' − ')}</th><td>${c.difference>=0?'+':''}${pp(c.difference)} pp</td><td>[${pp(c.interval.bounds[0])}, ${pp(c.interval.bounds[1])}] pp</td><td>${count(c.totals.corrections)}</td><td>${count(c.totals.regressions)}</td></tr>`).join('')}</tbody></table></div><p>98.75% individual basic-bootstrap intervals, with four-contrast Bonferroni adjustment; conditional on these fixed fits and classes. The family target is 95%, not 98.75% family coverage.</p><p>${count(population.pairedDecisions)} seed–photo outcomes, not unique photographs. Gains and harms count correct/incorrect decisions; they do not directly equal the class-balanced macro-recall change.${relative[0]<=0&&relative[1]>=0?' The C − D interval includes zero: the intended relative-pairing explanation remains unresolved.':''}</p></details>`;
 }catch{
  return '<p class="study-limit">The A/B complete-test projection is available. Four-contrast evidence is unavailable or incompatible; no values are substituted.</p>';
 }
}

function studyOutcomesMarkup(seeds,photoCount){
 const rows=['Corrections','Regressions'].map(label=>({label,value:seeds.reduce((n,s)=>n+s[label.toLowerCase()],0)}));
 const max=Math.max(1,...rows.map(r=>r.value));
 const count=n=>n.toLocaleString('en-US');
 return `<section class="study-outcomes" aria-labelledby="outcomes-title">
  <div>
   <p class="eyebrow">B COMPARED WITH A · ALL FITTED SEEDS</p><h3 id="outcomes-title">What improved, and what got worse?</h3>
   <div class="outcome-chart">${rows.map(({label,value})=>`<div class="outcome-row ${label.toLowerCase()}"><span>${label}</span><div class="outcome-track" aria-hidden="true"><i style="--outcome-width:${Number((value/max*100).toFixed(4))}%"></i></div><strong>${count(value)}</strong></div>`).join('')}<div class="outcome-axis" aria-hidden="true"><span>0</span><span>${count(max)}</span></div></div>
   <p>Shared count scale. A correction goes from wrong to right; a regression goes from right to wrong.</p>
  </div>
  <p class="outcome-population"><strong>${count(photoCount*seeds.length)}</strong> seed–photo outcomes<br><small>The same ${count(photoCount)} official-test photographs repeat across ${seeds.length} fitted seeds.</small></p>
 </section>`;
}

export function studyMarkup(study,fullStudy=null){
 if(study?.schema!=='leaflab.study-lens.v1'||study.classes?.length!==102||study.seeds?.length!==3)throw new Error('The complete study records are unavailable.');
 const seeds=study.seeds.map(seed=>{
  const recalls=Object.fromEntries(['A','B'].map(a=>[a,study.classes.reduce((sum,c)=>sum+c.fits[seed][a].correct/c.support,0)/102*100]));
  return {seed,...recalls,corrections:study.classes.reduce((sum,c)=>sum+c.fits[seed].corrections,0),regressions:study.classes.reduce((sum,c)=>sum+c.fits[seed].regressions,0)};
 });
 const mean=a=>seeds.reduce((sum,s)=>sum+s[a],0)/3,A=mean('A'),B=mean('B');
 return `<div class="study-grid"><div class="study-stat a"><span>A · Ordinary teaching</span><strong>${A.toFixed(2)}%</strong><p>Mean macro recall</p></div><div class="study-stat b"><span>B · View-matched teaching</span><strong>${B.toFixed(2)}%</strong><p>Mean macro recall</p></div><div class="study-stat"><span>Same compact architecture</span><strong>+${(B-A).toFixed(2)}<small> pp</small></strong><p>Independently rounded difference</p></div></div>
 ${studyOutcomesMarkup(seeds,study.classes.reduce((n,c)=>n+c.support,0))}
 <div class="study-table-scroll"><table><thead><tr><th>Fitted seed</th><th>A macro recall</th><th>B macro recall</th><th>B − A</th><th>Corrections</th><th>Regressions</th></tr></thead><tbody>${seeds.map(s=>`<tr><td>${s.seed}</td><td>${s.A.toFixed(2)}%</td><td>${s.B.toFixed(2)}%</td><td>+${(s.B-s.A).toFixed(2)} pp</td><td>${s.corrections}</td><td>${s.regressions}</td></tr>`).join('')}</tbody></table></div>
 ${studyContrastsMarkup(study,fullStudy,{A,B},seeds)}
 <div class="study-scope"><p><b>6,149 official-test photographs · 102 classes · three fitted seeds.</b> These A/B complete-test measurements support the headline gain. A live edited photograph does not reproduce or re-estimate macro recall.</p><p>Counts are not unique photographs. Separate adaptive and feature-transfer follow-ups did not establish their intended benefit.</p><p>Source: ${esc(study.source.path)}<br><small>SHA256 ${esc(study.source.sha256)}</small></p></div>`;
}
