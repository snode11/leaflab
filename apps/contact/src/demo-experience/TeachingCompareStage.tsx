import {useState,type Ref} from 'react';
import {SEEDS,type FixedStudy,type Seed} from '../evidence/data';
import {EffectPlot} from '../evidence/components';
import {useBoundVisual} from '../result-effects/motion';

type SeedSelection='mean'|'17'|'29'|'43';
type Outcome='correction'|'regression';
type Props={study:FixedStudy;sourceBinding:string;selectedSeed:SeedSelection;onSelectSeed:(seed:SeedSelection)=>void;
 casePaths:Record<Outcome,string>;onInspectCase:(outcome:Outcome)=>void;selectedCase?:string;restoreFocus?:boolean};
const finite=(value:unknown):value is number=>typeof value==='number'&&Number.isFinite(value);
const percent=(value:unknown)=>finite(value)&&value>=0&&value<=1?value*100:null;
const signed=(value:number,digits=4)=>(value>0?'+':'')+value.toFixed(digits);

/** Canonical A/B endpoints only. Pair identity is not a seed–photograph record. */
export function teachingPairedRows(study:FixedStudy,sourceBinding:string){
 const population=study.populations.canonical;
 return SEEDS.map(seed=>{
  const endpoint=(arm:'A'|'B')=>{
   const matches=population.arms[arm].seeds.filter(row=>row.seed===seed);
   return matches.length===1&&matches[0].images===6149?percent(matches[0].macro_recall):null;
  };
  const ordinary=endpoint('A'),matched=endpoint('B');
  return {seed,ordinary,matched,difference:ordinary!==null&&matched!==null?matched-ordinary:null,
   binding:[sourceBinding,'flowers_fixed','canonical','macro_recall','b-a','seed',seed,ordinary??'unavailable',matched??'unavailable'].join(':')};
 });
}

function Exact({value,unit='%',difference=false}:{value:number|null;unit?:'%'|'pp';difference?:boolean}){
 return value===null?<span>Unavailable</span>:<span title={String(value)+unit} aria-label={String(value)+' '+unit}>{difference?signed(value):value.toFixed(4)}{unit}</span>;
}

type ViewProps=Props&{previewSeed:Exclude<SeedSelection,'mean'>|null;onPreview:(seed:Exclude<SeedSelection,'mean'>|null)=>void;pairRef?:Ref<HTMLDivElement>};

/** Final values remain stationary; preview and pin only link source identities. */
export function TeachingCompareStageView({study,sourceBinding,selectedSeed,onSelectSeed,casePaths,onInspectCase,selectedCase,previewSeed,onPreview,pairRef}:ViewProps){
 const population=study.populations.canonical,rows=teachingPairedRows(study,sourceBinding),interval=population.contrasts['B-A'].macro_interval;
 const a=percent(population.arms.A.macro_recall.mean),b=percent(population.arms.B.macro_recall.mean);
 const effect=[interval.point,...interval.bounds].every(finite)?{
  id:'b-a',label:'View-matched − ordinary · B−A',point:interval.point*100,low:interval.bounds[0]*100,high:interval.bounds[1]*100,
  confidence:interval.confidence,role:'Primary 98.75% two-sided basic bootstrap',unit:'pp' as const
 }:null;
 const counts=population.contrasts['B-A'].seed_photo_totals;
 const preview=rows.find(row=>String(row.seed)===previewSeed);
 const x=(value:number)=>92+(value-84)/10*492;
 const select=(seed:Seed)=>{onPreview(null);onSelectSeed(String(seed) as SeedSelection);};
 return <section className="teaching-compare-stage" data-comparison-contract="flowers-teaching" data-teaching-comparison="b-a" data-polish-instrument="focus" data-source-binding={sourceBinding} aria-label="Ordinary A versus view-matched B teaching">
  <div className="tcs-forest">
   <header className="tcs-question"><p>Did view-specific teaching improve the compact recognizer?</p><span>Saved official-test comparison</span></header>
   <div className="tcs-operands">
    <article className="tcs-operand tcs-ordinary" data-teaching-operand="A" data-endpoint-value={a??undefined}><h2><span aria-hidden="true">A</span>Ordinary distillation</h2><strong className="tcs-endpoint" title={a===null?undefined:String(a)+'%'}>{a===null?'Unavailable':a.toFixed(2)+'%'}</strong><p>Mean macro recall</p><small>3 fitted seeds · separate retained models</small></article>
    <div className="tcs-change"><strong>Training changes</strong><span>Objective + trained checkpoint</span><i aria-hidden="true"/><strong>Inference stays fixed</strong></div>
    <article className="tcs-operand tcs-matched" data-teaching-operand="B" data-endpoint-value={b??undefined}><h2><span aria-hidden="true">B</span>View-matched distillation</h2><strong className="tcs-endpoint" title={b===null?undefined:String(b)+'%'}>{b===null?'Unavailable':b.toFixed(2)+'%'}</strong><p>Mean macro recall</p><small>3 fitted seeds · separate retained models</small></article>
   </div>
   <p className="tcs-training">DINOv2 teacher · training only: ordinary global supervision versus added corresponding-view supervision.</p>
   <p className="tcs-inference" data-training-deployment><strong>Student only at inference</strong><span>Same architecture · 1 overview + 9 detail views · different trained checkpoints</span></p>
  </div>
  <p className="tcs-scope">6,149 official-test photographs · 102 classes · 3 fitted seeds · canonical population. Macro recall (%), not overall accuracy.</p>
  <div className="tcs-evidence">
   <section className="tcs-pairs" aria-label="Same-seed endpoint comparison">
    <header><h3>Follow a fitted-seed pair</h3><button type="button" aria-pressed={selectedSeed==='mean'} onClick={()=>{onPreview(null);onSelectSeed('mean');}}>All three pairs</button></header>
    <p className="tcs-pair-instruction">Hover or focus to preview; click or press Enter / Space to pin. All three pairs stay visible.</p>
    <div className="tcs-pair-preview" aria-live="off">{preview&&<span>Preview only · Seed {preview.seed} · A <Exact value={preview.ordinary}/> → B <Exact value={preview.matched}/></span>}<span>{selectedSeed==='mean'?'All three fitted-seed pairs':'Pinned seed '+selectedSeed} · aggregate unchanged</span></div>
    <div className="tcs-plot-scroll" role="region" tabIndex={0} aria-label="Paired macro-recall chart, horizontally scrollable on narrow screens" ref={pairRef}>
     <svg viewBox="0 0 620 204" role="group" aria-label="Paired macro recall (%), shared 84–94% endpoint ruler. Each connector joins the same fitted seed; not a training trajectory.">
      {[84,86,88,90,92,94].map(tick=><g className="tcs-tick" key={tick}><line x1={x(tick)} x2={x(tick)} y1={16} y2={160}/><text x={x(tick)} y={183} textAnchor="middle">{tick}%</text></g>)}
      {rows.map((row,index)=>{const y=42+index*47,pinned=selectedSeed===String(row.seed);return <g key={row.seed} data-teaching-seed-pair={row.seed} data-teaching-pair-binding={row.binding} role="button" tabIndex={0} aria-pressed={pinned}
       aria-label={'Pin seed '+row.seed+': ordinary '+(row.ordinary===null?'unavailable':row.ordinary+'%')+', view-matched '+(row.matched===null?'unavailable':row.matched+'%')}
       data-pair-preview={previewSeed===String(row.seed)||undefined} data-ordinary-value={row.ordinary??undefined} data-matched-value={row.matched??undefined}
       onPointerEnter={()=>onPreview(String(row.seed) as Exclude<SeedSelection,'mean'>)} onPointerLeave={()=>onPreview(null)} onFocus={()=>onPreview(String(row.seed) as Exclude<SeedSelection,'mean'>)} onBlur={()=>onPreview(null)}
       onClick={()=>select(row.seed)} onKeyDown={event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();select(row.seed);}}}>
        <title>{'Seed '+row.seed+' · A '+(row.ordinary===null?'Unavailable':row.ordinary+'%')+' · B '+(row.matched===null?'Unavailable':row.matched+'%')+' · '+row.binding}</title><rect className="tcs-pair-hit" x={0} y={y-23} width={610} height={44} rx={4}/><text className="tcs-seed-label" x={5} y={y+4}>Seed {row.seed}</text>
        {row.ordinary!==null&&row.matched!==null?<><line className="tcs-pair-link" x1={x(row.ordinary)} x2={x(row.matched)} y1={y} y2={y}/><circle className="tcs-a-point" cx={x(row.ordinary)} cy={y} r={4.5}/><path className="tcs-b-point" d={`M${x(row.matched)} ${y-5}l5 5-5 5-5-5Z`}/><text className="tcs-a-label" x={x(row.ordinary)} y={y-11} textAnchor="middle">{row.ordinary.toFixed(4)}</text><text className="tcs-b-label" x={x(row.matched)} y={y-11} textAnchor="middle">{row.matched.toFixed(4)}</text></>:<text x={135} y={y+4}>Unavailable · no substitute pair</text>}
       </g>;})}
      <text className="tcs-axis-label" x={338} y={203} textAnchor="middle">Macro recall (%) · fixed 84–94% ruler</text>
     </svg>
    </div>
    <p className="tcs-key"><span>○ Ordinary A</span><span>◆ View-matched B</span></p>
   </section>
   <aside className="tcs-effect" aria-label="Separate paired effect interval"><h3>View teaching helped.</h3>{effect?<><p className="tcs-effect-value">B−A <strong>{signed(effect.point)} pp</strong></p><p>98.75% basic interval [{signed(effect.low)}, {signed(effect.high)}] pp</p><EffectPlot rows={[effect]} selected="b-a" domain={[-1,6]} axisTicks={[-1,0,2,4,6]} title="Paired effect · B−A" presentation="compact" sharedAxis showExactTable={false}/></>:<p>Paired interval unavailable.</p>}<p>Saved paired bootstrap, conditional on three fitted seeds; not intervals on the endpoint means.</p><p className="tcs-counts"><strong>{counts.corrections.toLocaleString('en-US')} corrections · {counts.regressions.toLocaleString('en-US')} regressions</strong><span>Across 18,447 paired seed–photograph records; not unique photographs and not the macro-recall denominator.</span></p></aside>
  </div>
  <details className="tcs-exact-pairs" open={selectedSeed==='mean'?undefined:true} data-restore-key="teaching-paired-seed-table"><summary>Exact paired seed table · {selectedSeed==='mean'?'all three pairs':'pinned seed '+selectedSeed}</summary><div className="tcs-table-scroll"><table><caption>Same source rows as the plot. Pinning never filters the aggregate or refits a model.</caption><thead><tr><th>Fitted seed</th><th>Ordinary A (%)</th><th>View-matched B (%)</th><th>B−A (pp)</th></tr></thead><tbody>{rows.map(row=><tr key={row.seed} data-teaching-seed-row={row.seed} data-teaching-pair-binding={row.binding} aria-selected={selectedSeed===String(row.seed)} data-pair-preview={previewSeed===String(row.seed)||undefined} onPointerEnter={()=>onPreview(String(row.seed) as Exclude<SeedSelection,'mean'>)} onPointerLeave={()=>onPreview(null)}><th scope="row"><button type="button" data-teaching-seed-button={String(row.seed)} aria-pressed={selectedSeed===String(row.seed)} onClick={()=>select(row.seed)} onFocus={()=>onPreview(String(row.seed) as Exclude<SeedSelection,'mean'>)} onBlur={()=>onPreview(null)}>Seed {row.seed}</button></th><td><Exact value={row.ordinary}/></td><td><Exact value={row.matched}/></td><td><Exact value={row.difference} unit="pp" difference/></td></tr>)}</tbody></table></div><p>Three-seed endpoint means: A <Exact value={a}/> · B <Exact value={b}/>. The paired interval above belongs to the full three-seed analysis, not the selected seed.</p></details>
  <section className="tcs-cases" aria-label="Follow a paired decision"><header><h3>One benefit. One harm.</h3><p>Deterministic rule: numeric seed, then numeric image ID, separately within each outcome. These are two different photographs.</p></header><div className="tcs-case-pair">{(['correction','regression'] as const).map(outcome=>{const id=outcome==='correction'?'b-a:17:74':'b-a:17:4';return <article key={outcome} data-teaching-example-id={id} data-case-active={selectedCase===id||undefined}><h4>{outcome==='correction'?'Correction':'Regression'} · {id}</h4><div className="tcs-missing-photo">Exact photograph not attached<span>Record-only evidence · no substitute image</span></div><p>Passion flower · class 76 · seed 17. A {outcome==='correction'?'did not match':'matched'} the reference; B {outcome==='correction'?'matched':'did not match'} it.</p><a data-teaching-example={outcome} href={'#'+casePaths[outcome]} onClick={event=>{event.preventDefault();onInspectCase(outcome);}}>Inspect exact {outcome} →</a></article>;})}</div><p>A selected case does not change the aggregate, explain the mechanism, or supply a missing wrong-class score vector.</p></section>
  <details className="tcs-training-depth" data-claim-recipe-depth><summary>Training objective and shared inference contract</summary><p>Teacher-output distillation: A = G. B = G + 0.25V adds the corresponding-view teacher target. The vision-only DINOv2 teacher is used during training only; no teacher at inference.</p><p>Both students keep one overview, nine detail views and the same architecture. They are different trained checkpoints, not a live switch in one model. The supported result is the complete added-supervision recipe, not proof of its mechanism.</p></details>
 </section>;
}

function TeachingStageState(props:Props){
 const [previewSeed,onPreview]=useState<Exclude<SeedSelection,'mean'>|null>(null);
 const pairRef=useBoundVisual<HTMLDivElement>(props.restoreFocus||props.selectedSeed==='mean'?'':['teaching-pair',props.sourceBinding,'b-a',props.selectedSeed].join(':'),'emphasis');
 return <TeachingCompareStageView {...props} previewSeed={previewSeed} onPreview={onPreview} pairRef={pairRef}/>;
}

export function TeachingCompareStage(props:Props){return <TeachingStageState key={props.sourceBinding} {...props}/>;}
