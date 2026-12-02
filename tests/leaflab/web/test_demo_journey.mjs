import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {testbenchView} from '../../../src/leaflab/web/testbench-view.mjs';
const path=new URL('../../../src/leaflab/web/demo-journey.mjs',import.meta.url);
const m=existsSync(path)?await import(path):{};
const sample=(id,correct=true)=>({sample_id:id,image_sha256:'a'.repeat(64),source:'source <one>',role:'calibration',label:1,predicted_label:0,correct,probabilities:[.8,.1,.1],confidence_review_score:.2,primary:{error_score:.6,decision:'review',attention:Array(12).fill(1/12)},conditions:{qwen:{error_score:.6,decision:'review'},labels_only:{error_score:.6,decision:'review'},qwen_shuffled:{error_score:.6,decision:'review'}},references:[{image_sha256:'b'.repeat(64),label:1}]});
const report={kind:'generated',scope:'development_only',primary_condition:'qwen',items:[sample('a',false),sample('b')]};
function setup(api){const events={};const main={innerHTML:'',addEventListener(k,f){events[k]=f;},querySelector(){return null;},focus(){}};const g=m.createDemoJourney({api,main,isActive:()=>true,notice(){},navigate(){}});return {g,main,events};}
test('journey exists and starts with a visual choose-leaf step',()=>{
 assert.equal(typeof m.demoJourneyView,'function');
 const html=m.demoJourneyView({report,step:1,filter:'all',source:'',offset:0});
 assert.match(html,/Choose a leaf/);assert.match(html,/data-demo="choose"/);assert.match(html,/Generated example/);
 assert.doesNotMatch(html,/Review queue|Not trained\/validated yet|https:\/\//);assert.match(html,/source &lt;one&gt;/);
});
test('entry auto-loads only saved report; returning reuses it and never submits inference',async()=>{
 assert.equal(typeof m.createDemoJourney,'function');const calls=[];
 const {g}=setup(async(...args)=>{calls.push(args);return{status:'available',report};});
 await g.enter();g.leave();await g.enter();assert.equal(calls.length,1);
 assert.equal(calls[0][0],'/api/guidance/report');assert.equal(calls[0][1],undefined);assert.equal(g.state.report,report);
});
test('selected leaf survives next/back and no model calls occur',async()=>{
 assert.equal(typeof m.createDemoJourney,'function');const {g,main}=setup(async()=>({status:'available',report}));
 await g.enter();g.choose('b');assert.equal(g.state.step,2);g.go(3);g.go(4);g.go(2);
 assert.equal(g.state.selectedId,'b');assert.match(main.innerHTML,/Model answer/);
 g.go(5);assert.match(main.innerHTML,/All saved Calibration cases/);assert.match(main.innerHTML,/Export all 2 cases/);
 assert.equal(g.state.report.items.length,2);g.choose('not-present');assert.equal(g.state.selectedId,'b');
});
test('all content is step-specific; attention and scores use disclosures',()=>{
 assert.equal(typeof m.demoJourneyView,'function');const state={report,selectedId:'a',step:3};
 const review=m.demoJourneyView(state);assert.match(review,/Send for review/);assert.doesNotMatch(review,/Actual reference leaves|Requested answer coverage/);
 const evidence=m.demoJourneyView({...state,step:4});assert.match(evidence,/Actual reference leaves/);assert.match(evidence,/<details[\s\S]*Regional attention/);
 const comparison=m.demoJourneyView({...state,step:5});assert.match(comparison,/not an independent test/);assert.match(comparison,/no advantage|No advantage/i);
});
test('empty filters and paged choices never discard or silently select results',()=>{
 assert.equal(typeof m.demoJourneyView,'function');const state={report,step:1,filter:'missed',source:'',offset:0};
 const html=m.demoJourneyView(state);assert.match(html,/No matching leaves/);assert.match(html,/Clear filters/);
 const many={...report,items:Array.from({length:14},(_,i)=>sample(String(i)))};
 const page=m.demoJourneyView({report:many,step:1,offset:12});assert.equal((page.match(/data-demo="choose"/g)||[]).length,2);
 assert.match(page,/13–14 of 14/);assert.equal(many.items.length,14);
});
test('loading, unavailable and errors are separate and late responses cannot overwrite state',async()=>{
 assert.equal(typeof m.createDemoJourney,'function');let resolve;
 const {g,main}=setup(()=>new Promise(r=>resolve=r));const pending=g.enter();assert.match(main.innerHTML,/Loading saved demo/);
 g.leave();resolve({status:'available',report});await pending;assert.equal(g.state.report,null);
 const empty=setup(async()=>({status:'not_trained_or_admitted'}));await empty.g.enter();assert.match(empty.main.innerHTML,/No saved student run/);
 const failed=setup(async()=>{throw Error('offline');});await failed.g.enter();assert.match(failed.main.innerHTML,/offline/);assert.match(failed.main.innerHTML,/Try again/);
});
test('main shell opens automatic recognition and retains the saved demo and old tools',()=>{
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 assert.match(html,/<title>LeafLab/);assert.match(app,/page:'recognize'/);assert.match(html,/More tools/);
 for(const page of ['demo','testbench','research','history','describe','guidance','cases','settings'])assert.match(html,new RegExp('data-page="'+page+'"'));
 assert.match(app,/await demo.enter\(\)/);
 assert.ok(html.indexOf('demo-journey.css')>html.indexOf('guidance.css'),'journey stylesheet overrides legacy layout');
});
test('new-photo checks are distinct from saved guided results and advanced checks are collapsed',()=>{
 const html=testbenchView({});
 assert.match(html,/<h1>Check a leaf<\/h1>/);
 assert.match(html,/Guided student decisions.*saved Demo/);
 assert.match(html,/<details class="panel bench-selective-action"><summary>Advanced/);
});
test('different actual coverage cannot be described as a matched-control workload',()=>{
 const items=[sample('a',false),sample('b'),sample('c'),sample('d')];
 items.forEach((r,i)=>{r.conditions.qwen.error_score=[.1,.2,.3,.4][i];r.conditions.labels_only.error_score=.5;r.conditions.qwen_shuffled.error_score=.5;});
 const html=m.demoJourneyView({report:{...report,items},selectedId:'a',step:5,coverage:50});
 assert.doesNotMatch(html,/No advantage over matched controls at this workload/);
});
test('runtime retain decision is displayed truthfully; unknown values are never treated as acceptance',()=>{
 const retained={...sample('retained',false),primary:{error_score:.2,decision:'retain'}};
 const unknown={...sample('unknown',false),primary:{error_score:.2,decision:'unknown'}};
 const r={...report,items:[retained,unknown]};
 const html=m.demoJourneyView({report:r,selectedId:'retained',step:3});
 assert.match(html,/Keep model answer/);assert.doesNotMatch(html,/Decision unavailable/);
 const missing=m.demoJourneyView({report:r,selectedId:'unknown',step:3});
 assert.match(missing,/Decision unavailable/);assert.doesNotMatch(missing,/does not flag this answer/);
 const filter=m.demoJourneyView({report:r,filter:'missed',step:1});
 assert.match(filter,/data-id="retained"/);assert.doesNotMatch(filter,/data-id="unknown"/);
});
test('step changes focus accessibly without scrolling past the journey navigation',async()=>{
 const calls=[];const h2={setAttribute(){},focus:options=>calls.push(options)};
 const main={innerHTML:'',addEventListener(){},querySelector:()=>h2,scrollIntoView:()=>calls.push('top')};
 const g=m.createDemoJourney({api:async()=>({status:'available',report}),main});
 await g.enter();g.choose('a');assert.deepEqual(calls,[{preventScroll:true},'top']);
});
