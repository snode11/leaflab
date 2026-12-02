import {useEffect,useRef,useState} from 'react';
import type {PageProps} from '../types';
import {useBoundVisual} from '../result-effects/motion';
import {TeachingExport} from './TeachingExport';
import {TeachingRelatedCase} from './TeachingRelatedCase';
import {loadTeachingCasePage,teachingCaseSelection,teachingCasePath,teachingComparisonReturnPath,validateTeachingCases,relatedTeachingPath,relatedTeachingParentPath,type TeachingCasesData} from './teaching-records';
export {teachingCaseSelection,teachingCasePath,teachingComparisonReturnPath,validateTeachingCases} from './teaching-records';
export type {TeachingCasesData} from './teaching-records';

/** Do not consume a requested identity while its source-bound destination is absent. */
export function focusTeachingCaseSelection(record:string,previous:string,doc:Pick<Document,'getElementById'>,allowFocus=true,restoreFocus=false){
 if(restoreFocus)return previous;
 if(record===previous)return previous;
 const target=doc.getElementById(record?'teaching-pinned-case':'teaching-open-'+previous);
 if(!target||record&&(!target.hasAttribute('data-case-selected')||target.getAttribute('data-evidence-identity')!==record))return previous;
 if(allowFocus){if(record)target.scrollIntoView({block:'start'});target.focus({preventScroll:true});}
 return record;
}

export function TeachingCases(props:PageProps&{contrast:string;compact?:boolean;initialData?:TeachingCasesData;onInspectControl?:()=>void}){
 const s=teachingCaseSelection(props.query),[data,setData]=useState<TeachingCasesData|undefined>(()=>props.initialData?validateTeachingCases(props.initialData,props.contrast,props.query):undefined),[error,setError]=useState(''),[retry,setRetry]=useState(0);
 const key=JSON.stringify([props.contrast,s.outcome,s.seed,s.page]);
 const wasOpen=useRef(s.open),previousRecord=useRef(''),focusInterrupted=useRef(false);
 useEffect(()=>{
  if(s.open&&!wasOpen.current&&!props.restoreFocus){const panel=document.getElementById('teaching-case-ledger');panel?.scrollIntoView({block:'start'});panel?.querySelector<HTMLElement>('h2')?.focus({preventScroll:true});}
  wasOpen.current=s.open;
 },[s.open,props.restoreFocus]);
 useEffect(()=>{
  focusInterrupted.current=false;
  if(props.restoreFocus||!s.open||s.record===previousRecord.current)return;
  const interrupt=()=>{if(s.record!==previousRecord.current)focusInterrupted.current=true;};
  const events=['pointerdown','keydown','wheel','touchstart'] as const;
  for(const event of events)document.addEventListener(event,interrupt,true);
  return()=>{for(const event of events)document.removeEventListener(event,interrupt,true);};
 },[s.open,s.record,props.restoreFocus]);
 useEffect(()=>{
  if(!s.open){previousRecord.current='';return;}
  previousRecord.current=focusTeachingCaseSelection(s.record,previousRecord.current,document,!focusInterrupted.current,props.restoreFocus);
 },[s.open,s.record,data,props.restoreFocus]);
 useEffect(()=>{
  if(!s.open){setData(undefined);setError('');return;}
  if(props.initialData){setData(validateTeachingCases(props.initialData,props.contrast,props.query));return;}
  const controller=new AbortController();let active=true;setData(undefined);setError('');
  void loadTeachingCasePage(props.contrast,props.query,{signal:controller.signal}).then(value=>{if(active)setData(value);}).catch(e=>{if(active)setError(e instanceof Error?e.message:'Saved cases are unavailable.');});
  return()=>{active=false;controller.abort();};
 },[key,s.open,retry,props.initialData]);
 const current=data&&data.selection.contrast===props.contrast&&data.selection.outcome===s.outcome&&data.selection.seed===s.seed&&data.selection.page===s.page?data:undefined;
 const selected=current?.records.find(row=>row.id===s.record),candidate=props.contrast[0].toUpperCase(),baseline=props.contrast[2].toUpperCase();
 const selectedRef=useBoundVisual<HTMLElement>(selected&&!props.restoreFocus?`teaching-case:${current!.sources[0].sha256}:${props.contrast}:${s.outcome}:${s.seed}:${s.page}:${selected.id}`:'','emphasis');
 const rowRef=useBoundVisual<HTMLTableRowElement>(selected&&!props.restoreFocus?`teaching-row:${current!.sources[0].sha256}:${selected.id}`:'','emphasis');
 if(!s.open)return null;
 const change=(patch:Record<string,string|null>,restore=false)=>props.navigate(teachingCasePath(props.route,props.query,props.contrast,{case_related:null,...patch}),restore?{restore:true}:undefined);
 const comparisonBack=teachingComparisonReturnPath(props.depthReturnPath);
 const related=props.query.get('case_related'),parentPath=relatedTeachingParentPath(props.route,props.query);
 const canFollow=selected?.id==='b-a:17:4'&&selected.reference_class===76&&selected.reference_name==='passion flower';
 return <section className="teaching-case-ledger" id="teaching-case-ledger" data-polish-instrument="focus" data-polish-record={selected?.id} data-restore-key={'teaching-case:'+key} data-research-ready={Boolean(current||error)} data-research-loading={!current&&!error} aria-label="Actual final-test correction and regression records">
  <header><div>{!props.compact&&<p className="eyebrow">Actual final-test records · {candidate}−{baseline}</p>}<h2 tabIndex={-1}>{props.compact?candidate+'−'+baseline+' case records':s.outcome==='correction'?'What did teaching fix?':'What did teaching break?'}</h2></div><button aria-label="Close final-test case records" data-teaching-return={comparisonBack||undefined} onClick={()=>comparisonBack?props.navigate(comparisonBack,{restore:true}):change({case_outcome:null,case_seed:null,case_page:null,case_record:null})}>{comparisonBack?'← Back to comparison':'Close ×'}</button></header>
  <div className="teaching-case-controls"><div role="group" aria-label="Final-test outcome"><button aria-pressed={s.outcome==='correction'} onClick={()=>change({case_outcome:'correction',case_page:'0'})}>Corrections</button><button aria-pressed={s.outcome==='regression'} onClick={()=>change({case_outcome:'regression',case_page:'0'})}>Regressions</button></div><label>Seed <select value={s.seed} onChange={e=>change({case_seed:e.target.value,case_page:'0'})}><option value="all">All three fitted seeds</option>{[17,29,43].map(seed=><option key={seed} value={seed}>{seed}</option>)}</select></label></div>
  <p>These are seed–photograph records, not independent photographs. Counts explain accuracy changes, not macro recall.</p>
  {!current?<div role="status">{error||'Reading the source-bound final-test IDs…'}{error&&<button onClick={()=>setRetry(n=>n+1)}>Retry saved source</button>}</div>:<>
   {(selected||s.record)&&<nav className="study-evidence-trail" data-case-trail data-polish-selected={Boolean(selected)||undefined} aria-label="Selected case evidence path"><span>{candidate}−{baseline} · {s.outcome==='regression'?'Regressions':'Corrections'} · {s.seed==='all'?'all three fitted seeds':'seed '+s.seed}</span><span aria-hidden="true">→</span><strong data-evidence-identity={selected?.id}>{s.record||'Choose an exact record'}</strong><span aria-hidden="true">→</span><span>{selected?'Source-bound case':'Exact matching rows'}</span></nav>}
   <p className="teaching-case-scope"><strong>{current.records.length} shown / {current.total_selected.toLocaleString()} matching</strong> seed–photograph records.</p>
   <div className={'teaching-case-layout '+(selected?'has-selected':'')}>
   {selected?<aside className="teaching-selected-case" id="teaching-pinned-case" ref={selectedRef} data-evidence-identity={selected.id} data-case-selected tabIndex={-1} aria-label="Selected final-test case">{related?<TeachingRelatedCase props={props} parent={selected} backPath={parentPath}/>:<><button onClick={()=>change({case_record:null,case_related:null},true)}>← Back to matching rows</button><p className="pinned-record-badge">{selected.id}</p><p className="eyebrow">Seed {selected.seed} · image {selected.image_id}</p><p className="teaching-reference-label">Dataset reference</p><h3>{selected.reference_name}</h3><div className="teaching-unavailable-photo">Test photograph not attached</div><p>{baseline} {selected.reference_match.baseline?'matched':'did not match'} the reference; {candidate} {selected.reference_match.candidate?'matched':'did not match'} it.</p><p>Wrong predicted class and score vector are not attached.</p><p>This exact ID is retained. No validation photo or invented wrong-class answer is substituted.</p>{canFollow&&<button data-open-related="c-b:17:4" onClick={()=>props.navigate(relatedTeachingPath(props.route,props.query),{depth:true})}>Follow this photograph in C−B →</button>}{props.onInspectControl&&<button className="primary" data-claim-control onClick={props.onInspectControl}>Inspect pairing control →</button>}<details data-restore-key="teaching-selected-record"><summary>Exact saved record</summary><pre>{JSON.stringify(selected,null,2)}</pre></details></>}</aside>:<aside className="teaching-selected-case" data-excluded-record={s.record||undefined}><p>Test photographs and prediction vectors are not attached. Choose an image ID for its saved outcomes.</p>{related&&<p role="status">Related record unavailable. The exact parent is outside this page or filter.</p>}{s.record&&<><p role="status">The exact identity {s.record} is outside this page or filter. No other row was substituted.</p><button onClick={()=>change({case_record:null,case_related:null})}>Clear selection</button></>}</aside>}
<div className="ev-table-scroll" role="region" tabIndex={0} aria-label="Exact final-test matching rows"><table><caption className="ev-sr-only">Ordered by seed, then exact image ID. No score-based illustrative selection.</caption><thead><tr><th>Case</th><th>Seed</th><th>Dataset reference</th><th>{baseline} reference</th><th>{candidate} candidate</th></tr></thead><tbody>{current.records.map(row=><tr key={row.id} ref={selected?.id===row.id?rowRef:undefined} id={'teaching-row-'+row.id} data-evidence-identity={row.id} className={selected?.id===row.id?'is-selected':''}><th><button id={'teaching-open-'+row.id} aria-controls="teaching-pinned-case" aria-pressed={selected?.id===row.id} aria-label={'Inspect image '+row.image_id+', seed '+row.seed} onClick={()=>change({case_record:row.id})}>image {row.image_id} ↗</button></th><td>{row.seed}</td><td>{row.reference_name}<small>Class {row.reference_class} · zero-based</small></td><td>{row.reference_match.baseline?'Matches':'Different'}</td><td>{row.reference_match.candidate?'Matches':'Different'}</td></tr>)}</tbody></table></div>
   </div>
   <div className="teaching-case-pagination"><button disabled={s.page===0} onClick={()=>change({case_page:String(s.page-1),case_related:null})}>← Previous</button><span>Page {s.page+1} / {current.pages}</span><button disabled={s.page+1>=current.pages} onClick={()=>change({case_page:String(s.page+1),case_related:null})}>Next →</button><span className="claim-export-scope">All {current.total_selected.toLocaleString()} matching rows · all {current.pages} pages</span></div>
   <TeachingExport key={JSON.stringify([props.contrast,s.outcome,s.seed,current.total_selected,current.sources])} data={current} query={props.query}/>
   <details><summary>Sources and scope</summary><p>Rows are ordered by seed, then exact image ID. No score-based illustrative selection.</p><p>6,149 official-test photographs × 3 fitted seeds · 18,447 paired records in the full population.</p><ul>{current.limitations.map(limit=><li key={limit}>{limit}</li>)}</ul><pre>{JSON.stringify(current.sources,null,2)}</pre><button onClick={()=>props.navigate('/flowers/cases',{depth:true})}>Separate validation photo illustrations ↗</button></details>
  </>}
 </section>;
}
