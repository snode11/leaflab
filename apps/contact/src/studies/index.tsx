import type {PageProps} from '../types';
import {validateCatalog,validateStudies,type CatalogEnvelope,type StudiesEnvelope} from '../evidence/data';
import {StudyContent} from './StudyPages';
import {useStudySource as useSource} from './useStudySource';
export {STUDY_CHAPTERS,HISTORICAL_IDS,chapterForRecord,studyForRecord,recordPath,chapterRecords,relatedLinks,manifestIssues} from './manifest';
const HUBS=['/tomato/chapters/reference-comparisons','/tomato/chapters/refinement-reliability','/tomato/chapters/continuation-controls','/flowers/foundations'];
export function supportsStudyRoute(route:string){return ['/tomato','/flowers',...HUBS].includes(route);}
/** Optional injected envelopes support offline tests; production always reads admitted services. */
export function StudyPages(props:PageProps&{catalog?:CatalogEnvelope|null;envelope?:StudiesEnvelope|null}){
 const catalog=useSource('/api/research-catalog',validateCatalog,props.catalog),studies=useSource('/api/completed-studies',validateStudies,props.envelope);
 return <>{(catalog.failed||studies.failed)&&<div className="study-source-retry" role="status">A saved source is unavailable. <button type="button" onClick={()=>{catalog.retry();studies.retry();}}>Retry saved sources</button></div>}<StudyContent {...props} catalog={catalog.value} envelope={studies.value}/></>;
}
