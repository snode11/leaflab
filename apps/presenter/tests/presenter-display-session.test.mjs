import test from 'node:test';
import assert from 'node:assert/strict';
import {deflateSync} from 'node:zlib';
import {PresenterSession} from '../presenter-session.mjs';
import {prepareNativeImage,MODEL_PINS,sha256} from '../native-client.js';
const storeAPI=()=>import('../presenter-display-session.mjs');
const png=(width,height)=>{const b=new Uint8Array(24);b.set([137,80,78,71,13,10,26,10]);b.set([73,72,68,82],12);new DataView(b.buffer).setUint32(16,width);new DataView(b.buffer).setUint32(20,height);return b;};
const encoded=raw=>Buffer.from(raw).toString('base64');
// Generated RGB pixels only. A complete PNG keeps the restore fixture decodable.
const crc32=bytes=>{let crc=0xffffffff;for(const byte of bytes){crc^=byte;for(let bit=0;bit<8;bit++)crc=(crc>>>1)^(crc&1?0xedb88320:0);}return (crc^0xffffffff)>>>0;};
const pngChunk=(name,body)=>{const type=Buffer.from(name),chunk=Buffer.alloc(body.length+12);chunk.writeUInt32BE(body.length);type.copy(chunk,4);body.copy(chunk,8);chunk.writeUInt32BE(crc32(Buffer.concat([type,body])),body.length+8);return chunk;};
const generatedPng=(width,height)=>{const header=Buffer.alloc(13);header.writeUInt32BE(width);header.writeUInt32BE(height,4);header[8]=8;header[9]=2;return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),pngChunk('IHDR',header),pngChunk('IDAT',deflateSync(Buffer.alloc((width*3+1)*height))),pngChunk('IEND',Buffer.alloc(0))]);};
// Pillow-generated solid-color 80x40 JPEG, EXIF orientation=6 => oriented 40x80.
// The browser decoder is faked below; no source photograph or browser is used.
const orientedJpeg='/9j/4AAQSkZJRgABAQAAAQABAAD/4QAiRXhpZgAATU0AKgAAAAgAAQESAAMAAAABAAYAAAAAAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQgJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAoAFADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCpRRRXiHmBRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAf/2Q==';
const generatedDimensions=image=>{assert.equal(image.preview,'data:'+image.mime+';base64,'+image.encoded);if(image.encoded===orientedJpeg)return {width:40,height:80};const raw=Buffer.from(image.encoded,'base64');assert.deepEqual([...raw.subarray(0,8)],[137,80,78,71,13,10,26,10]);return {width:raw.readUInt32BE(16),height:raw.readUInt32BE(20)};};
const restoreOptions={decodeDimensions:generatedDimensions};
async function selectedOnly({raw=generatedPng(64,64),mime='image/png',width=64,height=64,pending=false}={}){
 const session=new PresenterSession(),image=await prepareNativeImage(new File([raw],'selected.'+(mime==='image/png'?'png':'jpg'),{type:mime})),version=session.beginSelection('tomato');
 session.acceptSelection('tomato',version,{image,width,height,source:null});
 if(pending){const row=session.getSnapshot().tomato,capture={task:'tomato',kind:'original',candidate:row.candidate,photoVersion:row.selectionVersion,draftRevision:row.draftRevision,intent:1,region:null},requestId='4'.repeat(32);session.patch('tomato',{intents:{original:1,crop:0,pair:0}});session.pendingCapture=capture;session.client.request={id:requestId,task:'tomato',status:'running',sha256:image.sha256,image,region:null,endpoint:'/api/demo/tomato-experiments'};session.publish({pending:{task:'tomato',kind:'original',requestId,capture}});}
 return session;
}
async function completed(image,region,id){
 const width=region?region[2]-region[0]:64,height=region?region[3]-region[1]:64,raw=region?png(width,height):null,inputHash=raw?await sha256(raw):image.sha256,p=[.2,.7,.1];
 const prediction={schema:'leaflab_demo_prediction_v1',origin:'live_inference',task_id:'tomato',request_id:id,input:{sha256:inputHash,width,height},prediction:{class_id:1,label:'late_blight',display_name:'Late blight',probabilities:p},model:MODEL_PINS.tomato,runtime:{device:'cpu',dtype:'float32',threads:2,python:'generated',torch:'generated'},execution:{student_forward_calls:1,teacher_forward_calls:0,controller_calls:0},uncertainty:{status:'not_calibrated',score_semantics:'uncalibrated_closed_set'},timing:{total_seconds:.1},limitations:['Generated contract fixture; no real image/model.'],branches:{overview_probabilities:p,detail_probabilities:p,overview_logits:p.map(Math.log),detail_logits:p.map(Math.log),unavailable_reason:null},views:Array.from({length:10},(_,i)=>({id:id+':'+i,index:i,kind:i===0?'overview':'detail',origin:'live_preprocessing',width:224,height:224,mime:'image/png',rgb_sha256:'d'.repeat(64),data_base64:encoded(png(224,224)),bounds:i===0?[0,0,width,height]:[Math.floor((i-1)%3*width/4),Math.floor(Math.floor((i-1)/3)*height/4),Math.ceil(((i-1)%3+2)*width/4),Math.ceil((Math.floor((i-1)/3)+2)*height/4)]}))};
 const result={schema:'leaflab_tomato_experiment_v1',origin:'live_inference',request_id:id,original:{sha256:image.sha256,width:64,height:64},region,input:{sha256:inputHash,width,height,mime:region?'image/png':image.mime,data_base64:raw?encoded(raw):image.encoded},demo_result:prediction};
 return {task:'tomato',requestId:id,inputSha256:image.sha256,image,result,mode:'live_inference',phase:'completed',wallSeconds:.1};
}
async function fixture(){
 const calls=[],client={busy:false,request:null,async run(task,image,options){const id=String(calls.length+1).repeat(32);calls.push(id);return completed(image,options.region,id);}};
 const session=new PresenterSession({client,checkReady:async()=>({ready:true,reason:'Generated metadata'})});
 const image={...await prepareNativeImage(new File([generatedPng(64,64)],'owned.png',{type:'image/png'})),preview:'blob:stale-preview'};
 const token=session.beginSelection('tomato');session.acceptSelection('tomato',token,{image,width:64,height:64,source:null});await session.check('tomato');
 await session.runOriginal();session.setDraft([0,0,40,40]);await session.runCrop();session.setDraft([8,8,48,48]);
 return {session,calls};
}
const memory=()=>{const values=new Map();return {values,getItem:key=>values.get(key)??null,setItem:(key,value)=>values.set(key,value)};};

for(const pending of [false,true])for(const dimension of ['width','height'])test((pending?'pending-only':'unrun')+' snapshot rejects changed '+dimension+' from decoded bytes atomically without transport',async()=>{
 const session=await selectedOnly({pending}),payload=session.exportDisplay(0),target=new PresenterSession(),before=target.getSnapshot();let decoded=0,published=0,transport=0;
 assert.equal(payload.row.original,null);assert.equal(payload.row.crop,null);payload.row.candidate[dimension]++;
 if(pending)payload.pending.capture.candidate[dimension]++;
 target.subscribe(()=>published++);const old=globalThis.fetch;globalThis.fetch=()=>{transport++;assert.fail('Restore must not use transport');};
 try{await assert.rejects(()=>target.restoreDisplay(payload,{decodeDimensions:image=>{decoded++;return generatedDimensions(image);}}),/oriented|dimension|geometry/i);assert.ok(decoded>0);assert.equal(target.getSnapshot(),before);assert.equal(published,0);assert.equal(target.pendingCapture,null);assert.equal(target.client.request,null);assert.equal(transport,0);}
 finally{globalThis.fetch=old;}
});

for(const type of ['portrait PNG','EXIF-oriented JPEG'])test('default browser decode restores exact oriented '+type+' geometry without completion or transport',async()=>{
 const jpeg=type==='EXIF-oriented JPEG',session=await selectedOnly({raw:jpeg?Buffer.from(orientedJpeg,'base64'):generatedPng(40,80),mime:jpeg?'image/jpeg':'image/png',width:40,height:80}),payload=session.exportDisplay(0),target=new PresenterSession();
 const oldImage=globalThis.Image,oldFetch=globalThis.fetch;let decoded=0,transport=0;
 globalThis.Image=class{set src(value){decoded++;assert.equal(value,'data:'+payload.row.candidate.image.mime+';base64,'+payload.row.candidate.image.encoded);this.naturalWidth=40;this.naturalHeight=80;queueMicrotask(()=>this.onload());}};
 globalThis.fetch=()=>{transport++;assert.fail('Decode must not fetch');};
 try{await target.restoreDisplay(payload);assert.equal(decoded,1);assert.equal(transport,0);const row=target.getSnapshot().tomato;assert.equal(row.candidate.width,40);assert.equal(row.candidate.height,80);assert.equal(row.candidate.image.sha256,payload.row.candidate.image.sha256);assert.equal(row.original,null);assert.equal(row.ready,false);}
 finally{if(oldImage===undefined)delete globalThis.Image;else globalThis.Image=oldImage;globalThis.fetch=oldFetch;}
});

test('EXIF stored-axis geometry cannot replace the decoded oriented geometry',async()=>{
 const session=await selectedOnly({raw:Buffer.from(orientedJpeg,'base64'),mime:'image/jpeg',width:40,height:80}),payload=session.exportDisplay(0),target=new PresenterSession(),before=target.getSnapshot();
 payload.row.candidate.width=80;payload.row.candidate.height=40;
 await assert.rejects(()=>target.restoreDisplay(payload,restoreOptions),/oriented|dimension|geometry/i);assert.equal(target.getSnapshot(),before);assert.equal(target.client.request,null);
});

test('a browser decode failure cannot publish a retained candidate or pending request',async()=>{
 const session=await selectedOnly({pending:true}),payload=session.exportDisplay(0),target=new PresenterSession(),before=target.getSnapshot(),oldImage=globalThis.Image,oldFetch=globalThis.fetch;let transport=0;
 globalThis.Image=class{set src(value){assert.ok(value.startsWith('data:image/png;base64,'));queueMicrotask(()=>this.onerror());}};globalThis.fetch=()=>{transport++;assert.fail('Decode failure must not use transport');};
 try{await assert.rejects(()=>target.restoreDisplay(payload),/decode|oriented|photograph|image/i);assert.equal(target.getSnapshot(),before);assert.equal(target.client.request,null);assert.equal(target.pendingCapture,null);assert.equal(transport,0);}
 finally{if(oldImage===undefined)delete globalThis.Image;else globalThis.Image=oldImage;globalThis.fetch=oldFetch;}
});

test('bounded per-tab snapshot restores exact native bytes, previous crop and changed draft without POST or stale readiness',async()=>{
 const {PresenterDisplayStore}=await storeAPI(),f=await fixture(),storage=memory(),store=new PresenterDisplayStore(storage);
 store.save(f.session,2);const raw=[...storage.values.values()][0];assert.ok(!raw.includes('blob:stale-preview'));assert.ok(!raw.includes('"ready":true'));
 const target=new PresenterSession(),old=globalThis.fetch;globalThis.fetch=()=>assert.fail('No transport on restore');
 try{
  assert.deepEqual(await store.restore(target,restoreOptions),{view:2});const row=target.getSnapshot().tomato;
  assert.equal(row.ready,false);assert.equal(row.checking,false);assert.equal(target.busy,false);assert.equal(row.candidate.image.sha256,f.session.getSnapshot().tomato.candidate.image.sha256);
  assert.match(row.candidate.image.preview,/^data:image\/png;base64,/);assert.deepEqual(row.draft,[8,8,48,48]);assert.deepEqual(row.crop.result.region,[0,0,40,40]);
  assert.equal(row.original.envelope.requestId,'1'.repeat(32));assert.equal(row.crop.envelope.requestId,'2'.repeat(32));assert.equal(target.isCurrent('tomato','crop'),false);assert.equal(target.isCurrent('tomato','original'),true);
  assert.equal(f.calls.length,2);
 }finally{globalThis.fetch=old;}
});
test('malformed payload, modified bytes, wrong model, bad scores and draft bounds refuse atomically',async()=>{
 const f=await fixture();assert.equal(typeof f.session.exportDisplay,'function');
 const original=f.session.exportDisplay(0);
 for(const mutate of [p=>p.schema='wrong',p=>p.row.candidate.image.encoded='eA==',p=>p.row.candidate.width=65,p=>p.row.crop.result.demo_result.model.id='other',p=>p.row.original.result.demo_result.prediction.probabilities=[1,0],p=>p.row.draft=[0,0,5,5],p=>p.row.ready=true]){
  const payload=structuredClone(original);mutate(payload);const target=new PresenterSession();await assert.rejects(()=>target.restoreDisplay(payload,restoreOptions));assert.equal(target.getSnapshot().tomato.candidate,null);assert.equal(target.getSnapshot().tomato.original,null);
 }
});
test('snapshot save refuses quota, silent-write failure and an oversized payload without erasing prior custody',async()=>{
 const {PresenterDisplayStore}=await storeAPI(),f=await fixture(),storage=memory(),store=new PresenterDisplayStore(storage);store.save(f.session,0);const before=[...storage.values.values()][0];
 const blocked=new PresenterDisplayStore({getItem:storage.getItem,setItem(){throw Error('Generated quota');}});
 assert.throws(()=>blocked.save(f.session,0),/keep|export/i);assert.equal([...storage.values.values()][0],before);
 const silent=new PresenterDisplayStore({getItem:()=>null,setItem(){}});
 assert.throws(()=>silent.save(f.session,0),/keep|export/i);
 assert.throws(()=>new PresenterDisplayStore(storage,{maxBytes:32}).save(f.session,0),/keep|export/i);assert.equal([...storage.values.values()][0],before);
});
test('corrupt stored state stays untouched and cannot be silently overwritten by a new departure',async()=>{
 const {PresenterDisplayStore}=await storeAPI(),storage=memory(),store=new PresenterDisplayStore(storage);storage.setItem(store.key,'{broken');
 await assert.rejects(()=>store.restore(new PresenterSession()),/restore|corrupt/i);const f=await fixture();assert.throws(()=>store.save(f.session,0),/keep|export/i);assert.equal(storage.getItem(store.key),'{broken');
});
test('a known uncertain ID restores as recovery-only, never as running/ready or an automatic request',async()=>{
 const f=await fixture(),row=f.session.getSnapshot().tomato;
 f.session.client.request={id:'3'.repeat(32),task:'tomato',sha256:row.candidate.image.sha256,image:row.candidate.image,region:[8,8,48,48],status:'running',endpoint:'/api/demo/tomato-experiments'};
 f.session.pendingCapture={task:'tomato',kind:'crop',candidate:row.candidate,photoVersion:row.selectionVersion,draftRevision:row.draftRevision,intent:row.intents.crop+1,region:[8,8,48,48]};
 f.session.patch('tomato',{intents:{...row.intents,crop:row.intents.crop+1}});f.session.publish({pending:{task:'tomato',kind:'crop',requestId:'3'.repeat(32),capture:f.session.pendingCapture}});
 const payload=f.session.exportDisplay(0),target=new PresenterSession(),old=globalThis.fetch,calls=[];
 globalThis.fetch=async(path,options={})=>{calls.push({path,method:options.method||'GET'});assert.equal(path,'/api/demo/tomato-experiments/'+'3'.repeat(32));const done=await completed(target.getSnapshot().tomato.candidate.image,[8,8,48,48],'3'.repeat(32));return Response.json({id:done.requestId,task_id:'tomato',status:'completed',result:done.result});};
 try{
  await target.restoreDisplay(payload,restoreOptions);assert.equal(calls.length,0);assert.equal(target.client.request.status,'uncertain');assert.equal(target.getSnapshot().tomato.ready,false);await assert.rejects(()=>target.runOriginal());await target.recover();
  assert.equal(calls.length,1);assert.equal(calls[0].method,'GET');assert.equal(target.getSnapshot().pending,null);
 }finally{globalThis.fetch=old;}
});
test('ongoing input preparation or a request with no known ID blocks departure instead of guessing',async()=>{
 const f=await fixture();f.session.beginSelection('tomato');assert.throws(()=>f.session.exportDisplay(0),/prepar|keep/i);
});
test('native entry wires preservation before departure and restores before preparing a supplied fallback',async()=>{
 const {readFileSync}=await import('node:fs'),app=readFileSync(new URL('../app.js',import.meta.url),'utf8'),mode=readFileSync(new URL('../presentation-mode-source.mjs',import.meta.url),'utf8');
 assert.match(app,/PresenterDisplayStore/);assert.match(app,/restore\(session/);assert.match(app,/preserveDisplaySession/);
 assert.ok(app.indexOf('restore(session')<app.lastIndexOf("prepareSupplied('tomato')"));assert.match(mode,/beforeLeave:[^\n]*preserveDisplaySession/);
});
