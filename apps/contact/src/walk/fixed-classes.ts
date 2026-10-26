import pinned from './fixed-class-source.json';
import type {Arm,Contrast,Population,SourcePin} from '../evidence/data';

type Triple<T>=[T,T,T];
export type PrintedClass={id:number;support:number;arms:Record<Arm,{correct:Triple<number>;recall:Triple<string>}>;contrasts:Record<Contrast,{delta_pp:Triple<string>;corrections:Triple<number>;regressions:Triple<number>}>};
export type ClassSource={schema:string;source:SourcePin;class_map_sha256:string;seeds:number[];precision:string;names:string[];populations:Record<Population,PrintedClass[]>};
const populations:Population[]=['canonical','exact_sensitivity','candidate_sensitivity'];
const contrasts:Contrast[]=['B-A','C-A','C-B','C-D'];
function check(value:unknown):asserts value{if(!value)throw Error('Printed fixed-class source could not be admitted.');}
const triple=(v:unknown,predicate:(n:any)=>boolean)=>Array.isArray(v)&&v.length===3&&v.every(predicate);
const integer=(v:unknown)=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0;
export function validateClassSource(raw:unknown):ClassSource{
 const v=raw as ClassSource;
 check(v&&v.schema==='leaflab_printed_fixed_classes_v1'&&v.source?.path==='docs/research/FLOWERS102_FINAL_TEST_CLASSES.md'&&v.source.bytes===147777&&v.source.sha256==='1b133c918446fad6b361a5652b5d43dc11854455f2ce225caa12fec599517356');
 check(v.class_map_sha256==='ab5a01c306ee34c15a8b197b40a46f3964972275aba7ec9d7ec55569d19c36a9'&&JSON.stringify(v.names)===JSON.stringify(pinned.names)&&JSON.stringify(v.seeds)==='[17,29,43]');
 check(v.populations&&Object.keys(v.populations).sort().join(',')===[...populations].sort().join(','));
 populations.forEach((population,i)=>{
  const rows=v.populations[population];check(Array.isArray(rows)&&rows.length===102&&rows.reduce((n,r)=>n+r.support,0)===[6149,6145,6111][i]);
  rows.forEach((row,id)=>{
   check(row.id===id&&integer(row.support)&&row.support>0&&row.arms&&row.contrasts);
   for(const arm of ['A','B','C','D'] as Arm[]){const a=row.arms[arm];check(a&&triple(a.correct,x=>integer(x)&&x<=row.support)&&triple(a.recall,x=>typeof x==='string'&&/^\d+\.\d{4}$/.test(x)&&Number(x)>=0&&Number(x)<=100));
    a.correct.forEach((correct,seed)=>check(Math.abs(correct/row.support*100-Number(a.recall[seed]))<=.000051));
   }
   for(const contrast of contrasts){const c=row.contrasts[contrast],left=contrast[0] as Arm,right=contrast[2] as Arm;
    check(c&&triple(c.delta_pp,x=>typeof x==='string'&&/^[+-]\d+\.\d{4}$/.test(x))&&triple(c.corrections,integer)&&triple(c.regressions,integer));
    c.corrections.forEach((corrected,seed)=>{const regressed=c.regressions[seed],net=row.arms[left].correct[seed]-row.arms[right].correct[seed];check(corrected+regressed<=row.support&&corrected-regressed===net&&Math.abs(net/row.support*100-Number(c.delta_pp[seed]))<=.000051);});
   }
  });
 });
 return v;
}
export const FIXED_CLASSES=validateClassSource(pinned);
export function fixedStudyQuery(query:URLSearchParams){const q=new URLSearchParams(query);for(const key of ['class_id','case_outcome','case_seed','case_page','case_record','case_related'])q.delete(key);return q;}
export function selectedClass(query:URLSearchParams){const raw=query.get('class_id'),n=Number(raw);return query.getAll('class_id').length===1&&/^\d{1,3}$/.test(raw||'')&&Number.isInteger(n)&&n>=0&&n<102?n:43;}
export function fixedViewPath(path:string,selection:URLSearchParams){
 const [route,raw='']=path.split('?'),query=new URLSearchParams(raw);
 if(selection.has('class_id'))query.set('class_id',String(selectedClass(selection)));
 if((query.get('population')||'canonical')==='canonical'&&(selection.get('population')||'canonical')==='canonical'&&(query.get('contrast')||'b-a')===(selection.get('contrast')||'b-a')){
  for(const key of ['case_outcome','case_seed','case_page','case_record'])if(selection.has(key))query.set(key,selection.get(key)!);
  if(query.get('contrast')==='b-a'&&selection.get('case_record')==='b-a:17:4'&&selection.get('case_related')==='c-b:17:4')query.set('case_related','c-b:17:4');
 }
 return route+(query.size?'?'+query:'');
}
export function classDirection(row:PrintedClass,contrast:Contrast){const c=row.contrasts[contrast],net=c.corrections.reduce((n,v)=>n+v,0)-c.regressions.reduce((n,v)=>n+v,0);return net>0?'improved':net<0?'worsened':'tied';}
