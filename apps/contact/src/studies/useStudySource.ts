import {useEffect,useState} from 'react';

/** Read an admitted saved envelope; display choices never create a model run. */
export function useStudySource<T>(path:string,validate:(raw:unknown)=>T,injected:T|null|undefined){
 const [state,setState]=useState<{value:T|null;failed:boolean}>({value:null,failed:false}),[attempt,setAttempt]=useState(0);
 useEffect(()=>{if(injected!==undefined)return;const controller=new AbortController();let active=true;
  (async()=>{try{const response=await fetch(path,{method:'GET',credentials:'same-origin',headers:{Accept:'application/json'},signal:controller.signal});if(!response.ok)throw Error();const text=await response.text();if(text.length>2*1024*1024)throw Error();const value=validate(JSON.parse(text));if(active)setState({value,failed:false});}catch{if(active)setState({value:null,failed:true});}})();
  return()=>{active=false;controller.abort();};
 },[path,validate,injected,attempt]);
 return {value:injected===undefined?state.value:injected,failed:state.failed,retry:()=>setAttempt(n=>n+1)};
}
