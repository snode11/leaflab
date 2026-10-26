import {useId,useState,type KeyboardEvent,type CSSProperties} from 'react';
import type {ExperimentResult} from '../experiment-studio/session';
import {captureOriginalBounds,nearTieDetail} from '../experiment-studio/TomatoChallenge';
import {TOMATO_REVIEW_LABELS,reviewLabel} from '../tomato-review';
import {useResultPresentation} from '../result-effects/context';
import {useBoundVisual} from '../result-effects/motion';
import {useCaptureFlight} from './input-inspector-motion';
import {SavedEvidenceImage as ActualImage,SavedEvidenceImageFrame,focusBeforeExactImageRetry} from './SavedEvidenceImage';

type OriginalContext={sha256:string;width:number;height:number;image_url:string};
type Props={result:ExperimentResult;viewIndex:number;onView:(index:number)=>void;originalContext?:OriginalContext};
type Branch='overview'|'detail'|'fusion';
const branches:Branch[]=['overview','detail','fusion'];
const names={overview:'Overview',detail:'Nine-tile detail',fusion:'Equal fusion'};
export const inspectorPercent=(p:number,precision=2)=>precision===2&&p>0&&p<.0001?'<0.01%':precision===2&&p<1&&p>.9999?'>99.99%':(p*100).toFixed(precision)+'%';
const percent=inspectorPercent;
export const inspectorBinding=(result:ExperimentResult)=>'input-inspector:'+result.request_id+':'+result.input.sha256+':'+result.demo_result.model.checkpoint_sha256;
export function savedBranchSummary(result:ExperimentResult){
 const overview=result.demo_result.branches.overview_probabilities,detail=result.demo_result.branches.detail_probabilities,fusion=result.demo_result.prediction.probabilities;
 if(!overview||!detail||[overview,detail,fusion].some(vector=>vector.length!==3||vector.some(p=>!Number.isFinite(p))))return undefined;
 const winner=(vector:number[])=>TOMATO_REVIEW_LABELS[vector.indexOf(Math.max(...vector))];
 return {overview:winner(overview),detail:winner(detail),fusion:winner(fusion),disagrees:winner(overview)!==winner(detail),nearTie:Boolean(nearTieDetail(result))};
}
export function captureStep(index:number,key:string){return key==='Home'?0:key==='End'?9:key==='ArrowRight'?(index+1)%10:key==='ArrowLeft'?(index+9)%10:index;}
export function capturePosition(bounds:number[],width:number,height:number){return {left:(bounds[0]+bounds[2])/2/width*100,top:(bounds[1]+bounds[3])/2/height*100};}
export function handleCaptureKey(event:KeyboardEvent<HTMLButtonElement>,onSelect:(index:number)=>void){
 if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
 const current=Number(event.currentTarget.dataset.viewIndex);if(!Number.isInteger(current)||current<0||current>9)return;
 event.preventDefault();const next=captureStep(current,event.key);onSelect(next);
 event.currentTarget.parentElement?.querySelector<HTMLButtonElement>('[data-view-index="'+next+'"]')?.focus();
}
type ContactProps={views:ExperimentResult['demo_result']['views'];viewIndex:number;failedIds:readonly string[];onSelect:(index:number)=>void;onFail:(id:string)=>void;onRetry:(id:string)=>void};
/** One roving capture composite. Recovery actions are separate siblings, never
 * descendants of a capture button, and have no selection/store authority. */
export function CaptureContactSheet({views,viewIndex,failedIds,onSelect,onFail,onRetry}:ContactProps){
 const failed=views.filter(v=>failedIds.includes(v.id));
 function retry(button:HTMLButtonElement,id:string){
  focusBeforeExactImageRetry(button);
  onRetry(id); // Clear the exact failure only after its focus owner has a stable home.
 }
 return <>
  <div className="mii-contact-sheet" role="group" aria-label="All ten actual retained captures">{views.map(v=><button key={v.id} type="button" tabIndex={v.index===viewIndex?0:-1} data-view-index={v.index} data-captured-view-id={v.id} aria-pressed={v.index===viewIndex} onClick={()=>onSelect(v.index)} onKeyDown={event=>handleCaptureKey(event,onSelect)}><SavedEvidenceImageFrame src={'data:'+v.mime+';base64,'+v.data_base64} alt={'Captured input '+v.index} identity={v.id} failed={failedIds.includes(v.id)} showRetry={false} onFail={()=>onFail(v.id)} onRetry={()=>onRetry(v.id)}/><span><b>{String(v.index).padStart(2,'0')}</b>{v.index===0?'Overview':'Detail'}</span></button>)}</div>
  {failed.length>0&&<div className="mii-thumbnail-recovery" role="group" aria-label="Exact thumbnail recovery, separate from capture selection"><p>Thumbnail unavailable. Retry reuses its exact retained bytes; the inspected capture and branch do not change.</p>{failed.map(v=><button key={v.id} type="button" data-retry-capture={v.id} onClick={event=>retry(event.currentTarget,v.id)}>Retry exact capture {v.index}</button>)}</div>}
 </>;
}
/** Presentation-only instrument over an already authenticated retained envelope. */
export function ModelInputInspector({result,viewIndex,onView,originalContext}:Props){
 const [failedThumbnails,setFailedThumbnails]=useState<string[]>([]);
 const {store,state}=useResultPresentation(),binding=inspectorBinding(result),mask=useId().replace(/:/g,''),view=result.demo_result.views[viewIndex];
 const reference=state.references[binding],branch:Branch=branches.includes(reference as Branch)?reference as Branch:'fusion',replay=state.replays[binding]||0;
 const traceRef=useBoundVisual<HTMLDivElement>(binding+':'+branch,'emphasis');
 const flight=useCaptureFlight(result,viewIndex,replay);
 if(!view)return <section className="model-input-instrument"><p role="status">This exact capture is unavailable; no neighboring view was substituted.</p></section>;
 const vectors={overview:result.demo_result.branches.overview_probabilities,detail:result.demo_result.branches.detail_probabilities,fusion:result.demo_result.prediction.probabilities};
 const exact=vectors.overview&&vectors.detail&&branches.every(b=>vectors[b]?.length===3);
 const summary=savedBranchSummary(result);
 function select(index:number){flight.prepare(index);store.replay(binding);onView(index);}
 const [x,y,right,bottom]=view.bounds,originalBounds=captureOriginalBounds(result,viewIndex);
 const original=originalContext&&originalContext.sha256===result.original.sha256&&originalContext.width===result.original.width&&originalContext.height===result.original.height&&/^\/api\/tomato-review\/historical\/T(?:007|013)\.jpg$/.test(originalContext.image_url)?originalContext:undefined;
 const region=result.region||[0,0,result.original.width,result.original.height];
 return <section ref={flight.ref} className="model-input-instrument saved-captures" data-polish-instrument="trace" data-selected-capture={viewIndex} data-focused-branch={branch} data-input-instrument={result.request_id}>
  <header className="mii-heading" tabIndex={-1}><p>One overview and nine detail inputs form two aggregate branches.</p></header>
  {summary&&<div className="mii-recorded-branches" data-aggregate-summary><div className="mii-recorded-heading"><span>Input group</span><span>Recorded label</span></div>{branches.map(b=><div key={b} data-emphasized={b===branch}><strong>{b==='overview'?'One overview':b==='detail'?'Nine-input detail aggregate':'Equal fusion'}</strong><span>{reviewLabel(summary[b])}{b==='fusion'&&summary.nearTie?' · near tie':''}</span></div>)}</div>}
  {originalContext&&!original&&<p role="status">Original photograph unavailable for this exact request. No replacement image is used.</p>}
  <div className="mii-workbench" data-pixel-path={original?'complete':undefined}>
   {original&&<figure className="mii-original-context" data-original-context={original.sha256}>
    <div className="mii-stage-label"><span>01 / Original photograph</span><span>{original.width} × {original.height}</span></div>
    <div className="mii-source-plane" style={{aspectRatio:original.width+'/'+original.height}} data-original-capture-bounds={originalBounds?.join(',')}>
     <ActualImage src={original.image_url} alt="Same original photograph with submitted region and selected capture geometry" identity={original.sha256}/>
     <svg viewBox={'0 0 '+original.width+' '+original.height} aria-hidden="true"><rect className="mii-source-region" x={region[0]} y={region[1]} width={region[2]-region[0]} height={region[3]-region[1]}/>{originalBounds&&<rect className="mii-source-capture" x={originalBounds[0]} y={originalBounds[1]} width={originalBounds[2]-originalBounds[0]} height={originalBounds[3]-originalBounds[1]}/>}</svg>
    </div><figcaption>Teal: submitted region. Lilac: selected capture on the original.<br/>Geometry only—not attention or a lesion outline.</figcaption>
   </figure>}
   <div className="mii-branch-panel" ref={traceRef}>
    <div className="mii-branch-selector" role="group" aria-label="Inspect an aggregate branch">{branches.map(b=><button key={b} aria-pressed={branch===b} onClick={()=>store.selectReference(binding,b)}><span>{b==='overview'?'01':b==='detail'?'09':'½ + ½'}</span>{names[b]}</button>)}</div>
    {exact?<div className="mii-branch-plot" aria-label="Saved aggregate branch scores on the full 0–100% scale">
     <div className="mii-plot-legend">{branches.map(b=><span key={b} className={'mii-key mii-'+b} data-emphasized={b===branch}>{names[b]}</span>)}</div>
     {TOMATO_REVIEW_LABELS.map((label,i)=><div className="mii-class-row" key={label}><div className="mii-class-name"><strong>{reviewLabel(label)}</strong><output>{percent(vectors[branch]![i])}</output></div><div className="mii-score-stack">{branches.map(b=><div className={'mii-score-track mii-'+b} key={b} data-emphasized={b===branch} data-branch-score={vectors[b]![i]} aria-label={names[b]+', '+reviewLabel(label)+': '+percent(vectors[b]![i],6)}><span style={{width:100*vectors[b]![i]+'%'}}/><i style={{left:100*vectors[b]![i]+'%'}}/></div>)}</div></div>)}
     <div className="mii-scale"><span>0%</span><span>50%</span><span>100%</span></div>
    </div>:<p role="status">Exact aggregate branch scores are unavailable. No tile scores were substituted.</p>}
    <p className="mii-fusion-rule">½ overview + ½ detail → the final answer</p>
    <p className="mii-branch-limit">Two aggregate branches, not individual-tile predictions. Raw scores, not certainty. Selecting a tile does not change these saved scores.</p>
   </div>
   <div className="mii-geometry">
    <div className="mii-stage-label"><span>{original?'02 / Submitted input':'01 / Returned input'}</span><span>{result.input.width} × {result.input.height}</span></div>
    <div className="saved-returned-plane" style={{aspectRatio:result.input.width+'/'+result.input.height,'--mii-photo-width':120*result.input.width/result.input.height+'px'} as CSSProperties} data-capture-original-bounds={originalBounds?.join(',')} data-highlight-bounds={view.bounds.join(',')}>
     <ActualImage key={result.request_id} src={'data:'+result.input.mime+';base64,'+result.input.data_base64} alt="Actual returned input with selected capture bounds" identity={result.input.sha256}/>
     <svg viewBox={'0 0 '+result.input.width+' '+result.input.height} aria-hidden="true"><defs><mask id={mask}><rect width="100%" height="100%" style={{fill:'white'}}/><rect x={x} y={y} width={right-x} height={bottom-y} style={{fill:'black'}}/></mask></defs><rect width="100%" height="100%" style={{fill:'#0c2725'}} opacity=".6" mask={'url(#'+mask+')'}/><rect className="mii-selected-bounds" x={x} y={y} width={right-x} height={bottom-y}/></svg>
     {result.demo_result.views.slice(1).map(v=>{const p=capturePosition(v.bounds,result.input.width,result.input.height);return <button key={v.id} className="mii-location" tabIndex={-1} style={{left:p.left+'%',top:p.top+'%'}} aria-label={'Locate detail '+v.index+' on the returned input'} aria-pressed={viewIndex===v.index} onClick={()=>select(v.index)}>{v.index}</button>;})}
    </div>
    <p className="mii-geometry-caption">{viewIndex===0?'Whole input':'Detail '+viewIndex} · [{view.bounds.join(', ')}]<br/><span>Geometry, not attention or lesion detection.</span></p>
   </div>
   <figure className="mii-selected-photo" data-selected-pixels>
    <div className="mii-stage-label"><span>{original?'03 / ':''}Selected pixels · no individual prediction</span><span>{viewIndex===0?'OVERVIEW':'DETAIL '+viewIndex}</span></div>
    <div className="mii-tile-mount"><ActualImage key={view.id} src={'data:'+view.mime+';base64,'+view.data_base64} alt={'Exact captured '+view.kind+' '+view.index} identity={view.rgb_sha256}/><span className="mii-corner top-left"/><span className="mii-corner bottom-right"/></div>
    <figcaption><strong>224 × 224 RGB</strong><span>{viewIndex===0?'One overview input':'One of nine overlapping detail inputs'}</span></figcaption>
   </figure>
  </div>
  <p className="mii-contact-heading">Nine inputs → one aggregate detail output. Overview 0 is separate. Arrow keys select within this contact sheet; Tab leaves it.</p>
  <CaptureContactSheet views={result.demo_result.views} viewIndex={viewIndex} failedIds={failedThumbnails} onSelect={select} onFail={id=>setFailedThumbnails(previous=>previous.includes(id)?previous:[...previous,id])} onRetry={id=>setFailedThumbnails(previous=>previous.filter(failed=>failed!==id))}/>
  <footer className="mii-footer"><p aria-live="polite" aria-atomic="true">Inspecting {viewIndex===0?'overview 0':'detail '+viewIndex}. Same saved forward; no inference.</p><button data-capture-trace onClick={()=>{flight.prepare(viewIndex,'replay');store.replay(binding);}}>Trace selection again <span aria-hidden="true">↗</span></button></footer>
  <details className="mii-exact"><summary>Exact geometry, branch values and capture identity</summary><p>Bounds [{view.bounds.join(', ')}] relative to the returned input. On the full original: [{originalBounds?.join(', ')}], including the region offset.</p><code>{view.id}</code><code>RGB SHA-256 {view.rgb_sha256}</code>{exact&&<div className="saved-table-scroll" role="region" aria-label="Saved aggregate branch scores" tabIndex={0}><table><caption>Two aggregate branches, equal probability fusion—not individual-tile predictions</caption><thead><tr><th>Class</th><th>Overview branch</th><th>Nine-tile detail</th><th>Equal fusion</th></tr></thead><tbody>{TOMATO_REVIEW_LABELS.map((label,i)=><tr key={label}><th>{reviewLabel(label)}</th>{branches.map(b=><td key={b}>{percent(vectors[b]![i],6)}</td>)}</tr>)}</tbody></table></div>}</details>
 </section>;
}
