import {useEffect,useRef,useState} from 'react';
import {reviewLabel,TOMATO_REVIEW_LABELS,type HistoricalPhoto,type TomatoReviewData} from '../tomato-review';

type Props={photo?:HistoricalPhoto;source?:TomatoReviewData['source'];status:string;imageFailed:boolean;retryAvailable?:boolean;inspectionOpen:boolean;onImageFailure:()=>void;onRetry:()=>void;onInspect:()=>void;onClose:()=>void;onCrop:()=>void;onEvidence:()=>void};

/** A paired receipt, not an invented shared-preprocessing or request record. */
export function modelsComparisonReceipt(photo:HistoricalPhoto,source?:TomatoReviewData['source']){
 return {schema:'leaflab_historical_models_comparison_v1',mode:'saved',comparison:'historical_systems',population:'138 exposed development photographs',source:{image_id:photo.image_id,case_id:photo.case_id,alias:photo.alias,sha256:photo.sha256,bytes:photo.bytes,reference:photo.reference},source_pins:source?{...source.pins}:null,
  left:{model:'Compact',input_pipeline:'historical prepared JPEG and ten views',label:photo.compact,class_order:[...TOMATO_REVIEW_LABELS],uncalibrated_scores:[...photo.probabilities],checkpoint:null,request_id:null},
  right:{model:'Qwen A43',input_pipeline:'historical recorded crop pipeline',label:photo.qwen43,scores:null,captured_inputs:null,checkpoint:null,request_id:null},
  missing_identity_note:'Checkpoint and native request identities are not supplied by this historical photo projection. Native crop requests are separate records.',same_source:true,identical_prepared_inputs:false};
}

/** Same source photograph, deliberately different historical input pipelines. */
export function ModelsCompareStage({photo,source,status,imageFailed,retryAvailable=false,inspectionOpen,onImageFailure,onRetry,onInspect,onClose,onCrop,onEvidence}:Props){
 const opener=useRef<HTMLButtonElement>(null),inspection=useRef<HTMLElement>(null),requested=useRef(false);
 const returnPosition=useRef<{element:HTMLElement;top:number;left:number}|null>(null);
 const [exportNotice,setExportNotice]=useState('');
 const identity=photo?photo.image_id+':'+photo.sha256:'';
 useEffect(()=>setExportNotice(''),[identity]);
 function showInspection(){inspection.current?.focus({preventScroll:true});inspection.current?.scrollIntoView({block:'start',behavior:'instant'});}
 useEffect(()=>{if(inspectionOpen&&requested.current){requested.current=false;showInspection();}},[inspectionOpen,identity]);
 function inspect(){
  const element=opener.current?.closest<HTMLElement>('#main-workspace');
  returnPosition.current=element?{element,top:element.scrollTop,left:element.scrollLeft}:null;
  if(inspectionOpen)showInspection();else{requested.current=true;onInspect();}
 }
 function closeInspection(){
  requested.current=false;onClose();
  const saved=returnPosition.current;if(saved?.element.isConnected)saved.element.scrollTo({top:saved.top,left:saved.left,behavior:'instant'});
  opener.current?.focus({preventScroll:true});
 }
 const match=(label:HistoricalPhoto['compact'])=>label===photo?.reference?'Matches reference':'Does not match reference';
 const compactScore=photo?photo.probabilities[TOMATO_REVIEW_LABELS.indexOf(photo.compact)]*100:undefined;
 function exportReceipt(){
  if(!photo)return;
  let url:string|undefined;
  try{url=URL.createObjectURL(new Blob([JSON.stringify(modelsComparisonReceipt(photo,source),null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download='leaflab-'+photo.case_id+'-historical-model-comparison.json';link.click();setTimeout(()=>URL.revokeObjectURL(url!),1000);setExportNotice('Comparison receipt prepared. Both recorded operands and missing evidence are preserved.');}
  catch{if(url)URL.revokeObjectURL(url);setExportNotice('Download unavailable. Copy the exact comparison JSON below.');}
 }
 return <div className="models-compare-shell">
  <header className="mc-heading"><div><p className="eyebrow">Tomato · compare systems</p><h1 tabIndex={-1}>Two approaches. One photograph.</h1><p>Specialized recognizer vs general VLM</p></div><span className="mc-mode">Saved comparison</span></header>
  <div className="mc-stage" data-comparison-contract="tomato-models" data-comparison-case={photo?.case_id||'unavailable'} data-source-sha256={photo?.sha256}>
   <section className="mc-operand mc-operand-left" data-comparison-operand="compact" aria-label="Compact specialist recorded answer">
    <p className="mc-operand-kind">Specialized</p><h2>Compact</h2>
    <div className="mc-answer"><p className="mc-small-label">Recorded answer</p><strong>{photo?reviewLabel(photo.compact):'Awaiting source check'}</strong><p className="mc-score" title={compactScore===undefined?undefined:String(compactScore)+'%'} data-exact-value={compactScore}>{compactScore===undefined?'—':compactScore.toFixed(2)+'%'}</p><p className="mc-score-label">Uncalibrated Compact score</p>{photo&&<span className="mc-outcome">{match(photo.compact)}</span>}</div>
   </section>
   <figure className="mc-specimen"><figcaption>Shared photograph</figcaption><div className="mc-photo-frame">{photo&&!imageFailed?<img key={identity} src={photo.image_url} alt={'Original '+photo.case_id+' / '+photo.alias+' tomato photograph; same source for both recorded answers'} onError={onImageFailure}/>:<div className="mc-unavailable" role="status"><span>{status}</span>{(imageFailed||retryAvailable)&&<button onClick={onRetry}>{imageFailed?'Retry this exact photograph':'Retry saved source'}</button>}</div>}</div><p className="mc-photo-id">{photo?photo.case_id+' / '+photo.alias:'Exact source pending'}</p></figure>
   <section className="mc-operand mc-operand-right" data-comparison-operand="qwen43" aria-label="Qwen A43 recorded answer">
    <p className="mc-operand-kind">General VLM</p><h2>Qwen A43</h2>
    <div className="mc-answer"><p className="mc-small-label">Recorded answer</p><strong>{photo?reviewLabel(photo.qwen43):'Awaiting source check'}</strong><p className="mc-score mc-missing-score">Score not supplied</p><p className="mc-score-label">Qwen A43 saved prediction</p>{photo&&<span className="mc-outcome">{match(photo.qwen43)}</span>}</div>
   </section>
   <p className="mc-pipeline-rule">Same source photograph <span aria-hidden="true">·</span> different recorded input pipelines</p>
  </div><span data-comparison-stage-end/>
  <div className="mc-reference"><span>Whole-photo reference</span><strong>{photo?reviewLabel(photo.reference):'Awaiting source check'}</strong><span>{photo?photo.case_id+' / '+photo.alias:'No photograph substituted'}</span></div>
  <div className="mc-actions"><p>Recorded results · Exposed development case</p><button className="primary mc-inspect-action" ref={opener} disabled={!photo} aria-expanded={inspectionOpen} aria-controls="models-comparison-inspection" onClick={inspect}>Inspect the difference <span aria-hidden="true">→</span></button><button disabled={!photo} onClick={onCrop}>Try a crop <span aria-hidden="true">↗</span></button></div>
  {inspectionOpen&&photo&&<section id="models-comparison-inspection" className="mc-inspection" data-models-inspection="open" tabIndex={-1} ref={inspection} aria-label="Two recorded input paths">
   <header><div><p className="eyebrow">Same source · recorded evidence</p><h2>How were these answers obtained?</h2></div><button onClick={closeInspection}>Back to comparison ↑</button></header>
   <div className="mc-pinned-answers" data-pinned-model-answers><span><small>Compact specialist</small><strong>{reviewLabel(photo.compact)}</strong></span><p>{photo.case_id+' / '+photo.alias}<small>Same source · different pipelines</small></p><span><small>Qwen A43</small><strong>{reviewLabel(photo.qwen43)}</strong></span></div>
   <div className="mc-paths"><section><p className="mc-path-label">Compact specialist</p><h3>Prepared JPEG · ten views</h3><p>The historical specialist used its recorded prepared image and ten-view pipeline. The native original/crop trial is a separate comparison with its own baseline.</p><table><caption>All three saved Compact scores · uncalibrated</caption><thead><tr><th>Class</th><th>Score (%)</th></tr></thead><tbody>{TOMATO_REVIEW_LABELS.map((label,i)=><tr key={label}><th>{reviewLabel(label)}</th><td title={String(photo.probabilities[i]*100)}>{(photo.probabilities[i]*100).toFixed(6)}</td></tr>)}</tbody></table></section>
    <section><p className="mc-path-label">Qwen A43</p><h3>Recorded crop pipeline</h3><p>Its saved label is available. No captured Qwen inputs, confidence vector, reasoning trace or cropped response are supplied here.</p><div className="mc-path-missing">Missing evidence stays missing.<br/>The specialist’s inputs are not substituted.</div></section></div>
   <p className="mc-scope-note">This comparison changes the trained system and prepared inputs. It is not an architecture-only test, a new model run, or evidence of field reliability.</p>
   <button onClick={onEvidence}>Open the exact historical record ↗</button>
   <details><summary>Exact comparison identities and saved scores</summary><button onClick={exportReceipt}>Export comparison receipt · JSON</button><p role="status">{exportNotice}</p><pre>{JSON.stringify(modelsComparisonReceipt(photo,source),null,2)}</pre></details>
  </section>}
 </div>;
}
