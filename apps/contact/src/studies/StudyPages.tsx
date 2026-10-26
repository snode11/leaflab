import {useEffect} from 'react';
import type {PageProps} from '../types';
import type {CatalogEnvelope, CatalogStudy, StudiesEnvelope} from '../evidence/data';
import {tomatoModel} from '../evidence/data';
import {FullExports, Notice, PageHead, ReceiptButton, SourceBlock} from '../evidence/components';
import {atlasTitle, savedWorkingObject} from '../evidence/presentation';
import {STUDY_CHAPTERS, chapterForRecord, chapterRecords, manifestIssues, recordPath, type Chapter, type StudyId} from './manifest';
import {QuestionTransition, StudyLink} from './Transitions';
import {Botanical} from '../walk/Botanical';
import {ContextTrialEntry} from '../ContextTrial';
import {FIXED_CLASSES,classDirection,selectedClass} from '../walk/fixed-classes';
import {RecordMeaning} from './RecordMeaning';
import type {Population,Contrast} from '../evidence/data';
export type StudyContentProps=PageProps&{catalog:CatalogEnvelope|null;envelope:StudiesEnvelope|null};
const status=(s:string)=>s.startsWith('completed_')?'Completed · '+s.slice(10):s.replaceAll('_',' ');
const chapters=(study:StudyId)=>STUDY_CHAPTERS.filter(c=>c.study===study);

/** Local depth access never changes the live session or the source population. */
export function ResearchAccess({props,study,context='fixed'}:{props:Pick<PageProps,'navigate'>;study:'tomato'|'flowers'|'research';context?:'fixed'|'adaptive'}){
 const links=study==='flowers'?[
  ['/flowers','Study overview'],['/flowers/phases/fixed','Fixed teaching'],['/flowers/phases/adaptive','Adaptive decision'],['/flowers/supplement','Bridge supplement'],['/flowers/method?context='+context,'Method blueprint'],['/flowers/live','Inspect a model'],['/flowers/cases','Saved cases'],['/flowers/archive','Flowers archive'],['/research','All research'],
 ]:study==='tomato'?[
  ['/tomato','Study overview'],['/tomato/context-trial','Context Trial'],['/tomato/chapters/application-comparison?lens=runs','All retained runs'],['/tomato/method','Method blueprint'],['/tomato/live','Return to image'],['/tomato/archive','Tomato archive'],['/flowers','Why Flowers?'],['/research','All research'],
 ]:[['/tomato','Tomato study'],['/flowers','Flowers study'],['/research?task=historical','Historical studies'],['/research','Complete research index']];
 return <nav className="studio-research-access" data-studio-depth={study} aria-label={(study==='research'?'Global':study==='flowers'?'Flowers':'Tomato')+' research and tools'}><p><span className="eyebrow">Continue exploring</span><span>Same studio. Separate evidence populations.</span></p><div>{links.map(([path,label])=><StudyLink key={path} to={path} navigate={props.navigate}>{label} <span aria-hidden="true">↗</span></StudyLink>)}</div></nav>;
}

/** Exact printed class rows are an appendix view, not a new inferential analysis. */
export function FixedClassPanel({props,population,contrast}:{props:PageProps;population:Population;contrast:Contrast}){
 const rows=FIXED_CLASSES.populations[population],id=selectedClass(props.query),row=rows[id],pair=row.contrasts[contrast];
 const directions=['improved','worsened','tied'].map(direction=>rows.filter(r=>classDirection(r,contrast)===direction).length);
 const choose=(classId:number)=>{const q=new URLSearchParams(props.query);q.set('class_id',String(classId));props.navigate(props.route+'?'+q);};
 function key(event:React.KeyboardEvent<HTMLDivElement>){let next=id;if(event.key==='ArrowRight'||event.key==='ArrowDown')next=(id+1)%102;else if(event.key==='ArrowLeft'||event.key==='ArrowUp')next=(id+101)%102;else if(event.key==='Home')next=0;else if(event.key==='End')next=101;else return;event.preventDefault();choose(next);requestAnimationFrame(()=>document.getElementById('walk-class-'+next)?.focus());}
 return <details className="walk-fixed-classes" open={props.query.has('class_id')?true:undefined}><summary>Within the102 classes · Printed retained appendix</summary>
  <header><div><h2>Each class keeps its own support.</h2><p>{population.replaceAll('_',' ')} · {contrast} · seeds17 /29 /43</p></div><p>{directions[0]} improved · {directions[1]} worsened · {directions[2]} tied<br/>Descriptive class directions, not102 significance tests.</p></header>
  <div className="walk-class-inspection"><div><p>Arrow keys move through all102 source-owned class IDs.</p><div className="walk-class-field" role="listbox" aria-label="Printed class direction field" onKeyDown={key}>{rows.map(r=><button type="button" id={'walk-class-'+r.id} role="option" tabIndex={r.id===id?0:-1} key={r.id} data-fixed-class={r.id} data-direction={classDirection(r,contrast)} aria-selected={r.id===id} aria-label={'Class '+r.id+' · '+FIXED_CLASSES.names[r.id]+' · '+classDirection(r,contrast)} onClick={()=>choose(r.id)}>{r.id}</button>)}</div><label>Selected class<select value={id} onChange={e=>choose(Number(e.target.value))}>{FIXED_CLASSES.names.map((name,i)=><option value={i} key={i}>{i+' · '+name}</option>)}</select></label></div>
  <section className="walk-class-record"><p className="eyebrow">Class {id} / {FIXED_CLASSES.names[id]}</p><h3>Support {row.support} photographs</h3><p>Source precision: four decimal places. Seed order17 /29 /43. No per-class uncertainty interval is supplied.</p><div className="ev-table-scroll" tabIndex={0} role="region" aria-label="Selected class exact seed table"><table><caption>{contrast} · {population} · original printed values</caption><thead><tr><th>Seed</th><th>Left correct / support</th><th>Right correct / support</th><th>Δ recall pp</th><th>Corrections</th><th>Regressions</th></tr></thead><tbody>{[17,29,43].map((seed,i)=><tr key={seed}><th>{seed}</th><td>{row.arms[contrast[0] as 'A'].correct[i]} /{row.support}</td><td>{row.arms[contrast[2] as 'A'].correct[i]} /{row.support}</td><td>{pair.delta_pp[i]}</td><td>{pair.corrections[i]}</td><td>{pair.regressions[i]}</td></tr>)}</tbody></table></div><details><summary>All four recipes / printed class recalls</summary><table><thead><tr><th>Arm</th><th>Correct17/29/43</th><th>Recall%17/29/43</th></tr></thead><tbody>{(['A','B','C','D'] as const).map(arm=><tr key={arm}><th>{arm}</th><td>{row.arms[arm].correct.join(' / ')}</td><td>{row.arms[arm].recall.join(' / ')}</td></tr>)}</tbody></table></details></section></div>
  <SourceBlock source={FIXED_CLASSES.source} label="Printed appendix source identity"/><p>Class names follow the pinned zero-based102-label map. The appendix supplies integers and printed contrasts; this view does not inspect images, rerun predictions or create class-level significance tests.</p>
 </details>;
}

function ChapterRows({props, study}:{props:StudyContentProps;study:StudyId}){
 return <div className="study-chapter-ledger" aria-label={study+' research chapters'}>{chapters(study).map((c, i)=>{const n=props.catalog?chapterRecords(props.catalog, c.id).length:null;return <section key={c.id} data-study-chapter={c.id}><span className="study-chapter-number">0{i+1}</span><div><h2><StudyLink to={c.path} navigate={props.navigate}>{c.title}</StudyLink></h2><p>{c.question}</p><small>{c.summary}</small></div><StudyLink to={c.path} navigate={props.navigate} className="study-chapter-open">{n===null?'Count unavailable':n+' records'} <span aria-hidden="true">↗</span></StudyLink></section>;})}</div>;
}
function TomatoOverview(props:StudyContentProps){
 const m=props.envelope?tomatoModel(props.envelope):null;
 return <><PageHead kicker="Direct application comparison · General VLM versus compact specialist" title="General model or specialist?">Descriptive comparison · unequal pipelines · repeatedly exposed development panel</PageHead>
  <ContextTrialEntry navigate={props.navigate}/>
  <div className="study-tomato-dossier"><section className="study-application-docket"><figure className="study-editorial-plate"><img src="/hero-leaf.jpg" alt="Editorial botanical illustration, not an audit photograph"/><figcaption>Study artwork · not a research record</figcaption></figure><div className="study-preview"><h3>Compare the retained outputs.</h3><p>Qwen continuations and Compact on the same three-disease development panel.</p>{m?<table><caption>{m.population} exposed development photographs</caption><thead><tr><th>Retained pipeline</th><th>Correct / panel</th></tr></thead><tbody>{[m.models.find(r=>r.seed===null)!, m.models.find(r=>r.seed===43)!].map(r=><tr key={r.id}><th>{r.label}</th><td>{r.correct} / {m.population}</td></tr>)}</tbody></table>:<Notice>Application comparison unavailable. No quantitative preview is substituted.</Notice>}<p>Paired outcomes, class balance and source balance are inspectable.</p><StudyLink to="/tomato/chapters/application-comparison" navigate={props.navigate} className="study-primary-action">Open application comparison ↗</StudyLink></div></section><ChapterRows props={props} study="tomato"/></div>
  <div className="study-tool-seam"><div><h2>Try the retained recognizer</h2><p>Local Compact · three disease classes · explicit single-image run</p></div><StudyLink to="/tomato/live" navigate={props.navigate}>Open live leaf bench ↗</StudyLink></div>
 </>;
}
function FlowersOverview(props:StudyContentProps){
 const get=(id:string)=>props.catalog?.studies.find(r=>r.id===id&&r.task==='flowers');
 const fixed=get('flowers_final_test'), adaptive=get('flowers_adaptive'), bridge=get('flowers_vmrel');
 return <><section className="walk-role-transition" data-walk-role-transition>
  <aside className="walk-role-origin"><p className="eyebrow">Tomato / the application question</p><h2>Which retained pipeline performs better?</h2><p>General VLM versus specialist on 138 repeatedly exposed development photographs.</p><p>Different inputs. Gains and harms. No universal model-family winner.</p><StudyLink to="/tomato/chapters/application-comparison/outcomes" navigate={props.navigate}>Revisit the comparison ↗</StudyLink></aside>
  <div className="walk-role-flowers"><div><PageHead kicker="Controlled extension · Improving the compact specialist" title="A different task. A more controlled question.">How can a specialist learn from a teacher?</PageHead><p>Flowers asks what supervision improves a compact specialist, and whether adapting it earns its complexity.</p><div className="walk-teacher-student"><section><h2>Vision-only training teacher</h2><p>DINOv2 · vision-only teacher.<br/>This is not another direct VLM benchmark.</p></section><section><h2>Compact specialist</h2><p>Student at deployment.<br/>102 flower classes.</p></section></div><p className="walk-role-boundary">Different task, not field validation of Tomato. DINOv2 is a vision-only training teacher; no teacher or controller runs in this demo.</p><StudyLink to="/flowers/phases/fixed" navigate={props.navigate} className="study-primary-action" >Investigate fixed teaching →</StudyLink><StudyLink to="/flowers/live" navigate={props.navigate}>Inspect the deployed student ↗</StudyLink></div><Botanical kind="flowers" className="walk-role-art"/></div>
 </section><p className="walk-phase-directory-label">Study depth / separate populations, one research question</p>
  <div className="study-foundations-band"><div><h2>Foundations</h2><p>Does the multi-view system earn its complexity?</p></div><p>Overview/detail baselines, branch errors, coverage and fusion controls.</p><StudyLink to="/flowers/foundations" navigate={props.navigate}>{props.catalog?chapterRecords(props.catalog,'foundations').length+' retained records':'Count unavailable'} ↗</StudyLink></div>
  <div className="study-phase-folios">{([{id:'fixed', role:'Phase I · Fixed teaching', title:'What should the teacher teach?', row:fixed, verdict:'Main view-matched gain; smaller relative increment supported. Pairing mechanism unresolved.', path:'/flowers/phases/fixed', action:'Open fixed teaching'},{id:'adaptive', role:'Phase II · Adaptive teaching', title:'How should teaching be allocated?', row:adaptive, verdict:'Completed study; all four measurement, selection, recognition and matched-cost gates were not met.', path:'/flowers/phases/adaptive', action:'Open adaptive teaching'}]).map(c=><section key={c.id} className={'study-phase-folio study-phase-'+c.id}><p className="ev-kicker">{c.role}</p><h2>{c.title}</h2><p className="study-phase-verdict">{c.row?c.verdict:'Saved finding unavailable; no substitute outcome is displayed.'}</p><p className="study-phase-population">{c.row?c.row.population.replace(/ photographs[\s\S]*/,' photographs')+' · three fitted seeds':'Population unavailable'}</p><StudyLink to={c.path} navigate={props.navigate} className="study-primary-action">{c.action} ↗</StudyLink><span className="study-phase-record-count">{props.catalog?chapterRecords(props.catalog, c.id).length+' retained source records':'Record count unavailable'}</span></section>)}</div>
  <div className="study-supplement-band"><div><h2>Bridge supplement</h2><p>{bridge?'View-matched and relative teaching meet reused adaptive endpoints.':'Saved supplement unavailable.'}</p><small>Separate exposed-validation supplement, not another formal phase; equal length is not equal cost.</small></div><StudyLink to="/flowers/supplement" navigate={props.navigate}>Open bridge supplement ↗</StudyLink></div>
  <div className="study-tool-seam"><div><h2>Inspect the retained recognizer</h2><p>Live Flowers B17 · original → captured inputs → result</p></div><StudyLink to="/flowers/live" navigate={props.navigate}>Open live specimen bench ↗</StudyLink><StudyLink to="/flowers/cases" navigate={props.navigate}>Browse saved cases</StudyLink></div>
 </>;
}
const REGIONS=['tomato_source_cell_history','tomato_source_refinement','tomato_dino_anchoring','tomato_geometry','tomato_patch'];
export function chapterSelection(catalog:CatalogEnvelope|null, chapter:Chapter, query:URLSearchParams){
 const all=catalog?chapterRecords(catalog, chapter.id):[], group=chapter.id==='refinement-reliability'&&['regions','reliability'].includes(query.get('group')??'')?query.get('group')!:'all';
 const visible=all.filter(r=>group==='all'||(group==='regions'?REGIONS.includes(r.id):!REGIONS.includes(r.id)));
 const desired=query.get('selected')??chapter.initial;
 let selected=all.find(r=>r.id===desired), notice='';
 const outside=catalog?.studies.find(r=>r.id===desired);
 if(selected&&!visible.includes(selected)){selected=visible.find(r=>r.id===(group==='reliability'?'tomato_second_opinion':'tomato_source_refinement'));notice='Selection reset to the first record in this group.';}
 return {all, visible, selected, outside, notice, group};
}
function ChapterHub({props, chapter}:{props:StudyContentProps;chapter:Chapter}){
 const {visible, selected, outside, notice, group}=chapterSelection(props.catalog, chapter, props.query);
 function choose(id:string){const p=new URLSearchParams(props.query);p.set('selected', id);props.navigate(chapter.path+'?'+p.toString());}
 const metrics=selected?.metrics??[];
 return <><PageHead kicker={(chapter.study==='tomato'?'Tomato editorial chapter':'Flowers / Foundations')+' · Saved research'} title={chapter.question}>{chapter.summary}</PageHead>
  {chapter.id==='refinement-reliability'&&<div className="study-hub-groups" role="group" aria-label="Refinement record group">{(['all','regions','reliability'] as const).map(g=><button type="button" key={g} aria-pressed={group===g} onClick={()=>{const q=new URLSearchParams(props.query);q.set('group', g);if(g!=='all')q.set('selected', g==='regions'?'tomato_source_refinement':'tomato_second_opinion');props.navigate(chapter.path+'?'+q.toString());}}>{g==='all'?'All records':g==='regions'?'Representations and regions':'Routing and reliability'}</button>)}</div>}
  {notice&&<Notice>{notice}</Notice>}
  <div className="study-hub-workspace"><section className="study-hub-index"><table><caption>{props.catalog?visible.length+' retained records':'Opening saved chapter'} · not a pooled result</caption><thead><tr><th>Stage</th><th>Source outcome</th></tr></thead><tbody>{visible.map(r=><tr key={r.id} data-chapter-record={r.id} aria-selected={r.id===selected?.id}><th><button type="button" aria-pressed={r.id===selected?.id} onClick={()=>choose(r.id)}>{atlasTitle(r)}</button></th><td>{status(r.status)}</td></tr>)}</tbody></table>
   {chapter.id==='foundations'&&<section className="study-student-schematic" aria-label="Method schematic, not live captures"><h3>The student before teaching</h3><p>one overview + nine overlapping details → overview probability and pooled-detail probability → equal probability fusion</p><small>The same deployment structure across later fixed-teaching arms; these are not returned image tiles.</small></section>}
   {chapter.id==='continuation-controls'&&<p className="study-hub-boundary">Same exposed development membership; different controls and output rules. Completed negative findings are retained research outcomes.</p>}
   <StudyLink to={'/'+chapter.study+'/archive'} navigate={props.navigate}>Open study archive ↗</StudyLink>
  </section><section className="study-selected-finding" aria-label="Selected saved finding" aria-live="polite">
   {!props.catalog?<Notice>Catalog unavailable. No chapter count or finding is substituted.</Notice>:!selected?<><h2>{outside?'This record belongs to another chapter.':'Selection unavailable'}</h2><p>{outside?'The source identity is retained; it is not painted under this chapter.':'No admitted record matches this selection.'}</p>{outside&&<StudyLink to={recordPath(outside)} navigate={props.navigate}>Open correct stage ↗</StudyLink>}<button type="button" onClick={()=>choose(chapter.initial)}>Reset to chapter</button></>:<div data-selected-record={selected.id}><p className="ev-kicker">{status(selected.status)}</p><h2>{atlasTitle(selected)}</h2><p className="study-finding-claim">{selected.claim}</p><p className="study-finding-population">{selected.population}</p>
    <RecordMeaning record={selected}/>
    {metrics.length>0&&<table className="study-source-quantities"><caption>Supplied catalog quantities · each retains its source unit</caption><thead><tr><th>Quantity / role</th><th>Value</th></tr></thead><tbody>{metrics.map(m=><tr key={m.id}><th>{m.label}<small>{m.arm} · {m.split}</small></th><td title={String(m.value)}>{m.value!==0&&Math.abs(m.value)<.005?m.value.toExponential(2):m.value.toFixed(2)} {m.unit}</td></tr>)}</tbody></table>}
    <p className="study-projection-limit">{chapter.id==='reference-comparisons'?'Detailed comparison unavailable':'Detailed quantities unavailable'} beyond the admitted catalog fields. Full source locators remain inspectable; no new table values are inferred.</p>
    <p className="study-material-limit"><strong>Material limit:</strong> {selected.limitations[0]}</p><div className="study-finding-actions"><StudyLink to={recordPath(selected)} navigate={props.navigate} className="study-primary-action">Open stage ↗</StudyLink><ReceiptButton props={props} id={'catalog:'+selected.id} title={selected.title} task={selected.task} population={selected.population} summary={selected.claim} data={selected} source={selected.sources} study="catalog"/></div>
    <details><summary>Exact original title, quantities and source identity</summary><h3>{selected.title}</h3><p>{selected.id}</p><ul>{selected.limitations.map((v, i)=><li key={i}>{v}</li>)}</ul>{selected.sources.map(s=><SourceBlock key={s.id} source={s}/>)}<pre>{JSON.stringify(selected.metrics, null,2)}</pre></details>
   </div>}
  </section></div>
  {chapter.id==='foundations'?<QuestionTransition kind="foundations-fixed" navigate={props.navigate}/>:<div className="study-tool-seam"><div><h2>Open the retained comparison</h2><p>Saved Qwen and Compact outcomes; class balance, source balance and paired errors.</p></div><StudyLink to="/tomato/chapters/application-comparison" navigate={props.navigate}>Open application comparison ↗</StudyLink></div>}
 </>;
}

export function StudyContent(props:StudyContentProps){
 const chapter=STUDY_CHAPTERS.find(c=>c.path===props.route), study:StudyId=props.route==='/flowers'||chapter?.study==='flowers'?'flowers':'tomato';
 const count=props.catalog?.studies.filter(r=>r.task===study).length, selected=chapter?chapterSelection(props.catalog, chapter, props.query).selected:undefined;
 const routeKey=props.route+'?'+props.query.toString();
 useEffect(()=>{props.onWorkingObject?.(savedWorkingObject(props,{id:selected?'catalog:'+selected.id:'page:'+props.route, title:selected?atlasTitle(selected):chapter?.title??(study==='tomato'?'Tomato study':'Flowers study'), task:study, population:selected?.population??(count===undefined?'Catalog unavailable':count+' retained '+study+' research records'), selection:chapter?.title??'Study overview', source:selected?.sources??props.catalog?.source}));},[props.onWorkingObject, routeKey, props.catalog, selected, chapter, study, count]);
 return <section className={'ev-page study-page '+(chapter?'study-chapter-hub':'study-overview study-'+study)}>
  {!props.catalog&&<Notice>Catalog unavailable. Chapter navigation remains available; counts and saved findings are not substituted.</Notice>}
  {props.catalog&&manifestIssues(props.catalog).length>0&&<Notice>Chapter mapping needs attention. Source identity wins; unassigned records remain in their correct archive.</Notice>}
  {chapter?<ChapterHub props={props} chapter={chapter}/>:study==='tomato'?<TomatoOverview {...props}/>:<FlowersOverview {...props}/>}
  {!chapter&&<footer className="study-overview-scope"><p>{count===undefined?'Record count unavailable':count+' retained '+(study==='tomato'?'Tomato':'Flowers')+' research records'} · chapter grouping is editorial, not a new result</p><StudyLink to={'/'+study+'/archive'} navigate={props.navigate}>Open all study records ↗</StudyLink></footer>}
  <ResearchAccess props={props} study={study}/>
  {!chapter&&props.catalog&&<FullExports study="catalog" label={'Complete catalog · all '+props.catalog.studies.length+' records'}/>}
 </section>;
}
