import type {ExperimentResult} from '../experiment-studio/session';
import type {SavedCaseId,SavedComparisonId,SavedTomatoTrials} from '../claim-test/saved-trials';
import {TOMATO_REVIEW_LABELS,reviewLabel,type ReviewLabel} from '../tomato-review';

export interface MicroscopeSelection {
 caseId:SavedCaseId;comparisonId:SavedComparisonId;viewIndex:number;
 /** Hypothetical overview fraction, not a replacement recorded prediction. */
 overviewWeight:number;capturesOpen:boolean;precisionOpen:boolean;
 /** Additive display state. Absent fields preserve pre-trial revealed notes. */
 expectation?:'same'|'different'|'not-sure';revealed?:boolean;weightingOpen?:boolean;
}
export const DEFAULT_MICROSCOPE:Readonly<MicroscopeSelection>=Object.freeze({caseId:'E02',comparisonId:'crop',viewIndex:0,overviewWeight:.5,capturesOpen:false,precisionOpen:false,expectation:'not-sure',revealed:false,weightingOpen:false});
const failure=()=>new Error('Exact saved selection unavailable. No neighboring result or live request was substituted.');
export function isMicroscopeSelection(value:unknown):value is MicroscopeSelection{
 if(!value||typeof value!=='object'||Array.isArray(value))return false;
 const s=value as MicroscopeSelection;
 return ['E01','E02'].includes(s.caseId)&&['crop','earlier-crop','identity-control'].includes(s.comparisonId)&&Number.isInteger(s.viewIndex)&&s.viewIndex>=0&&s.viewIndex<10&&typeof s.overviewWeight==='number'&&Number.isFinite(s.overviewWeight)&&s.overviewWeight>=0&&s.overviewWeight<=1&&typeof s.capturesOpen==='boolean'&&typeof s.precisionOpen==='boolean'&&(s.expectation===undefined||['same','different','not-sure'].includes(s.expectation))&&(s.revealed===undefined||typeof s.revealed==='boolean')&&(s.weightingOpen===undefined||typeof s.weightingOpen==='boolean');
}

/** The production caller receives data exclusively from strict saved admission. */
export function resolveMicroscope(data:SavedTomatoTrials,selection:MicroscopeSelection){
 if(!isMicroscopeSelection(selection))throw failure();
 const caseData=data.cases.find(row=>row.id===selection.caseId),choice=caseData?.comparisons.find(row=>row.id===selection.comparisonId);
 const baseline=caseData?.attempts.find(row=>row.command===caseData.baselineCommand&&row.role==='original');
 const selected=caseData?.attempts.find(row=>row.command===choice?.command&&row.role===selection.comparisonId);
 const view=selected?.result.demo_result.views[selection.viewIndex];
 if(!caseData||!choice||!baseline||!selected||selected.baselineCommand!==baseline.command||selected.result.request_id!==selected.command||!view||view.index!==selection.viewIndex||view.id!==selected.command+':'+selection.viewIndex)throw failure();
 return {caseData,baseline,selected,view};
}

function branchVectors(result:ExperimentResult){
 const b=result.demo_result.branches,overview=b.overview_probabilities,detail=b.detail_probabilities;
 const valid=(values:unknown):values is number[]=>Array.isArray(values)&&values.length===3&&values.every(value=>typeof value==='number'&&Number.isFinite(value)&&value>=0&&value<=1)&&Math.abs(values.reduce((sum,value)=>sum+value,0)-1)<1e-5;
 if(!valid(overview)||!valid(detail))throw Error('Saved aggregate branch scores unavailable. No individual-tile predictions were substituted.');
 return {overview,detail};
}

export function microscopeMixture(result:ExperimentResult,weight:number){
 if(!Number.isFinite(weight)||weight<0||weight>1)throw failure();
 const {overview,detail}=branchVectors(result),scores=overview.map((value,index)=>weight*value+(1-weight)*detail[index]);
 const ranked=[0,1,2].sort((a,b)=>scores[b]-scores[a]||a-b),gapPp=(scores[ranked[0]]-scores[ranked[1]])*100;
 const winner:ReviewLabel|null=Math.abs(gapPp)<=1e-10?null:TOMATO_REVIEW_LABELS[ranked[0]];
 return {scores,winner,gapPp};
}

/** Exact line intersections, retaining only an exchange at the winning score. */
export function microscopeCrossings(result:ExperimentResult){
 const {overview,detail}=branchVectors(result),crossings:Array<{weight:number;indices:[number,number];score:number}>=[];
 for(let left=0;left<3;left++)for(let right=left+1;right<3;right++){
  const gap=detail[left]-detail[right],slope=(overview[left]-overview[right])-gap;
  if(slope===0)continue;
  const weight=-gap/slope;if(weight<0||weight>1)continue;
  const scores=microscopeMixture(result,weight).scores,score=scores[left];
  if(scores.every(value=>value<=score+1e-12))crossings.push({weight,indices:[left,right],score});
 }
 return crossings.sort((a,b)=>Math.abs(a.weight-.5)-Math.abs(b.weight-.5)||a.weight-b.weight);
}

export function microscopePrecision(result:ExperimentResult){
 const crossing=microscopeCrossings(result)[0];if(!crossing)return null;
 return {crossing,weightDomain:[Math.max(0,crossing.weight-.0005),Math.min(1,crossing.weight+.0005)] as [number,number],
  scoreDomain:[Math.max(0,crossing.score*100-.1),Math.min(100,crossing.score*100+.1)] as [number,number]};
}

export function microscopeObservation(data:SavedTomatoTrials,selection:MicroscopeSelection){
 const resolved=resolveMicroscope(data,selection),mix=microscopeMixture(resolved.selected.result,selection.overviewWeight);
 return {title:resolved.caseData.id+' · decision microscope',
  detail:'Recorded original '+reviewLabel(resolved.baseline.result.demo_result.prediction.label as ReviewLabel)+' → '+selection.comparisonId+' '+reviewLabel(resolved.selected.result.demo_result.prediction.label as ReviewLabel)+'. Hypothetical '+(selection.overviewWeight*100).toFixed(6)+'% overview / '+((1-selection.overviewWeight)*100).toFixed(6)+'% nine-input detail: '+(mix.winner?reviewLabel(mix.winner):'numerical tie')+'; this does not change the recorded answer. Capture '+selection.viewIndex+' bounds ['+resolved.view.bounds.join(', ')+']. Whole-photograph reference: '+reviewLabel(resolved.caseData.reference)+'. Crop ground truth is not supplied. Saved evidence only.',
  source:'saved-trials:'+data.source.sha256+':'+resolved.selected.command+':view:'+selection.viewIndex};
}
