import {useEffect,useState} from 'react';
import {loadSourceLibrary,reportPaths,sourceCandidates,type SourceLibrary} from './assets';
import {ExportPanel} from './ExportPanel';
import {useResultPresentation} from '../result-effects/context';
import {sourceReportBinding,sourceReportPointer,sourceReportReturnPointer} from './source-selection';

function matchedSources(source:unknown,receiptId:string):string[]{
 const direct=sourceCandidates(source),related=receiptId.includes('flowers_fixed')?['docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md','docs/research/FLOWERS102_FINAL_TEST_METHODS.md','docs/research/FLOWERS102_FINAL_TEST_CLASSES.md']:receiptId.includes('flowers_adaptive_bridge')?['docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md']:receiptId.includes('flowers_adaptive')?['docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md']:receiptId.includes('tomato')?['outputs/reports/2026-09-27_leaf_core_comparison.md']:[];
 return [...new Set([...related,...direct])];
}
export function sourceChoices(source:unknown,receiptId:string):string[]{return [...new Set([...matchedSources(source,receiptId),...reportPaths])];}
export function SourceReader({source,receiptId,path}:{source:unknown;receiptId:string;path?:string}) {
 const {store,state}=useResultPresentation(),binding=sourceReportBinding(source,receiptId),choices=sourceChoices(source,receiptId),matches=matchedSources(source,receiptId);
 const [localSelected,setLocalSelected]=useState(matches[0]||''),[localOpen,setLocalOpen]=useState(false),[loading,setLoading]=useState(false),[library,setLibrary]=useState<SourceLibrary>(),[error,setError]=useState(''),[retry,setRetry]=useState(0);
 const selected=(binding?state.references[binding]:undefined)??localSelected,open=binding?state.panels[binding+'::reports']===true:localOpen;
 const intent=path?state.references[sourceReportReturnPointer(path)]:undefined,mismatched=Boolean(intent&&intent!=='settled'&&intent!==binding);
 const setSelected=(value:string)=>{if(!choices.includes(value))return;if(binding)store.selectReference(binding,value);else setLocalSelected(value);};
 const setOpen=(value:boolean)=>{if(binding)store.setPanel(binding,'reports',value);else setLocalOpen(value);};
 useEffect(()=>{if(!binding||mismatched)return;if(path)store.selectReference(sourceReportPointer(path),binding);if(selected&&!state.references[binding])store.selectReference(binding,selected);if(path&&intent===binding)store.selectReference(sourceReportReturnPointer(path),'settled');},[binding,path,mismatched,intent,selected,store]);
 useEffect(()=>{setError('');},[receiptId]);
 useEffect(()=>{if(!open||library)return;let active=true;setLoading(true);setError('');void loadSourceLibrary().then(value=>{if(active)setLibrary(value);}).catch(e=>{if(active)setError(e instanceof Error?e.message:'Source unavailable.');}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[open,library,retry]);
 const report=mismatched?undefined:library?.reports.find(r=>r.source_path===selected);
 if(mismatched)return <section className="walk-source-reader" role="alert"><h4>The held source-report identity changed.</h4><p>No other report was substituted. Its exact held choice could not be restored.</p><button onClick={()=>{if(path)store.selectReference(sourceReportReturnPointer(path),'settled');}}>Use this source's reports instead</button></section>;
 return <details className="walk-source-reader" data-restore-id="supplied-reports" data-restore-scope={binding} data-restore-pending={open&&!library&&!error||loading?true:undefined} open={open} onToggle={e=>setOpen(e.currentTarget.open)}><summary>Read supplied source reports <span>44 allowlisted files ↗</span></summary><div>
  <p>Exact supplied text, not an arbitrary local-file browser. A delivered copy may be redacted; its hash is not silently presented as the original hash.</p>
  {!matches.length&&<p role="status">No matching supplied report text is bound to this record. Its exact source locators remain above. Browse the library explicitly; another report is not a substitute for this source.</p>}
  <label>Source report<select data-restore-id="source-report-choice" value={selected} onChange={e=>setSelected(e.target.value)}><option value="" disabled>Choose a report explicitly</option>{choices.map(path=><option key={path} value={path}>{path}</option>)}</select></label>
  {selected&&!choices.includes(selected)&&<p role="status">The selected report is not supplied. No other report was substituted.</p>}
  {loading&&<p role="status">Checking delivered text and source pins…</p>}{error&&<div role="alert"><p>{error} No report text was substituted.</p><button onClick={()=>setRetry(x=>x+1)}>Retry source read</button></div>}
  {report&&<article className="walk-source-document" aria-label="Exact supplied source text"><header><h4>{report.source_path.split('/').at(-1)}</h4><p>{report.bytes.toLocaleString()} UTF-8 bytes · delivered copy verified</p></header><dl><dt>Delivered-copy SHA-256</dt><dd><code>{report.supplied_copy_sha256}</code></dd><dt>Archived original SHA-256</dt><dd><code>{report.archived_source_sha256||'Not supplied'}</code></dd><dt>Original versus delivered</dt><dd>{report.archived_hash_matches_supplied_copy?'Same pinned bytes':'Different · transformation disclosed below'}</dd><dt>Transformations</dt><dd>{[...report.inherited_transformations,...report.handoff_transformations].join('; ')||'None declared in the supplied source index.'}</dd></dl><pre role="region" data-restore-id={'source-text:'+selected} tabIndex={0} aria-label="Source report text; scroll to read">{report.text}</pre><ExportPanel text={report.text} name={report.source_path.split('/').at(-1)||'leaflab-source.txt'} label="Export supplied source text" scope="This one supplied report only; original and delivered-copy identities remain visible above."/></article>}
 </div></details>;
}
