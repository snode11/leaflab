import {useEffect,useRef,useState,type CSSProperties,type ReactNode,type Ref} from 'react';
import type {ExperimentResult} from './session';
import {reviewLabel,TOMATO_REVIEW_LABELS,type ReviewLabel} from '../tomato-review';
import {useResultPresentation} from '../result-effects/context';
import {useBoundVisual} from '../result-effects/motion';

type ComparisonViewport={element:HTMLElement;top:number;left:number};
type ComparisonInspectionGesture={kind:'inspect'|'return';identity:string;position?:ComparisonViewport};
export function captureComparisonViewport(opener:HTMLElement|null):ComparisonViewport|undefined{
 const element=opener?.closest<HTMLElement>('#main-workspace');
 return element?{element,top:element.scrollTop,left:element.scrollLeft}:undefined;
}
/** A restored/open panel alone is never permission to move the reader. */
export function applyComparisonInspectionGesture(gesture:ComparisonInspectionGesture|undefined,identity:string,open:boolean,panel:HTMLElement|null,opener:HTMLElement|null){
 if(!gesture||gesture.identity!==identity||(gesture.kind==='inspect')!==open)return false;
 if(gesture.kind==='inspect'){
  if(!panel?.isConnected)return false;
  const answers=panel.parentElement?.querySelector<HTMLElement>('.comparison-answer-pair');
  const top=answers?parseFloat(panel.ownerDocument.defaultView?.getComputedStyle(answers).top||'0')||0:0;
  panel.style.scrollMarginTop=(top+(answers?.getBoundingClientRect().height||0)+16)+'px';
  panel.focus({preventScroll:true});panel.scrollIntoView({block:'start',behavior:'instant'});
 }else{
  const position=gesture.position;
  if(position?.element.isConnected)position.element.scrollTo({top:position.top,left:position.left,behavior:'instant'});
  else opener?.scrollIntoView({block:'nearest',behavior:'instant'});
  if(opener?.isConnected)opener.focus({preventScroll:true});
 }
 return true;
}

export function scorePosition(probability:number){
 if(!Number.isFinite(probability)||probability<0||probability>1)throw Error('Score is outside the admitted probability scale.');
 return 160+300*probability;
}
export function scoreBinding(baseline:ExperimentResult|undefined,result:ExperimentResult){
 return ['tomato-score',result.request_id,baseline?.request_id||'single',result.original.sha256,result.input.sha256,result.demo_result.model.checkpoint_sha256].join(':');
}
/** Class identity is deliberately separate from capture indices and branch selection. */
export const comparisonClassBinding=(baseline:ExperimentResult|undefined,result:ExperimentResult)=>'class:'+scoreBinding(baseline,result);
export function nearTieDetail(result:ExperimentResult){
 const scores=result.demo_result.prediction.probabilities;
 if(scores.length!==3||!scores.every(p=>Number.isFinite(p)&&p>=0&&p<=1))return;
 const indices=[0,1,2].sort((a,b)=>scores[b]-scores[a]||a-b).slice(0,2),high=scores[indices[0]]*100,low=scores[indices[1]]*100,gapPp=high-low;
 if(gapPp>.1)return;
 const domain:[number,number]=[Math.max(0,Math.floor((low-.05)*10)/10),Math.min(100,Math.ceil((high+.05)*10)/10)];
 if(domain[1]-domain[0]<.2){domain[0]=Math.max(0,domain[1]-.2);domain[1]=Math.min(100,domain[0]+.2);}
 return {indices,gapPp,domain};
}
const percent=(p:number,places=6)=>(p*100).toFixed(places)+'%';

type RowsProps={baseline?:ExperimentResult;selected:ExperimentResult;selectedClass?:ReviewLabel;onSelectClass?:(label:ReviewLabel)=>void;previewClass?:ReviewLabel;onPreviewClass?:(label?:ReviewLabel)=>void;plotRef?:Ref<SVGSVGElement>;saved?:boolean};
/** One set of scalar values drives the graph, the exact table and typed selection. */
export function ComparisonClassRows({baseline,selected,selectedClass,onSelectClass,onPreviewClass,previewClass,plotRef,saved=false}:RowsProps){
 const before=baseline?.demo_result.prediction.probabilities,after=selected.demo_result.prediction.probabilities;
 return <section className="experiment-response comparison-scores" data-pinned-score-comparison={selected.request_id} data-selected-class={selectedClass} data-preview-class={previewClass} aria-label="Original versus crop aggregate scores">
  <h2>All three scores. One unchanged scale.</h2>
  <p>{before?(saved?'Open marker: Saved original. Diamond: Selected region.':'Open marker: Fresh original. Diamond: Selected region.'):'Single admitted input; no paired baseline inferred.'} Full 0–100% scale; uncalibrated scores, not per-tile predictions.</p>
  <svg ref={plotRef} viewBox="0 0 520 224" role="group" aria-label="Three class rows on the unchanged zero to one hundred percent scale">
   {[0,.25,.5,.75,1].map(p=><g key={p}><line x1={scorePosition(p)} x2={scorePosition(p)} y1="25" y2="190" className="experiment-score-grid"/><text x={scorePosition(p)} y="214" textAnchor="middle">{p*100}%</text></g>)}
   {TOMATO_REVIEW_LABELS.map((label,i)=>{const y=50+i*60;return <g key={label} role="button" tabIndex={0} aria-pressed={selectedClass===label} aria-label={'Pin '+reviewLabel(label)+' class; '+(before?'original '+percent(before[i])+', selected input '+percent(after[i]):'admitted input '+percent(after[i]))} data-experiment-score={label} data-saved-score={saved?label:undefined} data-score-class={label} data-class-selected={selectedClass===label} data-class-preview={previewClass===label}
    onMouseEnter={()=>onPreviewClass?.(label)} onMouseLeave={()=>onPreviewClass?.()} onFocus={()=>onPreviewClass?.(label)} onBlur={()=>onPreviewClass?.()} onClick={()=>onSelectClass?.(label)} onKeyDown={event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();event.stopPropagation();onSelectClass?.(label);}}}>
    <rect className="comparison-row-hit" x="0" y={y-23} width="520" height="54" fill="transparent" aria-hidden="true"/>
    <text x="0" y={y+5}>{reviewLabel(label)}</text>
    {before&&<><line x1={scorePosition(before[i])} x2={scorePosition(after[i])} y1={y} y2={y} pathLength="1" data-score-connector={label} className="experiment-score-connection"/><circle cx={scorePosition(before[i])} cy={y} r="6" data-fixed-endpoint="fresh-original" className="experiment-before"/></>}
    {!before&&!selected.region?<circle cx={scorePosition(after[i])} cy={y} r="6" data-fixed-endpoint="fresh-original" className="experiment-before"/>:<path d="M0 -6L6 0L0 6L-6 0Z" transform={'translate('+scorePosition(after[i])+' '+y+')'} data-fixed-endpoint="selected-region" className="experiment-after"/>}
    <text x="160" y={y+23} className="experiment-score-values">{before?percent(before[i],2)+' → '+percent(after[i],2):percent(after[i],2)}</text>
   </g>;})}
  </svg>
  <table className="pinned-score-table comparison-class-table"><caption>Aggregate class scores · six decimal places; raw values remain in the native JSON. Pin a class to link its row and graph.</caption><thead><tr><th>Class</th>{before&&<th>{saved?'Saved original':'Fresh original'}</th>}<th>{selected.region?'Selected region':'Fresh original'}</th></tr></thead><tbody>{TOMATO_REVIEW_LABELS.map((label,i)=><tr key={label} data-comparison-class-row={label} data-class-selected={selectedClass===label} data-class-preview={previewClass===label} onMouseEnter={()=>onPreviewClass?.(label)} onMouseLeave={()=>onPreviewClass?.()}>
   <th><button type="button" data-pin-class={label} aria-pressed={selectedClass===label} onFocus={()=>onPreviewClass?.(label)} onBlur={()=>onPreviewClass?.()} onClick={()=>onSelectClass?.(label)}>{reviewLabel(label)}</button></th>
   {before&&<td title={String(before[i]*100)+'%'}>{percent(before[i])}</td>}<td title={String(after[i]*100)+'%'}>{percent(after[i])}{before&&<small className="comparison-score-delta" data-score-change={label}>{after[i]>before[i]?'+':''}{((after[i]-before[i])*100).toFixed(2)} pp</small>}</td>
  </tr>)}</tbody></table>
  <p className="comparison-score-note">Overview / Nine-input detail / Equal fusion are aggregate branches. Selecting a class or capture never recalculates a score. Score change, not accuracy improvement.</p>
 </section>;
}

type Props={
 mode:'saved'|'live';reference:ReviewLabel;baseline?:ExperimentResult;candidate?:ExperimentResult;pairCompatible?:boolean;
 visual:ReactNode;candidateTitle?:string;status?:ReactNode;inspection?:ReactNode;inspectionOpen?:boolean;
 onInspect?:()=>void;onCloseInspect?:()=>void;onReplay?:()=>void;onStartLive?:()=>void;stageRef?:Ref<HTMLElement>;
};
function answer(result:ExperimentResult|undefined){
 if(!result)return <p className="comparison-answer-missing">No admitted answer yet.</p>;
 const p=result.demo_result.prediction;
 return <p className="comparison-answer"><strong>{reviewLabel(p.label as ReviewLabel)}</strong><span>{percent(p.probabilities[p.class_id],2)}</span></p>;
}
function compatiblePair(before:ExperimentResult|undefined,after:ExperimentResult|undefined){
 return Boolean(before&&after&&before.region===null&&after.region!==null&&before.request_id!==after.request_id&&before.original.sha256===after.original.sha256&&before.original.width===after.original.width&&before.original.height===after.original.height&&JSON.stringify(before.demo_result.model)===JSON.stringify(after.demo_result.model)&&JSON.stringify(before.demo_result.runtime)===JSON.stringify(after.demo_result.runtime));
}

/** Presentation only. All source admission and live commands stay with existing owners. */
export function TomatoComparisonStage({mode,reference,baseline,candidate,pairCompatible=true,visual,candidateTitle='Submitted crop',status,inspection,inspectionOpen=false,onInspect,onCloseInspect,onReplay,onStartLive,stageRef}:Props){
 const {store,state}=useResultPresentation(),[preview,setPreview]=useState<{binding:string;label:ReviewLabel}>(),inspectTrigger=useRef<HTMLButtonElement>(null);
 const inspectionRef=useRef<HTMLDivElement>(null),returnPosition=useRef<ComparisonViewport|undefined>(undefined),navigationFrame=useRef<number|undefined>(undefined);
 const paired=pairCompatible&&compatiblePair(baseline,candidate)?baseline:undefined;
 const plotted=candidate||baseline;
 const classBinding=plotted?comparisonClassBinding(paired,plotted):'',held=state.classes[classBinding];
 const selectedClass=held===undefined?plotted?.demo_result.prediction.label as ReviewLabel|undefined:TOMATO_REVIEW_LABELS[held];
 const binding=plotted?scoreBinding(paired,plotted):'';
 const currentBinding=useRef(binding);currentBinding.current=binding;
 useEffect(()=>{
  const cancel=()=>{if(navigationFrame.current!==undefined)cancelAnimationFrame(navigationFrame.current);navigationFrame.current=undefined;};
  window.addEventListener('popstate',cancel);
  return()=>{cancel();window.removeEventListener('popstate',cancel);};
 },[]);
 // Only these two explicit gestures schedule movement, after the router's render.
 function moveAfterRender(kind:ComparisonInspectionGesture['kind']){
  if(navigationFrame.current!==undefined)cancelAnimationFrame(navigationFrame.current);
  const gesture={kind,identity:binding,position:returnPosition.current};
  navigationFrame.current=requestAnimationFrame(()=>{
   navigationFrame.current=undefined;
   applyComparisonInspectionGesture(gesture,currentBinding.current,Boolean(inspectionRef.current),inspectionRef.current,inspectTrigger.current);
  });
 }
 function inspect(){
  if(!inspectionOpen||!returnPosition.current)returnPosition.current=captureComparisonViewport(inspectTrigger.current);
  onInspect?.();moveAfterRender('inspect');
 }
 function closeInspection(){onCloseInspect?.();moveAfterRender('return');}
 const plotRef=useBoundVisual<SVGSVGElement>(binding,'score',state.replays[binding]||0);
 const tie=candidate?nearTieDetail(candidate):undefined;
 const title=paired&&candidate?(paired.demo_result.prediction.label!==candidate.demo_result.prediction.label?'Decision changed.':paired.demo_result.prediction.probabilities.some((p,i)=>p!==candidate.demo_result.prediction.probabilities[i])?'Scores changed; same decision.':'Same decision and scores.'):candidate?'Baseline comparison unavailable.':baseline?'Full-original response. No crop selected.':'Choose a region. Run only when ready.';
 return <section ref={stageRef} className="tomato-input-comparison" data-comparison-contract="tomato-inputs" data-comparison-mode={mode==='saved'?'saved-replay':'live-request'} data-inspection-open={inspectionOpen}>
  <header className="comparison-question"><div><p className="eyebrow">Original input versus one admitted region</p><h1 tabIndex={-1}>Keep the model. Change the framing.</h1></div><span className="comparison-mode">{mode==='saved'?'Saved native replay':'Explicit live request'}</span></header>
  <div className="tomato-input-stage" style={{'--comparison-source-ratio':(baseline||candidate)?(baseline||candidate)!.original.width/(baseline||candidate)!.original.height:1} as CSSProperties}><div className="comparison-stage-legend"><span>A · Original</span><small>{paired?'Same frozen specialist · same inference recipe':'Pinned source · request identities stay separate'}</small><span>B · {candidateTitle}</span></div>{visual}</div>
  <div className="comparison-answer-pair"><section data-operand="original"><h2>Original</h2>{answer(baseline)}<p>{mode==='saved'?'Native full original':'Fresh full-original baseline'} · uncalibrated score</p>{baseline&&<><p>{baseline.demo_result.prediction.label===reference?'Matches the full-photograph reference.':'Disagrees with the full-photograph reference.'}</p><small>Request <code>{baseline.request_id}</code></small></>}</section><section data-operand="crop"><h2>{candidateTitle}</h2>{answer(candidate)}<p>{candidate?.region?'Submitted ['+candidate.region.join(', ')+']':'No crop response has been admitted.'}</p>{candidate&&<><p>{candidate.demo_result.prediction.label===reference?'Matches the full-photograph reference.':'Disagrees with the full-photograph reference.'}</p><small>Request <code>{candidate.request_id}</code></small></>}</section></div>
  <div className="comparison-meaning" role="status" aria-live="polite" aria-atomic="true"><h2>{title}</h2><p>Whole-photo reference: <strong>{reviewLabel(reference)}</strong>. Crop reference not independently established.</p>{paired&&candidate&&paired.demo_result.prediction.label!==reference&&candidate.demo_result.prediction.label!==reference&&<p>Neither response matches the whole-photo reference. A changed decision is not a demonstrated correction.</p>}{candidate&&!paired&&<p>The original and selected input are not an admitted compatible pair; only the selected response is plotted.</p>}</div>
  {tie&&candidate&&<p className="comparison-near-tie">Near tie: {reviewLabel(TOMATO_REVIEW_LABELS[tie.indices[0]])} − {reviewLabel(TOMATO_REVIEW_LABELS[tie.indices[1]])} = <strong>{tie.gapPp.toFixed(10)} pp</strong> ({tie.gapPp.toFixed(5)} pp rounded). Not calibrated certainty.</p>}
  {status}
  <div className="comparison-actions">{onReplay&&<button type="button" onClick={onReplay}>Replay trace</button>}{onInspect&&plotted&&<button ref={inspectTrigger} type="button" className="primary" aria-expanded={inspectionOpen} aria-controls={'tomato-input-inspection-'+plotted.request_id} onClick={inspect}>{mode==='saved'?'Inspect saved inputs':candidate?'Inspect both inputs':'Inspect original inputs'}</button>}{onStartLive&&<button type="button" className="comparison-live-link" onClick={onStartLive}>Start new live crop</button>}</div>
  {plotted&&<ComparisonClassRows baseline={paired} selected={plotted} selectedClass={selectedClass} onSelectClass={label=>store.selectClass(classBinding,TOMATO_REVIEW_LABELS.indexOf(label))} previewClass={preview?.binding===classBinding?preview.label:undefined} onPreviewClass={label=>setPreview(label?{binding:classBinding,label}:undefined)} plotRef={plotRef} saved={mode==='saved'}/>}
  {candidate&&<p className="comparison-scope">A region is not a correction, attention map, symptom detector, diagnosis or physical second view.</p>}
  {inspection&&inspectionOpen&&<div ref={inspectionRef} id={plotted?'tomato-input-inspection-'+plotted.request_id:undefined} className="comparison-inspection" tabIndex={-1} aria-label="Original and submitted crop evidence"><h2>Follow the evidence.</h2><p>Original / Submitted crop / Selected capture. Selection highlights pixels; recorded scores stay fixed.</p>{inspection}{onCloseInspect&&<button type="button" onClick={closeInspection}>Back to comparison</button>}</div>}
 </section>;
}
