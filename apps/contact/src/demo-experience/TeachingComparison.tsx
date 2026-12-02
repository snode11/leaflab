import type {Arm,Contrast,FixedStudy} from '../evidence/data';

export type TeachingContrast=Lowercase<Contrast>;
export type TeachingOutcome='correction'|'regression';
export const TEACHING_RECIPE_NAMES:Record<Arm,string>={A:'Ordinary distillation',B:'View-matched teaching',C:'Relative transfer',D:'Disrupted relative pairing'};
export const TEACHING_COMPARISONS:ReadonlyArray<{id:TeachingContrast;title:string;question:string;finding:string;limitation:string;candidate:Arm;reference:Arm}>=[
 {id:'b-a',title:'Matched views',question:'Did matched views improve the student?',finding:'View teaching helped.',limitation:'Supported under this controlled recipe, not a Tomato reliability claim.',candidate:'B',reference:'A'},
 {id:'c-a',title:'Combined recipe',question:'What did the combined recipe change?',finding:'The combined recipe helped.',limitation:'Its whole gain cannot be assigned to the relative term; compare C−B.',candidate:'C',reference:'A'},
 {id:'c-b',title:'Relative increment',question:'What did relative transfer add?',finding:'A small relative increment.',limitation:'A recipe gain does not establish the pairing mechanism; inspect the control.',candidate:'C',reference:'B'},
 {id:'c-d',title:'Pairing test',question:'Did the intended relative pairing matter?',finding:'Pairing remains unresolved.',limitation:'The interval crosses zero. This is not equivalence or proof of no mechanism.',candidate:'C',reference:'D'},
];

export function teachingComparison(id:string){
 const comparison=TEACHING_COMPARISONS.find(item=>item.id===id);
 if(!comparison)throw Error('Only the four saved teaching contrasts can be compared.');
 return comparison;
}

export function teachingContrastForKey(selected:string,key:string):TeachingContrast|null{
 const index=TEACHING_COMPARISONS.indexOf(teachingComparison(selected));
 if(key==='Home')return TEACHING_COMPARISONS[0].id;
 if(key==='End')return TEACHING_COMPARISONS[3].id;
 const direction=key==='ArrowRight'||key==='ArrowDown'?1:key==='ArrowLeft'||key==='ArrowUp'?-1:0;
 return direction?TEACHING_COMPARISONS[(index+direction+4)%4].id:null;
}

/** Controlled by the existing research URL, never a second selection store. */
export function TeachingContrastSelector({selected,onSelect}:{selected:string;onSelect?:(id:string)=>void}){
 const active=teachingComparison(selected);
 return <div className="teaching-comparison-controls">
  <div role="radiogroup" aria-label="Saved teaching comparisons" className="teaching-contrast-selector">
   {TEACHING_COMPARISONS.map(item=><button type="button" role="radio" key={item.id} data-teaching-contrast-choice={item.id} aria-checked={selected===item.id} tabIndex={selected===item.id?0:-1} disabled={!onSelect} onClick={()=>onSelect?.(item.id)} onKeyDown={event=>{const next=teachingContrastForKey(item.id,event.key);if(next&&onSelect){event.preventDefault();onSelect(next);event.currentTarget.parentElement?.querySelector<HTMLButtonElement>('[data-teaching-contrast-choice="'+next+'"]')?.focus();}}}>
    <span>{item.title}</span><strong>{item.candidate}−{item.reference}</strong>
   </button>)}
  </div>
  <div className="teaching-comparison-reading" data-teaching-interpretation={selected}><p className="teaching-comparison-question" role="status" aria-live="polite" aria-atomic="true"><strong>{active.finding}</strong> {active.limitation}</p></div>
 </div>;
}

/** Counts stay in seed–photograph units; they are not the macro-recall effect. */
export function TeachingRecordBalance({study,selected,paths,onInspect}:{study:FixedStudy;selected:string;paths?:Record<TeachingOutcome,string>;onInspect?:(outcome:TeachingOutcome)=>void}){
 const active=teachingComparison(selected),population=study.populations.canonical;
 const counts=population.contrasts[selected.toUpperCase() as Contrast].seed_photo_totals;
 const maximum=Math.max(...Object.values(population.contrasts).flatMap(row=>[row.seed_photo_totals.corrections,row.seed_photo_totals.regressions]));
 const scale=Math.max(250,Math.ceil(maximum/250)*250),format=(value:number)=>value.toLocaleString('en-US');
 return <section className="teaching-record-balance" data-teaching-record-balance={selected} aria-label={'Source-backed paired records for '+active.candidate+' minus '+active.reference}>
  <header><h3>Which decisions changed?</h3><span>{active.candidate}−{active.reference} · net {counts.net_correct>=0?'+':''}{format(counts.net_correct)} records</span></header>
  {(['correction','regression'] as const).map(outcome=>{
   const count=outcome==='correction'?counts.corrections:counts.regressions;
   const content=<><span className="teaching-record-label">{outcome==='correction'?'Corrected records':'Regressed records'}<small>{active.reference} {outcome==='correction'?'different':'matches'} → {active.candidate} {outcome==='correction'?'matches':'different'}</small></span><span className="teaching-record-track" aria-hidden="true"><i style={{width:count/scale*100+'%'}}/></span><strong>{format(count)} <span aria-hidden="true">↗</span></strong></>;
   return paths?<a key={outcome} className={'teaching-record-link is-'+outcome} data-teaching-records={outcome} data-record-count={count} href={'#'+paths[outcome]} aria-label={'Inspect all '+format(count)+' '+(outcome==='correction'?'corrected':'regressed')+' seed–photograph records for '+active.candidate+' minus '+active.reference} onClick={event=>{if(onInspect){event.preventDefault();onInspect(outcome);}}}>{content}</a>:<div key={outcome} className={'teaching-record-link is-'+outcome}>{content}</div>;
  })}
  <p>Shared count scale 0–{format(scale)}. 18,447 paired seed–photograph records on 6,149 photographs. Counts explain accuracy changes, not macro recall. Open a rail to choose an exact saved ID; final-test images remain unavailable.</p>
 </section>;
}
