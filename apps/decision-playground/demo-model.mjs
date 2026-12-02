import {unlimitedRuns} from './workshop-capacity.mjs';
export const WORKSPACES=Object.freeze({
 tomato:{label:'Tomato',defaultScene:'tomato',scenes:['tomato','tomato-evidence']},
 flowers:{label:'Flowers',defaultScene:'lab',scenes:['lab','anatomy','flowers','branches','study','mixer']}
});
export const SCENES=Object.freeze({
 tomato:{task:'tomato',frame:'story',title:'Change the view.',question:'One model. Which pixels reach it?',cue:'Three studied categories · explicit local Run or labelled saved replay, not diagnosis.'},
 'tomato-evidence':{task:'tomato',frame:'story',title:'Tomato evidence.',question:'What did the Tomato studies actually establish?',cue:'Public-photo screen, background experiment and historical comparison remain separate.'},
 flowers:{task:'flowers',frame:'story',title:'Compare the students.',question:'Same flower. Two differently taught students.',cue:'Same architecture and input · different earlier teaching · corrections and regressions.'},
 branches:{task:'flowers',frame:'story',title:'Pull apart the answer.',question:'Which branch changes the final answer?',cue:'Whole, nine details and their actual saved combination—not per-tile predictions.'},
 lab:{task:'flowers',frame:'lab',title:'Image workshop.',question:'Change the pixels. Watch the frozen students respond.',cue:'Choose any tool · edit freely · explicitly Run A17 + B17 or Load the exact saved input.'},
 anatomy:{task:'flowers',frame:'lab',title:'Inside the answer.',question:'Which branch changed this selected input’s answer?',cue:'The actual captured inputs and saved branch vectors for this exact experiment.'},
 mixer:{task:'flowers',frame:'mixer',title:'Branch calculator.',question:'What if the whole/detail balance changed?',cue:'Saved-vector calculation only · the deployed recipe stays fixed at ½ + ½.'},
 study:{task:'flowers',frame:'story',title:'The whole study.',question:'Does the gain survive beyond one photograph?',cue:'Complete Flowers test population · three fitted seeds · all corrections and regressions.'}
});
export function demoDestinations(task){
 if(task==='tomato')return {primary:[{id:'tomato',label:'Image experiment'},{id:'tomato-evidence',label:'Tomato evidence'}],secondary:[]};
 if(task!=='flowers')throw new Error('Unknown plant workspace.');
 return {primary:[{id:'lab',label:'Image experiments'},{id:'compare',label:'Compare changes',scene:'lab',tool:'compare'},{id:'anatomy',label:'Inside the answer'}],secondary:[{id:'flowers',label:'Saved teaching comparison'},{id:'branches',label:'Saved ten-view example'},{id:'study',label:'Whole Flowers study'},{id:'mixer',label:'Saved branch calculator'}]};
}
export function executionSummary(context={},engine='story'){
 const tomato=context.task==='tomato',native=context.mode==='native'||engine==='lab'&&context.mode!=='saved',identity=tomato?'Tomato Compact':'A17 + B17';
 const active=['running','queued','submitting','recovering','uncertain','admission_uncertain','custody_failed','unknown'].includes(context.execution);
 if((!native||context.scene==='tomato-evidence')&&!active)return {title:tomato?'Saved Tomato · no models running':'Saved evidence · no models running',models:[{name:tomato?'Retained Tomato Compact recognizer':'Recorded Flowers student outputs',availability:'Saved outputs'}],description:tomato?'Three studied leaf categories. Recorded Tomato outputs and historical Qwen evidence are not live Qwen inference. DINOv2 is Flowers training-only.':'The comparison, captured inputs and branch calculations read saved research outputs. No new inference or training is performed here.',allowance:'Viewing, crop replay and evidence inspection do not run a model. Open real Image experiments for an explicit local Run.'};
 const prefix=identity+' · local CPU · ';
 const title=context.execution==='running'?'Processing with '+identity+' · local CPU':context.execution==='queued'?'Queued for '+identity+' · not confirmed processing':context.execution==='submitting'?'Submitting to '+identity+' · CPU execution not yet confirmed':['recovering','uncertain','admission_uncertain','custody_failed','unknown'].includes(context.execution)?prefix+'Existing request needs recovery':context.execution==='preparing'||context.loading?'Preparing the input · model execution not yet confirmed · '+identity+' · CPU':context.execution==='failed'?prefix+'Failed attempt · previous results retained':context.execution==='previous'?prefix+'Previous result retained · current input/draft not run':context.execution==='completed'?prefix+'Complete native result · not a new run on navigation':context.checking?prefix+'Checking availability · no models running':prefix+'No models running · explicit Run only';
 const remaining=Number.isInteger(context.remaining)?context.remaining:null,limit=Number.isInteger(context.limit)?context.limit:64;
 const allowance=unlimitedRuns(context)?'No cumulative run cap. Each new Flowers input runs A17 + B17 on local CPU. One input processes at a time; completed results are preserved.':remaining===null?'Remaining input allowance has not been read.':remaining===0?limit+' / '+limit+' inputs used across Tomato and Flowers. Saved comparisons still work; new inputs are blocked.':remaining+' new inputs remain of '+limit+', shared across Tomato and Flowers. Each Flowers input runs A17 + B17. Selection, replay and calculations run no models.';
 const fallback=tomato?[{name:'Tomato Compact · three-class recognizer'}]:[{name:'A17 · Ordinary teaching'},{name:'B17 · View-matched teaching'}];
 return {title:!native?'Saved view · separate request: '+title:title,models:(context.models||fallback).map(m=>({name:m.name,availability:m.available===true?'Checkpoint found · local CPU':m.available===false?'Unavailable / not confirmed':'Availability not checked'})),description:tomato?'Three studied leaf categories, not healthy/background/unknown screening or field diagnosis. Only the frozen Tomato Compact runs here on local CPU. Qwen is historical comparison evidence, not a live model. DINOv2 is Flowers training-only.':'A17: ordinary global teaching. B17: global and view-matched teaching. Same Compact102 architecture, separately learned weights, local CPU. The DINOv2 teacher is training-only, never run here.',allowance:tomato?'Only an explicit Run whole photograph or Run this crop submits the declared pixels. Editing, task switching, saved replay and receipt inspection do not run models.':allowance};
}
const guideControls=new Set(['tomato-whole','tomato-crop','tomato-draw','tomato-recover','tomato-check','tomato-replay','tomato-native','bench-whole','bench-region','paint-run','paint-recover','tiles-run','tiles-recover','experiment-run','experiment-recover','compare-run','compare-edit','compare-recover','reel-play','reel-inspect','choose-source']);
const guideEditors=new Set(['tomato-editor','bench-editor','paint-editor','tiles-editor','experiment-editor','compare-editor','capture-strip']);
const guideScenes=new Set(['anatomy','study','lab','tomato']);
const guideTools=new Set(['bench','paint','duel','scan','zoom','tiles','reel','compare']);
const guidePhases=new Set(['edit','ready','waiting','recover','complete','blocked','inspect']);
const guideStatus={edit:'Action needed',ready:'Action needed',waiting:'Working',recover:'Action needed · recover',complete:'Complete · next is optional',blocked:'Cannot continue yet',inspect:'Optional exploration'};
const nonModelControls=new Set(['tomato-check','tomato-replay','tomato-native','choose-source']);
const activeExecution=new Set(['preparing','submitting','queued','running','recovering']);
const guideText=(value,max)=>typeof value==='string'&&value.length>0&&value.length<=max;
/** Display facts only. Engines remain the sole source/draft/execution authorities. */
export function presentNextAction(context={},engine='story'){
 let descriptor=context.nextAction;
 if(!descriptor&&context.mode==='saved')descriptor={phase:'inspect',title:'Explore the saved evidence',detail:'These controls inspect recorded results. No model runs, and there is no required next step.',stamp:'saved:'+context.scene,action:null};
 if(!descriptor)return null;
 if(!guidePhases.has(descriptor.phase)||!guideText(descriptor.title,180)||!guideText(descriptor.detail,1400)||!guideText(descriptor.stamp,1000000))return null;
 let {phase,title,detail}=descriptor,action=descriptor.action;
 if(action!==null&&action!==undefined){
  const allowed=action.kind==='control'?guideControls:action.kind==='focus'?guideEditors:action.kind==='scene'?guideScenes:action.kind==='tool'?guideTools:null;
  if(!allowed?.has(action.id)||!guideText(action.label,140))return null;
  if((engine==='lab'&&action.id.startsWith('tomato-'))||(engine!=='lab'&&['control','focus'].includes(action.kind)&&!action.id.startsWith('tomato-')&&action.id!=='choose-source'))return null;
  if((phase==='recover')!==(action.kind==='control'&&action.id.endsWith('-recover')))return null;
  if(phase==='edit'&&action.kind!=='focus'&&!(action.kind==='control'&&['tomato-draw','compare-edit','choose-source'].includes(action.id)))return null;
  action={kind:action.kind,id:action.id,label:action.label};
 }else action=null;
 if(context.busy||context.unconfirmed){phase='blocked';title='Wait for this view to be confirmed';detail='The source or page is still opening. No model action is available yet.';action=null;}
 else if(activeExecution.has(context.execution)&&phase!=='waiting'){phase='waiting';title='Work is already in progress';detail='Wait for the existing action to finish. Do not start another request.';action=null;}
 else if(context.locked&&phase!=='recover'&&phase!=='waiting'){phase='blocked';title='An existing request needs attention';detail='Finish or recover that request before editing or running another input.';action=null;}
 else if(context.verified===false){
  if(!['blocked','edit','waiting'].includes(phase)){phase='blocked';title='Confirm the photograph first';detail='Finish opening or choose a valid photograph. No model Run is available for an unconfirmed input.';}
  if(action?.kind!=='control'||!nonModelControls.has(action.id))action=null;
 }
 if(phase==='waiting'||phase==='blocked'&&(action?.kind!=='control'||!nonModelControls.has(action.id)))action=null;
 const key=JSON.stringify([engine,context.task,context.caseId||context.source?.caseId,context.sourceHash||context.source?.sourceHash,context.scene,context.tool,context.mode,context.execution,Boolean(context.locked),Boolean(context.unconfirmed),Boolean(context.busy),descriptor.stamp,phase,title,detail,action]);
 return {phase,title,detail,action,status:guideStatus[phase],key};
}
export function sceneSpec(scene){if(!Object.hasOwn(SCENES,scene))throw new Error('Unknown demo destination.');return SCENES[scene];}
const pageTools=['bench','paint','duel','scan','zoom','tiles','reel','compare'];
const sourceID=id=>typeof id==='string'&&id.length<=180&&/^[a-zA-Z0-9_.-]+$/.test(id);
const sourceHash=hash=>typeof hash==='string'&&/^[a-f0-9]{64}$/.test(hash);
export function pageURL(scene,tool='bench'){
 const spec=sceneSpec(scene);if(spec.frame==='lab'){if(!pageTools.includes(tool))throw new Error('Unknown image tool.');return '/workshop#'+(scene==='anatomy'?'anatomy':tool);}
 return (spec.frame==='story'?'/demo-presenter/':'/demo-mixer.html')+'#'+scene;
}
/** Flower Lab is the presentation entry; explicit historic destinations stay valid. */
export function demoEntryURL(hash=''){
 const id=String(hash||'').replace(/^#/,'');
 if(Object.hasOwn(SCENES,id))return pageURL(id);
 return pageTools.includes(id)?pageURL('lab',id):'/flower-lab';
}
export function pageScene(hash,engine){
 const id=String(hash||'').replace(/^#/,'');
 if(engine==='lab')return id==='anatomy'?{scene:'anatomy',tool:'compare'}:{scene:'lab',tool:pageTools.includes(id)?id:undefined};
 const scene=id||(engine==='mixer'?'mixer':'tomato');if(sceneSpec(scene).frame!==engine)throw new Error('This page does not own that view.');return {scene};
}
function cleanPageSource(value,task){
 if(!value||value.task!==task||!sourceID(value.caseId)||value.sourceHash!==undefined&&!sourceHash(value.sourceHash))return null;
 if(value.tool!==undefined&&!pageTools.includes(value.tool))return null;
 return {task,caseId:value.caseId,...(value.sourceHash?{sourceHash:value.sourceHash}:{}),...(pageTools.includes(value.tool)?{tool:value.tool}:{}),...([0,1,2].includes(value.view)?{view:value.view}:{}),...(['overview','detail','fused'].includes(value.branchMode)?{branchMode:value.branchMode}:{})};
}
function cleanPageRequest(value){
 if(!value||!Object.hasOwn(SCENES,value.scene))return null;const spec=sceneSpec(value.scene),result={scene:value.scene};
 if(spec.task==='tomato'){if(value.view!==undefined&&![0,1,2].includes(value.view))return null;return {...result,view:value.view??0};}
 if(!sourceID(value.caseId)||value.sourceHash!==undefined&&!sourceHash(value.sourceHash)||spec.frame==='lab'&&!pageTools.includes(value.tool))return null;
 if(spec.frame!=='lab'&&!['flowers-74','flowers-4'].includes(value.caseId))return null;
 return {...result,caseId:value.caseId,...(value.sourceHash?{sourceHash:value.sourceHash}:{}),...(spec.frame==='lab'?{tool:value.tool}:{}),...(['overview','detail','fused'].includes(value.branchMode)?{branchMode:value.branchMode}:{})};
}
export function readPageMemory(raw){
 const empty=()=>({schema:'leaflab.native-pages.v1',last:{tomato:'tomato',flowers:'lab'},tomato:null,savedFlower:null,lab:null,handoff:null});
 let value;try{value=typeof raw==='string'&&raw.length<16384?JSON.parse(raw):raw;}catch{return empty();}
 if(value?.schema!=='leaflab.native-pages.v1')return empty();const next=empty();
 for(const task of ['tomato','flowers'])if(WORKSPACES[task].scenes.includes(value.last?.[task]))next.last[task]=value.last[task];
 next.tomato=cleanPageSource(value.tomato,'tomato');next.lab=cleanPageSource(value.lab,'flowers');
 const saved=cleanPageSource(value.savedFlower,'flowers');next.savedFlower=['flowers-74','flowers-4'].includes(saved?.caseId)?saved:null;
 next.handoff=cleanPageRequest(value.handoff);return next;
}
export function rememberPage(memory,engine,scene,context){
 const spec=sceneSpec(scene);if(spec.frame!==engine||spec.task!==context?.task||context.locked||context.verified===false)throw new Error('The current page/source is not confirmed.');
 const next=readPageMemory(memory),source=cleanPageSource(context,spec.task);if(!source)throw new Error('The source identity cannot be retained.');
 next.last[spec.task]=scene;if(engine==='lab')next.lab=source;else if(spec.task==='tomato')next.tomato=source;else if(['flowers-74','flowers-4'].includes(source.caseId))next.savedFlower=source;return next;
}
export function pageRequest(memory,scene,current={},options={}){
 const spec=sceneSpec(scene),saved=readPageMemory(memory);if(current.locked)throw new Error('Finish or recover the existing request before leaving this image.');
 if(options.arriving&&!options.verifiedArrival&&saved.handoff?.scene===scene&&(!options.tool||saved.handoff.tool===options.tool))return structuredClone(saved.handoff);
 if(spec.task==='tomato')return {scene,view:current.task==='tomato'&&current.mode==='native'?current.view??0:saved.tomato?.view??0};
 let source=options.verifiedArrival?current:spec.frame==='lab'&&current.scene==='study'?(saved.lab||current):options.arriving&&spec.frame==='lab'?(saved.lab||current):current.task==='flowers'?current:spec.frame==='lab'?(saved.lab||saved.savedFlower):saved.savedFlower;
 source=source?.caseId?source:{task:'flowers',caseId:'flowers-74'};
 // Cohort evidence is not a receipt for the current photograph. Its retained
 // rendering context must neither gate access nor replace the workshop source.
 if(scene==='study'&&(!['flowers-74','flowers-4'].includes(source.caseId)||source.verified===false))source=saved.savedFlower||{task:'flowers',caseId:'flowers-74'};
 if(spec.frame!=='lab'&&(!['flowers-74','flowers-4'].includes(source.caseId)||source.verified===false)){
  if(!options.savedExample){const error=new Error('This image has no saved teaching/branch result. Keep it, or explicitly open a saved teaching example.');error.code='saved-source-required';error.scene=scene;throw error;}
  source=saved.savedFlower||{task:'flowers',caseId:'flowers-74'};
 }
 const request={scene,caseId:source.caseId,...(source.sourceHash?{sourceHash:source.sourceHash}:{}),...(spec.frame==='lab'?{tool:scene==='anatomy'?'compare':options.tool||saved.lab?.tool||source.tool||'bench'}:{}),...(scene==='branches'&&source.branchMode?{branchMode:source.branchMode}:{})};
 const checked=cleanPageRequest(request);if(!checked)throw new Error('The exact page/source request is invalid.');return checked;
}
const retained=id=>['flowers-74','flowers-4'].includes(id);
/** Coordinates read-only scene changes. Child engines own all results and work. */
export class DemoFlow{
 constructor({load,display}){this.load=load;this.display=display;this.bridges=new Map();this.current=null;this.busy=false;this.lastFlower='flowers-74';this.lastLabTool='bench';this.lastLabContext=null;this.lastScenes={tomato:'tomato',flowers:'lab'};this.error=null;this.unconfirmed=false;this.confirmedContext=null;}
 context(){const spec=this.current&&sceneSpec(this.current);return spec?this.bridges.get(spec.frame)?.getContext():null;}
 get recoveryAccess(){return Boolean(this.unconfirmed&&this.current==='lab'&&this.context()?.locked);}
 frameOperable(frame){return Boolean(this.current&&sceneSpec(this.current).frame===frame&&(!this.unconfirmed||this.recoveryAccess));}
 async goWorkspace(task){if(!Object.hasOwn(WORKSPACES,task))throw new Error('Unknown plant workspace.');this.observe();return this.go(this.lastScenes[task]);}
 observe(){
  if(this.busy||this.unconfirmed||!this.current)return false;
  const context=this.context(),scene=context?.scene,current=sceneSpec(this.current);
  if(context?.locked||context?.verified===false||!Object.hasOwn(SCENES,scene)||scene===this.current)return false;
  const observed=sceneSpec(scene);if(observed.frame!==current.frame||observed.task!==context.task)return false;
  this.current=scene;this.lastScenes[observed.task]=scene;this.confirmedContext=structuredClone(context);this.display(scene,context);return true;
 }
 async go(scene,{savedExample=false,tool}={}){
  const spec=sceneSpec(scene);if(this.busy)throw new Error('A scene is still opening. Keep the current selection.');this.observe();
  const origin=this.current,originFrame=origin&&sceneSpec(origin).frame,originBridge=this.bridges.get(originFrame);
  const actual=this.context(),before=this.unconfirmed?this.confirmedContext:actual;
  if(actual?.locked)throw new Error('Finish or recover the existing request before leaving this image.');
  if(!this.unconfirmed&&before&&before.verified!==false)this.confirmedContext=structuredClone(before);
  if(originFrame==='lab'&&before?.verified!==false){this.lastLabContext=structuredClone(before);if(before?.tool)this.lastLabTool=before.tool;}
  const carried=scene==='lab'&&before?.task!=='flowers'&&this.lastLabContext?this.lastLabContext:before;
  let caseId=carried?.task==='flowers'?carried.caseId:this.lastFlower;
  if(['flowers','branches','mixer','study'].includes(scene)&&(!retained(caseId)||before?.verified===false)){
   if(!savedExample){const error=new Error('This photograph has no retained teaching or branch receipt. Keep investigating it, or explicitly open the saved teaching example.');error.code='saved-source-required';error.scene=scene;throw error;}
   caseId=this.lastFlower;
  }
  if(retained(caseId))this.lastFlower=caseId;
  this.busy=true;this.error=null;let touched=false;
  const departure=()=>{if(originBridge?.getContext()?.locked)throw new Error('The source owner now has an active request. Stay with it until recovered.');};
  try{
   if(originFrame&&originFrame!==spec.frame)originBridge.suspend?.();
   if(!this.bridges.has(spec.frame))this.bridges.set(spec.frame,await this.load(spec.frame));
   departure();
   const bridge=this.bridges.get(spec.frame),request={scene,caseId:spec.task==='tomato'?undefined:caseId};
   if(spec.task==='flowers'&&carried?.task==='flowers'&&carried.caseId===caseId&&carried.sourceHash)request.sourceHash=carried.sourceHash;
   if(scene==='lab')request.tool=tool||this.lastLabTool;
   touched=true;await bridge.open(request);departure();const context=bridge.getContext();
   if(context?.locked||context?.task!==spec.task||spec.task==='flowers'&&context?.caseId!==caseId||request.sourceHash&&request.sourceHash!==context.sourceHash)throw new Error('The requested exact photograph/hash was not confirmed. No different result was substituted.');
   if(scene==='lab'){this.lastLabTool=context.tool||request.tool;this.lastLabContext=structuredClone(context);}
   this.current=scene;this.lastScenes[spec.task]=scene;this.unconfirmed=false;this.confirmedContext=structuredClone(context);this.display(scene,context);return context;
  }catch(error){
   this.error=error;
   if(touched&&origin&&originFrame===spec.frame){
    this.unconfirmed=true;
    if(!originBridge.getContext()?.locked){try{
     const previous={scene:origin,caseId:before?.caseId,sourceHash:before?.sourceHash};if(origin==='lab')previous.tool=this.lastLabTool;
     await originBridge.open(previous);const restored=originBridge.getContext();
     if(restored.locked||restored.caseId!==before.caseId||before.sourceHash&&restored.sourceHash!==before.sourceHash)throw new Error('Previous source not confirmed');
     this.unconfirmed=false;this.confirmedContext=structuredClone(restored);this.display(origin,restored);
    }catch{error.message+=' The previous scene could not be rejoined. Choose a scene above; this view is unconfirmed.';}}
   }
   throw error;
  }finally{this.busy=false;}
 }
}
