import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {validateStudies} from '../src/evidence/data';
import {LiveSession,type DemoResult} from '../src/live';
const blob=readFileSync(new URL('../../../docs/finishing/2026-10-20/evidence-register.json',import.meta.url));
const evidence=()=>validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:{path:'docs/finishing/2026-10-20/evidence-register.json',bytes:blob.length,sha256:createHash('sha256').update(blob).digest('hex')},register:JSON.parse(blob.toString())});
const props=(route:string,q='')=>({route,query:new URLSearchParams(q),navigate:()=>{},onReceipt:()=>{},presentation:true,envelope:evidence()});
test('Teaching scene focuses benefit/control while retaining all four full-name contrasts and source precision',async()=>{
 const {TeachingScene}=await import('../src/demo-experience/ResearchScenes');
 const p=props('/flowers/phases/fixed'),before=JSON.stringify(p.envelope);
 const html=renderToStaticMarkup(createElement(TeachingScene,p));
 for(const s of ['Did matched views improve the student?','Corresponding-view','Relative','98.75%','6,149','1,182','417','765','vision-only','All four comparisons','shared axis -1 to 6'])assert.ok(html.includes(s),s);
 assert.equal((html.match(/data-teaching-contrast=/g)||[]).length,4);
 assert.equal(JSON.stringify(p.envelope),before);
});
test('Control reveal keeps all contrasts while showing crossed zero and paired harm without equivalence',async()=>{
 const {TeachingScene}=await import('../src/demo-experience/ResearchScenes');
 const html=renderToStaticMarkup(createElement(TeachingScene,props('/flowers/phases/fixed','contrast=c-d&mode=control')));
 for(const s of ['Pairing remains unresolved','125','116','+9','-0.06920594050758146','0.41941405430819345','not equivalence','V stays matched'])assert.ok(html.includes(s),s);
 assert.equal((html.match(/data-teaching-contrast=/g)||[]).length,4);
});
test('Adaptive scene has four compact unmet rows and a separately scoped inspectable decision',async()=>{
 const {AdaptiveScene}=await import('../src/demo-experience/ResearchScenes');
 const html=renderToStaticMarkup(createElement(AdaptiveScene,props('/flowers/phases/adaptive','gate=selection')));
 for(const s of ['Did adaptive teaching earn its extra machinery?','Overall benefit criteria not met','1,020','Completed study','One favorable comparison was insufficient','Bridge supplement','2.041924'])assert.ok(html.includes(s),s);
 assert.equal((html.match(/data-adaptive-gate=/g)||[]).length,4);
 assert.equal((html.match(/class="et-gate-status"/g)||[]).length,4);
});
test('Adaptive cost retains all nine complete-update brackets and full export',async()=>{
 const {AdaptiveScene}=await import('../src/demo-experience/ResearchScenes');
 const html=renderToStaticMarkup(createElement(AdaptiveScene,props('/flowers/phases/adaptive','gate=cost&cost_view=brackets')));
 assert.equal((html.match(/data-bracket=/g)||[]).length,9);
 assert.match(html,/98\.333/);assert.match(html,/format=json&amp;study=flowers_adaptive/);
});
const retained=()=>{const raw=JSON.parse(readFileSync(new URL('../../../outputs/contact_redesign/20261022/study-first/session-preservation/flowers-b3d6fa0a49bf4f8ebfcd76213157be6a.json',import.meta.url)).toString());return (raw.result??raw) as DemoResult;};
test('Flowers presentation uses actual ten captures and never substitutes a capture for a missing original',async()=>{
 const {FlowersInspector}=await import('../src/demo-experience/FlowersInspector'),r=retained();
 const session=new LiveSession(async()=>({id:r.request_id,task_id:'flowers',status:'completed',result:r}));await session.recover(r.request_id);
 const html=renderToStaticMarkup(createElement(FlowersInspector,{...props('/flowers/live/jobs/'+r.request_id+'/inputs'),session,jobId:r.request_id,result:r}));
 assert.equal((html.match(/data-captured-index=/g)||[]).length,10);
 for(const s of ['Original image unavailable','Saved run','All 102 scores','Return to teaching','Captured input','not saliency','B17'])assert.ok(html.includes(s),s);
 assert.ok(!html.includes('class="et-original-bitmap"'));
 assert.equal((html.match(/tabindex="0" data-captured-index=/g)||[]).length,1);
});
test('Inspection display state survives revisits without requests or raw result mutation',async()=>{
 const r=retained();let calls=0;const session=new LiveSession(async()=>{calls++;return {id:r.request_id,task_id:'flowers',status:'completed',result:r};});await session.recover(r.request_id);
 const before=JSON.stringify(session.getSnapshot().attempts[0].result);
 session.setDisplay(r.request_id,{fit:false,zoom:1.75,bounds:false,branches:true,scores:true});session.setInspection(r.request_id,{viewIndex:7,classIndex:12});
 session.focusAttempt(undefined);session.focusAttempt(r.request_id);
 assert.deepEqual(session.getSnapshot().attempts[0].display,{fit:false,zoom:1.75,bounds:false,branches:true,scores:true});assert.equal(calls,1);
 assert.equal(session.getSnapshot().attempts[0].viewIndex,7);assert.equal(JSON.stringify(session.getSnapshot().attempts[0].result),before);
 assert.throws(()=>session.setDisplay(r.request_id,{zoom:NaN}));assert.throws(()=>session.setDisplay(r.request_id,{zoom:6}));
});
test('Presentation Flowers bench never substitutes a capture for an absent original',async()=>{
 const {Bench}=await import('../src/LivePages'),r=retained();
 const session=new LiveSession(async()=>({id:r.request_id,task_id:'flowers',status:'completed',result:r}));await session.recover(r.request_id);
 const html=renderToStaticMarkup(createElement(Bench,{...props('/flowers/live/jobs/'+r.request_id),session,jobId:r.request_id,teachingReturnPath:'/flowers/phases/fixed?contrast=c-d&mode=control'}));
 assert.match(html,/Original not held/);assert.ok(!html.includes('class="captured-source"'));assert.match(html,/Saved run/);assert.match(html,/Return to teaching/);
});
test('Presentation supplement offers a return to its adaptive caller',async()=>{
 const {BridgePage}=await import('../src/evidence/pages');
 const html=renderToStaticMarkup(createElement(BridgePage,{...props('/flowers/supplement'),adaptiveReturnPath:'/flowers/phases/adaptive?gate=selection'}));
 assert.match(html,/Return to adaptive decision/);
});
test('A recovered inference receipt says saved run without changing native provenance or export',async()=>{
 const {resultReceipt}=await import('../src/components'),{ReceiptPage}=await import('../src/ReceiptPage'),r=retained(),before=JSON.stringify(r);
 const receipt=resultReceipt(r,true);assert.equal(receipt.origin,'saved');assert.match(receipt.population,/Saved run/);assert.equal(receipt.data,r);assert.equal(JSON.stringify(r),before);
 const html=renderToStaticMarkup(createElement(ReceiptPage,{...props('/record/'+encodeURIComponent(receipt.id)),receipt}));
 for(const text of ['Saved run','flowers_fixed:view_matched:17','Oriented size','Pooled details','Download original result JSON'])assert.ok(html.includes(text),text);
 assert.ok(!html.includes('Saved study evidence'));
});
test('Research callers survive Evidence detours and restore without becoming last-visited pages',async()=>{
 const {researchCallers}=await import('../src/demo-experience/state');
 const first='/flowers/phases/fixed?contrast=b-a&population=exact',other='/flowers/phases/fixed?contrast=c-d&mode=control';
 let c={flowersTeaching:'/flowers/phases/fixed',adaptiveTeaching:'/flowers/phases/fixed',bridgeAdaptive:'/flowers/phases/adaptive',depthActive:false};
 c=researchCallers(c,first,'/flowers/live');assert.equal(c.flowersTeaching,first);
 c=researchCallers(c,'/flowers/live',other,{depth:true});
 c=researchCallers(c,other,'/flowers/live',{restore:true});assert.equal(c.flowersTeaching,first);
 c=researchCallers(c,other,'/flowers/phases/adaptive');assert.equal(c.adaptiveTeaching,other);assert.equal(c.flowersTeaching,first);
 const adaptive='/flowers/phases/adaptive?gate=selection';c=researchCallers(c,adaptive,'/flowers/supplement');
 c=researchCallers(c,'/flowers/supplement','/flowers/phases/adaptive?gate=cost',{depth:true});
 c=researchCallers(c,'/flowers/phases/adaptive?gate=cost','/flowers/supplement',{restore:true});assert.equal(c.bridgeAdaptive,adaptive);
 c=researchCallers(c,'/flowers/supplement',other,{depth:true});
 c=researchCallers(c,other,'/flowers/phases/adaptive');assert.equal(c.adaptiveTeaching,other);
 c=researchCallers(c,'/flowers/phases/adaptive','/flowers/supplement',{restore:true});assert.equal(c.bridgeAdaptive,adaptive);assert.equal(c.depthActive,false);
 c=researchCallers(c,'/flowers/supplement',first,{depth:true});c=researchCallers(c,first,'/flowers/phases/adaptive');
 assert.equal(c.adaptiveTeaching,other);c=researchCallers(c,'/flowers/phases/adaptive','/flowers/live',{leaveDepth:true});assert.equal(c.depthActive,false);
});
