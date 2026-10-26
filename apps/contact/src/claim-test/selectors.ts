import type {ClaimCaseId,ClaimComparisonId} from './turn';

export type SavedPanel='compare'|'explain';
export type SavedTrialSelection={caseId:ClaimCaseId;comparisonId:ClaimComparisonId;turnId?:string;panel:SavedPanel;predictFirst:boolean};
/** Presentation enums only. These never admit a response or prove source identity. */
export function savedTrialSelection(query:URLSearchParams):SavedTrialSelection{
 const caseId=query.get('case')??'E02',comparisonId=query.get('comparison')??'crop',turnId=query.get('turn'),panel=query.get('panel')??'compare',predict=query.get('predict');
 if(!['E01','E02'].includes(caseId)||!['crop','earlier-crop','identity-control'].includes(comparisonId)||(caseId==='E01'&&comparisonId!=='crop')||(turnId!==null&&!/^ct-[1-9]\d{0,6}$/.test(turnId))||!['compare','explain'].includes(panel)||(predict!==null&&predict!=='1'))throw Error('This exact saved presentation selection is unavailable. No result was substituted.');
 return {caseId:caseId as ClaimCaseId,comparisonId:comparisonId as ClaimComparisonId,...(turnId?{turnId}:{}),panel:panel as SavedPanel,predictFirst:predict==='1'};
}
export function savedTrialPath(selection:SavedTrialSelection){
 const query=new URLSearchParams({case:selection.caseId,comparison:selection.comparisonId});
 if(selection.turnId)query.set('turn',selection.turnId);
 query.set('panel',selection.panel);if(selection.predictFirst)query.set('predict','1');
 savedTrialSelection(query);return '/tomato/claim-test?'+query;
}
export function savedTrialReturn(caller?:string):{path:string;label:string;restore:boolean}{
 if(caller&&caller.split('?')[0]==='/tomato/claim-test'&&!/[#\x00-\x1f\x7f]/.test(caller)){
  try{savedTrialSelection(new URLSearchParams(caller.split('?')[1]));return {path:caller,label:'Return to this saved trial',restore:true};}catch{/* An invalid caller cannot promise an exact return. */}
 }
 return {path:'/tomato/claim-test?case=E02&comparison=crop&panel=compare',label:'Open E02 saved crop',restore:false};
}
