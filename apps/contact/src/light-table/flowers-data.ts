/** Read-only display projection. Counts are retained evidence, never new fits. */
import {FIXED_CLASSES} from '../walk/fixed-classes';
import {validateStudies,type Arm,type Contrast,type SourcePin} from '../evidence/data';
import {loadTeachingCasePage,loadTeachingExport,validateTeachingExport,type TeachingCaseRow} from '../demo-experience/teaching-records';

export const FLOWERS_CONTRASTS=['b-a','c-a','c-b','c-d'] as const;
export type FlowersContrast=typeof FLOWERS_CONTRASTS[number];
export const FLOWERS_RECIPES:Record<Arm,{name:string;short:string;teaching:string}>={
 A:{name:'Ordinary distillation',short:'Global teaching',teaching:'One global teacher target supervises the final fused student answer, not each view.'},
 B:{name:'View-matched distillation',short:'View-matched teaching',teaching:'The teacher target matches the student view.'},
 C:{name:'View-matched + relative-view teaching',short:'Matched + relative',teaching:'View-matched targets plus a relative-view teaching term.'},
 D:{name:'View-matched + scrambled relative pairs',short:'Matched + scrambled pairs',teaching:'Matched-view targets retained; relative pairings scrambled.'},
};
export type FlowersClass={id:number;name:string;support:number;delta:number;corrections:number;regressions:number;
 seeds:Array<{seed:number;referenceCorrect:number;candidateCorrect:number;referenceRecall:number;candidateRecall:number;delta:number;corrections:number;regressions:number}>};
export type FlowersEffect={point:number;low:number;high:number;confidence:number;corrections:number;regressions:number;source:SourcePin};
export type FlowersSummary=Record<FlowersContrast,FlowersEffect>;
export type FlowersRecords={contrast:FlowersContrast;records:TeachingCaseRow[];sources:SourcePin[]};
type ReadOptions={signal?:AbortSignal;fetcher?:typeof fetch;timeoutMs?:number};
function require(ok:unknown):asserts ok{if(!ok)throw Error('This exact Flowers source could not be reconciled. No substitute evidence is displayed.');}

export function flowersClasses(contrast:FlowersContrast):FlowersClass[]{
 require(FLOWERS_CONTRASTS.includes(contrast));
 const key=contrast.toUpperCase() as Contrast,candidate=key[0] as Arm,reference=key[2] as Arm;
 return FIXED_CLASSES.populations.canonical.map(row=>{
  const paired=row.contrasts[key],seeds=FIXED_CLASSES.seeds.map((seed,i)=>{
   const referenceCorrect=row.arms[reference].correct[i],candidateCorrect=row.arms[candidate].correct[i];
   return {seed,referenceCorrect,candidateCorrect,referenceRecall:referenceCorrect/row.support*100,candidateRecall:candidateCorrect/row.support*100,
    delta:(candidateCorrect-referenceCorrect)/row.support*100,corrections:paired.corrections[i],regressions:paired.regressions[i]};
  });
  const corrections=seeds.reduce((n,s)=>n+s.corrections,0),regressions=seeds.reduce((n,s)=>n+s.regressions,0);
  return {id:row.id,name:FIXED_CLASSES.names[row.id],support:row.support,seeds,corrections,regressions,delta:(corrections-regressions)/(3*row.support)*100};
 });
}
export function flowersDirection(row:FlowersClass){return row.corrections>row.regressions?'Net gain':row.corrections<row.regressions?'Net loss':'No net change';}
export function flowersDirections(rows:FlowersClass[]){return {positive:rows.filter(r=>r.corrections>r.regressions).length,zero:rows.filter(r=>r.corrections===r.regressions).length,negative:rows.filter(r=>r.corrections<r.regressions).length};}
/** Whole-study macro recall: equal class weighting, then equal fitted-seed weighting. */
export function flowersStudy(contrast:FlowersContrast){
 const rows=flowersClasses(contrast),referenceArm=contrast[2].toUpperCase() as Arm,candidateArm=contrast[0].toUpperCase() as Arm;
 const referenceRecall=rows.reduce((n,row)=>n+row.seeds.reduce((total,seed)=>total+seed.referenceRecall,0)/3,0)/102;
 const candidateRecall=rows.reduce((n,row)=>n+row.seeds.reduce((total,seed)=>total+seed.candidateRecall,0)/3,0)/102;
 return {referenceArm,candidateArm,referenceRecipe:FLOWERS_RECIPES[referenceArm],candidateRecipe:FLOWERS_RECIPES[candidateArm],
  referenceRecall,candidateRecall,delta:candidateRecall-referenceRecall,classes:102,photographs:rows.reduce((n,row)=>n+row.support,0),seeds:[...FIXED_CLASSES.seeds],
  corrections:rows.reduce((n,row)=>n+row.corrections,0),regressions:rows.reduce((n,row)=>n+row.regressions,0),directions:flowersDirections(rows)};
}
/** One symmetric magnitude scale across all 102 classes and all four contrasts. */
export const FLOWERS_CLASS_LIMIT=Math.ceil(Math.max(...FLOWERS_CONTRASTS.flatMap(c=>flowersClasses(c).map(r=>Math.abs(r.delta))))/5)*5;
export const FLOWERS_SEED_LIMIT=Math.ceil(Math.max(...FLOWERS_CONTRASTS.flatMap(c=>flowersClasses(c).flatMap(r=>r.seeds.map(s=>Math.abs(s.delta)))))/5)*5;
export const FLOWERS_CLASS_SOURCE=FIXED_CLASSES.source.path+' · SHA-256 '+FIXED_CLASSES.source.sha256;

export function flowersSummary(raw:unknown):FlowersSummary{
 const envelope=validateStudies(raw),population=envelope.register.studies[1].populations.canonical;
 return Object.fromEntries(FLOWERS_CONTRASTS.map(contrast=>{
  const rows=flowersClasses(contrast),study=flowersStudy(contrast),source=population.contrasts[contrast.toUpperCase() as Contrast],interval=source.macro_interval;
  const macro=rows.reduce((n,r)=>n+r.delta,0)/102,corrections=rows.reduce((n,r)=>n+r.corrections,0),regressions=rows.reduce((n,r)=>n+r.regressions,0);
  require(Math.abs(macro-interval.point*100)<1e-9&&corrections===source.seed_photo_totals.corrections&&regressions===source.seed_photo_totals.regressions);
  require(Math.abs(study.referenceRecall-population.arms[study.referenceArm].macro_recall.mean*100)<1e-9
   &&Math.abs(study.candidateRecall-population.arms[study.candidateArm].macro_recall.mean*100)<1e-9&&Math.abs(study.delta-interval.point*100)<1e-9);
  return [contrast,{point:interval.point*100,low:interval.bounds[0]*100,high:interval.bounds[1]*100,confidence:interval.confidence,corrections,regressions,source:envelope.source}];
 })) as FlowersSummary;
}

export function flowersRecords(contrast:FlowersContrast,correctionRaw:unknown,regressionRaw:unknown):FlowersRecords{
 const classes=flowersClasses(contrast),totals={correction:classes.reduce((n,r)=>n+r.corrections,0),regression:classes.reduce((n,r)=>n+r.regressions,0)};
 const records:TeachingCaseRow[]=[],sources:SourcePin[][]=[];
 for(const [outcome,raw] of [['correction',correctionRaw],['regression',regressionRaw]] as const){
  const query=new URLSearchParams({case_outcome:outcome,case_seed:'all',case_page:'0'});
  const admitted=validateTeachingExport(raw,contrast,query,totals[outcome]);
  records.push(...admitted.records);sources.push(admitted.sources);
 }
 require(JSON.stringify(sources[0])===JSON.stringify(sources[1])&&new Set(records.map(r=>r.id)).size===records.length);
 for(const row of classes)for(const seed of row.seeds){
  const matching=records.filter(r=>r.reference_class===row.id&&r.seed===seed.seed);
  require(matching.filter(r=>r.outcome==='correction').length===seed.corrections&&matching.filter(r=>r.outcome==='regression').length===seed.regressions);
 }
 return {contrast,records:records.sort((a,b)=>a.seed-b.seed||a.image_id-b.image_id),sources:sources[0]};
}

export async function loadFlowersSummary({signal,fetcher=fetch,timeoutMs=15000}:ReadOptions={}):Promise<FlowersSummary>{
 if(signal?.aborted)throw new DOMException('Saved read aborted.','AbortError');
 const controller=new AbortController();let rejectCancelled!:(error:Error)=>void;
 const cancelled=new Promise<never>((_,reject)=>{rejectCancelled=reject;});
 const abort=()=>{rejectCancelled(new DOMException('Saved read aborted.','AbortError'));controller.abort();};
 signal?.addEventListener('abort',abort,{once:true});
 const timer=setTimeout(()=>{rejectCancelled(Error('The exact saved Flowers source timed out.'));controller.abort();},timeoutMs);
 try{
  return await Promise.race([(async()=>{
   const response=await fetcher('/api/completed-studies',{method:'GET',credentials:'same-origin',signal:controller.signal,headers:{Accept:'application/json'}});
   require(response.ok);const text=await response.text();require(text.length<=2*1024*1024&&new TextEncoder().encode(text).length<=2*1024*1024);
   return flowersSummary(JSON.parse(text));
  })(),cancelled]);
 }finally{clearTimeout(timer);signal?.removeEventListener('abort',abort);controller.abort();}
}
export async function loadFlowersRecords(contrast:FlowersContrast,options:ReadOptions={}):Promise<FlowersRecords>{
 const exports=await Promise.all((['correction','regression'] as const).map(async outcome=>{
  const query=new URLSearchParams({case_outcome:outcome,case_seed:'all',case_page:'0'});
  const page=await loadTeachingCasePage(contrast,query,options);
  return (await loadTeachingExport(contrast,query,page.total_selected,options)).data;
 }));
 return flowersRecords(contrast,exports[0],exports[1]);
}
