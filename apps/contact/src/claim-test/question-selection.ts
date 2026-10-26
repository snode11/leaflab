import type {ClaimTurnStore,ClaimTurn,ClaimCaseId,ClaimComparisonId,ClaimExpectation,ClaimParticipation} from './turn';
import type {ResultPresentationStore} from '../result-effects/presentation';
import type {ExperimentResult} from '../experiment-studio/session';
import {inspectorBinding} from './ModelInputInspector';

type HeldSavedSelection={kind?:'saved';turnId:string;caseId:ClaimCaseId;comparisonId:ClaimComparisonId;expectation?:ClaimExpectation;sourceRef?:string;viewIndex:number;inputReference?:string;participation?:ClaimParticipation;inspectorBinding?:string;branch?:'overview'|'detail'|'fusion';inspectorMissing?:boolean};
export type HeldClaimSelection=HeldSavedSelection|{kind:'opening';caseId:ClaimCaseId;predictFirst:boolean};
export const OPENING_CASE_REFERENCE='tomato-opening:case',OPENING_PREDICT_REFERENCE='tomato-opening:predict';
const inspectorPointer=(turn:ClaimTurn,command:string)=>'saved-inspector:'+turn.id+':'+turn.sourceRef+':'+command;

/** Called only at the admitted saved-page boundary. A URL never manufactures
 * request/input/checkpoint identity; this stores a UI pointer, not a result. */
export function publishClaimInspectorReference(presentation:ResultPresentationStore,turn:ClaimTurn,result:ExperimentResult){
 const parts=turn.sourceRef?.split(':');
 if(!turn.revealed||!parts||!parts.slice(1,3).includes(result.request_id)||(result.request_id===parts[2]&&result.input.sha256!==parts[3]))return false;
 return presentation.selectReference(inspectorPointer(turn,result.request_id),inspectorBinding(result));
}

/** Hold references/choices only. No result, image, score vector or request is copied. */
export function captureClaimQuestionSelection(claims:ClaimTurnStore,presentation:ResultPresentationStore,path:string):{claim?:HeldClaimSelection}{
 if(path.split('?')[0]==='/tomato/live'){
  const refs=presentation.getSnapshot().references;
  return {claim:{kind:'opening',caseId:refs[OPENING_CASE_REFERENCE]==='E01'?'E01':'E02',predictFirst:refs[OPENING_PREDICT_REFERENCE]==='predict'}};
 }
 if(path.split('?')[0]!=='/tomato/claim-test')return {};
 const query=new URLSearchParams(path.split('?')[1]),id=query.get('turn')||claims.getSnapshot().activeId,turn=id?claims.get(id):undefined;
 if(!turn||turn.caseId!==(query.get('case')||'E02')||turn.comparisonId!==(query.get('comparison')||'crop'))return {};
 const binding=turn.sourceRef?'saved-trial:'+turn.id+':'+turn.sourceRef:undefined;
 const inputReference=binding?(presentation.getSnapshot().references[binding]||turn.sourceRef!.split(':')[2]):undefined;
 const published=inputReference?presentation.getSnapshot().references[inspectorPointer(turn,inputReference)]:undefined;
 const branch=published?presentation.getSnapshot().references[published]:'';
 return {claim:{kind:'saved',turnId:turn.id,caseId:turn.caseId,comparisonId:turn.comparisonId,expectation:turn.expectation,sourceRef:turn.sourceRef,viewIndex:turn.viewIndex,inputReference,participation:turn.participation,...(turn.revealed?(published?{inspectorBinding:published,branch:(['overview','detail','fusion'].includes(branch)?branch:'fusion') as HeldSavedSelection['branch']}:{inspectorMissing:true}):{})}};
}

/** Restore exact display choices; a reveal/revision cannot be erased by history. */
export function restoreClaimQuestionSelection(claims:ClaimTurnStore,presentation:ResultPresentationStore,hold:{claim?:HeldClaimSelection}):boolean{
 const saved=hold.claim;if(!saved)return true;
 if(saved.kind==='opening'){
  if(!['E01','E02'].includes(saved.caseId)||typeof saved.predictFirst!=='boolean')return false;
  presentation.selectReference(OPENING_CASE_REFERENCE,saved.caseId);presentation.selectReference(OPENING_PREDICT_REFERENCE,saved.predictFirst?'predict':'direct');return true;
 }
 const turn=claims.get(saved.turnId);
 if(!turn||turn.caseId!==saved.caseId||turn.comparisonId!==saved.comparisonId||(saved.sourceRef!==undefined&&turn.sourceRef!==saved.sourceRef))return false;
 if(!Number.isInteger(saved.viewIndex)||saved.viewIndex<0||saved.viewIndex>=10)return false;
 if(saved.expectation!==undefined&&!['same','different','unsure'].includes(saved.expectation))return false;
 const commands=turn.sourceRef?.split(':').slice(1,3);
 if(saved.inputReference!==undefined&&(!commands||!commands.includes(saved.inputReference)))return false;
 if(saved.inspectorMissing)return false;
 if(saved.inspectorBinding&&(!saved.inputReference||!['overview','detail','fusion'].includes(saved.branch||'')||presentation.getSnapshot().references[inspectorPointer(turn,saved.inputReference)]!==saved.inspectorBinding))return false;
 claims.select(saved.caseId,saved.comparisonId,saved.turnId);
 if(saved.expectation!==undefined)claims.setExpectation(saved.turnId,saved.expectation);
 else if(saved.participation==='skipped')claims.skipPrediction(saved.turnId);
 else if(saved.participation==='awaiting')claims.requestPrediction(saved.turnId);
 if(turn.revealed)claims.setView(saved.turnId,saved.viewIndex);
 if(saved.inputReference&&turn.sourceRef)presentation.selectReference('saved-trial:'+turn.id+':'+turn.sourceRef,saved.inputReference);
 if(saved.inspectorBinding&&saved.branch)presentation.selectReference(saved.inspectorBinding,saved.branch);
 return true;
}
