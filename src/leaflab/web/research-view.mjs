export function formatFraction(value,signed=false){
  if(value===null)return 'Not estimated';
  if(typeof value!=='number'||!Number.isFinite(value)||
    value<(signed?-1:0)||value>1)throw Error('Expected finite fraction.');
  const rounded=Number((value*100).toFixed(2));
  return (signed&&rounded>0?'+':'')+rounded.toFixed(2)+(signed?' pp':'%');
}
export function formatRational(value,signed=false){
  if(value===null)return 'Not estimated';
  if(!value||typeof value.numerator!=='string'||typeof value.denominator!=='string'||
    !/^-?(0|[1-9][0-9]*)$/.test(value.numerator)||
    !/^[1-9][0-9]*$/.test(value.denominator)||
    value.numerator==='-0'||value.numerator.replace(/^-/,'').length>1024||value.denominator.length>1024)
    throw Error('Expected rational decimal strings.');
  const n=BigInt(value.numerator),d=BigInt(value.denominator),a=n<0n?-n:n;
  if(a>d||(!signed&&n<0n))throw Error('Expected rational fraction.');
  const q=(a*10000n*2n+d)/(2n*d);
  const prefix=q===0n?'':n<0n?'-':signed?'+':'';
  return prefix+(q/100n).toString()+'.'+(q%100n).toString().padStart(2,'0')+
    (signed?' pp':'%');
}
import {escape as e} from './view.mjs';
const SOURCE_NAMES={plantcity:'PlantCity',plantseg:'PlantSeg',imtiaz:'Imtiaz'};
const STUDY_NAMES={anchored_dino:'Anchored DINO',geometry:'Geometry study',
  patch:'Patch study',second_opinion:'Source-only second opinion'};
const DOCUMENT_IDS=['core-narrative','second-opinion-narrative','second-opinion-all-arms'];
const notes=items=>'<ul class="research-notes">'+(items||[]).map(x=>'<li>'+e(x)+'</li>').join('')+'</ul>';
const evidence=items=>'<ul class="research-evidence">'+(items||[]).map(x=>
  '<li>'+e(x.path)+' · '+e(x.pointer)+' · '+e(x.verification)+'</li>').join('')+'</ul>';
const details=(title,body)=>'<details><summary>'+e(title)+'</summary>'+body+'</details>';
const unavailable=title=>'<section class="panel research-unavailable"><h2>'+e(title)+
  ' evidence unavailable</h2><p>No result is substituted or run.</p></section>';
function panel(envelope,title,render){
  if(envelope?.status!=='available'||!envelope.data)return unavailable(title);
  try{return render(envelope.data);}catch{return unavailable(title);}
}
function numberObject(value,unit='fraction'){
  if(value===null)return 'Not estimated';
  if(value?.kind==='scalar')return formatFraction(value.value,unit==='fraction_delta');
  if(value?.kind==='rational')return formatRational(value,unit==='fraction_delta');
  throw Error('Invalid numeric display object.');
}
function metricWithSD(value,sd){
  return formatFraction(value)+(sd===null?' · SD not estimated':
    ' ± '+formatFraction(sd)+' sample SD');
}
function checkpoints(snapshot,sourceId){
  return '<h2>Selected checkpoints</h2><p>Recorded seed20260926 states, not three-seed means or current readiness. Checkpoint storage is not working RAM.</p><div class="research-grid">'+
    ['compact','dino_b'].map(id=>panel(snapshot.checkpoints?.[id],id==='compact'?'Compact checkpoint':'DINO B checkpoint',d=>{
      const m=d.metrics.find(x=>x.dataset_id===sourceId);
      if(!m)throw Error('Missing selected-source result.');
      return '<section class="panel"><h3>'+e(id==='compact'?'Compact':'DINO B')+'</h3><p>'+e(d.selection_note)+
        '</p><p>Seed '+e(d.seed)+' · '+e(d.parameters)+' parameters · '+
        e((d.checkpoint_bytes/1024**2).toFixed(2))+' MiB checkpoint</p><p>'+e(m.correct)+' / '+e(m.n_images)+
        ' correct · Accuracy '+e(formatFraction(m.accuracy_fraction))+' · Macro-F1 '+e(formatFraction(m.macro_f1_fraction))+
        '</p>'+notes(d.limitations)+details('Selected-state evidence',evidence(d.evidence))+'</section>';
    })).join('')+'</div>';
}
function comparison(snapshot,sourceId){
  return panel(snapshot.comparison,'Comparison',d=>{
    const source=d.datasets.find(x=>x.dataset_id===sourceId);
    if(!source)throw Error('Missing source.');
    const rows=source.rows.map(r=>'<tr data-condition-id="'+e(r.condition_id)+'"><th scope="row">'+e(r.label)+
      '</th><td class="research-number">'+e(metricWithSD(r.accuracy_fraction,r.accuracy_sample_sd_fraction))+
      '</td><td class="research-number">'+e(metricWithSD(r.macro_f1_fraction,r.macro_f1_sample_sd_fraction))+
      '</td><td>'+e(r.aggregation)+(r.seeds?'<br>Seeds '+e(r.seeds.join(', ')):'')+
        details('Evidence',evidence(Object.values(r.evidence).flat()))+'</td></tr>').join('');
    return '<section class="panel"><h2>'+e(source.title)+' · '+e(source.n_images)+' images</h2><p>'+e(source.split)+
      ' · Class support: '+e(source.class_support.join(' / '))+' in early blight / late blight / leaf mold order.</p>'+
      '<p>Examined panels, not pristine confirmation or field diagnosis. Imtiaz has one leaf-mold image; training budgets and seeds differ.</p>'+
      '<div class="research-table" tabindex="0" role="region" aria-label="'+e(source.title)+' retained results"><table><caption>'+e(source.title)+
      ' · Fifteen recorded conditions</caption><thead><tr><th>Condition</th><th>Accuracy</th><th>Macro-F1</th><th>Aggregation & evidence</th></tr></thead><tbody>'+rows+
      '</tbody></table></div>'+notes(d.metric_notes)+notes(d.limitations)+details('Comparison provenance',evidence(d.evidence))+
      '</section>';
  })+checkpoints(snapshot,sourceId);
}
function timing(snapshot){
  return '<h2>Measured runtime</h2><p>Different operations and measurement scopes; no shared speed ranking or latency ratio.</p><div class="research-grid">'+
    ['dino_b','compact_classifier','compact_application'].map(id=>panel(snapshot.timing?.[id],id.replaceAll('_',' '),d=>
      '<section class="panel"><h3>'+e(d.title)+'</h3><p>Hardware: '+e(d.hardware??'Not recorded')+' · '+
      e(d.device??'Not recorded')+' · '+e(d.precision??'Not recorded')+'</p><p>'+e(d.scope)+'</p><dl>'+d.measurements.map(m=>
        '<dt>'+e(m.label)+'</dt><dd>'+e(m.value)+' '+e(m.unit)+(m.observations===null?'':' · '+e(m.observations)+' observations')+
        '<p class="research-notes">'+e(m.scope)+'</p></dd>').join('')+'</dl>'+notes(d.exclusions)+notes(d.limitations)+
        details('Measurement evidence',evidence(d.evidence))+'</section>')).join('')+'</div>'+
    '<section class="panel"><h3>Other measurements</h3><p>VLM CPU timing and other condition sizes: Not measured in this record.</p></section>';
}
function studyMetrics(d){
  const rows=d.metrics.map(m=>'<tr><th scope="row">'+e(m.arm??m.contrast??m.id)+' · '+e(m.metric)+
    '</th><td>'+e(numberObject(m.value,m.unit))+'</td><td>'+e(m.sample_sd===null?'Not estimated':
      numberObject(m.sample_sd).replace(/%$/ ,m.unit==='fraction_delta'?' pp':'%'))+' sample SD</td></tr>').join('');
  const bases=d.metrics.filter(m=>m.by_base).map(m=>'<p>'+e(m.id)+' · '+m.by_base.map(b=>
    e(b.base_seed)+': '+e(numberObject(b.value,m.unit))).join(' · ')+'</p>').join('');
  return '<div class="research-table" tabindex="0" role="region" aria-label="Recorded study metrics"><table><thead><tr>'+
    '<th>Recorded arm / contrast</th><th>Value</th><th>Seed variability</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+bases;
}
function references(d){
  if(!d.references.length)return '';
  return '<p>Frozen reference slice only. Budget is a ceiling, not realized call fraction. Pooled gain and group-within-source/equal-source weighted gain differ; neither is six-cell E. Stored Macro-F1 preserves the declared null convention, not the separate zero-convention variant. Costs are incomplete replay, not measured routed latency.</p>'+
    '<div class="research-table" tabindex="0" role="region" aria-label="Frozen second-opinion references"><table><thead><tr>'+
    '<th>Policy / source</th><th>Budget ceiling</th><th>Calls</th><th>Corrections</th><th>Harms</th><th>Net</th><th>Accuracy</th><th>Macro-F1</th><th>Pooled gain</th><th>Weighted gain</th></tr></thead><tbody>'+d.references.map(r=>
      '<tr><th scope="row">'+e(r.policy)+' / '+e(r.panel)+' · '+e(r.n_images)+' images / '+e(r.n_groups)+' groups</th><td>'+e(formatFraction(r.budget_fraction))+'</td><td>'+e(r.calls)+
      '</td><td>'+e(r.corrections)+'</td><td>'+e(r.harms)+'</td><td>'+e(r.net)+'</td><td>'+e(formatFraction(r.accuracy_fraction))+
      '</td><td>'+e(formatFraction(r.macro_f1_fraction))+'</td><td>'+e(formatFraction(r.pooled_gain_fraction,true))+
      '</td><td>'+e(formatFraction(r.weighted_gain_fraction,true))+'</td></tr>').join('')+'</tbody></table></div>';
}
function uncertainty(d){
  const u=d.uncertainty;
  if(u.kind==='not_available')return '<p>Additional interval: Not available. '+e(u.reason)+'</p>';
  if(u.kind!=='retained_conditional_bootstrap')throw Error('Unknown interval scope.');
  return '<p>Retained conditional descriptive interval · '+e(u.contrast)+' / '+e(u.metric)+' · '+
    e(numberObject(u.low,'fraction_delta'))+' to '+e(numberObject(u.high,'fraction_delta'))+
    ' · '+e(u.replicates)+' draws, seed '+e(u.seed)+'. '+e(u.scope_note)+'</p>';
}
function studies(snapshot){
  return '<h2>Development studies</h2><p>Source-development findings, not additional 940-image conditions or automatic model promotions.</p>'+
    Object.entries(STUDY_NAMES).map(([id,title])=>panel(snapshot.source_studies?.[id],title,d=>
      '<section class="panel"><h3>'+e(d.title)+'</h3><p>'+e(d.mechanism)+' · Control: '+e(d.control)+'</p><p>'+e(d.recorded_status)+' · '+e(d.adoption)+
      '</p><p>'+e(d.population.scope)+' · '+e(d.population.n_images??'Unrecorded')+' source images / '+e(d.population.n_groups??'Unrecorded')+
      ' groups. Excluded validation: '+e(d.population.excluded_validation_images??'Unrecorded')+'; comparison: '+e(d.population.excluded_comparison_images??'Unrecorded')+
      '. '+e(d.population.exposure_note)+'</p><p>'+e(d.execution_evidence.statement)+'</p>'+
      details('Recorded metrics and rules',studyMetrics(d)+references(d)+uncertainty(d)+notes(d.rules.map(r=>r.id+': '+(r.passed?'met':'not met'))))+
      notes(d.limitations)+details('Study evidence',evidence(d.evidence)+evidence(d.execution_evidence.provenance))+'</section>')).join('');
}
export function researchView({snapshot=null,sourceId='plantcity',section='comparison',loading=false,error='',downloading=''}={}){
  const controls='<div class="research-controls" role="group" aria-label="Research sections">'+
    [['comparison','Model comparisons'],['timing','Measured runtime'],['studies','Development studies']].map(([id,title])=>
      '<button data-research-action="section" data-id="'+id+'" aria-pressed="'+(section===id)+'">'+title+'</button>').join('')+'</div>';
  const sources=section==='comparison'?'<div class="research-controls" role="group" aria-label="Comparison source">'+
    Object.entries(SOURCE_NAMES).map(([id,title])=>'<button data-research-action="source" data-id="'+id+'" aria-pressed="'+(sourceId===id)+'">'+title+'</button>').join('')+'</div>':'';
  const valid=snapshot?.schema_version===1&&snapshot.read_only===true&&
    Array.isArray(snapshot.documents)&&Array.isArray(snapshot.limitations);
  const body=loading?'<p role="status">Reading retained evidence. No model runs.</p>':!valid?unavailable('Research'):
    section==='timing'?timing(snapshot):section==='studies'?studies(snapshot):comparison(snapshot,sourceId);
  const docs=valid?snapshot.documents.filter(d=>d&&DOCUMENT_IDS.includes(d.id)).map(d=>
    '<button data-research-action="document" data-id="'+d.id+'" '+(downloading?'disabled':'')+'>'+e(d.title)+'</button>').join(''):'';
  return '<div class="page-heading"><div><p class="eyebrow">HISTORICAL CLASSIFIER STUDIES</p><h1>Research results</h1><p class="subtitle">Recorded classifier comparisons and their limits. For the new guided-student comparison, use Demo → Compare results. This page runs no model.</p></div>'+
    '<div class="actions"><button data-research-action="inspector">Inspect Qwen 4B changes</button><button data-research-action="refresh" '+(loading?'disabled':'')+'>Refresh evidence</button></div></div>'+
    controls+sources+(error?'<p role="status">'+e(error)+'</p>':'')+body+
    '<div class="actions">'+docs+'</div>'+notes(valid?snapshot.limitations:[]);
}
