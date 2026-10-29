import {useEffect,useLayoutEffect,useRef,useState,type Ref} from 'react';
import {loadSavedTomatoTrials,type SavedTomatoTrials,type SavedComparisonId} from '../claim-test/saved-trials';
import {captureOriginalBounds} from '../experiment-studio/TomatoChallenge';
import {captureStep} from '../claim-test/ModelInputInspector';
import type {ExperimentResult} from '../experiment-studio/session';
import {TOMATO_REVIEW_LABELS,reviewLabel,type ReviewLabel} from '../tomato-review';
import {DEFAULT_MICROSCOPE,resolveMicroscope,microscopeMixture,microscopePrecision,microscopeObservation,type MicroscopeSelection} from './microscope-model';
import {VisualEffectCoordinator} from '../result-effects/motion';
import {beginMicroscopeMotion,type MicroscopeMotionKind} from './microscope-motion';
import {focusRetrySurface} from './focus';
export {DEFAULT_MICROSCOPE,type MicroscopeSelection} from './microscope-model';

type Observation={title:string;detail:string;source:string};
type Props={selection:MicroscopeSelection;onChange:(next:MicroscopeSelection)=>void;onObserve:(observation:Observation)=>void;replay:number;reducedMotion:boolean};
type ImageProps={src:string;alt:string;identity:string;failed:boolean;onFail:()=>void;onRetry:()=>void;tag?:string;showRetry?:boolean};
const imageURI=(image:{mime:string;data_base64:string})=>'data:'+image.mime+';base64,'+image.data_base64;
const names:Record<SavedComparisonId,string>={crop:'Close crop','earlier-crop':'Earlier crop','identity-control':'Full-frame control'};
const percent=(value:number,digits=6)=>(value*100).toFixed(digits)+'%';

function focusBeforeRetry(button:HTMLButtonElement){
 if(button.ownerDocument.activeElement===button)button.closest('.decision-microscope')?.querySelector<HTMLButtonElement>('[data-microscope-replay]')?.focus({preventScroll:true});
}
export function MicroscopeImageFrame({src,alt,identity,failed,onFail,onRetry,tag,showRetry=true}:ImageProps){
 if(failed&&!showRetry)return <span className="mm-image-failure" role="status">Exact image unavailable. No substitute.</span>;
 return failed?<div className="mm-image-failure" role="status"><p>Exact image unavailable. No substitute.</p><button type="button" data-retry-image={identity} onClick={event=>{focusBeforeRetry(event.currentTarget);onRetry();}}>Retry exact image</button></div>:<img src={src} alt={alt} data-mm-image={tag} onError={onFail}/>;
}

type ContactProps={views:ExperimentResult['demo_result']['views'];viewIndex:number;failedIds:readonly string[];onSelect:(index:number)=>void;onFail:(id:string)=>void;onRetry:(id:string)=>void};
/** Recovery has no selection authority and is a sibling of the roving group. */
export function MicroscopeContactSheet({views,viewIndex,failedIds,onSelect,onFail,onRetry}:ContactProps){
 const failed=views.filter(view=>failedIds.includes(view.id));
 return <><div className="mm-contact-sheet" role="group" aria-label="Ten saved captures; arrow keys, Home and End select">
  {views.map(capture=><button type="button" key={capture.id} data-microscope-capture={capture.index} aria-pressed={viewIndex===capture.index} tabIndex={viewIndex===capture.index?0:-1} onClick={()=>onSelect(capture.index)} onKeyDown={event=>{if(['ArrowRight','ArrowLeft','Home','End'].includes(event.key)){event.preventDefault();const next=captureStep(capture.index,event.key);onSelect(next);event.currentTarget.parentElement?.querySelector<HTMLButtonElement>('[data-microscope-capture="'+next+'"]')?.focus();}}}>
   <MicroscopeImageFrame src={imageURI(capture)} alt={(capture.index===0?'Overview':'Detail '+capture.index)+' actual retained pixels'} identity={capture.id} tag={'capture-'+capture.index} failed={failedIds.includes(capture.id)} showRetry={false} onFail={()=>onFail(capture.id)} onRetry={()=>onRetry(capture.id)}/>
   <span>{capture.index===0?'00 · Overview':String(capture.index).padStart(2,'0')+' · Detail'}</span>
  </button>)}
 </div>{failed.length>0&&<div className="mm-thumbnail-recovery" role="group" aria-label="Exact thumbnail recovery, separate from capture selection"><p>Retry retained pixels only. The selected capture and mixture stay unchanged.</p>{failed.map(capture=><button key={capture.id} type="button" data-retry-capture={capture.id} onClick={event=>{focusBeforeRetry(event.currentTarget);onRetry(capture.id);}}>Retry exact capture {capture.index}</button>)}</div>}</>;
}
function MicroscopeImage(props:Omit<ImageProps,'failed'|'onFail'|'onRetry'>&{onFailure?:()=>void}){
 const [failed,setFailed]=useState(false);
 return <MicroscopeImageFrame {...props} failed={failed} onFail={()=>{props.onFailure?.();setFailed(true);}} onRetry={()=>setFailed(false)}/>;
}

export function MicroscopeSourceFailure({onRetry}:{onRetry:()=>void}){
 return <section className="decision-microscope"><h1>Saved microscope evidence unavailable</h1><p role="status">The exact six responses could not be authenticated. No live request or substitute was used.</p><button type="button" onClick={event=>{focusRetrySurface(event.currentTarget);onRetry();}}>Retry the same saved read</button></section>;
}

/** The complete retained set for these illustrations, never a success-filtered
 * or selection-dependent performance summary. Missing inputs stay explicit. */
function SavedTomatoOutcomes({data}:{data:SavedTomatoTrials}){
 const inputs=['original','earlier-crop','crop','identity-control'] as const;
 return <section className="mm-saved-outcomes" id="mm-all-results" tabIndex={-1} aria-label="Complete retained results for both Tomato illustrations">
  <div className="mm-saved-summary-scroll" role="region" aria-label="All six saved Tomato results" tabIndex={0}><table>
   <caption><strong>All six saved results</strong><span>Two selected illustrations—not best-case or representative performance.</span></caption>
   <thead><tr><th scope="col">Illustration / whole-photo reference</th>{inputs.map(input=><th key={input} scope="col">{input==='original'?'Original':names[input]}</th>)}</tr></thead>
   <tbody>{data.cases.map(c=><tr key={c.id}><th scope="row"><strong>{c.id} / {c.alias}</strong><span>Whole-photograph reference: {reviewLabel(c.reference)}</span></th>{inputs.map(input=>{
    const attempt=c.attempts.find(row=>row.role===input);
    return attempt?<td key={input} data-saved-result={attempt.command} data-saved-case={c.id} data-saved-input={input} title={'Saved request '+attempt.command}>{reviewLabel(attempt.result.demo_result.prediction.label as ReviewLabel)}</td>:<td key={input} className="mm-not-recorded">Not recorded</td>;
   })}</tr>)}</tbody>
  </table></div>
 </section>;
}

/** Same-class saved scores, not a comparison of different winning confidences. */
function RecordedScoreComparison({original,selected}:{original:ExperimentResult;selected:ExperimentResult}){
 const originalScores=original.demo_result.prediction.probabilities,selectedScores=selected.demo_result.prediction.probabilities;
 return <table className="mm-recorded-scores" data-recorded-score-comparison="">
  <caption>Saved class scores · not diagnostic certainty</caption>
  <thead><tr><th scope="col">Class</th><th scope="col">Original</th><th scope="col">Selected input</th><th scope="col">Δ score pp</th></tr></thead>
  <tbody>{TOMATO_REVIEW_LABELS.map((label,index)=>{
   const reference=originalScores[index]*100,candidate=selectedScores[index]*100,delta=candidate-reference;
   return <tr key={label} data-recorded-score-class={label}><th scope="row">{reviewLabel(label)}</th>
    <td data-recorded-score-role="original" data-value={reference} title={String(reference)+'%'}>{reference.toFixed(2)}%</td>
    <td data-recorded-score-role="selected" data-value={candidate} title={String(candidate)+'%'}>{candidate.toFixed(2)}%</td>
    <td data-recorded-score-role="delta" data-value={delta} title={String(delta)+' score pp'}>{delta>0?'+':delta<0?'−':''}{Math.abs(delta).toFixed(2)}</td>
   </tr>;
  })}</tbody>
 </table>;
}

/** Scores update directly from the declared hypothetical weight, never tweened. */
function MixtureScale({scores,domain=[0,100],indices=[0,1,2],precision=false,scoreWindow}:{scores:number[];domain?:[number,number];indices?:number[];precision?:boolean;scoreWindow?:[number,number]}){
 const x=(value:number)=>34+(value-domain[0])/(domain[1]-domain[0])*532,ticks=precision?[domain[0],(domain[0]+domain[1])/2,domain[1]]:[0,25,50,75,100];
 return <svg className="mm-score-scale" viewBox="0 0 600 103" role="img" aria-label={(precision?'Precision lens ':'Full range ')+domain[0].toFixed(precision?4:0)+'–'+domain[1].toFixed(precision?4:0)+'% hypothetical scores'}>
  {scoreWindow&&<rect className="mm-score-window" data-microscope-score-window="full" x={x(scoreWindow[0])} width={x(scoreWindow[1])-x(scoreWindow[0])} y={26} height={34}/>}
  <line x1={x(domain[0])} x2={x(domain[1])} y1={43} y2={43}/>
  {ticks.map(value=><g key={value} className="mm-score-tick"><line x1={x(value)} x2={x(value)} y1={35} y2={52}/><text x={x(value)} y={81} textAnchor="middle">{value.toFixed(precision?4:0)}%</text></g>)}
  {indices.map(index=>{const value=scores[index]*100;return value<domain[0]||value>domain[1]?null:<circle key={index} className={'mm-score-marker mm-class-'+index} data-hypothetical-marker={(precision?'precision:':'full:')+TOMATO_REVIEW_LABELS[index]} cx={x(value)} cy={43} r={index===0?9:index===1?6:4}><title>{reviewLabel(TOMATO_REVIEW_LABELS[index])+': '+String(value)+'% · hypothetical'}</title></circle>;})}
 </svg>;
}

type ViewProps=Props&{data:SavedTomatoTrials;rootRef?:Ref<HTMLElement>;onPrepare?:(next:MicroscopeSelection,kind:'dock'|'unfold'|'capture')=>void;onReplay?:()=>void;onImageFailure?:()=>void;failedCaptureIds?:readonly string[];onFailCapture?:(id:string)=>void;onRetryCapture?:(id:string)=>void};
export function DecisionMicroscopeView(props:ViewProps){
 const {selection:s,data,onChange,onObserve}=props;
 let resolved:ReturnType<typeof resolveMicroscope>,mix:ReturnType<typeof microscopeMixture>,lens:ReturnType<typeof microscopePrecision>;
 try{resolved=resolveMicroscope(data,s);mix=microscopeMixture(resolved.selected.result,s.overviewWeight);lens=microscopePrecision(resolved.selected.result);}
 catch{return <section className="decision-microscope"><h2>Exact saved selection unavailable</h2><p>No other result, capture or inference was substituted.</p><button onClick={()=>onChange({...DEFAULT_MICROSCOPE})}>Reset this instrument explicitly</button></section>;}
 const {caseData,baseline,selected,view}=resolved,result=selected.result,input=result.input,bounds=selected.region!,originalBounds=captureOriginalBounds(result,s.viewIndex)!;
 function change(patch:Partial<MicroscopeSelection>,kind?:'dock'|'unfold'|'capture'){
  const next={...s,...patch};if(kind)props.onPrepare?.(next,kind);onChange(next);
 }
 const inside=Boolean(lens&&s.overviewWeight>=lens.weightDomain[0]&&s.overviewWeight<=lens.weightDomain[1]);
 const winner=mix.winner?reviewLabel(mix.winner):'Tie within numerical precision';
 const originalSrc=imageURI(baseline.result.input);
 const answerChanged=baseline.result.demo_result.prediction.label!==result.demo_result.prediction.label;
 const revealed=s.revealed??true,expectation=s.expectation??'not-sure',weightingOpen=s.weightingOpen??true;
 const expectationMessage=expectation==='not-sure'?'This is the recorded outcome.':(expectation==='different')===answerChanged?'Your expectation matched this saved outcome.':'This saved outcome went the other way.';
 const resetQuestion={revealed:false,expectation:'not-sure' as const,weightingOpen:false};
 const regions=caseData.comparisons.map(choice=>({...choice,region:caseData.attempts.find(attempt=>attempt.command===choice.command)!.region!})).sort((a,b)=>(b.region[2]-b.region[0])*(b.region[3]-b.region[1])-(a.region[2]-a.region[0])*(a.region[3]-a.region[1]));
 const guide=lens?'M'+(34+lens.scoreDomain[0]/100*532)+' 0L34 26M'+(34+lens.scoreDomain[1]/100*532)+' 0L566 26':'';
 return <section className="decision-microscope" data-microscope-request={selected.command} data-microscope-input={input.sha256} data-reduce-motion={props.reducedMotion} data-saved-revealed={revealed} ref={props.rootRef}>
  <header className="mm-heading"><div><p className="mm-kicker">Tomato crops · saved Compact specialist</p><h1>Tomato crops: what changed?</h1><p>Same frozen model. Original photograph versus saved crop or full-frame control. These are saved responses, not a live run.</p></div><button type="button" data-microscope-replay onClick={props.onReplay}>Replay correspondence</button></header>
  <div className="mm-source-controls"><div role="group" aria-label="Choose a saved illustrative case">{data.cases.map(c=><button type="button" key={c.id} data-microscope-case={c.id} aria-pressed={c.id===s.caseId} onClick={()=>change({caseId:c.id,comparisonId:'crop',viewIndex:0,overviewWeight:.5,capturesOpen:false,precisionOpen:false,...resetQuestion},'dock')}>{c.id} / {c.alias}</button>)}</div><div role="group" aria-label="All recorded input choices">{caseData.comparisons.map(choice=><button type="button" key={choice.id} data-microscope-comparison={choice.id} aria-pressed={choice.id===s.comparisonId} onClick={()=>change({comparisonId:choice.id,viewIndex:0,overviewWeight:.5,precisionOpen:false,...resetQuestion},'dock')}>{names[choice.id]}</button>)}</div></div>
  <p className="mm-reference">{caseData.id} / {caseData.alias} · whole-photograph reference: {reviewLabel(caseData.reference)}. Crop ground truth is not supplied. <button type="button" className="mm-results-jump" data-microscope-action="all-results" onClick={event=>{const target=event.currentTarget.closest('.decision-microscope')?.querySelector<HTMLElement>('#mm-all-results');target?.focus({preventScroll:true});target?.scrollIntoView({block:'start',behavior:'auto'});}}>View all six saved results ↓</button></p>
  {revealed&&<div className="mm-outcome-message" role="status"><p><strong>{answerChanged?'The top label changes.':'The top label stays the same.'}</strong> {expectationMessage} {answerChanged?'A changed answer is not proof of a correction.':'A stable answer is not proof of correctness.'}</p><button type="button" data-microscope-action="replay-expectation" onClick={event=>{focusRetrySurface(event.currentTarget);change({...resetQuestion});}}>Replay the question ↺</button></div>}
  <div className="mm-workarea"><div className="mm-specimen">
   <div className="mm-source-pair">
    <figure><figcaption><div><strong>01 · Original photograph</strong><span className="mm-photo-answer" data-recorded-original-answer="">Saved answer: <b>{reviewLabel(baseline.result.demo_result.prediction.label as ReviewLabel)}</b></span></div><span>{caseData.original.width} × {caseData.original.height}</span></figcaption><div className="mm-original-plane" style={{aspectRatio:caseData.original.width+'/'+caseData.original.height}}>
     <MicroscopeImage key={caseData.original.sha256} src={originalSrc} alt={caseData.id+' exact original photograph'} identity={caseData.original.sha256} tag="original" onFailure={props.onImageFailure}/>
     <svg viewBox={'0 0 '+caseData.original.width+' '+caseData.original.height} aria-hidden="true"><rect className="mm-crop-outline" x={bounds[0]} y={bounds[1]} width={bounds[2]-bounds[0]} height={bounds[3]-bounds[1]}/>{s.capturesOpen&&<rect className="mm-capture-outline" x={originalBounds[0]} y={originalBounds[1]} width={originalBounds[2]-originalBounds[0]} height={originalBounds[3]-originalBounds[1]}/>}</svg>
     {regions.map(choice=>{const region=choice.region;return <button key={choice.command} className="mm-region-choice" aria-label={names[choice.id]+' recorded bounds '+region.join(', ')} aria-pressed={s.comparisonId===choice.id} style={{left:region[0]/caseData.original.width*100+'%',top:region[1]/caseData.original.height*100+'%',width:(region[2]-region[0])/caseData.original.width*100+'%',height:(region[3]-region[1])/caseData.original.height*100+'%'}} onClick={()=>change({comparisonId:choice.id,viewIndex:0,overviewWeight:.5,precisionOpen:false,...resetQuestion},'dock')}/>;})}
    </div></figure>
    <figure className="mm-dock"><figcaption><div><strong>02 · Exact recorded input</strong><span className="mm-photo-answer" data-recorded-selected-answer="" hidden={!revealed}>Saved answer: <b>{reviewLabel(result.demo_result.prediction.label as ReviewLabel)}</b></span>{!revealed&&<span className="mm-photo-answer">Reveal its saved response →</span>}</div><span>{input.width} × {input.height}</span></figcaption><div className="mm-input-plane" style={{aspectRatio:input.width+'/'+input.height}}>
     <MicroscopeImage key={selected.command+':input'} src={imageURI(input)} alt="Exact saved selected input, not a redrawn crop" identity={input.sha256} tag="dock" onFailure={props.onImageFailure}/>
     {s.capturesOpen&&<svg viewBox={'0 0 '+input.width+' '+input.height} aria-hidden="true"><rect className="mm-capture-outline" x={view.bounds[0]} y={view.bounds[1]} width={view.bounds[2]-view.bounds[0]} height={view.bounds[3]-view.bounds[1]}/></svg>}
    </div><p data-microscope-crop-bounds={bounds.join(',')}>Recorded crop [{bounds.join(', ')}]. No freehand region or new request.</p><button type="button" className="mm-open-captures" data-microscope-action="captures" aria-expanded={s.capturesOpen} onClick={()=>change({capturesOpen:!s.capturesOpen},'unfold')}>{s.capturesOpen?'Fold capture tray':'Unfold ten actual captures'} →</button></figure>
   </div>
   <section className="mm-capture-tray" hidden={!s.capturesOpen} aria-label="Attached tray of ten authentic captures"><header><h2>03 · One overview. Nine detail captures.</h2><p>Selecting a capture locates geometry, not attention. There are no individual-tile predictions.</p></header><div className="mm-tray-layout"><div className="mm-capture-controls"><MicroscopeContactSheet views={result.demo_result.views} viewIndex={s.viewIndex} failedIds={props.failedCaptureIds??[]} onSelect={index=>change({viewIndex:index,capturesOpen:true},'capture')} onFail={id=>props.onFailCapture?.(id)} onRetry={id=>props.onRetryCapture?.(id)}/></div><figure className="mm-selected-capture" data-selected-input-bounds={view.bounds.join(',')}><MicroscopeImage key={view.id} src={imageURI(view)} alt={'Selected actual capture '+s.viewIndex} identity={view.id} tag="selected" onFailure={props.onImageFailure}/><figcaption><strong>Capture {s.viewIndex} · 224 × 224 RGB</strong><span>Input bounds [{view.bounds.join(', ')}]</span><span>Original bounds [{originalBounds.join(', ')}]</span></figcaption></figure></div></section>
  </div><div className="mm-reading">
   <section className="mm-expectation" hidden={revealed} aria-label="Optional expectation before the saved response">
    <p className="mm-kicker">Your first call · optional</p><h2>Will the top label change?</h2>
    <p>Compare this recorded input with the original. Your choice cannot change the saved result.</p>
    <div className="mm-expectation-choices" role="group" aria-label="Your expectation">
     {(['same','different','not-sure'] as const).map(value=><button key={value} type="button" data-microscope-expectation={value} aria-pressed={expectation===value} onClick={()=>change({expectation:value})}>{value==='same'?'Same label':value==='different'?'Different label':'Not sure'}</button>)}
    </div>
    <button type="button" className="mm-reveal" data-microscope-action="reveal" onClick={event=>{focusRetrySurface(event.currentTarget);change({revealed:true},'dock');}}>Reveal saved response <span aria-hidden="true">→</span></button>
    <button type="button" className="mm-reveal-skip" data-microscope-action="reveal-without-guessing" onClick={event=>{focusRetrySurface(event.currentTarget);change({revealed:true,expectation:'not-sure'},'dock');}}>Reveal without guessing</button>
    <small>Two selected illustrations. All six saved responses remain available below.</small>
   </section>
   <aside className="mm-recorded" hidden={!revealed} data-microscope-recorded data-recorded-answer-change={answerChanged?'changed':'unchanged'} aria-label="Independently pinned recorded outputs"><p className="mm-kicker">Recorded results · never reweighted</p><div><span>Original</span><strong>{reviewLabel(baseline.result.demo_result.prediction.label as ReviewLabel)}</strong></div><div><span>{names[s.comparisonId]}</span><strong>{reviewLabel(result.demo_result.prediction.label as ReviewLabel)}</strong></div><p><strong>{answerChanged?'Answer changed—not evidence of improved diagnosis.':'Answer unchanged; that does not establish correctness.'}</strong> Saved ½ overview + ½ nine-input detail. Weighting controls do not alter these results.</p><RecordedScoreComparison original={baseline.result} selected={result}/><button type="button" className="mm-keep" data-microscope-action="observe" onClick={()=>onObserve(microscopeObservation(data,s))}>Keep observation ↗</button></aside>
   <details className="mm-mixture" hidden={!revealed} open={weightingOpen} onToggle={event=>{if(event.currentTarget.open!==weightingOpen)change({weightingOpen:event.currentTarget.open});}}>
    <summary><strong>Optional · reweight the saved branches</strong><span>Hypothetical tool, not a new model result</span></summary>
    <section className="mm-mixture-body" aria-label="Hypothetical mixture of saved scores">
    <p className="mm-kicker">Optional · hypothetical weighting</p><h2>Reweight the saved scores.</h2><p className="mm-optional-copy">This does not rerun the model. It only recalculates two saved score branches; inspect the actual captures first.</p>
    <label>Overview <output>{percent(s.overviewWeight)}</output><input type="range" aria-label="Overview weight, full range" min={0} max={100} step={.1} value={s.overviewWeight*100} onChange={event=>change({overviewWeight:Number(event.target.value)/100})}/></label>
    <div className="mm-range-labels"><span>0% · all detail</span><span>100% · all overview</span></div>
    <p className="mm-hypothetical-label" data-hypothetical-winner={mix.winner??'numerical-tie'}>Hypothetical leader: <strong>{winner}</strong></p>
    <p className="mm-full-scale">Full range · 0–100% score ruler</p><MixtureScale scores={mix.scores} scoreWindow={s.precisionOpen?lens?.scoreDomain:undefined}/>
    <div className="mm-class-key">{TOMATO_REVIEW_LABELS.map((label,index)=><span className={'mm-class-'+index} key={label}>{reviewLabel(label)} · {percent(mix.scores[index])}</span>)}</div>
    {lens?<><p className="mm-crossing">Calculated crossover: <strong title={String(lens.crossing.weight*100)+'% overview'}>≈{(lens.crossing.weight*100).toFixed(4)}% overview</strong>. This is hypothetical, not a new result.</p><div className="mm-lens-actions"><button type="button" data-microscope-action="crossover" onClick={()=>change({overviewWeight:lens!.crossing.weight})}>Set exact crossover</button><button type="button" aria-expanded={s.precisionOpen} onClick={()=>change({precisionOpen:!s.precisionOpen})}>{s.precisionOpen?'Close precision lens':'Open precision lens'}</button></div></>:<p className="mm-stable">Stable disagreement: no winning-label crossover across 0–100% overview weight. Stability does not establish correctness.</p>}
    {s.precisionOpen&&lens&&<section className="mm-precision" aria-label="Precision lens"><h3>Precision lens · same hypothetical scores</h3><p>Score window {lens.scoreDomain[0].toFixed(4)}–{lens.scoreDomain[1].toFixed(4)}%. Markers outside it are not clamped into view.</p><svg className="mm-lens-link" viewBox="0 0 600 26" preserveAspectRatio="none" aria-hidden="true"><path d={guide}/></svg><MixtureScale scores={mix.scores} domain={lens.scoreDomain} indices={lens.crossing.indices} precision/>{inside?<label>Fine overview weight<input type="range" aria-label="Overview weight, precision window" min={lens.weightDomain[0]*100} max={lens.weightDomain[1]*100} step={.000001} value={s.overviewWeight*100} onChange={event=>change({overviewWeight:Number(event.target.value)/100})}/></label>:<p>Current weight lies outside this fine-control window. Use “Set exact crossover” to return to it.</p>}<label>Exact overview weight (%)<input type="number" aria-label="Exact overview weight percent" min={0} max={100} step={.000001} value={Number((s.overviewWeight*100).toFixed(9))} onChange={event=>{const value=event.target.valueAsNumber;if(Number.isFinite(value)&&value>=0&&value<=100)change({overviewWeight:value/100});}}/></label></section>}
    <p className="mm-mixture-limit">Two saved aggregate branches—not ten tile votes. No new inference, calibration, measured accuracy or crop reference label is produced.</p>
    </section>
   </details>
  </div></div>
  <SavedTomatoOutcomes data={data}/>
  <details className="mm-evidence"><summary>Exact saved identities, branch vectors and scope</summary><p>Two exposed illustrative cases, six genuine saved responses. Three closed-set disease labels; no healthy or unknown class and no treatment advice.</p><pre>{JSON.stringify({source:data.source,case:caseData.id,comparison:s.comparisonId,baseline:baseline.command,selected:selected.command,original:result.original,input:{sha256:input.sha256,width:input.width,height:input.height},capture:{id:view.id,rgb_sha256:view.rgb_sha256,bounds:view.bounds},recorded:result.demo_result.prediction,branches:result.demo_result.branches,hypothetical:{overviewWeight:s.overviewWeight,probabilities:mix.scores}},null,2)}</pre></details>
 </section>;
}

function LoadedMicroscope(props:Props&{data:SavedTomatoTrials}){
 const root=useRef<HTMLElement>(null),engine=useRef(new VisualEffectCoordinator()),pending=useRef<{binding:string;kind:MicroscopeMotionKind}|undefined>(undefined),stop=useRef(()=>{});
 const previousReplay=useRef(props.replay),[localReplay,setLocalReplay]=useState(0),[failedCaptureIds,setFailedCaptureIds]=useState<string[]>([]);
 const binding=(selection:MicroscopeSelection)=>{const r=resolveMicroscope(props.data,selection);return r.selected.command+':'+selection.viewIndex+':'+selection.capturesOpen;};
 const prepare=(next:MicroscopeSelection,kind:MicroscopeMotionKind)=>{stop.current();try{pending.current={binding:binding(next),kind};}catch{pending.current=undefined;}};
 useLayoutEffect(()=>{
  stop.current();const intent=pending.current;pending.current=undefined;
  const replay=previousReplay.current!==props.replay;previousReplay.current=props.replay;
  if(!root.current||(!intent&&!replay))return;
  try{
   if(intent&&intent.binding!==binding(props.selection))return;
   const r=resolveMicroscope(props.data,props.selection);
   stop.current=beginMicroscopeMotion(root.current,r.baseline.result,r.selected.result,{kind:replay?'replay':intent!.kind,viewIndex:props.selection.viewIndex,capturesOpen:props.selection.capturesOpen,reducedMotion:props.reducedMotion},engine.current);
   return stop.current;
  }catch{return;}
 },[props.data,props.selection.caseId,props.selection.comparisonId,props.selection.viewIndex,props.selection.capturesOpen,props.selection.overviewWeight,props.selection.precisionOpen,props.selection.revealed,props.replay,localReplay,props.reducedMotion]);
 return <DecisionMicroscopeView {...props} rootRef={root} onPrepare={prepare} onReplay={()=>{prepare(props.selection,'replay');setLocalReplay(value=>value+1);}} onImageFailure={()=>stop.current()} failedCaptureIds={failedCaptureIds} onFailCapture={id=>{stop.current();setFailedCaptureIds(previous=>previous.includes(id)?previous:[...previous,id]);}} onRetryCapture={id=>setFailedCaptureIds(previous=>previous.filter(failed=>failed!==id))}/>;
}

export function DecisionMicroscope(props:Props){
 const [data,setData]=useState<SavedTomatoTrials>(),[error,setError]=useState(false),[retry,setRetry]=useState(0);
 useEffect(()=>{const controller=new AbortController();let active=true;setError(false);
  void loadSavedTomatoTrials(fetch,controller.signal).then(value=>{if(active)setData(value);}).catch(()=>{if(active){setData(undefined);setError(true);}});
  return()=>{active=false;controller.abort();};
 },[retry]);
 if(error)return <MicroscopeSourceFailure onRetry={()=>setRetry(value=>value+1)}/>;
 if(!data)return <section className="decision-microscope"><h1>Reading six saved responses</h1><p role="status">Authenticating the existing bounded readback. No inference.</p></section>;
 return <LoadedMicroscope key={data.source.sha256} {...props} data={data}/>;
}
