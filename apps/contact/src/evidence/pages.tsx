import {useEffect, useRef, useState} from 'react';
import type {PageProps} from '../types';
import {adaptiveBrackets, adaptiveModel, adaptiveSelectors, ARM_LABELS, atlasSelectors, bridgeModel, bridgeSelectors, filterAtlas, fixedModel, fixedPath, fixedSelectors, POLICY_LABELS, tomatoModel,
 type AdaptiveSelectors, type Arm, type CatalogEnvelope, type CatalogStudy, type EffectRow, type MetricName, type SourcePin, type StudiesEnvelope} from './data';
import {EffectPlot, Exact, FullExports, Margin, Notice, number, PageHead, percent, ReceiptButton, ScoreRail, Select, signed, SourceBlock, Tabs} from './components';
import {GateMotif, QuestionMotif} from './Motifs';
import {atlasDetailCapacity, atlasRows, atlasTitle, formatEffect, restoreAtlasScroll, savedWorkingObject} from './presentation';
import {chapterForRecord, manifestIssues, recordPath, relatedLinks} from '../studies/manifest';
import {QuestionTransition, StudyLink} from '../studies/Transitions';
import {ResearchAccess,FixedClassPanel} from '../studies/StudyPages';
import {RecordMeaning} from '../studies/RecordMeaning';
import {atlasCloseTarget} from '../walk/outcomes';
import {fixedStudyQuery,fixedViewPath} from '../walk/fixed-classes';
import {useResultPresentation} from '../result-effects/context';
import {useBoundVisual} from '../result-effects/motion';
import {bridgeReturnTarget} from '../studio/structure';

import type {ContactDetails} from './tomato';
export {GateEffects, MeasurementDrawer, SelectionDrawer, BracketDrawer};
export type {ContactDetails} from './tomato';
export {TomatoPage, TomatoComparePage} from './TomatoPages';
type StudyProps=PageProps&{envelope:StudiesEnvelope};
const setQuery=(props:PageProps, patch:Record<string, string>, path=props.route)=>{const p=new URLSearchParams(props.query);for(const [k, v]of Object.entries(patch))v?p.set(k, v):p.delete(k);props.navigate(path+(p.size?'?'+p.toString():''));};
const cleanName=(s:string)=>s.replaceAll('_',' ');

export function EvidenceIndex(props:StudyProps){
 const task=['flowers','tomato','all'].includes(props.query.get('task')??'')?props.query.get('task')!:'tomato', q=(props.query.get('q')??'').slice(0,200), currentUrl=props.route+(props.query.size?'?'+props.query.toString():'');
 const bands=[
  {id:'fixed', task:'flowers', tag:'Official test · teaching', question:'What should the teacher teach?', detail:'Changing what the same student learns helped: corresponding-view gain supported, with a smaller relative increment. The pairing mechanism remains unresolved.', population:'6,149 official-test photographs · 102 classes', to:'/evidence/fixed'},
  {id:'adaptive', task:'flowers', tag:'Exposed validation · complexity', question:'Did the added complexity earn its place?', detail:'Nested teaching choices faced simple selection controls and Random. None of the four overall benefit requirements passed; added complexity was not justified by these criteria.', population:'1,020 exposed validation photographs · 12 fitted endpoints', to:'/evidence/adaptive'},
  {id:'bridge', task:'flowers', tag:'Supplement · longer-budget bridge', question:'What holds at the longer budget?', detail:'Fixed view-matched and relative recipes exceeded Nested in a separate supplement. This does not repair the adaptive result or establish an equal-time winner.', population:'Separate 60-epoch comparison · 18 endpoints', to:'/evidence/bridge'},
  {id:'tomato', task:'tomato', tag:'Exposed development · origin case', question:'Which answers changed?', detail:'Inspect Compact corrections and regressions on the exposed panel.', population:'138 exposed development photographs · 3 diseases', to:'/evidence/tomato'},
 ];
 const rows=bands.filter(r=>(task==='all'||r.task===task)&&[r.question, r.detail, r.population, r.tag].join(' ').toLowerCase().includes(q.toLowerCase()));
 let bridgeAvailable=false;try{bridgeAvailable=!!bridgeModel(props.envelope, bridgeSelectors(new URLSearchParams()));}catch{/* Optional supplement stays explicitly unavailable. */}
 useEffect(()=>{props.onWorkingObject?.(savedWorkingObject(props,{id:'evidence:index', title:'Evidence index', task:task==='all'?'mixed':task==='tomato'?'tomato_three_disease':'flowers102', population:task==='tomato'?'138 exposed development photographs':'Separate saved-study populations', selection:task==='all'?'All questions':task+' questions', source:props.envelope.source}));},[props.onWorkingObject, currentUrl, props.envelope.source, task]);
 return <section className="ev-page ev-index ev-index-hierarchy"><PageHead kicker="Saved evidence / Contact" title="Choose the question.">Inspect the claim. Each study keeps its own population—not one leaderboard.</PageHead>
  <p className="ev-study-intent">Completed negative findings are decisions: a more complicated method did not earn advancement under its declared comparison. They remain useful research, not missing results.</p>
  <div className="ev-toolbar"><Tabs label="Evidence task" items={[["all","All questions"],["flowers","Flowers"],["tomato","Tomato"]]} value={task} onChange={v=>setQuery(props,{task:v})}/><label className="ev-search">Find a question<input type="search" value={q} onChange={e=>setQuery(props,{q:e.target.value})} placeholder="Teaching, cost, disagreement…"/></label></div>
  <div className="ev-bands">{rows.map(r=><section className={'ev-band ev-band-'+r.id} key={r.id} data-question-id={r.id}><div className="ev-band-number">0{bands.indexOf(r)+1}</div><div><p className="ev-kicker">{r.tag}</p><h2>{r.question}</h2><p>{r.detail}</p><p className="ev-population">{r.population}</p>{r.id==='bridge'&&!bridgeAvailable?<p>Supplement not supplied in this environment.</p>:<button type="button" className="ev-link" onClick={()=>props.navigate(r.to)}>Open instrument ↗</button>}</div><div className="ev-band-motif"><QuestionMotif kind={r.id as 'fixed'|'adaptive'|'bridge'|'tomato'}/></div></section>)}</div>
  {!rows.length&&<Notice>No questions match. Clear the search or choose All questions.</Notice>}<footer className="ev-foot"><FullExports study="all" label="Complete three-study register + supplement"/></footer>
  <ResearchAccess props={props} study="research"/>
 </section>;
}


function Recipe({arm, selected, onSelect}:{arm:Arm;selected:boolean;onSelect:(a:Arm)=>void}){return <button type="button" className={'ev-recipe '+(selected?'is-selected':'')} aria-pressed={selected} onClick={()=>onSelect(arm)}><strong>{arm}</strong><span>{ARM_LABELS[arm]}</span><code>{arm==='A'?'G':arm==='B'?'G + .25V':arm==='C'?'G + .25V + .10R':'G + .25V + .10Rπ'}</code></button>;}

function FixedMeaning({contrast,primary,sensitivity}:{contrast:string;primary:boolean;sensitivity:boolean}){
 const comparisons:Record<string,string>={'b-a':'B versus A: teaching corresponding overview and detail views versus global teaching alone.','c-a':'C versus A: the full relative recipe versus global teaching alone.','c-b':'C versus B: adding relative relationships between views to corresponding-view teaching.','c-d':'C versus D: disrupting only the relative-pairing term while corresponding-view teaching stays matched.'};
 const consequence=contrast==='c-d'?'The pairing-specific mechanism remains unresolved. This is not evidence that pairing is irrelevant; an interval crossing zero is not equivalence.':sensitivity?'This checks sensitivity using the same frozen predictions, not a fresh test or independent confirmation.':primary?'The tested teaching recipe improves recognition conditionally on the three fitted seeds. This does not isolate why the recipe works; the pairing control remains unresolved.':'This secondary accuracy comparison does not replace the primary macro-recall analysis or identify the pairing mechanism.';
 return <div className="ev-study-meaning ev-fixed-meaning"><p>We changed the training supervision, not the deployed architecture: the same compact student learned from a vision-only DINOv2 teacher.</p><dl><div><dt>Compared with</dt><dd>{comparisons[contrast]}</dd></div><div><dt>What this means</dt><dd>{consequence}</dd></div></dl></div>;
}

/** Qualitative ribbons explain the intervention, never measured model activity. */
function ControlRibbons({arm}:{arm:'C'|'D'}){
 return <section className="ev-control-ribbons" data-control-arm={arm}>
  <div className="ev-control-ribbon-heading"><h2>{arm} / {arm==='C'?'Relative':'Disrupted relative'}</h2><code>{arm==='C'?'G + 0.25 V + 0.10 R':'G + 0.25 V + 0.10 Rπ'}</code></div>
  <svg viewBox="0 0 760 160" role="img" aria-label={arm==='C'?'C schematic: view supervision and relative pairing matched.':'D schematic: view supervision remains matched; only relative pairing is disrupted.'}>
   {(['V','R'] as const).map((term, row)=>{const y=42+row*80, disrupted=arm==='D'&&term==='R';return <g key={term} data-control-term={term} data-pairing={disrupted?'disrupted':'matched'} className={'ev-ribbon-term ev-ribbon-'+term.toLowerCase()}>
    <rect className="ev-ribbon-label-box" x="10" y={y-16} width="30" height="32"/><text x="25" y={y+7} textAnchor="middle">{term}</text>
    {[0,1,2,3].map(i=>{const start=y+(i-1.5)*8, end=y+((disrupted?[2,0,3,1][i]:i)-1.5)*8;return <g key={i}>
     <path d={`M130 ${start} C210 ${start},250 ${y-(i-1.5)*5},330 ${start}`}/>
     <path d={`M380 ${start} C470 ${start},550 ${end},630 ${end}`} strokeDasharray={disrupted&&i===3?'4 4':undefined}/>
    </g>;})}
    {[80,330,630].map(x=><rect className="ev-ribbon-node" key={x} x={x} y={y-23} width="50" height="46"/>)}</g>;})}
  </svg>
 </section>;
}

function TeachingControlPage({props, s, m, change}:{props:StudyProps&{details:ContactDetails|null};s:ReturnType<typeof fixedSelectors>;m:ReturnType<typeof fixedModel>;change:(patch:Parameters<typeof fixedPath>[1])=>void}){
 const selected=m.rows.find(r=>r.id===s.contrast)!, control=m.rows.filter(r=>['c-b','c-d'].includes(r.id));
 const receiptProps={...props, query:new URLSearchParams(fixedViewPath(fixedPath(s,{}),props.query).split('?')[1])};
 const direction=props.details?.fixed.class_direction.find(r=>r.contrast===s.contrast.toUpperCase());
 const seed29=m.study.populations[m.population].arms.C.seeds[1].macro_recall-m.study.populations[m.population].arms.D.seeds[1].macro_recall;
 const selectedRaw=m.study.populations[m.population].contrasts[s.contrast.toUpperCase() as 'C-B'];
 const plotX=(n:number)=>48+(n+.25)/1.25*424;
 return <section className="ev-page ev-teaching ev-control-mode">
  <div className="ev-toolbar ev-control-toolbar">
   <Tabs label="Teaching instrument" value={s.mode} items={[["effects","Paired effects"],["control","Pairing control"],["scores","Absolute scores"]]} onChange={v=>change({mode:v as typeof s.mode})}/>
   <Select label="Population" value={s.population} items={[["canonical","Canonical · 6,149"],["exact","Exact-overlap sensitivity · 6,145"],["candidate","Candidate-overlap sensitivity · 6,111"]]} onChange={v=>change({population:v as typeof s.population})}/>
   <Select label="Score" value={s.score} items={[["macro_recall","Macro recall"],["accuracy","Accuracy"]]} onChange={v=>change({score:v as MetricName})}/>
  </div><Notice>{s.notice}</Notice>
  <div className="ev-control-stage">
   <section className="ev-control-optical">
    <p className="ev-kicker">Fixed teaching / Control mode</p><h1 tabIndex={-1}>Hold it against the control.</h1>
    <p className="ev-control-scope">{m.scope}. 20-epoch training budget; validation-selected checkpoints, frozen before official test.</p>
    <FixedMeaning contrast={s.contrast} primary={s.population==='canonical'&&s.score==='macro_recall'} sensitivity={s.population!=='canonical'}/>
    <ControlRibbons arm="C"/><ControlRibbons arm="D"/>
    <p className="ev-control-rule">V stays matched. R is disrupted in D only.</p>
    <p className="ev-caption">Schematic only—not model pixels, activations, views, or measured flow. The optical ribbons explain matching; only detail pairing inside R changes.</p>
    <button type="button" className="ev-link" onClick={()=>props.navigate('/method?context=fixed&arm=d')}>Inspect the exact method ↗</button>
   </section>
   <aside className="ev-control-receipt" aria-label="Saved control evidence receipt">
    <p className="ev-control-receipt-band">{selected.label} / saved comparison</p>
    <h2>Pairing mechanism unresolved.</h2><p>Read C − B together with C − D. The pairing control does not establish the mechanism. Failure to establish a difference is not equivalence.</p>
    <Tabs label="Selected control comparison" value={s.contrast} items={[["c-b","C − B"],["c-d","C − D"]]} onChange={v=>change({contrast:v as typeof s.contrast})}/>
    <h3>{selected.label+' / '+cleanName(s.score)}</h3><p className="ev-control-point">{signed(selected.point,6)} pp</p>
    <div className="ev-control-mini"><p className="ev-caption">Real selected interval / detail ruler</p>
     <svg viewBox="0 0 520 64" role="img" aria-label={`${selected.label}: ${selected.point} percentage points, interval ${selected.low} to ${selected.high}; ${selected.role}.`}>
      <line className="ev-zero" x1={plotX(0)} x2={plotX(0)} y1="4" y2="60"/><line className="ev-ci" x1={plotX(selected.low)} x2={plotX(selected.high)} y1="32" y2="32"/>
      {[selected.low, selected.high].map((v, i)=><line key={i} className="ev-cap" x1={plotX(v)} x2={plotX(v)} y1="22" y2="42"/>)}<rect x={plotX(selected.point)-5} y="27" width="10" height="10"/>
     </svg><div className="ev-control-mini-axis"><span>−0.25 pp</span><span>0</span><span>+1 pp</span></div>
     <p className="ev-control-interval">[{signed(selected.low,6)}, {signed(selected.high,6)}] pp</p><p className="ev-caption">{selected.role}. Conditional on three trained seeds.</p>
    </div>
    <dl className="ev-control-matching"><dt>View supervision / V</dt><dd>Matched in C and D</dd><dt>Relative pairing / R</dt><dd>Disrupted in D only</dd></dl>
    <ReceiptButton props={receiptProps} id="study:flowers_fixed" title="Controlled teaching comparison" task="flowers102" population={m.scope} summary={selected.label+': '+selected.role+'; pairing mechanism unresolved.'} data={m.study} source={props.envelope.source} study="flowers_fixed"/>
    <button type="button" className="ev-link ev-control-chart-link" onClick={()=>document.getElementById('ev-control-comparisons')?.scrollIntoView({block:'start'})}>Compare both effects below ↓</button>
    <details className="ev-control-source-details"><summary>Exact values, scope and source</summary><p>Point: {String(selected.point)} pp. Lower / upper: {String(selected.low)} / {String(selected.high)} pp.</p><p>{m.scope}. Seeds 17 / 29 / 43; 1,700 updates per fit. Frozen maximum-validation / earliest-tie endpoint rule.</p><p>{s.population==='canonical'?'Primary family-adjusted 98.75% two-sided basic bootstrap.':'Descriptive 95% sensitivity; same predictions, not new replication.'}</p><pre>{JSON.stringify(selectedRaw, null,2)}</pre><SourceBlock source={props.envelope.source}/>{props.details?.sources.slice(2).map(source=><SourceBlock key={source.path} source={source}/>)}</details>
   </aside>
  </div>
  <section className="ev-control-comparisons" id="ev-control-comparisons" aria-label="Both required control comparisons">
   <div className="ev-section-head"><h2>Keep both comparisons in view.</h2><Tabs label="Control comparison scales" value={s.scale} items={[["overview","Common overview"],["detail","Overview + detail"]]} onChange={v=>change({scale:v as typeof s.scale})}/></div>
   <EffectPlot rows={control} domain={[-1,6]} title="Both required comparisons · common overview" selected={s.contrast} onSelect={id=>change({contrast:id as typeof s.contrast})}/>
   {s.scale==='detail'&&<EffectPlot rows={control} domain={[-.25,1]} title="Additional detail ruler · not a replacement overview" selected={s.contrast} onSelect={id=>change({contrast:id as typeof s.contrast})}/>}
   <p className="ev-boundary"><strong>Pairing mechanism unresolved.</strong> C − D crosses zero; seed 29 is {signed(seed29*100)} pp. This does not establish equivalence or prove that pairing does not matter.</p>
   <section className="ev-corrections"><h2>What changed in the predictions?</h2>{m.paired?<><p className="ev-population">{number(m.images*3,0)} seed–photo decisions = {number(m.images,0)} photographs × 3 seeds; not independent photographs.</p><div className="ev-counts"><div><span>Corrected</span><strong>{m.paired.corrections}</strong></div><div><span>Regressed</span><strong>{m.paired.regressions}</strong></div><div><span>Net</span><strong>{signed(m.paired.net_correct,0)}</strong></div></div>{direction&&<p>Descriptive class means for {selected.label}: {direction.improved} improved / {direction.worsened} worsened / {direction.tied} tied. Not class-level significance tests.</p>}</>:<Notice>Paired count summary not supplied for this population in this instrument. Canonical counts are not reused. The complete source export retains all supplied fields.</Notice>}</section>
   <details><summary>All twelve seed / arm scores</summary><div className="ev-table-scroll"><table><thead><tr><th>Arm</th><th>Seed</th><th>Photographs</th><th>Correct</th><th>Macro recall %</th><th>Accuracy %</th></tr></thead><tbody>{m.allSeedRows.map(row=><tr key={row.id}><th>{row.arm}</th><td>{row.seed}</td><td>{row.images}</td><td>{row.correct}</td><td>{String(row.macro_recall)}</td><td>{String(row.accuracy)}</td></tr>)}</tbody></table></div></details>
   <FullExports study="flowers_fixed" label="Complete fixed study · every population and seed"/>
  </section>
  <FixedClassPanel props={props} population={m.population} contrast={s.contrast.toUpperCase() as 'B-A'}/>
  <ResearchAccess props={props} study="flowers"/>
 </section>;
}

export function TeachingPage(props:StudyProps&{details:ContactDetails|null}){
 const s=fixedSelectors(fixedStudyQuery(props.query)), m=fixedModel(props.envelope, s),[arm, setArm]=useState<Arm>('B');
 const receiptProps={...props, query:new URLSearchParams(fixedViewPath(fixedPath(s,{}),props.query).split('?')[1])};
 const selected=m.rows.find(r=>r.id===s.contrast)!, change=(patch:Parameters<typeof fixedPath>[1])=>props.navigate(fixedViewPath(fixedPath(s,patch),props.query));
 const sourceRole=selected.role.replace(' two-sided basic bootstrap','');
 const currentUrl=props.route+(props.query.size?'?'+props.query.toString():'');
 const workingSelection=s.mode==='scores'?'Scores · '+(s.seed==='mean'?'three-seed mean':'seed '+s.seed)+' · '+cleanName(s.score):selected.label+' · '+cleanName(s.score);
 useEffect(()=>{props.onWorkingObject?.({id:'study:flowers_fixed', title:'Fixed teaching', origin:'saved', task:'flowers102', population:number(m.images,0)+' official-test · '+(s.population==='canonical'?'canonical':'sensitivity'), selection:workingSelection, returnTo:currentUrl, source:props.envelope.source});},[props.onWorkingObject, currentUrl, m.study, workingSelection]);
 if(s.mode==='control')return <TeachingControlPage props={props} s={s} m={m} change={change}/>;
 const primary=s.population==='canonical'&&s.score==='macro_recall';
 const names:Record<string, string>={'b-a':'View matched','c-a':'Relative recipe over global','c-b':'Relative increment','c-d':'Pairing control'};
 const findings:Record<string, string>={'b-a':'A supported gain over global distillation in this frozen comparison.','c-a':'The relative recipe gains over global teaching in this frozen comparison.','c-b':'The relative increment is supported beyond corresponding-view teaching.','c-d':'Pairing mechanism unresolved.'};
 const finding=s.contrast==='c-d'?'Pairing mechanism unresolved.':primary?findings[s.contrast]:s.population!=='canonical'?'Same-prediction sensitivity, not a new replication.':'Descriptive secondary accuracy contrast.';
 const maximum=m.paired?Math.max(m.paired.corrections, m.paired.regressions,1):1;
 const direction=props.details?.fixed.class_direction.find(r=>r.contrast===s.contrast.toUpperCase());
 return <section className={'ev-page ev-teaching ev-teaching-pilot ev-teaching-joint'+(s.notice?' ev-teaching-warning':'')}>
  <div className="ev-teaching-primary">
   <section className="ev-teaching-sheet">
    <header className="ev-teaching-intro">
     <div className="ev-teaching-topline"><span>Fixed teaching · saved evidence / {s.mode==='effects'?'Effects':'Scores'}</span>
      <details className="ev-teaching-options" onKeyDown={e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();e.currentTarget.open=false;}}}>
       <summary>View options</summary><div className="ev-teaching-options-body">
        <Tabs label="Teaching instrument" value={s.mode} items={[["effects","Paired effects"],["control","Pairing control"],["scores","Absolute scores"]]} onChange={v=>change({mode:v as typeof s.mode})}/>
        <Select label="Population" value={s.population} items={[["canonical","Canonical · 6,149"],["exact","Exact-overlap sensitivity · 6,145"],["candidate","Candidate-overlap sensitivity · 6,111"]]} onChange={v=>change({population:v as typeof s.population})}/>
        <Select label="Score" value={s.score} items={[["macro_recall","Macro recall"],["accuracy","Accuracy"]]} onChange={v=>change({score:v as MetricName})}/>
        {s.mode==='scores'&&<Select label="Seed scores only" value={s.seed} items={[["mean","Three-seed mean"],["17","Seed 17"],["29","Seed 29"],["43","Seed 43"]]} onChange={v=>change({seed:v as typeof s.seed})}/>}
        {s.mode==='effects'&&['c-b','c-d'].includes(s.contrast)&&<Tabs label="Difference ruler" value={s.scale} items={[["overview","Common overview"],["detail","Overview + detail"]]} onChange={v=>change({scale:v as typeof s.scale})}/>}
        <p>Recipe {arm}: {arm==='A'?'G':arm==='B'?'G + 0.25 V':arm==='C'?'G + 0.25 V + 0.10 R':'C with pairing disrupted only inside R; V stays matched'}. Recipe explanations are not live model switches.</p>
        <button type="button" onClick={e=>e.currentTarget.closest('details')?.removeAttribute('open')}>Close view options</button>
       </div>
      </details>
     </div>
     <h1 className="ev-teaching-question editorial-question" tabIndex={-1}>What should the teacher teach?</h1>
     <FixedMeaning contrast={s.contrast} primary={primary} sensitivity={s.population!=='canonical'}/>
     <div className="ev-teaching-recipes" role="group" aria-label="Saved recipe explanations, not model selection">{(['A','B','C','D'] as Arm[]).map(a=><button type="button" key={a} aria-pressed={arm===a} aria-label={'Explain saved recipe '+a+'; does not select a contrast or model'} onClick={()=>setArm(a)}><b>{a}</b><span>{a==='D'?'Disrupted R':ARM_LABELS[a]}<small>{a==='A'?'G':a==='B'?'+ 0.25 V':a==='C'?'+ 0.10 R':'V stays matched'}</small></span></button>)}</div>
     <p className="ev-teaching-scope">{number(m.images,0)} official-test photos · 102 classes · {s.mode==='scores'&&s.seed!=='mean'?'seed '+s.seed+' checkpoint':'three-seed means'} · {cleanName(s.score)} {s.mode==='scores'?'(%)':'(pp)'}<br/>{s.mode==='scores'?'Endpoint scores; paired effect at right remains three-seed':sourceRole} · {s.population==='canonical'?'canonical':'same-prediction sensitivity'}</p><Notice>{s.notice}</Notice>
    </header>
    <section className="ev-teaching-chart" aria-label="Four teaching comparisons">
     {s.mode==='effects'?<EffectPlot rows={m.rows} domain={[-1,6]} selected={s.contrast} onSelect={id=>change({contrast:id as typeof s.contrast})} title={s.score==='macro_recall'?'Macro-recall differences':'Accuracy differences'} presentation="teaching" context={m.scope} showExactTable={false}/>:<div className="ev-table-scroll"><table><caption>{s.seed==='mean'?'Mean of three fitted seeds':'Seed '+s.seed} · absolute endpoint scores</caption><thead><tr><th>Arm</th><th>Seed</th><th>Correct</th><th>Macro recall %</th><th>Accuracy %</th></tr></thead><tbody>{m.scoreRows.map(r=><tr key={r.id}><th>{r.arm}</th><td>{r.seed}</td><td>{r.correct??'Mean; not a count'}</td><td><Exact value={r.macro_recall}/></td><td><Exact value={r.accuracy}/></td></tr>)}</tbody></table></div>}
    </section>
    <section className="ev-teaching-ledger" aria-label="Selected paired prediction outcomes">
     <div className="ev-teaching-ledger-head"><h2>Paired prediction outcomes</h2>{m.paired&&<span>Net <strong>{signed(m.paired.net_correct,0)}</strong></span>}</div>
     {m.paired?<><div className="ev-teaching-count-row" data-paired-outcome="corrections"><span>Corrections</span><div role="img" aria-label={m.paired.corrections+' corrected seed–photograph decisions; same zero-based count scale as regressions'}><i style={{width:m.paired.corrections/maximum*100+'%'}}/></div><strong>{number(m.paired.corrections,0)}</strong></div><div className="ev-teaching-count-row" data-paired-outcome="regressions"><span>Regressions</span><div role="img" aria-label={m.paired.regressions+' regressed seed–photograph decisions; same zero-based count scale as corrections'}><i style={{width:m.paired.regressions/maximum*100+'%'}}/></div><strong>{number(m.paired.regressions,0)}</strong></div><p>{number(m.images*3,0)} seed–photograph decisions (3 × {number(m.images,0)}), not independent photographs. Shared count scale: 0–{number(maximum,0)}.</p></>:<><p>Paired count summary not supplied for this population. Canonical counts are not reused.</p><button type="button" onClick={()=>change({population:'canonical'})}>Return to canonical counts</button></>}
    </section>
   </section>
   <aside className="ev-teaching-interpretation">
    <p className="ev-kicker">{s.mode==='scores'?'Three-seed paired effect':'Selected contrast'} / {selected.label}</p><h2>{names[s.contrast]}</h2><p className="ev-teaching-main-effect">{formatEffect(selected.point)} pp</p><p>{finding}</p>
    <p className="ev-teaching-conclusion">{s.contrast==='c-d'?'The interval crosses zero. No equivalence margin was prespecified; failure to establish a difference is not equivalence.':primary&&s.contrast==='c-b'?'Relative increment supported; pairing mechanism unresolved.':primary?'Conditional on three fitted seeds; pairing mechanism unresolved in C − D.':'Descriptive 95% interval. Same predictions are not independent confirmation.'}</p>
    <button type="button" className="ev-teaching-control-action" onClick={()=>change({mode:'control', contrast:'c-d'})}>Hold against control ↗</button>
    <ReceiptButton props={receiptProps} id="study:flowers_fixed" title="Controlled teaching comparison" task="flowers102" population={m.scope} summary={selected.label+': '+selected.role+'; '+finding} data={m.study} source={props.envelope.source} study="flowers_fixed"/>
   </aside>
  </div>
  <div className="ev-teaching-technical">
    <details className="ev-teaching-audit"><summary>Exact estimate, scope and source</summary><p>Point {String(selected.point)} pp; interval [{String(selected.low)}, {String(selected.high)}] pp.</p><p>{m.scope}. Seeds 17 / 29 / 43; 20 epochs and 1,700 updates each. Earliest maximum-validation checkpoint, frozen before official test.</p>{direction&&<p>Descriptive class means: {direction.improved} improved / {direction.worsened} worsened / {direction.tied} tied. Not 102 significance tests.</p>}<SourceBlock source={props.envelope.source}/>{props.details?.sources.slice(2).map(source=><SourceBlock key={source.path} source={source}/>)}</details>
    <details className="ev-teaching-full-source"><summary>Full fixed-teaching study export</summary><p>{selected.role}</p><FullExports study="flowers_fixed" label="Full fixed-teaching study"/></details>
  </div>
  <QuestionTransition kind="fixed-adaptive" navigate={props.navigate}/>
  <details className="ev-teaching-exact-table"><summary>Exact difference and interval table</summary><div className="ev-table-scroll"><table><caption>{m.scope} · source precision unchanged</caption><thead><tr><th>Contrast</th><th>Point (pp)</th><th>Lower (pp)</th><th>Upper (pp)</th><th>Role</th></tr></thead><tbody>{m.rows.map(r=><tr key={r.id}><th>{r.label}</th><td>{String(r.point)}</td><td>{String(r.low)}</td><td>{String(r.high)}</td><td>{r.role}</td></tr>)}</tbody></table></div></details>
  {s.mode==='effects'&&s.scale==='detail'&&<section className="ev-teaching-expanded"><EffectPlot rows={m.rows.filter(r=>['c-b','c-d'].includes(r.id))} domain={[-.25,1]} selected={s.contrast} onSelect={id=>change({contrast:id as typeof s.contrast})} title="Expanded scale · common overview retained above" presentation="teaching" context={m.scope}/></section>}
  <details className="ev-teaching-all-seeds"><summary>All twelve seed / arm scores</summary><div className="ev-table-scroll"><table><thead><tr><th>Arm</th><th>Seed</th><th>Photographs</th><th>Correct</th><th>Macro recall %</th><th>Accuracy %</th></tr></thead><tbody>{m.allSeedRows.map(r=><tr key={r.id}><th>{r.arm}</th><td>{r.seed}</td><td>{r.images}</td><td>{r.correct}</td><td>{String(r.macro_recall)}</td><td>{String(r.accuracy)}</td></tr>)}</tbody></table></div></details>
  <FixedClassPanel props={props} population={m.population} contrast={s.contrast.toUpperCase() as 'B-A'}/>
  <ResearchAccess props={props} study="flowers"/>
 </section>;
}

function GateEffects({rows, title, cost=false}:{rows:Array<{id:string;mean_macro_pp:number;ci95_pp:[number, number];adjusted_lower_pp:number}>;title:string;cost?:boolean}){
 const letter:Record<string, string>={additive:'A', cubic:'C', nested:'N', random:'R'};
 const effects:EffectRow[]=rows.map(r=>({id:r.id, label:cost?letter[r.id]+' − R': 'N − '+letter[r.id], point:r.mean_macro_pp, low:r.ci95_pp[0], high:r.ci95_pp[1], confidence:.95, role:'Nominal 95% two-sided', unit:'pp', adjusted:r.adjusted_lower_pp}));
 return <><div className="ev-study-meaning"><dl><div><dt>Compared with</dt><dd>{cost?'Each learned method versus a Random continuation at the last complete update within each method’s measured training-time budget. No interpolation.':'Nested versus Random, Additive and Cubic-additive at the same 60 epochs and 5,100 updates.'}</dd></div><div><dt>What happened</dt><dd>{cost?'None of the declared cost-matched recognition comparisons met its benefit requirement.':'Nested did not meet the fixed-budget recognition requirement against all three alternatives.'}</dd></div><div><dt>What this means</dt><dd>The extra complexity did not earn a demonstrated recognition benefit under this requirement. That does not prove equivalence or universal Random superiority.{cost?' This is separate from the longer-budget bridge supplement.':' Recognition is a different question from choosing a lower-regret training action.'}</dd></div></dl></div><EffectPlot rows={effects} domain={[-1,1]} title={title} requirement={cost?undefined:.5}/><p>Line: nominal 95% interval. ▲: separate adjusted one-sided 98.333…% lower bound. 10,000 within-class photograph bootstrap draws carry complete three-seed vectors together; fitted seeds stay fixed. Adjusted lower percentile: 0.05 / 3.</p></>;
}
function MeasurementDrawer({m}:{m:ReturnType<typeof adaptiveModel>}){
 const epochs=['6–20','21–40','41–60'], checks=m.measurement.stages.reduce((n,r)=>n+r.episodes,0), qualifying=m.measurement.stages.reduce((n,r)=>n+r.qualifying,0);
 return <>
 <header className="ev-drawer-head"><p className="ev-kicker">01 / Measurement</p><h2>Was there a repeatable combination effect?</h2><strong>Not met</strong></header>
 <p className="ev-measurement-result"><strong>{qualifying} of {number(checks,0)} feedback checks qualified.</strong> This total is descriptive, not a pooled pass rule. The evidence did not meet the frozen measurement requirement, so it does not establish a dependable interaction signal for the controller.</p>
 <p className="ev-measurement-anchor"><strong>{m.measurement.distinct_anchors}</strong> distinct qualifying anchor · Minimum 30 required</p>
 <p>A combination effect asks whether teaching choices interact beyond a simple sum, and whether the repeated feedback check is large and stable enough to use. This is training feedback, not recognition accuracy.</p>
 <div className="ev-measurement-counts ev-table-scroll" tabIndex={0} role="region" aria-label="Observed versus required combination-effect checks"><table><caption>Required: at least 20% in each stage. Counts are feedback checks, not photographs.</caption><thead><tr><th>Training stage</th><th>Observed qualifying / checks</th><th>Minimum required / checks</th></tr></thead><tbody>{m.measurement.stages.map(r=><tr key={r.stage}><th>Epochs {epochs[r.stage]}<small>Source stage {r.stage}</small></th><td><strong>{r.qualifying} / {r.episodes}</strong><small>{percent(r.fraction*100,6)} observed</small></td><td><strong>{Math.ceil(.2*r.episodes)} / {r.episodes}</strong><small>20% required · not met</small></td></tr>)}</tbody></table></div>
 <p>An anchor is a training photograph used to probe a teaching-choice menu. Repeated checks on that photograph do not become additional distinct anchors or test predictions.</p>
 <details className="ev-measurement-rules"><summary>Frozen repeat/probe rules and exact epsilon</summary>
 <div className="ev-protocol-grid">
  <p><strong>{m.measurement.distinct_anchors}</strong> distinct qualifying anchor<br/>Minimum 30 required</p>
  <p>Both repeat quartet contrasts must have the same nonzero sign. The smaller absolute repeated quartet contrast must exceed both 10ε and 5% of the larger repeat menu-utility range.</p>
  <p>No single probe photograph may control more than half of qualifying episodes under leave-one-out analysis.</p>
 </div>
 <p>ε = {String(m.measurement.epsilon)}. No absent or zero-valued stage is promoted to a successful measurement. These thresholds were frozen, not fitted to these observations.</p>
 <dl className="ev-measurement-source-rates">{m.measurement.stages.map(r=><div key={r.stage}><dt>Source stage {r.stage} fraction</dt><dd>{String(r.fraction)}</dd></div>)}</dl>

 </details>
 </>;}
function SelectionDrawer({m}:{m:ReturnType<typeof adaptiveModel>}){
 const cs=m.selection.contrasts, threshold=cs.additive.mean_range*.05, maximum=10e-7;
 return <><header className="ev-drawer-head"><p className="ev-kicker">02 / Selection</p><h2>Did the nested choice reduce regret?</h2><strong>Overall selection hurdle: not met</strong></header><p>Regret is measured utility left on the table within a tested teaching-choice menu, not an image error rate. Nested had to beat both Additive and Cubic-additive by the frozen amount, with positive gains in all seeds.</p><p className="ev-study-consequence">The Additive subcomparison met its rule; the Cubic-additive one did not. One successful subcomparison is insufficient and does not establish recognition benefit.</p><p>Utility / regret units (×10⁻⁷), not percentage points. Threshold = 5% of the mean menu range.</p>{(['additive','cubic'] as const).map(k=>{const r=cs[k];return <div className="ev-selection-row" key={k}><h3>Nested versus {k==='additive'?'Additive':'Cubic-additive'}</h3><div className="ev-regret-ruler"><span style={{width:Math.max(0, Math.min(100, r.mean_gain/maximum*100))+'%'}}/><i style={{left:threshold/maximum*100+'%'}}/></div><p><Exact value={r.mean_gain}/> mean gain · {r.passed?'Individually met':'Not met'}</p><p>Source mean gain: {String(r.mean_gain)}. Seed gains: {r.seed_gains.map(v=>String(v)).join(' / ')}</p></div>;})}<p>Mean menu range: {String(cs.additive.mean_range)}. Frozen 5% threshold: {String(threshold)}. The cubic comparison has two negative seed gains.</p></>;
}
function BracketDrawer({props, s}:{props:StudyProps;s:AdaptiveSelectors}){
 const rows=adaptiveBrackets(props.envelope, s), span=Math.max(.35,...rows.flatMap(r=>[Math.abs(r.previous-r.budget), Math.abs(r.next-r.budget)]))*1.03, x=(n:number)=>280+n/span*230;
 return <><div className="ev-toolbar"><Select label="Bracket seed" value={s.seed} items={[["all","All seeds"],["17","17"],["29","29"],["43","43"]]} onChange={v=>setQuery(props,{seed:v})}/><Select label="Bracket method" value={s.method} items={[["all","All continued methods"],["a","Additive"],["n","Nested"],["c","Cubic-additive"]]} onChange={v=>setQuery(props,{method:v})}/></div><p>Measured seconds relative to budget. The previous complete update is ≤ budget; the next update exceeds it. No interpolation or invented equal-time model.</p><div className="ev-table-scroll"><table className="ev-bracket-table"><caption>{rows.length} of nine exact continuation brackets · previous / next complete updates</caption><thead><tr><th>Seed / method</th><th>Relative to budget (s)</th><th>Previous step</th><th>Budget s</th><th>Previous s</th><th>Next s</th><th>Residual s</th></tr></thead><tbody>{rows.map(r=><tr key={r.id} data-bracket={r.id}><th>{r.seed} / {r.label}</th><td><svg viewBox="0 0 560 45" role="img" aria-label={`Previous ${r.previous-r.budget} seconds; next ${r.next-r.budget} seconds relative to budget`}><line className="ev-zero" x1="280" x2="280" y1="0" y2="45"/><line className="ev-ci" x1={x(r.previous-r.budget)} x2={x(r.next-r.budget)} y1="22" y2="22"/><circle cx={x(r.previous-r.budget)} cy="22" r="5"/><circle className="ev-hollow" cx={x(r.next-r.budget)} cy="22" r="5"/></svg></td><td>{r.step}</td><td>{String(r.budget)}</td><td>{String(r.previous)}</td><td>{String(r.next)}</td><td>{String(r.residual)}</td></tr>)}</tbody></table></div><p>Ruler: −{number(span,6)} to +{number(span,6)} seconds. Filled = previous; hollow = next. Display filters never alter gate decisions or exports.</p></>;
}
export function AdaptivePage(props:StudyProps){
 const s=adaptiveSelectors(props.query), m=adaptiveModel(props.envelope), labels={measurement:'Measurement', selection:'Selection', recognition:'Recognition', cost:'Cost'};
 const currentUrl=props.route+(props.query.size?'?'+props.query.toString():'');
 useEffect(()=>{props.onWorkingObject?.(savedWorkingObject(props,{id:'study:flowers_adaptive', title:'Adaptive requirements', task:'flowers102', population:'1,020 exposed validation photographs', selection:labels[s.gate]+' · overall claim not passed', source:props.envelope.source}));},[props.onWorkingObject, currentUrl, m.study, s.gate]);
 return <section className="ev-page ev-adaptive ev-adaptive-hierarchy"><PageHead kicker="Flowers / Adaptive validation study" title="How should teaching be allocated?">Four frozen hurdles on 1,020 exposed validation photographs. The overall adaptive claim did not pass.</PageHead><Notice>{s.notice}</Notice>
  <div className="ev-gates" role="tablist" aria-label="Four independent adaptive hurdles">{Object.entries(labels).map(([id, label], i)=><button type="button" key={id} id={'ev-gate-'+id} role="tab" tabIndex={s.gate===id?0:-1} aria-selected={s.gate===id} aria-expanded={s.gate===id} aria-controls="ev-gate-drawer" className={s.gate===id?'is-selected':''}
   onKeyDown={e=>{const keys=Object.keys(labels);let next=i;if(['ArrowRight','ArrowDown'].includes(e.key))next=(i+1)%4;else if(['ArrowLeft','ArrowUp'].includes(e.key))next=(i+3)%4;else if(e.key==='Home')next=0;else if(e.key==='End')next=3;else return;e.preventDefault();document.getElementById('ev-gate-'+keys[next])?.focus();setQuery(props,{gate:keys[next], seed:'all', method:'all'});}}
   onClick={()=>setQuery(props,{gate:id, seed:'all', method:'all'})}><span className="ev-gate-index">0{i+1}</span><GateMotif kind={id as keyof typeof labels}/><h2>{label}</h2><p>{id==='measurement'?'Measure a useful choice.':id==='selection'?'Choose beyond a simple sum.':id==='recognition'?'Improve fixed-budget recognition.':'Keep the gain at equal cost.'}</p><strong>Not met</strong><span>{s.gate===id?'Close reading ↓':'Inspect hurdle ↗'}</span></button>)}</div>
  <section id="ev-gate-drawer" className="ev-drawer" role="tabpanel" tabIndex={-1} aria-labelledby={'ev-gate-'+s.gate}>
   {s.gate==='measurement'?<MeasurementDrawer m={m}/>:s.gate==='selection'?<SelectionDrawer m={m}/>:s.gate==='recognition'?<><header className="ev-drawer-head"><p className="ev-kicker">03 / Recognition</p><h2>Did nested recognition improve?</h2><strong>Not met</strong></header><GateEffects rows={m.recognition} title="Nested minus each fixed-budget alternative"/><p>Frozen hurdle: mean macro-recall gain ≥ +0.5 pp, all seed gains positive, and adjusted lower bound &gt; 0. None is replaced by a favourable point estimate.</p></>:<><header className="ev-drawer-head"><p className="ev-kicker">04 / Cost</p><h2>Did extra complexity help at matched cost?</h2><strong>Not met</strong></header><Tabs label="Cost instrument" value={s.cost_view} items={[["benefit","Cost-matched benefit"],["brackets","Nine continuation brackets"]]} onChange={v=>setQuery(props,{cost_view:v, seed:'all', method:'all'})}/>{s.cost_view==='brackets'?<BracketDrawer props={props} s={s}/>:<><GateEffects rows={m.cost} title="Method minus budget-matched Random" cost/><p>The cost-controlled contrast uses the recorded complete-update bracket, not an interpolated model. This hurdle is separate from the longer-budget bridge supplement.</p></>}</>}
  </section><div className="ev-adaptive-footer"><details className="ev-adaptive-endpoints"><summary>Inspect twelve frozen endpoints</summary><div className="ev-table-scroll"><table><caption>Twelve exposed-validation endpoints · fixed seeds, fixed epoch60</caption><thead><tr><th>Method</th><th>Seed</th><th>Correct / 1,020</th><th>Macro recall %</th><th>Accuracy %</th></tr></thead><tbody>{m.study.runs.map(r=><tr key={r.id}><th>{POLICY_LABELS[r.arm]??r.arm}</th><td>{r.seed}</td><td>{r.metrics.correct}</td><td>{String(r.metrics.macro_recall*100)}</td><td>{String(r.metrics.accuracy*100)}</td></tr>)}</tbody></table></div><p>Fixed60-epoch /5,100-update endpoint rule; no retrospective best-checkpoint substitution. Conditional on trained seeds, not an independent final test.</p></details><div className="ev-adaptive-receipt"><ReceiptButton props={props} id="study:flowers_adaptive" title="Adaptive gate board" task="flowers102" population="1,020 exposed validation photographs" summary={labels[s.gate]+' hurdle; overall adaptive claim not passed.'} data={m.study} source={props.envelope.source} study="flowers_adaptive"/><StudyLink to="/flowers/supplement" navigate={props.navigate} className="ev-adaptive-bridge-link"><span>Bridge supplement ↗<small>Separate; gates unchanged.</small></span></StudyLink></div></div><details className="ev-adaptive-provenance"><summary>Scope and source</summary><p>One subcomparison can pass individually while the overall hurdle does not. All four frozen requirements remain unchanged.</p><SourceBlock source={props.envelope.source}/></details><QuestionTransition kind="adaptive-bridge" navigate={props.navigate}/><FullExports study="flowers_adaptive" label="Full adaptive study + bridge"/>
  <ResearchAccess props={props} study="flowers" context="adaptive"/>
 </section>;
}

/** Existing paired source counts, independently checked before a new detail view. */
export function bridgePairedRows(raw:NonNullable<ReturnType<typeof bridgeModel>>['raw'],contrast:string){
 const short=(id:string)=>id.split(':')[1].replace('_cubic','');
 const c=raw.contrasts.find(r=>(short(r.left)+'-'+short(r.right)).toLowerCase()===contrast) as (typeof raw.contrasts[number]&{paired_counts_by_seed?:Array<{seed:number;both_correct:number;both_wrong:number;left_only_correct:number;right_only_correct:number}>})|undefined;
 const rows=c?.paired_counts_by_seed;
 if(!c||!Array.isArray(rows)||rows.length!==3)return null;
 const valid=rows.every((r,i)=>{
  if(!r||typeof r!=='object')return false;
  const counts=[r.both_correct,r.both_wrong,r.left_only_correct,r.right_only_correct];
  const left=raw.per_seed_metrics.find(m=>m.method===c.left&&m.seed===r.seed),right=raw.per_seed_metrics.find(m=>m.method===c.right&&m.seed===r.seed);
  return r.seed===[17,29,43][i]&&counts.every(n=>Number.isSafeInteger(n)&&n>=0)&&counts.reduce((n,v)=>n+v,0)===1020&&left?.correct===r.both_correct+r.left_only_correct&&right?.correct===r.both_correct+r.right_only_correct;
 });
 return valid?rows:null;
}

export function BridgePage(props:StudyProps){
 const s=bridgeSelectors(props.query),{store,state}=useResultPresentation();
 let m:ReturnType<typeof bridgeModel>=null;
 // A corrupt optional supplement must not take down the unchanged parent study.
 try{m=bridgeModel(props.envelope, s);}catch{/* The explicit unavailable boundary below is intentional. */}
 const endpointBinding='bridge-endpoint:'+(m?.raw.source.sha256??'unavailable'),endpoint=state.references[endpointBinding];
 const familyRef=useBoundVisual<HTMLDivElement>(`bridge:${m?.raw.source.sha256??'unavailable'}:${s.view}:${s.metric}:${s.contrast}:${s.seed}`,'emphasis');
 const currentUrl=props.route+(props.query.size?'?'+props.query.toString():''), bridgeRecord=m?.raw;
 useEffect(()=>{props.onWorkingObject?.(savedWorkingObject(props,{id:bridgeRecord?'bridge:flowers_adaptive_bridge':'page:/evidence/bridge', title:bridgeRecord?'Longer-budget bridge':'Bridge unavailable', task:'flowers102', population:bridgeRecord?'1,020 exposed validation · separate supplement':'Supplement not supplied', selection:bridgeRecord?(s.view==='endpoints'?'Endpoints · '+s.seed:s.view==='execution'?'Measured execution':s.contrast.toUpperCase()+' · '+s.metric):'Unavailable', source:bridgeRecord?.source??props.envelope.source}));},[props.onWorkingObject, currentUrl, bridgeRecord, s.view, s.contrast, s.metric, s.seed]);
 const returnTarget=bridgeReturnTarget(props.adaptiveReturnPath,props.depthReturnPath);
 const returnAdaptive=<button type="button" className="et-return-adaptive" onClick={()=>props.navigate(returnTarget.path,returnTarget.restore?{restore:true}:undefined)}>Return to adaptive decision →</button>;
 if(!m)return <section className="ev-page"><PageHead kicker="Flowers / Supplement" title="The bridge is not supplied."/><Notice>The optional pinned bridge source is unavailable. Original adaptive results are unchanged; no substitute comparison is displayed.</Notice>{returnAdaptive}</section>;
 const rows=m.endpoints, selected=['primary','exploratory'].includes(s.view)?m.rows.find(r=>r.id===s.contrast):undefined, change=(patch:Record<string, string>)=>setQuery(props, patch),pairs=selected?bridgePairedRows(m.raw,s.contrast):null;
 return <section data-inference-family={s.view} className={'ev-page pinned-study-bridge ev-bridge ev-bridge-hierarchy'+(s.view==='primary'?' ev-bridge-primary':'')}><PageHead kicker="Flowers / Longer-budget supplementary bridge" title="What holds at the longer budget?">{s.view==='primary'?'1,020 exposed validation photos · three fitted seeds · separate 60-epoch supplement · 6 new fits / 12 reused endpoints':m.scope+'. Six new fits, twelve reused endpoints. This supplement does not overturn the original failed adaptive gate.'}</PageHead><Notice>{s.notice}</Notice><Tabs label="Bridge instrument" value={s.view} items={[["primary","Primary contrasts"],["exploratory","Exploratory contrasts"],["endpoints","Endpoint scores"],["execution","Execution accounting"]]} onChange={v=>change({view:v, metric:'accuracy', contrast:v==='exploratory'?'rel-vm':'n-vm'})}/>
  {returnAdaptive}
  <div className="ev-study-meaning ev-bridge-meaning"><dl><div><dt>Compared with</dt><dd>New fixed view-matched and relative recipes meet the original Random, Additive, Nested and Cubic-additive endpoints. Same 60-epoch length, not the same measured time.</dd></div><div><dt>Primary outcome</dt><dd>Nested was lower than both new fixed recipes on the same 1,020 exposed validation photographs.</dd></div><div><dt>What this means</dt><dd>Keep the simpler teaching recipes as useful references for this longer-budget setting. This is not an equal-time winner, an independent final test or a repair of the adaptive gates.</dd></div></dl></div>
  <div className="ev-bridge-layout"><aside className="ev-lineage"><p className="ev-kicker">Lineage / not a leaderboard</p><h2>New fits meet retained endpoints.</h2><p><strong>{m.raw.new_fits}</strong> new VM / REL fits<br/><strong>{m.raw.reused_endpoints}</strong> reused R / A / N / C endpoints</p>{rows.map(r=><button type="button" className={endpoint===r.id?'is-selected':''} key={r.id} aria-pressed={endpoint===r.id} onClick={()=>store.selectReference(endpointBinding,r.id)}><strong>{r.label}</strong><span>{r.origin}</span><small>Seeds 17 / 29 / 43</small></button>)}<div className="pinned-endpoint-tickets" aria-label="Six new fits and twelve reused endpoint tickets">{rows.flatMap(row=>row.seeds.map(seed=><span key={row.id+':'+seed.seed} data-fit-origin={row.id.startsWith('bridge:')?'new':'reused'} title={row.label+' · seed '+seed.seed}>{row.label} · {seed.seed}</span>))}</div><p className="pinned-ticket-key">Endpoint tickets, not time or independent photographs. Filled = new; outlined = reused. Each ticket has equal visual weight.</p><p>18 × 1,020 = {number(m.raw.prediction_count,0)} seed–photo outcomes. Not 18,360 independent photographs.</p></aside>
   <section className="ev-main-sheet">
    <div className="ev-bridge-readout ev-bridge-selection pinned-bridge-family" ref={familyRef}>
     {(s.view==='primary'||s.view==='exploratory')&&<p className="pinned-family-label">{s.view==='primary'?'2 primary contrasts · 97.5% intervals':s.metric==='nll'?'1 exploratory NLL contrast · 95% interval':'7 exploratory contrasts · 95% intervals'}</p>}
     <header><div><p className="ev-kicker">Selected supplementary comparison</p><h2>{selected?.label??(s.view==='endpoints'?'Endpoint ledger':'Execution account')}</h2><p>{selected?.role??(s.view==='endpoints'?'Six methods / '+(s.seed==='mean'?'three-seed means':'seed '+s.seed):'Measured execution, not billed wall time')}</p></div>{selected&&<p className="ev-bridge-point">{formatEffect(selected.point)} {selected.unit}</p>}</header>
     <p className="ev-bridge-boundary">{s.view==='primary'?'Separate supplement, not a repair: Nested lower than VM/REL; original adaptive failure unchanged.':s.metric==='nll'?'Exploratory log loss: lower is better, but this is not a calibration or accuracy-gain claim. The original adaptive claim remains not established.':'A separate supplementary comparison, not a repair of the original adaptive gate or an independent final test.'}</p>
     <div className="ev-bridge-actions"><ReceiptButton props={props} id="bridge:flowers_adaptive_bridge" title="Longer-budget bridge" task="flowers102" population={m.scope} summary={s.view+' / '+s.metric+'; not a repair of the adaptive gate.'} data={m.raw} source={m.raw.source} study="flowers_adaptive"/><details className="ev-bridge-provenance"><summary>Source, scope and provenance</summary><p>{m.scope}</p><p>{m.raw.claim_boundary}</p><SourceBlock source={m.raw.source}/><SourceBlock source={props.envelope.source} label="Parent three-study register"/></details></div>
    </div>
    {(s.view==='primary'||s.view==='exploratory')&&<>{s.view==='exploratory'&&<div className="ev-section-head"><h2>{s.metric==='nll'?'Log loss / NLL':'Exploratory comparisons.'}</h2>{s.view==='exploratory'&&<Tabs label="Exploratory bridge metric" value={s.metric} items={[["accuracy","Macro recall / accuracy"],["nll","Log loss · REL − VM only"]]} onChange={v=>change({metric:v, contrast:v==='nll'?'rel-vm':s.contrast})}/>}</div>}<EffectPlot sharedAxis axisTickUnit={false} presentation="compact" rows={m.rows} domain={m.domain} unit={m.unit} selected={s.contrast} onSelect={v=>change({contrast:v})} title={s.metric==='nll'?'Exploratory 95% · REL − VM NLL':s.view==='primary'?'Two primary contrasts · 97.5% intervals':'Exploratory 95% intervals'}/><p>{s.metric==='nll'?'Lower NLL is better. This exploratory log-loss difference is not evidence of calibration, better accuracy, or broader deployment benefit.':'Class-balanced validation makes macro recall and accuracy coincide here. Do not transfer this equality to Tomato or other populations.'}</p><p>{s.view==='primary'?'Nested is worse than the new VM and REL fits in both declared primary contrasts.':'REL − VM accuracy remains unresolved; the exploratory NLL finding does not change that conclusion.'}</p></>}
    {s.view==='endpoints'&&<><div className="ev-section-head"><h2>Actual endpoint scores.</h2><Select label="Endpoint seed" value={s.seed} items={[["mean","Mean of three seeds"],["17","17"],["29","29"],["43","43"]]} onChange={v=>change({seed:v})}/><Select label="Endpoint metric" value={s.metric} items={[["accuracy","Accuracy / macro recall"],["nll","Log loss · NLL"]]} onChange={v=>change({metric:v})}/></div><table><caption>Six methods · common score definition, retained three-seed endpoints</caption><thead><tr><th>Method</th><th>Origin</th><th>Seed</th><th>{s.metric==='nll'?'NLL (lower is better)':'Accuracy %'}</th></tr></thead><tbody>{m.endpoints.map(r=>{const point=s.seed==='mean'?(s.metric==='nll'?r.nll:r.accuracy):(s.metric==='nll'?r.seeds.find(x=>x.seed===Number(s.seed))!.nll:r.seeds.find(x=>x.seed===Number(s.seed))!.accuracy*100);return <tr key={r.id} className={endpoint===r.id?'is-selected':''}><th>{r.label}</th><td>{r.origin}</td><td>{s.seed}</td><td><Exact value={point}/></td></tr>;})}</tbody></table><details><summary>All eighteen seed endpoints</summary><table><thead><tr><th>Method</th><th>Seed</th><th>Support</th><th>Correct</th><th>Accuracy</th><th>NLL</th></tr></thead><tbody>{m.raw.per_seed_metrics.map(r=><tr key={r.method+r.seed}><th>{r.method}</th><td>{r.seed}</td><td>{r.support}</td><td>{r.correct}</td><td>{String(r.accuracy)}</td><td>{String(r.nll)}</td></tr>)}</tbody></table></details></>}
    {s.view==='execution'&&<><h2>Measured execution, not a bill.</h2><div className="ev-execution-equation"><div><span>New fitted execution</span><Exact value={m.execution.fits} unit=" s"/></div><b>+</b><div><span>New shared execution</span><Exact value={m.execution.shared} unit=" s"/></div><b>=</b><div><span>New physical execution</span><Exact value={m.execution.total} unit=" s"/></div></div><p>{m.execution.total!==null?number(m.execution.total/60,8)+' minutes of measured physical execution.':''} Actual billed wall time and currency: not supplied. Never inferred from measured seconds.</p><p>{m.raw.costs.interpretation}</p><p>No bridge equal-cost or billing claim is created by the original adaptive continuation brackets.</p></>}
    {s.metric==='accuracy'?<details className="studio-bridge-ledger"><summary>All nine contrast records · exact source values</summary><p>Two primary 97.5% intervals; seven exploratory 95% intervals. These are different uncertainty families, not nine interchangeable primary tests.</p><div className="ev-table-scroll" tabIndex={0} role="region" aria-label="Complete Bridge contrast ledger"><table><caption>Macro recall differences in pp · original source precision, no recomputed intervals</caption><thead><tr><th>Contrast</th><th>Role / interval</th><th>Point (pp)</th><th>Lower (pp)</th><th>Upper (pp)</th></tr></thead><tbody>{m.raw.contrasts.map(r=>{const interval=r.role==='primary'?r.macro_recall_delta_pp.primary975!:r.macro_recall_delta_pp.nominal95;return <tr key={r.left+'-'+r.right} data-bridge-contrast={r.left+'-'+r.right}><th>{r.left.replace('adaptive:','').replace('bridge:','')} − {r.right.replace('adaptive:','').replace('bridge:','')}</th><td>{r.role==='primary'?'Primary 97.5%':'Exploratory 95%'}</td><td>{String(r.macro_recall_delta_pp.point)}</td><td>{String(interval[0])}</td><td>{String(interval[1])}</td></tr>;})}</tbody></table></div><p>Exploratory NLL and all eighteen seed endpoints remain available in the instruments above. Lower log loss is not proof of calibration or an accuracy gain.</p></details>:<button type="button" onClick={()=>change({view:'primary',metric:'accuracy',contrast:'n-vm'})}>Open all nine accuracy contrast records ↗</button>}
    {selected&&<details className="walk-bridge-pairs"><summary>Paired outcomes by seed · {selected.label}</summary><p>Left minus right as labelled above. Each seed uses the same 1,020 exposed validation photographs. These are not 3,060 independent photographs.</p>{pairs?<div className="ev-table-scroll" tabIndex={0} role="region" aria-label="Selected Bridge paired source counts"><table><thead><tr><th>Seed</th><th>Both correct</th><th>Left-only correct</th><th>Right-only correct</th><th>Both wrong</th></tr></thead><tbody>{pairs.map(r=><tr key={r.seed} data-bridge-pair-seed={r.seed}><th>{r.seed}</th><td>{r.both_correct}</td><td>{r.left_only_correct}</td><td>{r.right_only_correct}</td><td>{r.both_wrong}</td></tr>)}</tbody></table></div>:<Notice>Matching paired source counts are unavailable or invalid. Endpoint totals are not substituted.</Notice>}</details>}
    <FullExports study="flowers_adaptive" label="Full adaptive study + bridge"/><QuestionTransition kind="flowers-live" navigate={props.navigate}/><QuestionTransition kind="flowers-tomato" navigate={props.navigate}/>
   </section></div>
  <ResearchAccess props={props} study="flowers" context="adaptive"/>
 </section>;
}

const statusLabel=(s:string)=>s.replace('completed_','').replaceAll('_',' ');
function AtlasDetail({row, props, source, direct, onClose,closeTarget}:{row:CatalogStudy;props:PageProps;source:SourcePin;direct:boolean;onClose:()=>void;closeTarget:string}){
 const heading=useRef<HTMLHeadingElement>(null), panel=useRef<HTMLElement>(null);
 const [capacity, setCapacity]=useState<number|'none'>('none');
 useEffect(()=>{heading.current?.focus({preventScroll:true});},[row.id]);
 useEffect(()=>{
  const workspace=document.getElementById('main-workspace'), node=panel.current;if(!workspace||!node)return;
  const measure=()=>{const room=atlasDetailCapacity(workspace.getBoundingClientRect().bottom, node.getBoundingClientRect().top);setCapacity(getComputedStyle(node).position==='sticky'&&room>=240?room:'none');};
  measure();const observer=new ResizeObserver(measure);observer.observe(workspace);
  workspace.addEventListener('scroll', measure,{passive:true});window.addEventListener('resize', measure);
  return()=>{observer.disconnect();workspace.removeEventListener('scroll', measure);window.removeEventListener('resize', measure);};
 },[row.id, props.query.toString()]);
 return <aside className="ev-atlas-detail" ref={panel} style={{maxHeight:capacity}} onKeyDown={e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();onClose();}}}>
  <a className="ev-close" href={'#'+closeTarget} onClick={e=>{if(e.button===0&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey){e.preventDefault();onClose();}}}>Back to index ×</a>
  <h2 tabIndex={-1} ref={heading}>{row.title}</h2><p className="ev-record-meta">{row.date} · {row.task} · {statusLabel(row.status)}</p>
  <p>{chapterForRecord(row)?.title??(row.task==='historical'?'Historical archive':'Chapter not assigned')}</p>
  {direct&&<Notice>Opened directly. This record is outside the current filters; its complete source record stays available.</Notice>}
  <div className="ev-atlas-summary">
   <section className="ev-atlas-finding"><h3>Finding</h3><p>{row.claim}</p><h3>Material limitation</h3><p>{row.limitations[0]}</p></section>
   <RecordMeaning record={row}/>
  </div>
  <section><h3>Recorded quantities</h3>{row.metrics.length?<div className="ev-table-scroll"><table><thead><tr><th>Quantity / arm</th><th>Recorded value</th><th>Population / locator</th></tr></thead><tbody>{row.metrics.map(m=><tr key={m.id}><th>{m.label}<small>{m.arm} · {m.split}</small></th><td>{String(m.value)} {m.unit}</td><td>{m.population}<small>{m.locator}</small></td></tr>)}</tbody></table></div>:<p>Not reported. This text-only stage is retained, not assigned a zero metric.</p>}</section>
  <details className="ev-atlas-original"><summary>Original title, identity and all limitations</summary><h3>{row.title}</h3><dl><dt>Stable ID</dt><dd>{row.id}</dd><dt>Original source status</dt><dd>{row.status}</dd><dt>Stage / question</dt><dd>{row.stage}</dd><dt>Population</dt><dd>{row.population}</dd><dt>Source date</dt><dd>{row.date}; archive-date qualifications remain in the source limitations.</dd></dl><ul>{row.limitations.map((l, i)=><li key={i}>{l}</li>)}</ul><p>Related stages are not independent replications. Shared checkpoints, populations and repaired records remain linked history.</p></details>
  <section><h3>Sources</h3>{row.sources.map(s=><SourceBlock key={s.id} source={s} label={s.id}/>)}<SourceBlock source={source} label="Complete catalog source"/></section>
  <section><h3>Related work</h3>{relatedLinks(row).length?relatedLinks(row).map(link=><div key={link.path}><StudyLink to={link.path} navigate={props.navigate}>{link.label} ↗</StudyLink><p>{link.explanation}</p></div>):<p>No additional reviewed cross-reference. This record retains its original archive scope.</p>}</section>
  <StudyLink to={recordPath(row)} navigate={props.navigate}>Open stage ↗</StudyLink>
  <ReceiptButton props={props} id={'catalog:'+row.id} title={row.title} task={row.task} population={row.population} summary={row.claim} data={row} source={row.sources} study="catalog"/><FullExports study="catalog" label="Complete catalog"/>
 </aside>;
}
export function AtlasPage(props:PageProps&{catalog:CatalogEnvelope;depthReturnPath?:string}){
 const stageMatch=props.route.match(/^\/(tomato|flowers|research)\/stages\/([a-z][a-z0-9_]{0,79})$/), legacy=props.route.startsWith('/atlas');
 const selectedId=stageMatch?.[2]??(props.route.startsWith('/atlas/')?props.route.slice(7):props.query.get('selected'));
 const selected=props.catalog.studies.find(r=>r.id===selectedId);
 const local=props.route==='/tomato/archive'?'tomato':props.route==='/flowers/archive'?'flowers':stageMatch?(selected?.task??stageMatch[1]):null;
 const base=legacy?'/atlas':local==='tomato'?'/tomato/archive':local==='flowers'?'/flowers/archive':'/research';
 const query=new URLSearchParams(props.query);query.delete('selected');if(local==='tomato'||local==='flowers')query.set('task', local);
 const f=atlasSelectors(query), rows=atlasRows(props.catalog, f), total=props.catalog.studies.length;
 const scopeRows=local==='tomato'||local==='flowers'?props.catalog.studies.filter(r=>r.task===local):props.catalog.studies, scopeTotal=scopeRows.length;
 const statuses=[...new Set(scopeRows.map(r=>r.status))], filterKey=[f.q, f.task, f.statuses.join(','), f.order].join('|');
 const position=useRef({key:'', top:0, restore:false, focus:''}), currentUrl=props.route+(props.query.size?'?'+props.query.toString():'');
 const indexUrl=(patch:Record<string, string>)=>{const p=new URLSearchParams(props.query);Object.entries(patch).forEach(([k, v])=>v?p.set(k, v):p.delete(k));if(local==='tomato'||local==='flowers')p.delete('task');return base+(p.size?'?'+p.toString():'');};
 function retainPosition(){position.current={...position.current, key:filterKey, top:document.getElementById('main-workspace')?.scrollTop??0, restore:true};}
 const closeTarget=stageMatch?atlasCloseTarget(props.depthReturnPath,base):indexUrl({selected:''});
 function select(id:string){retainPosition();const row=props.catalog.studies.find(r=>r.id===id)!;if(typeof window!=='undefined'&&window.matchMedia('(max-width:1099px)').matches)props.navigate(recordPath(row),{depth:true});else props.navigate(legacy?'/atlas/'+id+(props.query.size?'?'+props.query.toString():''):indexUrl({selected:id}));}
 function close(){retainPosition();position.current.focus=selectedId??'';props.navigate(closeTarget,stageMatch&&closeTarget===props.depthReturnPath?{restore:true}:undefined);}
 useEffect(()=>{const saved=position.current;if(saved.restore&&restoreAtlasScroll(saved, filterKey, document.getElementById('main-workspace')))saved.restore=false;if(!selectedId&&saved.focus){document.getElementById('ev-stage-'+saved.focus)?.focus({preventScroll:true});saved.focus='';}},[selectedId, filterKey]);
 useEffect(()=>{props.onWorkingObject?.({id:selected?'catalog:'+selected.id:'catalog:index', title:selected?atlasTitle(selected):'Research archive', origin:'saved', task:selected?.task??local??f.task, population:selected?selected.population:scopeTotal+' retained records · separate source populations', selection:selected?statusLabel(selected.status):rows.length+' of '+scopeTotal+' records', returnTo:currentUrl, source:selected?.sources??props.catalog.source});},[props.onWorkingObject, currentUrl, selected, props.catalog, rows.length, local, scopeTotal, f.task]);
 const issues=manifestIssues(props.catalog), scope=local==='tomato'?'Tomato':local==='flowers'?'Flowers':'All research';
 return <section className={'ev-page ev-atlas ev-atlas-pilot '+(selectedId?'ev-atlas-open ':'')+(stageMatch?'ev-stage-full':'')}>
  <header className="ev-atlas-heading"><h1 tabIndex={-1}>{legacy?'Keep the whole record.':'What was tried?'}</h1><p>{scope} · {scopeTotal} retained source records<br/>Different populations, not independent replications.</p><details className="ev-atlas-export"><summary>Export complete catalog ↗</summary><FullExports study="catalog" label={'Complete catalog · all '+total+' records'}/></details></header>
  {!legacy&&!local&&!stageMatch&&!selectedId&&!f.q&&f.task==='all'&&!f.statuses.length&&<nav className="ev-research-questions" aria-label="Explore research by question"><StudyLink to="/tomato/live" navigate={props.navigate}><span>Image inputs</span><strong>Does a closer look change the answer? ↗</strong></StudyLink><StudyLink to="/flowers/phases/fixed" navigate={props.navigate}><span>Controlled comparison</span><strong>Which teaching recipe helped? ↗</strong></StudyLink><StudyLink to="/flowers/phases/adaptive" navigate={props.navigate}><span>Negative finding</span><strong>Did adaptive teaching earn its cost? ↗</strong></StudyLink></nav>}
  <p className="ev-study-intent">The complete catalog has {total} retained stages, not {total} independent successes. Open a record to see its question, comparison, original outcome and limits. Negative, interrupted and reproducibility records explain what did not earn advancement or what made later results trustworthy.</p>
  {!stageMatch&&<nav className="studio-research-ownership" aria-label="Retained study ownership">{(['tomato','flowers','historical'] as const).map(task=><StudyLink key={task} to={task==='historical'?'/research?task=historical':'/'+task+'/archive'} navigate={props.navigate}><strong>{props.catalog.studies.filter(r=>r.task===task).length}</strong> {task==='tomato'?'Tomato':task==='flowers'?'Flowers':'historical'} <span>records ↗</span></StudyLink>)}</nav>}
  {issues.length>0&&<Notice>Chapter map needs attention. Source task wins; unassigned records remain in their source archive.</Notice>}
  {!stageMatch&&<><div className="ev-toolbar ev-atlas-controls">
   <label className="ev-search"><span>Search titles and evidence</span><input type="search" aria-label="Search titles and evidence" value={f.q} onChange={e=>props.navigate(indexUrl({q:e.target.value}))} placeholder="Search titles and evidence…"/></label>
   {local==='tomato'||local==='flowers'?<StudyLink to="/research" navigate={props.navigate}>Complete research archive ↗</StudyLink>:<Select label="Task" value={f.task} items={[["all","All tasks"],["flowers","Flowers"],["tomato","Tomato"],["historical","Historical"]]} onChange={v=>props.navigate(indexUrl({task:v}))}/>}
   <details className="ev-atlas-status-menu"><summary>Source status · {f.statuses.length?f.statuses.length+' selected':'All'}</summary><div role="group" aria-label="Source status filters">{statuses.map(s=><button type="button" key={s} aria-pressed={f.statuses.includes(s)} onClick={()=>props.navigate(indexUrl({status:(f.statuses.includes(s)?f.statuses.filter(v=>v!==s):[...f.statuses, s]).join(',')}))}>{statusLabel(s)} <span>{scopeRows.filter(r=>r.status===s).length}</span></button>)}</div></details>
   <Select label="Order" value={f.order} items={[["catalog","Catalog order"],["date_asc","Source date ↑"],["date_desc","Source date ↓"],["title_asc","Source title A–Z"],["title_desc","Source title Z–A"]]} onChange={v=>props.navigate(indexUrl({order:v}))}/>
   {(f.q||f.statuses.length>0||f.order!=='catalog'||(!local&&f.task!=='all'))&&<button type="button" onClick={()=>props.navigate(base)}>Reset index</button>}
  </div><Notice>{f.notice}</Notice><p className="ev-atlas-count">{rows.length} / {scopeTotal} records · original index retained after sorting · editorial chapter labels do not replace source status.</p></>}
  <div className="ev-atlas-layout">
  {!stageMatch&&<section className="ev-atlas-index"><div className="ev-table-scroll"><table><caption className="ev-sr-only">Research stage index</caption><colgroup><col className="ev-atlas-col-index"/>{!selectedId&&<col className="ev-atlas-col-date"/>}<col/>{!selectedId&&<col className="ev-atlas-col-task"/>}<col className="ev-atlas-col-status"/><col className="ev-atlas-col-open"/></colgroup><thead><tr><th>#</th>{!selectedId&&<th>Date</th>}<th>Stage</th>{!selectedId&&<th>Study</th>}<th>Source status</th><th><span className="ev-sr-only">Open record</span></th></tr></thead>
   <tbody>{rows.map(r=>{const index=props.catalog.studies.indexOf(r)+1;return <tr key={r.id} data-stage-id={r.id} className={selectedId===r.id?'is-selected':''}><td className="ev-catalog-number">{String(index).padStart(2,'0')}</td>{!selectedId&&<td className="ev-atlas-date">{r.date}</td>}<th><button type="button" id={'ev-stage-'+r.id} aria-label={'Open stage '+index+': '+atlasTitle(r)} onClick={()=>select(r.id)} aria-current={selectedId===r.id?'true':undefined}>{atlasTitle(r)}</button></th>{!selectedId&&<td className="ev-atlas-task">{r.task}</td>}<td data-source-status={r.status}>{statusLabel(r.status)}</td><td><button type="button" className="ev-atlas-open-action" aria-label={'Open stage '+index+': '+atlasTitle(r)} onClick={()=>select(r.id)}>↗</button></td></tr>;})}</tbody></table></div>
   {!rows.length&&<Notice>No retained stage matches these filters. A directly opened record remains available outside the index.</Notice>}<FullExports study="catalog" label={'Complete catalog · all '+total+' records'}/></section>}
  {selected?<AtlasDetail row={selected} props={props} source={props.catalog.source} direct={!rows.some(r=>r.id===selected.id)} onClose={close} closeTarget={closeTarget}/>:selectedId?<Margin title="Record not found"><p>No admitted catalog record has this identifier. No substitute is displayed.</p><button type="button" onClick={close}>Return to index</button></Margin>:null}
  </div>
  <ResearchAccess props={props} study={local==='tomato'||local==='flowers'?local:'research'}/>
 </section>;
}
