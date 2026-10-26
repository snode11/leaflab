import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import * as sessionModule from '../src/experiment-studio/session';
import {TomatoOpening} from '../src/TomatoReview';
import * as reviewPages from '../src/TomatoReview';
import type {TomatoReviewData} from '../src/tomato-review';
import {LiveSession,ApiError} from '../src/live';
import {createHash} from 'node:crypto';
import {detailFixture} from './tomato-fixture';

function savedComparison(){
 const raw=JSON.parse(readFileSync(new URL('../../../outputs/leaf_recognition/compact_case_assessment_20261015/selection.json',import.meta.url),'utf8'));
 const photos=['E01','E02'].map(caseId=>{const r=raw.cases.find((c:any)=>c.case===caseId);return {alias:caseId==='E01'?'T007':'T013',image_id:r.image_id,case_id:caseId,image_url:'/api/tomato-review/historical/'+(caseId==='E01'?'T007':'T013')+'.jpg',sha256:r.original.sha256,bytes:r.original.bytes,reference:r.label,compact:r.compact.prediction,qwen43:r.qwen_predictions['43'],probabilities:r.compact.probabilities,source:'PlantSeg'};});
 return {historical:{population:138,photos},public_diagnostic:{}} as unknown as TomatoReviewData;
}
test('Compare opens the exact E02/T013 disagreement with two saved judgments and no automatic request',()=>{
 const data=savedComparison(),before=JSON.stringify(data),saved=globalThis.fetch;let calls=0;
 globalThis.fetch=()=>{calls++;throw Error('No inference or source request in SSR');};
 try{
  const page=html(<TomatoOpening navigate={()=>{calls++;}} choose={()=>{calls++;}} retained={()=>{calls++;}} openingExample={false} data={data}/>);
  assert.match(page,/T013/);assert.match(page,/E02/);assert.match(page,/historical\/T013\.jpg/);assert.match(page,/historical\/T007\.jpg/);
  for(const text of ['data-comparison-operand="compact"','data-comparison-operand="qwen43"','Early blight','Leaf mold','Inspect the difference','prepared JPEG','different pipeline inputs'])assert.ok(page.includes(text),text);
  assert.match(page,/Whole-photo reference[\s\S]*Leaf mold/);assert.doesNotMatch(page,/Qwen[^<]*\d+(?:\.\d+)?%/);
  assert.equal(calls,0);assert.equal(JSON.stringify(data),before);
 }finally{globalThis.fetch=saved;}
});
test('retained reference display remains deliberate in depth; opening leads to saved trials and lab stays separate',()=>{
 const Panel=(reviewPages as any).TomatoComparisonJudgments;assert.equal(typeof Panel,'function');const photo=savedComparison().historical.photos[1];
 const hidden=html(<Panel photo={photo} revealed={false} onReveal={()=>{}} onChallenge={()=>{}}/>),revealed=html(<Panel photo={photo} revealed onReveal={()=>{}} onChallenge={()=>{}}/>);
 assert.doesNotMatch(hidden,/Publisher reference: Leaf mold/);assert.match(hidden,/Reveal reference/);
 assert.match(revealed,/Publisher reference: Leaf mold/);assert.match(revealed,/Challenge the specialist/);assert.match(revealed,/not a correction|not automatically a correction/);
 const source=readFileSync(new URL('../src/TomatoReview.tsx',import.meta.url),'utf8'),saved=readFileSync(new URL('../src/claim-test/SavedTrialPage.tsx',import.meta.url),'utf8');
 assert.match(source,/savedTrialPath\(/);assert.match(readFileSync(new URL('../src/claim-test/selectors.ts',import.meta.url),'utf8'),/\/tomato\/claim-test\?/);assert.match(saved,/\/tomato\/challenge\?case=/);assert.match(saved,/depth:true/);
});
test('Compare preserves aggregate public Context Trial upload and teaching paths without touching old LiveSession',()=>{
 const old=new LiveSession(async()=>{throw Error('Old native session must not be used');}),before=old.snapshot,page=html(<TomatoOpening navigate={()=>{}} choose={()=>{}} retained={()=>{}} openingExample={false} data={savedComparison()}/>);
 for(const text of ['138','public-photo check','Context Trial','Start with Tomato','Open retained example','Flowers teaching'])assert.ok(page.includes(text),text);
 assert.equal(old.snapshot,before);assert.match(page,/no healthy or unknown class/);assert.match(page,/No cropped Qwen result/);
});
test('integer oriented crop validation is half-open, bounded and at least 32 pixels per side',()=>{
 const validate=(sessionModule as any).validateRegion;assert.equal(typeof validate,'function');
 assert.deepEqual(validate([0,0,300,200],300,200),[0,0,300,200]);assert.deepEqual(validate([10,20,42,52],300,200),[10,20,42,52]);
 for(const bounds of [[false,0,40,40],[0.5,0,40,40],['0',0,40,40],[-1,0,40,40],[0,0,301,40],[0,0,40,201],[0,0,31,40],[40,0,0,40],[0,0,40,40,50]])assert.throws(()=>validate(bounds,300,200));
});
test('pointer geometry respects object-fit letterboxing and EXIF-oriented dimensions rather than CSS pixels',()=>{
 const point=(sessionModule as any).originalPoint;assert.equal(typeof point,'function');
 const box={left:100,top:20,width:600,height:400};
 assert.equal(point(110,25,box,200,400),undefined,'letterbox is not photograph content');
 assert.deepEqual(point(300,20,box,200,400),[0,0]);assert.deepEqual(point(400,220,box,200,400),[100,200]);assert.deepEqual(point(500,420,box,200,400),[200,400]);
 assert.deepEqual(point(1000,1000,box,200,400,true),[200,400],'captured drag end clamps to original bounds');
});
test('drag bounds are direction-independent integer pixels, with no client crop or invented second view',()=>{
 const from=(sessionModule as any).regionFromPoints;assert.equal(typeof from,'function');
 assert.deepEqual(from([100.2,110.8],[10.4,20.1],300,200),[10,20,101,111]);assert.deepEqual(from([10.4,20.1],[100.2,110.8],300,200),[10,20,101,111]);
 assert.throws(()=>from([10,10],[20,20],300,200));
});
test('independent experiment constructor and local selection do not issue POST or mutate LiveSession',()=>{
 const Session=(sessionModule as any).TomatoExperimentSession;assert.equal(typeof Session,'function');let calls=0;
 const session=new Session(async()=>{calls++;throw Error('No automatic request');});assert.deepEqual(session.getSnapshot().attempts,[]);assert.equal(session.busy(),false);assert.equal(calls,0);
});

const hash=(bytes:Uint8Array)=>createHash('sha256').update(bytes).digest('hex');
const encoded=(bytes:Uint8Array)=>Buffer.from(bytes).toString('base64');
function source(n=1){const raw=new Uint8Array([255,216,n,255,217]);return {alias:'T013',caseId:'E02',imageId:'generated-'+n,reference:'leaf_mold',sha256:hash(raw),bytes:raw.length,dataBase64:encoded(raw),mime:'image/jpeg',width:300,height:200};}
function png(width:number,height:number){const raw=new Uint8Array(24);raw.set([137,80,78,71,13,10,26,10],0);raw.set([73,72,68,82],12);new DataView(raw.buffer).setUint32(16,width);new DataView(raw.buffer).setUint32(20,height);return raw;}
function readiness(){return {schema:'leaflab_demo_readiness_v1',default_task_id:'tomato',tasks:['tomato','flowers'].map(task_id=>({task_id,display_name:task_id,ready:true,status:'available_unverified',reason:'generated fixture',model_id:task_id==='tomato'?'tomato_compact:cross_source:20260926':'generated-flowers',class_count:task_id==='tomato'?3:102}))};}
function completed(body:any,original=source(),probabilities=[.2,.3,.5],environment='a'){
 const region=body.region,width=region?region[2]-region[0]:original.width,height=region?region[3]-region[1]:original.height,raw=region?png(width,height):new Uint8Array(Buffer.from(original.dataBase64,'base64')),input={sha256:hash(raw),width,height,mime:region?'image/png':original.mime,data_base64:encoded(raw)},id=body.command_id,classId=probabilities.indexOf(Math.max(...probabilities)),logits=probabilities.map(p=>p===0?-1000:Math.log(p));
 const demo={schema:'leaflab_demo_prediction_v1',origin:'live_inference',request_id:id,task_id:'tomato',input:{sha256:input.sha256,width,height},prediction:{class_id:classId,label:['early_blight','late_blight','leaf_mold'][classId],display_name:null,probabilities},branches:{overview_probabilities:[...probabilities],detail_probabilities:[...probabilities],overview_logits:[...logits],detail_logits:[...logits],unavailable_reason:null},views:Array.from({length:10},(_,i)=>{const row=Math.floor((i-1)/3),col=(i-1)%3;return {id:id+':'+i,index:i,kind:i===0?'overview':'detail',bounds:i===0?[0,0,width,height]:[Math.floor(col*width/4),Math.floor(row*height/4),Math.ceil((col+2)*width/4),Math.ceil((row+2)*height/4)],width:224,height:224,mime:'image/png',data_base64:encoded(png(224,224)),origin:'live_preprocessing',rgb_sha256:'c'.repeat(64)};}),model:{id:'tomato_compact:cross_source:20260926',checkpoint_sha256:environment.repeat(64),recipe:'generated-ten-view-equal-fusion'},runtime:{device:'cpu',dtype:'float32',threads:2,python:'3.11.generated',torch:'2.11.generated'},timing:{total_seconds:1,scope:'generated'},execution:{student_forward_calls:1,teacher_forward_calls:0,controller_calls:0},uncertainty:{status:'not_calibrated',score_semantics:'uncalibrated_closed_set'},limitations:['Synthetic fixture; not a model result.']};
 return {id,task_id:'tomato',status:'completed',wall_seconds:1,result:{schema:'leaflab_tomato_experiment_v1',origin:'live_inference',request_id:id,original:{sha256:original.sha256,width:original.width,height:original.height},region,input,demo_result:demo}};
}
function setup(reply?:(body:any,index:number)=>unknown|Promise<unknown>){
 const posts:any[]=[],gets:string[]=[],sources=[source(1),source(2)];let ids=0;
 const api=async(path:string,body?:any)=>{if(path==='/api/demo/readiness')return readiness();if(body){posts.push(structuredClone(body));return reply?reply(body,posts.length):completed(body,sources.find(s=>s.dataBase64===body.data_base64),body.region?[.2,.3,.5]:[.7,.2,.1]);}gets.push(path);throw Error('Unexpected GET '+path);};
 const session=new (sessionModule as any).TomatoExperimentSession(api,()=>String(++ids).padStart(32,'0'),async()=>{});
 return {session,posts,gets,sources,idCount:()=>ids};
}
test('historical source loading is GET/hash-bound and never crops or sends a label',async()=>{
 const load=(sessionModule as any).loadHistoricalOriginal;assert.equal(typeof load,'function');const s=source(),raw=new Uint8Array(Buffer.from(s.dataBase64,'base64')),photo={alias:s.alias,image_id:s.imageId,case_id:s.caseId,reference:s.reference,image_url:'/api/tomato-review/historical/T013.jpg',sha256:s.sha256,bytes:s.bytes};let calls=0;
 const fetcher=async(path:string,init:any)=>{calls++;assert.equal(path,photo.image_url);assert.equal(init.method,'GET');assert.equal(init.body,undefined);return new Response(raw,{headers:{'Content-Type':'image/jpeg'}});};
 const admitted=await load(photo,300,200,fetcher);assert.equal(admitted.sha256,s.sha256);assert.equal(admitted.dataBase64,s.dataBase64);assert.equal(admitted.width,300);assert.equal(calls,1);
 await assert.rejects(()=>load({...photo,sha256:'0'.repeat(64)},300,200,fetcher));
});
test('first explicit crop gets a fresh null-region baseline and later crops reuse that exact compatible baseline',async()=>{
 const {session,posts,sources}=setup();session.setSource(sources[0]);session.setRegion([10,20,110,100]);assert.equal(posts.length,0);await session.check();await session.run();
 assert.equal(posts.length,2);assert.equal(posts[0].region,null);assert.deepEqual(posts[1].region,[10,20,110,100]);for(const body of posts)assert.deepEqual(Object.keys(body).sort(),['command_id','data_base64','region']);
 const first=session.getSnapshot().attempts;assert.equal(first.length,2);assert.equal(first[0].kind,'baseline');assert.equal(first[1].baselineCommand,first[0].command);assert.equal(first[1].compatible,true);
 session.setRegion([20,30,140,120]);await session.run();assert.equal(posts.length,3);assert.deepEqual(posts[2].region,[20,30,140,120]);assert.equal(session.getSnapshot().attempts[2].baselineCommand,first[0].command);
 const dump=session.exportSession();assert.equal(dump.schema,'leaflab_tomato_experiment_session_v1');assert.equal(dump.attempts.length,3);assert.equal(dump.sources.length,1);assert.equal(dump.attempts[2].result.demo_result.views.length,10);
});
test('region edits, numeric invalidity, history selection and export never infer or mutate legacy work',async()=>{
 const {session,posts,sources}=setup(),old=new LiveSession(async()=>{throw Error('Forbidden legacy call');}),before=old.snapshot;session.setSource(sources[0]);await session.check();session.setRegion([0,0,100,100]);await session.run();const n=posts.length;
 session.setRegion([0,0,10,10]);assert.equal(session.getSnapshot().region,undefined);assert.match(session.getSnapshot().regionError,/32/);await session.run();assert.equal(posts.length,n);
 session.selectAttempt(session.getSnapshot().attempts[1].command);session.exportSession();assert.equal(posts.length,n);assert.equal(old.snapshot,before);
});
test('double-clicks do not allocate duplicate jobs and late results only finish their captured history',async()=>{
 let release!:(v:unknown)=>void;const gate=new Promise(resolve=>{release=resolve;});const {session,posts,sources}=setup(async(body,index)=>index===1?gate:completed(body,sources[0]));
 session.setSource(sources[0]);await session.check();session.setRegion([0,0,100,100]);const pending=session.run();session.run();assert.equal(posts.length,1);
 session.setSource(sources[1]);session.setRegion([20,20,180,180]);release(completed(posts[0],sources[0],[.7,.2,.1]));await pending;
 assert.equal(posts.length,2);assert.equal(posts[1].data_base64,sources[0].dataBase64);assert.deepEqual(posts[1].region,[0,0,100,100]);
 const s=session.getSnapshot();assert.equal(s.source.sha256,sources[1].sha256);assert.deepEqual(s.region,[20,20,180,180]);assert.equal(s.viewedCommand,undefined);assert.ok(s.attempts.every((a:any)=>a.source.sha256===sources[0].sha256));
});
test('known failures and unhelpful completed inputs remain in the complete attempt history',async()=>{
 const {session,posts,sources}=setup((body,index)=>index===2?{id:body.command_id,task_id:'tomato',status:'failed',error:'Generated failure',wall_seconds:1}:completed(body,sources[0],[.7,.2,.1]));session.setSource(sources[0]);await session.check();session.setRegion([0,0,100,100]);await session.run();assert.equal(session.getSnapshot().attempts[1].phase,'failed');
 session.setRegion([5,5,105,105]);await session.run();assert.equal(posts.length,3);assert.equal(session.getSnapshot().attempts.length,3);assert.equal(session.getSnapshot().attempts[2].phase,'completed');assert.equal(session.getSnapshot().attempts[2].result.demo_result.prediction.label,'early_blight');
});
test('a failed baseline never sends the captured crop or silently substitutes a saved score',async()=>{
 const {session,posts,sources}=setup(body=>({id:body.command_id,task_id:'tomato',status:'failed',error:'Generated failure',wall_seconds:1}));session.setSource(sources[0]);await session.check();session.setRegion([0,0,100,100]);await session.run();assert.equal(posts.length,1);assert.equal(session.getSnapshot().attempts[0].phase,'failed');assert.equal(session.getSnapshot().attempts[1].phase,'blocked');assert.equal(session.getSnapshot().attempts[1].result,undefined);
});
test('unknown acceptance recovers the same command and continues only its already-captured experiment',async()=>{
 const posts:any[]=[],gets:string[]=[],s=source();let id=0;
 const api=async(path:string,body?:any)=>{if(path==='/api/demo/readiness')return readiness();if(body){posts.push(body);if(posts.length===1)throw new ApiError('Synthetic interrupted request',undefined,true);return completed(body,s);}gets.push(path);return completed(posts[0],s,[.7,.2,.1]);};
 const session=new (sessionModule as any).TomatoExperimentSession(api,()=>String(++id).padStart(32,'0'),async()=>{});session.setSource(s);await session.check();session.setRegion([0,0,100,100]);await session.run();assert.equal(posts.length,1);assert.equal(session.getSnapshot().attempts[0].phase,'uncertain');await session.run();assert.equal(posts.length,1);
 const command=session.getSnapshot().attempts[0].command;await session.recover(command);assert.deepEqual(gets,['/api/demo/tomato-experiments/'+command]);assert.equal(posts.length,2);assert.equal(id,2);assert.deepEqual(posts[1].region,[0,0,100,100]);assert.equal(session.getSnapshot().attempts[1].phase,'completed');
});
test('queued jobs are observed by known-ID GET within the explicitly started run, never a second POST',async()=>{
 let body:any,gets=0;const s=source(),posts:any[]=[];const api=async(path:string,value?:any)=>{if(path==='/api/demo/readiness')return readiness();if(value){posts.push(value);body=value;return {id:value.command_id,task_id:'tomato',status:'queued'};}assert.equal(path,'/api/demo/tomato-experiments/'+body.command_id);gets++;return completed(body,s);};
 const session=new (sessionModule as any).TomatoExperimentSession(api,(()=>{let i=0;return()=>String(++i).padStart(32,'0');})(),async()=>{});session.setSource(s);await session.check();session.setRegion([0,0,100,100]);await session.run();assert.equal(posts.length,2);assert.equal(gets,2);
});
test('wrong source, request, region, input bytes or actual-view mapping is retained as rejected, never compared',async()=>{
 for(const tamper of [(r:any)=>r.request_id='f'.repeat(32),(r:any)=>r.original.sha256='0'.repeat(64),(r:any)=>r.region=[0,0,40,40],(r:any)=>r.input.sha256='0'.repeat(64),(r:any)=>r.demo_result.views[1].bounds=[0,0,1,1],(r:any)=>r.demo_result.branches.detail_probabilities=[.1,.1,.8]]){
  const {session,posts,sources}=setup(body=>{const r=completed(body,sources[0]);tamper(r.result);return r;});session.setSource(sources[0]);await session.check();session.setRegion([0,0,100,100]);await session.run();const s=session.getSnapshot();assert.equal(posts.length,1);assert.equal(s.attempts[0].phase,'rejected');assert.equal(s.attempts[0].result,undefined);assert.equal(session.busy(),true);
 }
});
test('a model/runtime change cannot reuse old baseline as a compatible comparison',async()=>{
 const {session,posts,sources}=setup((body,index)=>completed(body,sources[0],[.2,.3,.5],index===1?'a':'b'));session.setSource(sources[0]);await session.check();session.setRegion([0,0,100,100]);await session.run();let s=session.getSnapshot();assert.equal(s.attempts[1].phase,'completed');assert.equal(s.attempts[1].compatible,false);assert.match(s.attempts[1].error,/baseline|identity/i);
 session.setRegion([10,10,110,110]);await session.run();assert.equal(posts.length,4);assert.equal(posts[2].region,null);s=session.getSnapshot();assert.equal(s.attempts[3].compatible,true);
});
test('Challenge plot uses one 0–100% scale and actual rows, ten inputs, branches and every history outcome',async()=>{
 const pageModule=await import('../src/experiment-studio/TomatoChallenge');assert.equal(typeof pageModule.TomatoChallengePage,'function');assert.equal(pageModule.scorePosition(0),160);assert.equal(pageModule.scorePosition(1),460);
 const {session,sources}=setup();session.setSource(sources[0]);await session.check();session.setRegion([0,0,100,100]);await session.run();
 const data=savedComparison();Object.assign(data.historical.photos[1],{sha256:sources[0].sha256,image_id:sources[0].imageId,bytes:sources[0].bytes});
 const {ResultPresentationStore}=await import('../src/result-effects/presentation'),{ResultPresentationProvider}=await import('../src/result-effects/context'),store=new ResultPresentationStore(),result=session.getSnapshot().attempts.find((a:any)=>a.kind==='region').result;
 store.setPanel(['tomato-input',result.request_id,result.input.sha256,result.demo_result.model.checkpoint_sha256].join(':'),'inputs',true);
 const page=html(<ResultPresentationProvider store={store}><pageModule.TomatoChallengePage route="/tomato/challenge" query={new URLSearchParams('case=T013')} navigate={()=>{}} onReceipt={()=>{}} session={session} data={data}/></ResultPresentationProvider>);
 for(const text of ['Run selected region','Early blight','Late blight','Leaf mold','0%','100%','Actual ten inputs','Overview branch','Nine-tile detail','Complete attempt history','No cropped Qwen','not a correction','Export experiment session'])assert.ok(page.includes(text),text);
 assert.equal((page.match(/data-experiment-view=/g)||[]).length,10);assert.match(page,/baseline/);assert.match(page,/Left|left/);
});
test('all ten admitted historical originals including E01 are selectable and the default whole-frame control is explicit',async()=>{
 const {TomatoChallengePage}=await import('../src/experiment-studio/TomatoChallenge'),data=savedComparison(),raw=JSON.parse(readFileSync(new URL('../../../outputs/leaf_recognition/compact_case_assessment_20261015/selection.json',import.meta.url),'utf8')),audit=detailFixture().tomato.audit.records;
 data.historical.photos=raw.cases.map((r:any)=>{const record=audit.find(a=>a.id===r.image_id)!;return {alias:record.alias,image_id:r.image_id,case_id:r.case,image_url:'/api/tomato-review/historical/'+record.alias+'.jpg',sha256:r.original.sha256,bytes:r.original.bytes,reference:r.label,compact:r.compact.prediction,qwen43:r.qwen_predictions['43'],probabilities:r.compact.probabilities,source:record.source};});
 const {session,sources,posts}=setup();Object.assign(data.historical.photos.find(p=>p.alias==='T013')!,{sha256:sources[0].sha256,image_id:sources[0].imageId,bytes:sources[0].bytes});session.setSource(sources[0]);await session.check();
 const props={route:'/tomato/challenge',query:new URLSearchParams('case=T013'),navigate(){},onReceipt(){},session,data},page=html(<TomatoChallengePage {...props}/>);
 assert.match(page,/Historical original/);for(const photo of data.historical.photos)assert.ok(page.includes('value="'+photo.alias+'"'),photo.alias);assert.match(page,/E01 \/ T007/);
 assert.match(page,/Full-image control selected/);assert.match(page,/Run full-image control/);assert.match(page,/not a new observation/);assert.equal(posts.length,0);
 const blocked=html(<TomatoChallengePage {...props} externalBusy/>);assert.match(blocked,/<button class="primary" disabled=""[^>]*>Run full-image control/);assert.match(blocked,/old live session/);assert.equal(posts.length,0);
 const missing=html(<TomatoChallengePage {...props} query={new URLSearchParams('case=missing')}/>);assert.match(missing,/exact historical case is unavailable/);assert.doesNotMatch(missing,/<img/);
});
test('unknown acceptance with missing known job never causes a fresh-ID retry or hidden crop',async()=>{
 const posts:any[]=[],s=source();let ids=0;
 const api=async(path:string,body?:any)=>{if(path==='/api/demo/readiness')return readiness();if(body){posts.push(body);throw new ApiError('Generated interruption',undefined,true);}throw new ApiError('Generated missing job',404);};
 const session=new (sessionModule as any).TomatoExperimentSession(api,()=>String(++ids).padStart(32,'0'),async()=>{});session.setSource(s);await session.check();await session.run();await session.recover(session.getSnapshot().attempts[0].command);await session.run();
 assert.equal(posts.length,1);assert.equal(ids,2);assert.equal(session.getSnapshot().attempts[0].phase,'unavailable');assert.equal(session.getSnapshot().attempts[1].phase,'blocked');assert.equal(session.busy(),true);
});
test('UI crop geometry is server-owned, pointer capture and keyboard bounds are explicit, and motion has no queue',()=>{
 const source=readFileSync(new URL('../src/experiment-studio/TomatoChallenge.tsx',import.meta.url),'utf8');
 for(const text of ['onPointerDown={pointerDown}','onPointerMove={pointerMove}','onPointerUp={pointerUp}','setPointerCapture','originalPoint(','regionFromPoints(','step="1"','onKeyDown={moveWithKeys}'])assert.ok(source.includes(text),text);
 assert.doesNotMatch(source,/getContext\(|drawImage\(|toDataURL\(|\.submit\(|new LiveSession|requestAnimationFrame/);
 const css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8');for(const text of ['.experiment-studio','.experiment-compare','touch-action:none','object-fit:contain','prefers-reduced-motion','data-reduce-motion=true','@media(max-width:760px)',':focus-visible'])assert.ok(css.includes(text),text);
 assert.doesNotMatch(css,/overflow-x\s*:\s*(hidden|clip)|animation:\s*[^n]/);
});
test('completed response visibly pairs a fresh baseline label with the actual selected input before diagnostics disclosure',async()=>{
 const {TomatoChallengePage}=await import('../src/experiment-studio/TomatoChallenge'),{session,sources,posts}=setup();session.setSource(sources[0]);await session.check();session.setRegion([10,20,110,100]);await session.run();const n=posts.length,data=savedComparison();Object.assign(data.historical.photos[1],{sha256:sources[0].sha256,image_id:sources[0].imageId,bytes:sources[0].bytes});
 const page=html(<TomatoChallengePage route="/tomato/challenge" query={new URLSearchParams('case=T013')} navigate={()=>{}} onReceipt={()=>{}} session={session} data={data}/>);
 assert.match(page,/data-operand="original"[\s\S]*?<strong>Early blight/);assert.match(page,/data-operand="crop"[\s\S]*?<strong>Leaf mold/);
 assert.ok(page.includes('class="pinned-input-dock"'),'actual returned input stays visible before explicit inspection');
 assert.doesNotMatch(page,/class="experiment-linked-input"/);assert.match(page,/Inspect both inputs/);assert.equal(posts.length,n);assert.match(page,/not a correction/);
});
test('captured-input selection highlights the exact rectangle on the actual selected input, not an attention map',async()=>{
 const module=await import('../src/experiment-studio/TomatoChallenge'),Figure=(module as any).SelectedInputGeometry;assert.equal(typeof Figure,'function');const s=source(),result=completed({command_id:'a'.repeat(32),region:[10,20,110,100]},s).result;
 for(const index of [0,4,8]){const v=result.demo_result.views[index],page=html(<Figure result={result} viewIndex={index}/>);assert.ok(page.includes('data-highlight-bounds="'+v.bounds.join(',')+'"'));assert.ok(page.includes('x="'+v.bounds[0]+'"'));assert.ok(page.includes('width="'+(v.bounds[2]-v.bounds[0])+'"'));assert.match(page,/geometry, not attention/);assert.match(page,/relative to the selected input/);}
 const missing=html(<Figure result={result} viewIndex={99}/>);assert.match(missing,/Exact captured input is unavailable/);assert.doesNotMatch(missing,/<img/);
});
test('history thumbnails distinguish actual returned inputs from original-only failed placeholders',async()=>{
 const {TomatoChallengePage}=await import('../src/experiment-studio/TomatoChallenge'),{session,sources,posts}=setup((body,index)=>index===2?{id:body.command_id,task_id:'tomato',status:'failed',error:'Synthetic failure',wall_seconds:1}:completed(body,sources[0]));session.setSource(sources[0]);await session.check();session.setRegion([10,20,110,100]);await session.run();const n=posts.length,data=savedComparison();Object.assign(data.historical.photos[1],{sha256:sources[0].sha256,image_id:sources[0].imageId,bytes:sources[0].bytes});
 const page=html(<TomatoChallengePage route="/tomato/challenge" query={new URLSearchParams('case=T013')} navigate={()=>{}} onReceipt={()=>{}} session={session} data={data}/>);
 assert.equal((page.match(/data-history-thumbnail="actual-input"/g)||[]).length,1);assert.equal((page.match(/data-history-thumbnail="original-only"/g)||[]).length,1);assert.match(page,/Original only · processed input unavailable/);assert.match(page,/failed/);assert.equal(posts.length,n);
});
test('baseline and selected jobs cannot capture the same generated command identity',async()=>{
 let posts=0;const api=async(path:string)=>{if(path==='/api/demo/readiness')return readiness();posts++;throw Error('No colliding request may be sent');};
 const session=new (sessionModule as any).TomatoExperimentSession(api,()=>'a'.repeat(32),async()=>{});session.setSource(source());await session.check();
 await assert.rejects(()=>session.run(),/unique|identity/i);assert.equal(posts,0);assert.equal(session.getSnapshot().attempts.length,0);
});
test('captured branch consistency uses the existing absolute-plus-relative tolerance, not a looser flat bound',async()=>{
 const {session,posts,sources}=setup(body=>{const r=completed(body,sources[0]);r.result.demo_result.branches.overview_probabilities=[.200016,.299984,.5];r.result.demo_result.prediction.probabilities=[.200008,.299992,.5];return r;});
 session.setSource(sources[0]);await session.check();session.setRegion([0,0,100,100]);await session.run();assert.equal(posts.length,1);assert.equal(session.getSnapshot().attempts[0].phase,'rejected');
});
test('source authentication clears loading before publishing to the store aborts its own effect',{timeout:5000},async()=>{
 // Execute the unchanged production effect with generated bytes. The subscriber
 // models useSyncExternalStore's source-dependent cleanup, not a second loader.
 const text=readFileSync(new URL('../src/experiment-studio/TomatoChallenge.tsx',import.meta.url),'utf8');
 const effect=text.match(/useEffect\((\(\)=>\{if\(!photo\|\|source[\s\S]*?\}),\[session,photoIdentity/);
 assert.ok(effect,'execute the actual plain-JavaScript source-authentication effect');
 const {session,posts,sources}=setup(),s=sources[0],photo={...savedComparison().historical.photos[1],image_id:s.imageId,sha256:s.sha256,bytes:s.bytes};
 let loading=false,loadingAtPublication:boolean|undefined,cleanup:()=>void=()=>{},signal:AbortSignal|undefined,gets=0;
 let published!:()=>void;const completion=new Promise<void>(resolve=>{published=resolve;});
 const unsubscribe=session.subscribe(()=>{if(session.getSnapshot().source){loadingAtPublication=loading;cleanup();published();}});
 const effectBody=new Function('context','const {photo,source,dimensions,photoIdentity,fetch,loadHistoricalOriginal,session,setLoading,setSourceError}=context;return ('+effect[1]+');')({
  photo,source:undefined,dimensions:{id:photo.image_id+':'+photo.sha256,width:s.width,height:s.height},photoIdentity:photo.image_id+':'+photo.sha256,
  fetch:async(path:string,init:RequestInit)=>{gets++;assert.equal(path,photo.image_url);assert.equal(init.method,'GET');assert.equal(init.body,undefined);signal=init.signal as AbortSignal;return new Response(Buffer.from(s.dataBase64,'base64'),{headers:{'Content-Type':'image/jpeg'}});},
  loadHistoricalOriginal:sessionModule.loadHistoricalOriginal,session,setLoading:(value:boolean)=>{loading=value;},setSourceError:(message:string)=>{assert.equal(message,'');},
 });
 cleanup=effectBody();
 // Wait for the real hash promise and its cleanup/finally microtasks, not a timer.
 await completion;await new Promise<void>(resolve=>setImmediate(resolve));unsubscribe();
 assert.equal(session.getSnapshot().source?.sha256,s.sha256);assert.equal(gets,1);assert.equal(posts.length,0);assert.equal(signal?.aborted,true);
 assert.equal(loadingAtPublication,false,'successful source publication must not strand loading during synchronous cleanup');assert.equal(loading,false);
});
test('loading completion cannot enable Run without the exact current source identity',async()=>{
 const {TomatoChallengePage}=await import('../src/experiment-studio/TomatoChallenge'),{session,posts,sources}=setup(),s=sources[0],data=savedComparison();
 Object.assign(data.historical.photos[1],{image_id:s.imageId,sha256:s.sha256,bytes:s.bytes});session.setSource(s);await session.check();
 const render=()=>html(<TomatoChallengePage route="/tomato/challenge" query={new URLSearchParams('case=T013')} navigate={()=>{}} onReceipt={()=>{}} session={session} data={data}/>);
 const runAttributes=()=>render().match(/<button class="primary"([^>]*)>/)![1];
 assert.doesNotMatch(runAttributes(),/disabled/,'ready and exactly bound source is runnable');
 data.historical.photos[1].sha256='0'.repeat(64);assert.match(runAttributes(),/disabled/,'a different current SHA cannot run');
 data.historical.photos[1].sha256=s.sha256;data.historical.photos[1].image_id='other-image';assert.match(runAttributes(),/disabled/,'a different current image ID cannot run');assert.equal(posts.length,0);
});
test('run qualification visibly states the forced three-disease boundary',async()=>{
 const {TomatoChallengePage}=await import('../src/experiment-studio/TomatoChallenge'),{session,sources}=setup(),s=sources[0],data=savedComparison();
 Object.assign(data.historical.photos[1],{image_id:s.imageId,sha256:s.sha256,bytes:s.bytes});session.setSource(s);await session.check();
 const page=html(<TomatoChallengePage route="/tomato/challenge" query={new URLSearchParams('case=T013')} navigate={()=>{}} onReceipt={()=>{}} session={session} data={data}/>);
 assert.match(page,/Three disease labels; no healthy\/unknown class/);assert.match(page,/crop may contain only background/);
});
test('returning to an authenticated source clears a pending other-source loading latch',{timeout:5000},async()=>{
 const text=readFileSync(new URL('../src/experiment-studio/TomatoChallenge.tsx',import.meta.url),'utf8'),effect=text.match(/useEffect\((\(\)=>\{if\(!photo\|\|source[\s\S]*?\}),\[session,photoIdentity/);assert.ok(effect);
 const build=new Function('context','const {photo,source,dimensions,photoIdentity,fetch,loadHistoricalOriginal,session,setLoading,setSourceError}=context;return ('+effect[1]+');');
 const {session,posts,sources}=setup(),a=sources[0],b=sources[1],photo={...savedComparison().historical.photos[1],image_id:b.imageId,sha256:b.sha256,bytes:b.bytes},identity=photo.image_id+':'+photo.sha256;session.setSource(a);
 let loading=false,gets=0,signal:AbortSignal|undefined,release!:(response:Response)=>void,settled!:()=>void;
 const pending=new Promise<Response>(resolve=>{release=resolve;}),completion=new Promise<void>(resolve=>{settled=resolve;});
 const context={photo,source:undefined,dimensions:{id:identity,width:b.width,height:b.height},photoIdentity:identity,session,
  fetch:async(_path:string,init:RequestInit)=>{gets++;signal=init.signal as AbortSignal;return pending;},
  loadHistoricalOriginal:(...args:Parameters<typeof sessionModule.loadHistoricalOriginal>)=>sessionModule.loadHistoricalOriginal(...args).finally(settled),
  setLoading:(value:boolean)=>{loading=value;},setSourceError:(message:string)=>{assert.equal(message,'');},
 };
 const cleanup=build(context)();assert.equal(loading,true);cleanup();assert.equal(signal?.aborted,true);
 const knownPhoto={...photo,image_id:a.imageId,sha256:a.sha256,bytes:a.bytes};
 build({...context,photo:knownPhoto,photoIdentity:a.imageId+':'+a.sha256,source:session.getSnapshot().source})();
 release(new Response(Buffer.from(b.dataBase64,'base64'),{headers:{'Content-Type':'image/jpeg'}}));await completion;await new Promise<void>(resolve=>setImmediate(resolve));
 assert.equal(loading,false,'returning to a known source must clear the aborted fetch loading flag');assert.equal(session.getSnapshot().source?.sha256,a.sha256,'late B must never replace authenticated A');assert.equal(gets,1);assert.equal(posts.length,0);
 for(const noFetch of [{photo:undefined,source:undefined},{source:undefined,dimensions:{id:'stale',width:300,height:200}}]){loading=true;assert.equal(build({...context,...noFetch})(),undefined);assert.equal(loading,false,'a no-fetch transition cannot preserve a previous loading flag');}
});
test('a crop newly disagreeing with the reference is not described as still disagreeing',async()=>{
 const {TomatoChallengePage}=await import('../src/experiment-studio/TomatoChallenge'),{session,sources}=setup((body,index)=>completed(body,sources[0],index===1?[.1,.2,.7]:[.7,.2,.1])),s=sources[0],data=savedComparison();
 Object.assign(data.historical.photos[1],{image_id:s.imageId,sha256:s.sha256,bytes:s.bytes});session.setSource(s);await session.check();session.setRegion([10,20,110,100]);await session.run();
 const page=html(<TomatoChallengePage route="/tomato/challenge" query={new URLSearchParams('case=T013')} navigate={()=>{}} onReceipt={()=>{}} session={session} data={data}/>);
 assert.match(page,/data-operand="original"[\s\S]*?<strong>Leaf mold/);assert.match(page,/data-operand="crop"[\s\S]*?<strong>Early blight/);assert.doesNotMatch(page,/Still disagrees/);assert.match(page,/Disagrees with the full-photograph reference/);assert.match(page,/Crop reference not independently established/);
});
test('actual pointer handler excludes the container border and respects image letterboxing',()=>{
 const text=readFileSync(new URL('../src/experiment-studio/TomatoChallenge.tsx',import.meta.url),'utf8'),body=text.match(/function point\(event:PointerEvent<HTMLDivElement>,clamp=false\)\{([\s\S]*?)\}\n function pointerDown/);assert.ok(body,'execute the production pointer mapper');
 const point=new Function('source','originalPoint','event','clamp',body[1]),s={...source(),width:828,height:500};
 for(const image of [{left:101,top:21,width:658,height:398},{left:101,top:21,width:300,height:400}]){
  const outer={left:image.left-1,top:image.top-1,width:image.width+2,height:image.height+2};let outerReads=0;
  const currentTarget={getBoundingClientRect(){outerReads++;return outer;},querySelector(selector:string){assert.equal(selector,'img');return {getBoundingClientRect:()=>image};}};
  const scale=Math.min(image.width/s.width,image.height/s.height),left=image.left+(image.width-s.width*scale)/2,top=image.top+(image.height-s.height*scale)/2;
  const map=(x:number,y:number,clamp=false)=>point(s,sessionModule.originalPoint,{clientX:x,clientY:y,currentTarget},clamp);
  assert.deepEqual(map(left,top),[0,0],'visible image top-left is original pixel zero, not the bordered container offset');
  assert.deepEqual(map(left+400.25*scale,top+350.25*scale),[400,350]);assert.equal(map(left,top-1),undefined,'letterbox is not image content');
  assert.deepEqual(map(2000,2000,true),[828,500],'captured drag endpoint still clamps');assert.equal(outerReads,0);
 }
 assert.equal(point(s,sessionModule.originalPoint,{currentTarget:{querySelector:()=>null}},false),undefined,'missing image cannot fall back to the biased outer box');
});
test('pinned CSS keeps the authentic anchor, result and explicit editor accessible without hiding evidence',()=>{
 const css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8');
 const rule=(selector:string)=>css.match(new RegExp(selector.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'\\{([^}]+)\\}'))?.[1]||'';
 assert.match(rule('.experiment-workspace'),/display:grid/);assert.match(rule('.experiment-original'),/position:sticky/);
 assert.match(rule('.pinned-input-controls'),/grid-column:1;grid-row:2/);
 assert.match(rule('.experiment-original-viewport'),/height:clamp\(260px,32dvh,380px\)/);
 assert.match(rule('.experiment-result'),/display:flex;flex-direction:column/);assert.doesNotMatch(rule('.experiment-result>.experiment-response'),/order:-1/);
 assert.match(rule('.experiment-selected-input-viewport'),/height:160px/);
 assert.match(css,/@media\(max-width:1000px\)\{[\s\S]*?\.experiment-original\{position:static;grid-column:auto;grid-row:auto\}/);
 assert.match(css,/\.experiment-workspace>:is\(\.experiment-result,\.experiment-response,\.pinned-input-controls\)\{grid-column:auto;grid-row:auto\}/);
 assert.doesNotMatch(css,/display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:[;}\s])/);
 for(const text of ['object-fit:contain',':focus-visible','min-height:48px','prefers-reduced-motion','data-reduce-motion=true'])assert.ok(css.includes(text),text);
});
test('original photo and overlay share a definite inner box rather than an intrinsic grid minimum',()=>{
 const css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8');
 const properties=(selector:string)=>Object.fromEntries((css.match(new RegExp(selector.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'\\{([^}]+)\\}'))?.[1]||'').split(';').filter(Boolean).map(pair=>pair.split(':').map(value=>value.trim())));
 const image=properties('.experiment-original-viewport>img'),overlay=properties('.experiment-original-viewport>svg'),viewport=properties('.experiment-original-viewport');
 assert.equal(image.position,'absolute','photo must leave intrinsic grid sizing, not just be clipped');
 for(const property of ['position','inset','width','height'])assert.equal(image[property],overlay[property],property+' must share the exact overlay box');
 assert.equal(image.inset,'0');assert.equal(image.width,'100%');assert.equal(image.height,'100%');assert.equal(image['min-width'],'0');assert.equal(image['min-height'],'0');
 assert.equal(image['object-fit'],'contain','whole original, not a CSS crop');assert.equal(image['image-orientation'],'from-image');assert.equal(image['pointer-events'],'none');
 assert.equal(viewport.position,'relative');assert.equal(viewport.overflow,'hidden','only the bounded image viewport clips spill, not the controls or page');
});
test('narrow plot fonts exceed twelve rendered pixels without changing complete labels or the axis',async()=>{
 const css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8');
 const narrow=css.match(/@media\(max-width:480px\)\{\s*\.experiment-response svg text\{font-size:(\d+)px\}\s*\.experiment-response svg \.experiment-score-values\{font-size:(\d+)px\}\s*\.pinned-near-tie svg text\{font-size:\d+px\}\s*\}/);assert.ok(narrow,'a font-size-only narrow override is required');
 // Main measured .6807687 at 390; .546 is the conservative 320-width scale.
 // Actual glyph bounds/overlap remain Main's served-browser acceptance check.
 for(const scale of [258/520,.546,.6807687])for(const size of narrow.slice(1).map(Number))assert.ok(size*scale>=12,'rendered chart text must clear 12px including the pinned card at 320px');
 assert.match(css,/\.experiment-response svg text\{font:15px /);assert.match(css,/\.experiment-response svg \.experiment-score-values\{font-size:13px;/,'base fonts remain defined; pinned wide/narrow overrides are explicit');
 const {ExperimentScorePlot}=await import('../src/experiment-studio/TomatoChallenge'),{session,sources}=setup((body,index)=>completed(body,sources[0],index===1?[1,0,0]:[0,0,1]));
 session.setSource(sources[0]);await session.check();session.setRegion([0,0,100,100]);await session.run();const attempts=session.getSnapshot().attempts;
 const page=html(<ExperimentScorePlot baseline={attempts[0].result} selected={attempts[1].result}/>);
 assert.match(page,/viewBox="0 0 520 224"/);for(const label of ['Early blight','Late blight','Leaf mold'])assert.ok(page.includes(label));assert.match(page,/x="460" y="214" text-anchor="middle">100%/);assert.match(page,/100\.00% → 0\.00%/);
});
