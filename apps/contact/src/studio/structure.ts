/** Navigation metadata only: no scientific payload or runtime adapter. */
export type StudioWorkspace='tomato'|'flowers'|'research';
export type StudioDestination={label:string;path:string};
export type WalkStop=StudioDestination&{id:string;role:string};
export const WALK_STOPS:readonly WalkStop[]=[
 {id:'observe',label:'01 · Choose a claim to test',path:'/tomato/live',role:'A historical pipeline disagreement leads to two saved crop cases. A saved prediction is not a fresh model execution.'},
 {id:'saved-trial',label:'02 · Test your expectation',path:'/tomato/claim-test?case=E02&comparison=crop',role:'Predict same or different, then reveal real saved scores, exact crop inputs and the full-frame identity control. Both cases and all six responses remain.'},
 {id:'public-check',label:'03 · Keep the failures in view',path:'/tomato/public-check',role:'All ten public diagnostic photos and five disagreements; publisher references, not a field-accuracy estimate.'},
 {id:'fixed',label:'04 · Test the teaching gain',path:'/flowers/phases/fixed',role:'Separate Flowers benchmark. Read four training recipes, the view-matched gain and its paired uncertainty.'},
 {id:'harms',label:'05 · Inspect a real regression',path:'/flowers/phases/fixed?contrast=b-a&case_outcome=regression&case_seed=17&case_page=0&case_record=b-a%3A17%3A4',role:'The net gain includes harms. Follow the exact seed-17 passion-flower record without inventing its missing test photo.'},
 {id:'control',label:'06 · Challenge the explanation',path:'/flowers/phases/fixed?contrast=c-d&mode=control&scale=detail',role:'Disrupt relative pairing while keeping matched-view supervision. The same control crosses zero: unresolved, not equivalence.'},
 {id:'adaptive',label:'07 · Test the extra complexity',path:'/flowers/phases/adaptive?gate=cost&cost_view=benefit',role:'Four prespecified requirements, their observations and consequences. All overall benefit gates were not met.'},
 {id:'conclusion',label:'08 · State the claim',path:'/conclusion',role:'Supported gain, unresolved mechanism, failed adaptive requirements and remaining Tomato limitations. Resume exact work.'},
];
export const WALK_BRANCHES:readonly WalkStop[]=[
 {id:'challenge',label:'Optional live crop lab',path:'/tomato/challenge?case=T013',role:'Existing explicit CPU Run/Recover only; not required for the saved Claim Test. Opening the lab does not run it.'},
 {id:'tomato',label:'Account for all Tomato gains and losses',path:'/tomato/chapters/application-comparison/outcomes',role:'All138 exposed photographs, not a prevalence claim from one example'},
 {id:'flowers',label:'Why the project moved to Flowers',path:'/flowers',role:'Separate recognition and teaching questions, not disease validation'},
 {id:'context-trial',label:'Try the saved Context Trial',path:'/tomato/context-trial',role:'Twelve exposed photographs · exact saved background comparison'},
 {id:'inspect',label:'Inspect the deployed student',path:'/flowers/live',role:'Original, actual captured inputs and class scores'},
 {id:'cases',label:'Examine saved cases',path:'/flowers/cases',role:'Source-bound paired examples'},
 {id:'bridge',label:'Read the separate supplement',path:'/flowers/supplement',role:'Six new fits · twelve reused endpoints'},
 {id:'method',label:'Training and deployment',path:'/flowers/method',role:'Explanatory methods, not model execution'},
 {id:'research',label:'Follow all38 retained stages',path:'/research',role:'Complete positive, negative and repaired history'},
 {id:'system',label:'Readiness and recovery',path:'/system',role:'Known operations and honest current limits'},
];
export function walkVisitKey(path:string):string|undefined{
 const route=path.split('?')[0];
 if(route==='/tomato/claim-test')return 'saved-trial';
 if(route==='/tomato/public-check')return 'public-check';
 if(route==='/tomato/context-trial')return 'context-trial';
 if(route==='/tomato/challenge')return 'challenge';
 if(route.startsWith('/tomato/chapters/application-comparison'))return 'tomato';
 if(route.startsWith('/tomato/live'))return 'observe';if(route.startsWith('/flowers/live'))return 'inspect';
 if(route==='/flowers/phases/fixed'){
  const query=new URLSearchParams(path.split('?')[1]);
  if(query.has('case_outcome'))return 'harms';
  if(query.get('mode')==='control')return 'control';
  return 'fixed';
 }
 if(route==='/flowers/phases/adaptive')return 'adaptive';
 if(route==='/flowers/supplement')return 'bridge';if(route.startsWith('/flowers/cases'))return 'cases';
 if(/\/method$/.test(route))return 'method';if(/\/records\//.test(route))return 'receipt';
 if(route==='/research'||/\/(?:archive|stages\/[^/]+)$/.test(route))return 'research';
 if(route==='/flowers')return 'flowers';if(route==='/conclusion')return 'conclusion';if(route==='/system')return 'system';
}
export function claimAct(path:string):{id:number;title:string}|undefined{
 const key=walkVisitKey(path);
 if(key&&['observe','saved-trial','public-check'].includes(key))return {id:1,title:'Test a prediction'};
 if(key&&['fixed','harms','control','adaptive'].includes(key))return {id:2,title:'Test the teaching'};
 if(key==='conclusion')return {id:3,title:'State the claim'};
}
/** Filters keep their position; a new presentation question starts at its heading. */
export function sameWalkScene(previous:string|undefined,next:string):boolean{
 return Boolean(previous&&previous.split('?')[0]===next.split('?')[0]&&walkVisitKey(previous)===walkVisitKey(next));
}
/** A local detour owns its exact adaptive caller even inside a deeper investigation. */
export function bridgeReturnTarget(adaptiveCaller:string|undefined,depthCaller:string|undefined):{path:string;restore:boolean}{
 if(depthCaller?.split('?')[0]==='/flowers/phases/adaptive')return {path:depthCaller,restore:true};
 return {path:adaptiveCaller||'/flowers/phases/adaptive',restore:false};
}
export function walkQuestions(task?:'tomato'|'flowers'):{label:string;detail:string;path:string}[]{
 const deployment=[{label:'What runs for a Tomato image?',detail:'Compact deployment, not a live general VLM',path:'/tomato/method?layer=deployment'},{label:'What runs for a Flowers image?',detail:'The deployed student, not its training teacher',path:'/flowers/method?context=fixed&arm=b&layer=deployment'}];
 return [
  {label:'What about the specialist’s losses?',detail:'Both retained Qwen-only records, with exact identities',path:'/tomato/chapters/application-comparison/outcomes?outcome=qwen-only&source=all&disease=all&records=open'},
  {label:'Does the pairing mechanism hold?',detail:'C−D, crossed zero and the limits of the control',path:'/flowers/phases/fixed?contrast=c-d&mode=control'},
  {label:'Did adaptive teaching earn its cost?',detail:'The nine retained matched-cost brackets',path:'/flowers/phases/adaptive?gate=cost&cost_view=brackets'},
  {label:'Where did the earlier Tomato work go?',detail:'The source-owned Tomato lens of the complete archive',path:'/research?task=tomato'},
  ...deployment.filter((_,index)=>!task||(task==='tomato'?index===0:index===1)),
  {label:'Why use a vision-only teacher?',detail:'Training roles and information; no teacher executes here',path:'/flowers/method?context=fixed&arm=b&layer=training'},
  {label:'What does the supplement change?',detail:'A separate comparison; the original requirements stay unchanged',path:'/flowers/supplement'},
 ];
}
export const STUDIO_WORKSPACES:readonly (StudioDestination&{id:StudioWorkspace})[]=[
 {id:'tomato',label:'Tomato application',path:'/tomato/live'},
 {id:'flowers',label:'Flowers laboratory',path:'/flowers'},
 {id:'research',label:'Research',path:'/research'},
];
const sections:Record<StudioWorkspace,readonly StudioDestination[]>={
 tomato:[{label:'Choose a claim',path:'/tomato/live'},{label:'Saved Claim Test',path:'/tomato/claim-test'},{label:'Optional live crop lab',path:'/tomato/challenge'},{label:'Context Trial',path:'/tomato/context-trial'},{label:'All ten public photos',path:'/tomato/public-check'},{label:'Historical comparison',path:'/tomato/chapters/application-comparison/outcomes'},{label:'Research chapters',path:'/tomato'},{label:'Method',path:'/tomato/method'},{label:'Study archive',path:'/tomato/archive'}],
 flowers:[{label:'Overview',path:'/flowers'},{label:'Foundations',path:'/flowers/foundations'},{label:'Phase I · Fixed',path:'/flowers/phases/fixed'},{label:'Phase II · Adaptive',path:'/flowers/phases/adaptive'},{label:'Bridge',path:'/flowers/supplement'},{label:'Live inspection',path:'/flowers/live'},{label:'Saved cases',path:'/flowers/cases'},{label:'Method',path:'/flowers/method'},{label:'Study archive',path:'/flowers/archive'}],
 research:[{label:'All 38 stages',path:'/research'},{label:'Project map',path:'/map'},{label:'Readiness & limits',path:'/system'},{label:'Conclusion',path:'/conclusion'}],
};
export function studioWorkspace(path:string):StudioWorkspace{const route=path.split('?')[0];return /^\/tomato(?:\/|$)/.test(route)?'tomato':/^\/flowers(?:\/|$)/.test(route)?'flowers':'research';}
export function studioSections(workspace:StudioWorkspace){return sections[workspace];}
export function studioSectionActive(current:string,destination:string){const route=current.split('?')[0];return route===destination||(destination.endsWith('/live')&&route.startsWith(destination+'/jobs/'))||(destination.endsWith('/cases')&&route.startsWith(destination+'/'));}
export function studioNext(path:string):StudioDestination|undefined{
 const route=path.split('?')[0],key=walkVisitKey(path);
 if(route==='/tomato/context-trial')return {label:'Inspect retained gains & losses',path:'/tomato/chapters/application-comparison/outcomes'};
 if(route==='/tomato/live')return {label:'Choose a saved test',path:'/tomato/claim-test?case=E02&comparison=crop'};
 if(route==='/tomato/claim-test')return {label:'Keep all ten public outcomes in view',path:'/tomato/public-check'};
 if(route==='/tomato/public-check')return {label:'Now test teaching on Flowers',path:'/flowers/phases/fixed'};
 if(route==='/tomato/challenge')return {label:'How did teaching improve the student?',path:'/flowers/phases/fixed'};
 if(/^\/tomato\/live\/jobs\//.test(route))return {label:'Inspect saved gains & losses',path:'/tomato/chapters/application-comparison/outcomes'};
 if(route.startsWith('/tomato/chapters/application-comparison'))return {label:'Why Flowers follows',path:'/flowers'};
 if(route==='/flowers'||route==='/flowers/foundations')return {label:'What should the teacher teach?',path:'/flowers/phases/fixed'};
 if(route==='/flowers/phases/fixed'){
  if(key==='control')return {label:'Did adaptive teaching earn its complexity?',path:'/flowers/phases/adaptive?gate=cost&cost_view=benefit'};
  if(key==='harms')return {label:'Challenge the pairing explanation',path:'/flowers/phases/fixed?contrast=c-d&mode=control&scale=detail'};
  const query=new URLSearchParams(path.split('?')[1]),contrast=query.get('contrast')||'b-a';
  if(['c-a','c-b','c-d'].includes(contrast)&&(query.get('mode')||'effects')==='effects'&&(query.get('population')||'canonical')==='canonical'){
   query.set('case_outcome','regression');query.set('case_seed','all');query.set('case_page','0');query.delete('case_record');
   return {label:'What did '+contrast.toUpperCase().replace('-','−')+' change for individual cases?',path:route+'?'+query};
  }
  return {label:'What did the gain cost individual cases?',path:WALK_STOPS.find(stop=>stop.id==='harms')!.path};
 }
 if(route==='/flowers/phases/adaptive'||route==='/flowers/supplement')return {label:'Draw a scoped conclusion',path:'/conclusion'};
 if(route.startsWith('/flowers/live'))return {label:'Return to teaching',path:'/flowers/phases/fixed'};
 if(route==='/conclusion')return;
 return {label:'See the project map',path:'/map'};
}
