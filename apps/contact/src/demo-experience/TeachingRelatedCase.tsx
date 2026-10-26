import {useEffect,useRef,useState} from 'react';
import type {PageProps} from '../types';
import {ExportPanel} from '../walk/ExportPanel';
import {useBoundVisual} from '../result-effects/motion';
import {loadKnownTeachingTrace,type RelatedTeachingTrace,type TeachingCaseRow} from './teaching-records';

/** Only called with the explicit trace returned by the strict two-page join. */
export function TeachingRelatedTraceView({trace,inspectSource}:{trace:RelatedTeachingTrace;inspectSource:()=>void}){
 return <div className="teaching-related-trace" data-related-record="c-b:17:4" data-parent-record="b-a:17:4">
  <p className="pinned-record-badge">Photo {trace.join.image_id} · Seed {trace.join.seed} · {trace.join.reference_name}</p>
  <div className="teaching-unavailable-photo">Test photograph not attached</div>
  <p>Separate trained recipes · same photograph and fitted seed.</p>
  <div className="teaching-arm-trace" aria-label="Explicit reference-match outcomes only">{(['A','B','C'] as const).map(arm=><p key={arm} className={trace.arm_reference_match[arm]?'':'is-loss'}><strong>{({A:'Ordinary distillation',B:'View-matched teaching',C:'Relative transfer'})[arm]} ({arm})</strong><span>{trace.arm_reference_match[arm]?'Matches reference':'Differs from reference'}</span></p>)}</div>
  <div className="teaching-related-records">{trace.records.map(row=><p key={row.id} data-evidence-identity={row.id} data-polish-selected="true"><strong>{row.id.startsWith('b-a')?'B−A · regression':'C−B · correction'}</strong><code>{row.id}</code></p>)}</div>
  <p>{trace.limitations[0]}</p><p className="teaching-trace-limit">D, the original photo, wrong predicted classes and score vectors remain unspecified.</p>
  <button onClick={inspectSource}>Inspect the two exact sources →</button>
  <details data-restore-key="teaching-related-trace-export"><summary>Two-record trace and exact text export</summary><ExportPanel text={JSON.stringify(trace,null,2)} name="flowers-photo4-seed17-two-record-trace.json" label="Export two-record trace" scope="Two explicit source records plus join metadata and limitations; one photograph/one fitted seed, not a new experiment."/></details>
 </div>;
}

export function TeachingRelatedCase({props,parent,backPath}:{props:PageProps;parent:TeachingCaseRow;backPath:string}){
 const [trace,setTrace]=useState<RelatedTeachingTrace>(),[error,setError]=useState(''),[retry,setRetry]=useState(0),heading=useRef<HTMLHeadingElement>(null);
 const requested=props.query.get('case_related'),binding=trace?trace.sources[0].sha256+':b-a:17:4:c-b:17:4':'';
 const emphasis=useBoundVisual<HTMLElement>(props.restoreFocus?'':binding,'emphasis');
 useEffect(()=>{if(props.restoreFocus)return;heading.current?.focus({preventScroll:true});heading.current?.scrollIntoView({block:'nearest'});},[props.restoreFocus]);
 useEffect(()=>{
  setTrace(undefined);setError('');
  if(requested!=='c-b:17:4'||parent.id!=='b-a:17:4'){setError('Related record unavailable. Only the explicit b-a:17:4 → c-b:17:4 link is supported.');return;}
  const controller=new AbortController();let active=true;
  void loadKnownTeachingTrace({signal:controller.signal}).then(value=>{
   if(parent.seed!==value.join.seed||parent.image_id!==value.join.image_id||parent.reference_class!==value.join.reference_class||parent.reference_name!==value.join.reference_name)throw Error('The related source does not match this exact parent.');
   if(active)setTrace(value);
  }).catch(value=>{if(active)setError('Related record unavailable. '+(value instanceof Error?value.message:'The expected saved source was rejected.'));});
  return()=>{active=false;controller.abort();};
 },[requested,parent.id,parent.seed,parent.image_id,parent.reference_class,parent.reference_name,retry]);
 const back=()=>props.navigate(backPath,{restore:true});
 const inspectSource=()=>props.onReceipt({id:'study:flowers_fixed',title:'Same-photo explicit teaching records',origin:'saved',task:'flowers102',population:'One canonical photograph · fitted seed 17',summary:'B−A regression and C−B correction; no mechanism or rescue-rate claim.',data:{record:trace,selection:Object.fromEntries(props.query),returnTo:props.route+'?'+props.query,parentReturnTo:backPath},source:trace?.sources});
 return <section className="teaching-related-case" ref={emphasis} data-research-ready={Boolean(trace||error)} data-research-loading={!trace&&!error} data-requested-related={requested} aria-label="Explicit related record" onKeyDown={event=>{if(event.key==='Escape'&&!event.defaultPrevented){const open=event.currentTarget.querySelector<HTMLDetailsElement>('details[open]');event.preventDefault();event.stopPropagation();if(open){open.open=false;open.querySelector('summary')?.focus();}else back();}}}>
  <p className="eyebrow">Parent stays B−A · {parent.id}</p><h3 ref={heading} tabIndex={-1}>Same photograph. Same fitted seed.</h3>
  {trace?<TeachingRelatedTraceView trace={trace} inspectSource={inspectSource}/>:<div role="status"><p>{error||'Reading the two exact canonical seed-17/page-0 slices…'}</p><p>Parent A matches; B differs. No C or D outcome is displayed before child admission.</p>{error&&<button onClick={()=>setRetry(x=>x+1)}>Retry this related source</button>}</div>}
  <button data-teaching-parent={backPath} onClick={back}>{props.depthReturnPath===backPath?'← Back to the same results':'Open parent B−A record'}</button>
 </section>;
}
