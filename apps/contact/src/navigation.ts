import type {Task} from './live';
import {demoEntry} from './demo-experience/state';
import {CONTEXT_TRIAL_PATH,contextTrialSelection} from './context-trial';
import {savedTrialSelection} from './claim-test/selectors';
import type {StudioHistorySnapshot,StudioPosition,StudioReturnFrame} from './demo-experience/state';
import type {NavigationOptions} from './types';
export type Mode='Observe'|'Compare'|'Evidence'|'Record';
export type ContentScope=Task|'all'|'historical'|'unknown';
export type PageKind='home'|'overview'|'chapter'|'application'|'outcomes'|'fixed'|'adaptive'|'supplement'|'live'|'result'|'inputs'|'cases'|'method'|'archive'|'stage'|'receipt'|'system'|'resolving'|'unavailable'|'project'|'conclusion'|'context-trial'|'public-check'|'challenge'|'saved-trial'|'light-table'|'field-guide';
export type RouteBinding={jobId?:string;jobTask?:Task;recordId?:string;recordTask?:string};
export type ResolvedRoute={route:string;query:URLSearchParams;path:string;kind:PageKind;scope:ContentScope;chapter?:string;itemId?:string;itemKind?:'job'|'catalog'|'receipt';notice?:string};
const application='/tomato/chapters/application-comparison';
const adaptiveWorkbenchKeys=['bench_mode','bench_metric','bench_seed','bench_arm'];
const chapters=['reference-comparisons','refinement-reliability','continuation-controls','application-comparison'];
const jobPattern=/^[a-f0-9]{32}$/,stagePattern=/^[a-z][a-z0-9_]{0,79}$/;
/** Named case entry selects a destination; Back/Resume explicitly restore one.
 * Other navigation keeps its existing useful remembered-position behavior. */
export function navigationPositionTarget(path:string,options:NavigationOptions|undefined,frame:StudioReturnFrame|undefined,remembered:StudioPosition|undefined){
 if(options?.restore)return frame?.path===path?frame.position:remembered;
 const [route,raw='']=path.split('?'),outcome=new URLSearchParams(raw).get('case_outcome');
 if(['/flowers/phases/fixed','/evidence/fixed'].includes(route)&&(outcome==='correction'||outcome==='regression'))return undefined;
 return remembered;
}
export function objectTask(value?:string):Task|undefined {
  if(value==='tomato'||value==='tomato_three_disease')return 'tomato';
  if(value==='flowers'||value==='flowers102')return 'flowers';
}
const sourceScope=(value?:string):ContentScope=>objectTask(value)||(value==='historical'?'historical':'unknown');
const studyPrefix=(scope:ContentScope)=>scope==='tomato'||scope==='flowers'?'/'+scope:'/research';
function copySelectors(input:URLSearchParams,keys:string[]){
  const out=new URLSearchParams();for(const key of keys){const value=input.get(key);if(value!==null&&value.length<=200&&!/[\x00-\x1f\x7f]/.test(value))out.set(key,value);}return out;
}
function fixedClassSelector(query:URLSearchParams){const value=query.get('class_id');if(value!==null&&(!/^(?:0|[1-9]\d{0,2})$/.test(value)||Number(value)>101))query.delete('class_id');return query;}
function decodeSegment(value:string){try{const decoded=decodeURIComponent(value);return decoded.includes('/')||/[\x00-\x1f\x7f]/.test(decoded)?'':decoded;}catch{return '';}}
/** Pure navigation only. Dynamic identity must be admitted by the caller from
 * the exact known job/record; a study prefix or preference is never authority. */
export function resolveRoute(hash:string,binding:RouteBinding={}):ResolvedRoute {
  const clean=hash.replace(/^#/,'');const split=clean.indexOf('?');
  let route=(split<0?clean:clean.slice(0,split))||'/';
  let query=new URLSearchParams(split<0?'':clean.slice(split+1)),notice:string|undefined;
  const original=route;
  const finish=(kind:PageKind,scope:ContentScope,extra:Partial<ResolvedRoute>={}):ResolvedRoute=>{
    const path=route+(query.size?'?'+query:'');return {route,query,path,kind,scope,notice,...extra};
  };
  const home=(message?:string)=>{route='/';query=new URLSearchParams();notice=message;return finish('home','all');};
  if(route==='/bench'){const task=query.get('task');if(task!=='tomato'&&task!=='flowers')return home('Choose a study.');route='/'+task+'/live';}
  if(route==='/evidence'){const task=query.get('task');if(task!=='tomato'&&task!=='flowers')return home();route='/'+task;query=new URLSearchParams();}
  if(route==='/cases'||route.startsWith('/cases/'))route='/flowers'+route;
  if(route==='/compare/tomato')route=application+'/outcomes';
  if(route==='/evidence/tomato'){
    const paired=query.get('view')==='paired'||query.has('outcome')||query.get('pinned')==='paired';
    route=application+(paired?'/outcomes':'');
    if(!paired&&!['runs','disease','source','errors'].includes(query.get('lens')||'')){
      const lens:Record<string,string>={classes:'disease',sources:'source',models:'runs'};query.set('lens',lens[query.get('view')||'']||'runs');
    }
  }
  const oldEvidence:Record<string,string>={'/evidence/fixed':'/flowers/phases/fixed','/evidence/adaptive':'/flowers/phases/adaptive','/evidence/bridge':'/flowers/supplement'};
  route=oldEvidence[route]||route;
  if(route==='/atlas'){
    const task=query.get('task');route=task==='tomato'||task==='flowers'?'/'+task+'/archive':'/research';
    if(task!=='historical'&&task!=='all')query.delete('task');
  }
  if(route==='/method'){
    const context=query.get('context');
    if(context&& !['tomato','fixed','adaptive'].includes(context))return home('Unsupported method context.');
    if(context==='tomato'){route='/tomato/method';query.delete('context');if(!query.has('layer'))query.set('layer','training');}
    else {route='/flowers/method';query.set('context',context==='adaptive'?'adaptive':'fixed');if(!query.has('arm'))query.set('arm','b');if(!query.has('layer'))query.set('layer','training');}
  }
  if(route==='/')return home();
  if(route==='/map'||route==='/conclusion'){query=new URLSearchParams();return finish(route==='/map'?'project':'conclusion','all');}
  if(route==='/system'){query=new URLSearchParams();return finish('system','all');}
  if(route==='/tomato/light-table'){
    const requested=query.get('tool')||'microscope',known=['surroundings','microscope','teaching','flowers'].includes(requested);
    query=new URLSearchParams({tool:known?requested:'microscope'});
    if(!known)notice='Unknown instrument. Opening the Tomato crop comparison.';
    return finish('light-table',['flowers','teaching'].includes(query.get('tool')!)?'flowers':'tomato');
  }
  const prefix=/^\/(tomato|flowers)(?:\/|$)/.exec(route)?.[1] as Task|undefined;
  if(prefix&&route==='/'+prefix+'/guide'){query=new URLSearchParams();return finish('field-guide',prefix);}
  if(prefix&&query.has('task')){if(query.get('task')!==prefix)notice='The page’s study was retained.';query.delete('task');}
  const job=/^\/(?:bench\/jobs|(?:tomato|flowers)\/live\/jobs)\/([^/]+)(\/views|\/inputs)?$/.exec(route);
  if(job){
    const id=job[1];query=copySelectors(query,['view','class']);
    if(!jobPattern.test(id))return finish('unavailable',prefix||'unknown');
    if(binding.jobId!==id||!binding.jobTask)return finish('resolving','unknown',{itemId:id,itemKind:'job'});
    const inputs=Boolean(job[2])&&binding.jobTask==='flowers';route='/'+binding.jobTask+'/live/jobs/'+id+(inputs?'/inputs':'');
    if(job[2]&&binding.jobTask==='tomato')notice='Captured inputs are not supplied for this job.';
    return finish(inputs?'inputs':'result',binding.jobTask,{itemId:id,itemKind:'job'});
  }
  const stage=/^\/(?:atlas|(?:tomato|flowers|research)\/stages)\/([^/]+)$/.exec(route);
  if(stage){
    const id=decodeSegment(stage[1]);query=new URLSearchParams();
    if(!stagePattern.test(id))return finish('unavailable',prefix||'unknown');
    const scope=binding.recordId===id?sourceScope(binding.recordTask):'unknown';
    if(scope==='unknown')return finish('resolving','unknown',{itemId:id,itemKind:'catalog'});
    route=studyPrefix(scope)+'/stages/'+encodeURIComponent(id);return finish('stage',scope,{itemId:id,itemKind:'catalog'});
  }
  const receipt=/^\/(?:record|(?:tomato|flowers|research)\/records)\/([^/]+)$/.exec(route);
  if(receipt){
    const id=decodeSegment(receipt[1]),separator=id.indexOf(':'),kind=id.slice(0,separator),key=id.slice(separator+1);
    if(separator<1||!key||!['job','case','study','bridge','catalog','tomato-record'].includes(kind)||!/^[a-zA-Z0-9_-]+$/.test(key)||key.length>(kind==='tomato-record'?180:128)||(kind==='job'&&!jobPattern.test(key)))return finish('unavailable',prefix||'unknown');
    let scope:ContentScope='unknown';
    if(id==='study:tomato_case'||kind==='tomato-record')scope='tomato';
    else if(['study:flowers_fixed','study:flowers_adaptive','bridge:flowers_adaptive_bridge'].includes(id)||kind==='case')scope='flowers';
    else if(kind==='job'&&binding.jobId===key)scope=binding.jobTask||'unknown';
    else if(kind==='catalog'&&binding.recordId===id)scope=sourceScope(binding.recordTask);
    if(scope==='unknown')return finish('resolving','unknown',{itemId:id,itemKind:'receipt'});
    query=copySelectors(query,['contrast','population','metric','mode','seed','scale','gate','cost_view','method','view','outcome','disease','source',...(id==='study:flowers_fixed'?['class_id']:id==='study:flowers_adaptive'?adaptiveWorkbenchKeys:[])]);fixedClassSelector(query);
    route=studyPrefix(scope)+'/records/'+encodeURIComponent(id);return finish('receipt',scope,{itemId:id,itemKind:'receipt'});
  }
  if(route===CONTEXT_TRIAL_PATH){
    const selection=contextTrialSelection(query);query=new URLSearchParams({case:selection.caseId,background:selection.background});
    notice=selection.notice||notice;return finish('context-trial','tomato');
  }
  if(route==='/tomato/public-check'){query=copySelectors(query,['case']);return finish('public-check','tomato');}
  if(route==='/tomato/claim-test'){
    query=copySelectors(query,['case','comparison','turn','panel','predict']);
    let selected:ReturnType<typeof savedTrialSelection>;
    try{selected=savedTrialSelection(query);}catch{
      notice='This saved case, comparison or presentation turn is unavailable. No result was substituted.';return finish('unavailable','tomato');
    }
    query.set('case',selected.caseId);query.set('comparison',selected.comparisonId);return finish('saved-trial','tomato');
  }
  if(route==='/tomato/challenge'){query=copySelectors(query,['case']);return finish('challenge','tomato');}
  if(route==='/tomato'||route==='/flowers'){query=new URLSearchParams();return finish('overview',prefix!);}
  const chapter=/^\/tomato\/chapters\/([^/]+)$/.exec(route);
  if(chapter){
    if(!chapters.includes(chapter[1]))return finish('unavailable','tomato');
    if(chapter[1]==='application-comparison'){
      query=copySelectors(query,['lens','metric','sort','seed']);if(!['runs','disease','source','errors'].includes(query.get('lens')||''))query.set('lens','runs');
      return finish('application','tomato',{chapter:chapter[1]});
    }
    query=copySelectors(query,['selected','panel','metric','group']);return finish('chapter','tomato',{chapter:chapter[1]});
  }
  if(route===application+'/outcomes'){
    query=copySelectors(query,['outcome','disease','source','record','records','metric','sort','seed','view','inspect','columns']);if(query.has('seed')&&!['17','29','43'].includes(query.get('seed')!))query.delete('seed');
    const aliases:Record<string,string>={both_correct:'both-correct',compact_only:'compact-only',compact_only_correct:'compact-only',qwen_only:'qwen-only',qwen43_only_correct:'qwen-only',both_wrong:'both-wrong'};
    const raw=query.get('outcome')||'all',value=aliases[raw]||raw;
    if(!['all','both-correct','compact-only','qwen-only','both-wrong'].includes(value))notice='Unknown outcome reset to all.';
    query.set('outcome',['all','both-correct','compact-only','qwen-only','both-wrong'].includes(value)?value:'all');return finish('outcomes','tomato',{chapter:'application-comparison'});
  }
  if(route==='/flowers/foundations'){query=copySelectors(query,['selected']);return finish('chapter','flowers',{chapter:'foundations'});}
  if(route==='/flowers/phases/fixed'){query=fixedClassSelector(copySelectors(query,['population','contrast','mode','score','seed','scale','class_id','case_outcome','case_seed','case_page','case_record','case_related']));return finish('fixed','flowers',{chapter:'fixed'});}
  if(route==='/flowers/phases/adaptive'){query=copySelectors(query,['gate','cost_view','seed','method',...adaptiveWorkbenchKeys]);return finish('adaptive','flowers',{chapter:'adaptive'});}
  if(route==='/flowers/supplement'){query=copySelectors(query,['view','contrast','metric','seed']);return finish('supplement','flowers',{chapter:'bridge'});}
  if(prefix&&route==='/'+prefix+'/live'){query=new URLSearchParams();return finish('live',prefix);}
  if(route==='/flowers/cases'||/^\/flowers\/cases\/[a-zA-Z0-9_-]{1,128}$/.test(route)){query=new URLSearchParams();return finish('cases','flowers');}
  if(prefix&&route==='/'+prefix+'/method'){
    query=copySelectors(query,['context','arm','layer']);query.set('layer',query.get('layer')==='training'?'training':query.get('layer')==='deployment'?'deployment':prefix==='tomato'?'deployment':'training');
    if(prefix==='tomato'){query.delete('context');query.delete('arm');}
    else {query.set('context',query.get('context')==='adaptive'?'adaptive':'fixed');if(query.get('context')==='fixed')query.set('arm',['a','b','c','d'].includes(query.get('arm')||'')?query.get('arm')!:'b');else query.delete('arm');}
    return finish('method',prefix);
  }
  if(route==='/research'||prefix&&route==='/'+prefix+'/archive'){
    query=copySelectors(query,['task','q','status','order','selected']);if(prefix)query.delete('task');else if(!['all','tomato','flowers','historical'].includes(query.get('task')||''))query.delete('task');
    return finish('archive',prefix||query.get('task') as ContentScope||'all');
  }
  if(prefix)return finish('unavailable',prefix,{notice:'This study destination is not available.'});
  return home(original==='/'?undefined:'This destination is not available. Choose a study.');
}
export function parseRoute(hash:string,_preference:Task='tomato'){return resolveRoute(hash);}
// Retained compatibility exports; these are not the app hierarchy.
export function modeForRoute(route:string):Mode{return /cases|outcomes|compare/.test(route)?'Compare':/evidence|chapters|phases|supplement/.test(route)?'Evidence':/atlas|method|record|archive|stages/.test(route)?'Record':'Observe';}
export function routeScope(route:string,query:URLSearchParams,binding:{jobTask?:Task;recordTask?:string}={},_preference:Task='tomato'):ContentScope {
  const job=/\/jobs\/([a-f0-9]{32})/.exec(route)?.[1],record=/\/(?:record|records|atlas|stages)\/([^/]+)$/.exec(route)?.[1];
  return resolveRoute(route+(query.size?'?'+query:''),{...binding,jobId:job,recordId:record?decodeSegment(record):undefined}).scope;
}
export function modeDestination(task:Task,mode:Mode){return mode==='Observe'?'/'+task+'/live':mode==='Compare'?task==='tomato'?application+'/outcomes':'/flowers/cases':mode==='Evidence'?'/'+task:'/'+task+'/archive';}
export function taskSwitchDestination(task:Task,_route:string,_query:URLSearchParams,_remembered?:string){return '/'+task;}
export function receiptContextTitle(receipt:{id:string;title:string}|undefined,currentId:string){return receipt?.id===currentId?receipt.title:'Requested record · not available in this page';}
export function pageTitle(route:string){
  if(route==='/tomato/guide'||route==='/flowers/guide')return 'Field Guide · LeafLab';
  if(route==='/tomato/light-table')return 'The Seeing & Teaching Lab · LeafLab';
  if(route==='/tomato/claim-test')return 'Saved Claim Test · LeafLab Research Studio';
  if(route==='/tomato/challenge')return 'Challenge the Tomato specialist · LeafLab Research Studio';
  if(route==='/tomato/public-check')return 'Tomato public-photo diagnostic · LeafLab Research Studio';
  if(route===CONTEXT_TRIAL_PATH)return 'Context Trial · LeafLab Research Studio';
  if(route==='/map')return 'Project map · LeafLab Research Studio';
  if(route==='/conclusion')return 'Scoped conclusion · LeafLab Research Studio';
  const exact:Record<string,string>={'/':'Research home','/tomato':'Tomato study','/flowers':'Flowers study','/bench':'Specimen bench','/system':'Readiness','/method':'Method blueprint','/atlas':'Research atlas','/evidence/fixed':'Teaching contrast bench',[application]:'Tomato application comparison',[application+'/outcomes']:'Tomato outcomes','/flowers/phases/fixed':'Teaching contrast bench','/flowers/phases/adaptive':'Adaptive gate board','/flowers/supplement':'Bridge comparator'};
  const title=exact[route]||(/(?:\/inputs|\/views)$/.test(route)?'View table':/\/jobs\//.test(route)?'Specimen result':/\/(?:record|records)\//.test(route)?'Evidence receipt':/\/cases(?:\/|$)/.test(route)?'Saved cases':/\/method$/.test(route)?'Method blueprint':/\/live$/.test(route)?'Specimen bench':/\/archive$|^\/research(?:\/stages\/[^/]+)?$|^\/atlas\//.test(route)?'Research atlas':/\/stages\//.test(route)?'Research stage':chapters.find(c=>route.endsWith('/'+c))?.replaceAll('-',' '));
  return title?title+' · CONTACT':'CONTACT · a LeafLab research instrument';
}
export function focusRouteWorkspace(route:string,previousRoute:string|undefined,receiptReturnTop:number|undefined,root:Pick<Document,'title'|'getElementById'|'querySelector'>&Partial<Pick<Document,'scrollingElement'|'documentElement'>>=document){
  root.title=pageTitle(route);const main=root.getElementById('main-workspace');
  const archive=/^(?:\/atlas(?:\/[^/]+)?|\/(?:tomato|flowers)\/(?:archive|stages\/[^/]+)|\/research(?:\/stages\/[^/]+)?)$/;
  if(receiptReturnTop===undefined&&previousRoute!==undefined&&archive.test(previousRoute)&&archive.test(route))return main;
  if(main)main.scrollTop=receiptReturnTop??0;
  const scrolling=root.scrollingElement||root.documentElement;if(scrolling){scrolling.scrollTop=0;scrolling.scrollLeft=0;}
  const heading=root.querySelector<HTMLElement>('main h1');if(heading){heading.tabIndex=-1;heading.focus({preventScroll:true});}return main;
}

const nestedScrollSelector='.table-scroll,.ev-table-scroll,.result-docket,[role="region"]';
/** Prefer declared source/record keys; semantic labels are bounded fallbacks.
 * Duplicate keys are deliberately omitted, never assigned by DOM position. */
function restorationNodes<T extends HTMLElement>(nodes:T[],kind:'detail'|'scroll'){
 const map=new Map<string,T>(),duplicates=new Set<string>();
 for(const node of nodes){
  const explicit=node.getAttribute?.('data-restore-id')||node.getAttribute?.('data-restore-key')||node.id;
  const semantic=kind==='detail'?node.querySelector?.('summary')?.textContent:node.getAttribute?.('aria-label');
  const label=(explicit||semantic?.trim().replace(/\s+/g,' ').slice(0,200))||'';
  if(!label)continue;
  const scoped=node.closest?.('[data-restore-scope]')?.getAttribute('data-restore-scope')||'';
  const key=kind+':'+scoped+':'+(explicit?'id:':'label:')+label;
  if(key.length>1024)continue;
  if(map.has(key)||duplicates.has(key)){map.delete(key);duplicates.add(key);}else map.set(key,node);
 }
 return map;
}
/** Both scroll owners are retained: desktop main pane and narrow/short document. */
export function readStudioPosition(root:Document=document,focusNode:HTMLElement|null=root.activeElement as HTMLElement):StudioPosition{
  const main=root.getElementById('main-workspace'),scrolling=root.scrollingElement||root.documentElement;
  const details=Array.from(main?.querySelectorAll('details')||[]),scrolls=Array.from(main?.querySelectorAll<HTMLElement>(nestedScrollSelector)||[]);
  const keyedDetails=restorationNodes(details,'detail'),keyedScrolls=restorationNodes(scrolls,'scroll');
  return {top:main?.scrollTop||0,documentScroll:{top:scrolling?.scrollTop||0,left:scrolling?.scrollLeft||0},focus:captureControl(focusNode),details:details.map(node=>node.open),scrolls:scrolls.map(node=>({top:node.scrollTop,left:node.scrollLeft})),
   ...(keyedDetails.size?{keyedDetails:Object.fromEntries([...keyedDetails].map(([key,node])=>[key,node.open]))}:{}),
   ...(keyedScrolls.size?{keyedScrolls:Object.fromEntries([...keyedScrolls].map(([key,node])=>[key,{top:node.scrollTop,left:node.scrollLeft}]))}:{})};
}
export function applyStudioPosition(saved:StudioPosition,main:HTMLElement|null,root:Pick<Document,'scrollingElement'|'documentElement'>=document){
  if(!main)return false;
  const details=Array.from(main.querySelectorAll('details')),scrolls=Array.from(main.querySelectorAll<HTMLElement>(nestedScrollSelector));
  const keyedDetails=restorationNodes(details,'detail'),keyedScrolls=restorationNodes(scrolls,'scroll');let keyedReady=true;
  // Reopen layout before assigning coordinates: collapsed content clamps scrollTop.
  if(saved.keyedDetails){for(const [key,open] of Object.entries(saved.keyedDetails)){const node=keyedDetails.get(key);if(node)node.open=open;else keyedReady=false;}}
  else saved.details?.forEach((open,index)=>{if(details[index]&&details[index].open!==open)details[index].open=open;});
  if(saved.keyedScrolls){for(const [key,value] of Object.entries(saved.keyedScrolls)){const node=keyedScrolls.get(key);if(node){node.scrollTop=value.top;node.scrollLeft=value.left;}else keyedReady=false;}}
  else saved.scrolls?.forEach((value,index)=>{if(scrolls[index]){scrolls[index].scrollTop=value.top;scrolls[index].scrollLeft=value.left;}});
  main.scrollTop=saved.top;
  const scrolling=root.scrollingElement||root.documentElement,documentPosition=saved.documentScroll;
  if(scrolling&&documentPosition){scrolling.scrollTop=documentPosition.top;scrolling.scrollLeft=documentPosition.left;}
  const close=(actual:number,expected:number)=>Math.abs(actual-expected)<1;
  const detailReady=saved.keyedDetails?keyedReady&&Object.keys(saved.keyedDetails).length===(saved.details?.length??Object.keys(saved.keyedDetails).length):details.length>=(saved.details?.length||0);
  const scrollReady=saved.keyedScrolls?Object.keys(saved.keyedScrolls).length===(saved.scrolls?.length??Object.keys(saved.keyedScrolls).length)&&Object.entries(saved.keyedScrolls).every(([key,value])=>{const node=keyedScrolls.get(key);return node&&close(node.scrollTop,value.top)&&close(node.scrollLeft,value.left);}):(saved.scrolls||[]).every((value,index)=>scrolls[index]&&close(scrolls[index].scrollTop,value.top)&&close(scrolls[index].scrollLeft,value.left));
  return keyedReady&&detailReady&&scrollReady&&close(main.scrollTop,saved.top)&&(!documentPosition||Boolean(scrolling&&close(scrolling.scrollTop,documentPosition.top)&&close(scrolling.scrollLeft,documentPosition.left)));
}

type StudioRestoreHost=Pick<Window,'requestAnimationFrame'|'cancelAnimationFrame'|'setTimeout'|'clearTimeout'>&{MutationObserver:typeof MutationObserver};
/** Wait for keyed saved-view readiness, coalesced and bounded; user intent wins. */
export function watchStudioRestoration(main:HTMLElement|null,restore:()=>boolean,host:StudioRestoreHost=window,options:{onLimited?:()=>void}={}){
  if(!main){restore();return()=>{};}
  let stopped=false,restoring=false,frame:number|undefined,timer:number|undefined;
  const fonts=main.ownerDocument.fonts;let fontsSettled=!fonts||fonts.status==='loaded';
  const observer=new host.MutationObserver(schedule);
  const intents=['wheel','pointerdown','keydown','touchstart'] as const;
  const intent=(event:Event)=>{if(event.isTrusted&&!restoring)stop();};
  function stop(){
    if(stopped)return;stopped=true;observer.disconnect();main!.removeEventListener('load',schedule,true);
    for(const name of intents)main!.ownerDocument.removeEventListener?.(name,intent,true);
    if(frame!==undefined)host.cancelAnimationFrame(frame);if(timer!==undefined)host.clearTimeout(timer);frame=undefined;timer=undefined;
  }
  function schedule(){
    if(stopped||frame!==undefined)return;
    frame=host.requestAnimationFrame(()=>{frame=undefined;if(stopped||main!.querySelector?.('[data-research-ready="false"],[data-view-ready="false"],[data-restore-pending="true"]'))return;
     restoring=true;let ready=false;try{ready=restore();}finally{restoring=false;}if(ready&&fontsSettled)stop();});
  }
  observer.observe(main,{childList:true,subtree:true,attributes:true,attributeFilter:['style','width','height','data-research-ready','data-view-ready','data-restore-pending','aria-busy']});
  main.addEventListener('load',schedule,true);for(const name of intents)main.ownerDocument.addEventListener?.(name,intent,{capture:true,passive:true});
  timer=host.setTimeout(()=>{if(!stopped)options.onLimited?.();stop();},20000);
  if(fonts&&!fontsSettled){const settled=()=>{fontsSettled=true;schedule();};void fonts.ready.then(settled,settled);}
  schedule();return stop;
}

type StudioHistoryEntry=StudioHistorySnapshot&{version:1;id:string};
type StudioHistoryHost=Pick<Window,'history'|'location'|'addEventListener'|'removeEventListener'>;
const studioHistoryKey='leaflabStudioNavigation';
/** Browser entries own their caller stack. Traversal restores; it never pushes a detour.
 * State contains UI metadata only. resolveRoute still admits every source/job identity.
 */
export function connectStudioHistory(read:()=>StudioHistorySnapshot,arrive:(snapshot:StudioHistorySnapshot)=>void,host:StudioHistoryHost=window,readPath=()=>demoEntry(host.location.hash).replace(/^#/,'')){
  let sequence=0;const session=Date.now().toString(36),recentPositions=new Map<string,StudioPosition>();
  const entry=(snapshot:StudioHistorySnapshot):StudioHistoryEntry=>({...snapshot,frames:snapshot.frames.slice(-16),version:1,id:session+'-'+sequence++});
  let active=entry(read()),presentationEpoch=active.presentationEpoch||0;
  const url=(path:string)=>host.location.pathname+host.location.search+'#'+path;
  const state=(value:StudioHistoryEntry)=>({...host.history.state,[studioHistoryKey]:value});
  const remember=(id:string,position:StudioPosition|undefined)=>{if(!position)return;recentPositions.delete(id);recentPositions.set(id,position);if(recentPositions.size>16)recentPositions.delete(recentPositions.keys().next().value!);};
  const replace=(value:StudioHistoryEntry)=>host.history.replaceState(state(value),'',url(value.path));
  replace(active);
  const previousScrollRestoration=host.history.scrollRestoration;host.history.scrollRestoration='manual';
  function change(){
    const defaultPath=readPath(),candidate=host.history.state?.[studioHistoryKey] as StudioHistoryEntry|undefined;
    // Default-entry normalization must not rewrite an explicit owned history entry.
    const rawPath=host.location.hash.replace(/^#/,''),path=candidate?.path===rawPath?rawPath:defaultPath;
    const owned=candidate?.version===1&&typeof candidate.id==='string'&&candidate.path===path&&Array.isArray(candidate.frames)&&candidate.frames.length<=16&&candidate.callers;
    if(owned&&candidate.id===active.id&&path===active.path)return; // popstate + hashchange describe one traversal.
    const from=read();remember(active.id,from.position);
    const stale=owned&&(candidate.presentationEpoch||0)<presentationEpoch;
    active=owned?{...candidate,position:recentPositions.get(candidate.id)||candidate.position}:entry({path,frames:[],callers:{...from.callers,depthActive:false},presentationEpoch});
    if(stale)active={...active,frames:[],questionHold:undefined,presentationEpoch,callers:{...active.callers,depthActive:false}};
    if(!owned||stale)replace(active);
    arrive({...active,frames:[...active.frames],callers:{...active.callers,depthActive:active.frames.length>0}});
  }
  host.addEventListener('popstate',change);host.addEventListener('hashchange',change);
  return {
    push(snapshot:StudioHistorySnapshot){
      const from=read();remember(active.id,from.position);replace({...active,...from,frames:from.frames.slice(-16)});
      presentationEpoch=Math.max(presentationEpoch,snapshot.presentationEpoch||0);active=entry({...snapshot,presentationEpoch});host.history.pushState(state(active),'',url(active.path));arrive(active);
    },
    replacePath(path:string){active={...active,...read(),path};replace(active);},
    dispose(){host.removeEventListener('popstate',change);host.removeEventListener('hashchange',change);host.history.scrollRestoration=previousScrollRestoration;},
  };
}
export function receiptContextPath(id:string,query:URLSearchParams,task?:string){
  const colon=id.indexOf(':'),kind=id.slice(0,colon),key=id.slice(colon+1),scope=sourceScope(task);
  if(kind==='study'){
    const routes:Record<string,string>={flowers_fixed:'/flowers/phases/fixed',flowers_adaptive:'/flowers/phases/adaptive',tomato_case:application};
    if(routes[key]){const q=new URLSearchParams(query);if(key==='flowers_fixed'&&q.has('metric')){q.set('score',q.get('metric')!);q.delete('metric');}return resolveRoute(routes[key]+(q.size?'?'+q:'')).path;}
  }
  if(kind==='case'&&/^[a-zA-Z0-9_-]+$/.test(key))return '/flowers/cases/'+key;
  if(kind==='bridge')return resolveRoute('/flowers/supplement'+(query.size?'?'+query:'')).path;
  if(kind==='catalog'&&stagePattern.test(key))return studyPrefix(scope)+'/stages/'+key;
  if(kind==='tomato-record'&&/^[a-zA-Z0-9_-]{1,180}$/.test(key)){const q=new URLSearchParams(query);q.set('record',key);q.set('records','open');return resolveRoute(application+'/outcomes?'+q).path;}
  if(kind==='job'&&jobPattern.test(key)&&objectTask(task))return '/'+objectTask(task)+'/live/jobs/'+key+(objectTask(task)==='flowers'?'/inputs':'');
  return scope==='tomato'||scope==='flowers'?'/'+scope:'/';
}
export function skipToWorkSurface(event:{preventDefault:()=>void},target:HTMLElement|null) {
  event.preventDefault();target?.focus({preventScroll:true});target?.scrollIntoView({block:'start'});
}
export type ControlIdentity={id:string;receipt:string|null;label:string|null;text:string;tag?:string};
function focusTargetText(node:HTMLElement){
  if(['input','select','textarea'].includes(node.tagName?.toLowerCase())){
    const label=(node as HTMLInputElement).labels?.[0];
    if(label)return Array.from(label.childNodes).filter(child=>child!==node&&!child.contains(node)).map(child=>child.textContent||'').join(' ').trim().slice(0,256);
  }
  return (node.textContent?.trim()||'').slice(0,256);
}
export function captureControl(node:HTMLElement|null):ControlIdentity|undefined {
  if(!node)return;
  const tag=node.tagName?.toLowerCase();if(tag==='body'||tag==='html')return;
  const id=node.id||'',receipt=node.getAttribute('data-receipt-id'),label=node.getAttribute('aria-label');
  if(id||receipt||label)return {id,receipt,label,text:''};
  if(tag==='main')return;
  const text=focusTargetText(node);if(!text)return;
  return {id,receipt,label,text,tag};
}
export function restoreControl(identity:ControlIdentity|undefined,root:Pick<Document,'getElementById'|'querySelectorAll'>=document) {
  if(!identity)return false;
  const node=identity.id?root.getElementById(identity.id):Array.from(root.querySelectorAll<HTMLElement>('main button,main a,main summary,main input,main select,main textarea,main [tabindex]')).find(n=>identity.receipt?n.getAttribute('data-receipt-id')===identity.receipt:identity.label?n.getAttribute('aria-label')===identity.label:Boolean(identity.text&&(!identity.tag||n.tagName?.toLowerCase()===identity.tag)&&focusTargetText(n)===identity.text));
  if(!node)return false;node.focus({preventScroll:true});return true;
}
