// Descriptive arithmetic over retained counts. No inference, fitting or tuning.
import {output,rank} from './lab.mjs';
const check=(ok,message)=>{if(!ok)throw new Error(message);};
function scope(data,ids,seed){
 check(Array.isArray(ids),'Select explicit class IDs');
 const selected=[...new Set(ids)].sort((a,b)=>a-b);
 check(selected.every(id=>Number.isInteger(id)&&id>=0&&data.classes[id]?.id===id),'Unknown class');
 const seeds=seed==='all'?[...data.seeds]:[seed];
 check(seeds.length>0&&seeds.every(s=>data.seeds.includes(s)),'Unknown fitted seed');
 return {selected,seeds};
}
export function cohort(data,ids,seed='all'){
 const {selected,seeds}=scope(data,ids,seed);
 const x={empty:!selected.length,ids:selected,seeds,classCount:selected.length,photos:0,decisions:0,correct:{A:0,B:0},macro:{A:null,B:null},difference:null,corrections:0,regressions:0,bothCorrect:0,bothWrong:0};
 if(!selected.length)return x;
 const sums={A:0,B:0};
 for(const id of selected){
  const c=data.classes[id];x.photos+=c.support;
  for(const s of seeds){
   const fit=c.fits[s];
   for(const key of ['A','B']){x.correct[key]+=fit[key].correct;sums[key]+=fit[key].correct/c.support;}
   x.corrections+=fit.corrections;x.regressions+=fit.regressions;
  }
 }
 x.decisions=x.photos*seeds.length;
 for(const key of ['A','B'])x.macro[key]=sums[key]/(selected.length*seeds.length);
 x.difference=x.macro.B-x.macro.A;
 x.bothCorrect=x.correct.A-x.regressions;
 x.bothWrong=x.decisions-x.bothCorrect-x.corrections-x.regressions;
 check(x.bothCorrect>=0&&x.bothWrong>=0&&x.correct.B-x.correct.A===x.corrections-x.regressions,'Paired outcomes disagree with retained counts');
 return x;
}
export function confusions(data,classId,seed='all',limit=4){
 const {seeds}=scope(data,[classId],seed),c=data.classes[classId];
 check(Number.isInteger(limit)&&limit>0,'Positive destination limit');
 return Object.fromEntries(['A','B'].map(key=>{
  const counts=Array.from({length:102},(_,id)=>seeds.reduce((sum,s)=>sum+c.fits[s][key].confusion[id],0));
  const correct=counts[classId],total=counts.reduce((a,b)=>a+b,0),errors=total-correct;
  const all=counts.map((count,id)=>({id,count})).filter(r=>r.id!==classId&&r.count>0).sort((a,b)=>b.count-a.count||a.id-b.id);
  const destinations=all.slice(0,limit),other=errors-destinations.reduce((n,r)=>n+r.count,0);
  return [key,{total,correct,errors,destinations,other}];
 }));
}
export function changedCases(records,ids,seed='all',outcome='all'){
 check(['all','correction','regression'].includes(outcome),'Unknown paired outcome');
 check(seed==='all'||[17,29,43].includes(seed),'Unknown fitted seed');
 const selected=new Set(ids);
 return records.filter(r=>selected.has(r.reference_class)&&(seed==='all'||r.seed===seed)&&(outcome==='all'||r.outcome===outcome))
  .sort((a,b)=>a.seed-b.seed||a.image_id-b.image_id);
}
export function wall(contexts,weight){
 check(contexts.length===2&&contexts[0].id!==contexts[1].id,'Two distinct bound photographs are required');
 return contexts.map(c=>({caseId:c.id,reference:c.reference.class_id,models:Object.fromEntries(['A','B'].map(key=>{
  const result=output(c.models[key],weight),[top,second]=rank(result.values);
  return [key,{mode:result.mode,winner:top.id,score:top.score,runner_up:second,lead_pp:(top.score-second.score)*100,reference_match:top.id===c.reference.class_id,values:result.values}];
 }))}));
}
export function appendSnapshot(records,snapshot){
 check(records.length<4,'Four challenges already saved. Remove one before saving another.');
 check(['wall','lens'].includes(snapshot.kind),'Unknown challenge type');
 return [...records,structuredClone(snapshot)];
}
export function challengeSession(pins,current=null){
 return structuredClone({schema:'leaflab.extended-playground.session.v1',native_execution:false,training_execution:false,saved_challenges:pins,current,
  current_unavailable:current?null:'Current tool unavailable; prior saved challenges are preserved.',
  limitations:['What-if branch arithmetic is not a trained or evaluated model.','Class subsets are post-hoc descriptions of retained test records.','Training reference photographs are not missing test-case images.','Repeated fitted runs are not additional independent photographs.']});
}
export function classSelection(ids,id,combine=false){
 check(Number.isInteger(id)&&id>=0&&id<102,'Unknown selected class');
 const selected=combine?(ids.includes(id)?ids.filter(i=>i!==id):[...ids,id]):[id];
 const next=[...new Set(selected)].sort((a,b)=>a-b);
 return {ids:next,focus:next.includes(id)?id:next[0]??id};
}
