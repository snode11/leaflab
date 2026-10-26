import {useEffect,useRef,useState} from 'react';
import type {ReactNode} from 'react';
import type {Task} from './live';
import type {Navigate} from './types';
import type {PageKind} from './navigation';

type ContentsChapter={id:string;study:Task;title:string;path:string;recordIds:readonly string[]};
type Props={study?:Task;route:string;title:string;navigate:Navigate;children:ReactNode;footer?:ReactNode;
 chapters:readonly ContentsChapter[];compact:boolean;onCompact:()=>void;reduced:boolean;onReduced:()=>void;
 activeJob?:{task:Task;command:string;phase:string};chapterPath?:string};
const name=(study:Task)=>study==='tomato'?'Tomato':'Flowers';
export function contentsCompact(kind:PageKind,explicit?:boolean){return explicit??(kind!=='overview'&&kind!=='chapter');}

/** Navigation chrome only. It never selects an image, a model or a live task. */
export function StudyShell({study,route,title,navigate,children,footer,chapters,compact,onCompact,reduced,onReduced,activeJob,chapterPath}:Props){
 const [drawer,setDrawer]=useState(false),toggle=useRef<HTMLButtonElement>(null),mobileToggle=useRef<HTMLButtonElement>(null),contents=useRef<HTMLElement>(null);
 useEffect(()=>{setDrawer(false);},[route]);
 useEffect(()=>{if(!drawer)return;contents.current?.querySelector<HTMLElement>('a')?.focus();},[drawer]);
 function close(){setDrawer(false);mobileToggle.current?.focus();}
 function link(path:string,label:ReactNode,current=false){return <a href={'#'+path} aria-current={current?'page':undefined} onClick={event=>{if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;event.preventDefault();navigate(path);setDrawer(false);}}>{label}</a>;}
 const home=route==='/',currentStudy=study?name(study):undefined;
 const location=route==='/flowers/phases/fixed'?'Phase I · Fixed teaching':route==='/flowers/phases/adaptive'?'Phase II · Adaptive teaching':title.replace(/ · CONTACT$/,'');
 return <div className={'contact-app joint-workspaces study-first '+(home?'home-shell':study?'study-shell':'global-shell')} data-contents={compact?'compact':'expanded'} data-reduce-motion={reduced}>
  <a className="skip-link" href="#main-workspace" onClick={event=>{event.preventDefault();document.getElementById('main-workspace')?.focus({preventScroll:true});}}>Skip to work surface</a>
  <header className="study-masthead"><a className="contact-brand" href="#/">CONTACT</a>{currentStudy&&<div className="study-breadcrumb"><span>/ {currentStudy}</span><span className="chapter-breadcrumb">/ {location}</span></div>}
   <div className="study-utilities">{!home&&link('/','All studies')}{activeJob&&link('/'+activeJob.task+'/live/jobs/'+activeJob.command,name(activeJob.task)+' run '+(['uncertain','interrupted'].includes(activeJob.phase)?'unconfirmed':'in progress'))}{link('/research','Research archive',route==='/research')}{link('/system','Readiness',route==='/system')}<button aria-pressed={reduced} onClick={onReduced}>Reduce motion</button></div>
  </header>
  {study&&<aside className={'study-contents '+(drawer?'drawer-open':'')} ref={contents} aria-label={currentStudy+' study contents'} onKeyDown={event=>{if(event.key==='Escape'&&drawer){event.preventDefault();close();}}}>
   <button ref={toggle} className="contents-toggle" aria-label={compact?'Expand study contents':'Collapse study contents'} aria-expanded={!compact} onClick={onCompact}><span aria-hidden="true">☷</span><span>Contents</span></button>
   <button ref={mobileToggle} className="contents-mobile-toggle" aria-expanded={drawer} aria-controls="study-contents-links" onClick={()=>setDrawer(value=>!value)}>Contents {drawer?'×':'+'}</button>
   <nav id="study-contents-links" className="contents-links"><h2>Research</h2>{link('/'+study,'Overview',route==='/'+study)}{chapters.filter(chapter=>chapter.study===study).map(chapter=><span className="chapter-entry" key={chapter.id}>{link(chapter.path,<><span>{chapter.title}</span><small>{chapter.recordIds.length} retained records</small></>,route===chapter.path||route.startsWith(chapter.path+'/')||chapterPath===chapter.path)}</span>)}
    <h2 className="tools-heading">Tools</h2>{link('/'+study+'/live',study==='tomato'?'Live leaf bench':'Live specimen bench',route.startsWith('/'+study+'/live'))}{study==='flowers'&&link('/flowers/cases','Saved cases',route.startsWith('/flowers/cases'))}{link('/'+study+'/method','Method',route==='/'+study+'/method')}{link('/'+study+'/archive','Study archive',route==='/'+study+'/archive')}
   </nav>
  </aside>}
  <div className="application-body"><main id="main-workspace" tabIndex={-1}>{children}</main></div>
  {!home&&footer}
 </div>;
}
