import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as model from '../workshop-reel-model.mjs';

const id='1'.repeat(32),sha='a'.repeat(64);
function capturedInput(width=667,height=500,kind='cover'){
 const input={sha256:sha,width,height},bounds=[[0,0,width,height],...Array.from({length:9},(_,i)=>{const x=i%3/4,y=Math.floor(i/3)/4;return [Math.floor(x*width),Math.floor(y*height),Math.ceil((x+.5)*width),Math.ceil((y+.5)*height)];})];
 const views=bounds.map((bounds,index)=>({id:`${id}:${index}`,index,kind:index?'detail':'overview',bounds,width:224,height:224,mime:'image/png',data_base64:'aGVsbG8=',rgb_sha256:'b'.repeat(64),origin:'live_preprocessing'}));
 return {id,status:'completed',input_sha256:sha,source_sha256:'c'.repeat(64),dimensions:[width,height],request:{case_id:'flowers-74',kind,bounds:kind==='crop'?[30,40,30+width,40+height]:[100,100,300,300]},result:{request_id:id,origin:'live_inference',input:{...input},models:Object.fromEntries(['A','B'].map(arm=>[arm,{request_id:id,input:{...input},views:structuredClone(views),model:{checkpoint_sha256:(arm==='A'?'d':'e').repeat(64)},prediction:{class_id:0,probabilities:[.7,.3,...Array(100).fill(0)]}}]))}};
}

test('a captured region is linked to the exact submitted input, not an unmodified source',()=>{
 assert.equal(typeof model.comparisonCaptureGeometry,'function');
 const row=capturedInput(),link=model.comparisonCaptureGeometry(row,5);
 assert.equal(link.available,true);assert.deepEqual(link.input,{id,sha256:sha,width:667,height:500,src:`/workshop/inputs/${id}`});
 assert.deepEqual(link.bounds,[166,125,501,375]);assert.deepEqual(link.rect,{x:166,y:125,width:335,height:250});assert.equal(link.index,5);assert.equal(link.kind,'detail');
 assert.notEqual(link.input.sha256,row.source_sha256);assert.equal(link.capture.src,'data:image/png;base64,aGVsbG8=');
});

test('overview and all nine overlapping details retain exact odd and portrait geometry',()=>{
 assert.equal(typeof model.comparisonCaptureGeometry,'function');
 for(const [width,height]of [[667,500],[301,501],[260,220]]){
  const row=capturedInput(width,height,'crop');
  for(let index=0;index<10;index++){
   const link=model.comparisonCaptureGeometry(row,index);assert.equal(link.available,true);assert.deepEqual(link.bounds,row.result.models.A.views[index].bounds);
   assert.equal(link.rect.x+link.rect.width,link.bounds[2]);assert.equal(link.rect.y+link.rect.height,link.bounds[3]);
   assert.equal(link.input.width,width);assert.equal(link.input.height,height);
  }
  assert.deepEqual(model.comparisonCaptureGeometry(row,0).bounds,[0,0,width,height]);
 }
});

test('wrong request, input hash, dimensions or capture provenance cannot acquire a spatial link',()=>{
 assert.equal(typeof model.comparisonCaptureGeometry,'function');
 for(const mutate of [r=>r.id='invalid',r=>r.input_sha256='f'.repeat(64),r=>r.result.request_id='2'.repeat(32),r=>r.result.input.width++,r=>r.result.models.A.request_id='2'.repeat(32),r=>r.result.models.B.input.sha256='f'.repeat(64),r=>r.result.models.B.views[5].id='2'.repeat(32)+':5',r=>r.result.models.A.views[5].origin='generated',r=>{for(const arm of ['A','B'])r.result.models[arm].views[5].bounds=[0,0,100,100];},r=>delete r.result.models.B.views]){
  const row=capturedInput();mutate(row);const link=model.comparisonCaptureGeometry(row,5);assert.equal(link.available,false);assert.equal(link.input,null);assert.equal(link.capture,null);assert.ok(link.reason.length>10);
 }
 for(const index of [-1,10,1.5,NaN])assert.equal(model.comparisonCaptureGeometry(capturedInput(),index).available,false);
 assert.equal(model.comparisonCaptureGeometry({...capturedInput(),status:'failed'},0).available,false);
});

test('the answer view contains a natural-ratio submitted-input map and an actual capture, not a second source copy',async()=>{
 const {comparisonMarkup}=await import('../workshop-reel.mjs'),html=comparisonMarkup();
 for(const id of ['md-capture-map','md-capture-source','md-capture-regions','md-capture-map-note','md-capture-link-label','md-capture-image'])assert.ok(html.includes(`id="${id}"`),id);
 assert.ok(html.includes('Submitted input'));assert.ok(html.includes('Actual model capture'));
 const view=readFileSync(new URL('../workshop-reel.mjs',import.meta.url),'utf8'),css=readFileSync(new URL('../workshop-reel.css',import.meta.url),'utf8');
 assert.ok(view.includes('comparisonCaptureGeometry(row,'));assert.ok(view.includes("$('md-capture-map').setAttribute('viewBox'"));
 assert.ok(view.includes("$('md-capture-source').setAttribute('href',link.input.src)"));
 assert.match(css,/#md-capture-map\{[^}]*width:100%[^}]*height:100%/);
 assert.match(css,/\.md-capture-region\{[^}]*vector-effect:non-scaling-stroke/);
 assert.match(css,/@media\(prefers-reduced-motion:reduce\)/);
});

test('capture thumbnails keep their labels below the image despite shared tool button flex styles',()=>{
 const css=readFileSync(new URL('../workshop-reel.css',import.meta.url),'utf8');
 assert.match(css,/#model-duel #md-capture-strip button\{[^}]*flex-direction:column[^}]*height:auto/);
 assert.match(css,/#model-duel #md-capture-strip img\{[^}]*width:100%[^}]*height:auto/);
});
