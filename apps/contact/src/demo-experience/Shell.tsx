import {useEffect,useRef,useState} from 'react';
import type {KeyboardEvent,ReactNode} from 'react';
import type {Navigate,NavigationOptions} from '../types';
import type {QuestionHold} from './state';
import {STUDIO_WORKSPACES,studioWorkspace,studioSections,studioSectionActive,studioNext,walkQuestions} from '../studio/structure';
import type {StudioDestination} from '../studio/structure';

type KnownJob={task:string;command:string;phase:string;path?:string};
type Props={path:string;navigate:Navigate;depthActive?:boolean;children:ReactNode;footer?:ReactNode;activeJob?:KnownJob;returnPath?:string;nextDestination?:StudioDestination;questionHold?:QuestionHold;questionTask?:'tomato'|'flowers';onQuestionsOpen?:(opener:HTMLElement|null)=>void;onQuestionsCancel?:()=>void;onRejoin?:()=>void;onRestart?:()=>void;questionsRequest?:number};
/** Internal caller supplies the owning surface for non-legacy native jobs. */
export function knownJobDestination(job:KnownJob){return job.path||'/'+job.task+'/live/jobs/'+job.command;}
function systemReducedMotion(){return typeof window!=='undefined'&&typeof window.matchMedia==='function'&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;}
/** Native modal inertness must end before an outside opener can receive focus. */
export function closeDialogAndRestoreFocus(dialog:HTMLDialogElement|null,opener:HTMLElement|null){
 if(dialog?.open)dialog.close();
 if(opener?.isConnected)opener.focus({preventScroll:true});
}
/** Keep boundary Tab presses inside the native dialog, including Chromium hosts. */
export function wrapDialogTab(event:KeyboardEvent<HTMLDialogElement>){
 if(event.key!=='Tab'||event.altKey||event.ctrlKey||event.metaKey)return;
 const dialog=event.currentTarget,controls=Array.from(dialog.querySelectorAll<HTMLElement>('button,a[href],input,select,textarea,summary,[tabindex]')).filter(control=>{
  const visibility=dialog.ownerDocument.defaultView?.getComputedStyle(control).visibility;
  return control.tabIndex>=0&&!control.matches(':disabled')&&!control.closest('[hidden],[inert],[aria-hidden="true"]')&&control.getClientRects().length>0&&visibility!=='hidden'&&visibility!=='collapse';
 });
 const active=dialog.ownerDocument.activeElement,first=controls[0],last=controls.at(-1);
 if(!first){event.preventDefault();dialog.focus();return;}
 if(!controls.includes(active as HTMLElement)||(event.shiftKey?active===first:active===last)){
  event.preventDefault();(event.shiftKey?last!:first).focus();
 }
}
/** One editorial frame. Navigation and presentation never own result authority. */
export function EvidenceTableShell({path,navigate,children,footer,activeJob,returnPath,nextDestination,questionHold,questionTask,onQuestionsOpen,onQuestionsCancel,onRejoin,onRestart,questionsRequest=0}:Props){
 const [present,setPresent]=useState(false),[systemReduced,setSystemReduced]=useState(systemReducedMotion),[additionalReduced,setAdditionalReduced]=useState(false),[panel,setPanel]=useState<'questions'|'view'>();
 const reduced=systemReduced||additionalReduced;
 const questions=useRef<HTMLDialogElement>(null),view=useRef<HTMLDialogElement>(null),opener=useRef<HTMLElement|null>(null),capturedHere=useRef(false),sections=useRef<HTMLDetailsElement>(null),more=useRef<HTMLDetailsElement>(null);
 const workspace=studioWorkspace(path),route=path.split('?')[0],next=nextDestination||studioNext(path);
 const method=questionTask==='tomato'?'/tomato/method?layer=deployment':'/flowers/method?context=fixed&arm=b&layer=training';
 useEffect(()=>{for(const [kind,ref] of [['questions',questions],['view',view]] as const){if(panel===kind&&!ref.current?.open)ref.current?.showModal();else if(panel!==kind&&ref.current?.open)ref.current.close();}},[panel]);
 useEffect(()=>{setPanel(undefined);if(more.current)more.current.open=false;},[path]);
 useEffect(()=>{if(typeof window.matchMedia!=='function')return;const media=window.matchMedia('(prefers-reduced-motion: reduce)'),changed=()=>setSystemReduced(media.matches);media.addEventListener?.('change',changed);return()=>media.removeEventListener?.('change',changed);},[]);
 useEffect(()=>{const closeOnHistory=()=>setPanel(undefined);window.addEventListener('popstate',closeOnHistory);return()=>window.removeEventListener('popstate',closeOnHistory);},[]);
 function openQuestions(){opener.current=more.current?.contains(document.activeElement)?more.current.querySelector('summary'):document.activeElement as HTMLElement;capturedHere.current=!questionHold;onQuestionsOpen?.(opener.current);setPanel('questions');}
 useEffect(()=>{if(questionsRequest)openQuestions();},[questionsRequest]);
 function close(cancel=true){if(panel==='questions'&&cancel&&capturedHere.current)onQuestionsCancel?.();setPanel(undefined);closeDialogAndRestoreFocus(panel==='questions'?questions.current:view.current,opener.current);}
 function go(destination:string,options?:NavigationOptions){if(sections.current)sections.current.open=false;if(more.current)more.current.open=false;if((destination==='/map'||destination==='/conclusion')&&route!==destination||route==='/tomato/claim-test'&&destination.split('?')[0]==='/tomato/public-check')navigate(destination,{...options,depth:true});else navigate(destination,options);}
 function link(destination:StudioDestination,options?:NavigationOptions,current=false){return <a href={'#'+destination.path} aria-current={current?'page':undefined} onClick={event=>{if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;event.preventDefault();go(destination.path,options);}}>{destination.label}</a>;}
 function depth(destination:string){close(false);navigate(destination,{depth:true});}
 function motionControl(){return systemReduced?<p className="walk-system-motion" role="status">Reduced motion · system preference</p>:<button aria-pressed={additionalReduced} onClick={()=>setAdditionalReduced(value=>!value)}>Reduce motion <span>{additionalReduced?'On':'Off'}</span></button>;}
 return <div className={'contact-app evidence-table research-studio evidence-walk claim-test evidence-workspace '+(present?'et-projector studio-present walk-present':'')} aria-label="LeafLab Research Studio — The Claim Test" data-reduce-motion={reduced} data-workspace={workspace}>
  <a className="skip-link" href="#main-workspace" onClick={event=>{event.preventDefault();document.getElementById('main-workspace')?.focus({preventScroll:true});}}>Skip to work surface</a>
  <header className="studio-masthead walk-masthead">
   <a className="studio-brand walk-brand" href="#/tomato/live" onClick={event=>{if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;event.preventDefault();navigate('/tomato/live',{leaveDepth:true});}}>LeafLab <span>The Claim Test</span></a>
   <nav className="walk-primary" aria-label="Main navigation">{link({label:'Tomato',path:'/tomato/live'},{leaveDepth:true},workspace==='tomato')}{link({label:'Flowers',path:'/flowers'},{leaveDepth:true},workspace==='flowers')}{link({label:'Research',path:'/research'},{leaveDepth:true},workspace==='research')}</nav>
   <nav className="studio-utilities walk-utilities" aria-label="Studio utilities">
    {(questionHold||returnPath||activeJob)&&<button className="visual-held-resume" data-held-resume onClick={()=>{if(questionHold)onRejoin?.();else if(returnPath)navigate(returnPath,{restore:true});else if(activeJob)navigate(knownJobDestination(activeJob),{leaveDepth:true});}}>Resume ↩</button>}
    <details ref={more} className="visual-more" onKeyDown={event=>{if(event.key==='Escape'){event.preventDefault();event.currentTarget.open=false;event.currentTarget.querySelector('summary')?.focus();}}}><summary id="studio-more">More <span aria-hidden="true">⌄</span></summary><div className="visual-more-actions"><button onClick={()=>go(method,{depth:true})}>Method</button><button id="studio-evidence" aria-label="Q&A / Evidence" onClick={()=>{if(more.current)more.current.open=false;openQuestions();}}>Q&amp;A <span aria-hidden="true">↗</span></button><button aria-label="View settings" onClick={()=>{opener.current=more.current?.querySelector('summary')||document.activeElement as HTMLElement;if(more.current)more.current.open=false;setPanel('view');}}>View</button><button id="studio-map" onClick={()=>go('/map')}>Map</button><button onClick={()=>go('/tomato/public-check',{depth:true})}>Latest public-photo check</button><button id="studio-finish" className="studio-finish" onClick={()=>go('/conclusion')}>Finish demo</button>
     <details ref={sections} className="studio-section-depth" data-restore-id="workspace-destinations"><summary>Explore {workspace==='research'?'the project':workspace==='tomato'?'Tomato':'Flowers'}</summary><nav aria-label={workspace+' sections'}>{studioSections(workspace).map(item=><span key={item.path}>{link(item,undefined,studioSectionActive(path,item.path))}</span>)}</nav></details>
     {footer&&<details className="studio-object-depth" data-restore-id="current-working-object"><summary>Current working object</summary>{footer}</details>}
     {next&&<div className="studio-optional-next"><span>Continue the walk</span>{link(next)}</div>}
    </div></details>
   </nav>
  </header>
  <nav className="walk-domains sr-only" aria-label="Study workspaces">{STUDIO_WORKSPACES.filter(item=>item.id!=='research').map(item=><span key={item.id}>{link(item,{leaveDepth:true},workspace===item.id)}</span>)}</nav>
  <div className="application-body"><main id="main-workspace" data-restore-scope={path} tabIndex={-1}>
   {(returnPath||questionHold||activeJob)&&<div className="studio-inline-context">
    {questionHold?<div className="walk-question-hold" role="status"><span>Exploring from <strong>{questionHold.label}</strong></span><button onClick={onRejoin}>Rejoin exact view ↩</button></div>:returnPath&&<button className="studio-return" onClick={()=>navigate(returnPath,{restore:true})}>Return to work ↩</button>}
    {activeJob&&<a className="studio-known-job" href={'#'+knownJobDestination(activeJob)} onClick={event=>{if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;event.preventDefault();navigate(knownJobDestination(activeJob),{leaveDepth:true});}}>Known {activeJob.task}: {activeJob.phase}</a>}
   </div>}{children}</main></div>
  <dialog ref={questions} className="studio-evidence-dialog walk-dialog walk-questions" aria-labelledby="studio-evidence-title" onKeyDown={wrapDialogTab} onCancel={event=>{event.preventDefault();close();}} onClose={()=>{if(panel==='questions')setPanel(undefined);}}>
   <header><p className="eyebrow">Q&amp;A / Context held · no model execution</p><button autoFocus onClick={()=>close()}>Close evidence ×</button></header><h2 id="studio-evidence-title" className="editorial-question">Ask. Inspect. Rejoin.</h2>
   <p>Your object and selected view stay held while you inspect the evidence. Current job observations stay current.</p>
   <div className="walk-question-list">{walkQuestions(questionTask).map(item=><button key={item.path} onClick={()=>depth(item.path)}><span>{item.label}<small>{item.detail}</small></span><span aria-hidden="true">↗</span></button>)}</div>
   <footer>{questionHold&&<button className="primary" onClick={()=>{close(false);onRejoin?.();}}>Rejoin exact view ↩</button>}{motionControl()}<p>Questions open retained evidence, not generated answers. Different populations remain separate.</p></footer>
  </dialog>
  <dialog ref={view} className="walk-dialog walk-view" aria-labelledby="walk-view-title" onKeyDown={wrapDialogTab} onCancel={event=>{event.preventDefault();close();}} onClose={()=>{if(panel==='view')setPanel(undefined);}}>
   <header><p className="eyebrow">View / Presentation only</p><button autoFocus onClick={()=>close()}>Close view ×</button></header><h2 id="walk-view-title" className="editorial-question">Present clearly.</h2>
   <button aria-label="Present / Projector" aria-pressed={present} onClick={()=>setPresent(value=>!value)}>Present <span>{present?'On':'Off'}</span></button>{motionControl()}<p>Presentation scale is not native browser zoom or proof of physical projector readability. All evidence remains available.</p>
   {onRestart&&<section className="walk-restart"><h3>Restart the presentation?</h3><p>Keep current inputs and results. No job is cancelled, no result deleted and no service stopped.</p><button onClick={()=>{close(false);onRestart();}}>Restart the walk — keep current inputs and results</button></section>}
  </dialog>
 </div>;
}
export const StudioShell=EvidenceTableShell;
