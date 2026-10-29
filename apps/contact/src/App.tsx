import {useCallback,useEffect,useRef,useState,useSyncExternalStore} from 'react';
import type {Receipt,WorkingObject,NavigationOptions} from './types';
import {EvidenceRoutes,supportsEvidenceRoute} from './evidence';
import {validateCatalog} from './evidence/data';
import type {CatalogEnvelope} from './evidence/data';
import {StudyPages,supportsStudyRoute} from './studies';
import {ResearchHome} from './ResearchHome';
import {EvidenceTableShell} from './demo-experience/Shell';
import {demoEntry,researchCallers,studioReturns,captureQuestionHold,captureQuestionSelection,restoreQuestionSelection,rejoinQuestion,restartPresentation} from './demo-experience/state';
import type {StudioReturnFrame,StudioPosition,QuestionHold} from './demo-experience/state';
import {StudioMap,StudioConclusion} from './studio/StudioPages';
import {walkVisitKey,sameWalkScene} from './studio/structure';
import {recoverPresentedResult} from './walk/assets';
import {LiveSession} from './live';
import type {Task,Attempt} from './live';
import {Bench,ViewTable,ReadinessConsole} from './LivePages';
import {Casebook} from './Casebook';
import {ContextTrialPage} from './ContextTrial';
import {PublicPhotoPage} from './TomatoReview';
import {TomatoExperimentSession} from './experiment-studio/session';
import {TomatoChallengePage} from './experiment-studio/TomatoChallenge';
import {ResultPresentationStore} from './result-effects/presentation';
import {ResultPresentationProvider} from './result-effects/context';
import {captureCropQuestionSelection,restoreCropQuestionSelection} from './result-effects/question-selection';
import {ClaimTurnStore} from './claim-test/turn';
import {captureClaimQuestionSelection,restoreClaimQuestionSelection} from './claim-test/question-selection';
import {captureSourceReportSelection,restoreSourceReportSelection} from './walk/source-selection';
import {SavedTrialPage} from './claim-test/SavedTrialPage';
import {ReceiptPage,resolveReceipt} from './ReceiptPage';
import {resolveRoute,parseRoute,captureControl,restoreControl,receiptContextPath,receiptContextTitle,pageTitle,focusRouteWorkspace,readStudioPosition,applyStudioPosition,watchStudioRestoration,connectStudioHistory,navigationPositionTarget} from './navigation';
import type {ControlIdentity} from './navigation';
import {useSession,workingThumbnails,resultReceipt,downloadJson} from './components';
import {WorkingStrip,workingObjectIsCurrent,tomatoCompareWorking} from './WorkingStrip';
import {LightTable,createLightTableStore} from './light-table/LightTable';
import {lightTableTool,lightTablePath} from './light-table/state';
import {FieldGuide} from './field-guide/FieldGuide';
import {FieldGuideSession} from './field-guide/session';
import {workbenchEnabled,workbenchEntry,savedEvidencePath,connectWorkbenchEvidence,WorkbenchEvidenceFrame} from './workbench-embed';
import type {WorkbenchEvidenceBridge} from './workbench-embed';
import './research-home.css';
import './studies/studies.css';
import './workbench-embed.css';

export function clearBootstrapFragment(){
 if(window.location.hash.startsWith('#token='))window.history.replaceState(null,'',window.location.pathname+window.location.search+'#/');
}
export function workingNavigation(object:WorkingObject|undefined):{label:string;path?:string;focus?:string}|undefined {
 if(object?.id==='page:/tomato')return {label:'Open all Tomato records',path:'/tomato/archive'};
 if(object?.id==='page:/flowers')return {label:'Open all Flowers records',path:'/flowers/archive'};
 if(object?.id==='evidence:index')return {label:'Choose a question',path:'/'};
 if(object?.id==='page:/flowers/supplement')return {label:'Open Flowers study',path:'/flowers'};
 if(object?.origin==='schematic'&&object.id.startsWith('method:'))return {label:'Open bench',path:'/'+(object.task==='tomato'?'tomato':'flowers')+'/live'};
 if(object?.id==='catalog:index')return {label:'Choose a stage',focus:'.ev-atlas-index tbody button'};
}
export function liveWorkingSelection(attempt:Attempt|undefined,inspecting:boolean){
 if(inspecting&&attempt?.result)return (attempt.viewIndex??0)===0?'Captured overview':'Selected Detail '+String(attempt.viewIndex).padStart(2,'0');return attempt?.phase;
}
const taskTitle=(task:Task)=>task==='tomato'?'Tomato':'Flowers';
type Position=StudioPosition;
/** Optional constructor injection supports isolated, labelled recorded-response QA.
 * Production creates its normal two sessions; URLs never select these services. */
export default function App({services}:{services?:{live?:LiveSession;experiment?:TomatoExperimentSession}}={}){
 const [embedded]=useState(()=>workbenchEnabled(window.location.search)),embedBridge=useRef<WorkbenchEvidenceBridge|undefined>(undefined);
 const [embeddedMotion,setEmbeddedMotion]=useState(false);
 const [lightTable]=useState(createLightTableStore),instrumentReturn=useRef<string|undefined>(undefined);
 const [session]=useState(()=>services?.live||new LiveSession()),s=useSession(session);
 const [fieldGuide]=useState(()=>new FieldGuideSession(session.api));
 const guideState=useSyncExternalStore(fieldGuide.subscribe,fieldGuide.getSnapshot,fieldGuide.getSnapshot);
 const [experiment]=useState(()=>services?.experiment||new TomatoExperimentSession());
 const [presentation]=useState(()=>new ResultPresentationStore()),[heldError,setHeldError]=useState('');
 const [claims]=useState(()=>new ClaimTurnStore());
 const claimState=useSyncExternalStore(claims.subscribe,claims.getSnapshot,claims.getSnapshot);
 const experimentState=useSyncExternalStore(experiment.subscribe,experiment.getSnapshot,experiment.getSnapshot);
 const [hash,setHash]=useState(()=>{clearBootstrapFragment();return workbenchEntry(demoEntry(window.location.hash),window.location.search);});
 const [navigationRevision,refreshNavigation]=useState(0);
 const [questionsRequest,requestQuestions]=useState(0);
 const [receipt,setReceipt]=useState<Receipt>(),[reportedWorking,setReportedWorking]=useState<WorkingObject>(),[catalog,setCatalog]=useState<CatalogEnvelope>();
 const [sourceError,setSourceError]=useState(''),[recovery,setRecovery]=useState(0);
 const [restoreNotice,setRestoreNotice]=useState('');
 const [returnPath,setReturnPath]=useState('/'),returnFocus=useRef<ControlIdentity|undefined>(undefined),returning=useRef(false),returnTop=useRef(0);
 const receiptContextId=useRef<string|undefined>(undefined),previousPath=useRef<string|undefined>(undefined),positions=useRef<Record<string,Position>>({});
 const returnFrames=useRef<StudioReturnFrame[]>([]),restoringPosition=useRef<Position|undefined>(undefined),visited=useRef<string[]>([]);
 const questionHold=useRef<QuestionHold|undefined>(undefined),presentationEpoch=useRef(0);
 const pendingQuestionRestore=useRef<QuestionHold|undefined>(undefined);
 const historyController=useRef<ReturnType<typeof connectStudioHistory>|undefined>(undefined);
 const resumes=useRef<Partial<Record<Task,{path:string;label:string}>>>({});
 const requested=parseRoute(hash),requestedReceipt=requested.itemKind==='receipt'?requested.itemId:undefined;
 const requestedJob=requested.itemKind==='job'?requested.itemId:requestedReceipt?.startsWith('job:')?requestedReceipt.slice(4):undefined;
 const inspected=s.attempts.find(attempt=>attempt.command===requestedJob);
 const currentReceipt=receipt?.id===requestedReceipt?receipt:undefined;
 const row=requested.itemKind==='catalog'?catalog?.studies.find(record=>record.id===requested.itemId):undefined;
 const resolved=resolveRoute(hash,{jobId:inspected?.command,jobTask:inspected?.task,recordId:row?.id||currentReceipt?.id,recordTask:row?.task||currentReceipt?.task});
 // The global archive's task selector filters content; it is not a study
 // workspace and must not paint study chrome or overwrite that study's Resume.
 const {route,query,scope,kind}=resolved,logicalPath=resolved.path,study=route!=='/research'&&(scope==='tomato'||scope==='flowers')?scope:undefined;
 if(kind==='light-table'||kind==='field-guide')instrumentReturn.current=logicalPath;
 const currentPath=useRef(logicalPath);currentPath.current=logicalPath;
 const tomatoLiveReturn=useRef('/tomato/live');if(study==='tomato'&&(kind==='live'||kind==='result'))tomatoLiveReturn.current=logicalPath;
 const callers=useRef({flowersTeaching:'/flowers/phases/fixed',adaptiveTeaching:'/flowers/phases/fixed',bridgeAdaptive:'/flowers/phases/adaptive',depthActive:false});
 const navigate=useCallback((path:string,options?:NavigationOptions)=>{
  if(embedded){const target=savedEvidencePath(path);if(!target)return;path=target;}
  if(!path.startsWith('/')||path.includes('#')||path.includes('://'))return;
  const from=currentPath.current,position=readStudioPosition();positions.current[from]=position;
  const target=navigationPositionTarget(path,options,returnFrames.current.at(-1),positions.current[path]);
  const frames=studioReturns(returnFrames.current,{path:from,position},path,options),next=researchCallers(callers.current,from,path,options);
  historyController.current?.push({path,frames,callers:{...next,depthActive:frames.length>0},position:target,questionHold:options?.leaveDepth?undefined:questionHold.current,presentationEpoch:presentationEpoch.current});
 },[embedded]);
 const onWorkingObject=useCallback((object:WorkingObject)=>{
  if(!workingObjectIsCurrent(object,currentPath.current))return;
  setReportedWorking(previous=>previous&&['id','title','origin','task','population','selection','returnTo'].every(key=>previous[key as keyof WorkingObject]===object[key as keyof WorkingObject])?previous:object);
 },[]);
 const receiptOpen=kind==='receipt',viewJob=kind==='inputs'?resolved.itemId:undefined,resultJob=kind==='result'?resolved.itemId:undefined;
 const currentReceiptId=resolved.itemKind==='receipt'?resolved.itemId||'':'';
 const active=s.attempts.find(attempt=>['submitting','running','queued','uncertain','interrupted'].includes(attempt.phase));
 const activeExperiment=experimentState.attempts.find(attempt=>attempt.sent&&['submitting','queued','running','uncertain','interrupted','unavailable','rejected'].includes(attempt.phase));
 const experimentPath=activeExperiment?'/tomato/challenge?case='+encodeURIComponent(activeExperiment.source.alias):'/tomato/challenge';
 const guideRequest=Object.values(guideState.tasks).map(value=>value.request).find(value=>value&&['submitting','queued','running','uncertain','interrupted'].includes(value.phase));
 const nativeActive=active||(activeExperiment?{task:'tomato',command:activeExperiment.command,phase:activeExperiment.phase,path:experimentPath}:guideRequest?{task:guideRequest.task,command:guideRequest.id,phase:guideRequest.phase,path:'/'+guideRequest.task+'/guide'}:undefined);
 const experimentSummary={completedInputs:experimentState.attempts.filter(attempt=>attempt.phase==='completed'&&attempt.result).length,regionAttempts:experimentState.attempts.filter(attempt=>attempt.kind==='region').length,failedRequests:experimentState.attempts.filter(attempt=>attempt.phase==='failed').length,active:experiment.busy()};
 const task=study||'tomato',pendingImage=task===s.task?s.image:s.pending?.[task];
 const pending=kind==='live'?[...s.attempts].reverse().find(attempt=>attempt.presentationOrigin!=='retained'&&attempt.task===task&&attempt.sha256===pendingImage?.sha256):undefined;
 const liveAttempt=inspected||pending,foregroundImage=viewJob||resultJob||requestedJob?inspected?.image:kind==='live'?pendingImage:undefined;
 const reported=workingObjectIsCurrent(reportedWorking,logicalPath)?reportedWorking:undefined;
 const comparisonWorking=tomatoCompareWorking(logicalPath,Boolean(foregroundImage||liveAttempt?.result||requestedJob));

 function savePosition(){positions.current[logicalPath]=readStudioPosition();}
 function openWorkspace(path:string,options?:NavigationOptions){
  if(path===logicalPath&&!options)return;navigate(path,options);
 }
 function rememberReturn(id:string,path=logicalPath){savePosition();returnFocus.current=captureControl(document.activeElement as HTMLElement);returnTop.current=document.getElementById('main-workspace')?.scrollTop||0;receiptContextId.current=id;setReturnPath(path);}
 function openReceipt(id:string,value?:Receipt){
  rememberReturn(id);setReceipt(value);
  const q=new URLSearchParams(query);if(q.has('score')){q.set('metric',q.get('score')!);q.delete('score');}
  const path='/record/'+encodeURIComponent(id)+(q.size?'?'+q:'');
  navigate(resolveRoute(path,{jobId:liveAttempt?.command,jobTask:liveAttempt?.task,recordId:id,recordTask:value?.task||reported?.task}).path,{depth:true});
 }
 function onReceipt(value:Receipt){openReceipt(value.id,value);}
 useEffect(()=>{
  const history=connectStudioHistory(()=>{
   const position=readStudioPosition();positions.current[currentPath.current]=position;
   return {path:currentPath.current,frames:returnFrames.current,callers:callers.current,position,questionHold:questionHold.current,presentationEpoch:presentationEpoch.current};
  },snapshot=>{
   returnFrames.current=snapshot.frames;callers.current={...snapshot.callers,depthActive:snapshot.frames.length>0};
   questionHold.current=snapshot.questionHold;presentationEpoch.current=snapshot.presentationEpoch||0;
   const target=snapshot.position;restoringPosition.current=target;returnFocus.current=target?.focus;returnTop.current=target?.top||0;returning.current=Boolean(target);
   const targetPath=embedded?savedEvidencePath(snapshot.path)||'/research':snapshot.path;
   currentPath.current=targetPath;setHash('#'+targetPath);refreshNavigation(value=>value+1);
  },window,()=>{clearBootstrapFragment();return workbenchEntry(demoEntry(window.location.hash),window.location.search).replace(/^#/,'');});
  historyController.current=history;return()=>{history.dispose();historyController.current=undefined;};
 },[embedded]);
 useEffect(()=>{if(!embedded)return;const bridge=connectWorkbenchEvidence(window,navigate,currentPath.current,setEmbeddedMotion);embedBridge.current=bridge;return()=>{bridge.dispose();embedBridge.current=undefined;};},[embedded,navigate]);
 useEffect(()=>{embedBridge.current?.route(logicalPath);},[logicalPath,embedded]);
 useEffect(()=>{if(embedded)return;void session.check();const timer=window.setInterval(()=>void session.poll(),650);return()=>window.clearInterval(timer);},[session,embedded]);
 useEffect(()=>{if(!embedded)void experiment.check();},[experiment,embedded]);
 // Replace successful aliases only. Pending identity remains neutral until its
 // exact source is admitted; Back never bounces through a hidden alias page.
 useEffect(()=>{
  const key=walkVisitKey(logicalPath);if(key&&!visited.current.includes(key))visited.current.push(key);
  if(kind==='resolving')return;
  if(window.location.hash!=='#'+logicalPath){historyController.current?.replacePath(logicalPath);setHash('#'+logicalPath);}
 },[logicalPath,kind]);
 // Add the presentation ID only after the saved reader created that known turn.
 // This is a history replacement, not another result or a native admission.
 useEffect(()=>{
  if(kind!=='saved-trial'||query.has('turn'))return;
  const turn=claimState.turns.find(value=>value.caseId===query.get('case')&&value.comparisonId===query.get('comparison'));
  if(!turn)return;const selectors=new URLSearchParams(query);selectors.set('turn',turn.id);const path=route+'?'+selectors;
  historyController.current?.replacePath(path);setHash('#'+path);
 },[kind,logicalPath,claimState.revision]);
 useEffect(()=>{
  let current=true;setSourceError('');
  if(requested.itemKind==='catalog'&&!row&&!catalog){
   void session.api('/api/research-catalog').then(value=>{const admitted=validateCatalog(value);if(current)setCatalog(admitted);}).catch(()=>{if(current)setSourceError('The retained catalog is unavailable. No study was guessed.');});
  }else if(requested.kind==='resolving'&&requested.itemKind==='receipt'&&!currentReceipt&&!requestedJob){
   void resolveReceipt(requested.itemId!,session.api,session).then(value=>{if(current)setReceipt(value);}).catch(()=>{if(current)setSourceError('This source-bound record is unavailable.');});
  }
  return()=>{current=false;};
 },[requested.itemKind,requested.itemId,recovery,catalog,session]);
 useEffect(()=>{if(requestedJob&&!inspected)void recoverPresentedResult(requestedJob,session).catch(()=>setSourceError('The known job could not be resolved. No other result was substituted.'));},[requestedJob,recovery,session]);
 useEffect(()=>{
  const pending=pendingQuestionRestore.current;if(!pending)return;
  if(logicalPath!==pending.path){pendingQuestionRestore.current=undefined;return;}
  if(inspected?.result){pendingQuestionRestore.current=undefined;restoreQuestionSelection(session,pending);}
 },[logicalPath,inspected?.result,session]);
 useEffect(()=>{
  if(study&&kind!=='receipt'&&kind!=='unavailable'&&kind!=='resolving')resumes.current[study]={path:logicalPath,label:pageTitle(route).replace(' · CONTACT','')};
  if(kind==='live'&&study)session.setTask(study);
  session.focusAttempt(requestedJob);
 },[logicalPath,kind,study,requestedJob,session]);
 useEffect(()=>{
  setRestoreNotice('');
  const from=previousPath.current,previous=from?parseRoute(from):undefined;previousPath.current=logicalPath;
  if(sameWalkScene(from,logicalPath)&&!returning.current){document.title=pageTitle(route);return;}
  const main=focusRouteWorkspace(route,previous?.route,returning.current?returnTop.current:undefined);
  if(!returning.current)return;returning.current=false;
  const restore=()=>{const ready=!restoringPosition.current||applyStudioPosition(restoringPosition.current,main);if(!ready)return false;return !returnFocus.current||restoreControl(returnFocus.current);};
  return watchStudioRestoration(main,restore,undefined,{onLimited:()=>setRestoreNotice('The exact object is retained, but not every held panel or scroll position could be restored. No other result was substituted.')});
 },[logicalPath,navigationRevision]);
 const completedFlowers=[...s.attempts].reverse().find(attempt=>attempt.task==='flowers'&&attempt.phase==='completed'&&attempt.jobId);
 const pageProps={route,query,navigate:openWorkspace,onReceipt,onWorkingObject,completedFlowersJobId:completedFlowers?.jobId,presentation:true,tomatoLiveReturnPath:tomatoLiveReturn.current,teachingReturnPath:kind==='adaptive'?callers.current.adaptiveTeaching:callers.current.flowersTeaching,adaptiveReturnPath:callers.current.bridgeAdaptive,depthReturnPath:returnFrames.current.at(-1)?.path,restoreFocus:Boolean(restoringPosition.current)};
 const sourceReturn=receiptContextId.current===currentReceiptId?returnPath:receiptContextPath(currentReceiptId,query,currentReceipt?.task||inspected?.task);
 let working:WorkingObject|undefined;
 if(receiptOpen)working={id:currentReceiptId,title:receiptContextTitle(currentReceipt,currentReceiptId),origin:currentReceipt?.origin||'saved',task:currentReceipt?.task||study||'Record',population:currentReceipt?.population||'No admitted record available',returnTo:logicalPath};
 else if(kind==='challenge')working={id:experimentState.source?'input:'+experimentState.source.sha256:'page:/tomato/challenge',title:'Tomato crop experiment',origin:'live',task:'tomato',population:'Session input choices and measured responses, not field accuracy',selection:experimentState.source?experimentState.source.alias+' · '+(experimentState.region?'['+experimentState.region.join(', ')+']':'Choose valid bounds'):'No admitted source',returnTo:logicalPath};
 else if(comparisonWorking)working=comparisonWorking;
 else if(kind==='live'||viewJob||resultJob)working={id:liveAttempt?'job:'+liveAttempt.command:foregroundImage?'input:'+foregroundImage.sha256:'input:empty',title:taskTitle(task)+' · '+(foregroundImage?.name||(liveAttempt?.result?'Retained result':'Selected image')),origin:liveAttempt?.recovered||liveAttempt?.presentationOrigin==='retained'?'saved':'live',task:liveAttempt?.task||task,population:liveAttempt?.result?(liveAttempt.presentationOrigin==='retained'?'Retained example · recorded result · ':liveAttempt.recovered?'Saved run · ':'')+'Uncalibrated closed-set scores':foregroundImage?'Selected image · Not run':'No image selected',selection:liveWorkingSelection(liveAttempt,Boolean(viewJob)),returnTo:logicalPath};
 else if(kind==='system')working={id:'page:'+route,title:'Readiness and limits',origin:'live',task:'Operational metadata',population:'Readiness and known attempts · not inference',returnTo:logicalPath};
 else if(kind==='project')working={id:'page:'+route,title:'Project map',origin:'schematic',task:'Project navigation',population:'Destination map · no scientific measurement',returnTo:logicalPath};
 else if(kind==='conclusion')working={id:'page:'+route,title:'Scoped conclusion',origin:'schematic',task:'Separate study scopes',population:'Findings appear only after source validation',returnTo:logicalPath};
 else if(reported&&kind!=='home'&&kind!=='resolving')working=reported;
 else if(kind!=='home')working={id:'page:'+route,title:pageTitle(route).split(' · ')[0],origin:kind==='method'?'schematic':'saved',task:study||scope,population:kind==='resolving'?'Resolving exact source identity':'Select a source-bound record',returnTo:logicalPath};
 function presentationSnapshot(){return {path:currentPath.current,frames:returnFrames.current,callers:callers.current,position:readStudioPosition(),questionHold:questionHold.current,presentationEpoch:presentationEpoch.current};}
 function beginQuestions(opener?:HTMLElement|null){
  setHeldError('');questionHold.current=captureQuestionHold(questionHold.current,{...presentationSnapshot(),position:readStudioPosition(document,opener),label:[working?.title||pageTitle(route).split(' · ')[0],working?.selection].filter(Boolean).join(' · '),...captureQuestionSelection(session,currentPath.current),...captureCropQuestionSelection(experiment,currentPath.current,presentation),...captureClaimQuestionSelection(claims,presentation,currentPath.current),...captureSourceReportSelection(presentation,currentPath.current)});
  historyController.current?.replacePath(currentPath.current);refreshNavigation(value=>value+1);
 }
 function cancelQuestions(){setHeldError('');questionHold.current=undefined;historyController.current?.replacePath(currentPath.current);refreshNavigation(value=>value+1);}
 function rejoinQuestions(){const hold=questionHold.current;if(!hold)return;if(!restoreClaimQuestionSelection(claims,presentation,hold)){setHeldError('The exact held presentation turn is unavailable. No different choice or source was substituted.');return;}if(!restoreCropQuestionSelection(experiment,hold,presentation)){setHeldError('The exact held crop result is unavailable in this session. No different result was substituted.');return;}if(!restoreSourceReportSelection(presentation,hold)){setHeldError('The exact held source-report choice is unavailable. No report was substituted.');return;}setHeldError('');pendingQuestionRestore.current=restoreQuestionSelection(session,hold)?undefined:hold;historyController.current?.push(rejoinQuestion(presentationSnapshot()));}
 function restartWalk(){setHeldError('');claims.clear();presentation.clear();visited.current=[];pendingQuestionRestore.current=undefined;historyController.current?.push(restartPresentation(presentationSnapshot()));}
 const thumbnails=kind==='challenge'&&experimentState.source?[{src:experimentState.source.preview||'data:'+experimentState.source.mime+';base64,'+experimentState.source.dataBase64,label:'Exact original for this Tomato crop experiment'}]:working?.origin==='live'?workingThumbnails(foregroundImage,liveAttempt?.result):[];
 const individual=working&&/^(?:study:|bridge:|case:|catalog:|tomato-record:)/.test(working.id)&&!/^catalog:(?:index|all)$/.test(working.id);
 const workingNav=workingNavigation(working),observe=kind==='live'||kind==='result';
 const actionLabel=comparisonWorking?'Choose a saved test':kind==='saved-trial'?'Saved source details':kind==='challenge'?'Export crop session':receiptOpen?'Return to context':viewJob?'Return to specimen':observe&&liveAttempt?.result?'Pull receipt':observe?foregroundImage?'Image details':'Choose image':workingNav?.label||(individual?'Pull receipt':study?'Open '+taskTitle(study)+' study':'All studies');
 function contextAction(){
  if(comparisonWorking){navigate('/tomato/claim-test?case=E02&comparison=crop');return;}
  if(kind==='saved-trial'){const details=document.getElementById('saved-trial-source') as HTMLDetailsElement|null;if(details){details.open=true;details.scrollIntoView({block:'nearest'});details.querySelector('summary')?.focus();}return;}
  if(kind==='challenge'){downloadJson(experiment.exportSession(),'leaflab-tomato-experiment-session.json');return;}
  if(receiptOpen){returning.current=true;navigate(returnFrames.current.at(-1)?.path||sourceReturn,{restore:true});return;}
  if(viewJob){navigate('/flowers/live/jobs/'+viewJob);return;}
  if(observe){
   if(liveAttempt?.result){onReceipt(resultReceipt(liveAttempt.result,liveAttempt.recovered,liveAttempt));return;}
   if(foregroundImage){const details=document.getElementById('specimen-details') as HTMLDetailsElement|null;if(details){details.open=true;details.focus({preventScroll:true});details.scrollIntoView({block:'nearest'});}}else document.getElementById('specimen-file')?.click();return;
  }
  if(workingNav){if(workingNav.path)navigate(workingNav.path);else if(workingNav.focus){const target=document.querySelector<HTMLElement>(workingNav.focus)||document.querySelector<HTMLElement>('.ev-index input[type="search"]');target?.focus({preventScroll:true});target?.scrollIntoView({block:'nearest'});}return;}
  if(individual&&working){openReceipt(working.id);return;}navigate(study?'/'+study:'/');
 }
 let page;
 if(kind==='project')page=<StudioMap navigate={openWorkspace}/>;
 else if(kind==='conclusion')page=<StudioConclusion navigate={openWorkspace} claims={claims} resumePath={questionHold.current?.path||returnFrames.current.at(-1)?.path} visited={visited.current} onQuestionsOpen={()=>requestQuestions(value=>value+1)} onRestart={restartWalk} onResume={questionHold.current?rejoinQuestions:undefined} session={{fresh:s.attempts.filter(attempt=>attempt.result&&!attempt.recovered&&attempt.presentationOrigin!=='retained').length,retained:s.attempts.filter(attempt=>attempt.result&&attempt.recovered&&attempt.presentationOrigin!=='retained').length,examples:s.attempts.filter(attempt=>attempt.result&&attempt.presentationOrigin==='retained').length,active:nativeActive,experiment:experimentSummary}}/>;
 else if(kind==='home')page=<ResearchHome navigate={openWorkspace} resume={resumes.current}/>;
 else if(kind==='resolving')page=<section className="page-padding"><h1 tabIndex={-1}>Resolving this source.</h1><p role="status">{sourceError||inspected?.error||(catalog&&!row?'This catalog ID is unavailable.':'Checking the exact retained identity. No study-specific data is displayed yet.')}</p><button onClick={()=>setRecovery(value=>value+1)}>Check source again</button><button onClick={()=>navigate('/')}>All studies</button></section>;
 else if(kind==='live'||kind==='result')page=<Bench {...pageProps} session={session} jobId={resultJob} externalBusy={experiment.busy()||fieldGuide.busy()}/>;
 else if(viewJob)page=<ViewTable {...pageProps} session={session} jobId={viewJob}/>;
 else if(kind==='cases')page=<Casebook {...pageProps} session={session}/>;
 else if(kind==='context-trial')page=<ContextTrialPage {...pageProps}/>;
 else if(kind==='public-check')page=<PublicPhotoPage {...pageProps}/>;
 else if(kind==='saved-trial')page=<SavedTrialPage {...pageProps} claims={claims}/>;
 else if(kind==='challenge')page=<TomatoChallengePage {...pageProps} session={experiment} externalBusy={session.busy()||fieldGuide.busy()}/>;
 else if(kind==='system')page=<ReadinessConsole {...pageProps} session={session} experiment={{...experimentSummary,active:activeExperiment?{phase:activeExperiment.phase,path:experimentPath}:undefined}}/>;
 else if(receiptOpen)page=<ReceiptPage {...pageProps} session={session} receipt={currentReceipt} onResolved={setReceipt}/>;
 else if(supportsStudyRoute(route))page=<StudyPages {...pageProps}/>;
 else if(supportsEvidenceRoute(route))page=<EvidenceRoutes {...pageProps}/>;
 else page=<section className="page-padding"><h1 tabIndex={-1}>This destination is not available.</h1><p>No inference or arbitrary source lookup was attempted.</p><button onClick={()=>navigate(study?'/'+study:'/')} >{study?'Open '+taskTitle(study)+' study':'All studies'}</button></section>;
 const embeddedReturn=returnFrames.current.at(-1)?.path||(kind!=='light-table'?instrumentReturn.current:undefined);
 if(embedded)return <ResultPresentationProvider store={presentation}><WorkbenchEvidenceFrame instrument={kind==='light-table'} reducedMotion={embeddedMotion} onReturn={()=>embedBridge.current?.returnToWorkbench()} returnPath={embeddedReturn} navigate={openWorkspace}>
  {kind==='light-table'?<LightTable store={lightTable} tool={lightTableTool(query)} navigate={openWorkspace} embedded embeddedReducedMotion={embeddedMotion}/>:<>{resolved.notice&&<p className="route-notice" role="status">{resolved.notice}</p>}{restoreNotice&&<p className="studio-restore-notice" role="status">{restoreNotice}</p>}{page}</>}
 </WorkbenchEvidenceFrame></ResultPresentationProvider>;
 if(kind==='field-guide')return <ResultPresentationProvider store={presentation}><FieldGuide task={study||'tomato'} navigate={openWorkspace} session={fieldGuide} parentBusy={session.busy()||experiment.busy()}/></ResultPresentationProvider>;
 if(kind==='light-table')return <ResultPresentationProvider store={presentation}><LightTable store={lightTable} tool={lightTableTool(query)} navigate={openWorkspace}/></ResultPresentationProvider>;
 return <ResultPresentationProvider store={presentation}><EvidenceTableShell path={logicalPath} navigate={openWorkspace} depthActive={callers.current.depthActive} activeJob={nativeActive} returnPath={returnFrames.current.at(-1)?.path} questionHold={questionHold.current} onQuestionsOpen={beginQuestions} onQuestionsCancel={cancelQuestions} onRejoin={rejoinQuestions} onRestart={restartWalk} questionsRequest={questionsRequest} questionTask={study} nextDestination={kind==='inputs'?{label:'Return to teaching',path:callers.current.flowersTeaching}:undefined} footer={<WorkingStrip object={working} thumbnails={thumbnails} actionLabel={actionLabel} onAction={contextAction}/>}> 
  <div className="lt-rejoin-banner"><span>{instrumentReturn.current?'Research detour · your image, results and instrument selections are held.':'The connected LeafLab Field Guide is available.'}</span><button onClick={()=>navigate(instrumentReturn.current||'/tomato/guide',{restore:true})}>{instrumentReturn.current?.endsWith('/guide')?'Return to your Field Guide ↩':instrumentReturn.current?'Return to your light table ↩':'Open the connected demo →'}</button></div>
  {resolved.notice&&<p className="route-notice" role="status">{resolved.notice}</p>}{heldError&&<p className="route-notice" role="alert">{heldError}</p>}{restoreNotice&&<p className="studio-restore-notice" role="status">{restoreNotice}</p>}{page}
 </EvidenceTableShell></ResultPresentationProvider>;
}
