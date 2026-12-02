import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/demo-cases.mjs',import.meta.url);
const m=existsSync(url)?await import(url):{};
const hash='d'.repeat(64);
// Complete generated transport fixtures, never actual saved predictions.
function sample(category='correction'){
 const correct={correction:[false,true],regression:[true,false],both_correct:[true,true],both_wrong:[false,false]}[category];
 return {id:'generated-'+category,category,source_id:'generated-source',origin:'saved_study_prediction',split:'validation',exposure:'exposed_validation',
  reference:{class_id:4,display_name:null},image:{sha256:hash,bytes:1024,url:'/api/demo/cases/generated-'+category+'/image'},
  baseline:{class_id:correct[0]?4:5,correct:correct[0],model:{id:'flowers_fixed:A:17',checkpoint_sha256:hash}},
  candidate:{class_id:correct[1]?4:6,correct:correct[1],model:{id:'flowers_fixed:B:17',checkpoint_sha256:hash}},
  provenance:{generated:true,selection:'Lowest eligible ID in each exposed-validation outcome category.'}};
}
function fixture(){return {schema:'leaflab_demo_cases_v1',status:'complete',pair:{baseline:'flowers_fixed:A:17',candidate:'flowers_fixed:B:17',seed:17},
 selection:'Lowest eligible ID in each category; curated, not representative.',cases:['correction','regression','both_correct','both_wrong'].map(sample)};}

test('saved-case pure renderer exists and starts closed without requesting an image',()=>{
 assert.equal(typeof m.renderDemoCases,'function');const html=m.renderDemoCases({open:false});
 assert.match(html,/Browse A17\/B17 saved cases/);assert.doesNotMatch(html,/<img/);
});
test('correction and regression retain saved origin, reference, both predictions and case selection caveat',()=>{
 for(const category of ['correction','regression']){
  const data=fixture(),html=m.renderDemoCases({open:true,envelope:data,selected:sample(category)});
  assert.match(html,new RegExp(category,'i'));assert.match(html,/saved_study_prediction/);assert.match(html,/exposed_validation/);
  assert.match(html,/Class ID 4/);assert.match(html,/flowers_fixed:A:17/);assert.match(html,/flowers_fixed:B:17/);
  assert.match(html,/curated.*not representative/i);assert.match(html,/no.*(?:inference|model).*call|no.*model.*run/i);
  assert.match(html,new RegExp('src="/api/demo/cases/generated-'+category+'/image"'));
  assert.match(html,new RegExp(hash));assert.match(html,/probabilities.*not.*(?:recorded|retained)/i);
  assert.match(html,/aria-pressed="true"/);assert.match(html,/data-demo-cases-action="close"/);
  assert.doesNotMatch(html,/data-demo-action="analyze"|data-recognition|data_base64|\/api\/demo\/jobs/);
 }
});
test('absent categories/images and unreadable source never become fake successful cases',()=>{
 const data=fixture();data.cases=data.cases.filter(v=>v.category!=='regression');
 assert.match(m.renderDemoCases({open:true,envelope:data}),/regression.*unavailable/i);
 for(const item of [{...sample(),origin:'live_inference'},{...sample(),image:{sha256:hash,bytes:1024,url:'file:///private/image.jpg'}},
  {...sample(),image:{sha256:hash,bytes:1024,url:'https://example.org/image.jpg'}}]){
  const html=m.renderDemoCases({open:true,envelope:fixture(),selected:item});assert.match(html,/Saved case unavailable/);assert.doesNotMatch(html,/<img/);
 }
 assert.match(m.renderDemoCases({open:true,error:'Missing source'}),/Missing source/);
 assert.match(m.renderDemoCases({open:true,envelope:{schema:'generated',status:'unavailable',reason:'No verified saved pair'}}),/No verified saved pair/);
});
test('source text is escaped while the image URL is reconstructed from authenticated case ID',()=>{
 const selected=sample();selected.reference.display_name='<script>bad</script>';selected.provenance.notes='<img onerror="bad()">';
 const html=m.renderDemoCases({open:true,envelope:fixture(),selected});assert.match(html,/&lt;script&gt;/);assert.match(html,/&lt;img/);
 assert.doesNotMatch(html,/<script|onerror="|src="file:/);
});
