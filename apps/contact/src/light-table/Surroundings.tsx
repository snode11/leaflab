import {useEffect,useId,useLayoutEffect,useRef,useState} from 'react';
import type {ContextInput,ContextTrialData} from '../context-trial';
import {CONTEXT_CONDITIONS} from '../context-trial';
import {focusRetrySurface} from './focus';
import {DEFAULT_SURROUNDINGS,SURROUNDINGS_NAMES,loadSurroundings,requireSurroundingsData,requireSurroundingsSelection,startSurroundingsWipe,surroundingsDelta,surroundingsDeltaPosition,surroundingsNeighbour,surroundingsObservation,surroundingsOverview,surroundingsPercent,surroundingsReading,type SurroundingsData,type SurroundingsSelection} from './surroundings-data';
export {DEFAULT_SURROUNDINGS,type SurroundingsSelection} from './surroundings-data';

type Observation={title:string;detail:string;source:string};
type Props={selection:SurroundingsSelection;onChange:(next:SurroundingsSelection)=>void;onObserve:(observation:Observation)=>void;replay:number;reducedMotion:boolean};
type Specimen=SurroundingsData['cases'][number];

export function SurroundingsControls({selection,onChange,radioName}:{selection:SurroundingsSelection;onChange:Props['onChange'];radioName:string}){
 return <div className="sur-controls"><fieldset className="sur-conditions"><legend>Change the surroundings</legend>{CONTEXT_CONDITIONS.map(variant=><label key={variant} data-sur-variant={variant} data-selected={selection.variant===variant}><input type="radio" name={radioName} value={variant} checked={selection.variant===variant} onChange={()=>onChange({...selection,variant})}/><span className={'sur-swatch sur-swatch-'+variant} aria-hidden="true"/>{SURROUNDINGS_NAMES[variant]}</label>)}</fieldset><label className="sur-outline-toggle"><input type="checkbox" checked={selection.outlineVisible} onChange={event=>onChange({...selection,outlineVisible:event.currentTarget.checked})}/><span>Preserved region</span><small>Approximate outline</small></label></div>;
}

export function SurroundingsImageFailure({condition,retry}:{condition:string;retry:()=>void}){
 return <div className="sur-image-failure" role="alert"><strong>{condition} input unavailable</strong><p>No substitute image is displayed. The selected saved scores remain recorded evidence.</p><button type="button" onClick={event=>{focusRetrySurface(event.currentTarget);retry();}}>Retry exact image</button></div>;
}

function SurroundingsPhoto({item,selection,replay,reducedMotion}:{item:Specimen;selection:SurroundingsSelection;replay:number;reducedMotion:boolean}){
 const input=item.conditions[selection.variant],identity=item.id+':'+selection.variant+':'+input.input_sha256;
 const [load,setLoad]=useState<{identity:string;status:'ready'|'failed'}>(),[attempt,retry]=useState(0),[underlay,setUnderlay]=useState<ContextInput>();
 const image=useRef<HTMLImageElement>(null),lastReady=useRef<ContextInput|undefined>(undefined),lastAnimated=useRef<string|undefined>(undefined),seenReplay=useRef(replay);
 const current=useRef(identity);current.current=identity;
 const ready=load?.identity===identity&&load.status==='ready',failed=load?.identity===identity&&load.status==='failed';
 function loaded(){
  if(current.current!==identity)return;
  setUnderlay(lastReady.current);lastReady.current=input;setLoad({identity,status:'ready'});
 }
 useLayoutEffect(()=>{
  if(!ready||failed)return;
  const changed=lastAnimated.current!==identity,replayed=seenReplay.current!==replay;
  const initial=lastAnimated.current===undefined;lastAnimated.current=identity;seenReplay.current=replay;
  if((initial&&!replayed)||(!changed&&!replayed))return;
  return startSurroundingsWipe(image.current,reducedMotion);
 },[identity,ready,failed,replay,reducedMotion]);
 const region=item.preserved_region;
 return <figure className="sur-specimen"><div className="sur-specimen-caption"><span>Specimen {item.id} <small>/ 12</small></span><span>{SURROUNDINGS_NAMES[selection.variant]} input · saved</span></div><div className="sur-photo-mat"><div className="sur-photo-plane" data-selected-sha256={input.input_sha256} data-image-state={failed?'failed':ready?'ready':'loading'}>
  {!failed&&<><img className="sur-underlay" src={(underlay||item.conditions.original).image_url} alt="" aria-hidden="true"/><img ref={image} key={identity+':'+attempt} className="sur-current-image" data-sur-selected-image={item.id+':'+selection.variant} src={input.image_url} alt={'Exact saved '+SURROUNDINGS_NAMES[selection.variant]+' input, specimen '+item.id+'; '+item.display_name+' publisher reference'} onLoad={loaded} onError={()=>{if(current.current===identity)setLoad({identity,status:'failed'});}}/>
   {selection.outlineVisible&&<svg className="sur-preserved-region" data-sur-preserved-outline="approximate" data-outline-original-sha256={region.original_sha256} viewBox={'0 0 '+region.width+' '+region.height} aria-hidden="true"><polygon className="sur-outline-shadow" points={region.polygon.map(p=>p.join(',')).join(' ')} vectorEffect="non-scaling-stroke"/><polygon points={region.polygon.map(p=>p.join(',')).join(' ')} vectorEffect="non-scaling-stroke"/></svg>}
   {!ready&&<div className="sur-image-loading" role="status">Loading exact {SURROUNDINGS_NAMES[selection.variant]} image…</div>}</>}
  {failed&&<SurroundingsImageFailure condition={SURROUNDINGS_NAMES[selection.variant]} retry={()=>{setLoad(undefined);retry(n=>n+1);}}/>}
 </div></div><figcaption><span className="sur-outline-key" aria-hidden="true"/>Approximate preserved region · not a lesion mask.<small>256 × 256 recorded pixels. Adjacent surroundings can remain inside the outline.</small></figcaption></figure>;
}

export function SurroundingsReadout({value,selection,onObserve}:{value:SurroundingsData;selection:SurroundingsSelection;onObserve:Props['onObserve']}){
 const r=surroundingsReading(value,selection),condition=SURROUNDINGS_NAMES[selection.variant],referenceOnly=selection.variant==='original';
 const meaning=referenceOnly?'Reference only. Choose Light or Dark.':!r.sameLabel?'The saved label changed.':r.deltaPP===0?'Winning-class score unchanged.':'Winning-class score changed.';
 return <section className="sur-readout" aria-label="Saved surroundings scores"><p className="sur-kicker">Same frozen Compact specialist</p><div className="sur-label"><div><small>Recorded label</small><h3>{r.predictedLabel}</h3></div><span className="sur-stable-label">{referenceOnly?'Reference input':r.sameLabel?'Label stays the same':'Saved label changes'}</span></div>
  {referenceOnly?<div className="sur-score-focus sur-reference-focus" data-sur-reference-only="true"><div className="sur-original-score" data-pinned-original-score={r.originalScore}><span>Original · reference</span><strong title={String(r.originalScore*100)+'%'}>{surroundingsPercent(r.originalScore)}</strong></div><p>No changed surroundings selected.</p></div>:<div className="sur-score-focus"><div className="sur-original-score" data-pinned-original-score={r.originalScore}><span>Original · pinned</span><strong title={String(r.originalScore*100)+'%'}>{surroundingsPercent(r.originalScore)}</strong></div><span className="sur-score-arrow" aria-hidden="true">→</span><div><span>{condition} · selected</span><strong title={String(r.currentScore*100)+'%'}>{surroundingsPercent(r.currentScore)}</strong></div><p>{r.originalLabel} score <b title={'Exact change '+String(r.deltaPP)+' pp'}>{surroundingsDelta(r.deltaPP)}</b></p></div>}
  <div className="sur-score-legend">{referenceOnly?<span>Original reference · saved class scores</span>:<><span>┊ Original baseline</span><span>━ Selected input</span></>}</div>
  <ul className="sur-scores">{r.rows.map(row=><li key={row.id} data-sur-score={row.id}><div><strong>{row.label}</strong><span data-raw-score={row.value} title={'Exact saved probability '+String(row.value)}>{surroundingsPercent(row.value)}</span></div><div className="sur-score-track" aria-hidden="true"><span className={'sur-current-score'+(referenceOnly?' sur-reference-score':'')} style={{width:row.value*100+'%'}}/>{!referenceOnly&&<i className="sur-baseline-mark" style={{left:row.original*100+'%'}}/>}</div>{!referenceOnly&&<small>Original {surroundingsPercent(row.original)}<span>{surroundingsDelta(row.deltaPP)}</span></small>}</li>)}</ul>
  <p className="sur-scale"><span>0</span>Common 0–100% scale<span>100%</span></p><p className="sur-meaning" aria-live="polite" aria-atomic="true">{meaning}<small>Uncalibrated scores—not diagnostic certainty or accuracy.</small></p>
  <button className="sur-keep" data-keep-surroundings="saved" type="button" onClick={()=>onObserve(surroundingsObservation(value,selection))}>Keep this observation <span aria-hidden="true">↗</span></button>
 </section>;
}

export function SurroundingsOverview({value,selection,onChange}:{value:SurroundingsData;selection:SurroundingsSelection;onChange:Props['onChange']}){
 const overview=surroundingsOverview(value);
 return <section className="sur-delta-overview" aria-label="12 photographs, 24 Light and Dark comparisons" data-delta-domain={overview.domain.join(',')}>
  <header className="sur-overview-heading"><div><p className="sur-kicker">Source order · complete retained set</p><h3>Light and Dark, relative to Original.</h3></div><strong>{value.summary.label_flips+' label flips'}</strong></header>
  <p className="sur-overview-context">{value.summary.photos+' exposed development photographs'} · 24 comparisons, not 24 independent photos. Each change follows the score of the <strong>original winning class</strong>. No retained cases are filtered by success or effect size in this overview.</p>
  <table className="sur-overview-table"><caption>Shared symmetric scale in percentage points. Left is a lower score; right is a higher score—not better accuracy.</caption><thead><tr><th scope="col">Specimen / original class</th>{(['light','dark'] as const).map(variant=><th key={variant} scope="col">{SURROUNDINGS_NAMES[variant]}<span className="sur-overview-axis" aria-label={'Shared scale '+String(-overview.extent)+' to '+String(overview.extent)+' percentage points'}><span>{surroundingsDelta(-overview.extent)}</span><span>0</span><span>{surroundingsDelta(overview.extent)}</span></span></th>)}</tr></thead><tbody>{overview.rows.map(row=><tr key={row.caseId} data-sur-overview-case={row.caseId}><th scope="row"><span>{row.caseId}</span><small>{row.originalLabel}</small></th>{row.changes.map(change=>{
   const x=surroundingsDeltaPosition(change.deltaPP,overview.extent);
   return <td key={change.variant}><button type="button" className="sur-delta-cell" data-sur-delta={row.caseId+':'+change.variant} data-condition={change.variant} data-delta-pp={change.deltaPP} aria-pressed={selection.caseId===row.caseId&&selection.variant===change.variant} aria-label={'Select specimen '+row.caseId+', '+SURROUNDINGS_NAMES[change.variant]+': '+row.originalLabel+' score change '+String(change.deltaPP)+' percentage points'} title={'Exact change '+String(change.deltaPP)+' pp; Original '+String(change.originalScore)+' → '+String(change.currentScore)+'; input SHA-256 '+change.inputSha256} onClick={()=>onChange({...selection,caseId:row.caseId,variant:change.variant})}><svg viewBox="0 0 160 20" preserveAspectRatio="none" aria-hidden="true"><line x1="0" x2="160" y1="10" y2="10" className="sur-delta-rule"/><line data-delta-zero="0" x1="80" x2="80" y1="1" y2="19" className="sur-delta-zero"/><rect x={Math.min(80,x)} y="8" width={Math.abs(x-80)} height="4"/><circle cx={x} cy="10" r="2.5"/></svg><span>{surroundingsDelta(change.deltaPP)}</span></button></td>;
  })}</tr>)}</tbody></table>
  <p className="sur-overview-limit">A higher score is not better accuracy. These are raw, uncalibrated scores from a small, previously exposed sample—not an independent test. Showing all retained cases does not remove sample-selection bias.</p>
 </section>;
}

function CaseThumbnail({item}:{item:Specimen}){
 const [failed,setFailed]=useState(false);
 return failed?<span className="sur-thumb-missing" aria-label="Original thumbnail unavailable">—</span>:<img src={item.conditions.original.image_url} alt="" loading="lazy" onError={()=>setFailed(true)}/>;
}

export function SurroundingsView({value:raw,...props}:Props&{value:ContextTrialData}){
 const value=requireSurroundingsData(raw),selection=requireSurroundingsSelection(props.selection),r=surroundingsReading(value,selection),radioName=useId();
 return <section className="lt-surroundings" data-surroundings-case={r.item.id} data-surroundings-variant={selection.variant} data-reduced-motion={props.reducedMotion}>
  <header className="sur-heading"><p className="sur-kicker">Tomato / Optional background check</p><h2>How much do the surroundings matter?</h2><p>Compare the complete retained set, including little or no change.</p></header>
  <SurroundingsControls selection={selection} onChange={props.onChange} radioName={radioName}/>
  <div className="sur-bench"><SurroundingsPhoto key={r.item.id} item={r.item} selection={selection} replay={props.replay} reducedMotion={props.reducedMotion}/><SurroundingsReadout value={value} selection={selection} onObserve={props.onObserve}/></div>
  <div className="sur-specimen-strip"><div><h3>The complete saved set</h3><p>12 exposed development photographs · 36 saved inputs · {value.summary.label_flips} recorded label flips</p></div><div className="sur-specimens" role="group" aria-label="Twelve saved specimens">{value.cases.map(item=><button key={item.id} type="button" data-sur-case={item.id} aria-label={'Specimen '+item.id+' · '+item.display_name} aria-pressed={item.id===selection.caseId} tabIndex={item.id===selection.caseId?0:-1} onClick={()=>props.onChange({...selection,caseId:item.id})} onKeyDown={event=>{const next=surroundingsNeighbour(item.id,event.key);if(!next||event.altKey||event.ctrlKey||event.metaKey)return;event.preventDefault();props.onChange({...selection,caseId:next});event.currentTarget.parentElement?.querySelector<HTMLButtonElement>('[data-sur-case="'+next+'"]')?.focus();}}><CaseThumbnail item={item}/><span>{item.id}</span></button>)}</div></div>
  <SurroundingsOverview value={value} selection={selection} onChange={props.onChange}/>
  <footer className="sur-evidence-note"><p><strong>A bounded input-sensitivity demonstration.</strong> Previously exposed photographs and approximate manual regions—not independent field evidence. Changing a setting replays saved images and scores; it does not run a model.</p><details><summary>Exact saved input and evidence</summary><dl><dt>Source photograph</dt><dd>{r.item.image_id}</dd><dt>Recorded group / split</dt><dd>{r.item.group_id} / {r.item.split}</dd><dt>Selected input SHA-256</dt><dd>{r.input.input_sha256}</dd><dt>Outline source SHA-256</dt><dd>{value.source.outlines_sha256}</dd></dl><table><caption>Exact saved probabilities · unchanged canonical order</caption><thead><tr><th>Class</th><th>Original</th>{selection.variant!=='original'&&<th>{SURROUNDINGS_NAMES[selection.variant]} selected</th>}</tr></thead><tbody>{r.rows.map(row=><tr key={row.id}><th>{row.label}</th><td>{String(row.original)}</td>{selection.variant!=='original'&&<td>{String(row.value)}</td>}</tr>)}</tbody></table><p>Publisher reference: {r.item.display_name}. The outline is approximate and may include surrounding pixels; this is not an explanation of model attention or proof of disease reliability.</p></details></footer>
 </section>;
}

export function SurroundingsUnavailable({retry}:{retry:()=>void}){
 return <section className="lt-surroundings sur-unavailable" role="alert"><p className="sur-kicker">Surroundings / saved evidence only</p><h2>Saved surroundings unavailable.</h2><p>The source or its preserved-region geometry could not be admitted. No other image, score or outline was substituted.</p><button type="button" onClick={event=>{focusRetrySurface(event.currentTarget);retry();}}>Retry saved source</button></section>;
}

export function Surroundings(props:Props){
 const [state,setState]=useState<{value?:SurroundingsData;error:boolean}>({error:false}),[attempt,retry]=useState(0);
 let valid=true;try{requireSurroundingsSelection(props.selection);}catch{valid=false;}
 useEffect(()=>{
  if(!valid)return;
  let current=true;const controller=new AbortController();setState({error:false});
  loadSurroundings(fetch,controller.signal).then(value=>{if(current)setState({value,error:false});}).catch(()=>{if(current)setState({error:true});});
  return()=>{current=false;controller.abort();};
 },[attempt,valid]);
 if(!valid)return <section className="lt-surroundings sur-unavailable" role="alert"><h2>This exact saved selection is unavailable.</h2><p>No different specimen or condition was selected automatically.</p><button type="button" onClick={()=>props.onChange({...DEFAULT_SURROUNDINGS})}>Choose first recorded specimen · Dark</button></section>;
 if(state.value)return <SurroundingsView {...props} value={state.value}/>;
 if(state.error)return <SurroundingsUnavailable retry={()=>retry(n=>n+1)}/>;
 return <section className="lt-surroundings sur-source-loading" role="status"><p className="sur-kicker">Surroundings / saved evidence only</p><h2>Checking saved surroundings…</h2><p>Admitting the twelve recorded cases and their exact outlines. No model is running.</p></section>;
}
