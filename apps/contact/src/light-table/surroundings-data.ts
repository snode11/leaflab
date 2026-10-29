/** Saved-only metadata and finite presentation motion; no model execution. */
import {CONTEXT_CONDITIONS,contextTrialRows,loadContextTrial,requireContextTrial,type ContextCondition,type ContextCase,type ContextPreservedRegion,type ContextTrialData} from '../context-trial';

export type SurroundingsSelection={caseId:string;variant:ContextCondition;outlineVisible:boolean};
export const DEFAULT_SURROUNDINGS:SurroundingsSelection={caseId:'01',variant:'dark',outlineVisible:true};
export const SURROUNDINGS_NAMES={original:'Original',light:'Light',dark:'Dark'} as const;
export type SurroundingsData=Omit<ContextTrialData,'cases'>&{cases:Array<ContextCase&{preserved_region:ContextPreservedRegion}>};
const unavailable=()=>new Error('Saved surroundings unavailable. No live result or substitute evidence was used.');

export function requireSurroundingsSelection(raw:unknown):SurroundingsSelection{
 const value=raw as SurroundingsSelection;
 if(!value||typeof value!=='object'||Array.isArray(value)||Object.keys(value).length!==3||
  !/^(?:0[1-9]|1[0-2])$/.test(value.caseId)||typeof value.caseId!=='string'||
  !CONTEXT_CONDITIONS.includes(value.variant)||typeof value.outlineVisible!=='boolean')throw unavailable();
 return value;
}
export function requireSurroundingsData(raw:unknown):SurroundingsData{
 const value=requireContextTrial(raw);
 if(!value.cases.every(item=>item.preserved_region))throw unavailable();
 return value as SurroundingsData;
}
export function surroundingsReading(value:SurroundingsData,raw:SurroundingsSelection){
 const selection=requireSurroundingsSelection(raw),item=value.cases.find(c=>c.id===selection.caseId);
 if(!item)throw unavailable();
 const input=item.conditions[selection.variant],original=item.conditions.original;
 const index=value.classes.findIndex(c=>c.id===original.predicted_label);
 const originalScore=original.probabilities[index],currentScore=input.probabilities[index];
 return {item,input,rows:contextTrialRows(value,{caseId:item.id,background:selection.variant}),
  predictedLabel:value.classes.find(c=>c.id===input.predicted_label)!.display_name,
  originalLabel:value.classes[index].display_name,originalScore,currentScore,
  sameLabel:input.predicted_label===original.predicted_label,deltaPP:(currentScore-originalScore)*100};
}
export function surroundingsNeighbour(caseId:string,key:string):string|undefined{
 const index=Number(caseId)-1;
 if(key==='Home')return '01';if(key==='End')return '12';
 if(key==='ArrowLeft'||key==='ArrowRight')return String((index+(key==='ArrowLeft'?11:1))%12+1).padStart(2,'0');
}
/** Every retained photograph, in source order; no winner sorting or effect filter. */
export function surroundingsOverview(value:SurroundingsData){
 const rows=value.cases.map(item=>{
  const index=value.classes.findIndex(c=>c.id===item.conditions.original.predicted_label),originalScore=item.conditions.original.probabilities[index];
  return {caseId:item.id,originalLabel:value.classes[index].display_name,
   changes:(['light','dark'] as const).map(variant=>({variant,originalScore,currentScore:item.conditions[variant].probabilities[index],
    deltaPP:(item.conditions[variant].probabilities[index]-originalScore)*100,inputSha256:item.conditions[variant].input_sha256}))};
 });
 const extent=Math.max(...rows.flatMap(row=>row.changes.map(c=>Math.abs(c.deltaPP))))||1;
 return {rows,extent,domain:[-extent,extent] as [number,number]};
}
export function surroundingsDeltaPosition(deltaPP:number,extent:number){return 80+80*deltaPP/extent;}
export const surroundingsPercent=(score:number)=>(score*100).toFixed(4)+'%';
export function surroundingsDelta(delta:number){
 // A genuinely tiny nonzero change must not be described as an exact zero.
 const text=delta!==0&&Math.abs(delta)<.00005?delta.toExponential(2):(Object.is(delta,-0)?0:delta).toFixed(4);
 return (delta>0?'+':'')+text+' pp';
}
export function surroundingsObservation(value:SurroundingsData,selection:SurroundingsSelection){
 const r=surroundingsReading(value,selection),name=SURROUNDINGS_NAMES[selection.variant];
 return {title:'Case '+selection.caseId+' · '+name+' surroundings',
  detail:(selection.variant==='original'?'Reference input only. Saved '+r.predictedLabel+' score: '+surroundingsPercent(r.originalScore)+' on Original.':'Saved '+r.predictedLabel+' label '+(r.sameLabel?'stays the same':'changes')+'. '+r.originalLabel+' score: '+surroundingsPercent(r.originalScore)+' original → '+surroundingsPercent(r.currentScore)+' '+name+' ('+surroundingsDelta(r.deltaPP)+').')+' Approximate outline '+(selection.outlineVisible?'shown.':'hidden.'),
  source:'saved:context-trial/'+selection.caseId+'/'+selection.variant+';input='+r.input.input_sha256+';scores='+value.source.scores_sha256+';outline='+value.source.outlines_sha256};
}

/** The existing admitted GET is bounded even when a transport ignores abort. */
export async function loadSurroundings(fetcher:typeof fetch=fetch,signal?:AbortSignal,timeoutMs=8000):Promise<SurroundingsData>{
 if(signal?.aborted)throw unavailable();
 const controller=new AbortController();let stop:()=>void=()=>{};
 const stopped=new Promise<never>((_,reject)=>{stop=()=>{controller.abort();reject(unavailable());};});
 const timer=setTimeout(stop,timeoutMs);signal?.addEventListener('abort',stop,{once:true});
 try{return await Promise.race([loadContextTrial(fetcher,controller.signal).then(requireSurroundingsData),stopped]);}
 catch{throw unavailable();}
 finally{clearTimeout(timer);signal?.removeEventListener('abort',stop);}
}

/** Only the real image's reveal is animated; scores and ROI geometry are not. */
export function startSurroundingsWipe(image:Pick<HTMLElement,'animate'>|null,reducedMotion:boolean,onFinish:()=>void=()=>{}){
 let active=true,animation:Animation|undefined;
 const finish=()=>{if(!active)return;active=false;animation?.cancel();onFinish();};
 if(reducedMotion||typeof image?.animate!=='function'){finish();return()=>{};}
 try{
  animation=image.animate([{clipPath:'inset(0 100% 0 0)'},{clipPath:'inset(0 0% 0 0)'}],{duration:520,iterations:1,easing:'cubic-bezier(.22,.61,.36,1)'});
  animation.addEventListener('finish',finish,{once:true});
 }catch{finish();}
 return()=>{if(active){active=false;animation?.cancel();}};
}
