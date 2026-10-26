import {useEffect,useState,type MouseEvent,type ReactNode} from 'react';
import {validateCatalog} from './evidence/data';
import type {Navigate} from './types';

export type HomeCounts={all:number;tomato:number;flowers:number;historical:number};
export type HomeResume=Partial<Record<'tomato'|'flowers',{path:string;label:string}>>;
export type ResearchHomeProps={navigate:Navigate;resume?:HomeResume};
export function homeCounts(raw:unknown):HomeCounts{
 const catalog=validateCatalog(raw);
 return {all:catalog.studies.length,tomato:catalog.studies.filter(row=>row.task==='tomato').length,
  flowers:catalog.studies.filter(row=>row.task==='flowers').length,historical:catalog.studies.filter(row=>row.task==='historical').length};
}
function heldResume(study:'tomato'|'flowers',item:HomeResume['tomato']){
 if(!item||!item.label.trim()||item.path.length>2000||/[#\\\u0000-\u0020]/.test(item.path)||item.path.includes('..'))return null;
 const route=item.path.split('?')[0];
 const common=new RegExp(`^/${study}/(?:live(?:/jobs/[a-f0-9]{32}${study==='flowers'?'(?:/inputs)?':''})?|archive|method|${study==='tomato'?'context-trial|':''}stages/[a-z][a-z0-9_]{0,79}|records/[^/]+)$`);
 const research=study==='tomato'?/^\/tomato\/chapters\/(?:reference-comparisons|refinement-reliability|continuation-controls|application-comparison(?:\/outcomes)?)$/:/^\/flowers\/(?:foundations|phases\/(?:fixed|adaptive)|supplement|cases(?:\/[a-zA-Z0-9_-]+)?)$/;
 return common.test(route)||research.test(route)?item:null;
}
function HomeLink({to,navigate,children,className,restore=false}:{to:string;navigate:ResearchHomeProps['navigate'];children:ReactNode;className?:string;restore?:boolean}){
 function follow(event:MouseEvent<HTMLAnchorElement>){if(event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;event.preventDefault();navigate(to,restore?{restore:true}:undefined);}
 return <a href={'#'+to} onClick={follow} className={className}>{children}<span aria-hidden="true">↗</span></a>;
}
function ContentsPreview({items}:{items:string[]}){return <ol className="home-contents">{items.map((item,i)=><li key={item}><span aria-hidden="true">0{i+1}</span>{item}</li>)}</ol>;}
function OpticalPlate(){return <figure className="home-optical-plate" aria-label="Illustrative optical diagram, not model inputs or measured values"><svg viewBox="0 0 340 180" aria-hidden="true" focusable="false">
 <defs><linearGradient id="home-optical-light" x1="0" x2="1"><stop stopColor="#b8a4e0" stopOpacity=".12"/><stop offset="1" stopColor="#b8a4e0" stopOpacity=".8"/></linearGradient></defs>
 <path d="M20 90H320M116 20V160M224 20V160" fill="none" stroke="#beb9c2" strokeWidth=".7"/>
 <path d="M40 90L116 35L224 65L302 90L224 115L116 145Z" fill="url(#home-optical-light)"/>
 {[0,1,2,3,4,5].map(i=><ellipse key={i} cx={116+i*18} cy="90" rx={16+i*3} ry={56-i*6} fill="none" stroke={i===5?'#f04a32':'#e9e7e0'} strokeWidth={i===5?2:.8}/>)}
 <circle cx="40" cy="90" r="6" fill="#f04a32"/><circle cx="302" cy="90" r="4" fill="#b8a4e0"/>
 </svg><figcaption>Vision teacher → compact specialist<br/><span>Illustrative optical study</span></figcaption></figure>;}

/** Pure presentation is independently renderable. Counts are admitted upstream. */
export function ResearchHomeView({navigate,resume,counts,failed=false,retry}:{navigate:ResearchHomeProps['navigate'];resume?:HomeResume;counts:HomeCounts|null;failed?:boolean;retry?:()=>void}){
 const tomatoResume=heldResume('tomato',resume?.tomato),flowersResume=heldResume('flowers',resume?.flowers);
 return <section className="research-home" aria-labelledby="research-question">
  <header className="home-introduction">
   <p className="home-academic-title">Image Classification and Analysis Using General Vision-Language Models versus Specialized Models</p>
   <h1 id="research-question">Can a general model match a specialist?</h1>
   <p className="home-explanation">This demo compares general vision-language models with specialized image classifiers. Tomato shows the direct application comparison; Flowers studies how teaching can improve a compact specialist.</p>
   <section className="home-question-path" aria-labelledby="home-question-path-title"><h2 id="home-question-path-title">One project, two different questions</h2><ol><li><strong>Compare the pipelines</strong><span>Tomato asks which retained pipeline worked better on the same development photographs, including who repaired or harmed which decisions.</span></li><li><strong>Change the teaching</strong><span>Flowers holds the compact student architecture fixed and tests what supervision helps it learn.</span></li><li><strong>Test the extra complexity</strong><span>Adaptive selection asks whether a more complicated training choice earns a recognition advantage at equal cost.</span></li></ol><p>Different populations and controls, not one pooled leaderboard. Open a finding, inspect its evidence, then return to the walk.</p></section>
  </header>
  <div className="home-folios">
   <article className="home-folio home-tomato" aria-labelledby="tomato-entrance">
    <div className="home-tomato-plate"><img src="/hero-leaf.jpg" alt=""/><div><p className="home-role">Tomato / Direct application comparison</p><h2 id="tomato-entrance">Compare model families</h2></div><span className="home-art-caption">Editorial study artwork · not an audit photograph</span></div>
    <div className="home-docket">
     <p className="home-study-question">Can the general VLM match a compact specialist on this three-disease task?</p>
     <p className="home-study-evidence">Retained Qwen continuations and Compact predictions on <strong>138 exposed development photographs.</strong></p>
     <p className="home-boundary">Descriptive comparison · unequal pipelines · exposed development panel</p>
     <div className="home-folio-actions"><HomeLink to="/tomato" navigate={navigate} className="home-open primary">Open Tomato study</HomeLink><span className="home-record-count">{counts?counts.tomato+' retained research records':'Record count '+(failed?'unavailable':'pending')}</span></div>
     <ContentsPreview items={['Reference comparisons','Refinement & reliability','Continuation controls','Application comparison']}/>
    </div>
   </article>
   <article className="home-folio home-flowers" aria-labelledby="flowers-entrance">
    <div className="home-flowers-heading"><p className="home-role">Flowers / Controlled extension</p><h2 id="flowers-entrance">Study specialist improvement</h2><OpticalPlate/></div>
    <div className="home-docket">
     <p className="home-study-question">What teaching helps a compact specialist, and how should it be allocated?</p>
     <p className="home-study-evidence">Fixed teaching · adaptive allocation · separate bridge supplement</p>
     <p className="home-teacher">DINOv2 · vision-only teacher</p><p className="home-boundary">Specialist improvement, not a second direct VLM benchmark.</p>
     <div className="home-folio-actions"><HomeLink to="/flowers" navigate={navigate} className="home-open">Open Flowers study</HomeLink><span className="home-record-count">{counts?counts.flowers+' retained research records':'Record count '+(failed?'unavailable':'pending')}</span></div>
     <ContentsPreview items={['Foundations','Phase I · Fixed teaching','Phase II · Adaptive teaching','Bridge supplement']}/>
    </div>
   </article>
  </div>
  <footer className="home-archive-seam">
   <div className="home-archive-row"><h2>Research archive</h2><div><p className="home-archive-count" aria-live="polite">{counts?`${counts.all} retained research records`:(failed?'Record counts unavailable':'Checking retained record counts…')}</p>{counts&&<p>{counts.tomato} Tomato · {counts.flowers} Flowers · {counts.historical} Historical</p>}<p>Experiments, saved-output analyses, failed attempts and repairs remain traceable.</p></div><HomeLink to="/research" navigate={navigate}>Open research archive</HomeLink></div>
   {failed&&retry&&<button onClick={retry}>Check record counts again</button>}
   {(tomatoResume||flowersResume)&&<nav className="home-resume" aria-label="Resume known study work">{tomatoResume&&<HomeLink to={tomatoResume.path} navigate={navigate} restore>Resume Tomato work <small>{tomatoResume.label}</small></HomeLink>}{flowersResume&&<HomeLink to={flowersResume.path} navigate={navigate} restore>Resume Flowers work <small>{flowersResume.label}</small></HomeLink>}</nav>}
  </footer>
 </section>;
}
export function ResearchHome(props:ResearchHomeProps){
 const [counts,setCounts]=useState<HomeCounts|null>(null),[failed,setFailed]=useState(false),[attempt,setAttempt]=useState(0);
 useEffect(()=>{const controller=new AbortController();let active=true;setCounts(null);setFailed(false);
  void (async()=>{try{const response=await fetch('/api/research-catalog',{method:'GET',credentials:'same-origin',signal:controller.signal,headers:{Accept:'application/json'}});if(!response.ok)throw Error('Catalog unavailable');const body=await response.text();if(body.length>2*1024*1024)throw Error('Catalog too large');const admitted=homeCounts(JSON.parse(body));if(active)setCounts(admitted);}catch{if(active)setFailed(true);}})();
  return()=>{active=false;controller.abort();};
 },[attempt]);
 return <ResearchHomeView {...props} counts={counts} failed={failed} retry={()=>setAttempt(n=>n+1)}/>;
}
