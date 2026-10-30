// Pure retained-score arithmetic. No model, input perturbation or training.
const check=(ok,message)=>{if(!ok)throw new Error(message);};
export const ownsBenchEscape=(key,expanded,hasOpenDialog)=>key==='Escape'&&Boolean(expanded)&&!hasOpenDialog;
export function validVector(values){
  return Array.isArray(values)&&values.length===102&&values.every(v=>Number.isFinite(v)&&v>=0&&v<=1)&&Math.abs(values.reduce((a,b)=>a+b,0)-1)<1e-5;
}
export function mix(whole,detail,weight){
  check(validVector(whole)&&validVector(detail),'Two normalized102-class vectors are required');
  check(typeof weight==='number'&&Number.isFinite(weight)&&weight>=0&&weight<=1,'Whole weight must be0–1');
  return whole.map((v,i)=>weight*v+(1-weight)*detail[i]);
}
export function rank(values){
  check(validVector(values),'A normalized102-class vector is required');
  return values.map((score,id)=>({score,id})).sort((a,b)=>b.score-a.score||a.id-b.id);
}
export function output(model,weight){
  const b=model?.branches,p=model?.prediction?.probabilities;
  check(validVector(p),'A recorded final vector is required');
  const half=mix(b?.overview_probabilities,b?.detail_probabilities,.5);
  check(half.every((v,i)=>Math.abs(v-p[i])<1e-6),'Final vector must be recorded half-plus-half');
  return {mode:weight===.5?'recorded':'counterfactual',values:weight===.5?[...p]:mix(b.overview_probabilities,b.detail_probabilities,weight)};
}
export function winnerRegions(whole,detail){
  mix(whole,detail,.5);
  const slopes=whole.map((v,i)=>v-detail[i]),edges=[0,1];
  for(let i=0;i<102;i++)for(let j=i+1;j<102;j++){
    const denominator=slopes[i]-slopes[j];
    if(denominator===0)continue;
    const point=(detail[j]-detail[i])/denominator;
    if(point>0&&point<1)edges.push(point);
  }
  edges.sort((a,b)=>a-b);
  const distinct=edges.filter((v,i)=>i===0||v-edges[i-1]>1e-12),regions=[];
  for(let i=0;i<distinct.length-1;i++){
    const start=distinct[i],end=distinct[i+1],weight=(start+end)/2;
    let id=0,best=-Infinity;
    for(let c=0;c<102;c++){
      const score=detail[c]+weight*slopes[c];
      if(score>best){best=score;id=c;}
    }
    const last=regions.at(-1);
    if(last?.id===id)last.end=end;else regions.push({start,end,id});
  }
  return regions;
}
export function nextTurn(whole,detail,weight,direction){
  check(direction===1||direction===-1,'Direction must be left or right');
  const current=rank(mix(whole,detail,weight))[0].id;
  const regions=winnerRegions(whole,detail);
  const ordered=direction===1?regions:[...regions].reverse();
  const candidate=ordered.find(r=>r.id!==current&&(direction===1?r.end>weight+1e-12:r.start<weight-1e-12));
  if(!candidate)return null;
  const boundary=direction===1?Math.max(candidate.start,weight):Math.min(candidate.end,weight);
  const gap=direction===1?candidate.end-boundary:boundary-candidate.start;
  const offset=Math.min(.00025,gap/2);
  return {boundary,weight:boundary+direction*offset,from:current,to:candidate.id};
}
export function captureBounds(width,height){
  check(Number.isInteger(width)&&Number.isInteger(height)&&width>0&&height>0,'Positive integer image dimensions are required');
  return [[0,0,width,height],...Array.from({length:9},(_,i)=>{
    const r=Math.floor(i/3),c=i%3;
    return [Math.floor(c*width/4),Math.floor(r*height/4),Math.ceil((c+2)*width/4),Math.ceil((r+2)*height/4)];
  })];
}
export function normalizedBounds(bounds,width,height){
  check(Array.isArray(bounds)&&bounds.length===4&&bounds.every(Number.isFinite),'Four image coordinates are required');
  check(width>0&&height>0&&bounds[0]>=0&&bounds[1]>=0&&bounds[2]<=width&&bounds[3]<=height&&bounds[2]>bounds[0]&&bounds[3]>bounds[1],'Bounds must be inside the original');
  return {left:bounds[0]/width,top:bounds[1]/height,width:(bounds[2]-bounds[0])/width,height:(bounds[3]-bounds[1])/height};
}
export function observation(context,weight,selectedCapture=0){
  check(typeof context.id==='string'&&/^[a-f0-9]{64}$/.test(context.inputSha256)&&/^[a-f0-9]{64}$/.test(context.receiptSha256)&&/^[a-f0-9]{32}$/.test(context.requestId),'Bound photo/request/receipt identities are required');
  check(Number.isInteger(selectedCapture)&&selectedCapture>=0&&selectedCapture<10,'Capture outside the ten recorded inputs');
  const models=Object.fromEntries(['A','B'].map(key=>{
    const values=output(context.models[key],weight).values,winner=rank(values)[0].id;
    return [key,{winner,values,reference_match:context.reference?winner===context.reference.class_id:null}];
  }));
  return {schema:'leaflab.decision-playground.observation.v1',case_id:context.id,input_sha256:context.inputSha256,
    receipt_sha256:context.receiptSha256,request_id:context.requestId,mode:weight===.5?'recorded':'counterfactual',
    whole_weight:weight,detail_weight:1-weight,selected_capture:selectedCapture,native_execution:false,
    checkpoint_pins:Object.fromEntries(['A','B'].map(key=>[key,context.models[key].model||null])),models,
    limitations:['Arithmetic on previously recorded branch vectors; no model or training executed.',
      'Custom mixtures are not trained, validated or promoted model results.',
      'The selected capture has no individual prediction; detail output pools all nine.',
      'Two intentionally selected photographs are not a representative accuracy sample.']};
}
