/** Reviewed editorial navigation only. Source tasks, findings, statuses and metrics win. */
import type {CatalogEnvelope, CatalogStudy} from '../evidence/data';
export type StudyId='tomato'|'flowers';
export type Chapter={id:string;study:StudyId;title:string;path:string;question:string;summary:string;recordIds:readonly string[];initial:string};
export const STUDY_CHAPTERS:readonly Chapter[]=[
 {id:'reference-comparisons', study:'tomato', title:'Reference comparisons', path:'/tomato/chapters/reference-comparisons', question:'Which result belongs to which population?', summary:'Earlier leaf-focused comparisons retain their source-specific populations and scoring rules.', initial:'tomato_leaf_benchmarks', recordIds:['tomato_leaf_matched_history','tomato_full_refinement_history','tomato_leaf_benchmarks']},
 {id:'refinement-reliability', study:'tomato', title:'Refinement & reliability', path:'/tomato/chapters/refinement-reliability', question:'Which added complexity earned its place?', summary:'Inspect regional, representation, routing and reliability attempts, including their negative and mixed findings.', initial:'tomato_source_refinement', recordIds:['tomato_source_cell_history','tomato_source_refinement','tomato_dino_anchoring','tomato_geometry','tomato_patch','tomato_second_opinion','tomato_semantic_scope','tomato_guided_reliability']},
 {id:'continuation-controls', study:'tomato', title:'Continuation controls', path:'/tomato/chapters/continuation-controls', question:'Did the changes beat their controls?', summary:'Crop, guidance, offset and voting controls retain their unsuccessful outcomes; they are not independent cohorts.', initial:'tomato_augmentation', recordIds:['tomato_augmentation','tomato_crop_screen','tomato_regional_comparison','tomato_reliability','tomato_score_adjustment','tomato_vote']},
 {id:'application-comparison', study:'tomato', title:'Application comparison', path:'/tomato/chapters/application-comparison', question:'Where did Compact gain and where did it fail?', summary:'Inspect retained model-family outputs, paired errors and unequal class/source support on the exposed development panel.', initial:'tomato_comparison', recordIds:['tomato_comparison']},
 {id:'foundations', study:'flowers', title:'Foundations', path:'/flowers/foundations', question:'What did the student establish before teaching?', summary:'Overview/detail baselines, branch errors, coverage and fusion controls establish the system being taught.', initial:'flowers_baseline', recordIds:['flowers_baseline','flowers_branch_audit','flowers_coverage','flowers_coverage_audit','flowers_fusion']},
 {id:'fixed', study:'flowers', title:'Phase I · Fixed teaching', path:'/flowers/phases/fixed', question:'What should the teacher teach?', summary:'Main view-supervision gain supported; pairing mechanism unresolved. Supporting development and integrity records retain their own roles.', initial:'flowers_final_test', recordIds:['flowers_dino','flowers_failed_evaluation','flowers_historical_runtime','flowers_kd','flowers_view_transfer','flowers_final_test','flowers_repaired_replay']},
 {id:'adaptive', study:'flowers', title:'Phase II · Adaptive teaching', path:'/flowers/phases/adaptive', question:'How should teaching be allocated?', summary:'The adaptive study completed; its required benefit was not established. The earlier interrupted attempt remains a separate record.', initial:'flowers_adaptive', recordIds:['flowers_adaptive_failure','flowers_adaptive']},
 {id:'bridge', study:'flowers', title:'Bridge supplement', path:'/flowers/supplement', question:'What does fixed teaching show at the same training length?', summary:'Separate exposed-validation comparison, new fits and reused adaptive endpoints; original failed gates remain unchanged.', initial:'flowers_vmrel', recordIds:['flowers_vmrel']},
];
export const HISTORICAL_IDS:readonly string[]=['archive_mixed_organ','archive_concept_referral','archive_gemma','archive_primary_conditions','archive_qwen_hierarchy'];
type RecordIdentity=Pick<CatalogStudy,'id'|'task'>;
export function studyForRecord(record:Pick<CatalogStudy,'task'>):StudyId|null{return record.task==='tomato'||record.task==='flowers'?record.task:null;}
export function chapterForRecord(record:RecordIdentity){return STUDY_CHAPTERS.find(c=>c.study===record.task&&c.recordIds.includes(record.id));}
export function recordPath(record:RecordIdentity){return '/'+(studyForRecord(record)??'research')+'/stages/'+encodeURIComponent(record.id);}
export function chapterRecords(catalog:CatalogEnvelope, chapterId:string){return catalog.studies.filter(r=>chapterForRecord(r)?.id===chapterId);}
export function manifestIssues(catalog:CatalogEnvelope){
 const issues:string[]=[], ids=[...STUDY_CHAPTERS.flatMap(c=>[...c.recordIds]),...HISTORICAL_IDS];
 if(new Set(ids).size!==ids.length)issues.push('Duplicate primary chapter membership.');
 for(const id of ids){const row=catalog.studies.find(r=>r.id===id);if(!row)issues.push('Mapped record unavailable: '+id);else if(HISTORICAL_IDS.includes(id)?row.task!=='historical':!chapterForRecord(row))issues.push('Source task disagrees with chapter map: '+id);}
 for(const row of catalog.studies)if(!ids.includes(row.id))issues.push('Chapter not assigned: '+row.id);
 return issues;
}

/** Each cross-reference is justified in the reviewed phase map, not inferred from an ID. */
const RELATED:Record<string, Array<[string, string]>>={
 flowers_coverage:[['flowers_coverage_audit','Saved-output diagnosis of these same coverage fits, not another recognizer.']],
 flowers_coverage_audit:[['flowers_coverage','Reanalysis of the same coverage fits.']],
 flowers_view_transfer:[['flowers_final_test','Official-test evaluation of these frozen selected checkpoints.']],
 flowers_final_test:[['flowers_view_transfer','Development selected the same checkpoints later evaluated here.'],['flowers_repaired_replay','Original-runtime replay supports integrity, not another accuracy gain.']],
 flowers_repaired_replay:[['flowers_failed_evaluation','Replay repairs the earlier evaluator issue.'],['flowers_final_test','Replay before test release supports this evaluation, not retraining.']],
 flowers_failed_evaluation:[['flowers_repaired_replay','Original-runtime replay repairs the evaluator issue.']],
 flowers_adaptive_failure:[['flowers_adaptive','Later completed negative study; the interrupted attempt keeps its own status.']],
 flowers_adaptive:[['flowers_adaptive_failure','Earlier telemetry abort, not the status of the completed study.'],['flowers_vmrel','Supplement reuses these adaptive endpoints.']],
 flowers_vmrel:[['flowers_adaptive','Reuses adaptive endpoints and adds fits; not independent confirmation.']],
 tomato_source_cell_history:[['tomato_source_refinement','Overlapping source-gate explanation, not an independent confirmation.']],
 tomato_augmentation:[['tomato_comparison','Same exposed development membership; different controls and output rules.']],
 tomato_crop_screen:[['tomato_comparison','Same exposed development membership; likelihood and greedy outputs retain different rules.']],
 tomato_regional_comparison:[['tomato_comparison','Same exposed development membership, not a new cohort.']],
 tomato_reliability:[['tomato_comparison','Same exposed development membership, not independent confirmation.']],
 tomato_score_adjustment:[['tomato_comparison','Shared development membership; calibration/evaluation roles remain exposed.']],
 tomato_vote:[['tomato_comparison','Saved-output comparison on reused development membership.']],
};
export function relatedLinks(record:RecordIdentity){
 const chapter=chapterForRecord(record), links:Array<{label:string;path:string;explanation:string}>=[];
 if(chapter)links.push({label:chapter.title, path:chapter.path, explanation:'Primary editorial chapter; source evidence and status are unchanged.'});
 if(!chapter)return links;
 for(const [id, explanation]of RELATED[record.id]??[]){const target=STUDY_CHAPTERS.find(c=>c.recordIds.includes(id));if(target?.study===record.task)links.push({label:id.replaceAll('_',' '), path:recordPath({id, task:target.study}), explanation});}
 return links;
}
