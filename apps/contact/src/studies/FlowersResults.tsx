import type {Navigate} from '../types';
import {validateStudies,type Arm,type Contrast,type FixedStudy,type StudiesEnvelope} from '../evidence/data';
import {TEACHING_RECIPE_NAMES} from '../demo-experience/TeachingComparison';
import {useStudySource} from './useStudySource';

const percent=(value:number)=>(value*100).toFixed(2);
const difference=(value:number)=>(value>=0?'+':'')+(value*100).toFixed(2);
const gainNames:Record<string,string>={'C-A':'Full teaching recipe','B-A':'View-matched teaching','C-B':'Relative term added'};

export function FlowersResultHeadline({study,compact=false,navigate,onTomato}:{study:FixedStudy;compact?:boolean;navigate?:Navigate;onTomato?:()=>void}){
 const p=study.populations.canonical,Heading=compact?'h2':'h1';
 return <section className={'flowers-result-headline'+(compact?' is-compact':'')} data-flowers-summary aria-label="Flowers official-test headline result">
  <div className="flowers-result-intro"><p className="eyebrow">Flowers 102 · saved official-test result</p><Heading tabIndex={-1}>{study.decisions['C-A'].directionally_supported?'Better recognition. Same compact student.':'Four teaching recipes. One saved test.'}</Heading><p>View-matched and relative teaching, evaluated on <strong>{p.images.toLocaleString('en-US')} test photographs</strong> across <strong>102 classes</strong> and <strong>3 fitted seeds</strong>.</p><span className="flowers-deployment-note">Teacher during training → student only at inference</span></div>
  <div className="flowers-result-numbers"><div className="flowers-total-gain"><span>Total gain · C−A</span><strong>{difference(p.contrasts['C-A'].mean_macro_difference)}<small>pp</small></strong><p>mean macro recall</p></div><div className="flowers-score-pair"><div><span>A · Ordinary distillation</span><strong>{percent(p.arms.A.macro_recall.mean)}<small>%</small></strong></div><span className="flowers-score-arrow" aria-hidden="true">→</span><div><span>C · Full teaching recipe</span><strong>{percent(p.arms.C.macro_recall.mean)}<small>%</small></strong></div></div></div>
  {navigate&&<div className="flowers-result-actions"><button className="primary" onClick={()=>navigate('/flowers/phases/fixed?contrast=c-a')}>See the teaching results →</button>{onTomato?<button onClick={onTomato}>Explore Tomato examples ↓</button>:<button onClick={()=>navigate('/flowers/live')}>Explore the Flowers bench →</button>}</div>}
  <p className="flowers-result-scope">Three-seed means, not an ensemble. Flowers is separate from Tomato. {p.contrasts['C-D'].macro_interval.bounds[0]<=0&&p.contrasts['C-D'].macro_interval.bounds[1]>=0?'Pairing mechanism remains unresolved.':'Read the separate pairing-control result.'}</p>
 </section>;
}

export function FlowersRecipeResults({study}:{study:FixedStudy}){
 const p=study.populations.canonical;
 return <section className="flowers-recipe-results" data-achievement-endpoints aria-label="All four final-test recipe means">
  <header><h3>Four recipes. The same student at inference.</h3><p>Final-test macro recall · three-seed means · shared 0–100% scale</p></header>
  <div className="flowers-recipe-result-grid">{(['A','B','C','D'] as Arm[]).map(arm=>{const value=p.arms[arm].macro_recall.mean;return <article key={arm} data-achievement-arm={arm} data-value={value*100} data-result-best={arm==='C'||undefined}><div><span>{arm}</span><h4>{TEACHING_RECIPE_NAMES[arm]}</h4></div><strong title={(value*100).toFixed(6)+'%'}>{percent(value)}<small>%</small></strong><div className="flowers-endpoint-track" aria-hidden="true"><i style={{width:value*100+'%'}}/></div></article>;})}</div>
 </section>;
}

export function FlowersGainSummary({study,onSelect,selected}:{study:FixedStudy;onSelect?:(id:string)=>void;selected?:string}){
 const p=study.populations.canonical,control=p.contrasts['C-D'].macro_interval;
 return <section className="flowers-gain-summary" aria-label="Total gain and contributions" data-flowers-gains>
  <div className="flowers-gain-grid">{(['C-A','B-A','C-B'] as Contrast[]).map(id=>{const c=p.contrasts[id],content=<><span>{gainNames[id]} <small>{id.replace('-','−')}</small></span><strong>{difference(c.mean_macro_difference)} <small>pp</small></strong><span className="flowers-gain-interval">[{c.macro_interval.bounds.map(difference).join(', ')}] pp</span></>;return onSelect?<button key={id} type="button" data-result-contrast={id.toLowerCase()} aria-pressed={selected===id.toLowerCase()} onClick={()=>onSelect(id.toLowerCase())}>{content}</button>:<article key={id}>{content}</article>;})}</div>
  <p className="flowers-gain-qualification">Paired 98.75% basic intervals, conditional on these three fitted seeds. Relative pairing remains unresolved: C−D {difference(control.point)} pp [{control.bounds.map(difference).join(', ')}]; the interval crosses zero.</p>
 </section>;
}

export function ProjectResultsOpening({navigate,onTomato,envelope}:{navigate:Navigate;onTomato:()=>void;envelope?:StudiesEnvelope|null}){
 const source=useStudySource('/api/completed-studies',validateStudies,envelope);
 if(!source.value)return <section className="project-results-opening results-source-state" data-source-state={source.failed||envelope===null?'unavailable':'loading'}><p className="eyebrow">LeafLab · image recognition research</p><h1 tabIndex={-1}>Recognition results, ready to explore.</h1><p role="status">{source.failed||envelope===null?'The saved Flowers results are unavailable.':'Reading the saved Flowers results…'}</p>{envelope===undefined&&<button onClick={source.retry}>Check saved results</button>}<button onClick={onTomato}>Explore Tomato examples ↓</button></section>;
 const study=source.value.register.studies[1];
 return <div className="project-results-opening" data-source-version={source.value.source.sha256}><FlowersResultHeadline study={study} navigate={navigate} onTomato={onTomato}/><FlowersRecipeResults study={study}/></div>;
}
