import {useEffect,useRef,useState,useSyncExternalStore} from 'react';
import type {Navigate} from '../types';
import {downloadJson} from '../components';
import {Surroundings,DEFAULT_SURROUNDINGS,type SurroundingsSelection} from './Surroundings';
import {DecisionMicroscope,DEFAULT_MICROSCOPE,type MicroscopeSelection} from './DecisionMicroscope';
import {FlowersMap,DEFAULT_FLOWERS,type FlowersSelection} from './FlowersMap';
import {FlowersTeaching,DEFAULT_TEACHING,type TeachingSelection} from './FlowersTeaching';
import {LAB_TOOLS,MAIN_LAB_STEPS,LIGHT_TABLE_KEY,LightTableStore,readLightTable,lightTablePath,lightTableExport,nextLightTableTool,type LabTool,type LabSelection,type ObservationInput} from './state';

const labels={surroundings:'Background check',microscope:'Tomato crops',teaching:'Flowers teaching switch',flowers:'Flowers comparison'};
const chapterLabels={microscope:{title:'Inspect',study:'Tomato'},teaching:{title:'Teach',study:'Flowers'},flowers:{title:'Compare',study:'Flowers'}};
const nextCopy={surroundings:'Return to Flowers',microscope:'Try the Flowers teaching switch',teaching:'Inspect the completed A/B study',flowers:'Collect your findings'};
const scopeCopy={surroundings:'Optional · 12 exposed Tomato photos, all saved conditions.',microscope:'Tomato · inspect the input, then test the meaning of the answer.',teaching:'Flowers · see the measured gain, switch the lesson, then inspect the exceptions.',flowers:'Flowers · same compact student, separately trained teaching recipes.'};
export function createLightTableStore(){
 try{return new LightTableStore(typeof window==='undefined'?undefined:readLightTable(window.sessionStorage.getItem(LIGHT_TABLE_KEY)));}catch{return new LightTableStore();}
}
function cleanSelection(value:object):LabSelection{return Object.fromEntries(Object.entries(value).filter(([,v])=>v!==undefined));}
/** Explicit method-to-evidence action; ordinary Compare navigation still resumes. */
export function teachingComparisonSelection(selection:FlowersSelection):FlowersSelection{
 const {recordId,...rest}=selection;
 return {...rest,contrast:'b-a',...(selection.contrast==='b-a'&&recordId?{recordId}:{})};
}
export function LightTable({store,tool,navigate,embedded=false,embeddedReducedMotion=false}:{store:LightTableStore;tool:LabTool;navigate:Navigate;embedded?:boolean;embeddedReducedMotion?:boolean}){
 const state=useSyncExternalStore(store.subscribe,store.getSnapshot,store.getSnapshot);
 const [systemReduced,setSystemReduced]=useState(()=>typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches);
 const [replay,setReplay]=useState(0),[notice,setNotice]=useState(''),[storageWarning,setStorageWarning]=useState('');
 const notebook=useRef<HTMLDialogElement>(null),opener=useRef<HTMLElement|null>(null),menu=useRef<HTMLDetailsElement>(null),main=useRef<HTMLElement>(null);
 const previousTool=useRef(tool),lastSlip=useRef<string|undefined>(undefined);
 const reduced=systemReduced||state.reducedMotion||(embedded&&embeddedReducedMotion);
 const surroundings=(state.selections.surroundings||DEFAULT_SURROUNDINGS) as SurroundingsSelection;
 const microscope=(state.selections.microscope||DEFAULT_MICROSCOPE) as MicroscopeSelection;
 const flowers=(state.selections.flowers||DEFAULT_FLOWERS) as FlowersSelection;
 const teaching=(state.selections.teaching||DEFAULT_TEACHING) as TeachingSelection;
 const selected={surroundings,microscope,teaching,flowers}[tool];
 useEffect(()=>{store.activate(tool);if(previousTool.current!==tool){previousTool.current=tool;setNotice('');main.current?.scrollTo({top:0});main.current?.focus({preventScroll:true});}},[store,tool]);
 useEffect(()=>{try{sessionStorage.setItem(LIGHT_TABLE_KEY,JSON.stringify(state));setStorageWarning('');}catch{setStorageWarning('Refresh recovery is unavailable in this browser. Keep this tab open or export your observations.');}},[state]);
 useEffect(()=>{const media=window.matchMedia('(prefers-reduced-motion: reduce)'),changed=()=>setSystemReduced(media.matches);media.addEventListener('change',changed);return()=>media.removeEventListener('change',changed);},[]);
 function go(next:LabTool){store.activate(next);navigate(lightTablePath(next));}
 function openTeachingComparison(){store.select('flowers',cleanSelection(teachingComparisonSelection(flowers)));go('flowers');}
 function openNotebook(){opener.current=document.activeElement as HTMLElement;notebook.current?.showModal();}
 function closeNotebook(){notebook.current?.close();opener.current?.focus({preventScroll:true});}
 function observe(value:ObservationInput){
  try{store.select(tool,cleanSelection(selected));const slip=store.observe(value);lastSlip.current=slip.id;setNotice('Observation saved. Select its slip below to return to this exact view.');}
  catch(error){setNotice((error as Error).message);}
 }
 function restore(id:string){try{store.restore(id);const next=store.getSnapshot().tool;closeNotebook();go(next);setNotice('Returned to the exact saved selection.');}catch(error){setNotice((error as Error).message);}}
 function exportNotebook(){downloadJson(lightTableExport(store.getSnapshot()),'leaflab-light-table-observations.json');}
 useEffect(()=>{
  const key=(event:KeyboardEvent)=>{
   if(event.ctrlKey||event.metaKey||event.altKey||event.repeat||notebook.current?.open||(event.target as Element)?.closest('input,textarea,select,[contenteditable="true"],summary,dialog[open]'))return;
   if(['1','2','3','4'].includes(event.key)){event.preventDefault();go(LAB_TOOLS[Number(event.key)-1]);}
   if(event.key.toLowerCase()==='r'){event.preventDefault();setReplay(v=>v+1);}
   if(event.key.toLowerCase()==='p'){event.preventDefault();store.setPresenter(!store.getSnapshot().presenter);}
  };window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key);
 },[store,navigate]);
 const exploration=[['Tomato Field Guide · live','/tomato/guide'],['Flowers Field Guide · live A/B','/flowers/guide'],['Background check · Optional',lightTablePath('surroundings')],['Original research question','/tomato/chapters/application-comparison'],['All 12 background cases','/tomato/context-trial'],['Unseen-photo diagnostic check','/tomato/public-check'],['Fixed teaching & control','/flowers/phases/fixed'],['Adaptive findings','/flowers/phases/adaptive'],['Bridge comparisons','/flowers/supplement'],['Research atlas · 38 stages','/research'],['Methods & sources','/flowers/method?context=fixed'],['Live runtime readiness','/system']];
 return <div className="light-table" data-presenter={state.presenter} data-reduce-motion={reduced} data-lab-tool={tool}>
  <a className="lt-skip" href="#main-workspace" onClick={event=>{event.preventDefault();main.current?.focus();}}>Skip to instrument</a>
  {embedded?<div className="lt-embedded-context"><p>{scopeCopy[tool]}</p><button aria-label={'Open observations, '+state.observations.length+' saved'} onClick={openNotebook}>Observation notebook · {state.observations.length}</button></div>:<><header className="lt-masthead">
   <a className="lt-brand" href={'#'+lightTablePath('microscope')} onClick={event=>{event.preventDefault();go('microscope');}}><span>LeafLab</span><small>THE SEEING &amp;<br/>TEACHING LAB</small></a>
   <nav className="lt-tools" aria-label="Three connected demonstration steps">{MAIN_LAB_STEPS.map((item,i)=><button key={item} data-lt-go={item} aria-current={tool===item?'step':undefined} onClick={()=>go(item)}><span>0{i+1}</span><strong>{chapterLabels[item].title}</strong><small>{chapterLabels[item].study}</small></button>)}</nav>
   <div className="lt-mast-actions"><span className="lt-saved"><i/>Saved evidence</span><button className="lt-notebook-button" aria-label={'Open observations, '+state.observations.length+' saved'} onClick={openNotebook}>▤ <span>{state.observations.length}</span></button>
   <details className="lt-menu" ref={menu} onKeyDown={event=>{if(event.key==='Escape'){menu.current!.open=false;menu.current?.querySelector('summary')?.focus();}}}><summary id="lt-explore">Explore <span>⌄</span></summary><div><p>The same project. Your table stays here.</p>{exploration.map(([label,path])=><button key={path} onClick={()=>{menu.current!.open=false;menu.current?.querySelector('summary')?.focus();if(path===lightTablePath('surroundings'))go('surroundings');else navigate(path,{depth:true});}}>{label}<span>↗</span></button>)}</div></details></div>
  </header>
  <div className="lt-setting-bar"><span>{scopeCopy[tool]}</span><div><button onClick={()=>setReplay(v=>v+1)} aria-label="Replay current visual effect">↻ Replay</button><button aria-pressed={state.presenter} onClick={()=>store.setPresenter(!state.presenter)}>Presenter <kbd>P</kbd></button><button aria-pressed={reduced} disabled={systemReduced} onClick={()=>store.setReducedMotion(!state.reducedMotion)}>{systemReduced?'System: reduced motion':'Reduce motion'}</button></div></div></>}
  <main ref={main} id="main-workspace" className="lt-workspace" tabIndex={-1}>
   {storageWarning&&<p className="lt-alert" role="status">{storageWarning}</p>}
   <div className="lt-instrument" key={tool}>
    {tool==='surroundings'?<Surroundings selection={surroundings} onChange={s=>store.select(tool,cleanSelection(s))} onObserve={observe} replay={replay} reducedMotion={reduced}/>:tool==='microscope'?<DecisionMicroscope selection={microscope} onChange={s=>store.select(tool,cleanSelection(s))} onObserve={observe} replay={replay} reducedMotion={reduced}/>:tool==='teaching'?<FlowersTeaching selection={teaching} onChange={s=>store.select(tool,cleanSelection(s))} onObserve={observe} replay={replay} reducedMotion={reduced} onContinue={openTeachingComparison}/>:<FlowersMap selection={flowers} onChange={s=>store.select(tool,cleanSelection(s))} onObserve={observe} replay={replay} reducedMotion={reduced}/>}
   </div>
   <div className="lt-next"><p>{tool==='surroundings'?'Scores moved. None of these twelve labels changed.':tool==='microscope'?'A different answer is not necessarily a better answer.':tool==='teaching'?'That is the teaching change. Did it help?':'The whole-study gain includes classes that got worse.'}<small>{tool==='microscope'?'Selected illustrations, not a representative accuracy sample. Flowers tests a separate training comparison.':tool==='flowers'?'All 102 classes and all three fitted seeds remain in the result.':tool==='teaching'?'The illustration does not train a model. The next step uses separately trained checkpoints.':'A small exposed-data sensitivity check, not field reliability.'}</small></p><div className="lt-next-actions"><button data-lt-next={tool} onClick={()=>{if(tool==='teaching'){openTeachingComparison();return;}const next=nextLightTableTool(tool);next?go(next):openNotebook();}}>{nextCopy[tool]} <span>→</span></button>{tool==='microscope'&&<button className="lt-secondary-next" id="lt-public-check" onClick={()=>navigate('/tomato/public-check',{depth:true})}>See all 10 public-photo outcomes ↗</button>}</div></div>
  </main>
  <footer className="lt-trail" aria-label="Observation trail"><div className="lt-trail-label"><span>YOUR OBSERVATIONS</span><small>{state.observations.length?`${state.observations.length} saved · exact return`:'Keep a discovery from each tool'}</small></div><div className="lt-slip-strip">{state.observations.length?state.observations.map((o,i)=><button key={o.id} className="lt-slip" data-new={o.id===lastSlip.current} onClick={()=>restore(o.id)} title={o.detail}><span>0{i+1} · {labels[o.tool]}</span><strong>{o.title}</strong><b aria-hidden="true">↗</b></button>):MAIN_LAB_STEPS.map((t,i)=><div key={t} className="lt-empty-slip"><span>0{i+1}</span>{labels[t]}<i>Save a finding to keep it here</i></div>)}</div><span className="lt-announcement" role="status" aria-live="polite">{notice}</span></footer>
  <dialog className="lt-notebook" ref={notebook} aria-labelledby="lt-notebook-title" onCancel={event=>{event.preventDefault();closeNotebook();}}>
   <header><div><p>YOUR FIELD NOTES · SAVED EVIDENCE</p><h2 id="lt-notebook-title">What did you discover?</h2></div><button autoFocus onClick={closeNotebook}>Return to table ×</button></header>
   <div className="lt-conclusions"><section><span>01 / INSPECT · TOMATO</span><h3>A different view can change an answer.</h3><p>Two selected illustrations, not a representative accuracy sample. A change is not proof of correction. Hypothetical weighting does not run or improve the model; the public check retains failures.</p></section><section><span>02 / TEACH · FLOWERS</span><h3>Keep the global lesson. Add a matching view.</h3><p>A and B keep global supervision on the final fused answer. B adds corresponding targets for all ten views. The diagram illustrates a completed method; operating it does not train a model.</p></section><section><span>03 / COMPARE · FLOWERS</span><h3>A gain, with exceptions.</h3><p>The completed official-test comparison includes all classes and seeds, gains and regressions. The pairing control remains unresolved; adaptive benefit criteria were not met.</p></section></div>
   <p className="lt-notebook-scope">Optional background check: all 12 exposed photographs and three saved conditions, zero recorded label flips. A bounded sensitivity check, not field reliability. Its earlier observations remain in this notebook.</p>
   <div className="lt-notes-list">{state.observations.length?state.observations.map(o=><article key={o.id}><span>{labels[o.tool]}</span><h3>{o.title}</h3><p>{o.detail}</p><details><summary>Exact selection and source</summary><code>{o.source}</code><pre>{JSON.stringify(o.selection,null,2)}</pre></details><button onClick={()=>restore(o.id)}>Reopen this observation ↗</button></article>):<p>Use “Keep this observation” in an instrument. Its exact selection and source will be kept here, without creating a new scientific result.</p>}</div>
   <footer><button className="lt-primary" disabled={!state.observations.length} onClick={exportNotebook}>Export observation notebook ↓</button><p>Presentation notes only · no new inference · no new training</p><small>Keyboard: 1 Inspect / 2 Teach / 3 Compare / 4 optional Background · R replay · P presenter. Input controls retain their own keys.</small></footer>
  </dialog>
 </div>;
}
