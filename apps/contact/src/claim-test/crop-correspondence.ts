import {useLayoutEffect,useRef} from 'react';
import type {ExperimentResult} from '../experiment-studio/session';
import {VisualEffectCoordinator} from '../result-effects/motion';
import {useResultPresentation} from '../result-effects/context';
import type {ResultPresentationStore} from '../result-effects/presentation';
import {captureFlight,playPixelTrace,readyTraceImage,type TraceIntent} from './input-inspector-motion';

type Box={left:number;top:number;width:number;height:number};
/** The target img uses object-fit:contain; its letterboxing is not saved pixels. */
export function recordedCropFlight(result:ExperimentResult,source:Box,target:Box){
 if(!result.region||source.width<=0||source.height<=0||target.width<=0||target.height<=0)return;
 const scale=Math.min(target.width/result.input.width,target.height/result.input.height),width=result.input.width*scale,height=result.input.height*scale;
 const pixels={left:target.left+(target.width-width)/2,top:target.top+(target.height-height)/2,width,height};
 const flight=captureFlight(result.region,result.original.width,result.original.height,source,pixels);
 return flight?{...pixels,...flight}:undefined;
}

const cropBinding=(result:ExperimentResult,originalSha:string)=>'crop-flight:'+originalSha+':'+result.request_id+':'+result.input.sha256+':'+result.demo_result.model.checkpoint_sha256;
function readyCrop(root:HTMLElement,result:ExperimentResult){
 const source=root.querySelector<HTMLImageElement>('.saved-original-plane>img'),target=root.querySelector<HTMLImageElement>('.saved-crop-mount>img');
 return readyTraceImage(source)&&readyTraceImage(target)&&target.getAttribute('src')==='data:'+result.input.mime+';base64,'+result.input.data_base64;
}
export function beginRecordedCropTrace(root:HTMLElement,result:ExperimentResult,originalSha:string,replay:number,store:ResultPresentationStore,engine:VisualEffectCoordinator){
 if(!readyCrop(root,result))return()=>{};
 const source=root.querySelector<HTMLImageElement>('.saved-original-plane>img')!,target=root.querySelector<HTMLImageElement>('.saved-crop-mount>img')!;
 const flight=recordedCropFlight(result,source.getBoundingClientRect(),target.getBoundingClientRect());
 return flight?playPixelTrace({root,source,target,flight,kind:'crop',binding:cropBinding(result,originalSha),replay},store,engine):()=>{};
}

/** No load callbacks: an unready action settles statically. Explicit Trace can
 * be requested later, once the exact original and returned pixels are ready. */
export function useRecordedCropFlight(result:ExperimentResult,originalSha:string,enabled:boolean,replay:number){
 const ref=useRef<HTMLElement>(null),coordinator=useRef(new VisualEffectCoordinator()),{store}=useResultPresentation();
 const pending=useRef<TraceIntent|undefined>(undefined),revision=useRef(0),stop=useRef(()=>{});
 function prepare(next:ExperimentResult=result,reason:'select'|'replay'='replay'){
  stop.current();const root=ref.current,action=++revision.current;
  pending.current=enabled&&root&&readyCrop(root,next)?{binding:cropBinding(next,originalSha),revision:action,reason}:undefined;
 }
 useLayoutEffect(()=>{
  const root=ref.current,intent=pending.current;pending.current=undefined;
  if(!root||!enabled||!intent||intent.binding!==cropBinding(result,originalSha)||intent.revision!==revision.current)return;
  const cancel=beginRecordedCropTrace(root,result,originalSha,replay,store,coordinator.current);stop.current=cancel;return cancel;
 },[result,originalSha,enabled,replay,store]);
 return {ref,prepare};
}
