import {useSyncExternalStore} from 'react';
import type {ReactNode} from 'react';
import {LiveSession} from './live';
import type {Attempt,DemoResult,PreparedImage} from './live';
import type {Receipt} from './types';
import {TOMATO_LABELS,diseaseName} from './evidence/tomato';

export function useSession(session: LiveSession) {return useSyncExternalStore(session.subscribe,session.getSnapshot,session.getSnapshot);}
export function Exact({value}:{value:unknown}) {return <pre className="exact">{JSON.stringify(value,null,2) ?? 'Not supplied'}</pre>;}
export function Failure({children}:{children:ReactNode}) {return <div className="inline-failure" role="alert">{children}</div>;}
export function Arrow() {return <span aria-hidden="true">↗</span>;}
export function Origin({kind='saved'}:{kind?:string}) {return <span className={'origin origin-'+kind}><span aria-hidden="true">{kind==='live'?'○':kind==='schematic'?'△':'▱'}</span> {kind==='live'?'Live inference':kind==='schematic'?'Schematic':'Saved study evidence'}</span>;}
export function downloadJson(value: unknown, name: string) {
  const href=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));
  const link=document.createElement('a');link.href=href;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(href),1000);
}
export function resultReceipt(result: DemoResult,recovered=false,attempt?:Pick<Attempt,'presentationOrigin'|'retainedSource'>): Receipt {
  const retained=attempt?.presentationOrigin==='retained';
  return {id:'job:'+result.request_id,title:result.prediction.display_name||result.prediction.label,origin:recovered||retained?'saved':'live',task:result.task_id,population:retained?'Retained example · one recorded image · no new model run':recovered?'Saved run · one uploaded image · no independent reference':'Current uploaded image · no independent reference',summary:'Uncalibrated closed-set scores',data:result,source:{model:result.model,input:result.input,timing:result.timing,...(retained?{presentation_origin:'retained_example',retained_source:attempt?.retainedSource,note:'Raw historical live_inference origin and recorded execution are unchanged; opening this example makes no model call.'}:{})}};
}
export function workingThumbnails(image?:PreparedImage,result?:DemoResult) {
  const thumbs=image?[{src:image.preview,label:'Held original image · session only'}]:[];
  if(!result||image&&image.sha256!==result.input.sha256)return thumbs;
  const views=image?result.views.filter(v=>v.index===1||v.index===5):result.views.filter(v=>v.index===0||v.index===1||v.index===5);
  return [...thumbs,...views.map(v=>({src:'data:'+v.mime+';base64,'+v.data_base64,label:'Actual returned '+v.kind+' input '+v.index}))];
}
export function ScoreRail({value,label,kind='final',percentage=false}:{value:number;label:string;kind?:string;percentage?:boolean}) {
  return <div className={'score-rail '+kind}><span>{label}</span><svg viewBox="0 0 300 16" preserveAspectRatio="none" role="img" aria-label={label+': '+value+' probability'}><rect width="300" height="16" className="rail-track"/><rect width={value*300} height="16" className="rail-value"/></svg><output>{percentage?modelPercent(value):value.toFixed(4)}</output></div>;
}
export const modelPercent=(value:number)=>value>0&&value*100<.01?'<0.01%':(value*100).toFixed(2)+'%';
export function classLabel(result:DemoResult,id:number) {
  return result.task_id==='tomato'?diseaseName(TOMATO_LABELS[id]):id===result.prediction.class_id&&result.prediction.display_name?result.prediction.display_name:'Class '+id;
}
export function TomatoScores({result}:{result?:DemoResult}) {
  const scores=result?.prediction.probabilities,ranked=scores?[...scores].sort((a,b)=>b-a):[];
  const roundedClose=ranked.length>1&&(ranked[0]*100).toFixed(2)===(ranked[1]*100).toFixed(2);
  return <section className="tomato-score-band" aria-label="Three canonical disease model scores"><p className="score-band-caption">Three disease classes · {result?'uncalibrated model scores':'scores appear after a run'}{roundedClose&&' · Rounded scores are close'}</p><div className="tomato-score-lanes">{TOMATO_LABELS.map((label,i)=>{
    const value=scores?.[i],highest=result?.prediction.class_id===i;
    return <div className={'disease-lane '+(highest?'is-highest':'')} key={label} data-disease-lane={label}><div className="disease-lane-title"><span className="lane-index">0{i+1}</span><h2>{diseaseName(label)}</h2><span className="highest-label" aria-hidden={highest?undefined:true}>{highest?'Highest':''}</span></div><div className="disease-lane-score"><svg viewBox="0 0 300 12" preserveAspectRatio="none" role="img" aria-label={diseaseName(label)+': '+(value===undefined?'not run':value+' probability')}><rect width="300" height="12" className="rail-track"/>{value!==undefined&&<rect width={value*300} height="12" className="rail-value"/>}</svg><output>{value===undefined?'—':modelPercent(value)}</output></div></div>;
  })}</div></section>;
}
export function ScoreTable({result,selected,onSelect}:{result:DemoResult;selected?:number;onSelect?:(id:number)=>void}) {
  const flowers=result.task_id==='flowers';
  return <div className="table-scroll" role="region" tabIndex={0} aria-label="Exact ordered class vectors"><table><caption>Canonical class order · probability 0–1 · not renormalized</caption><thead><tr><th scope="col">Class ID</th><th scope="col">Final</th>{flowers&&<><th scope="col">Overview</th><th scope="col">Pooled details</th></>}</tr></thead><tbody>{result.prediction.probabilities.map((p,i)=><tr key={i} data-selected={selected===i}><th scope="row">{onSelect?<button onClick={()=>onSelect(i)} aria-pressed={selected===i}>{classLabel(result,i)}{i===result.prediction.class_id?' · predicted':''}</button>:<>{classLabel(result,i)}{!flowers?' · class '+i:''}{i===result.prediction.class_id?' · predicted':''}</>}</th><td>{p}</td>{flowers&&<><td>{result.branches.overview_probabilities![i]}</td><td>{result.branches.detail_probabilities![i]}</td></>}</tr>)}</tbody></table></div>;
}
