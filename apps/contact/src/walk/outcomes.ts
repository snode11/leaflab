import {TOMATO_LABELS,type TomatoAudit,type TomatoRecord} from '../evidence/tomato';

export const OUTCOME_GROUPS=['both-correct','compact-only','qwen-only','both-wrong'] as const;
export type OutcomeGroup=typeof OUTCOME_GROUPS[number];
export type QwenSeed=17|29|43;
export const OUTCOME_ROUTE='/tomato/chapters/application-comparison/outcomes';
/** Local display selectors only; source identities never come from a return query. */
export function outcomePath(query:URLSearchParams,changes:Record<string,string>){
 const next=new URLSearchParams(query);for(const [key,value]of Object.entries(changes))value?next.set(key,value):next.delete(key);
 return OUTCOME_ROUTE+(next.size?'?'+next:'');
}
export function groupFor(record:TomatoRecord,seed:QwenSeed):OutcomeGroup{
 const compact=record.predictions.compact===record.reference;
 const qwen=record.predictions[('qwen'+seed) as 'qwen43']===record.reference;
 return compact?(qwen?'both-correct':'compact-only'):(qwen?'qwen-only':'both-wrong');
}
function accounting(rows:TomatoRecord[],seed:QwenSeed){
 return {population:rows.length,compact:rows.filter(r=>r.predictions.compact===r.reference).length,
  qwen:rows.filter(r=>r.predictions[('qwen'+seed) as 'qwen43']===r.reference).length,
  counts:OUTCOME_GROUPS.map(group=>rows.filter(r=>groupFor(r,seed)===group).length)};
}
/** Display-only derivation. Stored outcome flags always remain the original A43 flags. */
export function walkOutcomes(audit:TomatoAudit,query:URLSearchParams){
 const seed:QwenSeed=query.getAll('seed').length===1&&['17','29','43'].includes(query.get('seed')!)?Number(query.get('seed')) as QwenSeed:43;
 const source=['PlantVillage','PlantSeg'].includes(query.get('source')||'')?query.get('source')!:'all';
 const disease=TOMATO_LABELS.includes(query.get('disease') as typeof TOMATO_LABELS[number])?query.get('disease')!:'all';
 const group=OUTCOME_GROUPS.includes(query.get('outcome') as OutcomeGroup)?query.get('outcome') as OutcomeGroup:'all';
 const changed=query.get('records')==='changes';
 const lensRows=audit.records.filter(r=>(source==='all'||r.source===source)&&(disease==='all'||r.reference===disease));
 const sort=['reference','source'].includes(query.get('sort')||'')?query.get('sort') as 'reference'|'source':'id';
 const compare=(a:string,b:string)=>a<b?-1:a>b?1:0;
 const rows=lensRows.filter(r=>changed?['compact-only','qwen-only'].includes(groupFor(r,seed)):group==='all'||groupFor(r,seed)===group).sort((a,b)=>compare(a[sort],b[sort])||compare(a.id,b.id));
 const selectedRecord=query.has('record')?rows.find(r=>r.id===query.get('record')):rows[0];
 const view=query.get('view')==='ledger'||query.get('records')==='open'||query.has('record')?'ledger':'overview';
 const inspecting=query.get('inspect')==='open'||(!query.has('view')&&query.has('record'));
 return {seed,source,disease,group,changed,sort,view,inspecting,full:accounting(audit.records,seed),lens:accounting(lensRows,seed),rows,selectedRecord};
}
export type WalkOutcomes=ReturnType<typeof walkOutcomes>;
/** Complete already-validated source audit. Display selectors are deliberately not accepted. */
export function completeTomatoAudit(audit:TomatoAudit){
 return {schema:'leaflab_tomato_complete_audit_v1',scope:'complete_audit' as const,evidence_kind:'retained',
  audit_schema:audit.schema,status:audit.status,population:audit.population,total_population:audit.images,
  display_filters_applied:false,stored_outcome_seed:43,canonical_labels:audit.canonical_labels,source:audit.source,
  definitions:{
   identity:'id is the complete retained image identity; alias is a display label, not a replacement identity.',
   saved_prediction_fields:['compact','qwen17','qwen29','qwen43'],
   outcome:'Untouched stored A43 paired-correctness flag: Compact and Qwen A43 labels compared with the publisher reference. Not recomputed for the displayed seed.',
   dino:'null denotes an unavailable matching prediction, not an incorrect label.',
   hashes:'original_sha256 and prepared_sha256 are retained source hashes; no image bytes are included.',
   scope:'All 138 exposed development records, with different pipeline inputs. Not independent field validation.',
  },records:audit.records};
}
export function outcomeSubset(audit:TomatoAudit,view:WalkOutcomes){
 return {schema:'leaflab_tomato_subset_v1',scope:'selected_subset' as const,evidence_kind:'retained',
  total_population:138,lens_population:view.lens.population,selected_count:view.rows.length,seed:view.seed,stored_outcome_seed:43,
  selection:{source:view.source,disease:view.disease,outcome:view.group,changed_only:view.changed},source:audit.source,
  pairing:view.rows.map(record=>({id:record.id,outcome:groupFor(record,view.seed)})),records:view.rows};
}
/** Actual recorded caller only. Query parameters never supply a return destination. */
export function atlasCloseTarget(returnPath:string|undefined,fallback:string){
 return returnPath&&/^\/(?:research|tomato\/archive|flowers\/archive)(?:\?|$)/.test(returnPath)&&!/[#\\]/.test(returnPath)&&!returnPath.includes('://')?returnPath:fallback;
}
