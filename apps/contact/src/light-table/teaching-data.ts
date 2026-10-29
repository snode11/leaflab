/** Private retained-display admission only; never a user's live session. */
import {LiveSession,type DemoResult,type RetainedSource} from '../live';
import {openRetainedExample} from '../walk/assets';

export type TeachingExample=Readonly<{result:DemoResult;source:Readonly<RetainedSource>}>;
export type TeachingReadState={example?:TeachingExample;loading:boolean;error?:string};
type ReadAction={kind:'loading'}|{kind:'success';example:TeachingExample}|{kind:'failure';message:string};
type ReadOptions={signal?:AbortSignal;fetcher?:typeof fetch;timeoutMs?:number};

/** Failed re-reads never replace the last admitted picture/identity. */
export function teachingReadState(previous:TeachingReadState,action:ReadAction):TeachingReadState{
 if(action.kind==='loading')return {...previous,loading:true,error:undefined};
 if(action.kind==='success')return {example:action.example,loading:false};
 return {...previous,loading:false,error:action.message};
}

export async function loadTeachingExample({signal,fetcher=fetch,timeoutMs=15000}:ReadOptions={}):Promise<TeachingExample>{
 if(signal?.aborted)throw new DOMException('Retained teaching read aborted.','AbortError');
 if(!Number.isFinite(timeoutMs)||timeoutMs<=0||timeoutMs>15000)throw Error('A bounded retained-read deadline is required.');
 const privateDisplay=new LiveSession(async()=>{throw Error('The teaching display cannot make live API requests.');});
 const controller=new AbortController();let rejectCancelled!:(error:Error)=>void;
 const cancelled=new Promise<never>((_,reject)=>{rejectCancelled=reject;});
 const abort=()=>{rejectCancelled(new DOMException('Retained teaching read aborted.','AbortError'));controller.abort();};
 signal?.addEventListener('abort',abort,{once:true});
 const timer=setTimeout(()=>{rejectCancelled(Error('The same pinned teaching source timed out.'));controller.abort();},timeoutMs);
 const reader:typeof fetch=(input,init)=>fetcher(input,{...init,method:'GET',credentials:'same-origin',signal:controller.signal});
 try{
  const id=await Promise.race([openRetainedExample('flowers',privateDisplay,reader),cancelled]);
  const attempt=privateDisplay.snapshot.attempts.find(value=>value.command===id);
  if(!attempt?.result||!attempt.retainedSource||attempt.presentationOrigin!=='retained'||attempt.result.views.length!==10)
   throw Error('The exact retained Flowers teaching example was not admitted.');
  return Object.freeze({result:attempt.result,source:Object.freeze({...attempt.retainedSource})});
 }finally{clearTimeout(timer);signal?.removeEventListener('abort',abort);controller.abort();}
}
