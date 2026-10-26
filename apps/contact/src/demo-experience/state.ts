import type {TomatoAudit,TomatoRecord} from '../evidence/tomato';
import type {NavigationOptions} from '../types';
import type {ControlIdentity} from '../navigation';
import type {InspectionDisplay,Task,LiveSession} from '../live';
import {specimenDisplay} from '../studio/specimen-display';
import type {HeldClaimSelection} from '../claim-test/question-selection';
import type {HeldSourceReport} from '../walk/source-selection';
export type StudioPosition={top:number;documentScroll?:{top:number;left:number};focus?:ControlIdentity;details?:boolean[];scrolls?:Array<{top:number;left:number}>;keyedDetails?:Record<string,boolean>;keyedScrolls?:Record<string,{top:number;left:number}>};
export type StudioReturnFrame={path:string;position?:StudioPosition};
/** A bounded, session-only UI stack. It holds no image/result/model authority. */
export function studioReturns(previous:readonly StudioReturnFrame[],from:StudioReturnFrame,to:string,options:NavigationOptions={}):StudioReturnFrame[]{
 if(options.leaveDepth)return [];
 if(options.restore)return previous.at(-1)?.path===to?previous.slice(0,-1):[...previous];
 if(options.depth)return [...previous.slice(-15),from];
 return [...previous];
}
export interface ResearchCallers {flowersTeaching:string;adaptiveTeaching:string;bridgeAdaptive:string;depthActive:boolean}
export type HeldInspection={command:string;task:Task;sha256:string;modelId?:string;viewIndex?:number;classIndex?:number;display?:InspectionDisplay};
export type HeldSpecimen={task:Task;sha256:string;fit:boolean;zoom:number};
export type HeldCropInspection={command:string;imageId:string;sha256:string;inputSha256:string;modelId:string;viewIndex:number;classIndex?:number;referenceRevealed:boolean};
export type QuestionHold={path:string;label:string;position:StudioPosition;frames:StudioReturnFrame[];callers:ResearchCallers;inspection?:HeldInspection;specimen?:HeldSpecimen;crop?:HeldCropInspection;claim?:HeldClaimSelection;sourceReport?:HeldSourceReport};
/** UI history metadata only; never a result, source or model authority. */
export type StudioHistorySnapshot={path:string;frames:StudioReturnFrame[];callers:ResearchCallers;position?:StudioPosition;questionHold?:QuestionHold;presentationEpoch?:number};
export function captureQuestionHold(previous:QuestionHold|undefined,from:StudioHistorySnapshot&{label:string;position:StudioPosition;inspection?:HeldInspection;specimen?:HeldSpecimen;crop?:HeldCropInspection;claim?:HeldClaimSelection;sourceReport?:HeldSourceReport}):QuestionHold{
 if(previous)return previous;
 return {path:from.path,label:from.label,position:from.position,frames:from.frames.slice(-16),callers:{...from.callers},inspection:from.inspection?{...from.inspection,display:from.inspection.display?{...from.inspection.display}:undefined}:undefined,specimen:from.specimen?{...from.specimen}:undefined,crop:from.crop?{...from.crop}:undefined,claim:from.claim?{...from.claim}:undefined,sourceReport:from.sourceReport?{...from.sourceReport}:undefined};
}
export function rejoinQuestion(snapshot:StudioHistorySnapshot):StudioHistorySnapshot{
 const hold=snapshot.questionHold;if(!hold)return snapshot;
 return {...snapshot,path:hold.path,frames:hold.frames.slice(-16),callers:{...hold.callers,depthActive:hold.frames.length>0},position:hold.position,questionHold:undefined};
}
/** Presentation only: no session/input/result/job object is accepted or mutated. */
export function restartPresentation(snapshot:StudioHistorySnapshot):StudioHistorySnapshot{
 return {path:'/tomato/live',frames:[],callers:{...snapshot.callers,depthActive:false},questionHold:undefined,position:undefined,presentationEpoch:(snapshot.presentationEpoch||0)+1};
}
export function captureQuestionSelection(session:LiveSession,path:string):Pick<QuestionHold,'inspection'|'specimen'>{
 const route=path.split('?')[0],match=/^\/(tomato|flowers)\/live(?:\/jobs\/([a-f0-9]{32})(?:\/inputs)?)?$/.exec(route);if(!match)return {};
 const task=match[1] as Task,attempt=match[2]?session.snapshot.attempts.find(item=>item.command===match[2]&&item.task===task):undefined;
 const image=match[2]?attempt?.image:session.snapshot.task===task?session.snapshot.image:session.snapshot.pending?.[task];
 return {inspection:attempt?.result?{command:attempt.command,task,sha256:attempt.sha256,modelId:attempt.result.model.id,viewIndex:attempt.result.views.length?attempt.viewIndex??0:undefined,classIndex:attempt.classIndex??attempt.result.prediction.class_id,display:{fit:true,zoom:1,bounds:true,branches:false,scores:false,...attempt.display}}:undefined,specimen:image?{task,sha256:image.sha256,...specimenDisplay(session).get(image)}:undefined};
}
/** Restore display controls only after matching the still-admitted object. No job status/raw data is assigned. */
export function restoreQuestionSelection(session:LiveSession,hold:Pick<QuestionHold,'inspection'|'specimen'>):boolean{
 const saved=hold.inspection,attempt=saved?session.snapshot.attempts.find(item=>item.command===saved.command&&item.task===saved.task&&item.sha256===saved.sha256&&item.result?.model.id===saved.modelId):undefined;
 if(saved&&!attempt?.result)return false;
 if(saved&&attempt?.result){
  const selection={viewIndex:attempt.result.views.length?saved.viewIndex:undefined,classIndex:saved.classIndex};
  if(selection.viewIndex!==undefined||selection.classIndex!==undefined)session.setInspection(saved.command,selection);
  if(saved.display)session.setDisplay(saved.command,{...saved.display});
 }
 if(hold.specimen){
  const view=hold.specimen,image=attempt?.image||(session.snapshot.task===view.task?session.snapshot.image:session.snapshot.pending?.[view.task]);
  if(!image||image.sha256!==view.sha256)return false;specimenDisplay(session).set(image,{fit:view.fit,zoom:view.zoom});
 }
 return true;
}
export function researchCallers(previous:ResearchCallers,from:string,to:string,options:NavigationOptions={}):ResearchCallers{
 const depthActive=options.restore||options.leaveDepth?false:Boolean(options.depth||previous.depthActive);
 const next=depthActive===previous.depthActive?previous:{...previous,depthActive};
 if(depthActive||options.restore)return next;
 const source=from.split('?')[0],destination=to.split('?')[0];
 if(source==='/flowers/phases/fixed'&&destination.startsWith('/flowers/live'))return {...next,flowersTeaching:from};
 if(source==='/flowers/phases/fixed'&&destination==='/flowers/phases/adaptive')return {...next,adaptiveTeaching:from};
 if(source==='/flowers/phases/adaptive'&&destination==='/flowers/supplement')return {...next,bridgeAdaptive:from};
 return next;
}
export const OUTCOME_ROUTE='/tomato/chapters/application-comparison/outcomes';
export const GROUPS=['both-correct','compact-only','qwen-only','both-wrong'] as const;
export function demoEntry(hash:string,legacy=false){return !legacy&&(!hash||hash==='#/'||hash==='#')?'#/tomato/live':hash;}
export function lossesPath(){return OUTCOME_ROUTE+'?outcome=qwen-only&source=all&disease=all&records=open';}
export function outcomeProjection(audit:TomatoAudit,query:URLSearchParams){
 const source=['PlantVillage','PlantSeg'].includes(query.get('source')||'')?query.get('source')!:'all';
 const disease=['early_blight','late_blight','leaf_mold'].includes(query.get('disease')||'')?query.get('disease')!:'all';
 const rows=audit.records.filter(r=>(source==='all'||r.source===source)&&(disease==='all'||r.reference===disease));
 const group=GROUPS.includes(query.get('outcome') as typeof GROUPS[number])?query.get('outcome')!:'all';
 const changed=query.get('records')==='changes';
 const selected=rows.filter(r=>changed?['compact-only','qwen-only'].includes(r.outcome):group==='all'||r.outcome===group);
 const counts=GROUPS.map(g=>rows.filter(r=>r.outcome===g).length);
 return {source,disease,group,changed,rows,selected,counts,population:rows.length,
  compact:rows.filter(r=>r.predictions.compact===r.reference).length,qwen:rows.filter(r=>r.predictions.qwen43===r.reference).length};
}
export const recordLabel=(r:TomatoRecord)=>r.alias+' · '+r.source;
