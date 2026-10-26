import {createHash} from 'node:crypto';

const sourcePath='docs/research/FLOWERS102_FINAL_TEST_CLASSES.md';
const sourceSha='1b133c918446fad6b361a5652b5d43dc11854455f2ce225caa12fec599517356';
const contrasts=['B-A','C-A','C-B','C-D'] as const;
type Triple<T>=[T,T,T];
type PrintedClass={id:number;support:number;arms:Record<string,{correct:Triple<number>;recall:Triple<string>}>;contrasts:Record<string,{delta_pp:Triple<string>;corrections:Triple<number>;regressions:Triple<number>}>};
function triple(text:string,numeric:boolean):Triple<any>{
 const values=text.split('/').map(v=>v.trim());
 if(values.length!==3||values.some(v=>!/^[-+]?\d+(\.\d{4})?$/.test(v)))throw Error('Invalid printed seed triple.');
 return (numeric?values.map(Number):values) as Triple<any>;
}
/** Parses only the pinned printed appendix. No predictions, images or model imports. */
export function buildFixedClasses(markdown:string,names:string[]){
 if(createHash('sha256').update(markdown).digest('hex')!==sourceSha||names.length!==102)throw Error('Printed class source identity differs.');
 const populations:Record<string,PrintedClass[]>={canonical:[],exact_sensitivity:[],candidate_sensitivity:[]};
 let population='',section='';
 for(const line of markdown.split(/\r?\n/)){
  if(line.startsWith('## Canonical'))population='canonical';
  else if(line.startsWith('## Exact sensitivity'))population='exact_sensitivity';
  else if(line.startsWith('## Candidate sensitivity'))population='candidate_sensitivity';
  else if(line.startsWith('## ')){population='';continue;}
  if(line.startsWith('### Every class'))section='arms';
  else if(line.startsWith('### '))section=contrasts.find(c=>line.startsWith('### '+c+' '))||'';
  if(!population||!section||!/^\| \d+ \|/.test(line))continue;
  const cells=line.split('|').slice(1,-1).map(v=>v.trim()),id=Number(cells[0]),support=Number(cells[1]);
  if(section==='arms'){
   if(cells.length!==10||id!==populations[population].length)throw Error('Printed class order/columns differ.');
   const row:PrintedClass={id,support,arms:{},contrasts:{}};
   ['A','B','C','D'].forEach((arm,i)=>{row.arms[arm]={correct:triple(cells[2+i*2],true),recall:triple(cells[3+i*2],false)};});
   populations[population].push(row);
  }else{
   const row=populations[population][id];
   if(cells.length!==5||!row||row.support!==support||row.contrasts[section])throw Error('Printed paired row differs.');
   row.contrasts[section]={delta_pp:triple(cells[2],false),corrections:triple(cells[3],true),regressions:triple(cells[4],true)};
  }
 }
 for(const rows of Object.values(populations))if(rows.length!==102||rows.some(r=>Object.keys(r.contrasts).length!==4))throw Error('Incomplete printed class appendix.');
 return {schema:'leaflab_printed_fixed_classes_v1',source:{path:sourcePath,bytes:Buffer.byteLength(markdown),sha256:sourceSha},
  class_map_sha256:'ab5a01c306ee34c15a8b197b40a46f3964972275aba7ec9d7ec55569d19c36a9',seeds:[17,29,43],precision:'Printed four-decimal percentages/pp; integer supports and paired counts',names,populations};
}
