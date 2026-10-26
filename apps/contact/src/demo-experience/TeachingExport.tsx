import {useEffect,useRef,useState} from 'react';
import {ExportPanel} from '../walk/ExportPanel';
import {attemptTeachingDownload,loadTeachingExport,teachingCaseSelection,type TeachingCasesData} from './teaching-records';

/** The parent keys this component by contrast/outcome/seed/source, never by page. */
export function TeachingExport({data,query}:{data:TeachingCasesData;query:URLSearchParams}){
 const [prepared,setPrepared]=useState<Awaited<ReturnType<typeof loadTeachingExport>>>(),[notice,setNotice]=useState(''),[state,setState]=useState<'idle'|'preparing'|'prepared'|'failed'>('idle');
 const pending=useRef<AbortController|null>(null),s=teachingCaseSelection(query);
 useEffect(()=>()=>{pending.current?.abort();},[]);
 const name=`flowers-${data.selection.contrast}-${s.outcome}-${s.seed}.json`;
 const endpoint='/api/teaching-cases/export?'+new URLSearchParams({contrast:data.selection.contrast,outcome:s.outcome,seed:s.seed});
 async function prepare(){
  pending.current?.abort();const controller=new AbortController();pending.current=controller;
  setPrepared(undefined);setState('preparing');setNotice('Preparing all matching rows, not just this page…');
  try{
   const result=await loadTeachingExport(data.selection.contrast,new URLSearchParams(query),data.total_selected,{signal:controller.signal});
   if(controller.signal.aborted||pending.current!==controller)return;
   setPrepared(result);setState('prepared');
   setNotice(attemptTeachingDownload(result.text,name)?'Download requested. The browser controls where the file is saved.':'Download unavailable. The exact admitted text is retained below for selectable recovery.');
  }catch(error){if(!controller.signal.aborted&&pending.current===controller){setState('failed');setNotice(error instanceof Error?error.message:'The complete matching export is unavailable.');}}
 }
 return <section className="teaching-export" data-teaching-export-state={state} data-export-url={endpoint} aria-label="Complete matching record export">
  <button onClick={()=>void prepare()} disabled={state==='preparing'}>{state==='failed'?'Retry all matching rows':'Export all matching rows'} ↗</button>
  <p>All {data.total_selected.toLocaleString('en-US')} matching rows · all {data.pages} pages · {data.selection.contrast.toUpperCase()} / {s.outcome} / seed {s.seed}. Never only the {data.records.length} shown.</p>
  {notice&&<p role="status">{notice}</p>}
  {prepared&&<ExportPanel text={prepared.text} name={name} label="Retry exact JSON download" scope="Complete admitted selected population. The same exact text remains available if browser delivery is blocked."/>}
 </section>;
}
