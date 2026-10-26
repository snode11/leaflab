import {useState} from 'react';
import {POLICY_LABELS,SEEDS,type AdaptiveStudy,type MetricName,type Seed} from '../evidence/data';

type Policy='R'|'A'|'N'|'C';
type SeedChoice='all'|Seed;
type Mode='endpoints'|'paired';
type Props={study:AdaptiveStudy;query:URLSearchParams;onChange:(patch:Record<string,string>)=>void};
const policies:Policy[]=['R','A','N','C'];
const conditions:Record<Policy,string>={R:'random',A:'additive',N:'nested',C:'cubic'};
const explanations:Record<Policy,string>={
 R:'Random teaching choices. The reference run for each matching fitted seed.',
 A:'The saved Additive teaching-choice policy.',
 N:'The saved interaction-aware Nested teaching-choice policy.',
 C:'The saved Cubic-additive teaching-choice policy.'
};
const scoreNames:Record<MetricName,string>={macro_recall:'Macro recall',accuracy:'Accuracy'};

/** Display-only selectors. The parent owns URL navigation and scientific scope. */
export function adaptiveWorkbenchSelectors(query:URLSearchParams){
 const invalid:string[]=[];
 function pick<T extends string>(key:string,allowed:readonly T[],fallback:T):T{
  const values=query.getAll(key);
  if(!values.length)return fallback;
  if(values.length===1&&allowed.includes(values[0] as T))return values[0] as T;
  invalid.push(key);return fallback;
 }
 const mode=pick('bench_mode',['endpoints','paired'] as const,'endpoints');
 const metric=pick('bench_metric',['macro_recall','accuracy'] as const,'macro_recall');
 const seed=pick('bench_seed',['all','17','29','43'] as const,'all');
 const arm=pick('bench_arm',policies,'N');
 return {mode,metric,seed:seed==='all'?'all' as const:Number(seed) as Seed,arm,
  notice:invalid.length?'Unsupported workbench selectors: '+invalid.join(', ')+'. Using default display choices for these selectors; saved study unchanged.':undefined};
}
type Selection=ReturnType<typeof adaptiveWorkbenchSelectors>;
type Endpoint={key:string;policy:Policy;seed:Seed;runId:string|null;macro_recall:number|null;accuracy:number|null};
const finite=(value:unknown):value is number=>typeof value==='number'&&Number.isFinite(value);
const percent=(value:unknown)=>finite(value)&&value>=0&&value<=1?value*100:null;
const mean=(values:Array<number|null>)=>values.length&&values.every((value):value is number=>value!==null)?values.reduce((sum,value)=>sum+value,0)/values.length:null;
function validScope(study:AdaptiveStudy){return study.id==='flowers_adaptive'&&study.task==='flowers102'&&study.population?.images===1020&&study.population.classes===102&&study.population.split==='exposed_validation';}

/** Fixed source slots, never a best-run choice, continuation or missing-as-zero. */
export function adaptiveWorkbenchRows(study:AdaptiveStudy):Endpoint[]{
 return policies.flatMap(policy=>SEEDS.map(seed=>{
  const matches=study.runs.filter(run=>run.arm===policy&&run.seed===seed);
  const run=matches.length===1?matches[0]:null;
  const admitted=validScope(study)&&run&&run.id===`flowers_adaptive:${policy}:${seed}`&&run.condition===conditions[policy]&&run.metrics?.images===1020;
  return {key:policy+':'+seed,policy,seed,runId:admitted?run.id:null,
   macro_recall:admitted?percent(run.metrics.macro_recall):null,accuracy:admitted?percent(run.metrics.accuracy):null};
 }));
}

/** Paired seed arithmetic only: no pooling, intervals or significance re-test. */
export function adaptiveWorkbenchComparison(rows:Endpoint[],policy:Policy,metric:MetricName,seed:SeedChoice){
 const seeds=seed==='all'?SEEDS:[seed];
 const pairs=seeds.map(value=>{
  const candidate=rows.find(row=>row.policy===policy&&row.seed===value),random=rows.find(row=>row.policy==='R'&&row.seed===value);
  const score=candidate?.[metric]??null,reference=random?.[metric]??null;
  return {seed:value,runId:candidate?.runId??null,randomRunId:random?.runId??null,score,reference,
   difference:score!==null&&reference!==null?score-reference:null};
 });
 return {pairs,meanDifference:mean(pairs.map(pair=>pair.difference)),meanScore:mean(pairs.map(pair=>pair.score))};
}

function ExactValue({value,unit,signed=false}:{value:number|null;unit:'%'|'pp';signed?:boolean}){
 if(value===null)return <span className="awb-unavailable">Unavailable</span>;
 const text=(signed&&value>0?'+':'')+value.toFixed(4)+' '+unit;
 return <span className="awb-number" data-exact-value={value} title={String(value)+' '+unit} aria-label={String(value)+' '+unit}>{text}</span>;
}

function EndpointChart({rows,state,onChange}:{rows:Endpoint[];state:Selection;onChange:Props['onChange']}){
 const displayed=rows.filter(row=>state.seed==='all'||row.seed===state.seed);
 const points=displayed.map(row=>({...row,value:state.mode==='endpoints'?row[state.metric]:adaptiveWorkbenchComparison(rows,row.policy,state.metric,row.seed).pairs[0].difference}));
 const magnitude=Math.max(.5,...points.flatMap(point=>point.value===null?[]:[Math.abs(point.value)]));
 const extent=Math.ceil(magnitude*2)/2;
 const low=state.mode==='endpoints'?0:-extent,high=state.mode==='endpoints'?100:extent;
 const ticks=state.mode==='endpoints'?[0,25,50,75,100]:[-extent,-extent/2,0,extent/2,extent];
 const x=(value:number)=>130+(value-low)/(high-low)*455;
 const title=scoreNames[state.metric]+(state.mode==='endpoints'?' (%)':' difference vs Random (pp)');
 return <figure className="awb-chart">
  <figcaption><strong>{title}</strong><span>{state.mode==='endpoints'?'Shared 0–100% axis · one dot per saved run':'Paired within each seed · zero = same score'}</span></figcaption>
  <p className="awb-chart-instruction">Click a point, or focus it and press Enter or Space, to inspect that recipe and seed.</p>
  <div className="awb-chart-scroll" role="region" tabIndex={0} aria-label="Saved-run chart, horizontally scrollable on narrow screens">
  <svg viewBox="0 0 640 288" role="group" aria-label={title+'. Recipe on the vertical axis. Select a saved run to inspect its exact paired seed values.'}>
   {policies.map((policy,index)=><g key={policy} className={'awb-chart-row'+(policy===state.arm?' is-selected':'')}>
    <rect x={2} y={34+index*50} width={626} height={48} rx={4}/>
    <text x={12} y={62+index*50}>{policy} · {POLICY_LABELS[policy]}</text>
   </g>)}
   {ticks.map(tick=><g key={tick} className={tick===0&&state.mode==='paired'?'awb-grid awb-zero':'awb-grid'}><line x1={x(tick)} x2={x(tick)} y1={28} y2={239}/><text x={x(tick)} y={258} textAnchor="middle">{Number(tick.toFixed(4))}{state.mode==='endpoints'?'%':''}</text></g>)}
   <text x={12} y={18} className="awb-axis-title">Recipe</text>
   {points.map(point=>{
    const y=58+policies.indexOf(point.policy)*50+(state.seed==='all'?(SEEDS.indexOf(point.seed)-1)*10:0);
    const inspect=()=>onChange({bench_arm:point.policy,bench_seed:String(point.seed)});
    return point.value===null?<text className="awb-missing-mark" x={592} y={y+4} key={point.key} aria-label={POLICY_LABELS[point.policy]+', seed '+point.seed+': unavailable'}>n/a</text>:
     <g key={point.key} className={'awb-point awb-seed-'+point.seed} data-workbench-run={point.runId} data-run-seed={point.seed} data-value={point.value}
      role="button" tabIndex={0} aria-pressed={state.arm===point.policy&&state.seed===point.seed}
      aria-label={'Inspect '+POLICY_LABELS[point.policy]+' · Seed '+point.seed+' · '+scoreNames[state.metric]+' '+point.value+(state.mode==='endpoints'?'%':' pp vs same-seed Random')+' · '+point.runId}
      onClick={inspect} onKeyDown={event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();inspect();}}}>
      <title>{POLICY_LABELS[point.policy]+' · Seed '+point.seed+' · '+point.value+(state.mode==='endpoints'?'%':' pp vs same-seed Random')+' · '+point.runId}</title>
      <circle className="awb-point-hit" cx={x(point.value)} cy={y} r={8} aria-hidden="true"/>
      <circle className="awb-point-ring" cx={x(point.value)} cy={y} r={9} aria-hidden="true"/>
      {point.seed===17?<circle cx={x(point.value)} cy={y} r={4.5}/>:point.seed===29?<rect x={x(point.value)-4} y={y-4} width={8} height={8}/>:<path d={`M${x(point.value)} ${y-6}l5 6-5 6-5-6Z`}/>}
     </g>;
   })}
   <text className="awb-axis-title" x={358} y={282} textAnchor="middle">{title}</text>
  </svg>
  </div>
  <p className="awb-seed-key"><span>● Seed 17</span><span>■ Seed 29</span><span>◆ Seed 43</span><small>Separate fitted models, not an ensemble</small></p>
 </figure>;
}

type ViewProps={study:AdaptiveStudy;state:Selection;preview:string|null;onPreview:(policy:Policy|null)=>void;onChange:Props['onChange']};
/** Stateless surface keeps native controls and exact values directly testable. */
export function AdaptiveWorkbenchView({study,state,preview,onPreview,onChange}:ViewProps){
 if(!validScope(study))return <section className="adaptive-workbench"><h2>Saved comparison unavailable</h2><p>The 1,020-image exposed-validation study is required. No other population is substituted.</p></section>;
 const rows=adaptiveWorkbenchRows(study),selected=adaptiveWorkbenchComparison(rows,state.arm,state.metric,state.seed);
 const available=rows.filter(row=>row.macro_recall!==null&&row.accuracy!==null).length;
 const previewPolicy=policies.find(policy=>policy===preview),previewResult=previewPolicy?adaptiveWorkbenchComparison(rows,previewPolicy,state.metric,state.seed):null;
 const fixed=Object.values(study.gates.fixed_recognition),cost=study.gates.cost_recognition.nested;
 const gates=[['measurement','Measurement',study.gates.measurement.passed],['selection','Selection',study.gates.selection.passed],
  ['recognition','Fixed recognition',fixed.length===3?fixed.every(effect=>effect.passed):undefined],['cost','Matched-cost recognition',cost?.passed]] as const;
 return <section className="adaptive-workbench" data-study-id={study.id} data-workbench-view={state.mode} data-workbench-selection={state.arm} aria-label="Adaptive experiment workbench">
  <header className="awb-heading"><div><p className="awb-kicker">Saved-run comparison</p><h2>Which recipe changes the result?</h2><p>Pin a recipe. Inspect its saved score and paired difference.</p></div><p className="awb-inventory"><strong>{available===12?'12':available+' / 12'}</strong> {available===12?'saved runs':'complete endpoints'} <span>4 recipes × 3 seeds · 60 epochs</span></p></header>
  <p className="awb-scope">1,020 exposed validation photographs · 102 classes · same 60 epochs, not equal time. This is not new inference or a replay of training.</p>
  {state.notice&&<p className="awb-notice" role="status">{state.notice}</p>}
  <div className="awb-controls">
   <div role="group" aria-label="Saved-run chart mode" className="awb-mode">{(['endpoints','paired'] as Mode[]).map(mode=><button key={mode} type="button" data-workbench-mode={mode} aria-pressed={state.mode===mode} onClick={()=>onChange({bench_mode:mode})}>{mode==='endpoints'?'Endpoint scores':'Compare with Random'}</button>)}</div>
   <label>Score<select aria-label="Score" value={state.metric} onChange={event=>onChange({bench_metric:event.target.value})}><option value="macro_recall">Macro recall</option><option value="accuracy">Accuracy</option></select></label>
   <label>Fitted seed<select aria-label="Fitted seed" value={state.seed} onChange={event=>onChange({bench_seed:event.target.value})}><option value="all">All three seeds</option>{SEEDS.map(seed=><option key={seed} value={seed}>Seed {seed}</option>)}</select></label>
  </div>
  <div className="awb-recipes" role="group" aria-label="Select a saved recipe">{policies.map(policy=><button type="button" key={policy} data-workbench-policy={policy} aria-pressed={state.arm===policy}
   onPointerEnter={()=>onPreview(policy)} onPointerLeave={()=>onPreview(null)} onFocus={()=>onPreview(policy)} onBlur={()=>onPreview(null)}
   onClick={()=>{onPreview(null);onChange({bench_arm:policy});}}><span className="awb-recipe-code">{policy}</span><span><strong>{POLICY_LABELS[policy]}</strong><small>{state.arm===policy?'Selected recipe':'Inspect saved recipe'}</small></span></button>)}</div>
  <div className="awb-preview" aria-live="off">{previewPolicy&&previewResult?<><span>Preview only · {POLICY_LABELS[previewPolicy]}</span><ExactValue value={previewResult.meanDifference} unit="pp" signed/><small> vs Random · click or press Enter to select</small></>:<span>Hover or focus a recipe to preview. Click or press Enter to pin its comparison.</span>}</div>
  <div className="awb-main"><EndpointChart rows={rows} state={state} onChange={onChange}/>
   <aside className="awb-selected" aria-live="polite" aria-atomic="true" data-selected-recipe={state.arm}>
    <p className="awb-kicker">Pinned comparison · {state.seed==='all'?'all three seeds':'seed '+state.seed}</p><h3>Selected recipe: {POLICY_LABELS[state.arm]}</h3><p>{explanations[state.arm]}</p>
    <p className="awb-headline"><ExactValue value={selected.meanDifference} unit="pp" signed/><span>{scoreNames[state.metric].toLowerCase()} vs Random</span></p>
    <p className="awb-mean-rule">{state.seed==='all'?'Equal-weight mean of three paired differences':'One paired fitted-seed difference'}. Descriptive, not a new uncertainty interval or a gate test.</p>
    <dl><div><dt>{state.seed==='all'?'Mean endpoint score':'Endpoint score'}</dt><dd><ExactValue value={selected.meanScore} unit="%"/></dd></div><div><dt>Saved condition</dt><dd><code>{conditions[state.arm]}</code></dd></div></dl>
   </aside>
  </div>
  <div className="awb-ledger" role="region" aria-label="Exact paired seed scores" tabIndex={0}><table><caption>{POLICY_LABELS[state.arm]} − Random · {scoreNames[state.metric].toLowerCase()} · exact saved pairing</caption>
   <thead><tr><th scope="col">Same seed</th><th scope="col">{POLICY_LABELS[state.arm]} (%)</th><th scope="col">Random (%)</th><th scope="col">Difference (pp)</th></tr></thead>
   <tbody>{selected.pairs.map(pair=><tr key={pair.seed} data-paired-seed={pair.seed} data-candidate-run={pair.runId??undefined} data-random-run={pair.randomRunId??undefined}><th scope="row">Seed {pair.seed}</th><td><ExactValue value={pair.score} unit="%"/></td><td><ExactValue value={pair.reference} unit="%"/></td><td><ExactValue value={pair.difference} unit="pp" signed/></td></tr>)}</tbody>
  </table></div>
  <details className="awb-source"><summary>Full saved run identities and endpoint values</summary><p>Only the 60-epoch adaptive endpoints enter this workbench. Random continuations, Bridge and official-test results are not pooled here.</p><div className="awb-ledger"><table><thead><tr><th>Run ID</th><th>Macro recall (%)</th><th>Accuracy (%)</th></tr></thead><tbody>{rows.map(row=><tr key={row.key}><th scope="row"><code>{row.runId??row.key+' · Unavailable'}</code></th><td><ExactValue value={row.macro_recall} unit="%"/></td><td><ExactValue value={row.accuracy} unit="%"/></td></tr>)}</tbody></table></div><p>Frozen endpoint rule: {study.endpoint_rule}</p></details>
  <footer className="awb-gates"><p><strong>The four frozen requirements remain separate.</strong> Selecting a favorable endpoint does not change the study’s decision.</p><ul aria-label="Four saved gate outcomes">{gates.map(([id,label,passed])=><li key={id} data-workbench-gate={id}><span>{label}</span><strong>{passed===false?'Not met':passed===true?'Passed':'Unavailable'}</strong></li>)}</ul></footer>
 </section>;
}

function WorkbenchWithPreview({study,query,onChange}:Props){
 const [preview,onPreview]=useState<Policy|null>(null);
 return <AdaptiveWorkbenchView study={study} state={adaptiveWorkbenchSelectors(query)} preview={preview} onPreview={onPreview} onChange={onChange}/>;
}

/** Source changes reset preview; URL commits preserve the native control owner. */
export function AdaptiveWorkbench(props:Props){
 const binding=JSON.stringify(props.study);
 return <WorkbenchWithPreview key={binding} {...props}/>;
}
