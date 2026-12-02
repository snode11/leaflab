import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const moduleURL=new URL('../../../src/leaflab/web/workbench-view.mjs',import.meta.url);
const v=existsSync(moduleURL)?await import(moduleURL):{};
const row={id:'compact_selected',name:'Compact selected',model_id:'compact',aggregation:'single_checkpoint',accuracy:.5,macro_f1:.3,execution:'local_cpu',checkpoint_bytes:5073159,cpu_p95_ms:null,evidence_refs:['reports/source.json'],limitations:[]};
const snapshot={status:'available',datasets:[{id:'plantcity',name:'PlantCity',n_images:842,scope:'Exposed comparison panel',rows:[row,{...row,id:'qwen',name:'Qwen 8B',execution:'recorded_only',accuracy:.4,checkpoint_bytes:null}]}],models:[row],limitations:['No pooled headline.']};
test('decision view reports real fractional measurements, scope and aggregation',()=>{
 const html=v.decisionView?.(snapshot,{dataset:'plantcity',execution:'all'})??'';
 assert.match(html,/50\.00%/);assert.match(html,/842/);assert.match(html,/Exposed comparison/);
 assert.match(html,/single checkpoint/i);assert.match(html,/Recorded only/i);assert.doesNotMatch(html,/winner|best model/i);
});
test('absent evidence is unavailable, never an invented zero',()=>{
 assert.equal(v.percent?.(null),'Not recorded');assert.equal(v.percent?.(0),'0.00%');
 const html=v.decisionView?.({status:'unavailable',datasets:[],models:[],limitations:['Missing receipt']},{})??'';
 assert.match(html,/unavailable/i);assert.match(html,/Missing receipt/);assert.doesNotMatch(html,/0\.00%/);
});
test('local filter does not pretend recorded VLMs can run on laptop',()=>{
 assert.deepEqual(v.visibleRows?.(snapshot.datasets[0],{execution:'local_cpu'}).map(r=>r.id),['compact_selected']);
});
test('decision output escapes all names and reference text',()=>{
 const html=v.decisionView?.({...snapshot,datasets:[{...snapshot.datasets[0],rows:[{...row,name:'<script>bad</script>',evidence_refs:['<img onerror=x>']}]}]},{})??'';
 assert.match(html,/&lt;script&gt;/);assert.doesNotMatch(html,/<script>|<img onerror/);
});
test('transform parsing rejects missing, nonfinite, boolean and invalid ranges',()=>{
 assert.deepEqual(v.transformFromFields?.({kind:'blur',radius:'1'}),{kind:'blur',radius:1});
 assert.deepEqual(v.transformFromFields?.({kind:'brightness',factor:'1.2'}),{kind:'brightness',factor:1.2});
 assert.deepEqual(v.transformFromFields?.({kind:'crop',left:'20',top:'20',right:'80',bottom:'80'}),{kind:'crop',box:[.2,.2,.8,.8]});
 for(const fields of [{kind:'blur',radius:''},{kind:'blur',radius:true},{kind:'blur',radius:'Infinity'},{kind:'brightness',factor:'2'},{kind:'crop',left:90,top:0,right:20,bottom:100}])assert.throws(()=>v.transformFromFields(fields));
});
test('lab keeps preview and inference distinct and does not require questions',()=>{
 const html=v.labView?.({collection:{items:[],total:0},item:{id:'a',title:'A',dataset_label:'early_blight',source:'plantseg'},transform:{kind:'blur',radius:1},model:'compact',runs:[]})??'';
 assert.match(html,/Run selected test/);assert.match(html,/Preview/);assert.match(html,/not accuracy/);assert.match(html,/No test recorded/);
 assert.doesNotMatch(html,/Record answer|Save review|data:image.*undefined/);
});
test('failed and unfinished runs never render as unchanged predictions',()=>{
 assert.match(v.runResult?.({id:'x',status:'failed',error:'runtime_failure'})??'',/failed/i);
 assert.doesNotMatch(v.runResult?.({id:'x',status:'failed'})??'',/Unchanged/);
 assert.match(v.runResult?.({id:'x',status:'running'})??'',/running/i);
});
test('successful pair exposes exact transform provenance and two uncalibrated vectors',()=>{
 const prediction={status:'success',predicted_label:'early_blight',labels:['early_blight','late_blight','leaf_mold'],probabilities:[.6,.3,.1]};
 const html=v.runResult?.({id:'x',status:'completed',model_id:'compact',transform:{kind:'blur',radius:1},result:{changed:false,original:{prediction},transformed:{prediction}}})??'';
 assert.match(html,/Unchanged/);assert.match(html,/Original/);assert.match(html,/Transformed/);assert.match(html,/uncalibrated/i);
 assert.match(html,/runs\/x\/export\?format=html/);assert.match(html,/radius/);
});
test('saved report view exposes both benchmark exports and durable pair attempts',()=>{
 const html=v.reportsView?.(snapshot,{dataset:'plantcity',history:[{id:'r',status:'failed',model_id:'dino',transform:{kind:'blur',radius:1}}]})??'';
 assert.match(html,/decision\/export\?dataset=plantcity/);assert.match(html,/runs\/r\/export/);assert.match(html,/failed/i);
});
test('upload-first checking becomes home while earlier workspaces and no-CDN policy survive',()=>{
 const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 assert.match(app,/page:'recognize'/);assert.match(app,/inspector\.enter\(page\)/);assert.match(html,/data-page="research"/);
 for(const page of ['find','understand','saved','decision','lab','reports','collection','cases','storage','practice'])assert.match(html,new RegExp('data-page="'+page+'"'));
 assert.doesNotMatch(html,/(?:src|href)=["']https?:/);
});
test('saved reports show true total and offer pages beyond the first fifty',()=>{
 const html=v.reportsView(snapshot,{history:[{id:'r',status:'failed',model_id:'dino',transform:{kind:'blur',radius:1}}],historyOffset:50,historyTotal:102});
 assert.match(html,/51–51 of 102/);assert.match(html,/history-previous/);assert.match(html,/history-next/);
});
