import {createElement,type ReactNode} from 'react';
import {resolveRoute} from './navigation';
import type {Navigate} from './types';

/** Explicit UI mode only. Framing, a message or a native/replay selector cannot enable it. */
export function workbenchEnabled(search:string){
 const values=new URLSearchParams(search).getAll('workbench');
 return values.length===1&&values[0]==='1';
}

const savedPages=new Set([
 '/','/research','/tomato','/flowers','/tomato/context-trial','/tomato/light-table',
 '/tomato/public-check','/tomato/claim-test','/tomato/archive','/flowers/archive',
 '/tomato/chapters/reference-comparisons','/tomato/chapters/refinement-reliability',
 '/tomato/chapters/continuation-controls','/tomato/chapters/application-comparison',
 '/tomato/chapters/application-comparison/outcomes','/flowers/foundations',
 '/flowers/phases/fixed','/flowers/phases/adaptive','/flowers/supplement',
 '/tomato/method','/flowers/method','/flowers/cases',
 '/evidence/fixed','/evidence/adaptive','/evidence/bridge','/evidence/tomato',
 '/compare/tomato','/method','/atlas','/cases',
]);

/** A saved-page allowlist, not a command interface. Reuse the router's selector
 * normalization; never admit native jobs, their receipts, uploads or live tools. */
export function savedEvidencePath(value:unknown):string|undefined {
 if(typeof value!=='string'||value.length>2048||!/^\/(?!\/)[\x21-\x7e]*$/.test(value)||/[#\\]/.test(value))return;
 let decoded:string;try{decoded=decodeURIComponent(value);}catch{return;}
 if(/[\x00-\x1f\x7f-\x9f#\\]/.test(decoded))return;
 const [route,raw='']=value.split('?'),query=new URLSearchParams(raw);
 if(route==='/tomato/light-table'){
  const tools=query.getAll('tool');
  if(tools.length!==1||!['surroundings','microscope','teaching','flowers'].includes(tools[0]))return;
 }
 const record=/^\/(?:record|(?:tomato|flowers|research)\/records)\/([^/]+)$/.exec(route);
 if(record&&!/^(?:study|bridge|case|catalog|tomato-record):/.test(decodeURIComponent(record[1])))return;
 const dynamic=Boolean(record)||/^\/(?:tomato|flowers|research)\/stages\/[a-z][a-z0-9_]{0,79}$/.test(route)||/^\/(?:flowers\/)?cases\/[a-zA-Z0-9_-]{1,128}$/.test(route);
 if(!savedPages.has(route)&&!dynamic)return;
 const resolved=resolveRoute(value);
 if(resolved.kind==='unavailable'||resolved.itemKind==='job')return;
 return resolved.path;
}

/** An unsupported embedded entry opens the saved index, never a native surface. */
export function workbenchEntry(hash:string,search:string){
 return workbenchEnabled(search)?'#'+(savedEvidencePath(hash.replace(/^#/,''))||'/research'):hash;
}

export interface WorkbenchEvidenceBridge {
 route:(path:string)=>void;
 returnToWorkbench:()=>void;
 dispose:()=>void;
}

/** One mounted frame; hide/show is owned by the parent and needs no reload here. */
export function connectWorkbenchEvidence(host:Window,navigate:(path:string)=>void,path:string,onMotion?:(reduced:boolean)=>void):WorkbenchEvidenceBridge {
 const connected=workbenchEnabled(host.location.search)&&host.parent!==host;
 let disposed=false,current=savedEvidencePath(path);
 const post=(message:object)=>{if(connected&&!disposed)host.parent.postMessage(message,host.location.origin);};
 const message=(event:MessageEvent)=>{
  if(disposed||event.source!==host.parent||event.origin!==host.location.origin)return;
  const data=event.data;
  if(!data||typeof data!=='object'||Array.isArray(data)||Object.keys(data).length!==2)return;
  if(data.type==='leaflab:evidence-motion'){
   if(typeof data.reduced==='boolean')onMotion?.(data.reduced);
   return;
  }
  if(data.type!=='leaflab:evidence-navigate')return;
  const target=savedEvidencePath(data.path);
  if(target){if(target!==current){current=target;navigate(target);}post({type:'leaflab:evidence-route',path:target});}
 };
 if(connected){host.addEventListener('message',message);const target=savedEvidencePath(path);if(target)post({type:'leaflab:evidence-ready',path:target});}
 return {
  route(next){const target=savedEvidencePath(next);if(target){current=target;post({type:'leaflab:evidence-route',path:target});}},
  returnToWorkbench(){post({type:'leaflab:evidence-return'});},
  dispose(){disposed=true;if(connected)host.removeEventListener('message',message);},
 };
}

/** Content and source returns stay real; only the duplicate outer chrome goes. */
export function WorkbenchEvidenceFrame({children,onReturn,returnPath,navigate,instrument=false,reducedMotion=false}:{children:ReactNode;onReturn:()=>void;returnPath?:string;navigate:Navigate;instrument?:boolean;reducedMotion?:boolean}){
 return createElement('div',{className:'contact-app evidence-table research-studio evidence-walk claim-test evidence-workspace workbench-evidence'+(instrument?' workbench-evidence--instrument':''),'data-reduce-motion':reducedMotion},
  createElement('header',{className:'workbench-evidence-context'},
   createElement('span',null,'Retained research · separate study scopes'),
   createElement('div',null,
    returnPath&&createElement('button',{onClick:()=>navigate(returnPath,{restore:true})},'Return to exact research view ↩'),
    createElement('button',{onClick:onReturn},'Return to image workbench ↩'))),
  instrument?children:createElement('div',{className:'application-body'},
   createElement('main',{id:'main-workspace',tabIndex:-1},children)));
}
