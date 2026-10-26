import {escape as e} from './view.mjs';
const labels={early_blight:'Early blight',late_blight:'Late blight',leaf_mold:'Leaf mold'};
const names={balanced_v2:'Balanced guidance · v2',score_adjustment:'Score adjustment',crop_screen:'Crop-pair screen'};
const methodNames={equal_uniform:'Uniform',equal_guided:'Guided',balanced_uniform:'Balanced uniform',balanced_guided:'Balanced guided',balanced_shuffled:'Balanced shuffled',archived_greedy:'Historical generation',zero_offset:'Unadjusted likelihood',adjusted:'Adjusted likelihood',original:'Original pair · likelihood',wider:'Wider crops',max_separation:'Maximum separation'};
const human=v=>methodNames[v]||labels[v]||v;
const verified=r=>r?.status==='complete'&&r?.evidence?.status==='passed';
const options=(values,selected)=>values.map(([v,label])=>'<option value="'+e(v)+'" '+(String(v)===String(selected)?'selected':'')+'>'+e(label)+'</option>').join('');

export function selection(state){
 const r=state.record||{},f=state.filters||{};
 const seed=Number(f.seed??r.identity?.seeds?.[0]??17);
 const candidates=(r.cases||[]).filter(c=>c.seed===seed);
 const checkpoints=[...new Set(candidates.map(c=>c.checkpoint))];
 const checkpoint=checkpoints.includes(f.checkpoint)?f.checkpoint:checkpoints[0];
 const comparison=(r.contrasts||[]).find(c=>c.baseline===f.baseline&&c.alternative===f.alternative);
 const baseline=comparison?.baseline||r.default_baseline;
 const alternative=comparison?.alternative||r.default_alternative;
 const partition=r.study==='score_adjustment'?'evaluation':f.partition||r.default_partition||'all';
 const filters={seed,checkpoint,baseline,alternative,partition,disease:f.disease||'all',dataset:f.dataset||'all',outcome:f.outcome||'all'};
 let rows=verified(r)?candidates.filter(c=>c.checkpoint===checkpoint&&(partition==='all'||c.partition===partition)
  &&(filters.disease==='all'||c.truth===filters.disease)&&(filters.dataset==='all'||c.dataset===filters.dataset)):[];
 rows=rows.map(c=>{const before=c.predictions[baseline]===c.truth,after=c.predictions[alternative]===c.truth;
  return {...c,baseline_prediction:c.predictions[baseline],alternative_prediction:c.predictions[alternative],
   change:!before&&after?'corrected':before&&!after?'regressed':before?'both_correct':'both_wrong'};});
 rows=rows.filter(c=>filters.outcome==='all'||c.change===filters.outcome);
 return {rows,filters,checkpoints,baseline,alternative,fixed:rows.filter(c=>c.change==='corrected').length,regressed:rows.filter(c=>c.change==='regressed').length};
}

function metrics(rows,method){
 const correct=rows.filter(r=>r.predictions[method]===r.truth).length;
 const classes=Object.keys(labels).map(label=>{const subset=rows.filter(r=>r.truth===label);return [label,subset.length,subset.filter(r=>r.predictions[method]===label).length];});
 return {correct,n:rows.length,classes,macro:classes.every(c=>c[1])?classes.reduce((s,c)=>s+c[2]/c[1],0)/3:null};
}

function seedSummary(state){
 const r=state.record;if(r?.study!=='balanced_v2'||!verified(r))return null;
 const rows=r.identity.seeds.map(seed=>selection({record:r,filters:{...state.filters,seed,checkpoint:undefined,outcome:'all'}}).rows);
 const spread=values=>values.every(v=>v!==null)&&values.length?{mean:values.reduce((a,b)=>a+b,0)/values.length,min:Math.min(...values),max:Math.max(...values)}:null;
 return Object.fromEntries(r.methods.map(method=>{const values=rows.map(rr=>metrics(rr,method));return [method,{
  seeds:values.length,unique_photos:new Set(rows.flat().map(c=>c.image_id)).size,
  photos_per_seed:values.map(m=>m.n),accuracy:spread(values.map(m=>m.n?m.correct/m.n:null)),macro_recall:spread(values.map(m=>m.macro))}];}));
}

export function exportStudy(state){
 const v=selection(state),r=state.record;
 return {schema:'leaflab_displayed_comparison_v1',study:r.study,run_id:r.run_id,kind:r.kind,status:r.status,
  record_sha256:r.record_sha256||null,evidence:r.evidence,identity:r.identity,population:r.population,
  filters:v.filters,baseline:v.baseline,alternative:v.alternative,denominator:v.rows.length,
  contrasts:r.contrasts,limitations:r.limitations,coverage:r.coverage||{},logs:r.logs||{},
  metrics:verified(r)?Object.fromEntries(r.methods.map(m=>[m,metrics(v.rows,m)])):null,
  seed_summary:seedSummary(state),seed_summary_scope:'Balanced v2 only: same subset/disease/dataset, all cases in each seed; outcome filter does not apply.',
  corrections:v.fixed,regressions:v.regressed,rows:v.rows,
  oracle:r.study==='crop_screen'&&verified(r)?{label_informed:true,deployable:false,correct:v.rows.filter(c=>c.oracle_correct).length,photos:v.rows.length}:null};
}

function selectField(key,title,choices,value){return '<label>'+title+'<select data-study-filter="'+key+'">'+options(choices,value)+'</select></label>';}
function geometry(row,method){
 const g=row.geometry;if(!g)return '';
 const selected=g.rules[method];if(!selected)return '';
 return '<figure class="study-crops"><svg viewBox="0 0 '+g.width+' '+g.height+'" role="img" aria-label="'+e(human(method))+' crop coordinates; not lesion boundaries"><rect width="'+g.width+'" height="'+g.height+'" fill="#eef2ec"/>'+selected.map((idx,i)=>{const b=g.boxes[idx];return '<rect x="'+b[0]+'" y="'+b[1]+'" width="'+(b[2]-b[0])+'" height="'+(b[3]-b[1])+'" fill="none" stroke="'+(i?'#ac642b':'#316850')+'" stroke-width="4"/>';}).join('')+'</svg><figcaption>'+e(human(method))+' · region coordinates</figcaption></figure>';
}

export function renderStudy(state){
 const r=state.record;if(!r)return '<section class="panel"><h2>Loading saved records…</h2></section>';
 const v=selection(state),f=v.filters;
 const badge=r.kind==='generated'?'GENERATED FIXTURE · NOT RESEARCH EVIDENCE':'SAVED RESEARCH RECORD';
 const header='<section class="panel study-detail"><div class="comparison-heading"><div><p class="eyebrow">'+badge+'</p><h2>'+e(names[r.study]||r.study)+'</h2><p>'+e(r.run_id)+' · Study: '+e(r.status)+' · Evidence: '+e(r.evidence.status)+'</p></div><button data-study="export">Export this view</button></div>';
 const limitations='<details class="study-provenance"><summary>Verification & limitations</summary><p>'+e(r.evidence.scope||'')+'</p><ul>'+(r.limitations||[]).map(l=>'<li>'+e(l)+'</li>').join('')+'</ul><p>Scoring: '+e(r.identity?.scoring||'Awaiting result')+'</p><p>Population ID: '+e(r.identity?.population_sha256||'Awaiting result')+'</p></details>';
 if(!verified(r))return header+'<p>No completed comparison metrics are available for this record.</p>'+
  (r.coverage&&Object.keys(r.coverage).length?'<details open><summary>Partial coverage</summary><pre>'+e(JSON.stringify(r.coverage,null,2))+'</pre></details>':'')+
  (r.logs&&Object.keys(r.logs).length?'<details><summary>Retained run logs</summary><pre>'+e(JSON.stringify(r.logs,null,2))+'</pre></details>':'')+limitations+'</section>';
 const partitions=Object.entries(r.population.partitions||{}).map(([k,n])=>e(k)+': '+n+' photos').join(' · ');
 const controls='<div class="study-filters">'+selectField('seed','Seed',r.identity.seeds.map(s=>[s,s]),f.seed)+
  selectField('checkpoint','Checkpoint',v.checkpoints.map(s=>[s,s]),f.checkpoint)+
  (r.study==='score_adjustment'?'<p>Evaluation only<br><small>Calibration is not evaluation.</small></p>':selectField('partition','Subset',[['all','All development'],...Object.keys(r.population.partitions||{}).map(k=>[k,k])],f.partition))+
  selectField('disease','Disease',[['all','All three diseases'],...Object.entries(labels)],f.disease)+
  selectField('dataset','Dataset',[['all','All datasets'],...[...new Set(r.cases.map(c=>c.dataset))].map(d=>[d,d])],f.dataset)+
  selectField('comparison','Comparison',r.contrasts.map(c=>[c.baseline+'|'+c.alternative,c.purpose]),f.baseline+'|'+f.alternative)+
  selectField('outcome','Cases',[['all','All paired cases'],['corrected','Corrections'],['regressed','Regressions'],['both_wrong','Both wrong'],['both_correct','Both correct']],f.outcome)+'</div>';
 const table='<div class="comparison-scroll"><table class="comparison-table"><thead><tr><th>Method</th><th>Correct / photos</th><th>Accuracy</th><th>Mean class recall</th>'+Object.values(labels).map(l=>'<th>'+l+'</th>').join('')+'</tr></thead><tbody>'+r.methods.map(method=>{const m=metrics(v.rows,method);return '<tr><th>'+e(human(method))+(method===f.baseline?' · baseline':'')+'</th><td>'+m.correct+' / '+m.n+'</td><td>'+(m.n?(100*m.correct/m.n).toFixed(1)+'%':'—')+'</td><td>'+(m.macro===null?'—':(100*m.macro).toFixed(1)+'%')+'</td>'+m.classes.map(c=>'<td>'+c[2]+' / '+c[1]+'</td>').join('')+'</tr>';}).join('')+'</tbody></table></div>';
 const contrast='<div class="study-contrasts">'+r.contrasts.map(c=>'<p><strong>'+e(c.purpose)+'</strong><br>'+e(c.baseline)+' → '+e(c.alternative)+'</p>').join('')+'</div>';
 const average=seedSummary(state),percent=v=>v?(100*v.mean).toFixed(1)+'% <small>range '+(100*v.min).toFixed(1)+'–'+(100*v.max).toFixed(1)+'%</small>':'—';
 const overview=average?'<h3>Across all '+r.identity.seeds.length+' seeds</h3><p class="hint">Mean and range across seeds, on the same photos. Uses the selected disease, dataset and subset; includes all case outcomes.</p><div class="comparison-scroll"><table class="comparison-table"><thead><tr><th>Method</th><th>Unique photos</th><th>Mean accuracy</th><th>Mean class recall</th></tr></thead><tbody>'+r.methods.map(m=>'<tr><th>'+e(human(m))+'</th><td>'+average[m].unique_photos+'</td><td>'+percent(average[m].accuracy)+'</td><td>'+percent(average[m].macro_recall)+'</td></tr>').join('')+'</tbody></table></div><h3>Selected seed · '+f.seed+'</h3>':'';
 const oracle=r.study==='crop_screen'?'<details class="study-oracle"><summary>Oracle opportunity · label-informed, not automatic</summary><p>Uses the true disease label to choose among tested pairs; not an automatic prediction method.</p><p>'+v.rows.filter(c=>c.oracle_correct).length+' / '+v.rows.length+' photos have at least one correct pair.</p></details>':'';
 const rows=v.rows.map(c=>'<tr><th>'+e(c.image_id)+'<small>'+e(c.dataset)+' · '+e(c.partition)+'</small></th><td>'+e(human(c.truth))+'</td><td>'+e(human(c.baseline_prediction)||'Invalid')+'</td><td>'+e(human(c.alternative_prediction)||'Invalid')+'</td><td>'+e(c.change.replaceAll('_',' '))+'</td><td>'+ (c.geometry?'<details><summary>Inspect regions</summary><div class="study-crop-pair">'+geometry(c,f.baseline)+geometry(c,f.alternative)+'</div><small>Coordinate preview only; original photo not loaded.</small></details>':'—')+'</td></tr>').join('');
 return header+'<p>'+partitions+'</p><p class="hint">One seed at a time. Repeated seeds do not add independent photos. These are exposed development results.</p>'+controls+
  overview+'<p><strong>'+v.rows.length+' displayed photos · '+v.fixed+' corrections · '+v.regressed+' regressions</strong><br>'+e(human(v.alternative))+' versus '+e(human(v.baseline))+'</p>'+table+contrast+oracle+
  '<details class="study-cases"><summary>Inspect paired cases ('+v.rows.length+')</summary><div class="comparison-scroll"><table class="comparison-table"><thead><tr><th>Photo / dataset</th><th>True label</th><th>'+e(human(v.baseline))+'</th><th>'+e(human(v.alternative))+'</th><th>Change</th><th>Regions</th></tr></thead><tbody>'+rows+'</tbody></table></div></details>'+limitations+'</section>';
}

export function exportSections(records){
 return {schema:'leaflab_separate_study_sections_v1',pooled_leaderboard:false,
  sections:records.map(record=>({study:record.study,run_id:record.run_id,status:record.status,kind:record.kind,
   population:record.population,limitations:record.limitations,
   per_seed:(record.identity?.seeds||[]).map(seed=>exportStudy({record,filters:{seed}}))}))};
}

export function createStudies({api,main,isActive,notice}){
 const state={records:[],record:null,filters:{}};
 const render=()=>{if(!isActive())return;main.innerHTML='<section class="studies"><div class="page-heading"><div><p class="eyebrow">LEAFLAB / EVIDENCE</p><h1>Compare results</h1><p class="subtitle">Separate studies. Explicit baselines. Actual saved outcomes.</p></div><button data-study="export-sections">Export separate study sections</button></div>'+
  '<div class="study-tabs" role="group" aria-label="Study record">'+state.records.map((r,i)=>'<button data-study-index="'+i+'" aria-pressed="'+(r===state.record)+'"><strong>'+e(names[r.study])+'</strong><small>'+e(r.status)+' · '+e(r.evidence.status)+' · '+e(r.run_id)+'</small></button>').join('')+'</div>'+renderStudy(state)+'</section>';};
 async function enter(){try{const data=await api('/api/studies');state.records=data.records;state.record=state.records.find(r=>r.study==='balanced_v2')||state.records[0];state.filters={};render();}catch(error){notice(error.message,true);main.innerHTML='<section class="panel"><h1>Saved results unavailable</h1><p>No fallback results were substituted.</p></section>';}}
 main.addEventListener('change',event=>{if(!isActive())return;const key=event.target.dataset.studyFilter;if(!key)return;if(key==='comparison'){[state.filters.baseline,state.filters.alternative]=event.target.value.split('|');}else state.filters[key]=event.target.value;if(key==='seed')delete state.filters.checkpoint;render();});
 main.addEventListener('click',event=>{
  if(!isActive())return;
  const tab=event.target.closest('[data-study-index]');if(tab){state.record=state.records[Number(tab.dataset.studyIndex)];state.filters={};render();return;}
  const action=event.target.closest('[data-study]')?.dataset.study;
  if(!['export','export-sections'].includes(action)||!state.record)return;
  const data=action==='export'?exportStudy(state):exportSections(state.records);
  const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  link.download=state.record.kind==='generated'?'GENERATED-fixture-comparison.json':action==='export'?'leaflab-displayed-comparison.json':'leaflab-separate-study-sections.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),0);
 });
 return {enter,render};
}
