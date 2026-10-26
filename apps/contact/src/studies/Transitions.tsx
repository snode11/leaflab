import type {Navigate} from '../types';
export function StudyLink({to, navigate, children, className}:{to:string;navigate:Navigate;children:React.ReactNode;className?:string}){
 return <a className={className} href={'#'+to} onClick={e=>{if(e.button===0&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey){e.preventDefault();navigate(to);}}}>{children}</a>;
}
const transitions={
 'tomato-flowers':{title:'Next question: how can a compact specialist be improved?', detail:'Flowers studies teaching under controlled comparisons. Its teacher is vision-only DINOv2; this extends the specialist-improvement question.', scope:'Different task and evidence populations.', to:'/flowers', action:'Open Flowers study'},
 'tomato-live':{title:'Try the retained specialist', detail:'Run the local Compact model on one image. The live result is separate from the saved comparison panel.', scope:'Explicit Run; no live Qwen comparator.', to:'/tomato/live', action:'Open live leaf bench'},
 'foundations-fixed':{title:'The multi-view system is established. What should its teacher teach?', detail:'Open the fixed-teaching comparison of global, corresponding-view, relative and disrupted-relative objectives.', scope:'The destination uses the canonical frozen official test, not the earlier exposed validation population.', to:'/flowers/phases/fixed', action:'Open Phase I'},
 'fixed-adaptive':{title:'Fixed teaching asks what supervision helps. Phase II asks how to allocate that supervision as the student learns.', detail:'The adaptive study uses the exposed validation population and a different training budget.', scope:'Separate protocol; fixed C Relative is not adaptive C Cubic-additive.', to:'/flowers/phases/adaptive', action:'Open Phase II'},
 'adaptive-bridge':{title:'Inspect the separate teaching supplement', detail:"Compare fixed VM/REL teaching at the same training length using the adaptive study's exposed validation setting.", scope:'Reused endpoints and new fits; not Phase III. Original gates remain unchanged; equal length is not equal information or wall-clock cost.', to:'/flowers/supplement', action:'Open bridge supplement'},
 'flowers-live':{title:'Inspect a retained model in use', detail:'Run the retained B17 specialist and follow the original photograph through its captured inputs to the result.', scope:'Explicit Run; teacher, controller and bridge arms do not run live.', to:'/flowers/live', action:'Open live specimen bench'},
 'flowers-tomato':{title:'Return to the direct model-family comparison', detail:'Open Tomato’s study overview, not an automatic counterpart or an unrelated specimen.', scope:'Separate application question and evidence population.', to:'/tomato', action:'Open Tomato study'},
} as const;
export type TransitionId=keyof typeof transitions;
export function QuestionTransition({kind, navigate}:{kind:TransitionId;navigate:Navigate}){
 const v=transitions[kind];return <section className="study-transition" aria-label="Next research question"><div><h2>{v.title}</h2><p>{v.detail}</p><small>{v.scope}</small></div><StudyLink to={v.to} navigate={navigate}>{v.action} →</StudyLink></section>;
}
