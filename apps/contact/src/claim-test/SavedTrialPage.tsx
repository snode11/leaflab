import {useEffect,useState,useSyncExternalStore} from 'react';
import type {PageProps} from '../types';
import type {ExperimentResult} from '../experiment-studio/session';
import {nearTieDetail,scoreBinding} from '../experiment-studio/TomatoChallenge';
import {reviewLabel,TOMATO_REVIEW_LABELS,type ReviewLabel} from '../tomato-review';
import {useResultPresentation} from '../result-effects/context';
import {useBoundVisual} from '../result-effects/motion';
import {loadSavedTomatoTrials,type SavedTomatoTrials,type SavedTrialCase,type SavedTrialAttempt,type SavedComparisonId} from './saved-trials';
import type {ClaimTurnStore,ClaimTurn} from './turn';
import {CropComparisonBench} from './CropComparisonBench';
import {ModelInputInspector,inspectorBinding} from './ModelInputInspector';
import {savedTrialSelection,savedTrialPath} from './selectors';
import {publishClaimInspectorReference} from './question-selection';

type Props=PageProps&{claims:ClaimTurnStore};
type Selection={case:SavedTrialCase;comparison:SavedComparisonId;baseline:SavedTrialAttempt;selected:SavedTrialAttempt};
const comparisonName=(id:SavedComparisonId)=>id==='identity-control'?'Full-frame control':id==='earlier-crop'?'Earlier crop':'Selected crop';
const percent=(value:number,places=2)=>(100*value).toFixed(places)+'%';
// Numerical SVGs and HTML tick centres share this 400-unit affine ruler.
const scoreRulerX=(fraction:number)=>12+376*fraction;
const failure='This exact saved comparison is unavailable. No other source or result was substituted.';

/** Resolve an admitted readback only. This does not create a request or restore a session. */
export function resolveSavedTrial(data:SavedTomatoTrials,query:URLSearchParams):Selection{
 const {caseId:id,comparisonId:comparison}=savedTrialSelection(query),case_=data.cases.find(c=>c.id===id);
 const entry=case_?.comparisons.find(c=>c.id===comparison),baseline=case_?.attempts.find(a=>a.command===case_.baselineCommand&&a.role==='original');
 const selected=case_?.attempts.find(a=>a.command===entry?.command&&a.role===comparison);
 if(!case_||!entry||!baseline||!selected||selected.baselineCommand!==baseline.command)throw Error(failure);
 return {case:case_,comparison:entry.id,baseline,selected};
}
export function savedTrialSourceRef(data:SavedTomatoTrials,selection:Selection){
 return [data.source.sha256,selection.baseline.command,selection.selected.command,selection.selected.result.input.sha256].join(':');
}
function turnPath(turn:ClaimTurn,query=new URLSearchParams()){
 return savedTrialPath({...savedTrialSelection(query),caseId:turn.caseId,comparisonId:turn.comparisonId,turnId:turn.id});
}
/** Complete source admission precedes this presentation-only transition. */
export function prepareSavedTrialTurn(data:SavedTomatoTrials,claims:ClaimTurnStore,query:URLSearchParams){
 const selected=resolveSavedTrial(data,query),options=savedTrialSelection(query);
 let turn=claims.select(selected.case.id,selected.comparison,options.turnId);
 if(options.predictFirst)turn=claims.requestPrediction(turn.id);
 else if(!turn.revealed&&turn.participation!=='awaiting')turn=claims.reveal(turn.id,savedTrialSourceRef(data,selected));
 return turn;
}

/** GET-only reader plus Main's presentation owner. The live lab is a separate explicit detour. */
export function SavedTrialPage(props:Props){
 const {claims}=props,snapshot=useSyncExternalStore(claims.subscribe,claims.getSnapshot,claims.getSnapshot);
 const [data,setData]=useState<SavedTomatoTrials>(),[error,setError]=useState(''),[retry,setRetry]=useState(0),[selectionError,setSelectionError]=useState<{key:string;message:string}>();
 const queryKey=props.query.toString();
 useEffect(()=>{
  const controller=new AbortController();let active=true;setError('');setData(undefined);
  void loadSavedTomatoTrials(fetch,controller.signal).then(value=>{if(active)setData(value);}).catch(()=>{if(active)setError('Saved trial evidence could not be authenticated. No live request or substitute was used.');});
  return()=>{active=false;controller.abort();};
 },[retry]);
 useEffect(()=>{
  if(!data)return;
  try{prepareSavedTrialTurn(data,claims,new URLSearchParams(queryKey));setSelectionError(undefined);}
  catch{setSelectionError({key:queryKey,message:'The exact held case, comparison or turn is unavailable. No other turn was substituted.'});}
 },[claims,data,queryKey,snapshot.turns.length]);
 if(error)return <SavedUnavailable message={error} navigate={props.navigate} retry={()=>setRetry(n=>n+1)}/>;
 if(!data)return <section className="saved-trial-page" data-view-ready="false"><p className="eyebrow">Saved native trial · 24 October 2026</p><h1 tabIndex={-1}>Reading saved trial evidence.</h1><p role="status">Authenticating the six retained responses. This read is bounded to 15 seconds; retry keeps the same source. No model or new inference is needed.</p><button onClick={()=>props.navigate('/tomato/live')}>Return to the question</button></section>;
 if(selectionError?.key===queryKey)return <SavedUnavailable message={selectionError.message} navigate={props.navigate}/>;
 let selected:Selection;try{selected=resolveSavedTrial(data,props.query);}catch{return <SavedUnavailable message={failure} navigate={props.navigate}/>;}
 const requested=props.query.get('turn'),turn=requested?claims.get(requested):snapshot.turns.find(t=>t.caseId===selected.case.id&&t.comparisonId===selected.comparison);
 if(!turn)return <section className="saved-trial-page"><p role="status">Opening this exact saved comparison. No inference.</p></section>;
 return <SavedTrialView {...props} data={data} turn={turn}/>;
}

function SavedUnavailable({message,navigate,retry}:{message:string;navigate:PageProps['navigate'];retry?:()=>void}){
 return <section className="saved-trial-page saved-trial-unavailable"><p className="eyebrow">Saved evidence · unavailable</p><h1 tabIndex={-1}>Keep the exact source.</h1><p role="status">{message}</p>{retry&&<button onClick={retry}>Check the same saved source</button>}<button onClick={()=>navigate('/tomato/live')}>Return to the question</button></section>;
}

/** Pure admitted-data composition, also exercised without browser/runtime dependencies. */
export function SavedTrialView(props:Props&{data:SavedTomatoTrials;turn:ClaimTurn}){
 let selection:Selection;try{selection=resolveSavedTrial(props.data,props.query);}catch{return <SavedUnavailable message={failure} navigate={props.navigate}/>;}
 const {turn}=props;
 if(turn.caseId!==selection.case.id||turn.comparisonId!==selection.comparison||!props.claims.get(turn.id)||(props.query.has('turn')&&props.query.get('turn')!==turn.id))return <SavedUnavailable message="The held turn belongs to a different comparison. No response was borrowed." navigate={props.navigate}/>;
 if(turn.revealed&&turn.sourceRef!==savedTrialSourceRef(props.data,selection))return <SavedUnavailable message="The saved source does not match this revealed turn. No response was borrowed." navigate={props.navigate}/>;
 return <SelectedSavedTrial {...props} selection={selection}/>;
}

function SelectedSavedTrial(props:Props&{data:SavedTomatoTrials;turn:ClaimTurn;selection:Selection}){
 const {data,claims,turn,selection:s}=props,{store,state}=useResultPresentation(),[notice,setNotice]=useState('');
 const sourceRef=savedTrialSourceRef(data,s),binding='saved-trial:'+turn.id+':'+sourceRef,after=s.selected.result,before=s.baseline.result;
 const options=savedTrialSelection(props.query),panel=options.panel;
 const title=s.comparison==='identity-control'?'Same captured inputs, same saved outputs.':before.demo_result.prediction.label!==after.demo_result.prediction.label?'The label changed. A correction is not established.':'The closer view did not resolve this example.';
 const inputCommand=state.references[binding]===s.baseline.command?s.baseline.command:s.selected.command;
 const inspected=inputCommand===s.baseline.command?before:after;
 const branchReference=state.references[inspectorBinding(inspected)],branch=['overview','detail','fusion'].includes(branchReference)?branchReference:'fusion';
 useEffect(()=>{publishClaimInspectorReference(store,turn,inspected);},[store,turn.id,turn.sourceRef,turn.revealed,inspected]);
 useEffect(()=>props.onWorkingObject?.({id:'claim:'+turn.id,title:'Saved Tomato trial',origin:'saved',task:'tomato',population:'Two exposed cases · six saved responses · not field accuracy',selection:s.case.id+' · '+comparisonName(s.comparison)+' · '+panel+' · '+(turn.revealed?'revealed':turn.participation)+(panel==='explain'?' · '+branch:''),returnTo:turnPath(turn,props.query),source:{turnId:turn.id,sourceRef:turn.sourceRef,caseId:s.case.id,comparisonId:s.comparison,command:s.selected.command,inspectedCommand:inputCommand,viewIndex:turn.viewIndex,inspectorBinding:inspectorBinding(inspected),branch,panel}}),[turn,sourceRef,inputCommand,panel,branch,props.query.toString(),props.onWorkingObject]);
 function choose(caseId:SavedTrialCase['id'],comparison:SavedComparisonId){
  const existing=claims.getSnapshot().turns.find(t=>t.caseId===caseId&&t.comparisonId===comparison);
  props.navigate(savedTrialPath({...options,caseId,comparisonId:comparison,turnId:existing?.id}));
 }
 function change(action:()=>void){try{action();setNotice('');}catch{setNotice('This exact presentation turn is no longer available. The saved responses have not changed.');}}
 function reveal(skip=false){change(()=>{if(skip)claims.skipPrediction(turn.id);claims.reveal(turn.id,sourceRef);});}
 const participation=<><fieldset className="saved-expectation"><legend>{turn.revealed?'Optional expectation · presentation only':'What do you expect?'}</legend>{(['same','different','unsure'] as const).map((value,i)=><label key={value}><input type="radio" name={'expectation-'+turn.id} checked={turn.expectation===value} onChange={()=>change(()=>{claims.setExpectation(turn.id,value);})}/>{['Same label','Different label','Not sure'][i]}</label>)}</fieldset>{turn.revisedAfterReveal&&<p className="saved-revised">Revised after reveal · not an advance prediction.</p>}</>;
 return <section className="saved-trial-page" data-view-ready="true" data-saved-panel={panel} data-claim-turn={turn.id} data-saved-comparison={s.selected.command}>
  <div className="saved-trial-toolbar"><p className="eyebrow">Saved native trial · 24 October 2026 · no new inference</p><div role="group" aria-label="Complete two-case test set">{data.cases.map(c=><button key={c.id} aria-pressed={s.case.id===c.id} onClick={()=>choose(c.id,'crop')}>{c.id+' / '+c.alias}</button>)}</div><div role="group" aria-label="Recorded comparison">{s.case.comparisons.map(c=><button key={c.id} aria-pressed={s.comparison===c.id} onClick={()=>choose(s.case.id,c.id)}>{comparisonName(c.id)}</button>)}</div><div className="saved-panel-choice" role="group" aria-label="Saved evidence panel">{(['compare','explain'] as const).map(value=><button key={value} aria-pressed={panel===value} onClick={()=>props.navigate(savedTrialPath({...options,turnId:turn.id,panel:value}))}>{value==='compare'?'Compare':'Explain'}</button>)}</div></div>
  <div className="saved-trial-bench">
   <CropComparisonBench caseData={s.case} comparison={s.comparison} selected={s.selected} revealed={turn.revealed} onChoose={comparison=>choose(s.case.id,comparison)}/>
   <div className="saved-trial-reading">
    <header className="review-question"><p className="eyebrow">Same frozen specialist · Saved native trial</p><h1 tabIndex={-1}>{!turn.revealed?'Does a closer look change the answer?':panel==='compare'?title:'How did these branches form this answer?'}</h1></header>
    {turn.revealed?(panel==='compare'?<>
     <div className="saved-trial-verdict" role="status" aria-live="polite"><p>Saved original: <strong>{reviewLabel(before.demo_result.prediction.label as ReviewLabel)}</strong> → {comparisonName(s.comparison)}: <strong>{reviewLabel(after.demo_result.prediction.label as ReviewLabel)}</strong></p><p>Scores are relative to this native trial, not the historical opening.</p></div>
     <SavedScorePlot baseline={before} selected={after} name={comparisonName(s.comparison)}/>
     <SavedQualification selection={s}/>
    </>:<><div role="group" aria-label="Choose retained response inputs" className="saved-input-choice"><span>Explain this retained response</span><button aria-pressed={inputCommand===s.baseline.command} onClick={()=>store.selectReference(binding,s.baseline.command)}>Saved original inputs</button><button aria-pressed={inputCommand===s.selected.command} onClick={()=>store.selectReference(binding,s.selected.command)}>{comparisonName(s.comparison)} inputs</button></div><ModelInputInspector key={inspected.request_id} result={inspected} viewIndex={turn.viewIndex} onView={index=>change(()=>{claims.setView(turn.id,index);})}/></>):<><p className="saved-trial-intro">Predict first is optional. Answer or skip before revealing this exact saved response. Neither action changes the model.</p>{participation}<div className="saved-reveal-actions"><button className="primary" disabled={turn.participation==='awaiting'} onClick={()=>reveal()}>Reveal saved response →</button><button onClick={()=>reveal(true)}>Skip expectation and reveal</button><small>Skipped is distinct from answering “Not sure”. No score or penalty.</small></div></>}
    {notice&&<p role="alert">{notice}</p>}
   </div>
  </div>
  {turn.revealed&&<footer className="saved-trial-consequence"><p>Whole-photo reference: <strong>{reviewLabel(s.case.reference)}</strong>. Crop reference not independently established.</p><div>{panel==='compare'?<button className="primary" onClick={()=>props.navigate(savedTrialPath({...options,turnId:turn.id,panel:'explain'}))}>Explain this answer →</button>:<button className="primary" onClick={()=>props.navigate('/tomato/public-check',{depth:true})}>Keep the failures in view →</button>}<a href="#saved-trial-source">Source details</a></div></footer>}
  {turn.revealed&&<details className="saved-participation" data-restore-key={'participation:'+turn.id}><summary>Presentation choices · {turn.participation}{turn.revisedAfterReveal?' · revised after reveal':''}</summary>{participation}<p>Not requested means no advance prediction was asked. Answered includes an explicit “Not sure”; skipped does not invent an answer. These are presentation choices, not scientific records.</p></details>}
  {!turn.revealed&&<details id="saved-trial-source" className="saved-evidence-sheet" open={store.isPanelOpen(binding,'evidence')} onToggle={e=>store.setPanel(binding,'evidence',e.currentTarget.open)}><summary>Saved source and test scope</summary><p>The six retained responses are authenticated by the read-only adapter. Reveal is a presentation choice, not an inference request. This source sheet does not expose the saved answer before reveal.</p><dl><dt>Canonical source</dt><dd><code>{data.source.path}</code></dd><dt>Source SHA-256</dt><dd><code>{data.source.sha256}</code></dd><dt>Exact case and comparison</dt><dd>{s.case.id+' / '+s.case.alias+' · '+comparisonName(s.comparison)}</dd><dt>Baseline command</dt><dd><code>{s.baseline.command}</code></dd><dt>Selected command</dt><dd><code>{s.selected.command}</code></dd></dl></details>}
  {turn.revealed&&<>
   <details id="saved-trial-source" data-restore-key={'source:'+binding} className="saved-evidence-sheet" open={store.isPanelOpen(binding,'evidence')} onToggle={e=>store.setPanel(binding,'evidence',e.currentTarget.open)} onKeyDown={e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();const nearest=(e.target as HTMLElement).closest('details');if(nearest&&nearest!==e.currentTarget){nearest.open=false;nearest.querySelector('summary')?.focus();}else{store.setPanel(binding,'evidence',false);e.currentTarget.querySelector('summary')?.focus();}}}}><summary>See actual inputs and exact evidence →</summary>
    <p>Saved readback, not a live session. All six saved responses remain accessible: E01 original/crop; E02 original/earlier crop/selected crop/full-frame control.</p>
    <div className="saved-table-scroll" role="region" aria-label="Exact saved comparison scores" tabIndex={0}><table><caption>Raw score (%) · six decimal places · no calibration implied</caption><thead><tr><th>Class</th><th>Saved original</th><th>{comparisonName(s.comparison)}</th></tr></thead><tbody>{TOMATO_REVIEW_LABELS.map((label,i)=><tr key={label}><th>{reviewLabel(label)}</th><td>{percent(before.demo_result.prediction.probabilities[i],6)}</td><td>{percent(after.demo_result.prediction.probabilities[i],6)}</td></tr>)}</tbody></table></div>
    <div className="saved-table-scroll" role="region" aria-label="All six retained response scores" tabIndex={0}><table><caption>All six saved responses · select a comparison above to inspect its exact captures</caption><thead><tr><th>Case / role / command</th>{TOMATO_REVIEW_LABELS.map(l=><th key={l}>{reviewLabel(l)}</th>)}</tr></thead><tbody>{data.cases.flatMap(c=>c.attempts.map(a=><tr key={a.command}><th>{c.id} · {a.role}<code>{a.command}</code></th>{a.result.demo_result.prediction.probabilities.map((p,i)=><td key={i}>{percent(p,6)}</td>)}</tr>))}</tbody></table></div>
    <details><summary>Exact source, request, model and runtime identities</summary><pre>{JSON.stringify({source:data.source,turn,baseline:s.baseline.command,selected:s.selected.command,original:after.original,input:{...after.input,data_base64:'[retained bytes shown above]'},model:after.demo_result.model,runtime:after.demo_result.runtime,branches:after.demo_result.branches,views:after.demo_result.views.map(({data_base64,...view})=>view)},null,2)}</pre></details>
    <div className="saved-evidence-actions"><a href="/api/tomato-review/saved-trials" download="leaflab-saved-tomato-trials.json">All six saved readbacks JSON</a><button onClick={()=>props.navigate('/tomato/challenge?case='+s.case.alias,{depth:true})}>Open separate live lab ↗</button></div>
   </details>
  </>}
  <p className="saved-trial-scope">Two exposed illustrative cases, not a field-accuracy estimate. Three closed-set disease labels; no healthy or unknown class. No treatment advice.</p>
 </section>;
}

function SavedScorePlot({baseline,selected,name}:{baseline:ExperimentResult;selected:ExperimentResult;name:string}){
 const before=baseline.demo_result.prediction.probabilities,after=selected.demo_result.prediction.probabilities,binding=scoreBinding(baseline,selected),ref=useBoundVisual<HTMLDivElement>('saved:'+binding,'score');
 return <section className="saved-score-plot" aria-label="All three raw scores on the full zero to one hundred percent scale"><p className="saved-crop-stage-label">03 / The saved answer shift</p><p className="saved-score-legend">○ Saved original · ■ {name} · full 0–100% scale</p><div ref={ref}>{TOMATO_REVIEW_LABELS.map((label,i)=>{const delta=100*(after[i]-before[i]);return <div className="saved-score-row" key={label} data-saved-score={label} tabIndex={0}><div><strong>{reviewLabel(label)}</strong><span>{percent(before[i])} → {percent(after[i])}</span></div><svg viewBox="0 0 400 28" preserveAspectRatio="none" role="img" aria-label={reviewLabel(label)+': saved original '+percent(before[i])+', '+name+' '+percent(after[i])}>{[0,.25,.5,.75,1].map(p=><line key={p} x1={scoreRulerX(p)} x2={scoreRulerX(p)} y1="0" y2="28" className="saved-score-grid"/>)}<path d={'M'+scoreRulerX(before[i])+' 14H'+scoreRulerX(after[i])} pathLength="1" data-score-connector={label}/><circle cx={scoreRulerX(before[i])} cy="14" r="5" data-fixed-endpoint="saved-original"/><rect x={scoreRulerX(after[i])-4} y="10" width="8" height="8" data-fixed-endpoint="selected"/></svg><p className="saved-score-change" data-score-change={label}><span>{delta>0?'+':''}{delta.toFixed(2)} pp</span> from the saved original</p></div>;})}</div><div className="saved-score-axis" aria-hidden="true">{[0,25,50,75,100].map(p=><span key={p} style={{left:scoreRulerX(p/100)/400*100+'%'}}>{p}%</span>)}</div><p className="saved-score-limit">Score change, not accuracy improvement. Raw, uncalibrated model scores—not certainty.</p></section>;
}

function SavedQualification({selection:s}:{selection:Selection}){
 const tie=nearTieDetail(s.selected.result),before=s.baseline.result.demo_result,after=s.selected.result.demo_result;
 const {store}=useResultPresentation(),binding='saved-near-tie:'+scoreBinding(s.baseline.result,s.selected.result),open=store.isPanelOpen(binding,'zoom'),ref=useBoundVisual<HTMLDivElement>(open?binding:'','panel');
 const identical=JSON.stringify(before.prediction)===JSON.stringify(after.prediction)&&JSON.stringify(before.branches)===JSON.stringify(after.branches)&&before.views.length===10&&after.views.length===10&&before.views.every((v,i)=>v.rgb_sha256===after.views[i].rgb_sha256);
 return <aside className="saved-result-qualification">{tie&&<><p>Near tie: {reviewLabel(TOMATO_REVIEW_LABELS[tie.indices[0]])} leads {reviewLabel(TOMATO_REVIEW_LABELS[tie.indices[1]])} by <strong>{tie.gapPp.toFixed(5)} pp</strong>. Not a demonstrated correction.</p><details open={open} onToggle={e=>store.setPanel(binding,'zoom',e.currentTarget.open)}><summary>Inspect the near tie →</summary><div ref={ref} data-saved-near-tie><p>Same scores · explicit {tie.domain[0].toFixed(2)}–{tie.domain[1].toFixed(2)}% zoom. The full 0–100% comparison remains above.</p>{tie.indices.map(index=>{const p=after.prediction.probabilities[index],x=scoreRulerX((p*100-tie.domain[0])/(tie.domain[1]-tie.domain[0]));return <div className="saved-tie-row" key={index}><span>{reviewLabel(TOMATO_REVIEW_LABELS[index])} · {percent(p,6)}</span><svg viewBox="0 0 400 25" preserveAspectRatio="none" aria-hidden="true"><line x1={scoreRulerX(0)} x2={scoreRulerX(1)} y1="12" y2="12"/><line className="saved-tie-mid" x1={scoreRulerX(.5)} x2={scoreRulerX(.5)} y1="0" y2="25"/><circle cx={x} cy="12" r="4"/></svg></div>;})}<div className="saved-score-axis">{[0,.5,1].map(p=><span key={p} style={{left:scoreRulerX(p)/400*100+'%'}}>{(tie.domain[0]+p*(tie.domain[1]-tie.domain[0])).toFixed(2)}%</span>)}</div></div></details></>}{s.comparison==='identity-control'&&<p>{identical?'Ten RGB capture hashes and outputs match the saved original; encoded input files differ.':'This control does not establish identical processing.'} This checks this returned path, not background independence.</p>}</aside>;
}

