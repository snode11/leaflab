/** Session-only audience choices. This module never owns a native result or job. */
export type ClaimCaseId='E01'|'E02';
export type ClaimComparisonId='crop'|'earlier-crop'|'identity-control';
export type ClaimExpectation='same'|'different'|'unsure';
export type ClaimParticipation='not-requested'|'awaiting'|'answered'|'skipped';
export type ClaimTurn=Readonly<{
 id:string;caseId:ClaimCaseId;comparisonId:ClaimComparisonId;
 expectation?:ClaimExpectation;participation:ClaimParticipation;revealed:boolean;sourceRef?:string;
 revisedAfterReveal:boolean;viewIndex:number;
}>;
export type ClaimTurnSnapshot=Readonly<{activeId?:string;turns:readonly ClaimTurn[];revision:number}>;

function requireChoice(value:unknown,message='This presentation choice is unavailable.'):asserts value {
 if(!value)throw new Error(message);
}
function knownPair(caseId:ClaimCaseId,comparisonId:ClaimComparisonId){
 requireChoice((caseId==='E01'||caseId==='E02')&&['crop','earlier-crop','identity-control'].includes(comparisonId));
 requireChoice(caseId==='E02'||comparisonId==='crop');
}

export class ClaimTurnStore {
 private sequence=0;
 private listeners=new Set<()=>void>();
 private snapshot:ClaimTurnSnapshot=Object.freeze({turns:Object.freeze([]),revision:0});
 getSnapshot=()=>this.snapshot;
 subscribe=(listener:()=>void)=>{this.listeners.add(listener);return()=>{this.listeners.delete(listener);};};
 get=(id:string)=>this.snapshot.turns.find(turn=>turn.id===id);

 private publish(turns:readonly ClaimTurn[],activeId?:string){
  this.snapshot=Object.freeze({...(activeId?{activeId}:{}),turns:Object.freeze([...turns]),revision:this.snapshot.revision+1});
  for(const listener of this.listeners)listener();
 }
 private requireTurn(id:string){
  const turn=this.get(id);requireChoice(turn,'The held presentation turn is unavailable. Start a new expectation; no other turn was substituted.');return turn;
 }
 private replace(turn:ClaimTurn,patch:Partial<ClaimTurn>){
  const next=Object.freeze({...turn,...patch});
  this.publish(this.snapshot.turns.map(value=>value.id===turn.id?next:value),this.snapshot.activeId);
  return next;
 }

 select(caseId:ClaimCaseId,comparisonId:ClaimComparisonId,turnId?:string):ClaimTurn {
  knownPair(caseId,comparisonId);
  let turn:ClaimTurn|undefined;
  if(turnId!==undefined){
   turn=this.requireTurn(turnId);
   requireChoice(turn.caseId===caseId&&turn.comparisonId===comparisonId,'The held turn belongs to a different saved comparison. No result was substituted.');
  }else turn=this.snapshot.turns.find(value=>value.caseId===caseId&&value.comparisonId===comparisonId);
  if(turn){if(this.snapshot.activeId!==turn.id)this.publish(this.snapshot.turns,turn.id);return turn;}
  requireChoice(this.snapshot.turns.length<4);
  const next:ClaimTurn=Object.freeze({id:'ct-'+(++this.sequence),caseId,comparisonId,participation:'not-requested',revealed:false,revisedAfterReveal:false,viewIndex:0});
  this.publish([...this.snapshot.turns,next],next.id);return next;
 }
 setExpectation(id:string,expectation:ClaimExpectation):ClaimTurn {
  requireChoice(['same','different','unsure'].includes(expectation));const turn=this.requireTurn(id);
  if(turn.expectation===expectation)return turn;
  return this.replace(turn,{expectation,participation:'answered',revisedAfterReveal:turn.revisedAfterReveal||turn.revealed});
 }
 requestPrediction(id:string):ClaimTurn {
  const turn=this.requireTurn(id);
  return turn.revealed||turn.participation!=='not-requested'?turn:this.replace(turn,{participation:'awaiting'});
 }
 skipPrediction(id:string):ClaimTurn {
  const turn=this.requireTurn(id);
  if(turn.participation==='skipped')return turn;
  return this.replace(turn,{participation:'skipped',expectation:undefined,revisedAfterReveal:turn.revisedAfterReveal||turn.revealed});
 }
 reveal(id:string,sourceRef:string):ClaimTurn {
  const turn=this.requireTurn(id);requireChoice(turn.participation!=='awaiting','Answer or skip the optional prediction before revealing this saved response.');
  requireChoice(typeof sourceRef==='string'&&sourceRef.length<=512&&/^[a-f0-9]{64}(?::[a-f0-9]{32,64}){1,4}$/.test(sourceRef),'The exact saved source reference is unavailable.');
  requireChoice(!turn.sourceRef||turn.sourceRef===sourceRef,'This reveal is bound to a different saved source. No replacement was made.');
  if(turn.revealed)return turn;
  return this.replace(turn,{revealed:true,sourceRef});
 }
 setView(id:string,viewIndex:number):ClaimTurn {
  const turn=this.requireTurn(id);requireChoice(turn.revealed,'Reveal the saved response before inspecting captured inputs.');
  requireChoice(typeof viewIndex==='number'&&Number.isInteger(viewIndex)&&viewIndex>=0&&viewIndex<10);
  return turn.viewIndex===viewIndex?turn:this.replace(turn,{viewIndex});
 }
 clear(){if(this.snapshot.turns.length)this.publish([]);}
 exportSummary(visited:readonly string[]=[]){
  return {
   schema:'leaflab_claim_turn_summary_v1' as const,origin:'presentation' as const,
   scientific_record:false as const,new_inference:false as const,
   visited:visited.filter(value=>typeof value==='string'&&/^[a-z0-9-]{1,32}$/.test(value)).slice(-32),
   turns:this.snapshot.turns.map(turn=>({...turn})),
   scope:'Audience choices and exact saved source references only. Not a new observation, scientific result or permanent session backup.',
  };
 }
}
