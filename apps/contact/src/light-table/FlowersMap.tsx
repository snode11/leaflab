import {useEffect,useLayoutEffect,useRef,useState,type CSSProperties,type KeyboardEvent} from 'react';
import {focusRetrySurface} from './focus';
import {FlowersStudyResult,FlowersRecipeStrip} from './FlowersStudyResult';
import {VisualEffectCoordinator} from '../result-effects/motion';
import {measureFlowersMap,playFlowersMapReorder,type FlowersMapSnapshot} from './flowers-map-motion';
import {FLOWERS_CLASS_LIMIT,FLOWERS_SEED_LIMIT,FLOWERS_CLASS_SOURCE,FLOWERS_CONTRASTS,FLOWERS_RECIPES,flowersClasses,flowersDirection,flowersDirections,flowersStudy,loadFlowersRecords,loadFlowersSummary,
 type FlowersClass,type FlowersContrast,type FlowersRecords,type FlowersSummary} from './flowers-data';

export type FlowersSelection={contrast:FlowersContrast;classId:number;recordId?:string;order?:'id'|'change';scrub?:number};
export const DEFAULT_FLOWERS:FlowersSelection={contrast:'b-a',classId:0};
type Props={selection:FlowersSelection;onChange:(selection:FlowersSelection)=>void;onObserve:(observation:{title:string;detail:string;source:string})=>void;replay:number;reducedMotion:boolean};
type BodyProps=Props&{summary?:FlowersSummary;records?:FlowersRecords;summaryError?:boolean;recordsError?:boolean;onRetry?:()=>void;onPrepareReorder?:(next:FlowersSelection)=>void};
const names:Record<FlowersContrast,string>={'b-a':'View teaching · B−A','c-a':'Combined recipe · C−A','c-b':'Relative addition · C−B','c-d':'Pairing control · C−D'};
const meanings:Record<FlowersContrast,string>={
 'b-a':'View-matched teaching improved this completed study’s average recall; it did not help every class.',
 'c-a':'The combined recipe improved whole-study recall; this contrast does not isolate the relative-view term.',
 'c-b':'The relative-view term added a smaller mean gain; this does not establish the pairing mechanism.',
 'c-d':'Pairing remains unresolved: the interval crosses zero. This is not evidence of equivalence.',
};
const signed=(n:number,digits=4)=>(n>0?'+':n<0?'−':'')+Math.abs(n).toFixed(digits);
const label=(contrast:FlowersContrast)=>contrast.toUpperCase().replace('-','−');
const pointX=(p:number)=>30+(p+1)/7*300;
export function validFlowersSelection(value:FlowersSelection){return value&&FLOWERS_CONTRASTS.includes(value.contrast)&&Number.isInteger(value.classId)&&value.classId>=0&&value.classId<102&&(value.recordId===undefined||typeof value.recordId==='string'&&new RegExp('^'+value.contrast+':(?:17|29|43):[1-9][0-9]{0,3}$').test(value.recordId))&&(value.order===undefined||value.order==='id'||value.order==='change')&&(value.scrub===undefined||typeof value.scrub==='number'&&Number.isFinite(value.scrub)&&value.scrub>=0&&value.scrub<=100);}
export function orderFlowersClasses(rows:readonly FlowersClass[],order:'id'|'change'='id'){
 return [...rows].sort(order==='change'?(a,b)=>b.delta-a.delta||a.id-b.id:(a,b)=>a.id-b.id);
}
export function flowersRecallEndpoints(row:FlowersClass){
 return {reference:row.seeds.reduce((sum,seed)=>sum+seed.referenceRecall,0)/row.seeds.length,candidate:row.seeds.reduce((sum,seed)=>sum+seed.candidateRecall,0)/row.seeds.length};
}
/** Only decorative recall meters consume this value; never a numeric readout. */
export function flowersVisualRecall(row:FlowersClass,scrub:number){
 const {reference,candidate}=flowersRecallEndpoints(row);
 return scrub===0?reference:scrub===100?candidate:reference+(candidate-reference)*scrub/100;
}
const classIds=Object.freeze(Array.from({length:102},(_,id)=>id));
export function flowersClassForKey(id:number,key:string,orderedIds:readonly number[]=classIds){
 const index=orderedIds.indexOf(id);if(index<0)return id;
 let next=index;
 if(key==='Home')next=0;else if(key==='End')next=101;
 else if(key==='ArrowRight')next=(index+1)%102;else if(key==='ArrowLeft')next=(index+101)%102;
 else if(key==='ArrowDown')next=index+12<102?index+12:index%12;
 else if(key==='ArrowUp')next=index>=12?index-12:96+index%12<102?96+index%12:84+index%12;
 return orderedIds[next];
}
/** Emphasize selected evidence, never interpolate a scientific value or position. */
export function emphasizeFlowersSelection(root:ParentNode|null,reducedMotion:boolean){
 if(!root||reducedMotion)return()=>{};
 const selected=root.querySelectorAll<HTMLElement>('[data-flowers-class][aria-pressed=true], [data-flowers-seed], [data-flowers-record][aria-pressed=true], [data-flowers-recipe][data-study-role=baseline], [data-flowers-recipe][data-study-role=candidate]');
 const animations=Array.from(selected).flatMap(node=>typeof node.animate==='function'?[node.animate([
  {boxShadow:'0 0 0 3px #b69ac6',backgroundColor:'#e9dfee'},
  {boxShadow:'0 0 0 0 transparent',backgroundColor:'transparent'},
 ],{duration:440,easing:'ease-out'})]:[]);
 return()=>animations.forEach(animation=>animation.cancel());
}
function classKey(event:KeyboardEvent<HTMLButtonElement>,id:number,onSelect:(id:number)=>void,orderedIds:readonly number[]){
 if(!['Home','End','ArrowRight','ArrowLeft','ArrowDown','ArrowUp'].includes(event.key))return;
 event.preventDefault();event.stopPropagation();const next=flowersClassForKey(id,event.key,orderedIds);onSelect(next);
 event.currentTarget.closest('[data-flowers-map]')?.querySelector<HTMLButtonElement>('[data-flowers-class="'+next+'"]')?.focus({preventScroll:false});
}

/** Pure, controlled view. No photograph, model request or inferred wrong class. */
export function FlowersMapBody({selection,onChange,onObserve,reducedMotion,summary,records,summaryError,recordsError,onRetry,onPrepareReorder}:BodyProps){
 if(!validFlowersSelection(selection))return <section className="lt-flowers"><h2>This Flowers selection is unavailable.</h2><p>No class or contrast was substituted.</p></section>;
 const classes=flowersClasses(selection.contrast),row=classes[selection.classId],counts=flowersDirections(classes),study=flowersStudy(selection.contrast),effect=summary?.[selection.contrast];
 const order=selection.order??'id',scrub=selection.scrub??100,ordered=orderFlowersClasses(classes,order),orderedIds=ordered.map(r=>r.id),endpoints=flowersRecallEndpoints(row);
 const scrubCaption=scrub===0?'Measured baseline endpoint':scrub===100?'Measured candidate endpoint':'Visual transition—not an intermediate result';
 const {recordId,...viewSelection}=selection;
 const ownRecords=records?.contrast===selection.contrast?records:undefined;
 const classRecords=ownRecords?.records.filter(r=>r.reference_class===row.id);
 const selectedRecord=classRecords?.find(r=>r.id===recordId);
 const changeClass=(classId:number)=>onChange({...viewSelection,classId});
 const changeOrder=(next:'id'|'change')=>{if(next!==order){const target={...selection,order:next};onPrepareReorder?.(target);onChange(target);}};
 const changeScrub=(next:number)=>{if(Number.isFinite(next)&&next>=0&&next<=100)onChange({...selection,scrub:next});};
 const recordConflict=Boolean(selection.recordId&&ownRecords&&!selectedRecord);
 const macroSource=summary?.[selection.contrast].source;
 const source=FLOWERS_CLASS_SOURCE+(macroSource?' · '+macroSource.path+'#'+macroSource.sha256:'')+(ownRecords?' · '+ownRecords.sources.map(s=>s.path+'#'+s.sha256).join(' · '):'');
 return <section className="lt-flowers" data-flowers-selection={selection.contrast+':'+row.id} data-reduced-motion={reducedMotion}>
  <header className="ltf-heading"><div><p className="ltf-kicker">Flowers teaching / Whole study, then class detail</p><h2>Same compact student. Different teaching.</h2><p>Same Compact architecture and ten-view prediction procedure; separately trained checkpoints. The vision-only DINOv2 teacher was used for teaching, not running in this saved demo.</p></div>
   <button type="button" data-flowers-observe disabled={Boolean(selection.recordId&&!selectedRecord)} onClick={()=>onObserve({title:label(selection.contrast)+' study · '+row.name+' detail',detail:`Whole study: ${study.referenceArm} ${study.referenceRecipe.name} ${study.referenceRecall.toFixed(6)}% → ${study.candidateArm} ${study.candidateRecipe.name} ${study.candidateRecall.toFixed(6)}%; mean macro recall ${signed(study.delta,6)} pp across 102 classes / 3 fitted seeds; ${study.corrections} corrections and ${study.regressions} regressions on 18447 seed–photograph outcomes, not independent photos. ${meanings[selection.contrast]} Class detail: ${row.name}, id ${row.id}, n=${row.support} per seed; ${signed(row.delta,6)} pp, ${row.corrections} corrections / ${row.regressions} regressions. ${flowersDirection(row)}.${selectedRecord?' Record '+selectedRecord.id+'.':''} Class effects are descriptive, not class-level significance.`,source})}>Keep study + class observation <span aria-hidden="true">↗</span></button>
  </header>
  <div className="ltf-study-header">
  <FlowersStudyResult contrast={selection.contrast} study={study} effect={effect} meaning={meanings[selection.contrast]} summaryError={summaryError}/>
  <section className="ltf-overview" aria-label="Four completed teaching contrasts">
   <div className="ltf-scale-heading"><strong>Macro recall · shared overview −1 to +6 pp</strong><span>Saved 98.75% paired basic-bootstrap intervals · conditional on three fitted seeds</span></div>
   <div className="ltf-contrasts">{FLOWERS_CONTRASTS.map(contrast=>{const effect=summary?.[contrast],pair=flowersStudy(contrast);return <button type="button" key={contrast} data-flowers-contrast={contrast} title={`${pair.referenceArm} · ${pair.referenceRecipe.name} → ${pair.candidateArm} · ${pair.candidateRecipe.name}`} aria-pressed={selection.contrast===contrast} onClick={()=>{const target={...viewSelection,contrast};if(order==='change'&&contrast!==selection.contrast)onPrepareReorder?.(target);onChange(target);}}>
    <span className="ltf-contrast-name">{names[contrast]}<small>{pair.referenceArm} {pair.referenceRecipe.short} → {pair.candidateArm} {pair.candidateRecipe.short}</small></span><strong title={effect?String(effect.point):undefined}>{effect?signed(effect.point)+' pp':summaryError?'Saved interval unavailable':'Saved interval loading'}</strong>
    {effect&&<svg viewBox="0 0 360 50" role="img" aria-label={`${label(contrast)} macro recall change ${effect.point} pp; interval ${effect.low} to ${effect.high} pp`}><line x1={pointX(-1)} x2={pointX(6)} y1="25" y2="25" className="ltf-ruler"/><line x1={pointX(0)} x2={pointX(0)} y1="10" y2="39" className="ltf-zero"/><line x1={pointX(effect.low)} x2={pointX(effect.high)} y1="25" y2="25" className="ltf-interval"/><circle cx={pointX(effect.point)} cy="25" r="4"/>{[-1,0,3,6].map(t=><text key={t} x={pointX(t)} y="48" textAnchor="middle">{t>0?'+':''}{t}</text>)}</svg>}
   </button>;})}</div>
   {selection.contrast==='c-d'&&<p className="ltf-caution">C−D crosses zero: [{summary?summary['c-d'].low.toFixed(8):'saved source pending'}, {summary?summary['c-d'].high.toFixed(8):'saved source pending'}] pp. Unresolved pairing effect—not equivalence.</p>}
   {summaryError&&<p role="status">Saved intervals could not be authenticated. No replacement interval is shown. <button type="button" onClick={event=>{focusRetrySurface(event.currentTarget);onRetry?.();}}>Retry the same source</button></p>}
  </section>
  </div>
  <FlowersRecipeStrip contrast={selection.contrast}/>
  <div className="ltf-workspace">
   <section className="ltf-map-section" aria-label="Stable 102-class effect map">
    <div className="ltf-map-heading"><div><h3>102 classes. None filtered out.</h3><p>{counts.positive} net gains · {counts.zero} no net change · {counts.negative} net losses</p></div><label>Find a class<select aria-label="Find a Flowers class" value={row.id} onChange={event=>changeClass(Number(event.currentTarget.value))}>{classes.map(r=><option key={r.id} value={r.id}>{r.id} · {r.name}</option>)}</select></label></div>
    <div className="ltf-order-controls" role="group" aria-label="Order all 102 classes"><button type="button" data-flowers-order="id" aria-pressed={order==='id'} onClick={()=>changeOrder('id')}>Class ID order</button><button type="button" data-flowers-order="change" aria-pressed={order==='change'} onClick={()=>changeOrder('change')}>Signed change · largest first</button></div>
    <p className="ltf-map-key">Signed Δpp and lower bars: measured change, common ±{FLOWERS_CLASS_LIMIT} pp magnitude; numbers rounded to 1 decimal. Lilac meters: recall 0–100%, with a fixed reference tick. 12-column arrows follow the shown order; Home/End first/last.</p>
    <div className="ltf-class-map" data-flowers-map data-flowers-columns={12} data-flowers-map-order={order} role="group" aria-label={'102 official class IDs in '+(order==='id'?'ID order':'signed-change order, largest first')+'; 12-column keyboard grid'}>{ordered.map(r=>{const measured=flowersRecallEndpoints(r);return <button type="button" key={r.id} data-flowers-class={r.id} data-sign={r.delta>0?'positive':r.delta<0?'negative':'zero'} aria-pressed={r.id===row.id} tabIndex={r.id===row.id?0:-1} aria-label={`${r.id}, ${r.name}; ${signed(r.delta)} percentage points; ${flowersDirection(r)}; ${r.support} photographs per seed; measured ${study.referenceArm} recall ${measured.reference}%, ${study.candidateArm} recall ${measured.candidate}%`} title={`${r.id} · ${r.name}\n${signed(r.delta,8)} pp; n=${r.support}\nMeasured recall: ${study.referenceArm} ${measured.reference}% → ${study.candidateArm} ${measured.candidate}%`} onClick={()=>changeClass(r.id)} onKeyDown={event=>classKey(event,r.id,changeClass,orderedIds)} style={{'--flower-magnitude':Math.abs(r.delta)/FLOWERS_CLASS_LIMIT*100+'%'} as CSSProperties}>
     <span className="ltf-cell-id">{String(r.id).padStart(2,'0')}</span><span className="ltf-cell-name">{r.name}</span><strong>{signed(r.delta,1)}</strong><span className="ltf-recall-meter" aria-hidden="true"><i data-flowers-visual-meter={r.id} style={{width:flowersVisualRecall(r,scrub)+'%'}}/><b style={{left:measured.reference+'%'}}/></span><span className="ltf-cell-magnitude" aria-hidden="true"/>
    </button>;})}</div>
    <div className="ltf-scrubber" role="group" aria-label="Before and after, visual recall meters only"><button type="button" data-flowers-scrub-endpoint={0} aria-pressed={scrub===0} onClick={()=>changeScrub(0)}>{study.referenceArm} · Before</button><label>Visual display only<input type="range" data-flowers-scrub min={0} max={100} step={1} value={scrub} aria-label="Before/after visual recall transition" aria-valuetext={scrubCaption} onChange={event=>changeScrub(event.currentTarget.valueAsNumber)}/></label><button type="button" data-flowers-scrub-endpoint={100} aria-pressed={scrub===100} onClick={()=>changeScrub(100)}>{study.candidateArm} · After</button></div>
    <p className="ltf-scrub-caption" data-flowers-scrub-caption aria-live="polite">{scrubCaption}</p><p className="ltf-map-note">Only the recall meters move between fixed measured endpoints—not training, inference or a model mixture. Numeric results, counts and intervals never interpolate.</p>
    <p className="ltf-map-note">Official test photographs are unavailable in this demo; no substitute photos. Zero means no net change—corrections and regressions can cancel. Fresh entry starts at official class 0, not a chosen gain.</p>
   </section>
   <section className="ltf-class-detail" data-flowers-detail={row.id} aria-label="Selected class and exact retained records">
    <p className="ltf-kicker">Class detail · {String(row.id).padStart(2,'0')} · {label(selection.contrast)}</p><h3>{row.name}</h3>
    <div className="ltf-class-result"><strong title={String(row.delta)}>{signed(row.delta,4)}<span> pp</span></strong><span>{flowersDirection(row)}</span></div>
    <p><b>n = {row.support}</b> photographs per seed · equal mean of 17/29/43, not {row.support*3} independent photographs.</p>
    <div className="ltf-recall-endpoints" aria-label="Measured class mean recall endpoints"><div><span>{study.referenceArm} · measured baseline</span><strong data-flowers-measured-recall={endpoints.reference} title={String(endpoints.reference)+'%'}>{endpoints.reference.toFixed(6)}%</strong></div><div><span>{study.candidateArm} · measured candidate</span><strong data-flowers-measured-recall={endpoints.candidate} title={String(endpoints.candidate)+'%'}>{endpoints.candidate.toFixed(6)}%</strong></div></div>
    <div className="ltf-selected-meter" aria-hidden="true"><i data-flowers-visual-meter="selected" style={{width:flowersVisualRecall(row,scrub)+'%'}}/><b className="ltf-reference-tick" style={{left:endpoints.reference+'%'}}/><b className="ltf-candidate-tick" style={{left:endpoints.candidate+'%'}}/></div><p className="ltf-recall-scale">Class recall 0–100% · not the signed Δ pp scale above. {scrubCaption}.</p>
    <div className="ltf-case-balance"><span><strong>{row.corrections}</strong> {row.corrections===1?'correction':'corrections'}</span><span><strong>{row.regressions}</strong> {row.regressions===1?'regression':'regressions'}</span></div>
    <SeedRows row={row} contrast={selection.contrast}/>
    <h4>Exact seed–photograph records</h4><p className="ltf-record-limit">Repeated fitted-seed outcomes, not independent photographs. No wrong predicted label or test photo is inferred.</p>
    {recordConflict&&<p role="status">The selected record does not belong to this class and contrast. No other record was substituted.</p>}
    {!ownRecords?<p role="status">{recordsError?'Exact record source unavailable. No record IDs were invented.':'Authenticating the exact correction/regression record IDs…'}{recordsError&&<button type="button" onClick={event=>{focusRetrySurface(event.currentTarget);onRetry?.();}}>Retry the same source</button>}</p>:classRecords?.length===0?<p>No retained correction or regression records for this class in this contrast.</p>:<ul className="ltf-records">{classRecords?.map(record=><li key={record.id}><button type="button" data-flowers-record={record.id} aria-pressed={selectedRecord?.id===record.id} onClick={()=>onChange({...selection,recordId:record.id})}><span data-outcome={record.outcome}>{record.outcome}</span><code>{record.id}</code><span>Seed {record.seed} · photo {record.image_id}</span></button></li>)}</ul>}
    {selectedRecord&&<p className="ltf-selected-record" data-flowers-record-detail={selectedRecord.id}>Pinned {selectedRecord.id}: reference class {selectedRecord.reference_class} ({selectedRecord.reference_name}); {selectedRecord.reference_match.baseline?'reference recipe correct → candidate wrong':'reference recipe wrong → candidate correct'}.</p>}
   </section>
  </div>
  <details className="ltf-source"><summary>Exact source, recipes and interpretation</summary><p>Class IDs and names join the official scoring labels through the retained, authenticated read-only teaching service. Class means are reconstructed from exact correct counts / class n, not rounded printed recalls. Their equal-class average must reconcile each saved macro effect.</p><p>Headline endpoints and differences are rounded independently from unrounded class-count means. Exact {label(selection.contrast)}: {String(study.referenceRecall)}% → {String(study.candidateRecall)}%; {String(study.delta)} pp.{effect?` Saved interval [${String(effect.low)}, ${String(effect.high)}] pp.`:''}</p><p>{FLOWERS_CLASS_SOURCE}</p>{ownRecords?.sources.map(s=><p key={s.path}>{s.path}<br/><code>SHA-256 {s.sha256}</code></p>)}<p>Individual class effects are descriptive; no class-level intervals or multiple-testing claims are fabricated. Interval uncertainty is conditional on the three fitted seeds. No new experiment, reliability or causal mechanism claim.</p></details>
 </section>;
}
function SeedRows({row,contrast}:{row:FlowersClass;contrast:FlowersContrast}){
 const x=(value:number)=>60+value/FLOWERS_SEED_LIMIT*55;
 const pair=flowersStudy(contrast);
 return <div className="ltf-seed-scroll"><table><caption>Three retained seed rows · aligned Δ rails share ±{FLOWERS_SEED_LIMIT} pp in all contrasts</caption><thead><tr><th>Seed</th><th>{pair.referenceArm} · {FLOWERS_RECIPES[pair.referenceArm].name}<small>Correct / n</small></th><th>{pair.candidateArm} · {FLOWERS_RECIPES[pair.candidateArm].name}<small>Correct / n</small></th><th>Δ recall pp</th><th>+ / −</th></tr></thead><tbody>{row.seeds.map(seed=><tr key={seed.seed} data-flowers-seed={seed.seed}><th>{seed.seed}</th><td>{seed.referenceCorrect} / {row.support}</td><td>{seed.candidateCorrect} / {row.support}</td><td title={String(seed.delta)}><span>{signed(seed.delta,6)}</span><svg className="ltf-seed-rail" viewBox="0 0 120 23" data-flowers-seed-rail={seed.seed} data-seed-value={seed.delta} aria-hidden="true"><line className="ltf-ruler" x1="5" x2="115" y1="12" y2="12"/><line className="ltf-zero" data-seed-zero={seed.seed} x1="60" x2="60" y1="3" y2="21"/><line className={seed.delta<0?'ltf-seed-loss':'ltf-seed-gain'} x1="60" x2={x(seed.delta)} y1="12" y2="12"/><circle cx={x(seed.delta)} cy="12" r="3"/></svg></td><td>{seed.corrections} / {seed.regressions}</td></tr>)}</tbody></table></div>;
}

export function FlowersMap(props:Props){
 const [summary,setSummary]=useState<FlowersSummary>(),[summaryError,setSummaryError]=useState(false),[recordState,setRecordState]=useState<{contrast:FlowersContrast;records?:FlowersRecords;error?:boolean}>(),[retry,setRetry]=useState(0);
 const root=useRef<HTMLDivElement>(null),cache=useRef(new Map<FlowersContrast,FlowersRecords>()),contrast=props.selection.contrast;
 const coordinator=useRef(new VisualEffectCoordinator()),stopReorder=useRef(()=>{}),pending=useRef<{first:FlowersMapSnapshot;target:string}|undefined>(undefined);
 const reorderKey=(selection:FlowersSelection)=>selection.contrast+':'+(selection.order??'id');
 function prepareReorder(next:FlowersSelection){stopReorder.current();pending.current=root.current?{first:measureFlowersMap(root.current),target:reorderKey(next)}:undefined;}
 function change(next:FlowersSelection){stopReorder.current();if(pending.current?.target!==reorderKey(next))pending.current=undefined;props.onChange(next);}
 useLayoutEffect(()=>{
  stopReorder.current();const intent=pending.current;pending.current=undefined;
  if(!root.current||!intent||intent.target!==reorderKey(props.selection))return;
  const stop=playFlowersMapReorder(root.current,intent.first,props.reducedMotion,coordinator.current,intent.target);stopReorder.current=stop;return stop;
 },[contrast,props.selection.order,props.selection.scrub,props.selection.classId,props.selection.recordId,props.replay,props.reducedMotion]);
 useEffect(()=>{const controller=new AbortController();let current=true;setSummaryError(false);
  void loadFlowersSummary({signal:controller.signal}).then(value=>{if(current)setSummary(value);}).catch(()=>{if(current)setSummaryError(true);});
  return()=>{current=false;controller.abort();};
 },[retry]);
 useEffect(()=>{if(!FLOWERS_CONTRASTS.includes(contrast))return;const cached=cache.current.get(contrast);if(cached){setRecordState({contrast,records:cached});return;}
  const controller=new AbortController();let current=true;setRecordState({contrast});
  void loadFlowersRecords(contrast,{signal:controller.signal}).then(records=>{if(current){cache.current.set(contrast,records);setRecordState({contrast,records});}}).catch(()=>{if(current)setRecordState({contrast,error:true});});
  return()=>{current=false;controller.abort();};
 },[contrast,retry]);
 useEffect(()=>{
  const reduced=props.reducedMotion||typeof window!=='undefined'&&window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  return emphasizeFlowersSelection(root.current,Boolean(reduced));
 },[contrast,props.selection.classId,props.selection.recordId,props.replay,props.reducedMotion]);
 const active=recordState?.contrast===contrast?recordState:undefined;
 return <div ref={root}><FlowersMapBody {...props} onChange={change} onPrepareReorder={prepareReorder} summary={summary} records={active?.records} summaryError={summaryError} recordsError={active?.error} onRetry={()=>{cache.current.delete(contrast);setRetry(n=>n+1);}}/></div>;
}
