import {useLayoutEffect,useRef} from 'react';
import type {ExperimentResult} from '../experiment-studio/session';
import {VisualEffectCoordinator} from '../result-effects/motion';
import {useResultPresentation} from '../result-effects/context';
import type {ResultPresentationStore} from '../result-effects/presentation';

type Box={left:number;top:number;width:number;height:number};
export function captureFlight(bounds:number[],width:number,height:number,source:Box,target:Box){
 if(width<=0||height<=0||source.width<=0||source.height<=0||target.width<=0||target.height<=0)return;
 return {translateX:source.left+bounds[0]/width*source.width-target.left,translateY:source.top+bounds[1]/height*source.height-target.top,scaleX:(bounds[2]-bounds[0])/width*source.width/target.width,scaleY:(bounds[3]-bounds[1])/height*source.height/target.height};
}

export type TraceIntent={binding:string;revision:number;reason:'select'|'replay'};
export type PixelFlight=Box&{translateX:number;translateY:number;scaleX:number;scaleY:number};
const imageURI=(image:{mime:string;data_base64:string})=>'data:'+image.mime+';base64,'+image.data_base64;
export function readyTraceImage(image:HTMLImageElement|null):image is HTMLImageElement{
 return Boolean(image?.complete&&image.naturalWidth>0&&image.naturalHeight>0);
}
export function captureTraceBinding(result:ExperimentResult,index:number){
 const view=result.demo_result.views[index];
 return view?'capture-flight:'+result.request_id+':'+result.input.sha256+':'+result.demo_result.model.checkpoint_sha256+':'+view.id+':'+view.rgb_sha256:'';
}
/** Check the desired ready thumbnail at selection time, not after its late load.
 * Explicit replay can instead use the already-visible exact selected image. */
export function captureTraceReady(root:HTMLElement,result:ExperimentResult,index:number,reason:'select'|'replay'='select'){
 const view=result.demo_result.views[index];if(!view)return false;
 const source=root.querySelector<HTMLImageElement>('.saved-returned-plane>img');
 const target=root.querySelector<HTMLImageElement>(reason==='replay'?'.mii-tile-mount>img':'.mii-contact-sheet [data-view-index="'+index+'"]>img');
 return readyTraceImage(source)&&readyTraceImage(target)&&source.getAttribute('src')===imageURI(result.input)&&target.getAttribute('src')===imageURI(view);
}

type PixelTrace={root:HTMLElement;source:HTMLImageElement;target:HTMLImageElement;flight:PixelFlight;kind:'capture'|'crop';binding:string;replay:number};
/** One authentic copy; destination pixels never move, clip or wait for playback.
 * Both crop and capture paths use the existing revision-ticket coordinator. */
export function playPixelTrace({root,source,target,flight,kind,binding,replay}:PixelTrace,store:ResultPresentationStore,engine:VisualEffectCoordinator){
 const noop=()=>{};
 if(!readyTraceImage(source)||!readyTraceImage(target)||typeof target.animate!=='function')return noop;
 const doc=root.ownerDocument,win=doc.defaultView;if(!win)return noop;
 const media=win.matchMedia?.('(prefers-reduced-motion: reduce)'),shell=root.closest('[data-reduce-motion]');
 const reduced=()=>Boolean(media?.matches||shell?.getAttribute('data-reduce-motion')==='true');
 if(reduced()||doc.hidden||!store.claimMotion(binding,replay))return noop;
 const origin=root.getBoundingClientRect(),ticket=engine.begin(binding),ghost=target.cloneNode(false) as HTMLImageElement;
 ghost.alt='';ghost.setAttribute('aria-hidden','true');ghost.className=kind==='crop'?'saved-crop-flight':'mii-capture-flight';
 Object.assign(ghost.style,{position:'absolute',pointerEvents:'none',left:flight.left-origin.left+'px',top:flight.top-origin.top+'px',width:flight.width+'px',height:flight.height+'px',objectFit:'fill',transformOrigin:'0 0',zIndex:'3'});
 const phase='data-'+kind+'-flight',inputs=['pointerdown','click','keydown','wheel','touchmove'],images=[source,target,ghost];
 let cleaned=false,observer:MutationObserver|undefined;
 function cleanup(){
  if(cleaned)return;cleaned=true;ghost.remove();root.setAttribute(phase,'settled');
  observer?.disconnect();media?.removeEventListener('change',preference);doc.removeEventListener('visibilitychange',hidden);win!.removeEventListener('resize',cancel);
  for(const type of inputs)doc.removeEventListener(type,interrupt,true);
  for(const image of images)image.removeEventListener('error',cancel);
 }
 function cancel(){if(engine.isCurrent(ticket))engine.cancel();cleanup();}
 function preference(){if(reduced())cancel();}
 function hidden(){if(doc.hidden)cancel();}
 function interrupt(event:Event){if(event.isTrusted)cancel();}
 root.append(ghost);root.setAttribute(phase,'moving');
 let animation:Animation;
 try{animation=ghost.animate([{transform:`translate(${flight.translateX}px, ${flight.translateY}px) scale(${flight.scaleX}, ${flight.scaleY})`,opacity:.8},{transform:'translate(0,0) scale(1,1)',opacity:0}],{duration:240,easing:'cubic-bezier(.2,.7,.2,1)',fill:'none'});}
 catch{cancel();return noop;}
 engine.track(ticket,{cancel(){animation.cancel();cleanup();}});
 if(shell&&typeof win.MutationObserver==='function'){observer=new win.MutationObserver(preference);observer.observe(shell,{attributes:true,attributeFilter:['data-reduce-motion']});}
 media?.addEventListener('change',preference);doc.addEventListener('visibilitychange',hidden);win.addEventListener('resize',cancel,{passive:true});
 for(const image of images)image.addEventListener('error',cancel);
 // Capture phase has already passed when the initiating React click/arrow commits.
 // Only a subsequent trusted action cancels; no late listener/autoplay timer.
 for(const type of inputs)doc.addEventListener(type,interrupt,{capture:true,passive:true});
 void animation.finished.catch(()=>undefined).then(()=>engine.settle(ticket,cleanup));
 return cancel;
}

export function beginCaptureTrace(root:HTMLElement,result:ExperimentResult,index:number,replay:number,store:ResultPresentationStore,engine:VisualEffectCoordinator){
 const view=result.demo_result.views[index],source=root.querySelector<HTMLImageElement>('.saved-returned-plane>img'),target=root.querySelector<HTMLImageElement>('.mii-tile-mount>img');
 if(!view||!readyTraceImage(source)||!readyTraceImage(target)||source.getAttribute('src')!==imageURI(result.input)||target.getAttribute('src')!==imageURI(view))return()=>{};
 const a=source.getBoundingClientRect(),b=target.getBoundingClientRect(),path=captureFlight(view.bounds,result.input.width,result.input.height,a,b);
 // Native DOMRect metrics are accessors; spreading the rect drops its box.
 return path?playPixelTrace({root,source,target,flight:{left:b.left,top:b.top,width:b.width,height:b.height,...path},kind:'capture',binding:captureTraceBinding(result,index),replay},store,engine):()=>{};
}

/** Mount/restore has no pending action. Only a ready explicit selection/replay
 * is consumed once after the factual view has committed. */
export function useCaptureFlight(result:ExperimentResult,index:number,replay:number){
 const ref=useRef<HTMLElement>(null),coordinator=useRef(new VisualEffectCoordinator()),{store}=useResultPresentation();
 const pending=useRef<TraceIntent|undefined>(undefined),revision=useRef(0),stop=useRef(()=>{});
 function prepare(next:number,reason:'select'|'replay'='select'){
  stop.current();const root=ref.current,action=++revision.current;
  pending.current=root&&captureTraceReady(root,result,next,reason)?{binding:captureTraceBinding(result,next),revision:action,reason}:undefined;
 }
 useLayoutEffect(()=>{
  const root=ref.current,intent=pending.current;pending.current=undefined;
  if(!root||!intent||intent.binding!==captureTraceBinding(result,index)||intent.revision!==revision.current)return;
  const cancel=beginCaptureTrace(root,result,index,replay,store,coordinator.current);stop.current=cancel;return cancel;
 },[result,index,replay,store]);
 return {ref,prepare};
}
