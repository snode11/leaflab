/** Pinned saved-label projection. No photo capability, model calls or score inference. */
import type {Receipt} from '../types';
import type {SourcePin} from './data';
export const TOMATO_LABELS=['early_blight','late_blight','leaf_mold'] as const;
export type TomatoLabel=typeof TOMATO_LABELS[number];
export const diseaseName=(id:string)=>({early_blight:'Early blight',late_blight:'Late blight',leaf_mold:'Leaf mold'}[id]??id);
export const OUTCOMES=['all','both-correct','compact-only','qwen-only','both-wrong'] as const;
export type TomatoOutcome=typeof OUTCOMES[number];
export const outcomeName=(id:string)=>({'all':'All outcomes','both-correct':'Both correct','compact-only':'Compact only correct','qwen-only':'Qwen43 only correct','both-wrong':'Both wrong'}[id]??id);
export type TomatoRecord={id:string;alias:string;reference:TomatoLabel;source:'PlantVillage'|'PlantSeg';
 predictions:{qwen17:TomatoLabel;qwen29:TomatoLabel;qwen43:TomatoLabel;compact:TomatoLabel;dino:null};
 outcome:Exclude<TomatoOutcome,'all'>;compact_status:'different_input_condition';dino_status:'missing_record';
 qwen_role:'audit'|'calibration';shared_error:boolean;overlap:{compact_fit_image:boolean;compact_fit_group:boolean;reference_bank_image:boolean};
 original_sha256:string;prepared_sha256:string};
export type TomatoAudit={schema:'leaflab_tomato_records_v1';status:'complete';population:'exposed_development';images:138;canonical_labels:TomatoLabel[];source:SourcePin;records:TomatoRecord[]};
export type ContactDetails={schema:string;status:string;sources:SourcePin[];
 tomato:{images?:number;population?:string;classes:Array<{id:string;images:number;compact_correct:number;qwen43_correct:number;qwen17_correct?:number;qwen29_correct?:number}>;
 sources:Array<{id:string;images:number;compact_correct:number|null;qwen43_correct:number|null}>;audit?:TomatoAudit|null;
 dino:{available:number;correct:null;accuracy:null;reason:string};limitations:string[];source_count_note?:string};
 fixed:{population:'canonical';class_direction:Array<{contrast:string;improved:number;worsened:number;tied:number}>;limitation:string}};

function check(value:unknown):asserts value{if(!value)throw Error('Pinned CONTACT details could not be validated.');}
const digest=(v:unknown)=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const count=(v:unknown)=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0;
const pin=(s:SourcePin)=>s&&typeof s.path==='string'&&!s.path.startsWith('/')&&!s.path.split('/').includes('..')&&count(s.bytes)&&s.bytes>0&&digest(s.sha256);
const closed=(r:object,keys:string)=>Object.keys(r).sort().join(' ')===keys.split(' ').sort().join(' ');
const label=(s:string)=>TOMATO_LABELS.includes(s as TomatoLabel);

export function validateContactDetails(raw:unknown):ContactDetails{
 const v=raw as ContactDetails;
 check(v&&v.schema==='leaflab_contact_details_v1'&&v.status==='complete'&&Array.isArray(v.sources)&&v.sources.length===3&&v.sources.every(pin));
 check(Array.isArray(v.tomato?.classes)&&v.tomato.classes.length===3&&v.fixed?.population==='canonical'&&Array.isArray(v.fixed.class_direction)&&v.fixed.class_direction.length===4);
 v.tomato.classes.forEach((r,i)=>{check(r&&r.id===TOMATO_LABELS[i]&&[r.images,r.compact_correct,r.qwen43_correct].every(count)&&r.images===[14,101,23][i]&&r.compact_correct===[14,99,20][i]&&r.qwen43_correct===[10,94,17][i]);});
 check(Array.isArray(v.tomato.sources)&&v.tomato.dino?.available===0&&v.tomato.dino.correct===null&&v.tomato.dino.accuracy===null);
 check(Array.isArray(v.tomato.limitations)&&v.tomato.limitations.every(x=>typeof x==='string'));
 v.fixed.class_direction.forEach((r,i)=>check(r&&r.contrast===['B-A','C-A','C-B','C-D'][i]&&[r.improved,r.worsened,r.tied].every(count)&&r.improved+r.worsened+r.tied===102));
 const a=v.tomato.audit;
 if(a===null||a===undefined){check(v.tomato.sources.length===0);return v;}
 check(a.schema==='leaflab_tomato_records_v1'&&a.status==='complete'&&a.population==='exposed_development'&&a.images===138&&Array.isArray(a.canonical_labels)&&a.canonical_labels.join(',')===TOMATO_LABELS.join(','));
 check(pin(a.source)&&a.source.path==='outputs/leaf_recognition/shared_error_audit_20261014/coverage.csv'&&a.source.bytes===47558&&a.source.sha256==='63240fed6bec368d80a6a69453a91a86e82cd6f527b16418e6ecee6369fa3f9e');
 check(Array.isArray(a.records)&&a.records.length===138);
 const ids=new Set<string>();
 a.records.forEach((r,i)=>{
  check(r&&closed(r,'id alias reference source predictions outcome compact_status dino_status qwen_role shared_error overlap original_sha256 prepared_sha256'));
  check(typeof r.id==='string'&&/^[a-zA-Z0-9_-]{1,180}$/.test(r.id)&&!ids.has(r.id));ids.add(r.id);
  check((i===0||a.records[i-1].id<r.id)&&r.alias==='T'+String(i+1).padStart(3,'0'));
  check(label(r.reference)&&['PlantVillage','PlantSeg'].includes(r.source)&&r.predictions&&closed(r.predictions,'qwen17 qwen29 qwen43 compact dino'));
  check(['qwen17','qwen29','qwen43','compact'].every(k=>label(r.predictions[k as 'compact']))&&r.predictions.dino===null);
  check(r.compact_status==='different_input_condition'&&r.dino_status==='missing_record'&&['audit','calibration'].includes(r.qwen_role));
  check(typeof r.shared_error==='boolean'&&r.shared_error===['qwen17','qwen29','qwen43'].every(k=>r.predictions[k as 'qwen43']!==r.reference));
  check(r.overlap&&closed(r.overlap,'compact_fit_image compact_fit_group reference_bank_image')&&Object.values(r.overlap).every(x=>typeof x==='boolean'));
  check(digest(r.original_sha256)&&digest(r.prepared_sha256));
  const c=r.predictions.compact===r.reference,q=r.predictions.qwen43===r.reference;
  check(r.outcome===(c?(q?'both-correct':'compact-only'):(q?'qwen-only':'both-wrong')));
 });
 const n=(predicate:(r:TomatoRecord)=>boolean)=>a.records.filter(predicate).length;
 check(n(r=>r.shared_error)===16);
 for(const [i,id]of TOMATO_LABELS.entries()){
  const c=v.tomato.classes[i];check(n(r=>r.reference===id)===[14,101,23][i]);
  for(const [key,expected]of [['qwen17',[9,93,14]],['qwen29',[9,94,13]],['qwen43',[10,94,17]],['compact',[14,99,20]]] as const){
   check(n(r=>r.reference===id&&r.predictions[key]===id)===expected[i]);
   if(key==='qwen17'||key==='qwen29')check(c[(key+'_correct') as 'qwen17_correct']===expected[i]);
  }
 }
 for(const [i,id]of OUTCOMES.slice(1).entries())check(n(r=>r.outcome===id)===[119,14,2,3][i]);
 check(v.tomato.sources.length===2);
 v.tomato.sources.forEach((r,i)=>{check(r&&r.id===['PlantVillage','PlantSeg'][i]&&r.images===[119,19][i]&&r.qwen43_correct===[107,14][i]&&r.compact_correct===[118,15][i]);check(n(x=>x.source===r.id)===r.images&&n(x=>x.source===r.id&&x.predictions.compact===x.reference)===r.compact_correct&&n(x=>x.source===r.id&&x.predictions.qwen43===x.reference)===r.qwen43_correct);});
 return v;
}

export function tomatoRecordReceipt(details:ContactDetails|null,id:string):Receipt|null{
 const a=details?.tomato.audit,r=a?.records.find(r=>r.id===id);if(!a||!r)return null;
 return {id:'tomato-record:'+r.id,title:r.alias+' · '+diseaseName(r.reference),origin:'saved',task:'tomato_three_disease',population:'One record from 138 exposed development photographs',
  summary:outcomeName(r.outcome)+'. Different pipeline inputs; saved labels, not a visual cause. Photographs are not included in this record view.',data:r,source:a.source};
}
export function tomatoSelectors(p:URLSearchParams){
 const notes:string[]=[];
 const legacy:Record<string,string>={both_correct:'both-correct',compact_only:'compact-only',qwen_only:'qwen-only',both_wrong:'both-wrong'};
 const pick=(key:string,items:readonly string[],fallback:string)=>{const raw=p.get(key);if(raw===null)return fallback;if(items.includes(raw))return raw;notes.push('Unsupported '+key+' restored to '+fallback+'.');return fallback;};
 const out=p.get('outcome')??'all',outcome=(OUTCOMES.includes((legacy[out]??out) as TomatoOutcome)?legacy[out]??out:'all') as TomatoOutcome;
 if(outcome==='all'&&out!=='all')notes.push('Unsupported outcome restored to all.');
 const old=p.get('view'),legacyLens:Record<string,string>={classes:'disease',sources:'source',models:'runs',paired:'runs'};
 const lens=p.has('lens')?pick('lens',['runs','disease','source','errors'],'runs'):(legacyLens[old??'']??'runs');
 const disease=pick('disease',['all',...TOMATO_LABELS],'all'),source=pick('source',['all','PlantVillage','PlantSeg'],'all');
 const prediction=pick('prediction',['all',...TOMATO_LABELS],'all');
 return {outcome,lens,disease,source,prediction,q:(p.get('q')??'').slice(0,200),sort:pick('sort',['id','reference','source'],'id'),record:p.get('record')??'',records:p.get('records')==='open'||!!p.get('record'),notice:notes.join(' ')};
}
export type TomatoSelection=ReturnType<typeof tomatoSelectors>;
export function tomatoRecords(a:TomatoAudit,s:TomatoSelection){
 const query=s.q.toLowerCase();
 return a.records.filter(r=>(s.outcome==='all'||r.outcome===s.outcome)&&(s.disease==='all'||r.reference===s.disease)&&(s.source==='all'||r.source===s.source)&&(s.prediction==='all'||r.predictions.compact===s.prediction)&&[r.id,r.alias,diseaseName(r.reference),r.source].join(' ').toLowerCase().includes(query))
 .sort((a,b)=>{const left=s.sort==='reference'?a.reference:s.sort==='source'?a.source:a.id,right=s.sort==='reference'?b.reference:s.sort==='source'?b.source:b.id;return left<right?-1:left>right?1:a.id<b.id?-1:1;});
}
