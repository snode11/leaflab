import {isHash,type DemoResult,type Task} from '../live';
import {object,requireGuide,requireTomatoResult} from './contracts';

export interface GuideReference {id:string;image_id:string;image_url:string;class_id:number;display_name:string;split:'train';credit:string;rights:string}
export interface GuideExample {
 id:string;title:string;image_id:string;image_url:string;sha256:string;bytes:number;mime:string;width:number;height:number;
 reference:{class_id:number;label:string;display_name:string;tier:string;source:string};credit:string;rights:string;source_url:string|null;
 saved_result?:DemoResult;saved_outcome?:{contrast:'B-A';seed:17;baseline_correct:boolean;candidate_correct:boolean};
}
export interface GuideTaskCatalogue {task_id:Task;display_name:string;class_names:string[];examples:GuideExample[];references:GuideReference[];scope:string;study_path:string}
export interface GuideCatalogue {schema:'leaflab_field_guide_catalog_v1';default_task_id:'tomato';tasks:GuideTaskCatalogue[];source_pins:Record<string,string>;limitations:string[]}
const id=(v:unknown):v is string=>typeof v==='string'&&/^[a-z0-9][a-z0-9-]{0,95}$/.test(v);
const text=(v:unknown):v is string=>typeof v==='string'&&v.trim().length>0&&v.length<=3000;
const positive=(v:unknown)=>Number.isSafeInteger(v)&&Number(v)>0;
function imageLink(row:Record<string,any>){requireGuide(id(row.id)&&id(row.image_id)&&row.image_url==='/api/demo/field-guide/images/'+row.image_id,'Only exact catalogue image routes are admitted.');}
function classRow(row:Record<string,any>,task:GuideTaskCatalogue){requireGuide(Number.isSafeInteger(row.class_id)&&row.class_id>=0&&row.class_id<task.class_names.length&&row.display_name===task.class_names[row.class_id],'The reference does not belong to this catalogue class.');}
export function requireCatalogue(raw:unknown):GuideCatalogue{
 requireGuide(object(raw)&&raw.schema==='leaflab_field_guide_catalog_v1'&&raw.default_task_id==='tomato'&&Array.isArray(raw.tasks)&&raw.tasks.length===2&&object(raw.source_pins)&&Object.keys(raw.source_pins).length>0&&Object.values(raw.source_pins).every(isHash)&&Array.isArray(raw.limitations)&&raw.limitations.every(text));
 for(const [index,taskId]of (['tomato','flowers'] as const).entries()){
  const task=raw.tasks[index];requireGuide(object(task)&&task.task_id===taskId&&text(task.display_name)&&text(task.scope)&&task.study_path===(taskId==='tomato'?'/tomato/public-check':'/flowers/phases/fixed')&&Array.isArray(task.class_names)&&task.class_names.length===(taskId==='tomato'?3:102)&&task.class_names.every(text)&&Array.isArray(task.examples)&&task.examples.length<=32&&Array.isArray(task.references)&&task.references.length<=306);
  const typed=task as GuideTaskCatalogue,ids=new Set<string>();
  for(const row of task.examples){
   requireGuide(object(row)&&object(row.reference)&&!ids.has(row.id));imageLink(row);ids.add(row.id);classRow(row.reference,typed);
   requireGuide(text(row.title)&&isHash(row.sha256)&&positive(row.bytes)&&row.bytes<=2*1024**2&&row.mime==='image/jpeg'&&positive(row.width)&&positive(row.height)&&row.width*row.height<=20_000_000&&text(row.reference.tier)&&text(row.reference.source)&&text(row.credit)&&text(row.rights));
   requireGuide(row.reference.label===(taskId==='tomato'?['early_blight','late_blight','leaf_mold'][row.reference.class_id]:'class_'+row.reference.class_id));
   if(row.source_url!==null){requireGuide(text(row.source_url));let url:URL;try{url=new URL(row.source_url);}catch{throw new Error('Invalid catalogue source link.');}requireGuide(['https:','http:'].includes(url.protocol)&&!url.username&&!url.password);}
   if(row.saved_result!==undefined){requireGuide(taskId==='tomato');requireTomatoResult(row.saved_result,row.saved_result.request_id,row.sha256);}
   if(row.saved_outcome!==undefined){const saved=row.saved_outcome;requireGuide(taskId==='flowers'&&object(saved)&&saved.contrast==='B-A'&&saved.seed===17&&typeof saved.baseline_correct==='boolean'&&typeof saved.candidate_correct==='boolean');}
  }
  const refIds=new Set<string>();for(const row of task.references){requireGuide(object(row)&&!refIds.has(row.id));imageLink(row);refIds.add(row.id);classRow(row,typed);requireGuide(row.split==='train'&&text(row.credit)&&text(row.rights));}
 }
 return raw as GuideCatalogue;
}
export function taskCatalogue(catalogue:GuideCatalogue|undefined,task:Task){return catalogue?.tasks.find(row=>row.task_id===task);}
