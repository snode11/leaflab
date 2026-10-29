import React,{useEffect,useLayoutEffect,useRef,useState,useSyncExternalStore,type RefObject} from 'react';
import type {DemoResult,Task} from '../live';
import type {Navigate} from '../types';
import {guideModels} from './contracts';
import {taskCatalogue,type GuideReference,type GuideTaskCatalogue} from './catalogue';
import {FieldGuideSession,type FieldGuideSnapshot,type GuideCompleted} from './session';
import {focusGuideSurface} from './focus';

export interface FieldGuideProps {task:Task;navigate:Navigate;session:FieldGuideSession;parentBusy?:boolean}
interface ReferenceSelection {reference:GuideReference;resultId:string;trigger:HTMLElement}
interface BodyProps extends FieldGuideProps {
 snapshot:FieldGuideSnapshot;surfaceRef?:RefObject<HTMLElement|null>;revealing?:boolean;
 referenceArm?:'A'|'B';onReferenceArm?:(arm:'A'|'B')=>void;
 reference?:ReferenceSelection;onReference?:(reference:GuideReference,trigger:HTMLElement)=>void;
 onCloseReference?:(button:HTMLElement)=>void;referenceRef?:RefObject<HTMLElement|null>;onInteraction?:()=>void;
}
const display=(result:DemoResult)=>result.prediction.display_name||result.prediction.label;
const short=(id:string)=>id.slice(0,12);
const score=(value:number)=>value.toFixed(4);

interface ImageProps {src:string;alt:string;className?:string;retryable?:boolean}
export function GuideImageBody({src,alt,className,retryable=true,failed,retry,onError,onRetry}:ImageProps&{failed:boolean;retry:number;onError:()=>void;onRetry:()=>void}){
 return failed?<span role={retryable?'group':'img'} aria-label={alt||'Unavailable example thumbnail'} className={'fg-image-unavailable '+(className??'')}><span>Exact image unavailable. No replacement was used.</span>{retryable&&<button type="button" onClick={event=>{focusGuideSurface(event.currentTarget);onRetry();}}>Retry exact image</button>}</span>:<img key={retry} src={src} alt={alt} className={className} onError={onError}/>;
}
function ExactImage({src,alt,className,retryable=true}:ImageProps){
 const [failed,setFailed]=useState(false),[retry,setRetry]=useState(0);
 return GuideImageBody({src,alt,className,retryable,failed,retry,onError:()=>setFailed(true),onRetry:()=>{setFailed(false);setRetry(value=>value+1);}});
}
function ExampleControls({task,session,catalogue,selected}:{task:Task;session:FieldGuideSession;catalogue?:GuideTaskCatalogue;selected?:string}){
 if(!catalogue)return null;
 return <><div className="fg-example-heading"><strong>All {catalogue.examples.length} {task==='tomato'?'public-photo examples':'supplied research examples'}</strong><span>Previously examined · includes misses · Scroll sideways ↔</span></div><nav className="fg-examples" aria-label="Choose a supplied example photograph">{catalogue.examples.map(example=><button type="button" key={example.id} aria-pressed={selected===example.id} onClick={()=>void session.selectExample(task,example.id)} title={example.title+' · previously examined example'}><ExactImage key={example.image_url} src={example.image_url} alt="" retryable={false}/><span><span className="fg-example-title">{example.title}</span><small>{example.saved_outcome?(example.saved_outcome.candidate_correct?'Recorded correction':'Recorded regression'):'Source-labelled example'}</small></span></button>)}</nav></>;
}
function ResultPanel({task,done,current,catalogue,session,revealing,onReference,referenceArm='B',onReferenceArm}:{task:Task;done:GuideCompleted;current:boolean;catalogue?:GuideTaskCatalogue;session:FieldGuideSession;revealing?:boolean;onReference?:(reference:GuideReference,trigger:HTMLElement)=>void;referenceArm?:'A'|'B';onReferenceArm?:(arm:'A'|'B')=>void}){
 const models=guideModels(done.result),entries=Object.entries(models),main=models.B??models.tomato;
 const example=catalogue?.examples.find(row=>row.id===done.exampleId&&row.sha256===done.image.sha256);
 const referenceModel=models[referenceArm]??main,references=catalogue?.references.filter(row=>row.class_id===referenceModel.prediction.class_id)??[];
 const label=(classId:number)=>catalogue?.class_names[classId]??(task==='tomato'?['Early blight','Late blight','Leaf mold'][classId]:'Class '+classId);
 function download(){const blob=new Blob([JSON.stringify(session.export(task),null,2)+'\n'],{type:'application/json'}),url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='leaflab-'+task+'-'+done.id+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 return <article className={'fg-result '+(!current?'fg-previous':'')} data-guide-result={done.id} data-guide-reveal={revealing?'true':undefined}>
  <div className="fg-result-top"><span className={'fg-origin '+(done.presentationOrigin==='saved_replay'?'fg-origin-saved':'')}>{done.presentationOrigin==='saved_replay'?'Saved research replay':'Actual local inference'}</span><button type="button" className="fg-text-button" onClick={download}>Export result ↗</button></div>
  {!current&&<div className="fg-previous-note"><strong>Previous completed result</strong><span>For {done.image.name} · input {short(done.image.sha256)}. It is not an answer for the new selection or failed request.</span></div>}
  {done.presentationOrigin==='saved_replay'&&<p className="fg-saved-note">No new inference. This is the explicitly opened, retained answer for this exact example.</p>}
  <p className="fg-eyebrow">{task==='flowers'?'B · Matching-view teaching':'The model’s category'}</p><h2>{display(main)}</h2>
  <div className="fg-answer-score"><strong>{score(main.prediction.probabilities[main.prediction.class_id])}</strong><span>uncalibrated class score · 0–1<br/>not confidence</span></div>
  {example?<p className="fg-reference-label"><span>{task==='flowers'?'Dataset reference':'Public-source reference · not a confirmed diagnosis'}</span><strong>{example.reference.display_name}</strong><small>{example.reference.source} · {example.reference.tier}</small></p>:<p className="fg-upload-note">No reference label for this upload. The model can still choose a known class for an unfamiliar image.</p>}
  {task==='flowers'&&<div className="fg-pair" aria-label="Actual A and B answers on identical input bytes">{entries.map(([arm,result])=><div key={arm} className={'fg-arm fg-arm-'+arm}><span>{arm==='A'?'A · Ordinary':'B · Matching-view'}</span><strong>{display(result)}</strong><small>{score(result.prediction.probabilities[result.prediction.class_id])} class score{example?' · '+(result.prediction.class_id===example.reference.class_id?'matches reference':'differs from reference'):''}</small></div>)}<p>{models.A.prediction.class_id===models.B.prediction.class_id?'Same top class.':'Different top classes.'} Two separately trained students; identical uploaded bytes. No teacher or controller runs here.</p></div>}
  <section className="fg-references" aria-label="Training catalogue references"><div className="fg-section-heading"><h3>Training catalogue</h3><span>{task==='flowers'?'For '+referenceArm+'’s class':'For the predicted class'}</span></div><p>Visual class references, not similarity search or evidence of what the model attended to.</p>
   {task==='flowers'&&<div className="fg-reference-arms" aria-label="Choose the predicted class to reference">{(['A','B'] as const).map(arm=><button type="button" key={arm} aria-pressed={referenceArm===arm} onClick={()=>onReferenceArm?.(arm)}>{arm} predicted class</button>)}</div>}
   {references.length?<div className="fg-reference-grid">{references.map(reference=><div className="fg-reference-card" key={reference.id}><ExactImage key={reference.image_url} src={reference.image_url} alt={'Training reference: '+reference.display_name}/><button type="button" onClick={event=>onReference?.(reference,event.currentTarget)}>Compare this reference ↗</button><small>{reference.credit}</small></div>)}</div>:<p className="fg-unavailable">No catalogue photograph is available for this class. No other-class image was substituted.</p>}
  </section>
  <details className="fg-score-details"><summary>{task==='flowers'?'All 102 class scores':'All 3 class scores'}</summary><p>Raw closed-set scores on a 0–1 scale. Neither calibration nor an unknown-input test.</p><div className="fg-score-table"><table><thead><tr><th scope="col">Class</th>{entries.map(([arm])=><th key={arm} scope="col">{task==='flowers'?arm:'Score'}</th>)}</tr></thead><tbody>{main.prediction.probabilities.map((_,classId)=><tr key={classId}><th scope="row">{label(classId)}</th>{entries.map(([arm,result])=><td key={arm}>{score(result.prediction.probabilities[classId])}</td>)}</tr>)}</tbody></table></div></details>
  {task==='flowers'&&<details className="fg-input-details"><summary>See the 10 actual prepared input views</summary><div className="fg-view-grid">{main.views.map(view=><figure key={view.index}><ExactImage key={view.rgb_sha256+view.index} src={'data:'+view.mime+';base64,'+view.data_base64} alt={view.kind+' input '+view.index}/><figcaption>{view.index===0?'Overview':'Detail '+view.index}</figcaption></figure>)}</div><p>One overview + nine fixed regions. Captured preprocessing, not attention or per-view predictions. A and B received these same pixels.</p></details>}
  <details className="fg-receipt"><summary>Request, model and source receipt</summary><dl><dt>Request</dt><dd>{done.id}</dd><dt>Input SHA-256</dt><dd>{done.image.sha256}</dd><dt>Origin</dt><dd>{done.presentationOrigin}</dd><dt>Service elapsed</dt><dd>{done.result.timing.total_seconds.toFixed(3)} s · {done.result.timing.scope}</dd></dl>{entries.map(([arm,result])=><div key={arm}><h4>{task==='flowers'?arm:'Tomato'} · {result.model.id}</h4><p>Checkpoint {result.model.checkpoint_sha256}</p><p>{result.runtime.device} · {result.runtime.dtype} · {result.runtime.threads} threads{result.model.selected_epoch!==undefined?' · selected epoch '+result.model.selected_epoch:''}</p></div>)}{example&&<p>Photo: {example.credit}. {example.rights}</p>}<p>Native CPU elapsed time is not a GPU/benchmark speed comparison. No new training or empirical accuracy claim.</p></details>
 </article>;
}

/** Pure view for generated contract tests; the wrapper owns mount/poll effects. */
export function FieldGuideBody({task,navigate,session,snapshot,parentBusy=false,surfaceRef,revealing,reference,onReference,onCloseReference,referenceRef,onInteraction,referenceArm,onReferenceArm}:BodyProps){
 const row=snapshot.tasks[task],catalogue=taskCatalogue(snapshot.catalogue,task),done=row.completed,current=session.isCurrent(task);
 const busy=parentBusy||session.busy(),waiting=row.request&&['submitting','queued','running'].includes(row.request.phase),unresolved=row.request&&['uncertain','interrupted'].includes(row.request.phase);
 const selectedExample=catalogue?.examples.find(example=>example.id===row.exampleId&&example.sha256===row.image?.sha256);
 const runDisabled=!row.image||!!row.inputError||row.reading||!row.ready||row.checking||busy;
 function files(files:FileList|null){if(!files||!files.length)return;if(files.length!==1){session.rejectInput(task);return;}void session.select(task,files[0]);}
 return <section className="field-guide" data-guide-workspace="true" ref={surfaceRef} tabIndex={-1} aria-labelledby="field-guide-title" onPointerDownCapture={onInteraction} onKeyDownCapture={onInteraction}>
  <header className="fg-topbar"><a className="fg-brand" href="#/tomato/guide" onClick={event=>{event.preventDefault();navigate('/tomato/guide');}}><svg viewBox="0 0 30 32" aria-hidden="true"><path d="M27 2C12 1 2 8 4 19c11 3 21-4 23-17Z" fill="currentColor"/><path d="M2 30C8 18 14 11 23 5" fill="none" stroke="currentColor" strokeWidth="2"/></svg>LeafLab <span>Tomato + Flowers</span></a><span className="fg-mode"><i/>Local image → visual guide</span></header>
  <div className="fg-heading"><div><p className="fg-eyebrow">One photograph. A label you can question.</p><h1 id="field-guide-title">{task==='tomato'?'Read this leaf.':'What flower is this?'}</h1></div><nav className="fg-tasks" aria-label="Choose research task">{(['tomato','flowers'] as const).map(value=><button key={value} type="button" data-guide-task={value} aria-pressed={value===task} onClick={()=>navigate('/'+value+'/guide')}><span aria-hidden="true">{value==='tomato'?'↟':'✿'}</span><span>{value==='tomato'?'Tomato':'Flowers'}<small>{value==='tomato'?'Leaf conditions':'Teaching study'}</small></span></button>)}</nav></div>
  <div className="fg-stage">
   <div className="fg-photo-column">
    <div className={'fg-photo '+(!row.image?'fg-photo-empty':'')} onDragOver={event=>event.preventDefault()} onDrop={event=>{event.preventDefault();files(event.dataTransfer.files);}} aria-label="Selected unchanged photograph and upload drop area">
     {row.image?<ExactImage key={row.image.sha256} src={row.image.preview} alt={row.image.name+' · unchanged selected photograph'}/>:<div className="fg-photo-invitation"><span aria-hidden="true">↟</span><h2>A photograph<br/>starts the guide.</h2><p>Drop a photo here, choose a file,<br/>or select a supplied example below.</p></div>}
     {row.image&&<span className="fg-photo-chip">{selectedExample?'Supplied research example':'Your photograph'} · unchanged</span>}
     <button type="button" className="fg-run" data-guide-run="true" disabled={runDisabled} onClick={async event=>{focusGuideSurface(event.currentTarget);await session.submit(task);}}><span>{row.reading?'Reading image…':waiting?'Local request '+row.request!.phase+'…':unresolved?'Known request unresolved':busy?'Another local request is active':task==='tomato'?'Read this leaf':'Compare A and B'}</span><span aria-hidden="true">↗</span></button>
    </div>
    <div className="fg-photo-caption"><span>Unchanged input · {row.image?short(row.image.sha256)+' · '+Math.ceil(row.image.bytes/1024)+' KiB':'No image selected'}</span><label className="fg-file-label">Choose your photo<input type="file" accept="image/jpeg,image/png,image/webp" aria-label={'Choose a '+task+' photograph'} onChange={event=>{files(event.currentTarget.files);event.currentTarget.value='';}} aria-describedby="field-guide-input-help"/></label></div>
    <p className="fg-input-help" id="field-guide-input-help">One JPEG, PNG or WebP · up to 8 MiB · no crop or re-encoding.</p>
    {row.inputError&&<p role="alert" className="fg-error">{row.inputError}</p>}
    <ExampleControls task={task} session={session} catalogue={catalogue} selected={row.exampleId}/>
    {selectedExample?.saved_result&&<button type="button" className="fg-text-button fg-saved-action" disabled={busy||row.reading} onClick={()=>session.showSaved(task)}>View saved answer · no inference</button>}
    <div className="fg-readiness"><span className={row.ready?'is-ready':''}>{row.checking?'Checking local availability…':row.ready?'Local service available':row.readinessReason??'Local availability has not been checked.'}</span><button type="button" disabled={row.checking} onClick={event=>{focusGuideSurface(event.currentTarget);void session.check(task);}}>Check service</button></div>
    {snapshot.catalogueError&&<div className="fg-catalogue-error"><p>{snapshot.catalogueError}</p><button type="button" disabled={snapshot.catalogueLoading} onClick={event=>{focusGuideSurface(event.currentTarget);void session.loadCatalogue();}}>Retry exact catalogue</button></div>}
   </div>
   <div className="fg-guide-column">
    <p className="fg-job-status" role="status" aria-live="polite" aria-atomic="true">{waiting?'Actual local request · '+row.request!.phase+' · '+short(row.request!.id):row.request?.error??(done?current?'Result bound to this exact photograph.':'The retained result below belongs to its earlier input.':'No model has run for this selection.')}</p>
    {unresolved&&<div className="fg-recovery"><p>Acceptance or result identity is unresolved. Recover <code>{row.request!.id}</code>. A new POST will not be sent.</p><button type="button" disabled={row.request!.recovering} onClick={event=>{focusGuideSurface(event.currentTarget);void session.recover(task);}}>{row.request!.recovering?'Recovering known ID…':'Recover known request'}</button></div>}
    {done?<ResultPanel key={task+done.id+done.presentationOrigin} task={task} done={done} current={current} catalogue={catalogue} session={session} revealing={revealing} onReference={onReference} referenceArm={referenceArm} onReferenceArm={onReferenceArm}/>:<div className="fg-guide-empty"><span className="fg-empty-mark" aria-hidden="true">←</span><p className="fg-eyebrow">Your photo → local model → visual guide</p><h2>{task==='tomato'?<>A category to compare.<br/>Not a diagnosis.</>:<>One photo.<br/>Two actual answers.</>}</h2><p>{task==='tomato'?'The compact model chooses among Early blight, Late blight and Leaf mold. Compare the actual score with labelled training photographs.':'Run the ordinary and matching-view students on identical photo bytes, then compare their labels and raw class scores.'}</p><div className="fg-empty-flow"><span>Photograph</span><i>→</i><span>{task==='flowers'?'A + B':'Compact model'}</span><i>→</i><span>Class references</span></div><p className="fg-empty-limit">Uncalibrated closed-set scores. Familiar-looking output is not proof that an unfamiliar input belongs to a known class.</p></div>}
   </div>
  </div>
  {reference&&done&&reference.resultId===done.id&&<section className="fg-reference-comparison" ref={referenceRef} tabIndex={-1} aria-label="Compare result input with a training reference" onKeyDown={event=>{if(event.key==='Escape'){event.stopPropagation();onCloseReference?.(event.currentTarget);}}}><div className="fg-section-heading"><h2>Photo beside a class reference</h2><button type="button" onClick={event=>onCloseReference?.(event.currentTarget)}>Close comparison</button></div><div><figure><ExactImage key={done.image.sha256} src={done.image.preview} alt="Exact photograph for this result"/><figcaption>Result input · {short(done.image.sha256)}{!current?' · previous input':''}</figcaption></figure><figure><ExactImage key={reference.reference.image_url} src={reference.reference.image_url} alt={'Training reference: '+reference.reference.display_name}/><figcaption>{reference.reference.display_name} · training catalogue</figcaption></figure></div><p>{reference.reference.credit}. {reference.reference.rights}</p><p>Not a nearest neighbour, attention map, segmentation, or evidence of the reason for this answer.</p></section>}
  <section className={'fg-research-strip '+(task==='tomato'?'fg-tomato-scope':'')} aria-label="Research context, separate from this image result">{task==='flowers'?<><div><p className="fg-eyebrow">The separate teaching study</p><h3>Can better teaching<br/>help a small model?</h3><p>Same architecture, separately trained checkpoints. Teacher used in earlier training, not this inference.</p></div><div className="fg-benchmark"><span>Whole-study mean macro recall</span><p><strong>86.82%</strong><i>→</i><strong>91.21%</strong><b>+4.40 pp</b></p><small>6,149 photographs · 102 classes · 3 fitted seeds.<br/>Not accuracy for this upload or the live A17/B17 pair.</small></div><div><h4>Better overall. Some new mistakes.</h4><p>1,182 corrections · 417 regressions.<br/>Seed–photo records, not unique photographs.</p></div></>:<><div><p className="fg-eyebrow">Tomato · practical application</p><h3>Three known categories.<br/>Real limits stay visible.</h3></div><p>Source labels are not confirmed diagnoses. The historical public-photo screen matched 5/10 source labels; this upload does not change that finding.</p><p>No healthy-versus-diseased screening, treatment advice, unknown-input rejection, or general field reliability claim.</p></>}</section>
  <footer className="fg-footer"><p>Private educational prototype · raw scores are not confidence.<br/>Training catalogue references are not similarity-search results.</p><nav aria-label="Explore research and existing tools"><span>Explore</span><a href={'#'+(catalogue?.study_path??('/'+task+'/light-table'))} onClick={event=>{event.preventDefault();navigate(catalogue?.study_path??('/'+task+'/light-table'));}}>Research &amp; sources ↗</a><a href={'#/'+task+'/light-table'} onClick={event=>{event.preventDefault();navigate('/'+task+'/light-table');}}>Existing tools ↗</a></nav></footer>
 </section>;
}

/** Mount: metadata GETs + one exact example image. Only the button sends POST.
 * Queued/running jobs poll their own known IDs (GET); interrupted/uncertain
 * requests stop polling and require explicit recovery, never resubmission.
 */
export function FieldGuide({task,navigate,session,parentBusy}:FieldGuideProps){
 const snapshot=useSyncExternalStore(session.subscribe,session.getSnapshot,session.getSnapshot),row=snapshot.tasks[task];
 const surface=useRef<HTMLElement|null>(null),referenceSurface=useRef<HTMLElement|null>(null),seen=useRef({task,id:row.completed?.id});
 const [reference,setReference]=useState<ReferenceSelection>(),[revealing,setRevealing]=useState(false),current=session.isCurrent(task);
 const [armSelection,setArmSelection]=useState<{id?:string;arm:'A'|'B'}>({arm:'B'}),referenceArm=armSelection.id===row.completed?.id?armSelection.arm:'B';
 useEffect(()=>{void session.check(task);if(!session.getSnapshot().catalogue&&!session.getSnapshot().catalogueError)void session.loadCatalogue();},[task,session]);
 const first=taskCatalogue(snapshot.catalogue,task)?.examples[0];
 useEffect(()=>{if(first&&!row.image&&!row.reading&&!row.inputError)void session.selectExample(task,first.id);},[task,session,first,row.image,row.reading,row.inputError]);
 useEffect(()=>{
  const pending=(['tomato','flowers'] as const).filter(value=>{const request=snapshot.tasks[value].request;return request&&!request.recovering&&['queued','running'].includes(request.phase);});
  if(!pending.length)return;const timer=setTimeout(()=>{for(const value of pending)void session.recover(value);},1000);return()=>clearTimeout(timer);
 },[session,snapshot.tasks.tomato.request,snapshot.tasks.flowers.request]);
 useEffect(()=>{setReference(undefined);},[task,row.completed?.id]);
 useLayoutEffect(()=>{if(reference&&reference.trigger.ownerDocument.activeElement===reference.trigger)referenceSurface.current?.focus({preventScroll:true});},[reference]);
 useEffect(()=>{
  const previous=seen.current;seen.current={task,id:row.completed?.id};setRevealing(false);
  const element=surface.current,win=element?.ownerDocument.defaultView,doc=element?.ownerDocument;if(!element||!win||!doc||previous.task!==task||previous.id===row.completed?.id||!current||row.completed?.presentationOrigin!=='live_inference')return;
  const media=win.matchMedia?.('(prefers-reduced-motion: reduce)'),shell=element.closest('[data-reduce-motion]');
  if(doc.hidden||media?.matches||shell?.getAttribute('data-reduce-motion')==='true')return;
  const stop=()=>setRevealing(false),preference=()=>{if(media?.matches||shell?.getAttribute('data-reduce-motion')==='true')stop();};
  setRevealing(true);const timer=setTimeout(stop,450),observer=shell&&typeof win.MutationObserver==='function'?new win.MutationObserver(preference):undefined;
  observer?.observe(shell!,{attributes:true,attributeFilter:['data-reduce-motion']});media?.addEventListener('change',preference);win.addEventListener('resize',stop);doc.addEventListener('visibilitychange',stop);
  return()=>{clearTimeout(timer);observer?.disconnect();media?.removeEventListener('change',preference);win.removeEventListener('resize',stop);doc.removeEventListener('visibilitychange',stop);};
 },[task,row.completed?.id,current]);
 function closeReference(button:HTMLElement){if(button.ownerDocument.activeElement===button||referenceSurface.current?.contains(button.ownerDocument.activeElement)){if(reference?.trigger.isConnected)reference.trigger.focus({preventScroll:true});else surface.current?.focus({preventScroll:true});}setReference(undefined);}
 return <FieldGuideBody task={task} navigate={navigate} session={session} snapshot={snapshot} parentBusy={parentBusy} surfaceRef={surface} referenceRef={referenceSurface} revealing={revealing} reference={reference} onReference={(value,trigger)=>setReference({reference:value,resultId:row.completed!.id,trigger})} onCloseReference={closeReference} referenceArm={referenceArm} onReferenceArm={arm=>setArmSelection({id:row.completed?.id,arm})} onInteraction={()=>setRevealing(false)}/>;
}
