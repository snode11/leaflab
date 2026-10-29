import test from 'node:test';
import assert from 'node:assert/strict';
import {ApiError,type Api} from '../src/live';
import {demo,pair,picture,inputFile,readiness,flowerReadiness,FLOWER_PINS} from './field-guide-fixtures';
const {FieldGuideSession}=await import('../src/field-guide/session');
const contracts=await import('../src/field-guide/contracts');
const id='a'.repeat(32),nextId='b'.repeat(32);
const deferred=<T,>()=>{let resolve!:(value:T)=>void,reject!:(reason:unknown)=>void;const promise=new Promise<T>((yes,no)=>{resolve=yes;reject=no;});return {promise,resolve,reject};};
const readyApi:Api=async path=>path.includes('flower-guides/readiness')?flowerReadiness():readiness();

test('session is inert on construction, preserves separate task inputs and publishes stable external-store snapshots',async()=>{
 let calls=0;const s=new FieldGuideSession(async()=>{calls++;return readiness();});assert.equal(calls,0);assert.equal(s.getSnapshot(),s.getSnapshot());
 let changes=0;const off=s.subscribe(()=>changes++),before=s.getSnapshot();await s.select('tomato',inputFile('tomato.jpg'));await s.select('flowers',inputFile('flower.jpg'));
 assert.equal(s.getSnapshot().tasks.tomato.image?.name,'tomato.jpg');assert.equal(s.getSnapshot().tasks.flowers.image?.name,'flower.jpg');assert.notEqual(s.getSnapshot(),before);assert.equal(changes>0,true);off();
});

test('newest file intent wins within each task and a task switch cannot move its photo to the other task',async()=>{
 const first=deferred<ReturnType<typeof picture>>(),second=deferred<ReturnType<typeof picture>>();
 const s=new FieldGuideSession(readyApi,{prepare:file=>file.name==='first.jpg'?first.promise:second.promise});
 const a=s.select('tomato',inputFile('first.jpg')),b=s.select('tomato',inputFile('second.jpg'));second.resolve(picture('second.jpg'));await b;first.resolve(picture('first.jpg'));await a;
 assert.equal(s.getSnapshot().tasks.tomato.image?.name,'second.jpg');assert.equal(s.getSnapshot().tasks.flowers.image,undefined);
});

test('strict pair admission binds both actual arms, epoch/checkpoint, request, pixels, usage declarations and real score shapes',()=>{
 const p=picture(),good=pair(id,p.sha256);assert.equal(contracts.requireFlowerPair(good,id,p.sha256).models.A.model.id,FLOWER_PINS.A.id);
 for(const mutate of [(v:any)=>v.models.A.model.checkpoint_sha256='0'.repeat(64),(v:any)=>v.models.A.model.selected_epoch=20,(v:any)=>v.models.B.request_id=nextId,(v:any)=>v.models.A.input.sha256='f'.repeat(64),(v:any)=>v.input.width=401,(v:any)=>v.execution.teacher_forward_calls=1,(v:any)=>v.models.B.prediction.probabilities.pop(),(v:any)=>v.models.A.views[2].rgb_sha256='e'.repeat(64),(v:any)=>v.models.A.origin='saved',(v:any)=>v.models.C=structuredClone(v.models.A)]){
  const bad=structuredClone(good);mutate(bad);assert.throws(()=>contracts.requireFlowerPair(bad,id,p.sha256));
 }
 const badReady=flowerReadiness();badReady.models.A.id='flowers_fixed:view_matched:17';assert.throws(()=>contracts.requireFlowerReadiness(badReady));
});

test('one actual request uses exact bytes, a distinct pair route/body, and no second teacher/controller or inferred A answer',async()=>{
 const calls:Array<{path:string;body?:Record<string,string>}>=[];const s=new FieldGuideSession(async(path,body)=>{calls.push({path,body});if(!body)return path.includes('flower-guides')?flowerReadiness():readiness();return {id,task_id:'flowers',status:'completed',result:pair(id,s.getSnapshot().tasks.flowers.image!.sha256)};},{newCommand:()=>id});
 await s.select('flowers',inputFile());await s.check('flowers');await s.submit('flowers');
 assert.deepEqual(calls.at(-1),{path:'/api/demo/flower-guides',body:{command_id:id,data_base64:s.getSnapshot().tasks.flowers.image!.encoded}});
 const result=s.getSnapshot().tasks.flowers.completed!;assert.equal(result.result.task_id,'flowers');assert.equal((result.result as any).models.A.prediction.class_id,2);assert.equal((result.result as any).models.B.prediction.class_id,76);assert.equal(s.isCurrent('flowers'),true);
});

test('late completion is visibly previous after a different image intent, never attached to the new photo',async()=>{
 const pending=deferred<unknown>();let hash='';const s=new FieldGuideSession(async(path,body)=>body?pending.promise:readiness(),{newCommand:()=>id});
 await s.select('tomato',inputFile('first.jpg'));hash=s.getSnapshot().tasks.tomato.image!.sha256;await s.check('tomato');const work=s.submit('tomato');await s.select('tomato',inputFile('second.jpg'));
 pending.resolve({id,task_id:'tomato',status:'completed',result:demo('tomato',id,hash)});await work;
 assert.equal(s.getSnapshot().tasks.tomato.image?.name,'second.jpg');assert.equal(s.getSnapshot().tasks.tomato.completed?.image.name,'first.jpg');assert.equal(s.isCurrent('tomato'),false);
});

test('uncertain POST recovers only its known ID with GET and never auto-submits/retries or crosses tasks',async()=>{
 const calls:string[]=[];let sent=0;const s=new FieldGuideSession(async(path,body)=>{calls.push((body?'POST ':'GET ')+path);if(body){sent++;throw new ApiError('Connection interrupted',undefined,true);}if(path.endsWith('/'+id))return {id,task_id:'tomato',status:'completed',result:demo('tomato',id,s.getSnapshot().tasks.tomato.image!.sha256)};return path.includes('flower-guides')?flowerReadiness():readiness();},{newCommand:()=>id});
 await s.select('tomato',inputFile());await s.check('tomato');await s.submit('tomato');assert.equal(s.getSnapshot().tasks.tomato.request?.phase,'uncertain');
 await s.submit('tomato');await s.select('flowers',inputFile('flower.jpg'));await s.check('flowers');await s.submit('flowers');assert.equal(sent,1);
 await s.recover('tomato');assert.equal(calls.at(-1),'GET /api/demo/jobs/'+id);assert.equal(sent,1);assert.equal(s.isCurrent('tomato'),true);
});

test('failed or malformed requests retain the previous completed result explicitly, without saved fallback',async()=>{
 let counter=0,mode:'ok'|'failed'|'malformed'='ok';const s=new FieldGuideSession(async(path,body)=>{if(!body)return readiness();if(mode==='failed')throw new ApiError('Unavailable assets',503);const requestId=body.command_id;return {id:requestId,task_id:'tomato',status:'completed',result:demo('tomato',mode==='malformed'?id:requestId,s.getSnapshot().tasks.tomato.image!.sha256)};},{newCommand:()=>[id,nextId,'c'.repeat(32)][counter++]});
 await s.select('tomato',inputFile());await s.check('tomato');await s.submit('tomato');const completed=s.getSnapshot().tasks.tomato.completed;
 mode='failed';await s.submit('tomato');assert.equal(s.getSnapshot().tasks.tomato.completed,completed);assert.equal(s.getSnapshot().tasks.tomato.request?.phase,'failed');assert.equal(s.isCurrent('tomato'),false);
 mode='malformed';await s.submit('tomato');assert.equal(s.getSnapshot().tasks.tomato.completed,completed);assert.equal(s.getSnapshot().tasks.tomato.request?.phase,'uncertain');assert.equal(s.isCurrent('tomato'),false);
});

test('stale GET cannot replace a later request and export includes identities/scores/limits but no image bytes',async()=>{
 const pending=deferred<unknown>();let posts=0;const s=new FieldGuideSession(async(path,body)=>{if(body){posts++;return posts===1?{id,task_id:'tomato',status:'queued'}:{id:nextId,task_id:'tomato',status:'completed',result:demo('tomato',nextId,s.getSnapshot().tasks.tomato.image!.sha256)};}if(path.endsWith('/'+id))return pending.promise;return readiness();},{newCommand:()=>posts===0?id:nextId});
 await s.select('tomato',inputFile());await s.check('tomato');await s.submit('tomato');const work=s.recover('tomato');pending.resolve({id,task_id:'tomato',status:'failed',error:'Synthetic known failure'});await work;await s.submit('tomato');
 const exported=s.export('tomato');assert.equal(exported.result.request_id,nextId);assert.equal(exported.result.origin,'live_inference');assert.equal(exported.matches_selected_input,true);const result=s.getSnapshot().tasks.tomato.completed!.result;assert.ok('prediction' in result);assert.deepEqual(exported.result.models.tomato.prediction.probabilities,result.prediction.probabilities);
 assert.doesNotMatch(JSON.stringify(exported),/data_base64|data:image|"encoded"|"views"/);assert.ok(exported.limits.length>0);
});

test('a failed new image intent cannot accidentally submit the still-visible previous bytes',async()=>{
 let posts=0;const s=new FieldGuideSession(async(path,body)=>{if(body)posts++;return readiness();},{prepare:async file=>{if(file.name==='bad.jpg')throw new Error('Rejected synthetic file');return picture(file.name);}});
 await s.select('tomato',inputFile());await s.check('tomato');const old=s.getSnapshot().tasks.tomato.image;await s.select('tomato',inputFile('bad.jpg'));await s.submit('tomato');assert.equal(posts,0);assert.equal(s.getSnapshot().tasks.tomato.image,old);assert.ok(s.getSnapshot().tasks.tomato.inputError);
});
