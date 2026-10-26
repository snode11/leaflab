import {useEffect,useState} from 'react';
import type {Navigate,PageProps} from './types';
import {loadTomatoReview,PUBLIC_CHECK_PATH,reviewLabel,TOMATO_REVIEW_LABELS,type TomatoReviewData,type PublicPhoto,type HistoricalPhoto} from './tomato-review';
import {useBoundVisual} from './result-effects/motion';
import {useResultPresentation} from './result-effects/context';
import {OPENING_CASE_REFERENCE,OPENING_PREDICT_REFERENCE} from './claim-test/question-selection';
import {savedTrialPath,savedTrialReturn} from './claim-test/selectors';
import {ModelsCompareStage} from './comparison/ModelsCompareStage';

function useReview(initial?:TomatoReviewData){
 const [data,setData]=useState(initial),[error,setError]=useState(''),[retry,setRetry]=useState(0);
 useEffect(()=>{if(initial){setData(initial);return;}const controller=new AbortController();let active=true;setError('');void loadTomatoReview(fetch,controller.signal).then(value=>{if(active)setData(value);}).catch(e=>{if(active)setError(e.message);});return()=>{active=false;controller.abort();};},[initial,retry]);
 return {data,error,retry:()=>setRetry(n=>n+1)};
}

type OpeningProps={navigate:Navigate;choose:()=>void;retained:()=>void;openingExample:boolean;data?:TomatoReviewData};
export function modelsEvidencePath(photo:HistoricalPhoto){
 const compact=photo.compact===photo.reference,qwen=photo.qwen43===photo.reference;
 const outcome=compact?(qwen?'both-correct':'compact-only'):(qwen?'qwen-only':'both-wrong');
 return '/tomato/chapters/application-comparison/outcomes?view=ledger&seed=43&inspect=open&outcome='+outcome+'&record='+encodeURIComponent(photo.image_id);
}
export function TomatoComparisonJudgments({photo,revealed,onReveal,onChallenge,canChallenge=true,hideAction=false,compact=false}:{photo?:HistoricalPhoto;revealed:boolean;onReveal:()=>void;onChallenge:()=>void;canChallenge?:boolean;hideAction?:boolean;compact?:boolean}){
 const referenceRef=useBoundVisual<HTMLParagraphElement>(revealed&&photo?'reference:'+photo.image_id+':'+photo.sha256:'','panel');
 return <section className="tomato-opening-decision experiment-judgments" aria-label="Two recorded pipeline judgments">
  <p className="eyebrow">Recorded answers · not a live comparison</p>
  <div className="experiment-answer-pair"><div><span>Saved Compact answer</span><strong>{photo?reviewLabel(photo.compact):'Not yet admitted'}</strong><p>{photo?(photo.probabilities[TOMATO_REVIEW_LABELS.indexOf(photo.compact)]*100).toFixed(2)+'% raw Compact score':'Saved score awaiting source check'}<small>Uncalibrated model score, not certainty.</small></p>{revealed&&photo&&<small className="pinned-reference-match">{photo.compact===photo.reference?'Matches whole-photo reference':'Different from whole-photo reference'}</small>}</div><div><span>Saved Qwen A43 answer</span><strong>{photo?reviewLabel(photo.qwen43):'Not yet admitted'}</strong><p>Recorded label only. No Qwen confidence supplied.</p>{revealed&&photo&&<small className="pinned-reference-match">{photo.qwen43===photo.reference?'Matches whole-photo reference':'Different from whole-photo reference'}</small>}</div></div>
  {revealed&&photo?<><p ref={referenceRef} className="experiment-reference">{'Publisher reference: '+reviewLabel(photo.reference)}</p>{!compact&&<p>A selected region is not automatically a correction. A full-photo reference does not establish a crop's diagnosis.</p>}{!hideAction&&<button className="primary review-main-action" disabled={!canChallenge} onClick={onChallenge}>Challenge the specialist →</button>}</>:!hideAction&&<button className="primary review-main-action" disabled={!photo} onClick={onReveal}>Reveal reference →</button>}
  {compact?<p className="review-opening-limit">Historical · different input pipelines. Qwen has no cropped result or confidence vector here.</p>:<p className="review-opening-limit">Historical Compact used a prepared JPEG and ten views; Qwen used its recorded crop pipeline. Same photograph, different pipeline inputs—not identical pixels or architecture-only causality. No cropped Qwen result exists.</p>}
 </section>;
}
export function TomatoOpening({navigate,choose,retained,openingExample,data:initial}:OpeningProps){
 const {data,error,retry}=useReview(initial),[failedIdentity,setFailedIdentity]=useState(''),{store,state}=useResultPresentation();
 const chosen=state.references[OPENING_CASE_REFERENCE]==='E01'?'E01':'E02',predictFirst=state.references[OPENING_PREDICT_REFERENCE]==='predict';
 const photo=data?.historical.photos.find(item=>item.case_id===chosen&&item.alias===(chosen==='E01'?'T007':'T013'));
 const identity=photo?photo.image_id+':'+photo.sha256:'';
 const binding='tomato-models:'+identity,inspectionOpen=Boolean(photo)&&store.isPanelOpen(binding,'inspect');
 const crop=()=>navigate(savedTrialPath({caseId:chosen,comparisonId:'crop',panel:'compare',predictFirst}));
 const evidence=()=>{if(photo)navigate(modelsEvidencePath(photo));};
 return <section className="tomato-question-opening models-comparison" aria-label="Tomato research opening">
  <ModelsCompareStage photo={photo} source={data?.source} status={failedIdentity===identity&&photo?'Original photograph unavailable. Saved facts remain accessible.':error||'Checking the exact retained photograph…'} imageFailed={Boolean(photo)&&failedIdentity===identity} retryAvailable={Boolean(error)} onImageFailure={()=>setFailedIdentity(identity)} onRetry={()=>{setFailedIdentity('');retry();}} inspectionOpen={inspectionOpen} onInspect={()=>store.setPanel(binding,'inspect',true)} onClose={()=>store.setPanel(binding,'inspect',false)} onCrop={crop} onEvidence={evidence}/>
  <fieldset className="mc-case-choices"><legend>Two illustrative exposed cases · choose either</legend>{(['E02','E01'] as const).map(id=>{const p=data?.historical.photos.find(p=>p.case_id===id);return <label key={id} data-saved-test-choice={id}><input type="radio" name="saved-test-case" value={id} checked={chosen===id} disabled={!p} onChange={()=>store.selectReference(OPENING_CASE_REFERENCE,id)}/>{p&&<img src={p.image_url} alt=""/>}<span>{id+' / '+(id==='E01'?'T007':'T013')}<small>{id==='E01'?'A shared failure':'A recorded disagreement'} · reference: {p?reviewLabel(p.reference):'awaiting source check'}</small></span></label>;})}</fieldset>
  <div className="mc-case-tools"><label className="claim-opening-predict"><input type="checkbox" checked={predictFirst} onChange={e=>store.selectReference(OPENING_PREDICT_REFERENCE,e.currentTarget.checked?'predict':'direct')}/>Predict before the crop reveal <span>Optional; no guess required.</span></label><button disabled={!photo} onClick={crop}>Compare saved views →</button></div>
  <p className="experiment-panel-context">Two illustrative cases from 138 exposed development photographs—not an independent field test. Native crop trials have their own separate baselines. <button disabled={!photo} onClick={evidence}>Follow the saved evidence →</button></p>
  <details className="review-opening-more"><summary>Other tools and study context</summary><div className="review-tools"><button onClick={choose}>Start with Tomato ↗</button><button onClick={()=>navigate(PUBLIC_CHECK_PATH)}>See the public-photo check ↗</button><button disabled={openingExample} onClick={retained}>{openingExample?'Checking recorded example…':'Open retained example'}</button><button onClick={()=>navigate('/tomato/context-trial?case=05&background=original')}>Open Context Trial →</button><button onClick={()=>navigate('/flowers/phases/fixed')}>Explore Flowers teaching →</button><button onClick={()=>navigate('/flowers/phases/adaptive')}>Inspect the adaptive finding →</button><button onClick={()=>navigate('/system')}>Local model readiness</button></div><p>Historical Compact used a prepared JPEG and ten views; Qwen used its recorded crop pipeline. Same photograph, different pipeline inputs—not identical pixels or architecture-only causality. No cropped Qwen result exists.</p><p>One upload illustrates operation, not the research conclusion. Choosing an image does not run the model. The three-class specialist has no healthy or unknown class. Context Trial is a separate, saved 12-photo synthetic-background screen; it is not a new physical view or a late-blight remedy.</p><p>Extra-photo and underside acquisition remain a proposal until genuine paired observations and a controlled check exist.</p></details>
 </section>;
}

function ScoreRows({item}:{item:PublicPhoto}){
 return <div className="review-class-scores" aria-label="Raw scores for all three disease labels"><p className="eyebrow">Raw scores · not calibrated certainty</p>{TOMATO_REVIEW_LABELS.map((label,i)=><div className={'review-score-row '+(label===item.predicted_label?'is-predicted':'')} key={label}><div><span>{reviewLabel(label)}</span><strong>{(item.probabilities[i]*100).toFixed(2)}%</strong></div><div className="review-score-track" aria-hidden="true"><span style={{width:item.probabilities[i]*100+'%'}}/></div></div>)}</div>;
}

export function PublicPhotoPage(props:PageProps&{data?:TomatoReviewData}){
 const {data,error,retry}=useReview(props.data),[imageFailed,setImageFailed]=useState<string>();
 const id=props.query.get('case')??'eppo-3022',diagnostic=data?.public_diagnostic,item=diagnostic?.cases.find(case_=>case_.id===id),index=diagnostic?.cases.findIndex(case_=>case_.id===id)??-1;
 const select=(caseId:string)=>props.navigate(PUBLIC_CHECK_PATH+'?case='+encodeURIComponent(caseId));
 const caller=savedTrialReturn(props.depthReturnPath);
 useEffect(()=>{if(item)props.onWorkingObject?.({id:'page:'+PUBLIC_CHECK_PATH,title:'Tomato public-photo diagnostic',origin:'saved',task:'tomato',population:'10 public photographs · 7 conservative families · not field accuracy',selection:item.title,returnTo:PUBLIC_CHECK_PATH+'?case='+item.id});},[item?.id,props.onWorkingObject]);
 if(!data)return <section className="tomato-public-check"><p className="eyebrow">Tomato · saved public-photo diagnostic</p><h1 tabIndex={-1}>Checking the saved evidence.</h1><p role="status">{error||'Loading the ten source-bound records. No new inference.'}</p>{error&&<button onClick={retry}>Check saved source</button>}<button onClick={()=>props.navigate('/tomato/live')}>Return to Tomato</button></section>;
 if(!item)return <section className="tomato-public-check"><h1 tabIndex={-1}>This exact case is not available.</h1><p>No other photograph was substituted for “{id}”.</p><button className="primary" onClick={()=>select(diagnostic!.default_case_id)}>Choose the recorded starting case</button><button onClick={()=>props.navigate('/tomato/live')}>Return to Tomato</button></section>;
 return <section className="tomato-public-check" data-public-case={item.id}>
  <header className="review-question"><p className="eyebrow">Tomato · public-photo diagnostic · saved 24 October</p><h1 tabIndex={-1}>Where did the specialist struggle?</h1><p>Late blight: <strong>4 / 7</strong> matched the publisher reference. All three misses were called Early blight.</p><p className="review-scope">10 photographs · 7 families · purposively sourced, not representative field accuracy.</p></header>
  <section className="claim-diagnostic-wall" data-diagnostic-wall aria-label="All 10 saved photographs, outcomes and reference families"><h2>All 10 saved photographs. Five disagreements.</h2><p>Publisher reference → model answer · Late 4 / 7 · Early 1 / 1 · community-reference Mold 0 / 2.</p><div className="review-photo-strip">{diagnostic!.cases.map(c=><PublicWallCard key={c.id} item={c} selected={item.id===c.id} select={select}/>)}</div></section><div data-diagnostic-wall-end/>
  <div className="public-check-stage">
   <figure className="review-observation">{imageFailed!==item.id?<img key={item.id} src={item.image_url} alt={item.title+'; publisher reference '+reviewLabel(item.reference)} onError={()=>setImageFailed(item.id)}/>:<div className="review-photo-unavailable">This exact original is unavailable. Its saved predictions are retained; no replacement photo is shown.<code>{item.sha256}</code><button onClick={()=>setImageFailed(undefined)}>Retry this exact image</button></div>}<figcaption><span>{item.title}</span><span>{item.artist}</span></figcaption></figure>
   <section className="public-check-reading" aria-label="Selected photograph's saved result">
    <p className="review-reference-tier">{item.reference_tier==='expert_publisher'?'Agricultural expert publisher':'Community publisher · label not pathology-confirmed'}</p>
    <dl className="public-check-answers"><div><dt>Publisher reference</dt><dd>{reviewLabel(item.reference)}</dd></div><div><dt>Saved model answer</dt><dd>{reviewLabel(item.predicted_label)}</dd></div></dl>
    <p className={'review-case-outcome '+(item.correct?'is-agreement':'is-disagreement')}>{item.correct?'Reference agreement on this photograph.':'The model disagrees with this reference.'}</p>
    <ScoreRows item={item}/>
    <div className="review-case-navigation"><span>{index+1} / 10 saved photographs</span><button className="primary" onClick={()=>select(diagnostic!.cases[(index+1)%10].id)}>Next photograph →</button></div>
    <p className="review-no-run">No new inference. Selecting a case only displays its saved result.</p>
   </section>
  </div>
  <section className="review-result-meaning" aria-label="What this diagnostic establishes"><h2>A real weakness—not yet an explanation.</h2><p>Two of six Late-blight photographs from expert publishers were missed too. This is not only a community-label issue. The input, class-order and model checks passed; these outcomes do not tell us whether background, framing or another factor caused the errors.</p><details><summary>Reference quality, complete counts and study limits</summary><div className="table-scroll"><table><caption>Saved diagnostic only. Do not pool with the historical 138 photographs.</caption><thead><tr><th>Publisher reference</th><th>Matched / tested</th><th>Important limitation</th></tr></thead><tbody><tr><th>Late blight</th><td>4 / 7</td><td>Three Early-blight predictions; expert-publisher subset 4 / 6</td></tr><tr><th>Early blight</th><td>1 / 1</td><td>One photograph is not class reliability</td></tr><tr><th>Leaf mold</th><td>0 / 2</td><td>Both references are community-labelled, not pathology-confirmed</td></tr></tbody></table></div><ul>{diagnostic!.limitations.map(limit=><li key={limit}>{limit}</li>)}</ul><p>“No detected prior project overlap” is limited to the retained checks. Public pretraining exposure and missing historical coverage cannot be excluded. These ten cases are now exposed; they are not an untouched test set for tuning a remedy.</p></details></section>
  <details className="review-case-source"><summary>Selected source, rights and exact saved exports</summary><p><a href={item.source_url} target="_blank" rel="noreferrer">Open {item.source_id} source ↗</a></p><p>{item.label_evidence}</p><p>{item.rights}</p><p>{item.rendition}</p><p>EPPO photographs are for the recorded educational use. Public or paper redistribution needs separate permission; this local demo is not a publication clearance.</p><dl><dt>Exact input SHA-256</dt><dd className="review-hash">{item.sha256}</dd><dt>Conservative source family</dt><dd>{item.group_id}</dd></dl><div className="review-tools"><a href={data.exports.csv} download>Export all ten · exact scores CSV</a><a href={data.exports.json} download>Export all ten · saved evidence JSON</a></div><details><summary>Selected record and source bindings</summary><pre>{JSON.stringify({case:item,source:data.source,model:diagnostic!.model},null,2)}</pre></details></details>
  <footer className="review-return"><button onClick={()=>props.navigate(caller.path,caller.restore?{restore:true}:undefined)}>{caller.restore?'← ':''}{caller.label}</button><button onClick={()=>props.navigate('/tomato/chapters/application-comparison/outcomes',{depth:true})}>Separate 138-photo historical comparison ↗</button><button className="primary" onClick={()=>props.navigate('/flowers/phases/fixed')}>Next: test the teaching →</button></footer>
 </section>;
}

function PublicWallCard({item,selected,select}:{item:PublicPhoto;selected:boolean;select:(id:string)=>void}){
 const [failed,setFailed]=useState(false);
 return <button data-diagnostic-case={item.id} data-outcome={item.correct?'agreement':'disagreement'} aria-pressed={selected} onClick={()=>{setFailed(false);select(item.id);}}>
  {failed?<span className="claim-wall-missing">Exact photograph unavailable; saved outcome retained. Select to retry this exact image.</span>:<img src={item.image_url} alt={item.title} loading="lazy" onError={()=>setFailed(true)}/>}
  <strong>{item.id}</strong><span>{reviewLabel(item.reference)} → {reviewLabel(item.predicted_label)}</span><b>{item.correct?'Reference agreement':'Disagreement'}</b><small>{item.reference_tier==='expert_publisher'?'Expert publisher':'Community publisher'} · family {item.group_id}</small>
 </button>;
}
