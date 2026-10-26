// Descriptive saved Calibration exploration only. Never changes a stored policy.
export function coverageTable(report,percent){
 if(!Number.isFinite(percent)||percent<=0||percent>100)throw Error('Coverage must be 1–100%.');
 const rows=(report?.items||[]).filter(r=>r.role==='calibration');
 if(!rows.length)return [];
 const names=['confidence',...Object.keys(rows[0].conditions||{})];
 return names.map(condition=>{
  const scored=rows.map(r=>({correct:r.correct,score:condition==='confidence'?r.confidence_review_score:r.conditions?.[condition]?.error_score}));
  if(scored.some(r=>typeof r.correct!=='boolean'||!Number.isFinite(r.score)||r.score<0||r.score>1))throw Error('Complete bounded saved scores required.');
  const threshold=scored.map(r=>r.score).sort((a,b)=>a-b)[Math.ceil(percent*rows.length/100)-1];
  const accepted=scored.filter(r=>r.score<=threshold),errors=accepted.filter(r=>!r.correct).length;
  return {condition,total:rows.length,accepted:accepted.length,review:rows.length-accepted.length,
   errors,correctRetained:accepted.length-errors,coverage:accepted.length/rows.length,threshold};
 });
}
