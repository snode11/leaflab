import {FIXED_CLASSES} from '../walk/fixed-classes';
import {requestTextDownload} from '../walk/ExportPanel';

export type TeachingOutcome='correction'|'regression';
// Missing final-test attachments and their source/validation contract: docs/FLOWERS_CASE_ASSETS.md.
export type TeachingCaseRow={id:string;image_id:number;seed:number;outcome:TeachingOutcome;reference_class:number;reference_name:string;reference_match:{baseline:boolean;candidate:boolean};image_status:'not_attached'};
export type TeachingCasesData={schema:'leaflab_teaching_cases_v1';status:'complete';origin:'saved';live_inference:false;
 population:{id:'canonical';photographs:6149;seeds:number[];classes:102;paired_records:18447};
 selection:{contrast:string;outcome:TeachingOutcome;seed:string;page:number};counts:{corrections:number;regressions:number;net:number};
 total_selected:number;pages:number;page_size:25;records:TeachingCaseRow[];sources:Array<{path:string;bytes:number;sha256:string}>;limitations:string[]};
export type TeachingExportData=TeachingCasesData&{export_scope:'all_matching_seed_photograph_records'};
const expected:Record<string,[number,number]>={'b-a':[1182,417],'c-a':[1215,367],'c-b':[341,258],'c-d':[125,116]};
const sourcePins=[
 ['outputs/preservation/flowers102_final_test_56274021_20261017/retained/test/run/canonical.json',3089688,'2e47c848a766c311197eac262d7afdc2e9959478452ec9b975cd0300af6825d2'],
 ['outputs/preservation/flowers102_final_test_56274021_20261017/retained/admission/run/scoring-labels.json',337019,'1e3dd8d409899866dcb04343388325e56c0b93030068226725b6e197482c6595'],
];
function require(value:unknown):asserts value{if(!value)throw Error('This exact final-test case slice could not be admitted. No substitute evidence is displayed.');}
const integer=(v:unknown):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0;

export function teachingCaseSelection(query:URLSearchParams){
 const outcome=query.get('case_outcome'),seed=query.get('case_seed')||'all',page=query.get('case_page')||'0';
 return {open:outcome==='correction'||outcome==='regression',outcome:(outcome==='regression'?'regression':'correction') as TeachingOutcome,
  seed:['all','17','29','43'].includes(seed)?seed:'all',page:/^(0|[1-9]\d{0,3})$/.test(page)?Number(page):0,record:query.get('case_record')||''};
}
export function teachingCasePath(route:string,query:URLSearchParams,contrast:string,patch:Record<string,string|null>){
 const next=new URLSearchParams(query);next.set('contrast',contrast);
 for(const [key,value] of Object.entries(patch))value===null?next.delete(key):next.set(key,value);
 return route+'?'+next;
}
export function teachingComparisonReturnPath(path?:string|null){
 if(!path)return null;
 const [route,raw='']=path.split('?'),query=new URLSearchParams(raw);
 if(!['/flowers/phases/fixed','/evidence/fixed'].includes(route)||query.get('mode')==='control'||teachingCaseSelection(query).open)return null;
 return path;
}

/** Shared field checks, with deliberately separate page and complete-export entry points. */
function validatePayload(raw:unknown,contrast:string,query:URLSearchParams,allMatching?:number):TeachingCasesData{
 const v=raw as TeachingCasesData,s=teachingCaseSelection(query),totals=expected[contrast],exporting=allMatching!==undefined;
 require(v&&v.schema==='leaflab_teaching_cases_v1'&&v.status==='complete'&&v.origin==='saved'&&v.live_inference===false&&totals);
 require(v.population?.id==='canonical'&&v.population.photographs===6149&&v.population.classes===102&&v.population.paired_records===18447&&JSON.stringify(v.population.seeds)==='[17,29,43]');
 require(v.selection?.contrast===contrast&&v.selection.outcome===s.outcome&&v.selection.seed===s.seed&&v.selection.page===(exporting?0:s.page));
 require(v.counts?.corrections===totals[0]&&v.counts.regressions===totals[1]&&v.counts.net===totals[0]-totals[1]);
 // All fitted seeds select the whole frozen contrast, not a freely smaller cohort.
 if(s.seed==='all')require(v.total_selected===totals[s.outcome==='correction'?0:1]);
 require(integer(v.total_selected)&&v.total_selected<=totals[s.outcome==='correction'?0:1]&&v.pages===Math.max(1,Math.ceil(v.total_selected/25))&&v.page_size===25&&(exporting||s.page<v.pages));
 require(Array.isArray(v.sources)&&v.sources.length===2&&sourcePins.every(([path,bytes,hash],i)=>v.sources[i].path===path&&v.sources[i].bytes===bytes&&v.sources[i].sha256===hash));
 require(Array.isArray(v.records)&&v.records.length===(exporting?allMatching:Math.min(25,v.total_selected-s.page*25))&&new Set(v.records.map(r=>r.id)).size===v.records.length);
 if(exporting)require(integer(allMatching)&&v.total_selected===allMatching&&(v as TeachingExportData).export_scope==='all_matching_seed_photograph_records');
 for(const [index,r] of v.records.entries()){
  require(integer(r.image_id)&&r.image_id>=1&&r.image_id<=8189&&[17,29,43].includes(r.seed)&&(s.seed==='all'||String(r.seed)===s.seed)&&r.id===`${contrast}:${r.seed}:${r.image_id}`&&r.outcome===s.outcome);
  require(integer(r.reference_class)&&r.reference_class<102&&r.reference_name===FIXED_CLASSES.names[r.reference_class]&&r.image_status==='not_attached');
  require(r.reference_match?.baseline===(s.outcome==='regression')&&r.reference_match.candidate===(s.outcome==='correction'));
  const previous=v.records[index-1];if(previous)require(previous.seed<r.seed||previous.seed===r.seed&&previous.image_id<r.image_id);
 }
 require(Array.isArray(v.limitations)&&v.limitations.length>0&&v.limitations.every(x=>typeof x==='string'&&x.length>0));
 return v;
}
export function validateTeachingCases(raw:unknown,contrast:string,query:URLSearchParams){return validatePayload(raw,contrast,query);}
/** expectedTotal comes from the already-admitted selected page, not from an export's own claim. */
export function validateTeachingExport(raw:unknown,contrast:string,query:URLSearchParams,expectedTotal:number){require(integer(expectedTotal));return validatePayload(raw,contrast,query,expectedTotal) as TeachingExportData;}

type ReadOptions={signal?:AbortSignal;fetcher?:typeof fetch;timeoutMs?:number};
async function readTeachingText(url:string,maxBytes:number,{signal,fetcher=fetch,timeoutMs=15000}:ReadOptions){
 if(signal?.aborted)throw new DOMException('Saved read aborted.','AbortError');
 const controller=new AbortController();let rejectCancelled!:(error:Error)=>void;
 const cancelled=new Promise<never>((_,reject)=>{rejectCancelled=reject;});
 const abort=()=>{controller.abort();rejectCancelled(new DOMException('Saved read aborted.','AbortError'));};
 signal?.addEventListener('abort',abort,{once:true});
 const timer=setTimeout(()=>{rejectCancelled(Error('This saved source timed out. Retry the same source or leave; no substitute was loaded.'));controller.abort();},timeoutMs);
 try{return await Promise.race([(async()=>{
  const response=await fetcher(url,{method:'GET',credentials:'same-origin',signal:controller.signal});
  if(!response.ok)throw Error('The exact saved teaching source is unavailable.');
  const text=await response.text();if(text.length>maxBytes||new TextEncoder().encode(text).length>maxBytes)throw Error('Saved case response is too large.');
  return text;
 })(),cancelled]);}
 finally{clearTimeout(timer);signal?.removeEventListener('abort',abort);controller.abort();}
}
export async function loadTeachingCasePage(contrast:string,query:URLSearchParams,options:ReadOptions={}){
 const s=teachingCaseSelection(query);require(expected[contrast]);
 const params=new URLSearchParams({contrast,outcome:s.outcome,seed:s.seed,page:String(s.page)});
 const text=await readTeachingText('/api/teaching-cases?'+params,256*1024,options);
 return validateTeachingCases(JSON.parse(text),contrast,query);
}
export async function loadTeachingExport(contrast:string,query:URLSearchParams,expectedTotal:number,options:ReadOptions={}){
 const s=teachingCaseSelection(query);require(expected[contrast]);
 const params=new URLSearchParams({contrast,outcome:s.outcome,seed:s.seed});
 const text=await readTeachingText('/api/teaching-cases/export?'+params,2*1024*1024,options);
 return {text,data:validateTeachingExport(JSON.parse(text),contrast,query,expectedTotal)};
}
export function attemptTeachingDownload(text:string,name:string,download=requestTextDownload){try{download(text,name,'application/json');return true;}catch{return false;}}

const knownQuery=(contrast:string,outcome:string)=>new URLSearchParams({contrast,case_outcome:outcome,case_seed:'17',case_page:'0'});
export function joinKnownTeachingRecords(parentRaw:unknown,childRaw:unknown){
 const parent=validateTeachingCases(parentRaw,'b-a',knownQuery('b-a','regression')),child=validateTeachingCases(childRaw,'c-b',knownQuery('c-b','correction'));
 const a=parent.records.find(r=>r.id==='b-a:17:4'),b=child.records.find(r=>r.id==='c-b:17:4');
 require(a&&b&&[a,b].every(r=>r.seed===17&&r.image_id===4&&r.reference_class===76&&r.reference_name==='passion flower'&&r.image_status==='not_attached'));
 require(a.reference_match.baseline===true&&a.reference_match.candidate===false&&b.reference_match.baseline===false&&b.reference_match.candidate===true);
 require(JSON.stringify(parent.sources)===JSON.stringify(child.sources));
 // Project only admitted fields; no D status, unseen image, wrong class or score vector is inferred.
 const record=(r:TeachingCaseRow):TeachingCaseRow=>({id:r.id,image_id:r.image_id,seed:r.seed,outcome:r.outcome,reference_class:r.reference_class,reference_name:r.reference_name,reference_match:{baseline:r.reference_match.baseline,candidate:r.reference_match.candidate},image_status:r.image_status});
 return {schema:'leaflab_related_teaching_case_v1' as const,scientific_record:false as const,new_inference:false as const,
  join:{population:'canonical',seed:17,image_id:4,reference_class:76,reference_name:'passion flower'},records:[record(a),record(b)],sources:parent.sources,
  arm_reference_match:{A:true,B:false,C:true},limitations:['One photograph, one fitted seed, two explicit changed-case records. This example does not identify the mechanism.','D, the original test photograph, wrong predicted classes and score vectors are unspecified.','Separate trained recipes; no new experiment or representative rescue-rate claim.']};
}
export type RelatedTeachingTrace=ReturnType<typeof joinKnownTeachingRecords>;
export async function loadKnownTeachingTrace(options:ReadOptions={}){
 const controller=new AbortController(),abort=()=>controller.abort();options.signal?.addEventListener('abort',abort,{once:true});if(options.signal?.aborted)abort();
 try{const [parent,child]=await Promise.all([loadTeachingCasePage('b-a',knownQuery('b-a','regression'),{...options,signal:controller.signal}),loadTeachingCasePage('c-b',knownQuery('c-b','correction'),{...options,signal:controller.signal})]);return joinKnownTeachingRecords(parent,child);}
 finally{controller.abort();options.signal?.removeEventListener('abort',abort);}
}
export function relatedTeachingPath(route:string,query:URLSearchParams){const next=new URLSearchParams(query);next.set('case_related','c-b:17:4');return route+'?'+next;}
export function relatedTeachingParentPath(route:string,query:URLSearchParams){const next=new URLSearchParams(query);next.delete('case_related');return route+'?'+next;}
