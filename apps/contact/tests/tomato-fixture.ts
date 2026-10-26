import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const root=new URL('../../../',import.meta.url),path='outputs/leaf_recognition/shared_error_audit_20261014/coverage.csv';
const read=(p:string)=>readFileSync(new URL(p,root));
const labels=['early_blight','late_blight','leaf_mold'];

/** Independent fixture transcription of the pinned, comma-free label CSV, not pixels. */
export function detailFixture(){
 const text=read(path).toString().trim().split(/\r?\n/),header=text.shift()!.split(',');
 const rows=text.map(line=>Object.fromEntries(line.split(',').map((v,i)=>[header[i],v]))).sort((a,b)=>a.image_id<b.image_id?-1:1);
 const records=rows.map((r,i)=>{
  const c=r.compact_prediction===r.disease,q=r.qwen43===r.disease;
  return {id:r.image_id,alias:'T'+String(i+1).padStart(3,'0'),reference:r.disease,source:r.source==='plantvillage'?'PlantVillage':'PlantSeg',
   predictions:{qwen17:r.qwen17,qwen29:r.qwen29,qwen43:r.qwen43,compact:r.compact_prediction,dino:null},
   outcome:c?(q?'both-correct':'compact-only'):(q?'qwen-only':'both-wrong'),compact_status:r.compact_status,dino_status:r.dino_status,
   qwen_role:r.qwen_role,shared_error:r.shared_error==='True',overlap:{compact_fit_image:false,compact_fit_group:false,reference_bank_image:false},
   original_sha256:r.original_sha256,prepared_sha256:r.prepared_sha256};
 });
 const summary=JSON.parse(read('outputs/leaf_recognition/shared_error_audit_20261014/summary.json').toString());
 return {schema:'leaflab_contact_details_v1',status:'complete',sources:[
  'outputs/leaf_recognition/shared_error_audit_20261014/summary.json','outputs/leaf_recognition/shared_error_audit_20261014/inline-sources.json','docs/research/FLOWERS102_RESEARCH_REVIEW.md'
 ].map(path=>({path,bytes:read(path).length,sha256:createHash('sha256').update(read(path)).digest('hex')})),
 tomato:{images:138,population:'exposed_development',classes:labels.map(id=>({id,images:summary.compact_full.by_class[id].available,compact_correct:summary.compact_full.by_class[id].correct,qwen43_correct:summary.qwen_full['43'].by_class[id].correct,qwen17_correct:summary.qwen_full['17'].by_class[id].correct,qwen29_correct:summary.qwen_full['29'].by_class[id].correct})),
  sources:[{id:'PlantVillage',images:119,qwen43_correct:107,compact_correct:118},{id:'PlantSeg',images:19,qwen43_correct:14,compact_correct:15}],
  audit:{schema:'leaflab_tomato_records_v1',status:'complete',population:'exposed_development',images:138,canonical_labels:[...labels],source:{path,bytes:47558,sha256:createHash('sha256').update(read(path)).digest('hex')},records},
  limitations:['Exposed development; different inputs.'],dino:{available:0,correct:null,accuracy:null,reason:'No matching predictions'}},
 fixed:{population:'canonical',images:6149,classes:102,class_direction:[['B-A',81,17,4],['C-A',83,15,4],['C-B',41,28,33],['C-D',36,33,33]].map(([contrast,improved,worsened,tied])=>({contrast,improved,worsened,tied})),limitation:'Descriptive means'}};
}


