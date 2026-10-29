import {requireResult,type DemoResult} from '../live';

// Presentation checks, not a replacement for the server's pinned asset admission.
export const TOMATO_MODEL={id:'tomato_compact:cross_source:20260926',checkpoint_sha256:'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad'} as const;
export const FLOWER_MODELS={
 A:{id:'flowers_fixed:ordinary:17',checkpoint_sha256:'4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e',training_condition:'ordinary',seed:17,selected_epoch:15},
 B:{id:'flowers_fixed:view_matched:17',checkpoint_sha256:'b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd',training_condition:'view_matched',seed:17,selected_epoch:20},
} as const;
export interface FlowerReadiness {schema:'leaflab_flower_guide_readiness_v1';ready:boolean;reason:string;models:{A:DemoResult['model'];B:DemoResult['model']}}
export interface FlowerPair {
 schema:'leaflab_flower_guide_v1';origin:'live_inference';request_id:string;task_id:'flowers';
 input:DemoResult['input'];models:{A:DemoResult;B:DemoResult};execution:DemoResult['execution'];timing:DemoResult['timing'];
}
export type GuideResult=DemoResult|FlowerPair;
export function requireGuide(ok:unknown,message='The field guide response did not match its captured identity.'):asserts ok{if(!ok)throw new Error(message);}
export const object=(v:unknown):v is Record<string,any>=>v!==null&&typeof v==='object'&&!Array.isArray(v);
export function requireFlowerModel(value:unknown,arm:'A'|'B'):asserts value is DemoResult['model']{
 requireGuide(object(value)&&Object.entries(FLOWER_MODELS[arm]).every(([key,expected])=>value[key]===expected));
}
export function requireFlowerReadiness(value:unknown):FlowerReadiness{
 requireGuide(object(value)&&value.schema==='leaflab_flower_guide_readiness_v1'&&typeof value.ready==='boolean'&&typeof value.reason==='string'&&object(value.models)&&Object.keys(value.models).length===2);
 requireFlowerModel(value.models.A,'A');requireFlowerModel(value.models.B,'B');return value as FlowerReadiness;
}
export function requireTomatoResult(value:unknown,id:string,hash:string):DemoResult{
 const result=requireResult(value,{taskId:'tomato',commandId:id,inputSha256:hash,modelId:TOMATO_MODEL.id});
 requireGuide(result.model.checkpoint_sha256===TOMATO_MODEL.checkpoint_sha256);return result;
}
export function requireFlowerPair(value:unknown,id:string,hash:string):FlowerPair{
 requireGuide(object(value)&&value.schema==='leaflab_flower_guide_v1'&&value.origin==='live_inference'&&value.task_id==='flowers'&&value.request_id===id&&value.input?.sha256===hash&&object(value.models)&&Object.keys(value.models).length===2);
 const A=requireResult(value.models.A,{taskId:'flowers',commandId:id,inputSha256:hash,modelId:FLOWER_MODELS.A.id});
 const B=requireResult(value.models.B,{taskId:'flowers',commandId:id,inputSha256:hash,modelId:FLOWER_MODELS.B.id});
 requireFlowerModel(A.model,'A');requireFlowerModel(B.model,'B');
 requireGuide(A.input.width===value.input.width&&B.input.width===value.input.width&&A.input.height===value.input.height&&B.input.height===value.input.height);
 requireGuide(A.views.every((view,i)=>view.rgb_sha256===B.views[i].rgb_sha256&&view.data_base64===B.views[i].data_base64));
 requireGuide(value.execution?.student_forward_calls===2&&value.execution.teacher_forward_calls===0&&value.execution.controller_calls===0&&typeof value.timing?.total_seconds==='number'&&Number.isFinite(value.timing.total_seconds)&&value.timing.total_seconds>=0&&typeof value.timing.scope==='string');
 return value as FlowerPair;
}
export function guideModels(result:GuideResult):Record<string,DemoResult>{return 'models' in result?result.models:{tomato:result};}
