import {FLOWERS_RECIPES,flowersStudy,type FlowersContrast,type FlowersEffect} from './flowers-data';
import type {Arm} from '../evidence/data';

const signed=(value:number)=>(value>0?'+':value<0?'−':'')+Math.abs(value).toFixed(2);
const recipeMeans:Record<Arm,number>={
 A:flowersStudy('b-a').referenceRecall,B:flowersStudy('b-a').candidateRecall,
 C:flowersStudy('c-a').candidateRecall,D:flowersStudy('c-d').referenceRecall,
};
const recipeNames:Record<Arm,string>={A:'Ordinary teaching',B:'View-matched teaching',C:'Matched + relative teaching',D:'Matched + scrambled pairs'};

/** Selected whole-study comparison. The selected class has no authority here. */
export function FlowersStudyResult({contrast,study,effect,meaning,summaryError}:{contrast:FlowersContrast;study:ReturnType<typeof flowersStudy>;effect?:FlowersEffect;meaning:string;summaryError?:boolean}){
 return <section className="ltf-study-comparison" data-flowers-study={contrast} data-flowers-hero={contrast} aria-label="Whole-study teaching comparison">
  <div className="ltf-study-scope"><strong>Whole-study mean macro recall</strong><span>Average recognition rate across flower classes: all 102 classes, three fitted seeds—not the selected class.</span></div>
  <div className="ltf-study-endpoints" aria-live="polite" aria-atomic="true">
   <div data-study-role="baseline"><p>Reference <b>{study.referenceArm} · {study.referenceRecipe.name}</b></p><strong title={String(study.referenceRecall)+'%'}>{study.referenceRecall.toFixed(2)}%</strong><small>{study.referenceRecipe.teaching}</small></div>
   <div data-study-role="candidate"><p>Candidate <b>{study.candidateArm} · {study.candidateRecipe.name}</b></p><strong title={String(study.candidateRecall)+'%'}>{study.candidateRecall.toFixed(2)}%</strong><small>{study.candidateRecipe.teaching}</small></div>
   <div className="ltf-study-delta"><p>{contrast.toUpperCase().replace('-','−')} · percentage-point change</p><strong data-flowers-headline-delta={study.delta} title={String(study.delta)+' pp'}>{signed(study.delta)}<span> pp</span></strong><small>{effect?`98.75% interval [${signed(effect.low)}, ${signed(effect.high)}] pp`:'Interval '+(summaryError?'unavailable':'source pending')}</small></div>
  </div>
  <p className="ltf-study-meaning">{meaning}</p>
  <p className="ltf-study-balance"><b>{study.corrections.toLocaleString('en-US')} corrections</b> and <b>{study.regressions.toLocaleString('en-US')} regressions</b> across 18,447 seed–photograph outcomes (6,149 photos × 3 seeds), not independent photographs. These counts are not the macro-recall denominator.</p>
 </section>;
}

/** Every saved recipe stays visible; selection identifies roles, not a winner. */
export function FlowersRecipeStrip({contrast}:{contrast:FlowersContrast}){
 const study=flowersStudy(contrast);
 return <section className="ltf-recipes" data-flowers-recipes aria-label="All four saved recipe results">
  <header><h3>Four recipes. Same compact student.</h3><p>Three fitted-seed means · not an ensemble · final-test macro recall · shared 0–100% scale</p></header>
  <div>{(['A','B','C','D'] as const).map(arm=>{
   const role=arm===study.referenceArm?'baseline':arm===study.candidateArm?'candidate':'inactive',value=recipeMeans[arm];
   return <article key={arm} data-flowers-recipe={arm} data-study-role={role} title={arm+' · '+FLOWERS_RECIPES[arm].name}>
    <div><span className="ltf-recipe-id">{arm}</span><span className="ltf-recipe-role">{role==='baseline'?'Reference':role==='candidate'?'Candidate':'Other recipe'}</span></div>
    <h4>{recipeNames[arm]}</h4><strong data-flowers-recipe-score={value} title={String(value)+'%'}>{value.toFixed(2)}%</strong>
    <span className="ltf-recipe-track" aria-hidden="true"><i style={{width:value+'%'}}/></span>
   </article>;
  })}</div>
 </section>;
}
