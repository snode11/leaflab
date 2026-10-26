import type {FixedStudy,Arm,EffectRow} from '../evidence/data';
import {EffectPlot} from '../evidence/components';
import {useBoundVisual} from '../result-effects/motion';
import {TeachingContrastSelector,TeachingRecordBalance,teachingComparison,type TeachingOutcome} from './TeachingComparison';

const names:Record<Arm,string>={A:'Ordinary distillation',B:'View-matched teaching',C:'Relative transfer',D:'Disrupted relative pairing'};
const recipes:Record<Arm,{formula:string;meaning:string}>={
 A:{formula:'A = G',meaning:'Teacher-output distillation: the ordinary global-target reference.'},
 B:{formula:'B = G + 0.25V',meaning:'Add corresponding-view supervision: match the teacher target to the student view.'},
 C:{formula:'C = G + 0.25V + 0.10R',meaning:'Add relative overview-to-detail transfer beyond the matched-view recipe.'},
 D:{formula:'V stays matched',meaning:'Keep C’s objective; disrupt only the deterministic pairing inside R.'}
};

/** Source-owned effects are primary; endpoint percentages are a different instrument. */
export function TeachingAchievement({study,sourceBinding,restoreFocus=false,onInspectControl,onInspectHarm,harmPath,rows,selected='b-a',onSelect,casePaths,onInspectCases}:{study:FixedStudy;sourceBinding?:string;restoreFocus?:boolean;onInspectControl:()=>void;onInspectHarm?:()=>void;harmPath?:string;rows?:EffectRow[];selected?:string;onSelect?:(id:string)=>void;casePaths?:Record<TeachingOutcome,string>;onInspectCases?:(outcome:TeachingOutcome)=>void}){
 const p=study.populations.canonical;
 const comparison=teachingComparison(selected),primary=selected==='b-a'||selected==='c-d';
 const sourceKey=sourceBinding??JSON.stringify(p.contrasts);
 const surface=useBoundVisual<HTMLDivElement>(restoreFocus?'':`teaching-comparison:${sourceKey}:${selected}`,'emphasis');
 const effects=rows??(['B-A','C-A','C-B','C-D'] as const).map(id=>{
  const interval=p.contrasts[id].macro_interval;
  return {id:id.toLowerCase(),label:({'B-A':'View teaching · B−A','C-A':'Combined recipe · C−A','C-B':'Relative term added · C−B','C-D':'Pairing control · C−D'} as const)[id],
   point:interval.point*100,low:interval.bounds[0]*100,high:interval.bounds[1]*100,
   confidence:interval.confidence,role:'Primary 98.75% two-sided basic bootstrap',unit:'pp'};
 });
 return <section className="teaching-achievement pinned-achievement" data-teaching-achievement data-teaching-comparison={selected} data-polish-instrument="focus" aria-label="Final-test teaching achievement">
  <TeachingContrastSelector selected={selected} onSelect={onSelect}/>
  <div className="achievement-heading"><div className="claim-fold-lead">
   <div className="claim-recipe-names" aria-label="Four saved training recipe names">{(['A','B','C','D'] as Arm[]).map(arm=><article className="claim-recipe-name" data-claim-recipe={arm} data-comparison-role={arm===comparison.candidate?'candidate':arm===comparison.reference?'reference':'inactive'} aria-label={names[arm]+' ('+arm+')'+(arm===comparison.candidate?', selected candidate':arm===comparison.reference?', selected reference':'')} key={arm}><h3>{names[arm]}</h3><span aria-hidden="true">{arm}</span></article>)}</div>
   <p className="claim-training-compact" data-training-deployment>Saved completed training: <strong>vision-only DINOv2 teacher</strong> <span aria-hidden="true">→</span> <strong>Student only at inference</strong>.</p>
  </div>{selected==='b-a'&&onInspectHarm?<button className="primary" data-claim-harm={harmPath} onClick={onInspectHarm}>What did this gain cost individual cases? →</button>:selected==='c-a'?<button className="primary" data-teaching-next="c-b" disabled={!onSelect} onClick={()=>onSelect?.('c-b')}>Inspect the relative increment →</button>:<button className="primary" data-teaching-control onClick={onInspectControl}>Inspect pairing control →</button>}</div>
  <p className="claim-paired-caption">Paired macro-recall differences · primary 98.75% basic intervals · shared −1 to +6 pp scale</p>
  <div className="et-contrast-chart" data-achievement-effects ref={surface}>
   <EffectPlot rows={effects.filter(r=>(primary?['b-a','c-d']:['b-a',selected]).includes(r.id))} domain={[-1,6]} axisTicks={[-1,0,1,2,3,4,5,6]} selected={selected}
    onSelect={onSelect} presentation="teaching" title={primary?'View teaching and pairing control':'View teaching and selected contrast'} showExactTable={false}
    context="6,149 official-test photographs · 102 classes · conditional on three fitted seeds"/>
  </div>
  <TeachingRecordBalance study={study} selected={selected} paths={casePaths} onInspect={onInspectCases}/>
  <div className="claim-pairing-next"><p>C keeps intended relative pairing; D disrupts only R. Both retain matched-view supervision V. Pairing remains unresolved. Crossing zero is not equivalence.</p>{selected==='b-a'&&<button data-teaching-control onClick={onInspectControl}>Inspect pairing control →</button>}</div>
  <details className="claim-recipe-depth" data-claim-recipe-depth><summary>Full recipes, formulas, training protocol and endpoint means</summary>
   <div className="claim-recipe-intro">
    <div className="claim-recipe-grid" aria-label="Full saved recipe explanations">{(['A','B','C','D'] as Arm[]).map(arm=><article key={arm} data-claim-recipe-detail={arm}><header><span>{arm}</span><h3>{names[arm]}</h3></header><p>{recipes[arm].meaning}</p><code>{recipes[arm].formula}</code><p className="claim-recipe-score"><span>Mean macro recall</span><strong title={String(p.arms[arm].macro_recall.mean*100)+'%'}>{(p.arms[arm].macro_recall.mean*100).toFixed(4)}%</strong></p></article>)}</div>
    <section className="claim-training-deployment" data-training-deployment-detail aria-label="Full training and deployment explanation"><h3>Training → deployment</h3><p>All four recipes use the vision-only DINOv2 teacher during training.</p><div className="claim-training-lanes"><div><span>Saved training</span><strong>DINOv2 teacher → Compact student</strong></div><div><span>Deployment</span><strong>Student only at inference</strong></div></div><p>No teacher at inference. The same Compact student and ten deterministic views are retained.</p><small>12 saved fixed fits · 20 epochs · 1,700 updates each · seeds 17 / 29 / 43, not an ensemble.</small></section>
   </div>
  </details>
  <details data-achievement-endpoints className="achievement-endpoints"><summary>Four endpoint means · final-test macro recall (%)</summary>
   <p>Mean final-test <strong>macro recall</strong> across three fitted seeds. Endpoint bars have no intervals; paired uncertainty belongs to the differences above.</p>
   <div className="achievement-axis" aria-hidden="true"><span/><div>{[0,25,50,75,100].map(value=><span key={value} style={{left:value+'%'}}>{value}{value===100?'%':''}</span>)}</div><span/></div>
   {(['A','B','C','D'] as Arm[]).map(arm=>{const value=p.arms[arm].macro_recall.mean*100;return <div className={'achievement-row achievement-'+arm.toLowerCase()} data-achievement-arm={arm} data-value={value} key={arm}>
    <div><span>{arm}</span><strong>{names[arm]}</strong></div>
    <svg viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true"><rect className="achievement-track" width="100" height="6" rx=".7"/><rect className="achievement-measure" width={value} height="6" rx=".7"/></svg>
    <strong className="achievement-value" title={String(value)+'%'}>{value.toFixed(4)}%</strong>
   </div>;})}
   <p className="achievement-scope">Shared 0–100% scale. Class-balanced recall, not overall accuracy; three separate fitted models per arm, not an ensemble. No teacher is used in student inference.</p>
  </details>
 </section>;
}
