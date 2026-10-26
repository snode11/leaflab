import {useEffect,useState} from 'react';
import type {PageProps} from '../types';
import {validateCatalog,validateStudies} from './data';
import {AdaptivePage,AtlasPage,BridgePage,EvidenceIndex,TeachingPage,TomatoPage,TomatoComparePage} from './pages';
import {validateContactDetails} from './tomato';
import {MethodBlueprint} from './Method';
import {Notice,PageHead} from './components';
import {OutcomeBoard} from '../demo-experience/OutcomeBoard';
import {TeachingScene,AdaptiveScene} from '../demo-experience/ResearchScenes';
import './evidence.css';
import './method.css';

const canonicalEvidence:Record<string,string>={
 '/tomato/chapters/application-comparison':'/evidence/tomato',
 '/tomato/chapters/application-comparison/outcomes':'/compare/tomato',
 '/flowers/phases/fixed':'/evidence/fixed','/flowers/phases/adaptive':'/evidence/adaptive','/flowers/supplement':'/evidence/bridge',
 '/tomato/method':'/method','/flowers/method':'/method'};
const archiveRoute=(route:string)=>['/research','/tomato/archive','/flowers/archive','/atlas'].includes(route)||/^\/(?:tomato|flowers|research)\/stages\/[a-z][a-z0-9_]{0,79}$/.test(route)||/^\/atlas\/[a-z][a-z0-9_]{0,79}$/.test(route);
export function supportsEvidenceRoute(route:string){return !!canonicalEvidence[route]||['/compare/tomato','/evidence','/evidence/tomato','/evidence/fixed','/evidence/adaptive','/evidence/bridge','/method'].includes(route)||archiveRoute(route);}

function useSaved<T>(path:string,validate:(value:unknown)=>T){
 const [state,setState]=useState<{value:T|null;error:boolean;loading:boolean}>({value:null,error:false,loading:true}),[attempt,retry]=useState(0);
 useEffect(()=>{const controller=new AbortController();let current=true;setState({value:null,error:false,loading:true});
  (async()=>{try{const response=await fetch(path,{method:'GET',credentials:'same-origin',signal:controller.signal,headers:{Accept:'application/json'}});if(!response.ok)throw Error('Unavailable');const raw=await response.text();if(raw.length>2*1024*1024)throw Error('Too large');const value=validate(JSON.parse(raw));if(current)setState({value,error:false,loading:false});}catch{if(current)setState({value:null,error:true,loading:false});}})();
  return()=>{current=false;controller.abort();};
 },[path,validate,attempt]);
 return {...state,retry:()=>retry(n=>n+1)};
}
export function EvidenceRoutes(props:PageProps){
 const studies=useSaved('/api/completed-studies',validateStudies),catalog=useSaved('/api/research-catalog',validateCatalog),extra=useSaved('/api/contact-details',validateContactDetails);
 const route=canonicalEvidence[props.route]??props.route,atlas=archiveRoute(props.route),request=atlas?catalog:studies;
 if(route==='/method')return <MethodBlueprint {...props} envelope={studies.value??undefined}/>;
 if(request.loading)return <section className="ev-page" aria-busy="true"><PageHead kicker="Saved evidence" title="Checking the source."/><p>Reading the pinned retained envelope. No illustrative values are substituted.</p></section>;
 if(request.error||!request.value)return <section className="ev-page"><PageHead kicker="Saved evidence" title="This source is unavailable."/><Notice>The pinned saved record could not be read or validated. No substitute data is displayed. Existing scientific records are unchanged.</Notice><button type="button" onClick={request.retry}>Check the source again</button></section>;
 if(atlas)return <AtlasPage {...props} catalog={catalog.value!}/>;
 const envelope=studies.value!;
 if(route==='/compare/tomato')return props.presentation?<OutcomeBoard {...props} details={extra.value}/>:<TomatoComparePage {...props} envelope={envelope} details={extra.value}/>;
 if(route==='/evidence/tomato')return <TomatoPage {...props} envelope={envelope} details={extra.value}/>;
 if(route==='/evidence/fixed')return props.presentation?<TeachingScene {...props} envelope={envelope}/>:<TeachingPage {...props} envelope={envelope} details={extra.value}/>;
 if(route==='/evidence/adaptive')return props.presentation?<AdaptiveScene {...props} envelope={envelope}/>:<AdaptivePage {...props} envelope={envelope}/>;
 if(route==='/evidence/bridge')return <BridgePage {...props} envelope={envelope}/>;
 return <EvidenceIndex {...props} envelope={envelope}/>;
}
