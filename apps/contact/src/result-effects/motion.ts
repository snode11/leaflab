import {useLayoutEffect,useRef} from 'react';
import {useResultPresentation} from './context';

export type VisualTicket=Readonly<{binding:string;revision:number}>;
type VisualHandle={cancel:()=>void};
export type VisualKind='score'|'panel'|'emphasis';
export const MOTION_MS=Object.freeze({score:260,panel:300,emphasis:120});

/** This controller has no reference to a scientific session, network or job. */
export class VisualEffectCoordinator{
 private revision=0;private active?:VisualTicket;private handles=new Set<VisualHandle>();
 begin(binding:string){this.cancel();const ticket=Object.freeze({binding,revision:++this.revision});this.active=ticket;return ticket;}
 isCurrent(ticket:VisualTicket){return this.active===ticket;}
 track(ticket:VisualTicket,handle:VisualHandle){if(!this.isCurrent(ticket)){try{handle.cancel();}catch{/* cleanup cannot erase a result */}return false;}this.handles.add(handle);return true;}
 settle(ticket:VisualTicket,visualOnly:()=>void){if(!this.isCurrent(ticket))return false;visualOnly();return true;}
 cancel(){this.active=undefined;this.revision++;const old=[...this.handles];this.handles.clear();for(const handle of old)try{handle.cancel();}catch{/* expected animation cancellation must not affect data */}}
}

/** Final data/geometry is always rendered; only visual connectors/surfaces move. */
export function useBoundVisual<T extends Element>(binding:string,kind:VisualKind,replay=0){
 const ref=useRef<T|null>(null),coordinator=useRef(new VisualEffectCoordinator()),{store}=useResultPresentation();
 useLayoutEffect(()=>{
  const element=ref.current;if(!element||!binding)return;
  const doc=element.ownerDocument,win=doc.defaultView;if(!win)return;
  const engine=coordinator.current,ticket=engine.begin(kind+':'+binding);
  const shell=element.closest('[data-reduce-motion]');
  const media=typeof win.matchMedia==='function'?win.matchMedia('(prefers-reduced-motion: reduce)'):undefined;
  const settle=()=>{engine.cancel();element.setAttribute('data-result-effect-phase','settled');};
  const reduced=()=>Boolean(media?.matches||shell?.getAttribute('data-reduce-motion')==='true');
  const preference=()=>{if(reduced())settle();};
  const hidden=()=>{if(doc.hidden)settle();};
  element.setAttribute('data-result-effect-binding',binding);
  element.setAttribute('data-result-effect-kind',kind);
  element.setAttribute('data-result-effect-phase','settled');
  const observer=shell?new MutationObserver(preference):undefined;
  observer?.observe(shell!,{attributes:true,attributeFilter:['data-reduce-motion']});
  media?.addEventListener('change',preference);doc.addEventListener('visibilitychange',hidden);win.addEventListener('resize',settle,{passive:true});
  const play=store.claimMotion(kind+':'+binding,replay);
  const animations:Animation[]=[];
  if(play&&!reduced()&&!doc.hidden){
   const nodes=kind==='score'?[...(element.matches('[data-score-connector]')?[element]:[]),...element.querySelectorAll('[data-score-connector]')]:[element];
   for(const node of nodes){
    if(typeof node.animate!=='function')continue;
    const frames:Keyframe[]=kind==='score'?[{strokeDasharray:'1',strokeDashoffset:'1'},{strokeDasharray:'1',strokeDashoffset:'0'}]:kind==='panel'?[{transform:'translateY(8px)'},{transform:'translateY(0)'}]:[{boxShadow:'0 0 0 2px rgba(131,101,157,.28)'},{boxShadow:'0 0 0 2px rgba(131,101,157,0)'}];
    const animation=node.animate(frames,{duration:MOTION_MS[kind],easing:'cubic-bezier(.2,.7,.2,1)',fill:'none'});
    engine.track(ticket,animation);animations.push(animation);
   }
   if(animations.length){
    element.setAttribute('data-result-effect-phase','revealing');
    void Promise.all(animations.map(a=>a.finished.catch(()=>undefined))).then(()=>engine.settle(ticket,()=>element.setAttribute('data-result-effect-phase','settled')));
   }
  }
  return()=>{engine.cancel();observer?.disconnect();media?.removeEventListener('change',preference);doc.removeEventListener('visibilitychange',hidden);win.removeEventListener('resize',settle);};
 },[binding,kind,replay,store]);
 return ref;
}
