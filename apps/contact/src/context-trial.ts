/** Read-only projection of the completed A-069 comparison; never a live request. */
export const CONTEXT_TRIAL_PATH='/tomato/context-trial';
export const CONTEXT_LABELS=['early_blight','late_blight','leaf_mold'] as const;
export const CONTEXT_CONDITIONS=['original','light','dark'] as const;
export type ContextCondition=typeof CONTEXT_CONDITIONS[number];
type Label=typeof CONTEXT_LABELS[number];
const names=['Early blight','Late blight','Leaf mold'];
const frozenModel={
 id:'tomato_compact:cross_source:20260926',checkpoint_sha256:'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad',
 source_sha256:'100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f',preprocessing_id:'leaf_cross_source_ten224_v1',
 class_map_sha256:'9863dd79de64b332b7791d192f6fec5c644fb6dbeba06c8d1476b7b2b2c4f749',arm:'cross_source',primary_seed:20260926,
 checkpoint_receipt_sha256:'c81c32c284dbcba3999aa82e55f816cf9adf8103ca0489ab7d7a49f98da91f7b',selection_sha256:'75e573d1d69b7f04109823abc720775e16492b517b111e073da081a2ba364c08',
};
export interface ContextInput {image_url:string;predicted_label:Label;probabilities:number[];input_sha256:string}
export interface ContextPreservedRegion {width:256;height:256;polygon:Array<[number,number]>;original_sha256:string;reviewed:true;approximate:true}
export interface ContextCase {id:string;image_id:string;label_id:Label;display_name:string;group_id:string;split:string;conditions:Record<ContextCondition,ContextInput>;preserved_region?:ContextPreservedRegion}
export interface ContextTrialData {
 schema:'leaflab_context_demo_v1';status:'complete';origin:'saved';live_inference:false;default_case_id:'05';
 classes:Array<{id:Label;display_name:string}>;conditions:Array<{id:ContextCondition;label:string;background_rgb:number[]|null}>;cases:ContextCase[];
 summary:{photos:number;model_calls:number;elapsed_seconds:number;correct_by_condition:Record<ContextCondition,number>;label_flips:number};
 model:typeof frozenModel;source:{result_path:string;cohort_sha256:string;outlines_sha256:string;scores_sha256:string;summary_sha256:string};
 limitations:string[];exports:{csv:string;json:string};
}
const unavailable=()=>new Error('Saved Context Trial is unavailable. No live result or substitute data was used.');
const record=(value:unknown)=>Boolean(value&&typeof value==='object'&&!Array.isArray(value));
const hash=(value:unknown)=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
const text=(value:unknown)=>typeof value==='string'&&value.length>0&&value.length<=500&&!/[\x00-\x1f\x7f]/.test(value);
const safeId=(value:unknown)=>typeof value==='string'&&/^[a-zA-Z0-9:_-]{1,200}$/.test(value);
const caseId=(value:string)=>/^(?:0[1-9]|1[0-2])$/.test(value);
function check(condition:unknown):asserts condition {if(!condition)throw unavailable();}
export function requireContextTrial(raw:unknown):ContextTrialData {
 const v=raw as ContextTrialData;
 check(record(v)&&v.schema==='leaflab_context_demo_v1'&&v.status==='complete'&&v.origin==='saved'&&v.live_inference===false&&v.default_case_id==='05');
 check(Array.isArray(v.classes)&&v.classes.length===3&&v.classes.every((c,i)=>c?.id===CONTEXT_LABELS[i]&&c.display_name===names[i]));
 const backgrounds=[null,[128,128,128],[32,32,32]],conditionNames=['Original','Light gray','Dark gray'];
 check(Array.isArray(v.conditions)&&v.conditions.length===3&&v.conditions.every((c,i)=>c?.id===CONTEXT_CONDITIONS[i]&&c.label===conditionNames[i]&&JSON.stringify(c.background_rgb)===JSON.stringify(backgrounds[i])));
 check(record(v.model)&&Object.entries(frozenModel).every(([key,value])=>v.model[key as keyof typeof frozenModel]===value));
 check(record(v.source)&&v.source.result_path==='outputs/context_trial/20261023/run12'&&[v.source.cohort_sha256,v.source.outlines_sha256,v.source.scores_sha256,v.source.summary_sha256].every(hash));
 check(Array.isArray(v.limitations)&&v.limitations.length===3&&v.limitations.every(text));
 check(v.exports?.csv==='/api/context-trial/export?format=csv'&&v.exports.json==='/api/context-trial/export?format=json');
 check(Array.isArray(v.cases)&&v.cases.length===12);
 const images=new Set<string>(),groups=new Set<string>(),correct={original:0,light:0,dark:0};let flips=0;
 v.cases.forEach((item,i)=>{
  check(record(item)&&item.id===String(i+1).padStart(2,'0')&&safeId(item.image_id)&&safeId(item.group_id)&&text(item.split));
  check(!images.has(item.image_id)&&!groups.has(item.group_id));images.add(item.image_id);groups.add(item.group_id);
  const reference=CONTEXT_LABELS.indexOf(item.label_id);check(reference>=0&&item.display_name===names[reference]);
  if(item.preserved_region!==undefined){
   const roi=item.preserved_region;
   check(record(roi)&&roi.width===256&&roi.height===256&&roi.reviewed===true&&roi.approximate===true&&hash(roi.original_sha256));
   check(Array.isArray(roi.polygon)&&roi.polygon.length>=3&&roi.polygon.length<=2048&&roi.polygon.every(p=>Array.isArray(p)&&p.length===2&&p.every(n=>Number.isInteger(n)&&n>=0&&n<256)));
   check(new Set(roi.polygon.map(p=>p.join(','))).size>=3);
   check(roi.polygon.reduce((area,p,i)=>{const q=roi.polygon[(i+1)%roi.polygon.length];return area+p[0]*q[1]-q[0]*p[1];},0)!==0);
  }
  check(record(item.conditions)&&Object.keys(item.conditions).length===3);
  for(const condition of CONTEXT_CONDITIONS){
   const input=item.conditions[condition],scores=input?.probabilities;
   check(record(input)&&input.image_url===`/api/context-trial/images/${item.id}/${condition}.png`&&hash(input.input_sha256));
   check(Array.isArray(scores)&&scores.length===3&&scores.every(p=>typeof p==='number'&&Number.isFinite(p)&&p>=0&&p<=1)&&Math.abs(scores.reduce((a,b)=>a+b,0)-1)<1e-5);
   const winner=scores.reduce((best,p,index)=>p>scores[best]?index:best,0);check(input.predicted_label===CONTEXT_LABELS[winner]);
   if(input.predicted_label===item.label_id)correct[condition]++;
   if(condition!=='original'&&input.predicted_label!==item.conditions.original?.predicted_label)flips++;
  }
 });
 check(CONTEXT_LABELS.every(label=>v.cases.filter(item=>item.label_id===label).length===4));
 check(record(v.summary)&&v.summary.photos===12&&v.summary.model_calls===36&&typeof v.summary.elapsed_seconds==='number'&&Number.isFinite(v.summary.elapsed_seconds)&&v.summary.elapsed_seconds>=0);
 check(record(v.summary.correct_by_condition)&&CONTEXT_CONDITIONS.every(c=>v.summary.correct_by_condition[c]===correct[c])&&v.summary.label_flips===flips);
 return v;
}
export async function loadContextTrial(fetcher:typeof fetch=fetch,signal?:AbortSignal):Promise<ContextTrialData>{
 try{
  const response=await fetcher('/api/context-trial',{method:'GET',credentials:'same-origin',headers:{Accept:'application/json'},signal});
  if(!response.ok)throw unavailable();const text=await response.text();if(text.length>256*1024)throw unavailable();
  return requireContextTrial(JSON.parse(text));
 }catch{throw unavailable();}
}
export function contextTrialSelection(query:URLSearchParams){
 const requested=query.get('case')??'05',raw=query.get('background')??'original';
 const validCase=caseId(requested),validBackground=CONTEXT_CONDITIONS.includes(raw as ContextCondition);
 return {caseId:validCase?requested:'05',background:(validBackground?raw:'original') as ContextCondition,notice:validCase&&validBackground?'':'Unknown Context Trial selection reset to the recorded highlight and valid background.'};
}
export function contextTrialPath(id:string,background:ContextCondition){
 check(caseId(id)&&CONTEXT_CONDITIONS.includes(background));return CONTEXT_TRIAL_PATH+'?case='+id+'&background='+background;
}
export function contextTrialRows(value:ContextTrialData,selection:{caseId:string;background:ContextCondition}){
 const item=value.cases.find(c=>c.id===selection.caseId);check(item);
 return value.classes.map((label,i)=>({id:label.id,label:label.display_name,original:item.conditions.original.probabilities[i],value:item.conditions[selection.background].probabilities[i],deltaPP:(item.conditions[selection.background].probabilities[i]-item.conditions.original.probabilities[i])*100}));
}
