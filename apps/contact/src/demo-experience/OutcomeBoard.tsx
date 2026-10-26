import {useEffect,useState} from 'react';
import type {PageProps} from '../types';
import type {ContactDetails,TomatoRecord} from '../evidence/tomato';
import {TOMATO_LABELS,diseaseName,tomatoRecordReceipt} from '../evidence/tomato';
import {FullExports} from '../evidence/components';
import {ResearchAccess} from '../studies/StudyPages';
import {TomatoComparisonReading} from '../evidence/TomatoPages';
import {historicalPhotoFor,loadTomatoReview,type TomatoReviewData} from '../tomato-review';
import {OUTCOME_GROUPS,OUTCOME_ROUTE as route,groupFor,outcomeSubset,completeTomatoAudit,outcomePath,walkOutcomes,type OutcomeGroup} from '../walk/outcomes';
import {useBoundVisual} from '../result-effects/motion';

const names=['Both correct','Compact only correct','Qwen only correct','Both wrong'];
/** Browser-only save; the caller always keeps the same exact text as a selectable fallback. */
export function downloadOutcomeJson(text:string,filename:string):boolean{
 let url:string|undefined;
 try{url=URL.createObjectURL(new Blob([text],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url!),1000);return true;}
 catch{if(url)URL.revokeObjectURL(url);return false;}
}
/** Saved labels only. Photo admission is separately joined by full ID and original hash. */
export function OutcomeBoard(props:PageProps&{details:ContactDetails|null;reviewData?:TomatoReviewData|null}){
 const {query,navigate,onReceipt,onWorkingObject,details,tomatoLiveReturnPath='/tomato/live',reviewData:injected}=props;
 const [announcement,setAnnouncement]=useState(''),[loaded,setLoaded]=useState<TomatoReviewData|null>(null),[photoStatus,setPhotoStatus]=useState<'checking'|'ready'|'failed'>('checking');
 useEffect(()=>{if(injected!==undefined)return;let current=true;
  void loadTomatoReview().then(value=>{if(current){setLoaded(value);setPhotoStatus('ready');}}).catch(()=>{if(current){setLoaded(null);setPhotoStatus('failed');}});
  return()=>{current=false;};
 },[injected]);
 const review=injected===undefined?loaded:injected,status=injected===undefined?photoStatus:'ready';
 const audit=details?.tomato.audit,state=audit?walkOutcomes(audit,query):null;
 const animateSelection=!props.restoreFocus;
 const ledgerRef=useBoundVisual<HTMLDivElement>(animateSelection?JSON.stringify(['audit-ledger',audit?.source.sha256,state?.seed,state?.source,state?.disease,state?.group,state?.sort,state?.view,query.get('record')]):'','emphasis');
 const caseRef=useBoundVisual<HTMLElement>(animateSelection&&state?.inspecting&&state.selectedRecord?JSON.stringify(['audit-case',audit?.source.sha256,state.seed,state.selectedRecord.id]):'','emphasis');
 const rowRef=useBoundVisual<HTMLTableRowElement>(animateSelection&&state?.selectedRecord&&query.has('record')?JSON.stringify(['audit-row',audit?.source.sha256,state.seed,state.selectedRecord.id]):'','emphasis');
 useEffect(()=>{if(state)onWorkingObject?.({id:'study:tomato_case',title:'Tomato paired outcomes',task:'tomato',origin:'saved',population:'138 exposed development photographs',selection:'Qwen A'+state.seed+' · '+state.rows.length+' selected',returnTo:route+(query.size?'?'+query:'')});},[details,query.toString(),onWorkingObject]);
 if(!audit||!state)return <section className="et-board walk-outcomes visual-outcomes"><p className="eyebrow">Saved research</p><h1>Comparison unavailable.</h1><p>Authenticated record rows have not been admitted. No illustrative numbers are substituted.</p><button onClick={()=>navigate('/tomato/live')}>Return to image</button></section>;
 const update=(changes:Record<string,string>)=>navigate(outcomePath(query,changes));
 const localCaller=props.depthReturnPath?.split('?')[0]===route?props.depthReturnPath:undefined;
 const selected=state.selectedRecord,subset=outcomeSubset(audit,state),json=JSON.stringify(subset,null,2),fullJson=JSON.stringify(completeTomatoAudit(audit),null,2),ledger=state.view==='ledger';
 const photoFor=(record:TomatoRecord)=>review?historicalPhotoFor(review,record):undefined;
 const availability=(record:TomatoRecord)=>photoFor(record)?'Original available':status==='checking'?'Checking original availability':'Saved facts only · original not supplied';
 const selectedPhoto=selected?photoFor(selected):undefined;
 const lensIds=new Set(audit.records.filter(r=>(state.source==='all'||r.source===state.source)&&(state.disease==='all'||r.reference===state.disease)).map(r=>r.id));
 const selectedIds=new Set(state.rows.map(r=>r.id));
 function inspect(record:TomatoRecord){
  navigate(outcomePath(query,{view:'ledger',inspect:'open',record:record.id}),state!.inspecting?undefined:{depth:true});
 }
 function returnToComparison(){
  if(localCaller)navigate(localCaller,{restore:true});
  else update({view:'',inspect:'',record:'',records:''});
 }
 function closeCase(){
  if(localCaller)navigate(localCaller,{restore:true});
  else update({view:'ledger',inspect:'',record:''});
 }
 function receipt(record:TomatoRecord){
  const value=tomatoRecordReceipt(details,record.id);
  if(value)onReceipt({...value,summary:'Qwen A'+state!.seed+' / '+names[OUTCOME_GROUPS.indexOf(groupFor(record,state!.seed))]+'. Saved labels, not a visual cause. Original availability is verified separately.',data:{record,selection:{seed:state!.seed,outcome:groupFor(record,state!.seed)},returnTo:route+'?'+query}});
 }
 function downloadSelection(){
  const saved=downloadOutcomeJson(json,'leaflab-tomato-selected-A'+state!.seed+'.json');
  setAnnouncement(saved?'Selected JSON prepared for browser download; the exact text remains available below.':'Selected export could not be prepared. Copy the unchanged exact JSON below.');
 }
 function downloadFullAudit(){
  const saved=downloadOutcomeJson(fullJson,'leaflab-tomato-complete-audit-138.json');
  setAnnouncement(saved?'Complete 138-row audit prepared for browser download; the exact text remains available below.':'Complete audit download could not be prepared. Copy the unchanged complete audit JSON below.');
 }
 const groupName=state.changed?'Gains and losses':state.group==='all'?'All outcomes':names[OUTCOME_GROUPS.indexOf(state.group as OutcomeGroup)];
 const extraColumns=query.get('columns')==='identity';
 return <section className="et-board walk-outcomes visual-outcomes pinned-study-outcomes" data-polish-instrument="focus" data-committed-outcome={state.changed?'changes':state.group} data-view={ledger?'ledger':'overview'} data-lens-population={state.lens.population}>
  <header className="et-board-heading"><div><p className="eyebrow">Tomato · recorded development evidence</p><h1 className="editorial-question" tabIndex={-1}>{ledger?'Compare the cases.':'Where do the models disagree?'}</h1><p>{ledger?groupName+' · '+state.rows.length+' exact selected records':'Compact versus Qwen A'+state.seed} · different pipeline inputs</p></div><button onClick={()=>navigate(tomatoLiveReturnPath)}>Return to image ↗</button></header>
  <div className="visual-comparison-toolbar"><p><strong>Compact versus Qwen A{state.seed}</strong><span>Full panel · 138 photographs · Compact {state.full.compact}/138 · Qwen {state.full.qwen}/138</span></p><label>Source lens<select value={state.source} onChange={e=>update({source:e.target.value})}><option value="all">All sources</option><option>PlantVillage</option><option>PlantSeg</option></select></label></div>
  <nav className="study-evidence-trail" data-outcome-trail aria-label="Historical record evidence path"><span>{groupName} · Qwen A{state.seed}</span><span aria-hidden="true">→</span><strong data-evidence-identity={query.has('record')?selected?.id:undefined}>{query.get('record')||'Choose the matching rows'}</strong><span aria-hidden="true">→</span><span>{state.inspecting?'Exact saved case':'138-record source context'}</span></nav>
  {!ledger?<section className="visual-overview" aria-label="Historical paired comparison">
   <p className="visual-dot-key">1 dot = 1 recorded photograph</p>
   <div className="visual-categorical-groups" aria-label="Paired outcome groups">{OUTCOME_GROUPS.map((group,index)=>{
    const records=audit.records.filter(r=>groupFor(r,state.seed)===group),active=!state.changed&&state.group===group;
    const inLens=records.filter(r=>lensIds.has(r.id)),originals=inLens.filter(r=>photoFor(r)).length;
    return <section key={group} className="visual-outcome-group" data-outcome-group={group} data-group-selected={active}>
     <button className="visual-group-choice" aria-pressed={active} onClick={()=>update({outcome:active?'all':group,records:''})}><strong data-group-count={state.lens.counts[index]}>{state.lens.counts[index]}</strong><span>{index===2?'Qwen A'+state.seed+' only correct':names[index]}</span></button>
     <svg className="walk-record-field visual-record-field" viewBox="0 0 220 138" role="img" aria-label={names[index]+': '+records.length+' saved photographs; use the named group and Inspect cases controls for exact records'}>
      {records.map((record,i)=><g id={'walk-audit-'+record.id} key={record.id} data-audit-mark={record.id} data-group={group} data-in-lens={lensIds.has(record.id)} data-linked={selectedIds.has(record.id)} data-selected={query.has('record')&&selected?.id===record.id} style={{cursor:'default'}}><title>{record.alias+' / '+record.id+' / '+availability(record)}</title><circle className="visual-record-dot" cx={8+(i%17)*12.5} cy={12+Math.floor(i/17)*17} r="4"/></g>)}
     </svg>
     <p className="visual-group-photos">{status==='checking'?'Checking original availability':status==='failed'?'Original availability could not be loaded':originals+' originals supplied · '+(inLens.length-originals)+' saved-facts only'}</p>
     {active&&<p className="visual-group-members">{state.rows.length} exact rows selected</p>}
    </section>;
   })}</div>
   <p className="visual-field-limit">138 exposed development photographs. {state.lens.population} in the source/reference lens; excluded marks are muted. Geometry is categorical packing, not biological distance. Agreement is with publisher references.</p>
   <div className="visual-inspect-action"><p>{state.group==='all'&&!state.changed?'Choose a group, then follow its exact cases.':groupName+' · '+state.rows.length+' records selected'}</p><button className="primary" disabled={!state.rows.length} onClick={()=>navigate(outcomePath(query,{view:'ledger',inspect:'',record:''}),{depth:true})}>Inspect cases →</button></div>
  </section>:<section className={'visual-ledger-layout '+(state.inspecting?'has-case':'')} aria-label="Exact selected cases">
   <div className="visual-ledger-main"><div className="visual-ledger-caption" ref={ledgerRef}><p>{groupName} · {state.rows.length} selected of {state.lens.population} in source/reference lens · full panel 138</p><label>Outcome<select value={state.changed?'changes':state.group} onChange={e=>update({outcome:e.target.value==='changes'?'all':e.target.value,records:e.target.value==='changes'?'changes':'open'})}><option value="all">All outcomes</option>{OUTCOME_GROUPS.map((group,i)=><option key={group} value={group}>{names[i]}</option>)}<option value="changes">Gains and losses</option></select></label></div>
    <div className="visual-ledger-scroll" role="region" tabIndex={0} aria-label="Complete selected outcome list"><table className="visual-case-ledger"><thead><tr><th scope="col">Case</th><th scope="col">Reference</th><th scope="col">Compact</th><th scope="col">Qwen A{state.seed}</th><th scope="col">Paired outcome</th>{extraColumns&&<><th scope="col">Source</th><th scope="col">Full image ID</th></>}</tr></thead><tbody>{state.rows.map(record=>{
     const photo=photoFor(record),group=groupFor(record,state.seed);
     return <tr key={record.id} ref={selected?.id===record.id?rowRef:undefined} id={'outcome-row-'+encodeURIComponent(record.id)} data-ledger-record={record.id} data-evidence-identity={record.id} data-group={group} aria-selected={query.has('record')&&record.id===selected?.id} data-photo-availability={photo?'available':status==='checking'?'checking':'unavailable'}><th scope="row"><button id={'outcome-open-'+encodeURIComponent(record.id)} onClick={()=>inspect(record)} aria-label={'Inspect '+record.alias+' · '+availability(record)}>{record.alias}{photo?' / '+photo.case_id:''}<small>{availability(record)}</small></button></th><td>{diseaseName(record.reference)}</td><td>{diseaseName(record.predictions.compact)}</td><td>{diseaseName(record.predictions[('qwen'+state.seed) as 'qwen43'])}</td><td>{names[OUTCOME_GROUPS.indexOf(group)]}</td>{extraColumns&&<><td>{record.source}</td><td className="visual-full-id">{record.id}</td></>}</tr>;
    })}</tbody></table></div>
    {!state.rows.length&&<div className="et-empty"><h2>No records in this group.</h2><p>No retained rows match this lens. No record from another population is substituted.</p></div>}
    <p className="visual-ledger-note">The rows match the highlighted chart group. Open a case to inspect its original availability and saved labels. Source and full image identity stay with the case.</p>
    <details className="visual-columns"><summary>Columns and exact identities</summary><label><input type="checkbox" checked={extraColumns} onChange={e=>update({columns:e.target.checked?'identity':''})}/> Show source and full image ID columns</label><label>Stable row order<select value={state.sort} onChange={e=>update({sort:e.target.value})}><option value="id">Image ID</option><option value="reference">Reference disease</option><option value="source">Source</option></select></label></details>
   </div>
   {state.inspecting&&<aside className="walk-selected-record visual-case-sheet" ref={caseRef} data-evidence-identity={selected?.id} data-excluded-record={!selected?query.get('record')||undefined:undefined} aria-label="Selected saved record"><div className="visual-sheet-heading"><h2>Selected case</h2><button aria-label="Close selected case" onClick={closeCase}>×</button></div>{selected?<><p className="pinned-record-badge">{selected.id}</p><h3>{selected.alias}{selectedPhoto?' / '+selectedPhoto.case_id:''}</h3>{selectedPhoto?<figure><img src={selectedPhoto.image_url} alt={'Uncropped saved original '+selected.alias+' · '+selected.id}/><figcaption>Historical original · unchanged, not a new observation.</figcaption></figure>:<div className="walk-no-audit-photo"><p>{status==='checking'?'Checking original availability.':'Original photograph not included.'}</p><small>Saved facts remain inspectable. No generated leaf, crop or neighboring record is substituted.</small></div>}
    <dl><dt>Reference</dt><dd>{diseaseName(selected.reference)}</dd><dt>Compact</dt><dd>{diseaseName(selected.predictions.compact)}</dd><dt>Qwen A{state.seed}</dt><dd>{diseaseName(selected.predictions[('qwen'+state.seed) as 'qwen43'])}</dd><dt>Source</dt><dd>{selected.source}</dd></dl><p>Saved labels, not a visual cause. No second view supplied. Raw scores are not diagnostic certainty.</p>{selectedPhoto&&<a className="visual-original-link" href={selectedPhoto.image_url} target="_blank" rel="noopener noreferrer">Open original ↗</a>}
    <details><summary>Full identity, hashes and source</summary><p className="walk-record-id">{selected.id}</p><pre>{JSON.stringify(selected,null,2)}</pre><button aria-label={'Open selected source record '+selected.alias} onClick={()=>receipt(selected)}>Open source record →</button></details>
   </>:<><p className="pinned-record-badge">{query.get('record')}</p><h3>Selected identity is unavailable in this lens.</h3><p>An unknown or filtered-out ID is never replaced with another record. Adjust the lens or return to the unchanged comparison.</p><button onClick={()=>update({record:'',inspect:''})}>Clear selection</button></>}</aside>}
   {query.has('record')&&!selected&&!state.inspecting&&<p role="status">Selected identity is unavailable in this lens. No substitute row is selected.</p>}
   <button className="visual-return-comparison" onClick={state.inspecting?closeCase:returnToComparison}>{state.inspecting?'← Return to cases':'← Return to comparison'}</button>
  </section>}
  <p className="visual-selected-support">Selected support: <strong>{state.rows.length}</strong> / {state.lens.population} in source/reference lens · full panel 138 <button onClick={()=>navigate(route+'?seed='+state.seed)}>Reset all</button></p>
  <details className="visual-advanced"><summary>Filters and comparison context</summary><div className="visual-advanced-controls"><label>Reference disease<select value={state.disease} onChange={e=>update({disease:e.target.value})}><option value="all">All diseases</option>{TOMATO_LABELS.map(d=><option key={d} value={d}>{diseaseName(d)}</option>)}</select></label><label>Qwen seed<select value={state.seed} onChange={e=>update({seed:e.target.value})}>{[17,29,43].map(seed=><option key={seed} value={seed}>A{seed}</option>)}</select></label><label>Select exact record<select value={query.get('record')||''} onChange={e=>{const r=state.rows.find(r=>r.id===e.target.value);if(r)inspect(r);}}><option value="" disabled>Choose a selected record</option>{state.rows.map(r=><option key={r.id} value={r.id}>{r.alias+' · '+r.id}</option>)}</select></label></div>
   <p>{state.seed===43?'A43: strongest observed continuation seed.':'Retained continuation seed '+state.seed+'.'} Not a prospective model promotion. Stored outcomes remain the original A43 flags; displayed groups are recomputed from the selected seed's saved labels.</p>
   <TomatoComparisonReading images={state.full.population} compact={state.full.compact} qwen={state.full.qwen} gains={state.full.counts[1]} losses={state.full.counts[2]} seed={state.seed}/>
   <button onClick={()=>update({view:'',outcome:'qwen-only',source:'all',disease:'all',records:'',record:'',inspect:''})}>Show where it lost ↗</button><button onClick={()=>update({view:'ledger',outcome:'all',records:'changes',inspect:'',record:''})}>Compare gains and losses</button>
   <p>Photo availability is a separate exact-ID/hash check, not evidence of correctness. {status==='failed'?'Original availability could not be loaded; no photograph is substituted.':'The supplied package has no originals for the 14 A43 Compact-only records.'}</p>
  </details>
  <section className="visual-evidence-depth" aria-label="Exact rows and evidence exports"><details className="walk-subset-export"><summary>Export selected rows · exact JSON</summary><p>{subset.selected_count} selected / 138 full panel · Qwen A{state.seed}. Selection is not the complete study.</p><button onClick={downloadSelection}>Download selected JSON</button><textarea aria-label="Exact selected subset JSON; selectable fallback" readOnly value={json}/></details><details className="walk-subset-export"><summary>Complete 138-row evidence · exact audit JSON</summary><p>All 138 untouched source records, full identities, hashes and all four saved model labels. Stored paired outcomes refer to A43. Current display filters and seed do not change this audit export. No image bytes are included.</p><button onClick={downloadFullAudit}>Download complete 138-row audit JSON</button><textarea aria-label="Exact complete 138-row audit JSON; selectable fallback" readOnly value={fullJson}/></details><details><summary>Complete study summary and source</summary><FullExports study="tomato_case" label="Complete study summary"/><p>This retained endpoint exports aggregate runs, populations and paired totals—not the 138 record rows. Use the separate complete audit JSON above for those rows.</p><p className="walk-audit-limit">{state.full.counts[1]} corrections − {state.full.counts[2]} regressions = {state.full.compact-state.full.qwen} more correct in the full A{state.seed} comparison. Different preparation: Compact ten views / prepared JPEG; Qwen two selected crops / original. Not architecture-only causality or field validation.</p></details></section>
  <p className="sr-only" role="status">{announcement||state.rows.length+' records selected.'}</p>
  <div className="et-transition walk-tomato-transition"><p>Next question<br/><strong>What would make a specialist better?</strong></p><button data-walk-next="/flowers" onClick={()=>navigate('/flowers')}>Explore Flowers teaching →</button><span>Tomato compares existing pipelines. Flowers instead changes the supervision while holding the student comparison controlled. DINOv2 is a vision-only training teacher. Different task, not field validation of Tomato.</span></div>
  <ResearchAccess props={props} study="tomato"/>
 </section>;
}
