import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const viewURL=new URL('../../../src/leaflab/web/inspector-view.mjs',import.meta.url);
const controllerURL=new URL('../../../src/leaflab/web/inspector.mjs',import.meta.url);
const v=existsSync(viewURL)?await import(viewURL):{};
const c=existsSync(controllerURL)?await import(controllerURL):{};
const outcomes={improved:1,regressed:1,still_correct:0,still_incorrect:0,unresolved:1};
const pred=(label,status='valid')=>({predicted_label:label,status,raw_text:'<script>alert(1)</script>',reason:status==='valid'?null:'invalid_label'});
const rows=[
 {image_id:'p1',image_sha256:'a'.repeat(64),source_id:'plantcity',group_id:'g1',split:'external',label_id:'early_blight',before:pred('late_blight'),after:pred('early_blight'),outcome:'improved'},
 {image_id:'p2',image_sha256:'b'.repeat(64),source_id:'plantcity',group_id:'g2',split:'external',label_id:'late_blight',before:pred('late_blight'),after:pred('early_blight'),outcome:'regressed'},
 {image_id:'p3',image_sha256:'c'.repeat(64),source_id:'plantcity',group_id:'g3',split:'external',label_id:'leaf_mold',before:pred(null,'invalid'),after:pred('leaf_mold'),outcome:'unresolved'},
];
const snapshot={schema_version:1,status:'complete',pair_id:'qwen4b_leaf_pretrained_to_lora_v1',labels:['early_blight','late_blight','leaf_mold'],pair:{before:{title:'Qwen 4B pretrained',condition:'qwen_pretrained'},after:{title:'Qwen 4B LoRA',condition:'qwen_lora'}},provenance:{},sources:[{source_id:'plantcity',name:'PlantCity',count:3,before:{accuracy:1/3,macro_f1:.2,correct:1,invalid:1},after:{accuracy:2/3,macro_f1:.4,correct:2,invalid:0},outcomes},{source_id:'plantseg',name:'PlantSeg',count:0,before:null,after:null,outcomes:{...outcomes,improved:0,regressed:0,unresolved:0}},{source_id:'imtiaz',name:'Imtiaz',count:0,before:null,after:null,outcomes:{...outcomes,improved:0,regressed:0,unresolved:0}}],rows};
const report={id:'report1',command_id:'cmd1',title:'Saved <report>',created_at:'2026-10-03T00:00:00Z',view:{source_id:'plantcity',outcome:'regressed',label_id:'',query:'',selected_ids:['p2']},snapshot};
function setup(api){const handlers={};const main={innerHTML:'',classList:{add(){},remove(){}},querySelector(){return null;},addEventListener(k,f){handlers[k]=f;}};let next=0;return {main,handlers,w:c.createInspector?.({api,main,notice(){},newId:()=>`cmd${++next}`})};}
test('view leads with one comparison and separate sources',()=>{
 assert.equal(typeof v.inspectorView,'function');const html=v.inspectorView({snapshot,sourceId:'plantcity'});
 for(const text of ['Model Change Inspector','PlantCity','PlantSeg','Imtiaz','Improved','Regressed','Still correct','Still incorrect','Unresolved output'])assert.ok(html.includes(text),text);
 assert.doesNotMatch(html,/overall accuracy|universal winner|answer a question/i);
 assert.match(html,/33\.33%/);assert.match(html,/66\.67%/);assert.match(html,/dataset annotation/i);
});
test('filtered view preserves full-source denominator and escapes raw output',()=>{
 assert.equal(typeof v.inspectorView,'function');const html=v.inspectorView({snapshot,sourceId:'plantcity',outcome:'regressed',activeId:'p2'});
 assert.match(html,/1 matching/);assert.match(html,/3 images/);assert.match(html,/33\.33%/);assert.doesNotMatch(html,/<script>/);assert.match(html,/&lt;script&gt;/);
});
test('zero outcome and unavailable comparison are explicit',()=>{
 assert.equal(typeof v.inspectorView,'function');assert.match(v.inspectorView({snapshot,sourceId:'plantcity',outcome:'still_correct'}),/No matching cases/);
 const html=v.inspectorView({snapshot:null,error:'Evidence unavailable'});assert.match(html,/Evidence unavailable/);assert.doesNotMatch(html,/\d+\.\d+%/);
});
test('unresolved original producer reason is shown without relabeling it regression',()=>{
 assert.equal(typeof v.inspectorView,'function');const html=v.inspectorView({snapshot,sourceId:'plantcity',outcome:'unresolved',activeId:'p3'});assert.match(html,/invalid_label/);assert.match(html,/producer-invalid/i);
});
test('pagination is deterministic and labels are optional filters',()=>{
 assert.equal(typeof v.filteredRows,'function');assert.deepEqual(v.filteredRows({snapshot,sourceId:'plantcity',outcome:'',labelId:'late_blight',query:''}).map(r=>r.image_id),['p2']);
 assert.deepEqual(v.filteredRows({snapshot,sourceId:'plantcity',query:'p3'}).map(r=>r.image_id),['p3']);
});
test('enter loads historical evidence with no model job',async()=>{
 const calls=[];const {w,main}=setup(async path=>{calls.push(path);return path.endsWith('comparison')?snapshot:{reports:[]};});assert.ok(w);await w.enter('inspector');assert.match(main.innerHTML,/PlantCity/);assert.deepEqual(calls,['/api/inspector/comparison']);
});
test('save captures exact view and reopens stored report without source access',async()=>{
 const calls=[];const {w}=setup(async(path,options)=>{calls.push([path,options]);if(options?.method==='POST')return report;if(path.endsWith('report1'))return report;return snapshot;});assert.ok(w);await w.enter('inspector');w.setFilter('outcome','regressed');w.toggleSelected('p2');await w.save();const body=calls.find(x=>x[1]?.method==='POST')[1].body;assert.equal(body.view.outcome,'regressed');assert.deepEqual(body.view.selected_ids,['p2']);await w.openSaved('report1');assert.equal(w.state.snapshot,snapshot);assert.equal(w.state.activeId,'p2');
});
test('ambiguous save checks same command before any retry',async()=>{
 let posts=0;const calls=[];const {w}=setup(async(path,options)=>{calls.push(path);if(options?.method==='POST'){posts++;throw Error('Connection lost');}if(path.includes('by-command'))return report;return snapshot;});assert.ok(w);await w.enter('inspector');await w.save();assert.equal(posts,1);assert.ok(calls.includes('/api/inspector/reports/by-command/cmd1'));assert.equal(w.state.savedReport.id,'report1');
});
test('unresolved save prevents duplicate command creation',async()=>{
 let posts=0;const {w}=setup(async(path,options)=>{if(options?.method==='POST'){posts++;throw Error('Connection lost');}if(path.includes('by-command'))throw Error('Offline');return snapshot;});assert.ok(w);await w.enter('inspector');await assert.rejects(w.save());await assert.rejects(w.save());assert.equal(posts,1);assert.equal(w.state.pending.command_id,'cmd1');
});
test('stale comparison response cannot overwrite an opened saved report',async()=>{
 let resolve;const {w}=setup(path=>path.endsWith('comparison')?new Promise(r=>resolve=r):Promise.resolve(report));assert.ok(w);const load=w.enter('inspector');await w.openSaved('report1');resolve({...snapshot,pair_id:'stale'});await load;assert.equal(w.state.snapshot.pair_id,snapshot.pair_id);
});
test('selection is bounded to 24 admitted identities',async()=>{
 const many={...snapshot,rows:Array.from({length:25},(_,i)=>({...rows[0],image_id:`p${i}`}))};const {w}=setup(async()=>many);assert.ok(w);await w.enter('inspector');for(let i=0;i<24;i++)w.toggleSelected(`p${i}`);assert.throws(()=>w.toggleSelected('p24'),/24/);assert.throws(()=>w.toggleSelected('unknown'),/case/i);assert.equal(w.state.selectedIds.length,24);
});
test('saved view escapes titles and exposes immutable exports',()=>{
 assert.equal(typeof v.savedReportsView,'function');const html=v.savedReportsView({reports:[report]});assert.match(html,/Saved &lt;report&gt;/);assert.match(html,/report1/);
});
test('screen navigation and pagination have independent state',async()=>{
 const {w}=setup(async path=>path.endsWith('comparison')?snapshot:report);await w.enter('inspector');assert.equal(w.state.page,0);await w.openSaved('report1');assert.equal(w.state.page,0);assert.equal(w.state.screen,'inspector');
});
test('opening saved report synchronizes the outer navigation only after success',async()=>{
 let opened=0;const {main}=setup(async()=>report);const w=c.createInspector({api:async()=>report,main,notice(){},onOpen:()=>opened++});await w.openSaved('report1');assert.equal(opened,1);
});
test('late ambiguous-save reconciliation cannot replace a newly opened report',async()=>{
 let reject;const other={...report,id:'report2',title:'Other report'};const {w}=setup(async(path,options)=>{if(options?.method==='POST')return new Promise((_,r)=>reject=r);if(path.includes('by-command'))return report;if(path.endsWith('report2'))return other;return snapshot;});await w.enter('inspector');const pending=w.save();w.leave();reject(Error('Disconnected'));await pending;assert.equal(w.state.savedReport,null);assert.equal(w.state.pending,null);
});
test('rerender preserves keyboard focus on the matching inspector control',()=>{
 let focused=0;const old={dataset:{inspector:'source',id:'plantcity'}};const next={dataset:{inspector:'source',id:'plantcity'},focus(){focused++;}};const {main}=setup(async()=>snapshot);main.querySelector=()=>old;main.querySelectorAll=()=>[next];const w=c.createInspector({api:async()=>snapshot,main,notice(){}});w.state.snapshot=snapshot;w.render();assert.equal(focused,1);
});
test('canonical server key ordering does not create duplicate unchanged reports',async()=>{
 let posts=0;const {w}=setup(async(path,options)=>{if(options?.method==='POST'){posts++;const b=options.body;return {...report,title:b.title,view:Object.fromEntries(Object.entries(b.view).sort())};}return snapshot;});await w.enter('inspector');await w.save();await w.save();assert.equal(posts,1);
});
test('confirmed absent save retries only the original command after another lookup',async()=>{
 const bodies=[],calls=[];let disconnected=true;const {w}=setup(async(path,options)=>{calls.push(path);if(options?.method==='POST'){bodies.push(options.body);if(disconnected)throw Error('Lost');return report;}if(path.includes('by-command'))throw Object.assign(Error('Not found'),{status:404});return snapshot;});await w.enter('inspector');await assert.rejects(w.save());disconnected=false;await w.retryPending();assert.equal(bodies.length,2);assert.deepEqual(bodies[0],bodies[1]);assert.equal(calls.at(-2),'/api/inspector/reports/by-command/cmd1');
});
test('navigation retains inspector evidence alongside upload-first checking',()=>{
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');assert.match(html,/data-page="research"/);assert.match(html,/More tools/);assert.match(app,/page:'recognize'/);assert.match(app,/inspector\.enter\(page\)/);
 for(const page of ['find','curation','understand','saved','decision','lab','reports','collection','cases','review','practice','jobs','storage','about'])assert.ok(html.includes(`data-page="${page}"`),page);
});
