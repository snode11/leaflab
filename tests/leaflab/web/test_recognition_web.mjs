import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const location=new URL('../../../src/leaflab/web/recognition.mjs',import.meta.url);
async function module(){return import(location);}

test('Initial readiness check does not prematurely claim a missing model or offline backend',async()=>{
 const {renderRecognition}=await module();
 const html=renderRecognition({ready:false,phase:'idle',checking:true});
 assert.match(html,/Checking availability/);
 assert.doesNotMatch(html,/Inference offline|No verified model artifact/);
 assert.match(html,/disabled/);
});

test('Upload links to intentional comparison without claiming saved results are a live model',async()=>{
 const {renderRecognition}=await module();
 const html=renderRecognition({ready:false,phase:'idle',comparison:{available:true,evaluation_rows:2,
  conditions:{whole_lora:{correct:2,rows:2,accuracy:1},region_lora:{correct:1,rows:2,accuracy:.5}},
  cases:[{image_id:'<script>',dataset:'generated',role:'audit',truth:'early_blight',predictions:{whole_lora:'early_blight',region_lora:'late_blight'}}]}});
 assert.match(html,/Inference.*offline/);assert.match(html,/Compare results/);
 assert.doesNotMatch(html,/Development results|comparison-table|Trained model saved|not trained|<script>/i);
});

test('Upload-only screen is useful without inventing a model result',async()=>{
 const {renderRecognition}=await module();
 const html=renderRecognition({ready:false,phase:'idle',preview:null,result:null});
 assert.match(html,/Upload a leaf photo/);assert.match(html,/offline/i);
 assert.doesNotMatch(html,/data-action="draw|disease hint|reference image|98%/i);
 assert.match(html,/disabled/);
});
test('Result shows class, selected regions, no confidence invention or HTML injection',async()=>{
 const {renderRecognition}=await module();
 const html=renderRecognition({ready:true,phase:'completed',preview:'data:image/png;base64,eA==',
 result:{label:'early_blight',raw:'<script>bad</script>',width:80,height:60,regions:[[0,0,20,20],[40,30,60,50]],uncertainty:null}});
 assert.match(html,/Early blight/);assert.match(html,/Regions used for recognition/);assert.match(html,/<rect /);
 assert.doesNotMatch(html,/<script>|confidence|disease mask/i);
});
test('Progress, failed and unavailable states have no fabricated result',async()=>{
 const {renderRecognition}=await module();
 assert.match(renderRecognition({ready:true,phase:'running'}),/Analyzing/);
 assert.match(renderRecognition({ready:true,phase:'failed',error:'Connection lost'}),/Connection lost/);
 assert.doesNotMatch(renderRecognition({ready:false,phase:'idle'}),/Early blight<\/h2>/);
});
test('Default navigation is recognize, older study retained',async()=>{
 const app=await readFile(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 const html=await readFile(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 assert.match(app,/page:'recognize'/);assert.match(html,/data-page="recognize"/);
 assert.match(html,/Saved study/);
});
test('Demo has no sign-in or application shutdown controls',async()=>{
 const html=await readFile(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 const app=await readFile(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 assert.doesNotMatch(html,/Quit app|Sign in|id="quit"/i);
 assert.doesNotMatch(app,/querySelector\('#quit'\)/);
});
