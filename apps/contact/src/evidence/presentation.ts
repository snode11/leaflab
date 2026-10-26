/** Authored navigation and display precision only; never a scientific projection. */
import {filterAtlas,type AtlasFilter,type CatalogEnvelope,type CatalogStudy} from './data';
import type {PageProps,WorkingObject} from '../types';

export function formatEffect(value:number):string{
 if(!Number.isFinite(value))throw new Error('Effect must be finite.');
 if(value===0)return '0.00';
 const magnitude=Math.abs(value);
 const text=magnitude<.005||magnitude>=1e6?magnitude.toExponential(2):new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2,useGrouping:false}).format(magnitude);
 return (value<0?'-':'+')+text;
}
export function formatEffectInterval(low:number,high:number):string{
 if(!Number.isFinite(low)||!Number.isFinite(high)||low>high)throw new Error('Interval must be finite and ordered.');
 return '['+formatEffect(low)+', '+formatEffect(high)+']';
}

/** Separate authored aliases: original titles and statuses stay untouched. */
export const ATLAS_TITLES:Record<string,string>={
 archive_mixed_organ:'Mixed-organ archive',archive_concept_referral:'Concept referral',archive_gemma:'Gemma comparison',
 archive_primary_conditions:'Primary-condition benchmark',archive_qwen_hierarchy:'Qwen hierarchy',
 tomato_leaf_matched_history:'Leaf-only screens',tomato_full_refinement_history:'Qwen leaf refinement',tomato_source_cell_history:'Source-cell diagnostic',
 tomato_source_refinement:'Source refinement',tomato_dino_anchoring:'DINO anchoring',tomato_leaf_benchmarks:'Specialist / VLM comparison',
 tomato_geometry:'Geometry training',tomato_patch:'Patch-score training',tomato_second_opinion:'Learned second opinion',
 tomato_semantic_scope:'Answer or abstain',tomato_guided_reliability:'Reliability students',tomato_augmentation:'Crop consistency',
 tomato_crop_screen:'Crop-pair screen',tomato_regional_comparison:'Regional comparison',tomato_reliability:'Guidance controls',
 tomato_score_adjustment:'Score-offset diagnostic',tomato_vote:'Checkpoint vote',tomato_comparison:'Tomato retained comparison',
 flowers_baseline:'Compact baseline',flowers_branch_audit:'Branch audit',flowers_coverage:'Coverage weighting',flowers_coverage_audit:'Coverage diagnosis',
 flowers_fusion:'Fusion controls',flowers_dino:'Frozen DINO teacher',flowers_failed_evaluation:'Final-evaluation failure',
 flowers_historical_runtime:'Historical runtime',flowers_kd:'Ordinary distillation',flowers_view_transfer:'View transfer',flowers_final_test:'Frozen test',
 flowers_repaired_replay:'Repaired replay',flowers_adaptive_failure:'Telemetry abort',flowers_adaptive:'Adaptive completion',flowers_vmrel:'Teaching bridge',
};
export const atlasTitle=(row:CatalogStudy)=>ATLAS_TITLES[row.id]??row.title;
export function atlasRows(value:CatalogEnvelope,filter:AtlasFilter):CatalogStudy[]{
 const original=new Set(filterAtlas(value,filter).map(r=>r.id));
 const q=filter.q.trim().toLocaleLowerCase();
 return filterAtlas(value,{...filter,q:''}).filter(r=>original.has(r.id)||atlasTitle(r).toLocaleLowerCase().includes(q));
}
export function restoreAtlasScroll(saved:{key:string;top:number},key:string,workspace:{scrollTop:number}|null):boolean{
 if(saved.key!==key||!workspace)return false;
 workspace.scrollTop=saved.top;
 return true;
}
export const atlasDetailCapacity=(workspaceBottom:number,panelTop:number)=>Math.max(0,Math.floor(workspaceBottom-panelTop-12));

/** Only validated saved objects call this; live image fields cannot cross it. */
export function savedWorkingObject(props:Pick<PageProps,'route'|'query'>,value:Omit<WorkingObject,'origin'|'returnTo'>):WorkingObject{
 return {id:value.id,title:value.title,origin:'saved',task:value.task,population:value.population,selection:value.selection,
  returnTo:props.route+(props.query.size?'?'+props.query.toString():''),source:value.source};
}
