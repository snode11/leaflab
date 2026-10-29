import {VisualEffectCoordinator} from '../result-effects/motion';

type Position={node:HTMLElement;left:number;top:number};
export type FlowersMapSnapshot={positions:ReadonlyMap<number,Position>;focused?:{id:number;node:HTMLElement}};

/** First boxes belong to actual keyed class buttons, not their array positions. */
export function measureFlowersMap(root:HTMLElement):FlowersMapSnapshot{
 const positions=new Map<number,Position>();let focused:FlowersMapSnapshot['focused'];
 for(const node of root.querySelectorAll<HTMLElement>('[data-flowers-class]')){
  const id=Number(node.getAttribute('data-flowers-class')),box=node.getBoundingClientRect();
  if(!Number.isInteger(id)||id<0||id>=102)continue;
  positions.set(id,{node,left:box.left,top:box.top});
  if(root.ownerDocument.activeElement===node)focused={id,node};
 }
 return {positions,focused};
}

/** FLIP moves the already-final class buttons only. All values stay measured;
 * there is no timeout, queued replay, model call or change to selection state. */
export function playFlowersMapReorder(root:HTMLElement,first:FlowersMapSnapshot,reducedMotion:boolean,engine:VisualEffectCoordinator,binding:string){
 engine.cancel();const noop=()=>{},doc=root.ownerDocument,win=doc.defaultView;
 const focused=first.focused;
 if(focused&&doc.activeElement===doc.body&&focused.node.isConnected&&root.querySelector('[data-flowers-class="'+focused.id+'"]')===focused.node)focused.node.focus({preventScroll:true});
 if(!win)return noop;
 const media=win.matchMedia?.('(prefers-reduced-motion: reduce)'),surface=root.querySelector<HTMLElement>('.lt-flowers')??root;
 const reduced=()=>reducedMotion||media?.matches||surface.getAttribute('data-reduced-motion')==='true';
 if(reduced()||doc.hidden)return noop;
 const plans:Array<{node:HTMLElement;dx:number;dy:number}>=[];
 for(const node of root.querySelectorAll<HTMLElement>('[data-flowers-class]')){
  const before=first.positions.get(Number(node.getAttribute('data-flowers-class')));
  if(!before||before.node!==node||typeof node.animate!=='function')continue;
  const after=node.getBoundingClientRect(),dx=before.left-after.left,dy=before.top-after.top;
  if(dx!==0||dy!==0)plans.push({node,dx,dy});
 }
 if(!plans.length)return noop;
 const ticket=engine.begin('flowers-order:'+binding),animations:Animation[]=[],finished:Promise<unknown>[]=[],inputs=['pointerdown','click','keydown','wheel','touchmove'];
 let cleaned=false,observer:MutationObserver|undefined;
 root.setAttribute('data-flowers-reorder-owner',String(ticket.revision));root.setAttribute('data-flowers-reorder-phase','moving');
 function cleanup(){
  if(cleaned)return;cleaned=true;
  if(root.getAttribute('data-flowers-reorder-owner')===String(ticket.revision))root.setAttribute('data-flowers-reorder-phase','settled');
  observer?.disconnect();media?.removeEventListener('change',preference);doc.removeEventListener('visibilitychange',hidden);win!.removeEventListener('resize',cancel);
  for(const type of inputs)doc.removeEventListener(type,interrupt,true);
 }
 function cancel(){if(engine.isCurrent(ticket))engine.cancel();cleanup();}
 function preference(){if(reduced())cancel();}
 function hidden(){if(doc.hidden)cancel();}
 function interrupt(event:Event){if(event.isTrusted)cancel();}
 engine.track(ticket,{cancel(){for(const animation of animations)animation.cancel();cleanup();}});
 try{
  for(const {node,dx,dy} of plans){
   const animation=node.animate([{transform:`translate(${dx}px, ${dy}px)`},{transform:'translate(0, 0)'}],{duration:480,easing:'cubic-bezier(.2,.8,.2,1)',fill:'none'});
   animations.push(animation);finished.push(animation.finished.catch(()=>undefined));
  }
 }catch{cancel();return noop;}
 if(typeof win.MutationObserver==='function'){observer=new win.MutationObserver(preference);observer.observe(surface,{attributes:true,attributeFilter:['data-reduced-motion']});}
 media?.addEventListener('change',preference);doc.addEventListener('visibilitychange',hidden);win.addEventListener('resize',cancel,{passive:true});
 // The initiating event has already passed capture when React commits layout.
 for(const type of inputs)doc.addEventListener(type,interrupt,{capture:true,passive:true});
 void Promise.all(finished).then(()=>engine.settle(ticket,cleanup));
 return cancel;
}
