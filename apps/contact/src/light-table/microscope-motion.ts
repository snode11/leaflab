import type {ExperimentResult} from '../experiment-studio/session';
import {captureFlight,readyTraceImage,type PixelFlight} from '../claim-test/input-inspector-motion';
import {recordedCropFlight} from '../claim-test/crop-correspondence';
import {VisualEffectCoordinator} from '../result-effects/motion';

export type MicroscopeMotionKind='dock'|'unfold'|'capture'|'replay';
type Options={kind:MicroscopeMotionKind;viewIndex:number;capturesOpen:boolean;reducedMotion:boolean};
type Plan={source:HTMLImageElement;target:HTMLImageElement;flight:PixelFlight;delay:number};
const uri=(image:{mime:string;data_base64:string})=>'data:'+image.mime+';base64,'+image.data_base64;
const ready=(image:HTMLImageElement|null,expected:string):image is HTMLImageElement=>readyTraceImage(image)&&image.getAttribute('src')===expected;

/** Decorative copies of admitted pixels only. Destinations and numbers never
 * move or wait. An unready action settles directly; load never queues a replay. */
export function beginMicroscopeMotion(root:HTMLElement,baseline:ExperimentResult,result:ExperimentResult,options:Options,engine:VisualEffectCoordinator){
 engine.cancel();
 const noop=()=>{},doc=root.ownerDocument,win=doc.defaultView;
 if(!win)return noop;
 const media=win.matchMedia?.('(prefers-reduced-motion: reduce)');
 const reduced=()=>options.reducedMotion||media?.matches||root.getAttribute('data-reduce-motion')==='true';
 if(reduced()||doc.hidden||baseline.original.sha256!==result.original.sha256)return noop;
 const original=root.querySelector<HTMLImageElement>('[data-mm-image="original"]'),dock=root.querySelector<HTMLImageElement>('[data-mm-image="dock"]');
 if(!ready(dock,uri(result.input)))return noop;
 const plans:Plan[]=[],kind=options.kind;
 if((kind==='dock'||kind==='replay')&&ready(original,uri(baseline.input))){
  const flight=recordedCropFlight(result,original.getBoundingClientRect(),dock.getBoundingClientRect());
  if(flight)plans.push({source:original,target:dock,flight,delay:0});
 }
 if(options.capturesOpen&&(kind==='unfold'||kind==='replay'||kind==='capture')){
  const views=kind==='capture'?[result.demo_result.views[options.viewIndex]]:result.demo_result.views;
  for(const view of views){
   if(!view)continue;
   const target=root.querySelector<HTMLImageElement>(kind==='capture'?'[data-mm-image="selected"]':'[data-mm-image="capture-'+view.index+'"]');
   if(!ready(target,uri(view)))continue;
   const box=target.getBoundingClientRect(),path=captureFlight(view.bounds,result.input.width,result.input.height,dock.getBoundingClientRect(),box);
   // DOMRect properties are prototype accessors, not enumerable own fields.
   if(path)plans.push({source:dock,target,flight:{left:box.left,top:box.top,width:box.width,height:box.height,...path},delay:kind==='capture'?0:100+view.index*15});
  }
 }
 if(!plans.length)return noop;
 const ticket=engine.begin('microscope:'+result.request_id+':'+result.input.sha256+':'+result.demo_result.model.checkpoint_sha256+':'+options.viewIndex+':'+kind);
 const origin=root.getBoundingClientRect(),ghosts:HTMLImageElement[]=[],animations:Animation[]=[],finished:Promise<unknown>[]=[],images=new Set<HTMLImageElement>();
 const inputs=['pointerdown','click','keydown','wheel','touchmove'];let cleaned=false,observer:MutationObserver|undefined;
 root.setAttribute('data-microscope-motion',String(ticket.revision));root.setAttribute('data-microscope-motion-phase','moving');
 function cleanup(){
  if(cleaned)return;cleaned=true;
  for(const ghost of ghosts)ghost.remove();
  if(root.getAttribute('data-microscope-motion')===String(ticket.revision))root.setAttribute('data-microscope-motion-phase','settled');
  observer?.disconnect();media?.removeEventListener('change',preference);doc.removeEventListener('visibilitychange',hidden);win!.removeEventListener('resize',cancel);
  for(const type of inputs)doc.removeEventListener(type,interrupt,true);
  for(const image of images)image.removeEventListener('error',cancel);
 }
 function cancel(){if(engine.isCurrent(ticket))engine.cancel();cleanup();}
 function preference(){if(reduced())cancel();}
 function hidden(){if(doc.hidden)cancel();}
 function interrupt(event:Event){if(event.isTrusted)cancel();}
 engine.track(ticket,{cancel(){for(const animation of animations)animation.cancel();cleanup();}});
 try{
  for(const {source,target,flight,delay} of plans){
   const ghost=target.cloneNode(false) as HTMLImageElement;ghost.alt='';ghost.setAttribute('aria-hidden','true');ghost.className='mm-pixel-flight';
   Object.assign(ghost.style,{position:'absolute',pointerEvents:'none',left:flight.left-origin.left+'px',top:flight.top-origin.top+'px',width:flight.width+'px',height:flight.height+'px',objectFit:'fill',transformOrigin:'0 0',zIndex:'8'});
   ghosts.push(ghost);images.add(source);images.add(target);images.add(ghost);root.append(ghost);
   const animation=ghost.animate([{transform:`translate(${flight.translateX}px, ${flight.translateY}px) scale(${flight.scaleX}, ${flight.scaleY})`,opacity:.85},{transform:'translate(0,0) scale(1,1)',opacity:0}],{duration:400,delay,easing:'cubic-bezier(.2,.7,.2,1)',fill:'none'});
   animations.push(animation);finished.push(animation.finished.catch(()=>undefined));
  }
 }catch{cancel();return noop;}
 if(typeof win.MutationObserver==='function'){observer=new win.MutationObserver(preference);observer.observe(root,{attributes:true,attributeFilter:['data-reduce-motion']});}
 media?.addEventListener('change',preference);doc.addEventListener('visibilitychange',hidden);win.addEventListener('resize',cancel,{passive:true});
 for(const image of images)image.addEventListener('error',cancel);
 // The initiating event's capture phase has already passed at layout commit.
 for(const type of inputs)doc.addEventListener(type,interrupt,{capture:true,passive:true});
 void Promise.all(finished).then(()=>engine.settle(ticket,cleanup));
 return cancel;
}
