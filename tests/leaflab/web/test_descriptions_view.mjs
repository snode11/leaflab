import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/descriptions-view.mjs',import.meta.url);
const v=existsSync(url)?await import(url):{};
const image={image_id:'a'.repeat(32),origin:'user_upload',input_sha256:'b'.repeat(64),preview_sha256:'c'.repeat(64),media_type:'image/png',width:256,height:256};
const job={id:'d'.repeat(32),command_id:'describe-one',kind:'describe_upload',status:'completed',phase:'terminal',cancel_requested:false,request:{image_id:image.image_id},image,profile:{model_id:'Qwen/Qwen3-VL-4B-Instruct',device:'mps',precision:'float16'},created_at:'2026-10-05T12:00:00Z',finished_at:'2026-10-05T12:00:03Z',result:{text:' A <script>cup</script>.\n',identity:{device:'mps'},elapsed_seconds:3,limitations:['May contain mistakes.']},error:null};
const base={screen:'describe',readiness:{can_describe:true,status:'backend_accepted',worker_busy:false},selection:null,job:null,busy:false,loading:false,pending:null,error:'',copyFallback:false,jobs:[],hasMore:false};

test('one photo validation rejects unsupported, empty and oversized files',()=>{
  assert.equal(typeof v.validatePhoto,'function');
  assert.equal(v.validatePhoto({name:'photo.jpg',type:'image/jpeg',size:32}),null);
  assert.equal(v.validatePhoto({name:'photo.webp',type:'',size:32}),null);
  assert.match(v.validatePhoto({name:'phone.heic',type:'image/heic',size:32}),/JPEG/);
  assert.match(v.validatePhoto({name:'empty.png',type:'image/png',size:0}),/8 MiB/);
  assert.match(v.validatePhoto({name:'huge.png',type:'image/png',size:8*1024**2+1}),/8 MiB/);
});
test('landing has one photo and explicit action, no questionnaire',()=>{
  assert.equal(typeof v.descriptionView,'function');
  const html=v.descriptionView(base);
  assert.match(html,/Describe image/);assert.match(html,/Choose photo/);
  assert.doesNotMatch(html,/multiple|name="prompt"|name="label"|What disease/);
  assert.match(html,/camera metadata/);assert.match(html,/Saved descriptions retain/);
});
test('recorded result binds its photo and escapes text without rewriting',()=>{
  const html=v.descriptionView({...base,selection:{...image,image_id:'e'.repeat(32)},job,copyFallback:true});
  assert.match(html,/images\/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\/preview/);
  assert.match(html,/ A &lt;script&gt;cup&lt;\/script&gt;\.\n/);
  assert.doesNotMatch(html,/<script>/);assert.match(html,/may contain mistakes/);
  assert.match(html,/Select and copy description/);assert.match(html,/readonly/);
});
test('loading and stopping do not present a failed prediction',()=>{
  assert.equal(typeof v.jobMessage,'function');
  assert.match(v.jobMessage({...job,status:'running',phase:'processing'}),/Loading model and describing/);
  assert.match(v.jobMessage({...job,status:'running',phase:'finalizing'}),/closing the worker/);
  assert.match(v.jobMessage({...job,status:'running',cancel_requested:true}),/Stopping/);
  const html=v.descriptionView({...base,job:{...job,status:'running',result:null}});
  assert.match(html,/data-description="cancel"/);
  assert.doesNotMatch(html,/prediction unavailable|Copy description/);
});
test('missing runtime disables description and keeps history understandable',()=>{
  const html=v.descriptionView({...base,selection:image,readiness:{can_describe:false,status:'unsupported_platform',worker_busy:false}});
  assert.match(html,/Apple Silicon|supported Mac|MPS/);
  assert.match(html,/data-description="describe"[^>]*disabled/);
  assert.match(html,/Saved descriptions/);
});
test('saved history includes failed and successful attempts with model-free opening',()=>{
  assert.equal(typeof v.savedDescriptionsView,'function');
  const html=v.savedDescriptionsView({...base,jobs:[job,{...job,id:'e'.repeat(32),status:'failed',result:null,error:'timeout'}]});
  assert.match(html,/Saved descriptions/);assert.match(html,/failed/i);
  assert.match(html,/data-description="open-saved"/);assert.doesNotMatch(html,/<script>/);
});
test('clipboard failure exposes exact text selection and never reports copied',async()=>{
  assert.equal(typeof v.copyRecorded,'function');let text;
  assert.deepEqual(await v.copyRecorded(job,async value=>{text=value;}),{copied:true,fallback:false});
  assert.equal(text,job.result.text);
  assert.deepEqual(await v.copyRecorded(job,async()=>{throw Error('denied');}),{copied:false,fallback:true});
  await assert.rejects(()=>v.copyRecorded({...job,status:'failed'},async()=>{}),/completed/);
});
test('terminal cancellation never claims the worker is still stopping',()=>{
  assert.match(v.jobMessage({...job,status:'cancelled',phase:'terminal',cancel_requested:true,result:null}),/Cancelled/);
});
