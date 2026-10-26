import {useEffect,useRef,useState} from 'react';
import type {PageProps} from './types';
import type {Attempt,DemoResult,PreparedImage,Task} from './live';
import {LiveSession} from './live';
import {Arrow,Exact,Failure,Origin,ScoreRail,ScoreTable,TomatoScores,classLabel,downloadJson,resultReceipt,useSession} from './components';
import {FlowersInspector} from './demo-experience/FlowersInspector';
import {specimenDisplay,type SpecimenDisplay,type SpecimenDisplayMemory} from './studio/specimen-display';
import {openRetainedView,recoverPresentedResult} from './walk/assets';
import {attemptOrigin,recordedTiming} from './walk/origins';
import {TomatoOpening} from './TomatoReview';

type LiveProps=PageProps & {session:LiveSession;externalBusy?:boolean;experiment?:{completedInputs:number;regionAttempts:number;active?:{phase:string;path:string}}};
const title=(task:string)=>task==='flowers'?'Flowers':'Tomato';
const phaseMessage=(attempt?:Attempt)=>attempt?({
  submitting:'Submitting this attempt.',uncertain:'Submission status not confirmed. Check this same attempt.',
  queued:'Queued for the local worker.',running:'Running locally.',interrupted:'Polling interrupted. The known job may still be running.',
  completed:'This local attempt completed.',failed:'Attempt failed.',rejected:'Result identity could not be verified.',
  unavailable:'This job is no longer available in this session.',
}[attempt.phase]):'No result for this photograph yet.';

function SpecimenViewport({image,task,choose,onError,memory,studio=false}:{image?:PreparedImage;task:Task;choose:()=>void;onError:()=>void;memory:SpecimenDisplayMemory;studio?:boolean}) {
  const [,redraw]=useState(0),[natural,setNatural]=useState({width:0,height:0});
  const {fit,zoom}=memory.get(image);
  const display=(patch:Partial<SpecimenDisplay>)=>{if(image){memory.set(image,patch);redraw(value=>value+1);}};
  useEffect(()=>{setNatural({width:0,height:0});},[image?.sha256]);
  return <div className="optical-stage"><div className="registration" aria-hidden="true"/>
    {image?<div className={'specimen-viewport '+(!fit?'native-image':'')} tabIndex={0} role="region" aria-label="Original image display; scroll to pan at native scale"><img key={image.sha256} className="original-image" src={image.preview} alt={'Actual original '+title(task)+' upload; display only'} onLoad={e=>setNatural({width:e.currentTarget.naturalWidth,height:e.currentTarget.naturalHeight})} onError={onError} style={fit?undefined:{width:natural.width?natural.width*zoom:undefined,height:natural.height?natural.height*zoom:undefined}}/></div>:studio&&task==='tomato'?<div className="studio-specimen-placeholder"><div className="studio-leaf-illustration" role="img" aria-label="Generated botanical illustration; not an uploaded or classified specimen"/><span className="studio-artwork-label">Illustration only · not submitted or classified</span><div className="studio-illustration-caption"><strong>Choose a tomato leaf photograph.</strong><p>A real run begins with your own image.<br/>JPEG, PNG or WebP · up to8MiB · local only.</p><button onClick={choose}>Choose image <Arrow/></button></div></div>:<div className="empty-specimen"><span className="aperture-large" aria-hidden="true">⌖</span><h2>{task==='tomato'?'Choose a tomato leaf photograph.':'Place a flower image on the bench.'}</h2><button onClick={choose}>Choose image <Arrow/></button><p>One JPEG, PNG or WebP · up to8MiB.<br/>No upload leaves this local application.</p></div>}
    <div className="optical-caption"><span title={image?.name}>{image?'Original · '+image.name:'One image. An inspectable result.'}</span>{image&&<div className="zoom-controls"><button aria-pressed={fit} onClick={()=>display({fit:true,zoom:1})}>Fit</button><button aria-pressed={!fit&&zoom===1} onClick={()=>display({fit:false,zoom:1})}>100%</button><button aria-label="Zoom out" onClick={()=>display({fit:false,zoom:Math.max(.5,zoom-.25)})}>−</button><button aria-label="Zoom in" onClick={()=>display({fit:false,zoom:Math.min(4,zoom+.25)})}>+</button></div>}</div>
    {!fit&&<span className="cropped-label">Native {Math.round(zoom*100)}% · scroll to pan · request bytes unchanged</span>}
  </div>;
}
function FlowersCapture({result,original,selected,inspect}:{result?:DemoResult;original:boolean;selected:number;inspect:(index:number)=>void}) {
  if(!result)return <section className="flowers-capture capture-placeholder" aria-label="Captured inputs not yet available"><p className="eyebrow">Original → overview → details</p><h2>Captured inputs appear after a completed run.</h2><p>One overview and nine overlapping details are returned by this model. No inputs have been captured for this photograph yet.</p></section>;
  const plate=(index:number)=>{
    const view=result.views[index];
    return <button key={view.id} className={'capture-preview '+(index===0?'capture-overview':'')} data-captured-index={index} aria-pressed={selected===index} aria-label={'Inspect Flowers '+(index===0?'captured overview':'detail '+index)+' · actual returned input'} onClick={()=>inspect(index)}><img src={'data:'+view.mime+';base64,'+view.data_base64} alt={'Actual Flowers '+view.kind+' input '+index}/><span>{index===0?'Captured overview':String(index).padStart(2,'0')+(selected===index?' · Selected':'')}</span></button>;
  };
  return <section className={'flowers-capture '+(!original?'capture-nine-only':'')} aria-label="Actual captured Flowers inputs">{original&&plate(0)}<div className="capture-nine">{result.views.slice(1).map(v=>plate(v.index))}</div><p className="capture-caption">Nine details · returned 224px inputs, not attention</p></section>;
}
export function Bench(props:LiveProps & {jobId?:string}) {
  const {session,navigate,onReceipt,jobId}=props,s=useSession(session),experience=props.presentation===true;
  const file=useRef<HTMLInputElement>(null),reattachFile=useRef<HTMLInputElement>(null),mounted=useRef(true),exampleEpoch=useRef(0);
  const [error,setError]=useState(''),[attaching,setAttaching]=useState(false),[recovery,setRecovery]=useState(0),[openingExample,setOpeningExample]=useState(false);
  const requested=props.route.startsWith('/flowers/')?'flowers':props.route.startsWith('/tomato/')?'tomato':props.query.get('task'),pendingTask:Task=requested==='tomato'||requested==='flowers'?requested:s.task;
  const pendingImage=pendingTask===s.task?s.image:s.pending?.[pendingTask];
  const a=jobId?s.attempts.find(x=>x.command===jobId):[...s.attempts].reverse().find(x=>x.presentationOrigin!=='retained'&&x.task===pendingTask&&x.sha256===pendingImage?.sha256);
  const task=jobId?a?.task:pendingTask,result=a?.result,original=jobId?a?.image:pendingImage;
  const info=s.readiness?.tasks.find(t=>t.task_id===task),busy=session.busy();
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
  useEffect(()=>{exampleEpoch.current++;setOpeningExample(false);},[props.route]);
  useEffect(()=>{
    if(!jobId||a&&!(a.phase==='completed'&&!a.result))return;
    let active=true;setError('');
    void recoverPresentedResult(jobId,session).catch(e=>{if(active)setError(e instanceof Error?e.message:'Known result unavailable.');});
    return()=>{active=false;};
  },[jobId,a?.phase,a?.result,session,recovery]);
  useEffect(()=>{if(s.inputError)document.getElementById('specimen-input-error')?.focus({preventScroll:true});},[s.inputError]);
  async function reattach(selected?:File){
    if(!selected||!jobId)return;setAttaching(true);setError('');
    try{await session.reattachOriginal(jobId,selected);}catch(e){if(mounted.current)setError(e instanceof Error?e.message:'Original could not be reattached.');}
    finally{if(mounted.current)setAttaching(false);if(reattachFile.current)reattachFile.current.value='';}
  }
  if(!task||jobId&&a&&['unavailable','rejected'].includes(a.phase)&&!result)return <section className="page-padding known-result-unavailable"><h1 className="editorial-question" tabIndex={-1}>This result is not available.</h1><p role="status">{error||a?.error||'Loading the known result. Its task comes from the job, not the URL selector.'}</p><div className="button-row"><button onClick={()=>setRecovery(x=>x+1)}>Check known result</button><button onClick={()=>navigate('/tomato/live')}>Open Tomato</button><button onClick={()=>navigate('/flowers/live')}>Open Flowers</button></div><p>No original, other upload or saved answer is substituted.</p></section>;
  const choose=()=>file.current?.click();
  const selectFile=(selected:File)=>{exampleEpoch.current++;setOpeningExample(false);session.setTask(task);void session.select(selected);if(jobId)navigate('/'+task+'/live');};
  const fileInput=<input className="sr-only" ref={file} id="specimen-file" type="file" accept="image/jpeg,image/png,image/webp" aria-label={'Choose a local '+title(task)+' specimen image'} onChange={e=>{const selected=e.target.files?.[0];if(selected)selectFile(selected);}}/>;
  async function retained(){if(!task)return;const epoch=++exampleEpoch.current;setError('');setOpeningExample(true);try{await openRetainedView(task,session,path=>navigate(path),()=>mounted.current&&exampleEpoch.current===epoch);}catch(e){if(mounted.current&&exampleEpoch.current===epoch)setError(e instanceof Error?e.message:'Retained example unavailable.');}finally{if(mounted.current&&exampleEpoch.current===epoch)setOpeningExample(false);}}
  const run=()=>{
    if(a&&['uncertain','interrupted'].includes(a.phase)){void session.retry();return;}
    if(props.externalBusy)return;
    if(!original)return;
    session.setTask(task);session.selectPrepared(original);navigate('/'+task+'/live');void session.submit();
  };
  const inspect=(index:number)=>{if(!result)return;session.setInspection(result.request_id,{viewIndex:index});navigate('/flowers/live/jobs/'+result.request_id+'/inputs');};
  const missing=Boolean(result&&!original),selected=a?.viewIndex??0;
  const latest=[...s.attempts].reverse().find(x=>x.task===task&&x.phase==='completed'&&x.command!==a?.command);
  const active=s.attempts.find(x=>['submitting','queued','running','uncertain','interrupted'].includes(x.phase));
  const canCheck=a&&['uncertain','interrupted'].includes(a.phase);
  const blocked=canCheck?false:!original||!info?.ready||busy||s.reading||Boolean(props.externalBusy);
  const action=canCheck?'Check this attempt':result?'Run specimen again':a?.phase==='failed'?'Try again · new attempt':experience?'Run specialist':task==='tomato'?'Run leaf':'Run specimen';
  const savedComparison=<section className="et-saved-entrance"><p>The live result answers one image.<br/>The research compares retained outcomes.</p><button onClick={()=>navigate('/tomato/chapters/application-comparison/outcomes')}>Open saved comparison →</button></section>;
  const docket=<aside className="result-docket attached-receipt">
    {result?<div className="bench-result"><div className="result-origin"><span className="origin-label">{attemptOrigin(a)}</span><span>Completed</span><span className="result-timing" aria-label={'Recorded execution total runtime: '+result.timing.total_seconds.toFixed(2)+' seconds'} title={result.timing.scope}>{result.timing.total_seconds.toFixed(2)}s {recordedTiming(a)}</span></div><h2 className="result-name">{result.prediction.display_name||result.prediction.label}</h2><p className="score-qualification">{task==='tomato'?'Uncalibrated model scores across three disease labels.':'Uncalibrated closed-set scores.'}</p>{task==='flowers'&&<><h3>Class ranking · probability 0–1</h3><div className="score-list">{result.prediction.probabilities.map((v,i)=>({v,i})).sort((x,y)=>y.v-x.v||x.i-y.i).slice(0,5).map(({v,i})=><ScoreRail key={i} value={v} label={classLabel(result,i)}/>)}</div></>}</div>:<div className="pending-receipt"><p className="eyebrow">{original?'Chosen image · no result yet':'No image selected'}</p><h2 className="editorial-question">{task==='tomato'?'Three-class specialist.':'One flower. A closer look.'}</h2><p>{phaseMessage(a)}</p></div>}
    <p className="scope-line">{task==='tomato'?'This recognizer assigns one of three disease labels. It has no healthy or unknown class.':'B17 · view-matched · 102 classes'}</p>
    {experience&&task==='tomato'&&<TomatoScores result={result}/>}
    {task==='tomato'&&<details className="score-help"><summary>What this means</summary><p>A model score is not correctness on this image. Unsuitable inputs still receive one of the three labels. This is not a diagnosis, healthy screening or treatment advice.</p></details>}
    {result&&<div className="result-actions">{task==='flowers'&&<button className="primary inspection-action" onClick={()=>inspect(selected)}>Inspect inputs <Arrow/></button>}<button onClick={()=>onReceipt(resultReceipt(result,a?.recovered,a))}>Open receipt <Arrow/></button></div>}
    <div className={'live-announcement'+(result?' sr-only':'')} role="status" aria-live="polite">{task===s.task&&s.reading?'Reading original bytes.':a?phaseMessage(a):original?'Selected image · Not run':'Choose an image to enable Run.'}</div>
    {s.inputError&&task===s.task&&<div id="specimen-input-error" tabIndex={-1}><Failure>{s.inputError}</Failure></div>}
    {(error||a?.error)&&<Failure>{error||a?.error}</Failure>}
    {!result&&<button className="primary run-button" disabled={blocked} onClick={run}>{action} <Arrow/></button>}
    {!info?.ready&&<p className="availability-reason">{s.checking?'Checking availability…':info?.reason||s.readinessError||'Availability has not been checked.'}</p>}
    {busy&&!a&&active&&<p className="worker-note">{title(active.task)} run in progress or status unconfirmed. One worker is available at a time.</p>}
    {props.externalBusy&&<p className="worker-note">A crop experiment is running or needs status recovery. This pending image stays unchanged; return to Challenge before starting another input.</p>}
    {missing&&<p>Reattach the exact original before running again.</p>}
    {latest&&!result&&<button className="previous-result" onClick={()=>navigate('/'+latest.task+'/live/jobs/'+latest.command)}>Previous {title(task)} result <Arrow/></button>}
    {task==='flowers'&&result&&<details className="bench-vector-details"><summary>All 102 classes · exact ordered vector</summary><ScoreTable result={result}/></details>}
    {experience&&task==='tomato'&&savedComparison}
    <details className="bench-record-details"><summary>Model and request details</summary><dl className="receipt-mini"><dt>Task</dt><dd>{title(task)}</dd><dt>Model</dt><dd>{result?.model.id||info?.model_id||'Not supplied'}</dd><dt>Runtime</dt><dd>Local CPU · float32 · two threads</dd></dl><p>One local student forward. No teacher, controller or remote model.</p>{result&&<><p>Full identity, timing scope and unchanged values are in the receipt.</p>{result.branches.unavailable_reason&&<p>{result.branches.unavailable_reason}</p>}<button onClick={()=>downloadJson(result,'contact-live-'+result.request_id+'.json')}>Download original result JSON</button></>}{jobId&&<button onClick={()=>navigate('/'+task+'/live')}>Pending selection</button>}</details>
    {original&&<details id="specimen-details" tabIndex={-1}><summary>Image details</summary><Exact value={{name:original.name,sha256:original.sha256,bytes:original.bytes,mime:original.mime}}/></details>}
  </aside>;
  const specimen=missing?(task==='flowers'&&!experience?<figure className="captured-source"><img data-captured-index="0" src={'data:'+result!.views[0].mime+';base64,'+result!.views[0].data_base64} alt="Actual captured overview; not the original photograph"/><figcaption>Captured overview · Original photograph is not held in this session.</figcaption><button disabled={attaching} onClick={()=>reattachFile.current?.click()}>{attaching?'Checking bytes…':'Reattach original'}</button></figure>:<aside className="original-missing-note"><h2>Original not held in this session</h2><p>The retained result is genuine. Its JSON contains identity, not original photo bytes.</p><button disabled={attaching} onClick={()=>reattachFile.current?.click()}>{attaching?'Checking bytes…':'Reattach original'}</button></aside>):<SpecimenViewport image={original} task={task} studio={experience} choose={choose} memory={specimenDisplay(session)} onError={()=>session.reportInputError('Image preview could not be decoded; server admission is still required.')}/>;
  if(experience&&task==='tomato'&&!original&&!result&&!jobId)return <>{fileInput}<TomatoOpening navigate={navigate} choose={choose} retained={()=>void retained()} openingExample={openingExample}/>{(error||s.inputError)&&<Failure>{error||s.inputError}</Failure>}{s.reading&&<p role="status">Reading original bytes…</p>}</>;
  return <section className={'bench-page joint-observe walk-observation '+task+'-bench'+(missing&&task==='tomato'?' result-only':'')}>
    <header className="observe-heading"><p className="eyebrow">{result?attemptOrigin(a)+(a?.presentationOrigin==='retained'?' · no new model run':''):original?'Chosen image · no result yet':title(task)+' · local observation'}</p><h1 className="editorial-question" tabIndex={-1}>{task==='tomato'?(experience?'Begin with one observation.':'Read the leaf.'):'What did the model see?'}</h1>{experience&&<p className="et-live-subtitle">{task==='tomato'?'An explicit specialist run. A separate retained comparison.':'One photograph. Ten captured inputs. One specialist prediction.'}</p>}<div className="button-row"><button onClick={choose}>{original?'Replace image':'Choose image'} ↥</button>{!original&&!result&&<button disabled={openingExample} onClick={()=>void retained()}>{openingExample?'Checking example…':'Open retained example'} ↗</button>}{result&&<button className="header-run" aria-label={action} disabled={blocked} onClick={run}>Run again <Arrow/></button>}</div></header>
    {fileInput}
    <input className="sr-only" ref={reattachFile} type="file" accept="image/jpeg,image/png,image/webp" aria-label="Reattach the exact original image without inference" onChange={e=>void reattach(e.target.files?.[0])}/>
    <div className={'bench-field '+(task==='flowers'?'flowers-field':'tomato-field')} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(e.dataTransfer.files.length===1)selectFile(e.dataTransfer.files[0]);}}>
      {specimen}{docket}{task==='flowers'&&<FlowersCapture result={result} original={experience||Boolean(original)} selected={selected} inspect={inspect}/>}
    </div>
    {task==='tomato'&&!experience&&<TomatoScores result={result}/>}
    {experience&&task==='flowers'&&<button className="et-return-teaching" onClick={()=>navigate(props.teachingReturnPath||'/flowers/phases/fixed',props.teachingReturnPath?{restore:true}:undefined)}>Return to teaching →</button>}
    <section className="observe-research"><div><p className="eyebrow">{task==='tomato'?'Saved study · 138 development photographs':'Saved official-test teaching · not this photograph'}</p><h2>{task==='tomato'?(experience?'How did the specialist compare?':'What changed across 138 photographs?'):'What should the teacher teach?'}</h2>{task==='tomato'&&<p>{experience?'A separate retained comparison. Not a reference answer for this photograph.':'14 gains · 2 losses vs Qwen43 · repeatedly exposed · different pipeline inputs.'}</p>}</div><div className="research-actions">{task==='flowers'&&result&&<button onClick={()=>inspect(selected)}>Spread the captured inputs <Arrow/></button>}<button onClick={()=>navigate(task==='tomato'?'/tomato/chapters/application-comparison/outcomes':'/flowers/phases/fixed')}>{task==='tomato'?(experience?'Open saved comparison':'Open the outcome board'):'Open teaching evidence'} <Arrow/></button></div></section>
  </section>;
}
function BranchLedger({result,selectedClass,onSelectClass,onReceipt}:{result:DemoResult;selectedClass?:number;onSelectClass?:(id:number)=>void;onReceipt?:()=>void}) {
  const [local,setLocal]=useState(result.prediction.class_id),[all,setAll]=useState(false),selected=selectedClass??local;
  const select=(id:number)=>{setLocal(id);onSelectClass?.(id);};
  const top=result.prediction.probabilities.map((v,i)=>({v,i})).sort((a,b)=>b.v-a.v||a.i-b.i).slice(0,5);
  return <section className={'branch-ledger '+(all?'is-expanded':'')}>
    <div className="mixer-vectors">
      <div className="mixer-heading"><p className="eyebrow">Branch comparison · probability 0–1</p><label htmlFor="branch-class">Class <select id="branch-class" value={selected} onChange={e=>select(Number(e.target.value))}>{result.prediction.probabilities.map((_,i)=><option key={i} value={i}>{i}{i===result.prediction.class_id?' · predicted':''}</option>)}</select></label></div>
      <ScoreRail value={result.branches.overview_probabilities![selected]} label="Overview" kind="overview" percentage/>
      <ScoreRail value={result.branches.detail_probabilities![selected]} label="Pooled details" kind="detail" percentage/>
      <ScoreRail value={result.prediction.probabilities[selected]} label="Final mixture" percentage/>
    </div>
    <div className="mixer-summary">
      <h2>½ overview + ½ details</h2><p>Uncalibrated closed-set scores, not causal explanations.</p>
      <div className="mixer-actions"><button onClick={()=>setAll(x=>!x)} aria-expanded={all}>Exact vectors</button><details><summary>Top five classes</summary><div className="top-five-classes">{top.map(({i,v})=><button className="rank-class" key={i} aria-pressed={selected===i} onClick={()=>select(i)}>Class {i}<span>{v.toFixed(4)}</span></button>)}</div></details></div>
      {onReceipt&&<button className="primary mixer-receipt" onClick={onReceipt}>Pull receipt <Arrow/></button>}
    </div>
    {all&&<div className="full-vector"><ScoreTable result={result} selected={selected} onSelect={select}/><details><summary>Raw logits · separate from probability scale</summary><Exact value={{overview:result.branches.overview_logits,detail:result.branches.detail_logits}}/></details></div>}
  </section>;
}
export function capturedInputIndex(index:number,key:string):number|undefined {
  if(key==='Home')return index===0?0:Math.floor((index-1)/3)*3+1;
  if(key==='End')return index===0?0:Math.floor((index-1)/3)*3+3;
  if(key==='ArrowDown'&&index===0)return 1;
  const step=key==='ArrowRight'?1:key==='ArrowLeft'?-1:key==='ArrowDown'?3:key==='ArrowUp'?-3:0;
  return step?Math.max(0,Math.min(9,index+step)):undefined;
}
export function ViewTable(props:LiveProps & {jobId:string}) {
  const {session,jobId,navigate,onReceipt}=props,s=useSession(session),attempt=s.attempts.find(a=>a.command===jobId),result=attempt?.result;
  const [error,setError]=useState(''),[spread,setSpread]=useState(true),[bounds,setBounds]=useState(true),[attaching,setAttaching]=useState(false);
  const [fit,setFit]=useState(true),[zoom,setZoom]=useState(1);
  const file=useRef<HTMLInputElement>(null),mounted=useRef(true),selected=attempt?.viewIndex??0;
  useEffect(()=>{mounted.current=true;session.focusAttempt(jobId);return()=>{mounted.current=false;session.focusAttempt(undefined);};},[jobId,session]);
  useEffect(()=>{if(!attempt||attempt.phase==='completed'&&!attempt.result){let active=true;void recoverPresentedResult(jobId,session).catch(e=>{if(active)setError(e.message);});return()=>{active=false;};}},[jobId,attempt,session]);
  async function reattach(selectedFile?:File) {
    if(!selectedFile)return;setAttaching(true);setError('');
    try{await session.reattachOriginal(jobId,selectedFile);}catch(e){if(mounted.current)setError(e instanceof Error?e.message:'The original could not be reattached.');}
    finally{if(mounted.current)setAttaching(false);if(file.current)file.current.value='';}
  }
  if(!result)return <section className="page-padding dark-page"><p className="eyebrow">Observe / View table</p><h1 tabIndex={-1}>What did the model see?</h1><p>{error|| (attempt?'A completed Flowers run is required. Current known state: '+attempt.phase:'Loading known job. A completed Flowers run is required.')}</p><button onClick={()=>navigate('/flowers/live')}>Back to specimen</button></section>;
  if(result.task_id==='tomato')return <Bench {...props} jobId={jobId}/>;
  if(props.presentation)return <FlowersInspector {...props} result={result}/>;
  const view=result.views[selected]||result.views[0],original=attempt?.image;
  const choose=(index:number)=>session.setInspection(jobId,{viewIndex:index});
  const plate=(v:typeof view,hero=false)=><button key={v.id} className={'view-plate '+(hero?'captured-hero':v.index===0?'overview-plate':'detail-plate')} aria-pressed={selected===v.index} onClick={()=>choose(v.index)} onKeyDown={e=>{const index=capturedInputIndex(v.index,e.key);if(index!==undefined){e.preventDefault();choose(index);document.querySelector<HTMLButtonElement>('[data-captured-index="'+index+'"]')?.focus();}}} data-captured-index={v.index}>
    <img src={'data:'+v.mime+';base64,'+v.data_base64} alt={'Actual '+v.kind+' input '+v.index}/><span>{v.index===0?'Overview':'Detail '+String(v.index).padStart(2,'0')}{selected===v.index?' · Selected':''}</span>
  </button>;
  return <section className={'views-page pilot-view '+(!original?'captured-only':'has-original')}>
    <header className="page-head dark-page"><div><p className="eyebrow">View table · actual returned inputs</p><h1 className="editorial-question" tabIndex={-1}>Follow the view.</h1></div><div className="button-row"><button onClick={()=>setSpread(x=>!x)} aria-pressed={spread}>{spread?'Stack':'Spread inputs'}</button>{original?<button onClick={()=>setBounds(x=>!x)} aria-pressed={bounds}>Show bounds</button>:<button onClick={()=>file.current?.click()} disabled={attaching}>{attaching?'Checking bytes…':'Reattach original'}</button>}<button onClick={()=>navigate('/flowers/live/jobs/'+jobId)}>Back to specimen</button></div><input ref={file} className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" aria-label="Reattach the exact original image without inference" onChange={e=>void reattach(e.target.files?.[0])}/></header>
    <div className="view-workspace">
      <figure className="source-plate"><figcaption>{original?'Original photograph':'Captured overview'}</figcaption>{original?<><div className={'inspector-original '+(!fit?'native-view':'')} tabIndex={0} role="region" aria-label="Original with returned bounds; scroll to pan at native scale"><svg className="source-svg" style={fit?undefined:{width:result.input.width*zoom,height:result.input.height*zoom}} viewBox={'0 0 '+result.input.width+' '+result.input.height} role="img" aria-label="Original upload with selected returned bounds"><image href={original.preview} width={result.input.width} height={result.input.height} preserveAspectRatio="xMidYMid meet"/>{bounds&&view.kind==='detail'&&<rect className="bounds-overlay" x={view.bounds[0]} y={view.bounds[1]} width={view.bounds[2]-view.bounds[0]} height={view.bounds[3]-view.bounds[1]} vectorEffect="non-scaling-stroke"/>}</svg></div><div className="zoom-controls"><button aria-pressed={fit} onClick={()=>{setFit(true);setZoom(1);}}>Fit</button><button aria-pressed={!fit&&zoom===1} onClick={()=>{setFit(false);setZoom(1);}}>100%</button><button aria-label="Zoom out" onClick={()=>{setFit(false);setZoom(x=>Math.max(.5,x-.25));}}>−</button><button aria-label="Zoom in" onClick={()=>{setFit(false);setZoom(x=>Math.min(4,x+.25));}}>+</button></div></>:plate(result.views[0],true)}</figure>
      <div className={'contact-sheet '+(spread?'spread':'stacked')+' '+(!original?'details-only':'')} role="group" aria-label="Ten actual returned model inputs">{(original?result.views:result.views.slice(1)).map(v=>plate(v))}</div>
      <aside className="view-identity" aria-label="Selected captured input metadata" tabIndex={0}><img src={'data:'+view.mime+';base64,'+view.data_base64} alt={'Selected returned '+view.kind}/><h2>{view.index===0?'Overview':'Detail '+String(view.index).padStart(2,'0')} · captured input</h2><details><summary>Input details</summary><dl><dt>Input size</dt><dd>{view.width} × {view.height}</dd><dt>Bounds</dt><dd>{view.bounds.join(', ')}</dd><dt>Origin</dt><dd>{view.origin}</dd></dl><Exact value={{id:view.id,rgb_sha256:view.rgb_sha256,original_sha256:result.input.sha256,oriented_dimensions:[result.input.width,result.input.height]}}/><p>No per-tile class vector is exposed. These are not saliency or disease masks.</p></details><a href={'data:'+view.mime+';base64,'+view.data_base64} target="_blank" rel="noreferrer">Native input ↗</a><button onClick={()=>onReceipt({...resultReceipt(result),summary:(view.index===0?'Overview':'Detail '+view.index)+' · captured input'})}>Pull receipt ↗</button></aside>
    </div>
    <div className="input-scope" role="status">{error?<Failure>{error}</Failure>:<><span>{original?'Actual model inputs—not saliency or disease masks.':'Original preview unavailable in this session. Captured inputs only.'}</span><span>No inference is run when selecting or reattaching.</span></>}</div>
    <BranchLedger result={result} selectedClass={attempt?.classIndex} onSelectClass={classIndex=>session.setInspection(jobId,{classIndex})} onReceipt={()=>onReceipt(resultReceipt(result,attempt?.recovered,attempt))}/>
  </section>;
}
export function ReadinessConsole({session,navigate,experiment}:LiveProps) {
  const s=useSession(session),active=s.attempts.find(a=>['submitting','queued','running','uncertain','interrupted'].includes(a.phase)),last=[...s.attempts].reverse().find(a=>a.result);
  const [knownId,setKnownId]=useState(''),[recovering,setRecovering]=useState(false),[recoveryError,setRecoveryError]=useState('');
  const alive=useRef(true);useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);
  async function recoverKnown(){const id=knownId.trim();setRecoveryError('');if(!/^[a-f0-9]{32}$/.test(id)){setRecoveryError('Enter the exact 32-character request ID. No job discovery is available.');return;}setRecovering(true);try{await recoverPresentedResult(id,session);const attempt=session.snapshot.attempts.find(a=>a.command===id);if(alive.current&&attempt?.result)navigate('/'+attempt.task+'/live/jobs/'+id);}catch(e){if(alive.current)setRecoveryError(e instanceof Error?e.message:'This known result could not be recovered.');}finally{if(alive.current)setRecovering(false);}}
  async function example(task:Task){setRecovering(true);setRecoveryError('');try{await openRetainedView(task,session,path=>navigate(path),()=>alive.current);}catch(e){if(alive.current)setRecoveryError(e instanceof Error?e.message:'Retained example unavailable.');}finally{if(alive.current)setRecovering(false);}}
  const lastCompleted=[...s.attempts].reverse().find(a=>a.phase==='completed');
  return <section className="system-page system-hierarchy"><div className="system-main">
    <header className="system-heading"><p className="eyebrow">Local service / operational state</p><h1 className="editorial-question" tabIndex={-1}>Can this session run?</h1><div className="button-row"><span className="status-tag">{s.checking?'Checking':s.readinessError?'Service not reachable':s.readiness?.tasks.some(t=>t.ready)?'Available to attempt':'Availability not established'}</span><button className="primary" disabled={s.checking} onClick={()=>void session.check()}>Check availability <Arrow/></button></div></header>
    {experiment&&<p className="availability-scope">The two lanes below summarize standard bench requests. The crop experiment has its separate known-response summary below; both share one native worker.</p>}
    <div className="readiness-lanes">{(['tomato','flowers'] as const).map(task=>{
      const t=s.readiness?.tasks.find(x=>x.task_id===task),completed=[...s.attempts].reverse().find(a=>a.task===task&&a.phase==='completed');
      return <section className="task-lane" key={task}><div><h2>{title(task)}</h2><p>{task==='flowers'?'B17 · view-matched · 102 classes':'Compact · three classes'} · local CPU</p></div><span className="status-tag">{t?.ready?'Available to attempt':t?'Unavailable':'Not checked'}</span><p className="lane-reason">{t?.reason||s.readinessError||'No authenticated availability record has been returned.'}</p><p className="lane-actual">{completed&&!completed.recovered?'Last actual inference in this page':'Last retained result'}: {completed?<><strong>{attemptOrigin(completed)} · completed</strong>{completed.result?' · '+(completed.result.prediction.display_name||completed.result.prediction.label):' · result not currently held'}</>:'No completed inference is known for this task.'}</p>{completed?.recovered&&<p className="lane-origin-limit">Recovered or retained evidence is not fresh inference in this page.</p>}<button onClick={()=>navigate('/'+task+'/live')}>Open bench <Arrow/></button></section>;
    })}</div>
    <p className="availability-scope">Metadata permits an attempt; it is not successful inference and not model-quality evidence. Assets or worker readiness do not prove that a label is correct or reliable on new photographs.</p>
    <p className="availability-scope">No new training is needed for the saved presentation. Read recorded comparisons and their limits even when the local model is unavailable; only an explicit Run starts a new image request.</p>
    {experiment&&<section className="known-job-summary"><div><h2>Crop experiment session</h2><p>{experiment.completedInputs} completed input responses · {experiment.regionAttempts} selected-region attempts. Baselines and crops are separate; these are currently held contexts, not accuracy or lifetime execution totals.</p><p>{experiment.active?'Known crop request: '+experiment.active.phase+'. This is not active-job discovery.':'No active crop request is known to this page.'}</p></div><button onClick={()=>navigate(experiment.active?.path||'/tomato/challenge')}>Return to crop experiment →</button></section>}
    <section className="known-job-summary" aria-labelledby="known-job-heading"><div><h2 id="known-job-heading">Known attempt</h2><p>{active?<><strong>{title(active.task)} · {active.phase}</strong><br/>{active.phase==='interrupted'||active.phase==='uncertain'?'The known request may still be running.':'A request is known to this page.'} This is not active-job discovery.</>:s.attempts.length?'No known active job. This is not active-job discovery.':'No job is known to this page. This is not active-job discovery.'}</p>{lastCompleted&&<p>Last completed job: {title(lastCompleted.task)} · completed. This is separate from current availability.</p>}</div>{active&&<button onClick={()=>{navigate('/'+active.task+'/live/jobs/'+active.command);}}>Return to known specimen <Arrow/></button>}</section>
    <form className="walk-known-recovery" onSubmit={e=>{e.preventDefault();void recoverKnown();}}><h2>Recover one known result</h2><p>Use the exact request ID from its receipt. This reads the known result only; it never starts inference, discovers jobs or replaces your pending upload.</p><label>Known request ID<input value={knownId} onChange={e=>setKnownId(e.target.value)} placeholder="32-character request ID" autoComplete="off" spellCheck={false} maxLength={32}/></label><button disabled={recovering} type="submit">{recovering?'Checking known result…':'Recover known result'} ↗</button>{recoveryError&&<Failure>{recoveryError}</Failure>}</form>
    <details className="technical-checks"><summary>Technical details</summary><dl className="record-ledger"><dt>Last checked</dt><dd>{s.checkedAt||'Not checked'}</dd><dt>Active job</dt><dd><code>{active?.command||'No known active job'}</code></dd><dt>Last completed job</dt><dd><code>{lastCompleted?.command||'No completed job known'}</code></dd><dt>Execution</dt><dd>Explicit image request</dd><dt>Backend default</dt><dd>{s.readiness?.default_task_id||'Not returned'}</dd><dt>Frontend entry</dt><dd>Tomato</dd></dl><p>One owned child · 16 retained jobs · 120-second worker bound. No cancel API or active-job discovery. Each request loads its own model.</p><Exact value={s.readiness||{status:s.readinessError||'not checked'}}/></details>
    <details className="technical-checks"><summary>Known verification limits</summary><p>D11: 3 of 816 internal logit coordinates failed the unchanged strict CPU/CUDA subset rule. Four selected class IDs and 408 final probabilities matched; this is not universal parity.</p><p>D21 physical projector/true 200% human-readability and D24 genuine timed human rehearsal/recording remain unverified.</p></details>
    <details className="technical-checks"><summary>Page observations · {s.events.length}</summary><section className="event-ledger"><h2>Observed by this page</h2><p>Frontend observations only, not an internal execution timeline.</p>{s.events.length?<ol>{[...s.events].reverse().map((e,i)=><li key={i}><time>{new Date(e.time).toLocaleTimeString()}</time><span>{e.status}</span><code>{e.command}</code></li>)}</ol>:<p>No request events observed.</p>}</section></details>
  </div><aside className="system-margin"><div className="service-evidence"><h2>Continue with evidence</h2><p>Retained results keep their own scope. They never replace a failed live answer.</p><button disabled={recovering} onClick={()=>void example('tomato')}>Open retained Tomato example ↗</button><button disabled={recovering} onClick={()=>void example('flowers')}>Open retained Flowers example ↗</button><p>No model call or original photograph is supplied by these examples. Recorded scores and captured Flowers inputs remain inspectable.</p><button onClick={()=>navigate('/research')}>Open research records <Arrow/></button>{last?.result&&<button onClick={()=>downloadJson(last.result,'contact-last-result.json')}>Download last held result</button>}</div></aside></section>;
}
