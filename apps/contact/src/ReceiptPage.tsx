import {useEffect,useRef,useState} from 'react';
import type {PageProps,Receipt} from './types';
import type {Api} from './live';
import {isHash,LiveSession,safeId} from './live';
import {requireCases,requireCase} from './Casebook';
import {Arrow,Exact,Failure,Origin,downloadJson,resultReceipt,ScoreTable} from './components';
import type {DemoResult} from './live';
import {validateStudies,validateCatalog,bridgeModel,bridgeSelectors} from './evidence/data';
import {skipToWorkSurface} from './navigation';
import {validateContactDetails,tomatoRecordReceipt,diseaseName} from './evidence/tomato';
import {recoverPresentedResult} from './walk/assets';
import {SourceReader} from './walk/SourceReader';
import {ExportPanel,requestTextDownload} from './walk/ExportPanel';
import {FIXED_CLASSES,selectedClass} from './walk/fixed-classes';
import type {Arm,Contrast,Population} from './evidence/data';
const studyIds=['tomato_case','flowers_fixed','flowers_adaptive'];
export function receiptReference(receipt:Receipt):string {
  const identity=[receipt.title,receipt.origin,receipt.task,receipt.population,receipt.id].join(' · ');
  return identity+'\nSource identities and locators:\n'+(receipt.source===undefined?'No separate locator supplied':JSON.stringify(receipt.source,null,2));
}
export async function resolveReceipt(id:string,api:Api,session:LiveSession):Promise<Receipt> {
  const colon=id.indexOf(':'),kind=id.slice(0,colon),key=id.slice(colon+1);if(colon<0||!(kind==='tomato-record'?/^[a-zA-Z0-9_-]{1,180}$/.test(key):safeId(key)))throw Error('This receipt namespace or identifier is unavailable.');
  if(kind==='tomato-record'){
    const receipt=tomatoRecordReceipt(validateContactDetails(await api('/api/contact-details')),key);
    if(!receipt)throw Error('This Tomato audit record is unavailable. No photograph or prediction was substituted.');
    return receipt;
  }
  if(kind==='job') {await recoverPresentedResult(key,session);const attempt=session.snapshot.attempts.find(x=>x.command===key),result=attempt?.result;if(!result)throw Error('This result is not available in this server session. Choose the original image to run again.');return resultReceipt(result,attempt.recovered,attempt);}
  if(kind==='case'){const envelope=requireCases(await api('/api/demo/cases')),item=requireCase(await api('/api/demo/cases/'+key),envelope,key);return {id,title:'Saved '+item.category.replaceAll('_',' '),origin:'saved',task:'flowers',population:item.exposure,data:{case:item,pair:envelope.pair,selection:envelope.selection},source:item.source_provenance};}
  if((kind==='study'&&studyIds.includes(key))||(kind==='bridge'&&key==='flowers_adaptive_bridge')) {
    const v=validateStudies(await api('/api/completed-studies'));
    const data=kind==='bridge'?bridgeModel(v,bridgeSelectors(new URLSearchParams()))?.raw:v.register.studies.find(x=>x.id===key);if(!data)throw Error('This retained source is not supplied.');
    const scope=key==='tomato_case'?'Tomato · exposed development':kind==='bridge'||key==='flowers_adaptive'?'Flowers · exposed validation':'Flowers · official test and separately labelled sensitivity populations';
    const exportId=kind==='bridge'?'flowers_adaptive':key;
    return {id,title:(data as any).title||key.replaceAll('_',' '),origin:'saved',task:key==='tomato_case'?'tomato':'flowers',population:scope,summary:'Read-only source-bound record; selectors do not truncate full exports.',data,source:kind==='bridge'?(data as any).source:v.source,exportLinks:['json','csv'].map(format=>({label:'Full '+(kind==='bridge'?'adaptive study + supplement':'selected study')+' — '+format.toUpperCase(),href:'/api/completed-studies/export?format='+format+'&study='+exportId}))};
  }
  if(kind==='catalog') {const v=validateCatalog(await api('/api/research-catalog'));const data=v.studies.find(x=>x.id===key);if(!data)throw Error('This stage is not in the retained catalog.');return {id,title:data.title,origin:'saved',task:data.task,population:data.population,summary:data.claim,data,source:data.sources,exportLinks:['json','csv'].map(f=>({label:'Complete catalog — '+f.toUpperCase(),href:'/api/research-catalog/export?format='+f}))};}
  throw Error('This receipt namespace or identifier is unavailable.');
}
export function selectedFinding(receipt:Receipt,query:URLSearchParams):{headline:string;facts:Array<[string,string]>;limitations:string[]} {
  const value:any=receipt.data,raw=value?.record||value,d=raw?.study||raw, facts:Array<[string,string]>=[], limitations:string[]=Array.isArray(d?.limitations)?[...d.limitations]:[];
  let headline=receipt.summary||receipt.title;
  if(d?.id==='flowers_fixed'&&d.populations){
    const population=query.get('population'),key=population==='exact'?'exact_sensitivity':population==='candidate'?'candidate_sensitivity':population==='exact_sensitivity'||population==='candidate_sensitivity'?population:'canonical';
    const pop=d.populations[key],contrast=['b-a','c-a','c-b','c-d'].includes(query.get('contrast')||'')?query.get('contrast')!.toUpperCase():'B-A',metric=(query.get('metric')||query.get('score'))==='accuracy'?'accuracy':'macro_recall',c=pop.contrasts[contrast],interval=metric==='accuracy'?c.accuracy_interval:c.macro_interval;
    headline=contrast==='C-D'?'Pairing mechanism unresolved.':contrast==='B-A'?'Corresponding-view recipe gain.':contrast==='C-B'?'The relative increment.':'Combined recipe contrast.';
    const signed=(v:number)=>(v>=0?'+':'−')+Math.abs(v*100).toFixed(6);
    facts.push(['Contrast',contrast.replace('-',' − ')],['Metric',metric==='accuracy'?'Accuracy difference':'Macro-recall difference'],['Estimate',signed(interval.point)+' percentage points'],['Interval',(interval.confidence*100)+'% '+(key==='canonical'&&metric==='macro_recall'?'primary':'descriptive')+' · ['+signed(interval.bounds[0])+', '+signed(interval.bounds[1])+'] pp'],['Population',pop.images+' official-test photographs · 102 classes · '+(key==='canonical'?'canonical':'same-prediction sensitivity')],['Method','Two-sided basic paired cluster bootstrap · conditional on three fitted seeds']);
    if(key==='canonical'&&c.seed_photo_totals)facts.push(['Paired outcomes',c.seed_photo_totals.corrections+' corrected / '+c.seed_photo_totals.regressions+' regressed · seed–photograph decisions']);
    else facts.push(['Paired outcomes','Matching sensitivity counts not supplied; canonical counts are not reused.']);
    if(contrast==='C-D')limitations.unshift('Interval crosses zero: mechanism unresolved, not equivalence. D disrupts R pairing only; V remains matched.');
    if(query.has('class_id')){
      const classId=selectedClass(query),row=FIXED_CLASSES.populations[key as Population][classId],c=row.contrasts[contrast as Contrast],left=contrast[0] as Arm,right=contrast[2] as Arm;
      facts.push(['Selected class',classId+' · '+FIXED_CLASSES.names[classId]],['Class population',pop.images.toLocaleString('en-US')+' photographs overall; '+row.support+' in this class']);
      FIXED_CLASSES.seeds.forEach((seed,index)=>{if(!['17','29','43'].includes(query.get('seed')||'')||String(seed)===query.get('seed'))facts.push(['Class seed '+seed,left+' '+row.arms[left].recall[index]+'% / '+right+' '+row.arms[right].recall[index]+'% · '+c.delta_pp[index]+' pp · '+c.corrections[index]+' corrected / '+c.regressions[index]+' regressed']);});
      limitations.push('Printed class values retain four-decimal source precision; no class-specific interval or new test is inferred from the aggregate interval above.');
    }
  } else if(d?.id==='tomato_case'&&d.paired_compact_vs_qwen43){
    const p=d.paired_compact_vs_qwen43;headline='Gains and harms on the same 138 photographs.';
    facts.push(['Population','138 photographs · exposed development · 119 PlantVillage / 19 PlantSeg'],['Comparison','Retained Compact versus Qwen continuation seed43'],['Both correct',String(p.both_correct)],['Compact only',String(p.compact_only_correct)],['Qwen only',String(p.qwen43_only_correct)],['Both wrong',String(p.both_wrong)],['Net',String(p.compact_only_correct-p.qwen43_only_correct)+' photographs']);
  } else if(d?.id==='flowers_adaptive'&&d.gates){
    headline='Completed study. Overall benefit requirements not met.';facts.push(['Population','1,020 exposed-validation photographs'],['Measurement',d.gates.measurement.passed?'Met':'Not met'],['Selection',d.gates.selection.passed?'Met':'Not met'],['Fixed recognition','Separate retained contrasts; overall requirement not met'],['Matched-cost recognition','Separate budget-bracket comparisons; overall requirement not met']);
  } else if(receipt.id.startsWith('tomato-record:')&&d?.predictions&&d?.reference){
    headline=receipt.summary||'One retained Tomato audit record.';
    facts.push(['Reference disease',diseaseName(d.reference)],['Source',d.source],['Compact',diseaseName(d.predictions.compact)],
      ...(['17','29','43'] as const).map((seed):[string,string]=>['Qwen continuation '+seed,diseaseName(d.predictions['qwen'+seed])]),
      ['Adapted DINO','Unavailable · no matching prediction record']);
    limitations.push('Repeatedly exposed development; Compact and Qwen used different pipeline inputs. Photographs are not included; labels do not explain a visual cause.');
  } else if(raw?.case){
    const c=raw.case;headline='One photograph. Two retained outcomes.';
    facts.push(['Reference',c.reference.display_name||'Class '+c.reference.class_id],['A17 · epoch15',(c.baseline.display_name||'Class '+c.baseline.class_id)+' · '+(c.baseline.correct?'matches reference':'does not match reference')],['B17 · epoch20',(c.candidate.display_name||'Class '+c.candidate.class_id)+' · '+(c.candidate.correct?'matches reference':'does not match reference')],['Population',c.exposure],['Selection','Curated, not representative; no new evaluation']);
  } else if(d?.claim&&Array.isArray(d.metrics)){
    headline=d.claim;facts.push(['Source status',d.status],['Population',d.population],...d.metrics.map((m:any):[string,string]=>[m.label,String(m.value)+' '+m.unit+' · '+m.population]));
  } else if(d?.schema==='leaflab_bridge_projection_v1'){
    const selection=bridgeSelectors(query),short=(id:string)=>id==='adaptive:C_cubic'?'C':id.split(':')[1];
    const selected=d.contrasts.find((c:any)=>(short(c.left)+'-'+short(c.right)).toLowerCase()===selection.contrast);
    headline='Separate exposed-validation supplement.';
    facts.push(['Population',d.sample_count+' exposed-validation photographs'],['Fit provenance',d.new_fits+' new fits + '+d.reused_endpoints+' reused endpoints']);
    if(selected){
      const metric=selection.metric==='nll'?selected.nll_delta:selected.accuracy_delta_pp,primary=selected.role==='primary',interval=primary?metric.primary975:metric.nominal95,unit=selection.metric==='nll'?'NLL':'pp';
      headline=short(selected.left)+' − '+short(selected.right)+' · '+(primary?'primary':'exploratory')+' comparison';
      facts.push(['Contrast',short(selected.left)+' − '+short(selected.right)],['Metric',selection.metric==='nll'?'Log-loss difference · NLL':'Accuracy difference · percentage points'],['Estimate',String(metric.point)+' '+unit],['Interval',(primary?'97.5% primary':'95% exploratory')+' · ['+interval.join(', ')+'] '+unit]);
      if(selection.metric==='nll')limitations.unshift('Lower NLL is not evidence of calibrated confidence.');
    }
    limitations.push('Separate exposed-validation supplement; original adaptive benefit requirements remain unchanged.');
  }
  return {headline,facts,limitations};
}
export function ReceiptPage({receipt,onResolved,...props}:PageProps & {receipt?:Receipt;session?:LiveSession;onResolved?:(receipt:Receipt)=>void}) {
  const [resolved,setResolved]=useState<Receipt>(),[error,setError]=useState(''),[notice,setNotice]=useState(''),[loading,setLoading]=useState(false),[fullText,setFullText]=useState(''),[fullScope,setFullScope]=useState(''),[manual,setManual]=useState(false),activeId=useRef('');
  const id=(()=>{try{return decodeURIComponent(/^\/(?:record|(?:tomato|flowers|research)\/records)\/([^/]+)$/.exec(props.route)?.[1]||'');}catch{return '';}})(),current=receipt?.id===id?receipt:resolved?.id===id?resolved:undefined;
  activeId.current=id;
  useEffect(()=>{setNotice('');setFullText('');setFullScope('');setManual(false);},[id]);
  useEffect(()=>{setResolved(undefined);setError('');if(receipt?.id===id||!props.session)return;let active=true;setLoading(true);void resolveReceipt(id,props.session.api,props.session).then(r=>{if(active){setResolved(r);onResolved?.(r);}}).catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[id,receipt,props.session,onResolved]);
  async function exportFull(href:string,label:string) {const requestedId=id;setNotice('Preparing full source export…');try {
    if(!/^\/api\/(?:completed-studies|research-catalog)\/export\?/.test(href)||/[\\#]|\.\./.test(href))throw Error();
    const url=new URL(href,'http://leaflab.local'),q=url.searchParams;if(!['json','csv'].includes(q.get('format')||'')||[...q.keys()].some(k=>!['format','study'].includes(k))||[...q.keys()].some(k=>q.getAll(k).length!==1)||q.has('study')&&!studyIds.includes(q.get('study')!))throw Error();
    const response=await fetch(href,{credentials:'same-origin'});if(!response.ok)throw Error();const text=await response.text();if(text.length>8*1024**2)throw Error();if(activeId.current!==requestedId)return;
    setFullText(text);setFullScope(label);try{requestTextDownload(text,'leaflab-full-evidence.'+q.get('format'));setNotice('Full source export prepared; download requested. The browser controls delivery.');}catch{setManual(true);setNotice('Full source received, but download is unavailable. Select the exact full-export text below or retry.');}
  }catch{if(activeId.current===requestedId)setNotice('The full export could not be received. Retry it; the inspected record remains separately available below.');}}
  if(!current)return <section className="receipt-page dark-page"><header className="page-head"><h1 className="editorial-question" tabIndex={-1}>The record behind the result.</h1></header><div className="receipt-sheet unavailable"><h2>{loading?'Loading source record…':'This record is not available.'}</h2><p>{error||'A direct link does not retain a live image or expired job. Choose a study or inspect its retained records.'}</p><div className="button-row"><button onClick={()=>props.navigate('/tomato/live')}>Open Tomato</button><button onClick={()=>props.navigate('/flowers/live')}>Open Flowers</button><button onClick={()=>props.navigate('/research')}>Open research records</button></div></div></section>;
  const result=(current.origin==='live'||current.id.startsWith('job:'))&&(current.data as DemoResult)?.schema==='leaflab_demo_prediction_v1'?current.data as DemoResult:undefined;
  const retained=(current.source as any)?.presentation_origin==='retained_example',live=Boolean(result),originLabel=result?(retained?'Retained example · recorded result':current.origin==='saved'?'Saved run':'Fresh run'):current.origin==='schematic'?'Schematic':'Saved study evidence',finding=selectedFinding(current,props.query);
  return <section className="receipt-page dark-page">
    <header className="page-head"><h1 className="editorial-question" tabIndex={-1}>The record behind the result.</h1><button className="primary" onClick={()=>downloadJson(current.data,'contact-'+current.id.replace(':','-')+'.json')}>{live?'Download original result JSON':'Download inspected record JSON'} <Arrow/></button></header>
    <div className="receipt-composition">
      <nav className="receipt-nav" aria-label="Receipt sections">{['Identity','Result','Population and method','Limitations','Sources'].map((x,i)=><a key={x} href={'#receipt-'+i} onClick={e=>skipToWorkSurface(e,document.getElementById('receipt-'+i))}>{x}</a>)}</nav>
      <article className="receipt-sheet">{result?<span className={'origin origin-'+current.origin}>{originLabel}</span>:<Origin kind={current.origin}/>}<h2>{current.title}</h2><p className="receipt-summary">{finding.headline}</p>
        <section id="receipt-0" tabIndex={-1} aria-labelledby="receipt-heading-0"><h3 id="receipt-heading-0">Identity</h3><dl className="record-ledger"><dt>Origin</dt><dd>{originLabel}</dd><dt>Task</dt><dd>{current.task}</dd><dt>Record ID</dt><dd><code>{current.id}</code></dd><dt>Population</dt><dd>{current.population}</dd>{result&&<><dt>Model</dt><dd>{result.model.id}</dd><dt>Original bytes SHA-256</dt><dd><code>{result.input.sha256}</code></dd><dt>Oriented size</dt><dd>{result.input.width} × {result.input.height}</dd></>}</dl></section>
        <section id="receipt-1" tabIndex={-1} aria-labelledby="receipt-heading-1"><h3 id="receipt-heading-1">Result</h3>{result?<><p>{result.prediction.label} · class {result.prediction.class_id} · uncalibrated closed-set scores.</p><ScoreTable result={result}/></>:<dl className="record-ledger finding-ledger">{finding.facts.map(([k,v],i)=><div className="finding-row" key={i}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}<details><summary>Complete retained record · unchanged values</summary><Exact value={current.data}/></details></section>
        <section id="receipt-2" tabIndex={-1} aria-labelledby="receipt-heading-2"><h3 id="receipt-heading-2">Population and method</h3><p>{current.population}</p>{result?<><p>One student forward. Zero teacher forwards. Zero controller calls.</p><details><summary>Runtime, timing, branch and input identity</summary><Exact value={{model:result.model,runtime:result.runtime,timing:result.timing,execution:result.execution,branches:result.branches,views:result.views.map(({data_base64,...rest})=>rest)}}/></details></>:<p>Sources retain their own task, population, metric and uncertainty family. Display selectors do not change the source or export scope.</p>}<details><summary>Selected view parameters</summary><Exact value={Object.fromEntries(props.query)}/></details></section>
        <section id="receipt-3" tabIndex={-1} aria-labelledby="receipt-heading-3"><h3 id="receipt-heading-3">Limitations</h3>{result?<ul>{result.limitations.map(x=><li key={x}>{x}</li>)}</ul>:finding.limitations.length?<ul>{finding.limitations.map((x,i)=><li key={i}>{x}</li>)}</ul>:<p>Read the source record's limitations and exposure. A saved comparison is not a live result; byte identity does not certify a scientific conclusion.</p>}<p>Current request success does not establish recognition accuracy or diagnostic confidence.</p></section>
        <section id="receipt-4" tabIndex={-1} aria-labelledby="receipt-heading-4"><h3 id="receipt-heading-4">Sources</h3><p>Source identities and locators. Original report text is not embedded in this receipt. Verified supplied copies can be opened separately below.</p><SourceReader key={current.id} source={current.source} receiptId={current.id} path={props.route+(props.query.size?'?'+props.query:'')}/><details><summary>Exact source identities</summary><Exact value={current.source??'No separate locator supplied'}/></details><button onClick={()=>{if(!navigator.clipboard){setNotice('Copy unavailable; reference text remains selectable.');return;}void navigator.clipboard.writeText(receiptReference(current)).then(()=>setNotice('Reference copied with source identities.')).catch(()=>setNotice('Copy unavailable; the reference remains selectable.'));}}>Copy reference</button><ExportPanel text={receiptReference(current)} name="leaflab-reference.txt" label="Export source reference" scope="This inspected record's identity and source locators; not a full-study export."/></section>
      </article>
      <aside className="provenance-margin"><h2>Source record</h2><p>Exact values, not an independent certification.</p><h3>Full exports</h3>{current.exportLinks?.map(link=><button className="primary" key={link.href} onClick={()=>void exportFull(link.href,link.label)}>{link.label} <Arrow/></button>)}{!current.exportLinks?.length&&<p>{live?'Original result JSON contains all admitted historical execution fields.':'No full-study export is associated with this object.'}</p>}{fullText&&<><button onClick={()=>setManual(x=>!x)} aria-expanded={manual}>{manual?'Hide':'Show'} full-export text</button>{manual&&<label>{fullScope}<textarea aria-label="Selectable full source export" rows={12} value={fullText} readOnly/></label>}</>}<h3>Inspected object</h3><ExportPanel text={JSON.stringify(current.data,null,2)} name={'leaflab-'+current.id.replace(':','-')+'.json'} label={live?'Export original result JSON':'Export inspected record JSON'} scope={live?'Unchanged admitted result, including its original recorded origin. Presentation provenance is separate.':'This inspected record only; not the full study.'}/><h3>Population</h3><p>{current.population}</p><p>Keep fresh, saved, retained-example and schematic origins distinct.</p>{notice&&<p role="status">{notice}</p>}</aside>
    </div>
  </section>;
}
