import {useEffect,useState} from 'react';
import type {PageProps} from '../types';
import {validateCatalog,validateStudies,type CatalogEnvelope,type StudiesEnvelope} from '../evidence/data';
import {StudyContent} from './StudyPages';
export {STUDY_CHAPTERS,HISTORICAL_IDS,chapterForRecord,studyForRecord,recordPath,chapterRecords,relatedLinks,manifestIssues} from './manifest';
const HUBS=['/tomato/chapters/reference-comparisons','/tomato/chapters/refinement-reliability','/tomato/chapters/continuation-controls','/flowers/foundations'];
export function supportsStudyRoute(route:string){return ['/tomato','/flowers',...HUBS].includes(route);}
function useSource<T>(path:string,validate:(raw:unknown)=>T,injected:T|null|undefined){
 const [state,setState]=useState<{value:T|null;failed:boolean}>({value:null,failed:false}),[attempt,setAttempt]=useState(0);
 useEffect(()=>{if(injected!==undefined)return;const controller=new AbortController();let active=true;
  (async()=>{try{const response=await fetch(path,{method:'GET',credentials:'same-origin',headers:{Accept:'application/json'},signal:controller.signal});if(!response.ok)throw Error();const text=await response.text();if(text.length>2*1024*1024)throw Error();const value=validate(JSON.parse(text));if(active)setState({value,failed:false});}catch{if(active)setState({value:null,failed:true});}})();
  return()=>{active=false;controller.abort();};
 },[path,validate,injected,attempt]);
 return {value:injected===undefined?state.value:injected,failed:state.failed,retry:()=>setAttempt(n=>n+1)};
}
/** Optional injected envelopes support offline tests; production always reads admitted services. */
export function StudyPages(props:PageProps&{catalog?:CatalogEnvelope|null;envelope?:StudiesEnvelope|null}){
 const catalog=useSource('/api/research-catalog',validateCatalog,props.catalog),studies=useSource('/api/completed-studies',validateStudies,props.envelope);
 return <>{(catalog.failed||studies.failed)&&<div className="study-source-retry" role="status">A saved source is unavailable. <button type="button" onClick={()=>{catalog.retry();studies.retry();}}>Retry saved sources</button></div>}<StudyContent {...props} catalog={catalog.value} envelope={studies.value}/></>;
}
