import {escape as e} from './view.mjs';
import {renderDemoCases,requireDemoCasesEnvelope} from './demo-cases.mjs';
import {renderValueBars,renderPairedBalance} from './botanical-viz.mjs';

const STUDIES=['tomato_case','flowers_fixed','flowers_adaptive'];
const POPULATIONS={canonical:'Canonical official test',exact_sensitivity:'Exact-overlap sensitivity',candidate_sensitivity:'Candidate-overlap sensitivity'};
const METRICS={macro_recall:'Macro recall',accuracy:'Accuracy'};
const CONDITIONS={random:'R',additive:'A',nested:'N',cubic:'C'};
const recorded=value=>e(value??'Not recorded');
const finite=value=>typeof value==='number'&&Number.isFinite(value);
const asPercent=value=>finite(value)?value*100:null;
const percent=value=>finite(value)?(value*100).toFixed(2)+'%':'Not recorded';
const points=value=>finite(value)?value.toFixed(4)+' pp':'Not recorded';
const ratioPoints=value=>finite(value)?points(value*100):'Not recorded';
const met=value=>value===true?'Met':value===false?'Not met':'Not recorded';
const exact=value=>'<pre>'+e(JSON.stringify(value,null,2)??'Not recorded')+'</pre>';
const details=(title,body)=>'<details><summary>'+e(title)+'</summary>'+body+'</details>';

function table(caption,headers,rows){
 return '<div class="completed-scroll" role="region" tabindex="0" aria-label="'+e(caption)+'"><table><caption>'+e(caption)+'</caption><thead><tr>'+
  headers.map(h=>'<th scope="col">'+e(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table></div>';
}
function row(title,values,attributes=''){
 return '<tr'+attributes+'><th scope="row">'+e(title)+'</th>'+values.map(value=>'<td>'+value+'</td>').join('')+'</tr>';
}
function facts(values){
 return '<dl class="completed-facts">'+values.map(([label,value])=>'<div><dt>'+e(label)+'</dt><dd>'+recorded(value)+'</dd></div>').join('')+'</dl>';
}
function studyNotes(study){
 return '<p class="completed-claim">'+recorded(study.claim_status)+'</p><ul class="completed-limitations">'+
  (study.limitations||[]).map(value=>'<li>'+e(value)+'</li>').join('')+'</ul>';
}
function qualified(study,arm){return study.id+':'+arm;}
function armName(study,arm){return qualified(study,arm)+' · '+(study.arms?.[arm]?.condition||arm);}
function selectedRuns(runs,seed){return seed==='all'?runs:runs.filter(run=>run.seed===null||String(run.seed)===String(seed));}
function seedOptions(study){return study.seeds||[...new Set((study.runs||[]).map(run=>run.seed).filter(seed=>seed!==null))];}

// This is a presentation shape check, not a substitute for server pin/semantic validation.
function requireEnvelope(value){
 if(value?.schema!=='leaflab_completed_studies_v1'||value.status!=='complete'||value.evidence_kind!=='retained'||
    value.live_inference!==false||value.pooled_leaderboard!==false||
    value.register?.schema!=='leaflab_completion_register_v1'||!Array.isArray(value.register.studies)||
    typeof value.source?.path!=='string'||!Number.isSafeInteger(value.source.bytes)||value.source.bytes<=0||
    typeof value.source.sha256!=='string'||!/^[a-f0-9]{64}$/.test(value.source.sha256))
  throw Error('The saved-study response is unavailable or does not match the completed-study contract.');
 const ids=value.register.studies.map(study=>study?.id);
 if(ids.some(id=>!STUDIES.includes(id))||new Set(ids).size!==ids.length||ids.length!==0&&ids.length!==STUDIES.length)
  throw Error('The saved-study register does not contain the three separate study identities.');
 return value;
}

export function completedExportUrl(study,format){
 if(![...STUDIES,'all'].includes(study)||!['json','csv'].includes(format))throw Error('Unknown completed-study export.');
 return '/api/completed-studies/export?format='+format+'&study='+study;
}
function exportsFor(study){
 return '<div class="completed-exports" aria-label="Download authenticated saved evidence">'+
  [study,'all'].flatMap(id=>['json','csv'].map(format=>'<a class="completed-download" data-completed-export="'+id+'-'+format+'" href="'+
   e(completedExportUrl(id,format))+'" download>'+e(id==='all'?'All studies · '+format.toUpperCase():'Selected study · '+format.toUpperCase())+'</a>')).join('')+
  '</div><p class="hint">Selected-study downloads contain all populations, not just this display’s seed/population filters. All-study exports keep separate sections; no browser-side metrics are reconstructed.</p>';
}
function selectField(key,label,choices,value){
 return '<label>'+e(label)+'<select data-completed-filter="'+key+'">'+choices.map(([id,title])=>'<option value="'+e(id)+'"'+
  (String(id)===String(value)?' selected':'')+'>'+e(title)+'</option>').join('')+'</select></label>';
}
function controls(study,state){
 return '<div class="completed-filters" role="group" aria-label="Displayed saved-study metrics">'+
  (study.id==='flowers_fixed'?selectField('population','Study 1 population',Object.entries(POPULATIONS),state.population):'')+
  selectField('seed','Per-seed rows',[['all','All retained seeds'],...seedOptions(study).map(seed=>[seed,'Seed '+seed])],state.seed)+
  selectField('metric','Displayed metric',Object.entries(METRICS),state.metric)+
  (study.id==='flowers_fixed'?selectField('contrast','Paired contrast',Object.keys(study.populations[state.population]?.contrasts||study.populations.canonical.contrasts).map(id=>[id,id.replace('-',' − ')]),state.contrast||'B-A'):'')+'</div>';
}

export function renderStudyVisuals(study,state={}){
 const metric=Object.hasOwn(METRICS,state.metric)?state.metric:'macro_recall',seed=state.seed||'all';
 if(study.id==='tomato_case'){
  const rows=selectedRuns(study.runs,seed).map(run=>({id:run.id,label:run.arm==='compact'?'Compact · retained':'Qwen · seed '+run.seed,value:asPercent(run.metrics[metric])}));
  const pair=study.paired_compact_vs_qwen43;
  return '<div class="study-visuals"><section class="dashboard-card">'+renderValueBars({title:'Tomato · '+METRICS[metric],unit:'%',scope:study.population.images+' exposed development photographs · unnormalized training budgets',rows})+'</section>'+
   '<section class="dashboard-card results-table-card"><h3>Model performance</h3><p class="chart-subtitle">Saved Tomato outcomes · same '+study.population.images+' development photographs</p>'+table('Tomato · retained pipeline comparison',['Pipeline','Seed','Correct / photos','Accuracy','Macro recall'],selectedRuns(study.runs,seed).map(run=>row(run.arm==='compact'?'Compact · retained':'Qwen continuation',[
    recorded(run.seed),recorded(run.metrics.correct)+' / '+recorded(run.metrics.images),percent(run.metrics.accuracy),percent(run.metrics.macro_recall)])))+'</section>'+
   (pair?'<section class="dashboard-card paired-dashboard">'+renderPairedBalance({title:'Compact versus Qwen seed 43',counts:{corrections:pair.compact_only_correct,regressions:pair.qwen43_only_correct},scope:'Same '+study.population.images+' exposed photographs · one fixed saved pair, not the seed display filter'})+'</section>':'')+'</div>';
 }
 if(study.id==='flowers_fixed'){
  const population=Object.hasOwn(POPULATIONS,state.population)?state.population:'canonical';
  const pop=study.populations[population];
  const scope=POPULATIONS[population]+' · '+pop.images+' photographs · '+(seed==='all'?'all-seed means; whiskers are seed range, not confidence intervals':'seed '+seed);
  const rows=Object.entries(pop.arms).map(([arm,value])=>{
   const chosen=seed==='all'?null:value.seeds.find(run=>String(run.seed)===String(seed));
   return {id:arm,label:arm+' · '+study.arms[arm].condition,value:asPercent(seed==='all'?value[metric].mean:chosen?.[metric]),
    ...(seed==='all'?{low:asPercent(value[metric].range[0]),high:asPercent(value[metric].range[1])}:{})};
  });
  const contrast=Object.hasOwn(pop.contrasts,state.contrast)?state.contrast:'B-A';
  return '<div class="study-visuals"><section class="dashboard-card">'+renderValueBars({title:'Study 1 · '+METRICS[metric],unit:'%',scope,rows})+'</section>'+
   '<section class="dashboard-card results-table-card"><h3>Method performance</h3><p class="chart-subtitle">'+e(scope)+'</p>'+table('Study 1 · displayed '+(seed==='all'?'means':'seed '+seed),['Condition','Accuracy','Macro recall','Aggregation'],Object.entries(pop.arms).map(([arm,value])=>{
    const selected=seed==='all'?null:value.seeds.find(run=>String(run.seed)===String(seed));return row(arm+' · '+study.arms[arm].condition,[percent(seed==='all'?value.accuracy.mean:selected?.accuracy),percent(seed==='all'?value.macro_recall.mean:selected?.macro_recall),seed==='all'?'Three-seed mean':'Seed '+recorded(seed)]);
   }))+'</section><section class="dashboard-card paired-dashboard">'+
   renderPairedBalance({title:contrast.replace('-',' − ')+' · paired change',counts:pop.contrasts[contrast].seed_photo_totals,
    scope:'All three seeds · '+pop.images+' photographs reused across seeds · seed-photo events, not independent photographs'})+'</section></div>'+
   renderValueBars({title:'Study 1 · paired '+METRICS[metric]+' differences',unit:'percentage_points',scope:'All-seed paired contrasts · '+pop.images+' photographs. Bounds use the retained '+(metric==='macro_recall'&&population==='canonical'?'98.75%':'95%')+' conditional intervals.',
    rows:Object.entries(pop.contrasts).map(([id,value])=>({id,label:id.replace('-',' − '),value:asPercent(value[metric==='accuracy'?'mean_accuracy_difference':'mean_macro_difference']),
     low:asPercent(value[metric==='accuracy'?'accuracy_interval':'macro_interval'].bounds[0]),high:asPercent(value[metric==='accuracy'?'accuracy_interval':'macro_interval'].bounds[1])}))});
 }
 return '<p class="outcome-notice"><strong>'+e(study.gates.all_hurdles_passed?'Original benefit hurdles met':'Overall benefit hurdles not met')+'</strong> · Original fixed and budget-matched decisions are retained below.</p><div class="study-visuals"><section class="dashboard-card">'+
  renderValueBars({title:'Study 2 · retained fixed endpoints',unit:'%',scope:study.population.images+' exposed validation photographs · per-seed '+METRICS[metric]+', not budget-matched outcomes',
   rows:selectedRuns(study.runs,seed).map(run=>({id:run.id,label:run.arm+' · seed '+run.seed,value:asPercent(run.metrics[metric])}))})+'</section><section class="dashboard-card results-table-card"><h3>Fixed-endpoint results</h3><p class="chart-subtitle">Per seed · exposed validation · not cost-matched</p>'+table('Study 2 · retained endpoint comparison',['Condition','Seed','Accuracy','Macro recall','NLL'],selectedRuns(study.runs,seed).map(run=>row(run.arm+' · '+run.condition,[recorded(run.seed),percent(run.metrics.accuracy),percent(run.metrics.macro_recall),recorded(run.metrics.nll)])))+'</section></div>';
}

export function renderSavedEvidencePreview(envelope){
 try{
  requireEnvelope(envelope);const tomato=envelope.register.studies.find(study=>study.id==='tomato_case'),fixed=envelope.register.studies.find(study=>study.id==='flowers_fixed');
  const compact=tomato.runs.find(run=>run.arm==='compact'),qwen=tomato.runs.find(run=>run.arm==='qwen_continuation'&&run.seed===43),pop=fixed.populations.canonical;
  return '<section class="home-evidence-preview" aria-labelledby="saved-preview-title"><div class="section-title"><div><p class="eyebrow">SAVED EVIDENCE · NOT YOUR LIVE RESULT</p><h2 id="saved-preview-title">Research at a glance</h2></div><button type="button" data-page="completed-studies">Explore all studies →</button></div><div class="home-evidence-grid">'+
   '<section class="dashboard-card">'+renderValueBars({title:'Tomato · retained pipelines',unit:'%',scope:tomato.population.images+' exposed development photos · fixed Compact / Qwen43 comparison',rows:[{id:'compact',label:'Compact · retained',value:asPercent(compact?.metrics.accuracy)},{id:'qwen43',label:'Qwen continuation · seed 43',value:asPercent(qwen?.metrics.accuracy)}]})+'</section>'+
   '<section class="dashboard-card">'+renderValueBars({title:'Flowers · official test',unit:'%',scope:pop.images+' photographs · three-seed mean macro recall · separate population',rows:Object.entries(pop.arms).map(([arm,value])=>({id:arm,label:arm+' · '+fixed.arms[arm].condition,value:asPercent(value.macro_recall.mean)}))})+'</section>'+
   '<section class="dashboard-card results-table-card"><h3>Tomato saved results</h3><p class="chart-subtitle">Exposed development · unnormalized pipelines</p>'+table('Tomato · source-bound saved comparison',['Pipeline','Correct / photos','Accuracy'],[compact,qwen].filter(Boolean).map(run=>row(run.arm==='compact'?'Compact':'Qwen · seed 43',[recorded(run.metrics.correct)+' / '+recorded(run.metrics.images),percent(run.metrics.accuracy)])))+
   '<div class="study-shortcuts"><button type="button" data-page="completed-studies">3 detailed studies ↗</button><button type="button" data-page="research-catalog">Full research journey ↗</button></div><p class="hint">These saved records never replace a live prediction. Sources, negative findings and the bridge remain in Studies.</p></section></div></section>';
 }catch{return '<section class="home-evidence-preview"><h2>Saved evidence preview unavailable</h2><p>No example metrics or live-result fallback were substituted. <button type="button" data-page="completed-studies">Open Studies</button></p></section>';}
}
function recipe(study){
 return facts([['Endpoint / selection rule',study.endpoint_rule],['Cost basis',study.cost_basis]])+
  details('Training recipe and retained checkpoint identities',exact({training_budget:study.training_budget,checkpoints:study.checkpoints}));
}

export function renderTomatoStudy(study,{seed='all'}={}){
 const population=study.population;
 const rows=selectedRuns(study.runs,seed).map(run=>row(run.id,[recorded(run.seed),recorded(run.metrics.correct)+' / '+recorded(run.metrics.images),
  percent(run.metrics.accuracy),percent(run.metrics.macro_recall)],' data-seed="'+e(run.seed??'unrecorded')+'"'));
 return '<p class="completed-exposure"><strong>'+recorded(population.images)+' unique photographs · '+recorded(population.classes)+' disease classes</strong> · Exposed development, not field accuracy or an untouched disease test.</p>'+
  '<p>'+recorded(study.metric_role)+'</p>'+facts(Object.entries(population.source_support).map(([source,count])=>[source,count+' photos']))+
  table('Tomato retained pipelines · per-seed accuracy and macro recall',['Pipeline / retained identity','Seed','Correct / photographs','Accuracy','Macro recall'],rows)+
  '<p class="hint">Compact’s unrecorded seed is not a new seed or a zero. Training budgets were not normalized in this retrospective comparison.</p>'+
  details('Endpoint, checkpoint and cost provenance',study.runs.map(run=>'<h3>'+recorded(run.id)+'</h3>'+facts([
   ['Seed',run.seed],['Training budget',run.training_budget],['Budget status',run.training_budget_status],['Endpoint / selection rule',run.endpoint_rule],['Cost basis',run.cost_basis]])+exact(run.checkpoint)).join(''))+
  details('Saved Compact versus Qwen seed 43 paired counts',exact(study.paired_compact_vs_qwen43))+studyNotes(study);
}

function interval(value){
 if(!value)return 'Not recorded';
 return ratioPoints(value.bounds?.[0])+' to '+ratioPoints(value.bounds?.[1])+'<small>'+percent(value.confidence)+' interval · '+
  recorded(value.method)+' · '+recorded(value.quantiles)+' quantiles'+(value.degenerate?' · degenerate':'')+'</small>';
}
export function renderFixedStudy(study,{population='canonical',seed='all',metric='macro_recall'}={}){
 const pop=study.populations[population]||study.populations.canonical;
 const key=Object.hasOwn(METRICS,metric)?metric:'macro_recall';
 const summaries=Object.entries(pop.arms).map(([arm,value])=>row(armName(study,arm),[percent(value[key].mean),
  value[key].range.map(percent).join(' – '),ratioPoints(value[key].sample_sd)]));
 const runs=Object.entries(pop.arms).flatMap(([arm,value])=>selectedRuns(value.seeds,seed).map(run=>row(armName(study,arm),[
  recorded(run.seed),recorded(run.correct)+' / '+recorded(run.images),percent(run.accuracy),percent(run.macro_recall)],' data-seed="'+e(run.seed)+'"')));
 const contrasts=Object.entries(pop.contrasts).map(([id,value])=>{
  const [after,before]=id.split('-');
  return row(qualified(study,after)+' − '+qualified(study,before),[
   ratioPoints(value.mean_macro_difference),interval(value.macro_interval),ratioPoints(value.mean_accuracy_difference),interval(value.accuracy_interval),
   recorded(value.seed_photo_totals.corrections)+' / '+recorded(value.seed_photo_totals.regressions)+' / '+recorded(value.seed_photo_totals.net_correct)]);
 });
 const decisions=Object.entries(study.decisions).map(([id,value])=>row(study.id+':'+id,[
  value.directionally_supported===true?'Direction supported':value.directionally_supported===false?'Unresolved':'Not recorded',
  met(value.overlap_direction_robust),value.automatic_promotion===false?'No automatic promotion':recorded(value.automatic_promotion),recorded(value.scope)]));
 return '<p class="completed-exposure"><strong>'+recorded(pop.images)+' unique photographs · 102 classes</strong> · '+e(POPULATIONS[population]||POPULATIONS.canonical)+
  '. Official test outcomes held until the frozen Study 1 evaluation; now exposed for later development.</p>'+
  '<p>Primary: macro recall. Secondary: accuracy. Intervals are labeled with their own retained confidence levels and condition on the fitted checkpoints.</p>'+
  table('Study 1 · '+METRICS[key]+' across all retained seeds',['Study-qualified arm','Mean','Seed range','Sample SD (pp)'],summaries)+
  table('Study 1 · selected per-seed rows',['Study-qualified arm','Seed','Correct / photographs','Accuracy','Macro recall'],runs)+
  table('Paired contrasts · differences in percentage points',['Contrast','Primary macro recall Δ','Macro interval','Secondary accuracy Δ','Accuracy interval','Seed–photo corrections / regressions / net'],contrasts)+
  '<p class="hint">These seed–photo totals reuse the same photographs across seeds; they are not additional independent photographs. No per-photo drill-down is inferred from aggregate counts.</p>'+
  table('Original fixed-study decisions',['Contrast','Direction','Overlap direction robust','Deployment','Conditional scope'],decisions)+recipe(study)+studyNotes(study);
}

function recognitionGates(study,kind){
 const fixed=kind==='fixed_recognition';
 const rows=Object.entries(study.gates[kind]).map(([condition,value])=>{
  const other=CONDITIONS[condition];
  const name=fixed?qualified(study,'N')+' − '+qualified(study,other):qualified(study,other)+' − '+qualified(study,'R')+' (budget-matched)';
  return row(name,[met(value.passed),points(value.mean_macro_pp),points(value.mean_accuracy_pp),
   (value.ci95_pp||[]).map(points).join(' to '),points(value.adjusted_lower_pp),
   value.conditional_on_trained_seeds===true?'Conditional on the trained seeds':'Not recorded']);
 });
 return '<section data-gate="'+kind+'"><h3>'+e(fixed?'Fixed-endpoint recognition hurdle':'Budget-matched recognition hurdle')+'</h3>'+
  table(fixed?'Nested minus fixed controls':'Policy minus matched Random',['Contrast','Hurdle','Macro recall Δ (pp)','Accuracy Δ (pp)','95% interval (pp)','Adjusted lower bound (pp)','Scope'],rows)+'</section>';
}
function costBrackets(study){
 const rows=study.continuations.flatMap(continuation=>Object.entries(continuation.matched).map(([condition,value])=>
  row(qualified(study,CONDITIONS[condition])+' · seed '+continuation.seed,[recorded(value.random_cost),recorded(value.budget),recorded(value.next_cost),
   recorded(value.residual),recorded(value.step),recorded(value.checkpoint?.sha256)],' data-cost-bracket="'+e(condition+'-'+continuation.seed)+'"')));
 const continuations=study.continuations.map(value=>row('Random · seed '+value.seed,[value.complete===true?'Complete':recorded(value.complete),
  recorded(value.stopped_during_epoch),recorded(value.stored_loop_counter),recorded(value.cap_total_epochs),recorded(value.cost.physical_seconds),
  recorded(value.cost.standalone_seconds),recorded(value.cost.diagnostic_seconds),recorded(value.cost.shared_teacher_and_preparation_seconds)],' data-continuation="'+e(value.seed)+'"'));
 return '<h3>All nine budget brackets · all seeds</h3><p>The comparator rule is random_cost ≤ budget &lt; next_cost; the last Random checkpoint before the budget is retained. These rows do not change with the per-seed display filter.</p>'+
  table('Nine standalone method-time matches · seconds',['Policy / seed','Random cost','Policy budget','Next Random cost','Residual','Step','Matched checkpoint SHA-256'],rows)+
  table('Three cumulative Random continuations · seconds',['Continuation','Status','Stopped during epoch','Stored loop counter','Epoch cap','Physical seconds','Standalone seconds','Diagnostic seconds','Shared teacher / preparation seconds'],continuations)+
  '<p class="hint">Original method-time accounting is not cloud-price savings. Continuation costs are cumulative; do not add the fixed Random cost again. Unknown failed-attempt costs are not zero.</p>';
}
export function renderAdaptiveStudy(study,{seed='all'}={}){
 const gates=study.gates,measurement=gates.measurement;
 const runs=selectedRuns(study.runs,seed).map(run=>row(armName(study,run.arm),[
  recorded(run.seed),recorded(run.metrics.correct)+' / '+recorded(run.metrics.images),percent(run.metrics.accuracy),percent(run.metrics.macro_recall),
  recorded(run.metrics.nll),recorded(run.real_updates),recorded(run.cost.standalone_seconds)],' data-seed="'+e(run.seed)+'"'));
 const measured=measurement.stages.map(value=>row('Stage '+value.stage,[recorded(value.qualifying)+' / '+recorded(value.episodes),
  recorded(value.fraction),recorded(value.zero_ranges)],' data-measurement-stage="'+e(value.stage)+'"'));
 const selected=Object.entries(gates.selection.contrasts).map(([name,value])=>row('Nested selection versus '+name,[met(value.passed),
  recorded(value.mean_gain),recorded(value.mean_range),(value.seed_gains||[]).map(recorded).join(' / ')],' data-selection-contrast="'+e(name)+'"'));
 return '<p class="completed-exposure"><strong>'+recorded(study.population.images)+' unique photographs · '+recorded(study.population.classes)+' classes · '+
  recorded(study.population.per_class)+' per class</strong> · Exposed validation. No new test images.</p>'+
  '<p class="completed-outcome"><strong>'+e(gates.all_hurdles_passed===true?'All original benefit hurdles met':gates.all_hurdles_passed===false?'Overall benefit hurdles not met':'Overall hurdle status not recorded')+
  '</strong><br>All measurement, selection, fixed-endpoint and cost-matched decisions below are retained, including the successful individual selection contrast.</p>'+
  '<p>'+recorded(study.cubic_name)+'. Coefficient count is not a claim of equal effective capacity.</p>'+
  table('Study 2 · fixed epoch endpoints, not budget-matched outcomes',['Study-qualified arm','Seed','Correct / photographs','Accuracy','Macro recall','NLL','Real updates','Standalone seconds'],runs)+
  '<section data-gate="measurement"><h3>Measurement hurdle · '+met(measurement.passed)+'</h3>'+facts([['Distinct anchors',measurement.distinct_anchors],['Epsilon',measurement.epsilon]])+
  table('Original measurement stages',['Stage','Qualifying / episodes','Fraction','Zero ranges'],measured)+'</section>'+
  '<section data-gate="selection"><h3>Overall selection hurdle · '+met(gates.selection.passed)+'</h3>'+table('Individual selection contrasts',['Contrast','Hurdle','Mean gain','Mean range','Seed gains'],selected)+'</section>'+
  recognitionGates(study,'fixed_recognition')+recognitionGates(study,'cost_recognition')+costBrackets(study)+recipe(study)+studyNotes(study);
}

function bridgeInterval(value,{percentage=false,primary=false}={}){
 if(!value)return 'Not recorded';
 const format=percentage?percent:points,bounds=primary?value.primary975:value.nominal95;
 return format(value.point)+'<small>'+(primary?'97.5% adjusted primary':'95% nominal exploratory')+' interval: '+
  (Array.isArray(bounds)?bounds.map(format).join(' to '):'Not recorded')+'</small>';
}
export function renderBridgeSupplement(value){
 const missing=reason=>'<section class="completed-bridge"><h3>Bridge supplement unavailable</h3><p>'+e(reason||'No verified compact bridge projection is available.')+'</p><p>Original adaptive outcomes remain unchanged; absent values are not zero.</p></section>';
 if(value?.status!=='complete')return missing(value?.reason);
 if(value.original_adaptive_hurdles_unchanged!==true||!Array.isArray(value.method_metrics)||!Array.isArray(value.per_seed_metrics)||
    !Array.isArray(value.contrasts)||!value.costs||!value.source||!value.source_analysis)return missing('The supplementary presentation contract is incomplete.');
 const methods=value.method_metrics.map(item=>row(item.method,[bridgeInterval(item.macro_recall,{percentage:true}),bridgeInterval(item.accuracy,{percentage:true}),recorded(item.nll?.point)]));
 const runs=value.per_seed_metrics.map(item=>row(item.method,[recorded(item.seed),recorded(item.correct)+' / '+recorded(item.support),percent(item.macro_recall),percent(item.accuracy),recorded(item.nll)]));
 const contrasts=value.contrasts.map(item=>row(item.left+' − '+item.right,[recorded(item.role),bridgeInterval(item.macro_recall_delta_pp,{primary:item.role==='primary'}),
  bridgeInterval(item.accuracy_delta_pp,{primary:item.role==='primary'}),recorded(item.nll_delta?.point)]));
 const costs=value.costs;
 return '<section class="completed-bridge" aria-labelledby="completed-bridge-title"><h3 id="completed-bridge-title">Bridge supplement · '+recorded(value.experiment_id)+'</h3>'+
  '<p class="completed-claim">Supplementary exposed-validation comparison, not a replacement for the original failed adaptive hurdles. Primary 97.5% and exploratory nominal 95% intervals retain their own roles.</p>'+
  facts([['Unique validation photographs',value.sample_count],['Prediction outcomes',value.prediction_count],['New fits',value.new_fits],['Reused endpoints',value.reused_endpoints]])+
  renderValueBars({title:'Bridge supplement · retained method means',unit:'%',scope:value.sample_count+' exposed validation photographs · three-seed means, separate from official test',
   rows:value.method_metrics.map(item=>({id:item.method,label:item.method,value:asPercent(item.macro_recall?.point)}))})+
  table('Bridge · all method summaries, not seed-filtered',['Qualified method','Macro recall','Accuracy','NLL'],methods)+
  table('Bridge · all retained method/seed rows',['Qualified method','Seed','Correct / support','Macro recall','Accuracy','NLL'],runs)+
  table('Bridge · conditional paired contrasts',['Qualified contrast','Role','Macro recall Δ (pp)','Accuracy Δ (pp)','NLL Δ'],contrasts)+
  '<p>'+recorded(value.bootstrap_unit)+'</p><p>'+recorded(value.claim_boundary)+'</p>'+
  facts([['New shared work (seconds)',costs.new_shared_seconds],['New measured execution (seconds)',costs.new_measured_execution_seconds],
   ['New measured physical total (seconds)',costs.new_physical_seconds],['Historical retained physical work (seconds)',costs.historical_retained_physical_seconds],
   ['Actual billed wall (seconds)',costs.actual_billed_wall_seconds],['Actual billed currency',costs.actual_billed_currency]])+
  '<p>'+recorded(costs.interpretation)+'</p>'+details('Standalone counterfactual method-time · not measured or billed work',exact(costs.standalone_counterfactual_seconds))+
  details('Independent supplement source and exact retained scalars',exact(value))+'</section>';
}

function provenance(envelope,study){
 const register=envelope.register;
 return details('Source identity, verification and exact saved record',
  facts([['Register source',envelope.source.path],['Source bytes',envelope.source.bytes],['Source SHA-256',envelope.source.sha256],
   ['Register schema',register.schema],['Source version / date',register.date],['Record scope',register.source_scope],
   ['Historical source app_imported flag',String(register.app_imported)],['Verification scope',register.verification_scope],['Human review',register.human_review]])+
  '<p>The original app_imported=false documentation flag is preserved. This page presents saved evidence; it does not revise that historical flag or enable live Flowers inference.</p>'+
  '<h3>Exact selected study · all retained fields</h3>'+exact(study)+
  details('Upstream source pins and recorded lifecycle (not a live provider check)',exact({sources:register.sources,lifecycle:register.lifecycle})));
}
const heading='<div class="page-heading studies-heading"><div><p class="eyebrow">LEAFLAB / RETAINED EVIDENCE</p><h1>Three studies. <em>One journey.</em></h1><p class="subtitle">Saved results, not live inference. Three separate studies, not a pooled leaderboard.</p></div><div class="actions"><button type="button" data-page="research-catalog">All completed research ↗</button><button type="button" data-page="methods">Methods &amp; evidence</button></div></div>';
function unavailable(error){
 return '<section class="completed-studies">'+heading+'<section class="panel" role="alert"><h2>Completed studies unavailable</h2><p>'+e(error)+'</p><p>No fallback results were substituted. Recognition and earlier saved comparisons remain separate.</p><button type="button" data-completed-action="reload">Retry saved evidence</button></section></section>';
}
export function renderCompletedStudies(state){
 if(state.loading)return '<section class="completed-studies">'+heading+'<section class="panel" role="status" aria-live="polite"><h2>Loading completed studies…</h2><p>Reading saved metadata only; no model runs.</p></section></section>';
 if(state.error)return unavailable(state.error);
 let envelope;
 try{envelope=state.envelope?requireEnvelope(state.envelope):null;}catch(error){return unavailable(error.message);}
 if(!envelope||envelope.register.studies.length===0)return '<section class="completed-studies">'+heading+'<section class="panel"><h2>No completed studies available</h2><p>No example or synthetic fallback has been substituted.</p></section></section>';
 try{
  const study=envelope.register.studies.find(study=>study.id===state.studyId)||envelope.register.studies[0];
  const selection={population:state.population||'canonical',seed:state.seed||'all',metric:state.metric||'macro_recall',contrast:state.contrast||'B-A'};
  const cards=STUDIES.map(id=>{
   const entry=envelope.register.studies.find(study=>study.id===id);
   const summary=id==='tomato_case'?entry.population.images+' photos · exposed development · '+entry.population.classes+' diseases':
    id==='flowers_fixed'?entry.populations.canonical.images+' photos · official test + sensitivities · 102 classes':
    entry.population.images+' photos · exposed validation · '+entry.population.classes+' classes';
   return '<button type="button" id="completed-study-'+id+'" data-completed-study="'+id+'" aria-pressed="'+(study.id===id)+'" aria-controls="completed-panel"><span class="study-card-number">'+(STUDIES.indexOf(id)+1).toString().padStart(2,'0')+'</span><strong>'+e(entry.title)+'</strong><span>'+e(summary)+'</span><span class="study-card-arrow" aria-hidden="true">↗</span></button>';
  }).join('');
  const body=study.id==='tomato_case'?renderTomatoStudy(study,selection):study.id==='flowers_fixed'?renderFixedStudy(study,selection):renderAdaptiveStudy(study,selection);
  return '<section class="completed-studies">'+heading+'<div class="completed-cards" role="group" aria-label="Choose a completed study">'+cards+'</div>'+
   '<section class="panel completed-detail" id="completed-panel" aria-labelledby="completed-title"><p class="eyebrow">'+(study.id==='tomato_case'?'TOMATO · EXPOSED DEVELOPMENT':study.id==='flowers_fixed'?'FLOWERS102 · OFFICIAL TEST':'FLOWERS102 · EXPOSED VALIDATION')+'</p><h2 id="completed-title">'+
   e(study.title)+'</h2><p class="study-interpretation">'+recorded(study.claim_status)+'</p>'+controls(study,selection)+renderStudyVisuals(study,selection)+exportsFor(study.id)+
   details('Full results, original decisions & statistical tables',body)+
   (study.id==='flowers_adaptive'?renderBridgeSupplement(envelope.supplements?.flowers_adaptive_bridge):'')+
   (study.id==='flowers_fixed'?renderDemoCases(state.cases):'')+provenance(envelope,study)+'</section></section>';
 }catch{return unavailable('The saved-study record is incomplete or unreadable.');}
}

export function createCompletedStudies({api,main,isActive,notice=()=>{}}){
 const emptyCases=()=>({open:false,loading:false,error:'',envelope:null,selected:null});
 const state={envelope:null,loading:false,error:'',loaded:false,studyId:'tomato_case',population:'canonical',seed:'all',metric:'macro_recall',contrast:'B-A',cases:emptyCases()};
 let epoch=0,caseEpoch=0;
 function render(){
  if(!isActive())return;
  const filter=main.querySelector(':focus')?.dataset?.completedFilter;
  main.innerHTML=renderCompletedStudies(state);
  if(['population','seed','metric','contrast'].includes(filter))main.querySelector('[data-completed-filter="'+filter+'"]')?.focus({preventScroll:true});
 }
 async function enter(){
  const stamp=++epoch;caseEpoch++;state.cases=emptyCases();state.loading=true;state.error='';state.envelope=null;render();
  try{
   const result=requireEnvelope(await api('/api/completed-studies'));
   if(stamp===epoch)state.envelope=result;
  }catch(error){
   if(stamp===epoch){state.error=error.message||'Could not read saved evidence.';if(isActive())notice(state.error,true);}
  }finally{if(stamp===epoch){state.loading=false;state.loaded=true;render();}}
 }
 function leave(){epoch++;caseEpoch++;state.cases=emptyCases();state.loading=false;}
 function chooseStudy(id){
  if(!STUDIES.includes(id))return;
  caseEpoch++;state.cases=emptyCases();state.studyId=id;state.population='canonical';state.seed='all';state.metric='macro_recall';state.contrast='B-A';render();
  if(isActive())main.querySelector('#completed-study-'+id)?.focus({preventScroll:true});
 }
 function setFilter(key,value){
  const study=state.envelope?.register.studies.find(study=>study.id===state.studyId);
  const valid=key==='population'&&study?.id==='flowers_fixed'&&Object.hasOwn(study.populations,value)||
   key==='seed'&&study&&(value==='all'||seedOptions(study).some(seed=>String(seed)===value))||key==='metric'&&Object.hasOwn(METRICS,value)||
   key==='contrast'&&study?.id==='flowers_fixed'&&Object.hasOwn(study.populations[state.population]?.contrasts||{},value);
  if(!valid)return;
  state[key]=value;render();
 }
 async function openCases(){
  if(state.studyId!=='flowers_fixed'||state.cases.loading)return;
  const stamp=++caseEpoch;state.cases={...emptyCases(),open:true,loading:true};render();
  try{const envelope=requireDemoCasesEnvelope(await api('/api/demo/cases'));if(stamp===caseEpoch)state.cases.envelope=envelope;}
  catch(error){if(stamp===caseEpoch)state.cases.error=error.message||'Saved cases are unavailable.';}
  finally{if(stamp===caseEpoch){state.cases.loading=false;render();main.querySelector('[data-demo-cases-action="close"]')?.focus({preventScroll:true});}}
 }
 function closeCases(){caseEpoch++;state.cases=emptyCases();render();main.querySelector('[data-demo-cases-action="open"]')?.focus({preventScroll:true});}
 async function chooseCase(id){
  if(state.studyId!=='flowers_fixed'||!state.cases.open||!state.cases.envelope?.cases.some(item=>item.id===id))return;
  const stamp=++caseEpoch;state.cases.loading=true;state.cases.selected=null;state.cases.error='';render();
  try{
   const reply=await api('/api/demo/cases/'+encodeURIComponent(id));
   if(stamp===caseEpoch){
    if(reply?.status!=='complete'||reply.origin!=='saved_study_prediction'||reply.case?.id!==id||
       JSON.stringify(reply.pair)!==JSON.stringify(state.cases.envelope.pair))throw Error('Saved case identity did not match.');
    state.cases.selected=reply.case;
   }
  }
  catch(error){if(stamp===caseEpoch)state.cases.error=error.message||'Saved case is unavailable.';}
  finally{if(stamp===caseEpoch){state.cases.loading=false;render();main.querySelector('[data-demo-case="'+id+'"]')?.focus({preventScroll:true});}}
 }
 main.addEventListener('click',event=>{
  if(!isActive())return;
  const node=event.target.closest('[data-completed-study],[data-completed-action],[data-demo-cases-action],[data-demo-case]');
  if(!node||node.disabled)return;
  if(node.dataset.completedStudy)chooseStudy(node.dataset.completedStudy);
  else if(node.dataset.completedAction==='reload')void enter();
  else if(node.dataset.demoCasesAction==='open')void openCases();
  else if(node.dataset.demoCasesAction==='close')closeCases();
  else if(node.dataset.demoCase)void chooseCase(node.dataset.demoCase);
 });
 main.addEventListener('change',event=>{if(isActive())setFilter(event.target.dataset.completedFilter,event.target.value);});
 return {state,enter,leave,render,chooseStudy,setFilter,openCases,closeCases,chooseCase};
}
