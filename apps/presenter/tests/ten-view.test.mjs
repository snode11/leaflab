import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {MODEL_PINS} from '../native-client.js';

// Generated contracts only: no real photograph/model, network socket or native run.
const dataPath=new URL('../ten-view-data.mjs',import.meta.url);
const uiPath=new URL('../ten-view.mjs',import.meta.url);
const id='a'.repeat(32),input={sha256:'b'.repeat(64),width:300,height:200};
const names=Array.from({length:102},(_,i)=>`Generated class ${i}`);
names[74]='passion flower';names[1]='hard-leaved pocket orchid';names[50]='great masterwort';
const distribution=entries=>{
  const p=Array(102).fill(1e-9);for(const [i,v]of entries)p[i]=v;
  const sum=p.reduce((a,b)=>a+b,0);return p.map(v=>v/sum);
};
function fixture(){
  const views=Array.from({length:10},(_,i)=>{
    const r=Math.floor((i-1)/3),c=(i-1)%3,w=input.width,h=input.height;
    return {id:id+':'+i,index:i,kind:i?'detail':'overview',origin:'live_preprocessing',
      width:224,height:224,mime:'image/png',rgb_sha256:'c'.repeat(64),data_base64:'A'.repeat(128),
      bounds:i?[Math.floor(c*w/4),Math.floor(r*h/4),Math.ceil((c+2)*w/4),Math.ceil((r+2)*h/4)]:[0,0,w,h]};
  });
  const model=(key,ov,de)=>{
    const p=ov.map((v,i)=>(v+de[i])/2);
    return {request_id:id,input:{...input},model:{...MODEL_PINS[key]},views:structuredClone(views),
      branches:{overview_probabilities:ov,detail_probabilities:de,overview_logits:ov.map(Math.log),detail_logits:de.map(Math.log)},
      prediction:{class_id:p.indexOf(Math.max(...p)),probabilities:p}};
  };
  return {schema:'leaflab_flower_guide_v1',origin:'live_inference',task_id:'flowers',request_id:id,input:{...input},
    execution:{student_forward_calls:2,teacher_forward_calls:0,controller_calls:0},
    models:{A:model('A',distribution([[74,.9],[1,.1]]),distribution([[1,.99],[74,.01]])),
      B:model('B',distribution([[74,.9],[50,.1]]),distribution([[50,.55],[74,.45]]))}};
}
async function modules(){
  assert.ok(fs.existsSync(dataPath)&&fs.existsSync(uiPath),'The optional measured-branch instrument is not integrated');
  return {...await import(dataPath),...await import(uiPath)};
}

test('accepts only the actual current pair and validates the fixed probability fusion',async()=>{
  const {validateTenViewResult}=await modules(),r=fixture();
  assert.equal(validateTenViewResult(r,input.sha256),r);
});

for(const [label,mutate]of [
  ['other photograph',r=>r.input.sha256='f'.repeat(64)],
  ['student request mismatch',r=>r.models.A.request_id='d'.repeat(32)],
  ['other checkpoint',r=>r.models.B.model.checkpoint_sha256='e'.repeat(64)],
  ['missing branch vector',r=>delete r.models.A.branches.detail_probabilities],
  ['nonfinite score',r=>r.models.A.branches.detail_probabilities[0]=NaN],
  ['changed fusion',r=>{r.models.B.prediction.probabilities=distribution([[50,.8],[74,.2]]);r.models.B.prediction.class_id=50;}],
  ['inconsistent logits',r=>r.models.A.branches.overview_logits[0]=20],
  ['bad geometry',r=>r.models.A.views[1].bounds[0]++],
  ['unequal captures',r=>r.models.B.views[3].data_base64='B'.repeat(128)],
  ['wrong final winner',r=>r.models.A.prediction.class_id=74],
  ['teacher execution',r=>r.execution.teacher_forward_calls=1],
])test(`rejects ${label} instead of substituting a score`,async()=>{
  const {validateTenViewResult}=await modules(),r=fixture();mutate(r);
  assert.throws(()=>validateTenViewResult(r,input.sha256));
});

test('three discrete positions display measured outputs and never interpolate or submit',async()=>{
  const {TenViewInstrument}=await modules(),tool=new TenViewInstrument({classNames:names});
  const context={photoId:'generated',requestId:id,image:{url:'generated.jpg',sha256:input.sha256},
    reference:{class_id:74,display_name:'passion flower'},result:fixture()};
  let html=tool.render(context);assert.equal(tool.mode,'fused');assert.match(html,/A correction, with a visible weakness/);
  assert.match(html,/fixed ½ \+ ½/);assert.match(html,/data-ten-mode="fused" aria-pressed="true"/);
  tool.setMode('overview');html=tool.render(context);assert.match(html,/Both whole views match/);
  assert.equal((html.match(/class="tv-capture"/g)||[]).length,1);
  tool.setMode('detail');html=tool.render(context);assert.match(html,/Both detail winners are wrong/);
  assert.equal((html.match(/alt="Captured detail /g)||[]).length,9);
  assert.match(html,/No individual tile scores/);
  tool.setMode('interpolated');assert.equal(tool.mode,'detail');
  tool.render({...context,requestId:'e'.repeat(32)});assert.equal(tool.mode,'fused','A new completed request resets the displayed branch');
});

test('an uploaded photograph has unknown truth and missing branches remain unscored',async()=>{
  const {TenViewInstrument}=await modules(),tool=new TenViewInstrument({classNames:names});
  const context={photoId:'own-photo',image:{url:'generated.jpg',sha256:input.sha256},reference:null,result:fixture()};
  const html=tool.render(context);assert.match(html,/source label unknown/);assert.match(html,/No reference label/);
  assert.doesNotMatch(html,/A correction, with a visible weakness|Matches source label|The regression remains/);
  const missing=tool.render({...context,result:undefined,unavailableReason:'Generated missing receipt'});
  assert.match(missing,/Generated missing receipt/);assert.match(missing,/No scores have been substituted/);
  assert.doesNotMatch(missing,/raw score/);
});

test('receipt fetch failure and changed bytes never fall back or start native inference',async()=>{
  const {loadTenViewReceipt}=await modules(),calls=[];
  await assert.rejects(()=>loadTenViewReceipt('flowers-74',async(url,options)=>{
    calls.push({url:String(url),options});return new Response('unavailable',{status:503});
  }),/could not be read/);
  assert.equal(calls.length,1);assert.equal(calls[0].options.method,undefined);
  await assert.rejects(()=>loadTenViewReceipt('flowers-74',async()=>new Response('changed bytes')),/changed/);
  await assert.rejects(()=>loadTenViewReceipt('flowers-254',async()=>assert.fail('No fetch is allowed for an unbound example')),/no bound branch receipt/);
});

test('a branch receipt in flight is loading, not an absent measured output',async()=>{
  const {TenViewInstrument}=await modules(),tool=new TenViewInstrument({classNames:names});
  const html=tool.render({photoId:'generated',image:{url:'generated.jpg',sha256:input.sha256},loading:true});
  assert.match(html,/aria-busy="true"/);
  assert.match(html,/Opening the saved branch outputs/);
  assert.doesNotMatch(html,/No measured branch output|needs its own result|raw score/);
});

test('a missing branch receipt preserves its final comparison and a read failure offers explicit retry',async()=>{
  const {TenViewInstrument}=await modules(),tool=new TenViewInstrument({classNames:names});
  const context={photoId:'generated',image:{url:'generated.jpg',sha256:input.sha256}};
  const missing=tool.render({...context,unavailableKind:'missing-receipt'});
  assert.match(missing,/Branch receipt not included/);
  assert.match(missing,/final comparison remains available/);
  assert.doesNotMatch(missing,/needs its own result/);
  const failed=tool.render({...context,unavailableKind:'read-failed',unavailableReason:'Generated read failure'});
  assert.match(failed,/data-ten-retry/);
  assert.doesNotMatch(failed,/raw score/);
});

test('the photograph gesture has a labelled snapping track, not invisible thirds alone',async()=>{
  const {TenViewInstrument}=await modules(),tool=new TenViewInstrument({classNames:names});
  const html=tool.render({photoId:'generated',image:{url:'generated.jpg',sha256:input.sha256},result:fixture()});
  assert.match(html,/data-ten-track/);
  assert.match(html,/--stop:2/);
});
test('one ordinary photograph click advances exactly one saved view, while a drag does not also advance on click',async()=>{
 const {TenViewInstrument}=await modules(),tool=new TenViewInstrument({classNames:names});tool.render({photoId:'generated',image:{url:'generated.jpg',sha256:input.sha256},result:fixture()});
 const handlers=new Map(),node=()=>({innerHTML:'',textContent:'',setAttribute(){}}),nodes=new Map(),stage={...node(),addEventListener:(type,fn)=>handlers.set(type,fn),focus(){},setPointerCapture(){},hasPointerCapture:()=>true,releasePointerCapture(){},getBoundingClientRect:()=>({left:0,width:300}),classList:{add(){},remove(){}}},workspace={isConnected:true,querySelectorAll:()=>[],querySelector:s=>s==='.tv-stage'?stage:nodes.has(s)?nodes.get(s):(nodes.set(s,node()),nodes.get(s))};
 tool.bind(workspace);tool.setMode('overview');handlers.get('click')({detail:1,preventDefault(){}});assert.equal(tool.mode,'detail');handlers.get('click')({detail:1,preventDefault(){}});assert.equal(tool.mode,'fused');
 handlers.get('pointerdown')({button:0,pointerId:1,clientX:150,preventDefault(){}});handlers.get('pointermove')({pointerId:1,clientX:10});handlers.get('pointerup')({pointerId:1});assert.equal(tool.mode,'overview');handlers.get('click')({detail:1,preventDefault(){}});assert.equal(tool.mode,'overview','The synthetic click after a drag must not cycle again');
 const html=tool.render(tool.context);assert.match(html,/Click (the )?photo/);assert.match(html,/data-ten-next/);assert.match(html,/No models running/i);
});
