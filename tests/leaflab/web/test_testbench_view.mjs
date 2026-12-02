import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/testbench-view.mjs',import.meta.url);
const v=existsSync(url)?await import(url):{};
const capabilities={models:{compact:{available:true},dino:{available:true}},qwen:{available:false,runtime_verified:false}};
const prediction={status:'success',predicted_label:'early_blight',probabilities:[.6,.3,.1],identity:{profile:'test'}};
const image={image_id:'image1',sha256:'a'.repeat(64),origin:'user_upload',width:320,height:240,position:0};
const steps=['original','encoding_control','darker','brighter','mild_blur'].map(view_id=>({image_id:'image1',model_id:'compact',view_id,status:'valid',prediction:{...prediction},view:{kind:view_id},elapsed_seconds:.1,error:null}));
const run={id:'run1',kind:'specialist',status:'completed',title:'Test <one>',images:[image],models:['compact'],steps,counts:{requested:5,attempted:5,valid:5,failed:0,cancelled:0,unattempted:0},children:[]};
const base={screen:'testbench',capabilities,models:['compact','dino'],selection:null,run:null,samples:[],rejected:[],order:'differences',busy:false};
test('landing leads with upload and one action, no label questionnaire',()=>{
 assert.equal(typeof v.testbenchView,'function');const html=v.testbenchView(base);
 assert.match(html,/Check images/);assert.match(html,/JPEG/);assert.match(html,/Try a sample/);
 assert.doesNotMatch(html,/Enter disease|What disease|name="plant"|name="plot"/);
 assert.match(html,/3 classes/);assert.match(html,/not.*validated|not.*reliably rejected/i);
});
test('selection accepts eight supported files and reports per-file rejection',()=>{
 assert.equal(typeof v.validateSelection,'function');const files=[{name:'leaf.jpg',size:123,type:'image/jpeg'},{name:'bad.heic',size:123,type:'image/heic'}];
 assert.equal(v.validateSelection(files).accepted.length,1);assert.equal(v.validateSelection(files).rejected.length,1);
 assert.throws(()=>v.validateSelection(Array.from({length:9},()=>files[0])),/8/);
 assert.equal(v.validateSelection([{name:'empty.png',size:0,type:'image/png'}]).accepted.length,0);
});
test('valid check denominator excludes failures and uses encoding control',()=>{
 assert.equal(typeof v.modelSummary,'function');const selected=structuredClone(run);selected.steps[2].prediction.predicted_label='late_blight';selected.steps[3]={...selected.steps[3],status:'failed',prediction:null,error:'invalid_image'};
 assert.deepEqual(v.modelSummary(selected,'image1','compact'),{changed:1,valid:2,requested:3,pipelineChanged:false});
 selected.steps[1].prediction=null;selected.steps[1].status='failed';assert.equal(v.modelSummary(selected,'image1','compact').valid,0);
 assert.match(v.testbenchView({...base,run:selected}),/unavailable/i);
});
test('original/control change is separate from transform changes',()=>{
 const selected=structuredClone(run);selected.steps[0].prediction.predicted_label='leaf_mold';
 assert.deepEqual(v.modelSummary(selected,'image1','compact'),{changed:0,valid:3,requested:3,pipelineChanged:true});
 assert.match(v.testbenchView({...base,run:selected}),/Encoding control/i);
});
test('saved result is not relabelled with current selection or model choice',()=>{
 const html=v.testbenchView({...base,models:['dino'],selection:{images:[{...image,image_id:'new'}]},run});
 assert.match(html,/Test &lt;one&gt;/);assert.match(html,/Compact/);assert.match(html,/image1/);assert.match(html,/Recorded/);
 assert.doesNotMatch(html,/<one>/);
});
test('Qwen availability is explicit and raw output cannot inject markup',()=>{
 const selected={...run,children:[{id:'q1',kind:'qwen',status:'completed',images:[image],steps:[{image_id:'image1',model_id:'qwen',view_id:'original',status:'completed',prediction:{status:'invalid',predicted_label:null,raw_text:'<script>bad</script>'}}]}]};
 const html=v.testbenchView({...base,run:selected});assert.match(html,/Qwen/);assert.match(html,/unavailable/i);assert.doesNotMatch(html,/<script>/);
 assert.match(html,/&lt;script&gt;/);assert.doesNotMatch(html,/Qwen confidence/i);
});
test('deterministic difference sorting keeps all input identities',()=>{
 assert.equal(typeof v.orderedImages,'function');const other={...image,image_id:'image2',position:1};const selected={...run,images:[image,other],steps:[...steps,...steps.map(s=>({...s,image_id:'image2',status:s.view_id==='mild_blur'?'failed':s.status}))]};
 assert.deepEqual(v.orderedImages(selected,'differences').map(i=>i.image_id),['image2','image1']);
 assert.deepEqual(v.orderedImages(selected,'upload').map(i=>i.image_id),['image1','image2']);
});
test('saved attempts include incomplete attempts and safe title',()=>{
 assert.equal(typeof v.savedTestsView,'function');const html=v.savedTestsView({runs:[{...run,status:'cancelled'}]});
 assert.match(html,/Saved tests/);assert.match(html,/cancelled/i);assert.match(html,/Test &lt;one&gt;/);assert.match(html,/open-run/);
});
test('navigation opens tomato recognition while preserving descriptions, leaf tests and evidence',()=>{
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 assert.match(html,/data-page="describe"/);assert.match(html,/data-page="description-saved"/);assert.match(html,/data-page="testbench"/);assert.match(html,/data-page="testbench-saved"/);assert.match(html,/data-page="research"/);assert.match(html,/More tools/);assert.match(app,/page:'recognize'/);assert.match(app,/await demo.enter\(\)/);
});
test('valid Qwen shows exact classifier label separately with no invented scores',()=>{
 const child={id:'child',status:'completed',images:[image],steps:[{image_id:image.image_id,model_id:'qwen',view_id:'original',status:'valid',prediction:{label:'late_blight',parse_status:'valid',raw_text:'late_blight',profile_id:'qwen_leaf_mps_fp16_eager_v1'}}]};
 const html=v.testbenchView({...base,run:{...run,children:[child]}});assert.match(html,/Qwen · completed/i);assert.match(html,/class="bench-label">Late blight/);assert.doesNotMatch(html,/Qwen confidence/);
});
test('binary preview uses owned object URL and allows display-only title edit',()=>{
 const html=v.testbenchView({...base,run,preview:{url:'blob:http://localhost/example',view_id:'mild_blur'}});assert.match(html,/src="blob:http:\/\/localhost\/example"/);assert.match(html,/bench-title-form/);
});
test('retained image previews use independent bench references after legacy case purge',()=>{const html=v.testbenchView({...base,run,selection:{images:[image]}});assert.match(html,/\/api\/testbench\/images\/image1\/preview/);assert.doesNotMatch(html,/src="\/api\/images\//);});
test('running Qwen has pending copy instead of prediction unavailable',()=>{
 const child={id:'q1',status:'running',images:[image],steps:[{image_id:image.image_id,model_id:'qwen',view_id:'original',status:'running',prediction:null,error:null}]};
 const html=v.testbenchView({...base,run:{...run,children:[child]}});
 const card=html.split('<article class="bench-child">')[1].split('</article>')[0];
 assert.match(card,/Processing image/);assert.doesNotMatch(card,/prediction unavailable/);
});
test('single-image action saves unavailable receipt and has associated explanation',()=>{
 const html=v.testbenchView({...base,selection:{images:[image]},capabilities:{...capabilities,selective:{can_check:false,reason:'Policy absent'}}});
 assert.match(html,/Check supported leaf/);assert.match(html,/type="button"[^>]*data-bench="selective"/);
 assert.match(html,/aria-describedby="selective-readiness"/);assert.match(html,/Policy absent/);
});
for(const status of ['withheld_scope','withheld_uncertainty','invalid_image','unavailable','failed','cancelled','interrupted']){
 test(`selective ${status} never shows a disease or invented confidence`,()=>{
  const html=v.selectiveView({id:'s1',status:'completed',image,result:{status,predicted_label:'early_blight',probabilities:[.7,.2,.1]}});
  assert.match(html,/Supported-leaf check/);assert.match(html,/role="status" aria-live="polite"/);
  assert.doesNotMatch(html,/Early blight|early_blight|70%|confidence/i);assert.match(html,/details/);
 });
}
test('predicted selective label is exact and saved checks share existing saved screen',()=>{
 const job={id:'s1',status:'completed',image,result:{status:'predicted',predicted_label:'late_blight'}};
 assert.match(v.testbenchView({...base,selective:job}),/Late blight/);
 const html=v.savedTestsView({runs:[run],selectiveJobs:[job]});assert.match(html,/open-selective/);assert.match(html,/open-run/);
});
for(const [status,expected] of [
 ['withheld_scope','Task scope not confirmed; no disease answer issued'],
 ['withheld_uncertainty','Insufficient classifier support; no disease answer issued']
]){
 test(`CV epistemic wording for ${status} is exact and issues no label`,()=>{
  const html=v.selectiveView({id:'s1',status:'completed',image,result:{status}});
  assert.equal(html.match(/role="status" aria-live="polite">([^<]*)<\/p>/)[1],expected);
  assert.doesNotMatch(html,/class="bench-label"|outside the supported|specialist certainty/);
 });
}
