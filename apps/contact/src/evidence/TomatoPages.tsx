import {useEffect,useRef} from 'react';
import {QuestionTransition} from '../studies/Transitions';
import {ResearchAccess} from '../studies/StudyPages';
import type {PageProps} from '../types';
import {tomatoModel,type StudiesEnvelope} from './data';
import {FullExports,Notice,PageHead,ReceiptButton,Select,SourceBlock} from './components';
import {formatEffect,savedWorkingObject} from './presentation';
import {TOMATO_LABELS,diseaseName,outcomeName,tomatoRecordReceipt,tomatoRecords,tomatoSelectors,type ContactDetails,type TomatoRecord} from './tomato';

type Props=PageProps&{envelope:StudiesEnvelope;details:ContactDetails|null};
const scope='138 exposed development photographs · different pipeline inputs';
const go=(props:PageProps,patch:Record<string,string>,route=props.route)=>{const q=new URLSearchParams(props.query);Object.entries(patch).forEach(([k,v])=>v?q.set(k,v):q.delete(k));props.navigate(route+(q.size?'?'+q.toString():''));};
const percent=(n:number)=>(n*100).toFixed(2)+'%';

/** Explain paired saved outcomes; this is not another model or an accuracy forecast. */
export function TomatoComparisonReading({images,compact,qwen,gains,losses,seed}:{images:number;compact:number;qwen:number;gains:number;losses:number;seed:number}){
 const net=gains-losses;
 return <section className="walk-study-reading" aria-label="How to read the Tomato comparison">
  <p><strong>Question.</strong> Which retained pipeline got more of the same photographs right?</p>
  <p><strong>What was compared?</strong> Compact {compact}/{images} against Qwen A{seed} {qwen}/{images}: same photograph identities, different input pipelines.</p>
  <p><strong>Outcome.</strong> {gains} Compact-only gains offset by {losses} Qwen-only losses: {Math.abs(net)} {net>=0?'more':'fewer'} correct with Compact. Both-correct and both-wrong cases still count.</p>
  <p><strong>What follows?</strong> Keep the gains and inspect the harms. This is exposed development evidence, not independent field accuracy or proof that one model family always wins.</p>
 </section>;
}

function StudyReceipt({props}:{props:Props}){
 const m=tomatoModel(props.envelope);
 return <ReceiptButton props={props} id="study:tomato_case" title="Tomato retained study" task="tomato_three_disease" population={scope} summary="Complete pipelines; repeatedly exposed development, not independent field validation or architecture-only causality." data={m.study} source={props.envelope.source} study="tomato_case"/>;
}
function RecordDetail({record,props}:{record:TomatoRecord;props:Props}){
 const receipt=tomatoRecordReceipt(props.details,record.id)!;
 return <section className="ev-tomato-record-detail" aria-label={'Saved record '+record.alias}>
  <h3>{record.alias} · {diseaseName(record.reference)}</h3><p>Reference: {diseaseName(record.reference)} · {record.source}</p>
  <dl>{(['qwen17','qwen29','qwen43','compact'] as const).map(key=><div key={key}><dt>{key==='compact'?'Compact':'Qwen '+key.slice(4)} prediction</dt><dd>{diseaseName(record.predictions[key])} · {record.predictions[key]===record.reference?'Correct':'Wrong'}</dd></div>)}</dl>
  <p>DINO: unavailable — no matching predictions. Photographs are not included in this record view.</p>
  <button type="button" className="ev-record-receipt" onClick={()=>props.onReceipt(receipt)}>Pull record receipt ↗</button>
  <details><summary>Exact identity and historical metadata</summary><dl><dt>Original record ID</dt><dd>{record.id}</dd><dt>Original SHA-256</dt><dd>{record.original_sha256}</dd><dt>Prepared SHA-256</dt><dd>{record.prepared_sha256}</dd><dt>Historical Qwen role</dt><dd>{record.qwen_role}; not an untouched test claim</dd><dt>Input condition</dt><dd>{record.compact_status}</dd><dt>Shared errors across all three Qwen seeds</dt><dd>{String(record.shared_error)}</dd><dt>Recorded overlap flags</dt><dd>{JSON.stringify(record.overlap)}</dd></dl><SourceBlock source={props.details!.tomato.audit!.source}/></details>
 </section>;
}
function RecordDrawer({props,close}:{props:Props;close:()=>void}){
 const s=tomatoSelectors(props.query),a=props.details?.tomato.audit,heading=useRef<HTMLHeadingElement>(null);
 useEffect(()=>{heading.current?.focus();},[]);
 if(!a)return <aside className="ev-tomato-record-drawer"><button type="button" onClick={close}>Close record index</button><Notice>Per-photo records are unavailable. The whole-panel comparison remains unchanged.</Notice></aside>;
 const base=a.records.filter(r=>s.outcome==='all'||r.outcome===s.outcome),rows=tomatoRecords(a,s),record=a.records.find(r=>r.id===s.record);
 return <aside className="ev-tomato-record-drawer" aria-label="Tomato saved record index" onKeyDown={e=>{if(e.key==='Escape'){e.stopPropagation();close();}}}>
  <header><div><p className="ev-kicker">Text records / Qwen43 pairing</p><h2 ref={heading} tabIndex={-1}>{base.length} {s.outcome==='all'?'saved':outcomeName(s.outcome)} records</h2></div><button type="button" onClick={close}>Close <span aria-hidden="true">×</span></button></header>
  <div className="ev-record-controls"><Select label="Reference disease" value={s.disease} items={[["all","All diseases"],...TOMATO_LABELS.map(id=>[id,diseaseName(id)] as [string,string])]} onChange={v=>go(props,{disease:v})}/><Select label="Source" value={s.source} items={[["all","All sources"],["PlantVillage","PlantVillage"],["PlantSeg","PlantSeg"]]} onChange={v=>go(props,{source:v})}/><label>Search records<input type="search" value={s.q} onChange={e=>go(props,{q:e.target.value})}/></label><Select label="Sort records" value={s.sort} items={[["id","Record ID"],["reference","Reference"],["source","Source"]]} onChange={v=>go(props,{sort:v})}/></div>
  <p className="ev-record-count" aria-live="polite">{rows.length} of {base.length} records shown · whole panel remains 138</p>
  <div className="ev-record-list" tabIndex={0} aria-label="Filtered text records"><table><caption>Saved labels, not photographs</caption><thead><tr><th>Record</th><th>Reference</th><th>Qwen43</th><th>Compact</th><th>Source</th></tr></thead><tbody>{rows.map(r=><tr key={r.id} data-tomato-record={r.id} aria-selected={r.id===s.record}><th><button type="button" aria-pressed={r.id===s.record} onClick={()=>go(props,{record:r.id})}>{r.alias}<span className="ev-sr-only"> {r.id}</span></button></th><td>{diseaseName(r.reference)}</td><td>{diseaseName(r.predictions.qwen43)}</td><td>{diseaseName(r.predictions.compact)}</td><td>{r.source}</td></tr>)}</tbody></table></div>
  {!rows.length&&<Notice>No matching records. <button type="button" onClick={()=>go(props,{disease:'',source:'',q:'',prediction:''})}>Clear record filters</button></Notice>}
  {s.record&&!record&&<Notice>Record not found in this admitted audit. No substitute record is displayed.</Notice>}
  {record&&<>{!rows.some(r=>r.id===record.id)&&<p>Selected record is outside the current filter.</p>}<RecordDetail record={record} props={props}/></>}
  {!record&&<p>Photographs are not included in this record view. Select a row for exact saved labels and provenance.</p>}
 </aside>;
}

export function TomatoComparePage(props:Props){
 const m=tomatoModel(props.envelope),s=tomatoSelectors(props.query),a=props.details?.tomato.audit;
 const trigger=useRef<HTMLButtonElement>(null),wasOpen=useRef(s.records);
 useEffect(()=>{if(wasOpen.current&&!s.records)trigger.current?.focus();wasOpen.current=s.records;},[s.records]);
 const close=()=>go(props,{records:'',record:''});
 const counts={'both-correct':m.outcomes[0].count,'compact-only':m.outcomes[1].count,'qwen-only':m.outcomes[2].count,'both-wrong':m.outcomes[3].count};
 const chosen=a?.records.filter(r=>s.outcome==='all'||r.outcome===s.outcome),n=s.outcome==='all'?138:counts[s.outcome];
 const current=props.route+'?'+props.query.toString();
 useEffect(()=>{props.onWorkingObject?.(savedWorkingObject(props,{id:'study:tomato_case',title:'138-photo comparison · Compact / Qwen43',task:'tomato_three_disease',population:scope,selection:outcomeName(s.outcome)+' · '+n+' of 138',source:props.envelope.source}));},[props.onWorkingObject,current,n,s.outcome,props.envelope.source]);
 const cell=(id:keyof typeof counts,reading:string)=><td><button type="button" data-outcome-count={counts[id]} className={'ev-outcome-cell ev-outcome-'+id+(s.outcome===id?' is-selected':'')} aria-pressed={s.outcome===id} aria-label={outcomeName(id)+', '+counts[id]+' of 138 photographs'} onClick={()=>go(props,{outcome:id,record:''})}><strong>{counts[id]}</strong><span>{outcomeName(id)}</span><small>{reading}</small>{id==='qwen-only'&&<em>Losses</em>}</button></td>;
 return <section className="ev-page ev-joint-tomato ev-tomato-compare" onKeyDown={e=>{if(e.key==='Escape'&&s.records)close();}}>
  <PageHead kicker="Tomato / Saved comparison" title="Where did the answers change?">{scope}</PageHead>{s.notice&&<Notice>{s.notice}</Notice>}
  <TomatoComparisonReading images={m.population} compact={m.models.find(r=>r.seed===null)!.correct} qwen={m.models.find(r=>r.seed===43)!.correct} gains={m.outcomes[1].count} losses={m.outcomes[2].count} seed={43}/>
  <div className="ev-tomato-comparison-spread"><section className="ev-tomato-board"><div className="ev-tomato-board-title"><h2>Compact / Qwen continuation 43</h2><button type="button" className="ev-link" onClick={()=>props.navigate('/tomato/chapters/application-comparison?lens=runs')}>All retained runs ↗</button></div>
   <table className="ev-outcome-matrix" aria-label="Qwen43 correctness by Compact correctness · equal-sized outcome zones"><thead><tr><th><span className="ev-sr-only">Qwen43 outcome</span></th><th scope="col">Compact correct</th><th scope="col">Compact wrong</th></tr></thead><tbody><tr><th scope="row">Qwen43<br/>correct</th>{cell('both-correct','Correct in both pipelines')}{cell('qwen-only','Qwen43 correct / Compact wrong')}</tr><tr><th scope="row">Qwen43<br/>wrong</th>{cell('compact-only','Compact correct / Qwen43 wrong')}{cell('both-wrong','Wrong in both pipelines')}</tr></tbody></table>
   <p className="ev-tomato-net">14 corrections <span>− 2 regressions</span><strong>= 12 additional correct</strong><span>{formatEffect(m.net/ 138*100)} pp accuracy</span></p>
  </section><aside className="ev-tomato-finding"><p className="ev-kicker">Selected outcome</p><h2>{s.outcome==='all'?'14 gained. 2 lost.':n+' '+(s.outcome==='compact-only'?'corrections':s.outcome==='qwen-only'?'losses':outcomeName(s.outcome).toLowerCase())}</h2><p>{s.outcome==='all'?'+12 additional correct':n+' of 138 saved records'}</p>
   {chosen&&<><dl className="ev-tomato-subset">{TOMATO_LABELS.map(id=><div key={id}><dt>{diseaseName(id)}</dt><dd>{chosen.filter(r=>r.reference===id).length}</dd></div>)}</dl><p className="ev-tomato-origin-counts">PlantVillage {chosen.filter(r=>r.source==='PlantVillage').length} · PlantSeg {chosen.filter(r=>r.source==='PlantSeg').length}</p></>}
   <button ref={trigger} type="button" className="ev-tomato-action" onClick={()=>go(props,{records:'open'})}>Open record index ↗</button><p>Text records · photographs not supplied</p><p>Complete pipelines; same panel, different inputs.</p><StudyReceipt props={props}/>{s.outcome!=='all'&&<button type="button" className="ev-link" onClick={()=>go(props,{outcome:'all',record:''})}>All outcomes</button>}
  </aside></div>
  <div className="ev-tomato-compare-footer"><table><caption>Two retained pipelines · same 138 membership</caption><thead><tr><th>Pipeline</th><th>Correct / 138</th><th>Accuracy</th><th>Macro recall</th></tr></thead><tbody>{[m.models.find(r=>r.seed===null)!,m.models.find(r=>r.seed===43)!].map(r=><tr key={r.id}><th>{r.label}</th><td>{r.correct} / 138</td><td>{r.accuracy.toFixed(2)}%</td><td>{r.macro_recall.toFixed(2)}%</td></tr>)}</tbody></table><details><summary>Chart scope and full study export</summary><p>119 + 14 + 2 + 3 = 138. Equal-sized zones are categories, not proportional areas. Qwen43 is the strongest observed continuation seed on this exposed panel,not a prospective model promotion. Compact: prepared JPEGs / ten views. Qwen: originals / two selected crops. No architecture-causality or visual-root-cause inference.</p><FullExports study="tomato_case" label="Full Tomato study"/></details></div>
  <QuestionTransition kind="tomato-flowers" navigate={props.navigate}/>
  {s.records&&<RecordDrawer props={props} close={close}/>}
  <ResearchAccess props={props} study="tomato"/>
 </section>;
}

function RecallRulers({rows,kind,select}:{rows:Array<{id:string;images:number;compact_correct:number|null;qwen43_correct:number|null}>;kind:'disease'|'source';select:(id:string)=>void}){
 return <section className="ev-tomato-rulers"><h2>{kind==='disease'?'Within-disease recall':'Within-source accuracy'}</h2><p>0–100% common scale · ○ Qwen43 · □ Compact · no supplied uncertainty interval</p>{rows.map(r=><button type="button" key={r.id} onClick={()=>select(r.id)} className="ev-tomato-ruler"><span><strong>{diseaseName(r.id)}</strong><small>Support {r.images}</small></span><svg viewBox="0 0 320 42" role="img" aria-label={'Qwen43 '+r.qwen43_correct+' of '+r.images+'; Compact '+r.compact_correct+' of '+r.images}><line x1="10" x2="310" y1="21" y2="21"/>{r.qwen43_correct!==null&&<circle cx={10+300*r.qwen43_correct/r.images} cy="21" r="5"/>}{r.compact_correct!==null&&<rect x={5+300*r.compact_correct/r.images} y="16" width="10" height="10"/>}</svg><span>Qwen43 {r.qwen43_correct} / {r.images}<br/>Compact {r.compact_correct} / {r.images}</span></button>)}</section>;
}
export function TomatoPage(props:Props){
 const m=tomatoModel(props.envelope),s=tomatoSelectors(props.query),detail=props.details?.tomato,a=detail?.audit;
 const runs=[17,29,43,null].map(seed=>m.models.find(r=>r.seed===seed)!);
 const selected=runs.find(r=>r.id===props.query.get('run'));
 const current=props.route+'?'+props.query.toString();
 useEffect(()=>{props.onWorkingObject?.(savedWorkingObject(props,{id:'study:tomato_case',title:'Tomato / '+s.lens,task:'tomato_three_disease',population:scope,selection:s.lens+' · saved evidence',source:props.envelope.source}));},[props.onWorkingObject,current,s.lens,props.envelope.source]);
 const compare=(patch:Record<string,string>={})=>{const q=new URLSearchParams({outcome:'all',records:'open',...patch});props.navigate('/tomato/chapters/application-comparison/outcomes?'+q.toString());};
 return <section className="ev-page ev-joint-tomato ev-tomato-evidence"><PageHead kicker="Tomato / Saved evidence" title="What does the panel establish?">{scope}</PageHead>
  <TomatoComparisonReading images={m.population} compact={m.models.find(r=>r.seed===null)!.correct} qwen={m.models.find(r=>r.seed===43)!.correct} gains={m.outcomes[1].count} losses={m.outcomes[2].count} seed={43}/>
  <div className="ev-tomato-lenses" role="group" aria-label="Tomato evidence lens">{(['runs','disease','source','errors'] as const).map(lens=><button type="button" id={'tomato-tab-'+lens} aria-controls="tomato-lens-panel" aria-pressed={s.lens===lens} key={lens} onClick={()=>go(props,{lens,view:'',run:''})}>{lens==='runs'?'Overview':lens[0].toUpperCase()+lens.slice(1)}</button>)}</div>{s.notice&&<Notice>{s.notice}</Notice>}
  <div className="ev-tomato-evidence-spread" id="tomato-lens-panel" role="region" aria-labelledby={'tomato-tab-'+s.lens}><section className="ev-tomato-evidence-main">
   {s.lens==='runs'&&<><div className="ev-tomato-score-pair"><p><strong>133 / 138</strong><span>Retained Compact</span></p><p><strong>121 / 138</strong><span>Qwen43</span></p></div><div className="ev-table-scroll"><table className="ev-tomato-runs"><caption>Four retained runs · all three Qwen continuation seeds</caption><thead><tr><th>Retained run</th><th>Correct</th><th>Accuracy</th><th>Macro recall</th></tr></thead><tbody>{runs.map(r=><tr key={r.id} aria-selected={r.id===selected?.id} className={r.seed===null?'ev-compact-row':''}><th><button type="button" onClick={()=>go(props,{run:r.id})}>{r.label}</button></th><td>{r.correct}/ 138</td><td>{r.accuracy.toFixed(2)}%</td><td>{r.macro_recall.toFixed(2)}%</td></tr>)}</tbody></table></div><p className="ev-unavailable">Adapted DINO — No matching predictions · 0 available / 138 missing</p><p>All three Qwen continuation seeds retained; 43 is strongest observed here. Compact audit seed not supplied.</p>{selected&&<details open><summary>{selected.label} — exact saved metric/source, not a live selection</summary><pre>{JSON.stringify(selected,null,2)}</pre></details>}</>}
   {s.lens==='disease'&&(detail?<><RecallRulers rows={detail.classes} kind="disease" select={id=>compare({disease:id})}/><details><summary>All-seed disease counts</summary><div className="ev-table-scroll"><table><thead><tr><th>Reference</th><th>Support</th><th>Qwen17</th><th>Qwen29</th><th>Qwen43</th><th>Compact</th></tr></thead><tbody>{detail.classes.map(r=><tr key={r.id}><th>{diseaseName(r.id)}</th><td>{r.images}</td><td>{r.qwen17_correct??'Not recorded'}</td><td>{r.qwen29_correct??'Not recorded'}</td><td>{r.qwen43_correct}</td><td>{r.compact_correct}</td></tr>)}</tbody></table></div></details></>:<Notice>Pinned disease detail unavailable. Original study remains accessible.</Notice>)}
   {s.lens==='source'&&(detail?.sources.length?<RecallRulers rows={detail.sources} kind="source" select={id=>compare({source:id})}/>:<><h2>PlantVillage 119 · PlantSeg 19</h2><Notice>Source performance not supplied by this app. Missing is not zero.</Notice></>)}
   {s.lens==='errors'&&<><h2>Where did the errors land?</h2><p>Rows: reference · Columns: Compact prediction</p>{a?<div className="ev-table-scroll"><table className="ev-tomato-confusion"><caption>Saved Compact confusion counts · zeros are real counts</caption><thead><tr><th>Reference / prediction</th>{TOMATO_LABELS.map(id=><th key={id} scope="col">{diseaseName(id)}</th>)}</tr></thead><tbody>{TOMATO_LABELS.map(ref=><tr key={ref}><th scope="row">{diseaseName(ref)}</th>{TOMATO_LABELS.map(pred=>{const n=a.records.filter(r=>r.reference===ref&&r.predictions.compact===pred).length;return <td key={pred}><button type="button" data-confusion-cell={ref+':'+pred} aria-label={diseaseName(ref)+' reference, '+diseaseName(pred)+' prediction: '+n+' records'} onClick={()=>compare({disease:ref,prediction:pred})}>{n}</button></td>;})}</tr>)}</tbody></table></div>:<Notice>Exact error records are unavailable. No confusion cells are substituted.</Notice>}<p>Saved confusion is not a lesion, texture or crop explanation.</p></>}
  </section><aside className="ev-tomato-support"><h2>Read the support.</h2>{detail?.classes.map(r=><button type="button" key={r.id} onClick={()=>compare({disease:r.id})}><span>{diseaseName(r.id)} <small>n = {r.images}</small></span><span>Qwen43 {r.qwen43_correct}/{r.images}<br/>Compact {r.compact_correct}/{r.images}</span></button>)}<p className="ev-tomato-source-support">PlantVillage 119 · PlantSeg 19</p><p>Uneven disease and source support.</p>{!detail&&<Notice>Disease performance unavailable.</Notice>}</aside></div>
  <div className="ev-tomato-error-seam"><div><h2>Five Compact errors.</h2><p>{a?'All predicted Early blight: 2 Late blight references, 3 Leaf mold references.':'Exact saved error labels unavailable; no visual cause is inferred.'}</p></div><button type="button" className="ev-tomato-action" onClick={()=>props.navigate('/tomato/chapters/application-comparison/outcomes?outcome=all')}>Inspect gains and errors ↗</button></div>
  <footer className="ev-tomato-evidence-foot"><p>Same membership, different preparation; repeatedly exposed development panel.</p><StudyReceipt props={props}/><details><summary>Full source and export</summary><p>Compact prepared JPEGs / ten views; Qwen originals / two selected crops. Complete-pipeline comparison, not architecture-only causality. Macro recall is the mean of three disease recalls, not macro-F1.</p><SourceBlock source={props.envelope.source}/>{detail?.sources.length===0&&<p>{detail.source_count_note}</p>}<FullExports study="tomato_case" label="Full Tomato study"/></details></footer><QuestionTransition kind="tomato-live" navigate={props.navigate}/><QuestionTransition kind="tomato-flowers" navigate={props.navigate}/>
  <ResearchAccess props={props} study="tomato"/>
 </section>;
}
