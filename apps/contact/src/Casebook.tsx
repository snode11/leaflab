import {useEffect,useRef,useState} from 'react';
import type {PageProps,WorkingObject} from './types';
import {isHash,LiveSession,safeId,sha256,prepareImage} from './live';
import {Arrow,Exact,Failure,Origin,ScoreRail} from './components';
import {ExportPanel} from './walk/ExportPanel';
export const categories={correction:'Correction',regression:'Regression',both_correct:'Both correct',both_wrong:'Both wrong'};
export interface CasePrediction {class_id:number;display_name?:string;correct:boolean;model:Record<string,unknown>;probabilities?:number[]}
export interface SavedCase {id:string;category:keyof typeof categories;source_id:string;origin:string;split:string;exposure:string;reference:{class_id:number;display_name?:string};image:{url:string;sha256:string;bytes:number};baseline:CasePrediction;candidate:CasePrediction;[key:string]:unknown}
export interface CasesEnvelope {schema:string;status:string;pair:unknown;cases:SavedCase[];selection?:unknown;sources?:unknown}
export function requireCases(v:any):CasesEnvelope {
  if(v?.schema!=='leaflab_demo_cases_v1'||v.status!=='complete'||!v.pair||!Array.isArray(v.cases)||v.cases.length>4||new Set(v.cases.map((x:any)=>x.id)).size!==v.cases.length||v.cases.some((x:any)=>!safeId(x.id)||!Object.hasOwn(categories,x.category)||x.origin!=='saved_study_prediction'))throw Error('Saved images are not available or the case list could not be validated.');return v;
}
export function requireCase(value:any,envelope:CasesEnvelope,id:string):SavedCase {
  const v=value?.case,cls=(x:any)=>Number.isSafeInteger(x)&&x>=0&&x<102;
  if(!v||v.id!==id||!envelope.cases.some(x=>x.id===id&&x.category===v.category)||v.origin!=='saved_study_prediction'||typeof v.source_id!=='string'||typeof v.split!=='string'||typeof v.exposure!=='string'||!cls(v.reference?.class_id)||v.image?.url!=='/api/demo/cases/'+id+'/image'||!isHash(v.image.sha256)||!Number.isSafeInteger(v.image.bytes)||v.image.bytes<=0||v.image.bytes>8*1024**2)throw Error('Saved case identity or pinned image route is incomplete.');
  for(const p of [v.baseline,v.candidate])if(!cls(p?.class_id)||typeof p.correct!=='boolean'||p.correct!==(p.class_id===v.reference.class_id)||!p.model||(p.probabilities!==undefined&&(!Array.isArray(p.probabilities)||p.probabilities.length!==102||p.probabilities.some((x:any)=>typeof x!=='number'||!Number.isFinite(x)||x<0||x>1))))throw Error('Saved prediction/reference relationship is invalid.');
  return v;
}
export async function verifyCaseBytes(bytes:Uint8Array,item:SavedCase) {if(bytes.length!==item.image.bytes||await sha256(bytes)!==item.image.sha256)throw Error('Pinned original image bytes did not match the saved case. No fresh request was made.');return bytes;}
export async function prepareCaseOriginal(item:SavedCase,fetcher:typeof fetch=fetch) {
 const response=await fetcher(item.image.url,{credentials:'same-origin'});if(!response.ok)throw Error('The pinned original image is unavailable.');
 const bytes=await verifyCaseBytes(new Uint8Array(await response.arrayBuffer()),item),mime=response.headers.get('Content-Type')?.split(';')[0];
 if(!['image/jpeg','image/png','image/webp'].includes(mime||''))throw Error('The original image format could not be admitted.');
 return prepareImage(new File([new Uint8Array(bytes)],'saved-'+item.source_id,{type:mime!}));
}
function CasePredictionPanel({arm,prediction}:{arm:'A'|'B';prediction:CasePrediction}) {
  const [all,setAll]=useState(false),scores=prediction.probabilities,indices=scores?.map((v,i)=>({v,i})).sort((a,b)=>b.v-a.v||a.i-b.i).slice(0,3);
  return <section className="paired-prediction"><h2><span>{arm}</span> / {arm==='A'?'ordinary':'view-matched'}</h2><p className="eyebrow">{arm}17 · selected epoch {arm==='A'?'15':'20'}</p><h3>{prediction.display_name||'Class '+prediction.class_id}</h3><p className="reference-match"><span aria-hidden="true">{prediction.correct?'○':'◇'}</span>{prediction.correct?'Matches reference':'Does not match reference'}</p>{indices?indices.map(({v,i})=><ScoreRail key={i} value={v} label={'Class '+i} kind={arm==='A'?'overview':'detail'}/>):<p>Probabilities not supplied in this record.</p>}<button onClick={()=>setAll(x=>!x)} aria-expanded={all}>Inspect probabilities <Arrow/></button>{all&&<Exact value={{probabilities:scores??'Not retained',model:prediction.model}}/>}</section>;
}
export function caseWorkingObject(item:SavedCase|undefined,path:string):WorkingObject|undefined {
  if(!item||!['/cases/'+item.id,'/flowers/cases/'+item.id].includes(path.split('?')[0]))return;
  return {id:'case:'+item.id,title:categories[item.category],origin:'saved',task:'flowers',population:item.exposure,selection:'A17 ordinary / B17 view-matched',returnTo:path,source:item.source_provenance};
}
export function CaseComparison({item,onImageError}:{item:SavedCase;onImageError:()=>void}) {
  return <div className="case-spread case-comparison">
    <figure className="case-photo"><img key={item.id} src={item.image.url} alt={'Admitted exposed-validation photograph '+item.source_id} onError={onImageError}/><figcaption>Source {item.source_id} · {item.split} · {item.exposure}</figcaption></figure>
    <div className="paired-receipts"><p className="reference-label">Dataset reference: <strong>{item.reference.display_name||'Class '+item.reference.class_id}</strong> · Class {item.reference.class_id}</p><div className="paired-columns"><CasePredictionPanel arm="A" prediction={item.baseline}/><CasePredictionPanel arm="B" prediction={item.candidate}/></div><p className="pair-rule">Same specimen / two retained outcomes. No per-photo causal explanation is supplied.</p></div>
  </div>;
}
export function Casebook(props:PageProps & {session:LiveSession}) {
  const {route,navigate,onReceipt,session}=props,[envelope,setEnvelope]=useState<CasesEnvelope>(),[item,setItem]=useState<SavedCase>(),[error,setError]=useState(''),[loading,setLoading]=useState(false),[fresh,setFresh]=useState(false);
  const id=/^\/(?:flowers\/)?cases\/([^/]+)$/.exec(route)?.[1];
  const activeCase=useRef(id),alive=useRef(true);activeCase.current=id;
  useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);
  useEffect(()=>{let active=true;setError('');void session.api('/api/demo/cases').then(v=>{if(active)setEnvelope(requireCases(v));}).catch(e=>{if(active)setError(e.message);});return()=>{active=false;};},[session]);
  useEffect(()=>{let active=true;setItem(undefined);if(!id||!envelope)return;if(!safeId(id)){setError('This saved case ID is not available.');return;}setLoading(true);setError('');void session.api('/api/demo/cases/'+id).then(v=>{if(active)setItem(requireCase(v,envelope,id));}).catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[id,envelope,session]);
  const selected=item?.id===id?item:undefined,currentUrl=route+(props.query.size?'?'+props.query.toString():'');
  useEffect(()=>{
    const object=caseWorkingObject(selected,currentUrl);
    if(object)props.onWorkingObject?.(object);
    else if(route==='/cases'||route==='/flowers/cases')props.onWorkingObject?.({id:'page:cases',title:'Casebook',origin:'saved',task:'flowers',population:'Four selected exposed-validation illustrations',returnTo:currentUrl,source:envelope?.sources});
  },[props.onWorkingObject,currentUrl,selected,envelope,route]);
  async function useOriginal() {
    if(!item||item.id!==id||fresh)return;setFresh(true);setError('');try{
      const image=await prepareCaseOriginal(item);if(!alive.current||activeCase.current!==item.id)return;
      session.setTask('flowers');session.selectPrepared(image);navigate('/flowers/live');
    }catch(e){if(alive.current&&activeCase.current===item.id)setError(e instanceof Error?e.message:'The original could not be verified.');}finally{if(alive.current)setFresh(false);}
  }
  const selectedIndex=envelope?.cases.findIndex(x=>x.id===id)??-1;
  return <section className="casebook-page"><header className="page-head"><div><p className="eyebrow">Compare / Casebook</p><h1 className="editorial-question" tabIndex={-1}>One photograph. Two outcomes.</h1><p>Four selected illustrations · exposed validation · not a prevalence estimate.</p></div><Origin/></header>
    <div className="case-category-tabs" role="group" aria-label="Saved outcome categories">{Object.entries(categories).map(([category,label])=>{const c=envelope?.cases.find(x=>x.category===category);return <button aria-pressed={selected?.category===category} disabled={!c} key={category} onClick={()=>c&&navigate('/flowers/cases/'+c.id)}>{label}</button>;})}</div>
    {error&&<Failure>{error} No synthetic photo or fallback was substituted.</Failure>}{loading&&<p role="status">Loading the bound image and both saved predictions…</p>}
    {selected?<><CaseComparison item={selected} onImageError={()=>setError('The saved image could not be displayed; text records remain saved evidence.')}/><div className="button-row case-actions"><button onClick={()=>onReceipt({id:'case:'+selected.id,title:categories[selected.category],origin:'saved',task:'flowers',population:selected.exposure,summary:'A17 epoch15 vs B17 epoch20 · selected illustration',data:{case:selected,pair:envelope?.pair,selection:envelope?.selection},source:selected.source_provenance})}>Open receipt <Arrow/></button><button disabled={selectedIndex<=0} onClick={()=>navigate('/flowers/cases/'+envelope!.cases[selectedIndex-1].id)}>Previous case</button><button disabled={selectedIndex<0||selectedIndex>=(envelope?.cases.length??0)-1} onClick={()=>navigate('/flowers/cases/'+envelope!.cases[selectedIndex+1].id)}>Next case</button><button className="primary" disabled={fresh||session.busy()} onClick={()=>void useOriginal()}>{fresh?'Verifying original bytes…':'Use this original'} <Arrow/></button></div><p className="case-admission-note">Use this original verifies and selects the image only. Run student remains a separate explicit action on the Flowers bench.</p><ExportPanel text={JSON.stringify({case:selected,pair:envelope?.pair,selection:envelope?.selection},null,2)} name={'leaflab-case-'+selected.id+'.json'} label="Export selected case" scope="This curated case and its pair identity only; not a new evaluation or a full-study export."/></>:<><div className="case-index"><h2 className="editorial-question">A gain can hide a harm.</h2><p>Open one of four curated comparisons. This balanced set does not estimate prevalence or accuracy.</p></div><div className="case-contact-strip">{envelope?.cases.map(c=><button key={c.id} onClick={()=>navigate('/flowers/cases/'+c.id)}><img src={'/api/demo/cases/'+c.id+'/image'} alt={'Saved '+categories[c.category]+' photograph'} loading="lazy"/><span>{categories[c.category]} <Arrow/></span></button>)}</div></>}
    <details className="case-provenance"><summary>Selection and source provenance</summary><p>Deterministic illustrative selection. Saved A17 ordinary vs B17 corresponding-view, not a new evaluation. A fresh local run is a separate explicit request with a new receipt and may differ numerically from historical CUDA values.</p><Exact value={{pair:envelope?.pair,selection:envelope?.selection,sources:envelope?.sources}}/></details>
  </section>;
}
