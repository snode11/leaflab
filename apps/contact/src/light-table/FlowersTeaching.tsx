import {useEffect,useLayoutEffect,useRef,useState,type RefObject} from 'react';
import type {CapturedView} from '../live';
import {loadTeachingExample,teachingReadState,type TeachingExample,type TeachingReadState} from './teaching-data';
import {flowersStudy,loadFlowersSummary,FLOWERS_CLASS_SOURCE,type FlowersEffect} from './flowers-data';

export type TeachingSelection={recipe:'A'|'B';viewIndex:number};
export const DEFAULT_TEACHING:TeachingSelection={recipe:'A',viewIndex:5};
type Observation={title:string;detail:string;source:string};
export type FlowersTeachingProps={selection:TeachingSelection;onChange:(next:TeachingSelection)=>void;
 onObserve:(note:Observation)=>void;replay:number;reducedMotion:boolean;onContinue?:()=>void};
type BodyProps=FlowersTeachingProps&{example?:TeachingExample;loading?:boolean;error?:string;onRetry?:()=>void;
 failedCaptures?:readonly string[];onImageFailure?:(id:string)=>void;effect?:FlowersEffect;summaryError?:boolean;
 inspectorRef?:RefObject<HTMLDialogElement|null>;onInspect?:(opener?:HTMLElement)=>void;onCloseInspector?:()=>void};
const completed=flowersStudy('b-a');
const signed=(value:number)=>(value<0?'−':'+')+Math.abs(value).toFixed(2);

/** Completed whole-study results are independent of the operated illustration. */
function teachingOutcome(effect?:FlowersEffect,summaryError=false,onRetry?:()=>void){
 return <section className="ltt-outcome" data-teaching-outcome aria-label="Completed A versus B result">
  <header><strong>Completed official test · mean macro recall</strong><span>6,149 photographs · 102 classes · 3 fitted seeds</span></header>
  <div className="ltt-result-pair">
   <article><span>A · Ordinary teaching</span><strong>{completed.referenceRecall.toFixed(2)}%</strong><i className="ltt-result-track" aria-hidden="true"><i style={{width:completed.referenceRecall+'%'}}/></i></article>
   <span className="ltt-result-arrow" aria-hidden="true">→</span>
   <article><span>B · View-matched teaching</span><strong>{completed.candidateRecall.toFixed(2)}%</strong><i className="ltt-result-track" aria-hidden="true"><i style={{width:completed.candidateRecall+'%'}}/></i></article>
   <article className="ltt-result-gain"><span>The measured difference · B−A</span><strong>{signed(completed.delta)}<small> percentage points</small></strong>
    <small>{effect?`98.75% interval: ${signed(effect.low)} to ${signed(effect.high)} pp`:summaryError?'Interval unavailable · exact source could not be read':'Interval source pending'}</small>
    {summaryError&&<small className="ltt-interval-warning" role="status">Latest source read failed. {effect?'Showing the previously verified interval.':'No substitute interval is shown.'}
     {onRetry&&<button type="button" data-teaching-summary-retry onClick={event=>{focusBeforeRead(event.currentTarget);onRetry();}}>Re-read saved source</button>}</small>}</article>
  </div>
  <p className="ltt-result-balance"><b>{completed.corrections.toLocaleString('en-US')} corrections</b><span> / </span><b>{completed.regressions.toLocaleString('en-US')} regressions</b> · across 18,447 seed–photo outcomes; the same photos repeated across seeds.</p>
  <p className="ltt-result-scope">Average recognition rate across classes, not this photograph’s score. Saved results stay fixed when you switch A/B. Bars use 0–100%.</p>
 </section>;
}
const uri=(view:CapturedView)=>'data:'+view.mime+';base64,'+view.data_base64;
const viewName=(index:number)=>index===0?'00 · Overview':String(index).padStart(2,'0')+' · Detail';
const bounds=(view:CapturedView)=>view.bounds.join(', ');
export function validTeachingSelection(value:TeachingSelection){
 return value&&(value.recipe==='A'||value.recipe==='B')&&Number.isInteger(value.viewIndex)&&value.viewIndex>=0&&value.viewIndex<10;
}
export function teachingViewForKey(index:number,key:string){
 if(key==='Home')return 0;if(key==='End')return 9;
 if(key==='ArrowRight'||key==='ArrowDown')return(index+1)%10;if(key==='ArrowLeft'||key==='ArrowUp')return(index+9)%10;
 return index;
}
function focusBeforeRead(button:HTMLButtonElement){
 if(button.ownerDocument.activeElement===button)(button.closest('dialog')?.querySelector<HTMLElement>('[data-teaching-inspector-heading]')||button.closest('.lt-teaching')?.querySelector<HTMLElement>('[data-teaching-heading]'))?.focus({preventScroll:true});
}
function picture(view:CapturedView,role:'student'|'thumbnail'|'inspector',failed:readonly string[],onFailure?:(id:string)=>void){
 if(failed.includes(view.id))return <span className="ltt-image-missing" role="status">Exact capture unavailable. Re-read the same pinned source; no substitute picture.</span>;
 return <img src={uri(view)} data-teaching-photo={role}
  alt={'Actual saved student capture '+view.index+', '+view.kind}
  onError={()=>onFailure?.(view.id)}/>;
}

/** Targets/outputs are labelled symbols, not teacher imagery or score values. */
function guidanceDiagram(selection:TeachingSelection,ready:boolean,onSelect:(index:number,opener?:HTMLElement)=>void){
 const matched=selection.recipe==='B';
 return <section className="ltt-guidance" aria-label="Training guidance connections">
  <div className="ltt-global" data-teaching-global="fused" role="group" aria-label="Global guidance, unchanged in both A and B">
   <div className="ltt-global-target"><h3>Global teacher target</h3></div>
   <div className="ltt-global-arrow"><span>K</span><svg viewBox="0 0 74 24" aria-hidden="true"><path d="M2 12H68M59 3l10 9-10 9"/></svg></div>
   <div className="ltt-fused-answer"><h3>Final fused student answer</h3></div>
  </div>
  <p className="ltt-shared-note">Both retain supervised learning H. Global K supervises the fused answer.</p>
  <header className="ltt-guidance-state" data-teaching-guidance-state aria-live="polite">
   <div><h3>{matched?'B: a matching lesson for every view':'A: one global lesson'}</h3></div>
   <span className="ltt-target-count" data-teaching-target-count={matched?10:0}>{matched?'10':'0'}<small>view targets</small></span>
   <p>{matched?'Ten corresponding targets added; the global lesson stays.':'No individual-view teacher targets. The ten student views still exist.'}</p>
  </header>
  <p className="ltt-guidance-key"><b>t</b> Teacher target <b>↓</b> Training guidance <b>s</b> Student view output · open to inspect its pixels</p>
  <div className="ltt-view-guidance" role="group" aria-label="Ten corresponding view-output connections; Up and Down select">
   {Array.from({length:10},(_,index)=><div className="ltt-guidance-row" key={index} data-selected={selection.viewIndex===index}>
    {matched?<span className="ltt-target" data-teaching-target-view={index}><b>t{String(index).padStart(2,'0')}</b><span>Target for view {String(index).padStart(2,'0')}</span></span>:<span className="ltt-no-target" aria-hidden="true">—</span>}
    {matched?<svg className="ltt-view-edge" viewBox="0 0 24 26" role="img" aria-label={'Symbolic target '+index+' supervises student view '+index+' output'}
     data-teaching-edge-view={index} data-teaching-edge-from={index} data-teaching-edge-to={index}><path d="M12 1V23M5 16l7 7 7-7"/></svg>:<span className="ltt-no-edge" aria-hidden="true"/>}
    <button type="button" className="ltt-view-output" data-teaching-student-view={index} aria-pressed={selection.viewIndex===index} tabIndex={selection.viewIndex===index?0:-1} disabled={!ready}
     aria-haspopup="dialog" aria-controls="teaching-input-inspector" aria-label={'Inspect '+viewName(index)+' input and its schematic output'} onClick={event=>onSelect(index,event?.currentTarget)} onKeyDown={event=>{if(['ArrowRight','ArrowLeft','ArrowDown','ArrowUp','Home','End'].includes(event.key)){
      event.preventDefault();const next=teachingViewForKey(index,event.key);onSelect(next,event.currentTarget);
      event.currentTarget.closest('.ltt-view-guidance')?.querySelector<HTMLButtonElement>('[data-teaching-student-view="'+next+'"]')?.focus();}}}>
     <b>s{String(index).padStart(2,'0')}</b><span>{index===0?'Overview output':'Detail '+index+' output'}</span><small>{selection.viewIndex===index?'selected':'view '+index}</small>
    </button>
   </div>)}
  </div>
  <p className="ltt-symbol-key">Symbolic guidance, not measured teacher distributions or scores. No teacher pictures are shown. Selecting a row highlights one connection; B still contains all ten.</p>
 </section>;
}

/** Pure controlled view: selection operates a teaching diagram, never a model. */
export function FlowersTeachingBody({selection,onChange,onObserve,reducedMotion,onContinue,example,loading=false,error,onRetry,failedCaptures=[],onImageFailure,effect,summaryError,inspectorRef,onInspect,onCloseInspector}:BodyProps){
 if(!validTeachingSelection(selection))return <section className="lt-teaching"><h2>Exact teaching selection unavailable</h2><p>No other region or recipe was substituted.</p><button type="button" onClick={()=>onChange({...DEFAULT_TEACHING})}>Reset teaching selection</button></section>;
 const selected=example?.result.views[selection.viewIndex],matched=selection.recipe==='B';
 const selectView=(viewIndex:number)=>onChange({...selection,viewIndex});
 const inspectView=(viewIndex:number,opener?:HTMLElement)=>{selectView(viewIndex);onInspect?.(opener);};
 const observe=()=>{if(example&&selected)onObserve({title:'Teaching '+selection.recipe+' · '+viewName(selected.index),
  detail:'Completed B−A study: '+completed.referenceRecall.toFixed(2)+'% → '+completed.candidateRecall.toFixed(2)+'% mean macro recall; '+signed(completed.delta)+' pp across 102 classes and three fitted seeds on 6,149 test photographs. '+completed.corrections+' corrections / '+completed.regressions+' regressions are seed–photo outcomes, not independent photos. Guidance schematic illustration only. '+(matched?'B adds ten corresponding target-to-view-output connections, with 0.25 V averaged across all ten views. ':'A has no individual-view teacher targets. ')
   +'Global target → final fused student answer remains in both recipes. Actual selected input bounds ['+bounds(selected)+']. Targets and view outputs are symbols, not teacher pictures or measured scores.',
  source:FLOWERS_CLASS_SOURCE+'; illustration: '+example.source.path+' · SHA-256 '+example.source.sha256+' · request '+example.result.request_id+' · capture '+selected.id});};
 const recovering=Boolean(error||failedCaptures.length),retryControl=onRetry&&<button className="ltt-retry" type="button" disabled={loading} data-teaching-retry onClick={event=>{focusBeforeRead(event.currentTarget);onRetry();}}>
  {recovering?'Retry same retained source':'Re-read pinned example'}</button>;
 return <section className="lt-teaching" data-reduced-motion={reducedMotion} data-teaching-recipe-selected={selection.recipe}>
  <header className="ltt-heading"><div><p className="ltt-kicker">02 / Flowers · change the teaching, not the student</p>
   <h2 tabIndex={-1} data-teaching-heading>Can better teaching improve the same small model?</h2>
   <p>Same small model. Same ten views. A different training lesson.</p></div></header>
  <div className="ltt-content"><div className="ltt-story">{teachingOutcome(effect,summaryError,onRetry)}
  <div className="ltt-result-actions">{onContinue&&<button type="button" className="ltt-continue" data-teaching-continue onClick={onContinue}>Inspect the gains and losses <span aria-hidden="true">→</span></button>}
   <details className="ltt-talk"><summary>What to say · 30 seconds</summary><div>
    <p>“We kept the small student model and its ten views fixed. A uses a global teacher target. B also gives each view a matching target. On the completed test, average class recall rose from {completed.referenceRecall.toFixed(2)}% to {completed.candidateRecall.toFixed(2)}%—a {completed.delta.toFixed(2)}-point gain.”</p>
    <ol><li><b>Switch to B:</b> “The ten added connections are the training change—not new training happening here.”</li><li><b>Select a view:</b> “This saved input illustrates a region; it does not show a per-view prediction.”</li><li><b>Inspect gains and losses:</b> “The average improved, but not every class or photograph. Let’s check the exceptions and the control.”</li></ol>
   </div></details></div></div><div className="ltt-instrument">
  <div className="ltt-method-heading"><div><h3>Try the teaching switch</h3></div>
   <div className="ltt-operator"><div className="ltt-recipe-switch" role="group" aria-label="Teaching recipe illustration">
    {(['A','B'] as const).map(recipe=><button type="button" key={recipe} data-teaching-recipe={recipe} aria-pressed={selection.recipe===recipe}
     onClick={()=>onChange({...selection,recipe})} onKeyDown={event=>{if(['ArrowLeft','ArrowRight','Home','End'].includes(event.key)){
      event.preventDefault();const next=event.key==='Home'?'A':event.key==='End'?'B':recipe==='A'?'B':'A';onChange({...selection,recipe:next});
      event.currentTarget.parentElement?.querySelector<HTMLButtonElement>('[data-teaching-recipe="'+next+'"]')?.focus();}}}>
     <strong>{recipe}</strong><span>{recipe==='A'?'Global only':'Add matched views'}<small>{recipe==='A'?'Ordinary distillation':'View-matched distillation'}</small></span>
    </button>)}
   </div><div className="ltt-view-picker"><span>Explore the actual inputs</span><button type="button" data-teaching-open-inspector disabled={!example} aria-haspopup="dialog" aria-controls="teaching-input-inspector" onClick={event=>onInspect?.(event.currentTarget)}>Inspect 10 views ↗</button></div></div>
  </div>
  <p className="ltt-display-only">Symbolic guidance only—not training, inference or a weight change.</p>
  {(loading||error)&&<div className="ltt-read-status" role="status" data-teaching-last-valid={Boolean(example)}>
   {example?(error?'Showing the last authenticated example. The same-source read failed; no replacement was used.':'Showing the last authenticated example while re-reading its source.'):
    error?'The pinned example is unavailable. No substitute or live request was used.':'Reading the pinned retained example…'}
  </div>}
  {recovering&&retryControl}
  <div className="ltt-workspace">
   <figure className="ltt-selected-input" data-teaching-selected-input={selection.viewIndex}>
    <figcaption><span className="ltt-card-label">Historical B/17 student input</span><h3>{selected?viewName(selected.index):'Selected student input'}</h3><p>Pixels stay fixed when the recipe changes.</p></figcaption>
    <div className="ltt-photo-plane">{selected?picture(selected,'student',failedCaptures,onImageFailure):<p>Actual pixels appear only after source admission. No substitute.</p>}</div>
    <p className="ltt-input-note"><strong>224 × 224 student capture.</strong> Not a per-view prediction or an answer generated by this switch.</p>
    {example&&selected&&<button type="button" className="ltt-open-current" data-teaching-inspect-current aria-haspopup="dialog" aria-controls="teaching-input-inspector" onClick={event=>onInspect?.(event.currentTarget)}>Enlarge this input ↗</button>}
   </figure>
   {guidanceDiagram(selection,Boolean(example),inspectView)}
  </div>
  </div></div>
  {example&&selected&&<dialog id="teaching-input-inspector" className="ltt-inspector" ref={inspectorRef} aria-labelledby="teaching-inspector-title" aria-describedby="teaching-inspector-purpose" onCancel={event=>{event.preventDefault();onCloseInspector?.();}} onKeyDown={event=>{
   if(event.key!=='Tab')return;const controls=Array.from(event.currentTarget.querySelectorAll<HTMLElement>('button:not(:disabled):not([tabindex="-1"])'));
   const active=event.currentTarget.ownerDocument.activeElement,first=controls[0],last=controls[controls.length-1];
   if(first&&last&&event.shiftKey&&(active===first||!controls.includes(active as HTMLElement))){event.preventDefault();last.focus();}
   else if(first&&!event.shiftKey&&active===last){event.preventDefault();first.focus();}
  }}>
   <header><div><p className="ltt-card-label">Inspect actual saved inputs · historical B/17</p><h2 id="teaching-inspector-title" data-teaching-inspector-heading tabIndex={-1}>Pick a view. See exactly what entered.</h2></div><button type="button" autoFocus data-teaching-close-inspector onClick={onCloseInspector}>Return to teaching ×</button></header>
   <p id="teaching-inspector-purpose">Changes here: the saved pixels and their location. This is input inspection, not a new prediction. The study result stays fixed.</p>
   {error&&<p className="ltt-inspector-status" role="status">Showing the last authenticated example. The same-source read failed.</p>}
   <div className="ltt-inspector-panes" data-teaching-inspector-selection={selected.index}>
    <figure><figcaption aria-live="polite"><strong>{viewName(selected.index)}</strong><span>Actual 224 × 224 student capture</span></figcaption><div className="ltt-inspector-photo">{picture(selected,'inspector',failedCaptures,onImageFailure)}</div></figure>
    <section className="ltt-inspector-location"><h3>Where this view came from</h3><div className="ltt-geometry"><svg viewBox={'0 0 '+example.result.input.width+' '+example.result.input.height} role="img" aria-label={'Recorded bounds '+bounds(selected)+' within the submitted input'}>
     <rect className="ltt-input-outline" x="0" y="0" width={example.result.input.width} height={example.result.input.height}/>
     <rect className="ltt-region-bounds" data-teaching-region={selected.index} x={selected.bounds[0]} y={selected.bounds[1]} width={selected.bounds[2]-selected.bounds[0]} height={selected.bounds[3]-selected.bounds[1]}/>
    </svg><p data-teaching-bounds>[{bounds(selected)}]<br/>within the {example.result.input.width} × {example.result.input.height} submitted input.</p></div><p className="ltt-geometry-limit">Recorded coordinate frame—not a reconstructed photo, saliency map or learned boundary.</p><p className="ltt-inspector-recipe">Recipe {selection.recipe} stays selected. {matched?'All ten matching teacher connections stay on.':'The global lesson stays on; no individual-view teacher connections.'}</p></section>
   </div>
   <section className="ltt-captures" aria-label="Actual captured inputs"><header><h3>Choose another view</h3><p>Selected: {viewName(selected.index)} · Arrow keys, Home / End</p></header>
   <div className="ltt-filmstrip" role="group" aria-label="Ten saved captures; Left and Right, Home and End select">
    {example.result.views.map(view=><button type="button" key={view.id} data-teaching-view={view.index} aria-pressed={view.index===selected.index}
     tabIndex={view.index===selected.index?0:-1} aria-label={viewName(view.index)+'; recorded bounds '+bounds(view)} onClick={()=>selectView(view.index)}
     onKeyDown={event=>{if(['ArrowRight','ArrowLeft','Home','End'].includes(event.key)){
      event.preventDefault();const next=teachingViewForKey(view.index,event.key);selectView(next);
      event.currentTarget.parentElement?.querySelector<HTMLButtonElement>('[data-teaching-view="'+next+'"]')?.focus();}}}>
     {picture(view,'thumbnail',failedCaptures,onImageFailure)}<span>{viewName(view.index)}</span>
    </button>)}
   </div>
   </section>{recovering&&retryControl}
  </dialog>}
  <div className="ltt-actions"><button type="button" data-teaching-observe disabled={!example} onClick={observe}>Keep this teaching observation</button>
   <p>Keep the measured finding and this exact illustration together in your notebook.</p></div>
  <details className="ltt-source"><summary>Source and teaching limits</summary>
   <div className="ltt-formula"><code>A: 0.75 H + 0.25 K(global → fused)</code><code>B: 0.75 H + 0.25 K(global → fused) + 0.25 V</code><p>V is averaged across all ten views, not ten unaveraged 0.25 additions.</p></div>
   <p>The outcome panel covers every class and all three fitted seeds. Its 98.75% interval is adjusted and conditional on these completed fits, not a guarantee for a new population or a new training run. Values are rounded independently. Corrections and regressions use seed–photo outcomes, not the macro-recall denominator.</p><code>{FLOWERS_CLASS_SOURCE}</code>
   {effect&&<code>Interval: {effect.source.path} · SHA-256 {effect.source.sha256}</code>}
   <p>The final fused student answer averages overview and pooled-detail branch probabilities. The global teacher target remains attached to that answer in both recipes.</p>
   <p>A historical B/17 student capture explains the region. It is not a paired A/B image result or an official-test case photograph. No numerical per-view predictions, teacher distributions or teacher images are loaded by this page. Target and output symbols do not claim distinct measured scores.</p>
   <p>The frozen teacher is vision-only DINOv2 with a Flowers classifier, not a VLM. H averages overview and pooled-detail branch cross-entropies. K uses the global target at the final fused answer. B adds corresponding-view distillation at temperature 4, across all ten individual view logits. The unchanged global target uses its historical center-crop preprocessing; it is not the aligned overview target 0.</p>
   <p>The completed A and B fits are separately trained checkpoints, with the same deployment architecture and fusion. This UI does not switch their weights. This method illustration does not prove a pairing mechanism or explain each class change; relative-view teaching remains in the separate C/D comparison. The result action opens the completed A/B study, not a result produced by the switch.</p>
   {example&&<><code>{example.source.path} · SHA-256 {example.source.sha256}</code><code>Request {example.result.request_id} · {example.result.model.id} · checkpoint {example.result.model.checkpoint_sha256}</code></>}
   {!recovering&&retryControl}
  </details>
 </section>;
}

/** One finite emphasis; cleanup cancels it on selection/replay/unmount. */
export function emphasizeTeaching(root:HTMLElement,reducedMotion:boolean){
 const noop=()=>{};
 if(reducedMotion||root.ownerDocument?.hidden||root.ownerDocument?.defaultView?.matchMedia?.('(prefers-reduced-motion: reduce)').matches)return noop;
 const running:Animation[]=[];
 root.querySelectorAll<HTMLElement>('[data-teaching-edge-view],[data-teaching-guidance-state],[data-teaching-student-view][aria-pressed="true"]').forEach(element=>{
  if(typeof element.animate==='function')running.push(element.animate([{opacity:.4,transform:'translateX(-4px)'},{opacity:1,transform:'none'}],{duration:440,easing:'ease-out'}));
 });
 return()=>running.forEach(animation=>animation.cancel());
}

type TeachingIntent=TeachingSelection&{replay:number};
/** Data readiness never queues an action that already settled without pixels. */
export function teachingEmphasisRequested(previous:TeachingIntent|undefined,current:TeachingIntent,ready:boolean){
 return ready&&previous!==undefined&&(previous.recipe!==current.recipe||previous.viewIndex!==current.viewIndex||previous.replay!==current.replay);
}

export function FlowersTeaching(props:FlowersTeachingProps){
 const root=useRef<HTMLDivElement>(null),[read,setRead]=useState<TeachingReadState>({loading:true}),[retry,setRetry]=useState(0),[failed,setFailed]=useState<string[]>([]);
 const [outcome,setOutcome]=useState<{effect?:FlowersEffect;summaryError?:boolean}>({});
 const inspector=useRef<HTMLDialogElement>(null),inspectorOpener=useRef<HTMLElement|undefined>(undefined),[inspecting,setInspecting]=useState(false);
 const closeInspector=()=>{inspector.current?.close();setInspecting(false);if(inspectorOpener.current?.isConnected)inspectorOpener.current.focus({preventScroll:true});};
 useLayoutEffect(()=>{const dialog=inspector.current;if(!inspecting||!dialog)return;dialog.showModal();return()=>{if(dialog.open)dialog.close();};},[inspecting]);
 const previousIntent=useRef<TeachingIntent|undefined>(undefined);
 useEffect(()=>{
  const controller=new AbortController();let current=true;
  setRead(previous=>teachingReadState(previous,{kind:'loading'}));
  loadTeachingExample({signal:controller.signal}).then(example=>{if(current){setRead(previous=>teachingReadState(previous,{kind:'success',example}));setFailed([]);}},
   error=>{if(current)setRead(previous=>teachingReadState(previous,{kind:'failure',message:(error as Error).message}));});
  return()=>{current=false;controller.abort();};
 },[retry]);
 useEffect(()=>{const controller=new AbortController();let active=true;
  loadFlowersSummary({signal:controller.signal}).then(summary=>{if(active)setOutcome({effect:summary['b-a']});},()=>{if(active)setOutcome(previous=>({...previous,summaryError:true}));});
  return()=>{active=false;controller.abort();};
 },[retry]);
 useLayoutEffect(()=>{
  const current={...props.selection,replay:props.replay},requested=teachingEmphasisRequested(previousIntent.current,current,Boolean(read.example));
  previousIntent.current=current;
  if(root.current&&requested&&validTeachingSelection(props.selection))return emphasizeTeaching(root.current,props.reducedMotion);
 },[props.selection.recipe,props.selection.viewIndex,props.replay,props.reducedMotion,read.example]);
 return <div ref={root}><FlowersTeachingBody {...props} {...read} {...outcome} failedCaptures={failed}
  inspectorRef={inspector} onInspect={opener=>{inspectorOpener.current=opener||document.activeElement as HTMLElement;setInspecting(true);}} onCloseInspector={closeInspector}
  onImageFailure={id=>setFailed(previous=>previous.includes(id)?previous:[...previous,id])} onRetry={()=>setRetry(value=>value+1)}/></div>;
}
