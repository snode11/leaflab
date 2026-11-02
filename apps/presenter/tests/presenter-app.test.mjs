import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {MODEL_PINS} from '../native-client.js';

// A generated, non-rendering DOM boundary. No browser, image decode, model,
// native inference, cookie or external socket is used by this controller test.
let controllerRun=0;
async function withController(audit){
 const bytes=Buffer.from('generated source bytes'),sha=createHash('sha256').update(bytes).digest('hex'),encoded=bytes.toString('base64'),width=828,height=500;
 const asset={url:'assets/generated.jpg',sha256:sha,width,height};
 const prediction={class_id:0,label:'early_blight',display_name:'Early blight',probabilities:[.7,.2,.1]};
 const variants=['original','earlier-crop','crop'].map((id,i)=>({id,input:{...asset},region:i?[180,180,440,400]:null,prediction,model:MODEL_PINS.tomato}));
 const data={schema:'generated-controller-test-only',tomato:{classNames:['Early blight','Late blight','Leaf mold'],cases:[{id:'T013',sourceImage:asset,variants,reference:{label:'leaf_mold',display_name:'Leaf mold'},sourceUrl:'generated.json'}]},flowers:{classNames:Array.from({length:102},(_,i)=>'Generated class '+i),cases:[74,4,254].map(imageId=>({id:'flowers-'+imageId,imageId,image:asset,outcome:imageId===4?'regression':'correction',reference:{class_id:76,display_name:'Generated class76'}})),study:{arms:{A:{macroRecall:{mean:.8}},B:{macroRecall:{mean:.9}}}}},references:{tomato:[],flowers:[]}};
 data.flowers.study.contrasts={'B-A':{}};
 const handlers=new Map(),nodes=new Map();
 const element=id=>({id,innerHTML:'',textContent:'',hidden:false,open:false,dataset:{},style:{},isConnected:true,querySelector:()=>null,querySelectorAll:()=>[],addEventListener:(type,fn)=>handlers.set(id+':'+type,fn),focus(){doc.activeElement=this;},showModal(){this.open=true;},close(){this.open=false;},closest:()=>null});
 const root=element('app'),drawer=element('drawer'),doc={activeElement:null,hidden:false,documentElement:{classList:{toggle(){}}},getElementById:id=>nodes.get(id)??null,addEventListener:(type,fn)=>handlers.set('document:'+type,fn)};
 for(const id of ['app','drawer','announcement','toast','workspace','evidence-workspace','evidence-frame','evidence-status','evidence-heading','evidence-return','evidence-retry'])nodes.set(id,id==='app'?root:id==='drawer'?drawer:element(id));
 const cropSurface=element('photo-wrap'),cropFrame=element('free-crop-frame'),cropLabel=element('crop-label');
 if(audit){
  let markup='',previewFrame=false;
  Object.defineProperty(root,'innerHTML',{get:()=>markup,set(value){markup=value;previewFrame=false;cropLabel.textContent=value.match(/class="crop-frame-label">([^<]*)/)?.[1]||'';}});
  cropSurface.getBoundingClientRect=()=>({left:0,top:0,width,height});cropSurface.setPointerCapture=()=>{};
  cropSurface.insertAdjacentHTML=()=>{previewFrame=true;cropLabel.textContent='DRAFT · NO PREDICTION';};
  cropFrame.closest=selector=>selector==='.free-crop-frame'?cropFrame:null;
  cropFrame.querySelector=selector=>selector==='.crop-frame-label'?cropLabel:null;
  cropFrame.setAttribute=(key,value)=>{cropFrame[key]=value;};
  nodes.set('photo-wrap',cropSurface);nodes.set('free-crop-frame',cropFrame);
  doc.getElementById=id=>id==='free-crop-frame'&&!previewFrame&&!root.innerHTML.includes('id="free-crop-frame"')?null:nodes.get(id)??null;
 }
 const frameMessages=[],frameWindow={postMessage:(message,origin)=>frameMessages.push({message,origin})};nodes.get('evidence-frame').contentWindow=frameWindow;
 const statusNodes={h2:element('status-heading'),p:element('status-copy')};nodes.get('evidence-status').querySelector=tag=>statusNodes[tag];
 const tenStage=element('ten-stage');
 const tenNodes=new Map();
 nodes.get('workspace').querySelector=selector=>selector==='.tv-stage'?tenStage:selector.startsWith('[data-ten-')?(tenNodes.has(selector)?tenNodes.get(selector):(tenNodes.set(selector,element(selector)),tenNodes.get(selector))):null;
 const original={};for(const key of ['document','window','Image','requestAnimationFrame','matchMedia','fetch','CSS'])original[key]=globalThis[key];
 const requests=[];
 function demo(id,hash,w,h,top,task='tomato',arm='B'){
  const p=task==='flowers'?Array.from({length:102},(_,i)=>i===top?.8:.2/101):top===0?[.7,.2,.1]:[.1,.8,.1],png=Buffer.alloc(128);png.set([137,80,78,71,13,10,26,10]);png.write('IHDR',12);png.writeUInt32BE(224,16);png.writeUInt32BE(224,20);
  return {schema:'leaflab_demo_prediction_v1',origin:'live_inference',task_id:task,request_id:id,input:{sha256:hash,width:w,height:h},model:task==='flowers'?MODEL_PINS[arm]:MODEL_PINS.tomato,prediction:{class_id:top,label:task==='flowers'?'class_'+top:['early_blight','late_blight','leaf_mold'][top],display_name:task==='flowers'?'Generated class '+top:['Early blight','Late blight','Leaf mold'][top],probabilities:p},runtime:{device:'cpu',dtype:'float32',threads:2,python:'generated',torch:'generated'},execution:{student_forward_calls:1,teacher_forward_calls:0,controller_calls:0},timing:{total_seconds:0},limitations:['Generated test only.'],uncertainty:{status:'not_calibrated',score_semantics:'uncalibrated_closed_set'},branches:{overview_probabilities:p,detail_probabilities:p,overview_logits:p.map(Math.log),detail_logits:p.map(Math.log),unavailable_reason:null},views:Array.from({length:10},(_,i)=>{const r=Math.floor((i-1)/3),c=(i-1)%3;return {id:id+':'+i,index:i,kind:i===0?'overview':'detail',origin:'live_preprocessing',width:224,height:224,mime:'image/png',rgb_sha256:'d'.repeat(64),data_base64:png.toString('base64'),bounds:i===0?[0,0,w,h]:[Math.floor(c*w/4),Math.floor(r*h/4),Math.ceil((c+2)*w/4),Math.ceil((r+2)*h/4)]};})};
 }
 for(const entry of data.flowers.cases)entry.models={A:demo('generated-saved',sha,width,height,2,'flowers','A'),B:demo('generated-saved',sha,width,height,76,'flowers','B')};
 const displayValues=new Map(),displayStorage={getItem:key=>displayValues.get(key)??null,setItem:(key,value)=>displayValues.set(key,value)};
 const makeWindow=()=>{const value={LEAFLAB_DATA:data,location:{origin:'http://127.0.0.1:12345',pathname:'/demo-presenter/'},sessionStorage:displayStorage,addEventListener:(type,fn)=>handlers.set('window:'+type,fn)};value.top=value;return value;};
 globalThis.document=doc;globalThis.window=makeWindow();globalThis.matchMedia=()=>({matches:false});globalThis.requestAnimationFrame=()=>1;globalThis.CSS={escape:value=>String(value)};
 let decodedImages=0;
 globalThis.Image=class{constructor(){decodedImages++;this.naturalWidth=width;this.naturalHeight=height;}set src(value){queueMicrotask(()=>this.onload());}};
 globalThis.fetch=async(path,options={})=>{
  requests.push({path,method:options.method??'GET',body:options.body});
  if(path==='assets/generated.jpg')return new Response(bytes,{headers:{'Content-Type':'image/jpeg'}});
  if(path==='/api/demo/readiness')return Response.json({schema:'leaflab_demo_readiness_v1',default_task_id:'tomato',tasks:[{task_id:'tomato',model_id:MODEL_PINS.tomato.id,class_count:3,ready:true,status:'available_unverified',reason:'Generated metadata'}]});
  if(path==='/api/demo/flower-guides/readiness')return Response.json({schema:'leaflab_flower_guide_readiness_v1',ready:true,reason:'Generated metadata',models:{A:MODEL_PINS.A,B:MODEL_PINS.B}});
  if(path==='/api/demo/flower-guides'){const body=JSON.parse(options.body),id=body.command_id;return Response.json({id,task_id:'flowers',status:'completed',result:{schema:'leaflab_flower_guide_v1',origin:'live_inference',task_id:'flowers',request_id:id,input:{sha256:sha,width,height},models:{A:demo(id,sha,width,height,2,'flowers','A'),B:demo(id,sha,width,height,76,'flowers','B')},execution:{student_forward_calls:2,teacher_forward_calls:0,controller_calls:0}}});}
  assert.equal(path,'/api/demo/tomato-experiments');const body=JSON.parse(options.body),region=body.region,crop=region!==null,raw=crop?Buffer.from('generated crop bytes'):bytes,hash=createHash('sha256').update(raw).digest('hex'),w=crop?region[2]-region[0]:width,h=crop?region[3]-region[1]:height;
  return Response.json({id:body.command_id,task_id:'tomato',status:'completed',result:{schema:'leaflab_tomato_experiment_v1',origin:'live_inference',request_id:body.command_id,original:{sha256:sha,width,height},region,input:{sha256:hash,width:w,height:h,mime:crop?'image/png':'image/jpeg',data_base64:raw.toString('base64')},demo_result:demo(body.command_id,hash,w,h,crop?1:0)}});
 };
 const click=(action,value)=>handlers.get('app:click')({target:{closest:()=>({dataset:{action,value}})}});
 const until=async condition=>{for(let i=0;i<100;i++){if(condition())return;await new Promise(resolve=>setTimeout(resolve,2));}assert.fail('Generated controller did not settle');};
 try{
  await import('../app.js?generated-controller-'+(++controllerRun));await until(()=>root.innerHTML.includes('generated.jpg')&&!root.innerHTML.includes('Reading candidate'));
  if(audit){await audit({click,handlers,nodes,root,doc,requests,until,width,height,cropSurface,cropFrame,cropLabel});return;}
  assert.match(root.innerHTML,/data-focus="receipt"/,'The receipt trigger needs a stable identity across asynchronous renders');
  const initialContext=window.LEAFLAB_WORKBENCH.getState().context;
  assert.equal(initialContext.mode,'native');assert.equal(initialContext.execution,'idle');assert.equal(initialContext.source.sourceHash,sha);assert.equal(initialContext.models.length,1);assert.equal(initialContext.models[0].id,MODEL_PINS.tomato.id);
  assert.equal(initialContext.nextAction?.phase,'ready');assert.equal(initialContext.nextAction.action.id,'tomato-whole');assert.ok(Object.isFrozen(initialContext.nextAction));
  assert.deepEqual(window.LEAFLAB_WORKBENCH.getState().context.nextAction,initialContext.nextAction);
  assert.ok(!JSON.stringify(initialContext).includes(encoded),'read-only execution context must not copy encoded image/result payloads');
  assert.equal(requests.filter(r=>r.method==='POST').length,0);assert.equal(window.LEAFLAB_WORKBENCH.getState().replay,false);
  click('drawer','receipt');assert.ok(drawer.innerHTML.includes('No completed experiment'));assert.equal(drawer.innerHTML.includes('Early blight'),false);assert.ok(drawer.innerHTML.includes('data-action="export"'));click('close');
  nodes.get('toast').hidden=false;nodes.get('toast').textContent='Previous unresolved native request';
  await click('run-original');await until(()=>root.innerHTML.includes('Pinned whole photograph'));assert.equal(nodes.get('toast').hidden,true,'Successful completion clears an obsolete interruption toast');assert.equal(requests.filter(r=>r.method==='POST').length,1);assert.equal(JSON.parse(requests.find(r=>r.method==='POST').body).region,null);
  const wholeGuide=window.LEAFLAB_WORKBENCH.getState().context.nextAction;assert.equal(wholeGuide.phase,'edit');assert.equal(wholeGuide.action.id,'tomato-draw');assert.notEqual(wholeGuide.stamp,initialContext.nextAction.stamp);
  click('drawer','receipt');assert.match(drawer.innerHTML,/completed local cpu inference/i);assert.ok(drawer.innerHTML.includes('data-action="export"'));click('close');
  click('center-crop');assert.deepEqual(window.LEAFLAB_WORKBENCH.getState().draft,[207,125,621,375]);assert.equal(window.LEAFLAB_WORKBENCH.getState().context.nextAction.action.id,'tomato-crop');await click('run-crop');await until(()=>root.innerHTML.includes('0.8000'));assert.equal(requests.filter(r=>r.method==='POST').length,2);assert.ok(root.innerHTML.includes('data:image/png;base64,'));
  assert.deepEqual(window.LEAFLAB_WORKBENCH.getState().context.nextAction.action,{kind:'tool',id:'duel',label:'Continue to Flowers'});
  assert.ok(root.innerHTML.includes('data-action="journey-flowers"'),'The completed crop should lead into the Flowers experiment');
  assert.equal((root.innerHTML.match(/class="insight"/g)||[]).length,0,'The handoff replaces a repeated insight rather than squeezing the actual scores');
  const held=window.LEAFLAB_WORKBENCH.getState().native.requestId;
  click('replay');assert.equal(window.LEAFLAB_WORKBENCH.getState().context.nextAction.phase,'inspect');assert.equal(window.LEAFLAB_WORKBENCH.getState().context.nextAction.action.id,'tomato-native');await click('native-mode');assert.deepEqual(window.LEAFLAB_WORKBENCH.getState().draft,[207,125,621,375],'Returning to real controls must retain the existing native draft');assert.equal(window.LEAFLAB_WORKBENCH.getState().native.requestId,held);
  click('tool','surroundings');assert.equal(window.LEAFLAB_WORKBENCH.getState().evidencePath,'/tomato/light-table?tool=surroundings');
  const acknowledge=(type,path)=>handlers.get('window:message')({source:frameWindow,origin:window.location.origin,data:{type,path}});
  acknowledge('leaflab:evidence-ready','/tomato/light-table?tool=surroundings');
  assert.equal(nodes.get('evidence-status').hidden,true);
  await click('image-return');
  click('tool','surroundings');
  assert.equal(nodes.get('evidence-status').hidden,true,'Reopening the same mounted evidence page must not wait for another route change');
  assert.equal(nodes.get('evidence-frame').hidden,false);
  click('motion');assert.ok(frameMessages.some(({message})=>message.type==='leaflab:evidence-motion'&&message.reduced===true),'Motion preference must reach the mounted evidence reader');
  click('tool','tomato-outcomes');assert.equal(window.LEAFLAB_WORKBENCH.getState().evidencePath,'/tomato/chapters/application-comparison/outcomes');
  acknowledge('leaflab:evidence-route','/tomato/chapters/application-comparison/outcomes');
  click('image-return');await until(()=>!window.LEAFLAB_WORKBENCH.getState().evidencePath);
  assert.equal(window.LEAFLAB_WORKBENCH.getState().native.requestId,held,'Research return must retain the same completed crop');
  assert.deepEqual(window.LEAFLAB_WORKBENCH.getState().draft,[207,125,621,375]);
  assert.equal(requests.filter(r=>r.method==='POST').length,2,'Tool selection cannot run or replay a native job');
  await click('journey-flowers');await until(()=>root.innerHTML.includes('Compare students · actual CPU run'));click('drawer','pixels');assert.ok(drawer.innerHTML.includes('No current Flowers capture receipt'));click('close');
  await click('compare');await until(()=>window.LEAFLAB_WORKBENCH.getState().native?.task==='flowers'&&!window.LEAFLAB_WORKBENCH.getState().busy);click('drawer','pixels');assert.ok(drawer.innerHTML.includes('Actual Flowers input receipt'));assert.ok(drawer.innerHTML.includes(window.LEAFLAB_WORKBENCH.getState().native.requestId));assert.equal((drawer.innerHTML.match(/data:image\/png;base64,/g)??[]).length,10);assert.equal(drawer.innerHTML.includes('separate historical B17 input'),false);click('close');
  await click('task','tomato');
  await click('ten-view');
  await until(()=>window.LEAFLAB_WORKBENCH.getState().task==='flowers'&&window.LEAFLAB_WORKBENCH.getState().tenView);
  assert.equal(requests.filter(r=>r.method==='POST').length,3,'Resuming a completed branch from Tomato cannot submit');
  const keydown=key=>handlers.get('document:keydown')({key,repeat:false,target:{closest:()=>null},preventDefault(){}});
  keydown('2');assert.equal(window.LEAFLAB_WORKBENCH.getState().flower,0,'Branch number keys cannot silently select another photograph');
  assert.equal(window.LEAFLAB_WORKBENCH.getState().tenView.mode,'detail');
  keydown('t');await until(()=>window.LEAFLAB_WORKBENCH.getState().task==='tomato');
  assert.equal(window.LEAFLAB_WORKBENCH.getState().tenView,null,'Keyboard task changes follow the same close policy as clicks');
  await click('task','flowers');
  handlers.get('app:change')({target:{id:'experiment-file',files:[new File(['generated own input'],'own-only.png',{type:'image/png'})]}});await until(()=>root.innerHTML.includes('own-only.png')&&!root.innerHTML.includes('Reading candidate'));
  const beforeRepeatedUpload=decodedImages;
  handlers.get('app:change')({target:{id:'experiment-file',files:[new File(['generated own input'],'own-repeat.png',{type:'image/png'})]}});await until(()=>root.innerHTML.includes('own-repeat.png')&&!root.innerHTML.includes('Reading candidate'));
  assert.equal(decodedImages,beforeRepeatedUpload+1,'Upload previews are one-shot dimension reads, not retained decoded-image promises');
  const owned=window.LEAFLAB_WORKBENCH.getState().context.source;click('replay');await click('native-mode');
  assert.equal(window.LEAFLAB_WORKBENCH.getState().context.source.sourceHash,owned.sourceHash);assert.equal(window.LEAFLAB_WORKBENCH.getState().context.source.title,'own-repeat.png');assert.equal(requests.filter(r=>r.method==='POST').length,3);
  click('drawer','pixels');assert.ok(drawer.innerHTML.includes('No current Flowers capture receipt'));assert.equal((drawer.innerHTML.match(/data:image\/png;base64,/g)??[]).length,0);click('close');click('drawer','teaching');assert.ok(drawer.innerHTML.includes('A different lesson, earlier in training'));assert.ok(drawer.innerHTML.includes('separate historical B17 input'));click('close');assert.equal(requests.filter(r=>r.method==='POST').length,3);
  await click('task','tomato');await until(()=>root.innerHTML.includes('Pinned whole photograph'));assert.deepEqual(window.LEAFLAB_WORKBENCH.getState().draft,[207,125,621,375]);assert.equal(requests.filter(r=>r.method==='POST').length,3);
  click('replay');assert.equal(window.LEAFLAB_WORKBENCH.getState().replay,true);assert.equal(requests.filter(r=>r.method==='POST').length,3);await new Promise(resolve=>setImmediate(resolve));
  await click('task','flowers');click('replay');await click('compare');await click('task','tomato');
  await click('ten-view');
  await until(()=>window.LEAFLAB_WORKBENCH.getState().task==='flowers'&&window.LEAFLAB_WORKBENCH.getState().tenView);
  assert.equal(window.LEAFLAB_WORKBENCH.getState().replay,true,'Resuming saved branches preserves explicit Flowers replay');
  assert.equal(requests.filter(r=>r.method==='POST').length,3);
  await new Promise(resolve=>setImmediate(resolve));
  await click('task','tomato');await click('native-mode');
  for(const [index,name]of ['left','top','right','bottom'].entries())nodes.set('crop-'+name,{value:String([190,110,600,360][index])});
  click('apply-bounds');const beforeReturn=window.LEAFLAB_WORKBENCH.getState();assert.deepEqual(beforeReturn.draft,[190,110,600,360]);assert.equal(beforeReturn.context.result.current,false);
  assert.equal(beforeReturn.context.nextAction.phase,'ready');assert.equal(beforeReturn.context.nextAction.action.id,'tomato-crop');
  window.LEAFLAB_WORKBENCH.preserveDisplaySession();assert.ok(displayValues.size===1);
  const sourceReads=requests.filter(r=>r.path==='assets/generated.jpg').length;globalThis.window=makeWindow();
  await import('../app.js?generated-native-document-return');
  // A restored page still checks local availability asynchronously. Keep the
  // generated document alive until those read-only startup callbacks settle.
  await until(()=>!window.LEAFLAB_WORKBENCH.getState().context.checking);
  await new Promise(resolve=>setImmediate(resolve));
  const afterReturn=window.LEAFLAB_WORKBENCH.getState();assert.deepEqual(afterReturn.draft,[190,110,600,360]);assert.equal(afterReturn.context.source.sourceHash,beforeReturn.context.source.sourceHash);assert.equal(afterReturn.context.result.requestId,beforeReturn.context.result.requestId);assert.equal(afterReturn.context.result.current,false);assert.equal(afterReturn.replay,false);
  assert.equal(requests.filter(r=>r.method==='POST').length,3,'Document return must restore, never infer again');assert.equal(requests.filter(r=>r.path==='assets/generated.jpg').length,sourceReads,'Restore must not replace the retained candidate with a supplied fallback');
 }finally{for(const [key,value]of Object.entries(original)){if(value===undefined)delete globalThis[key];else globalThis[key]=value;}}
}

test('public controller prepares without POST, runs explicit original/crop, and preserves the draft across task returns',()=>withController());

test('invalid coordinate replacement preserves the accepted crop and current result without a request',()=>withController(async({click,nodes,requests})=>{
 await click('run-original');click('center-crop');await click('run-crop');
 const before=window.LEAFLAB_WORKBENCH.getState(),posts=requests.filter(row=>row.method==='POST').length;
 assert.equal(before.context.result.current,true);
 for(const values of [['',125,621,375],[207,125,208,126],[-1,125,621,375],[207,125,900,375]]){
  for(const [i,name]of ['left','top','right','bottom'].entries())nodes.set('crop-'+name,{value:String(values[i])});
  click('apply-bounds');
  assert.deepEqual(window.LEAFLAB_WORKBENCH.getState().draft,before.draft,'Rejected coordinates must not delete the existing crop');
  assert.equal(window.LEAFLAB_WORKBENCH.getState().context.result.current,true);
  assert.equal(window.LEAFLAB_WORKBENCH.getState().context.result.requestId,before.context.result.requestId);
 }
 assert.equal(requests.filter(row=>row.method==='POST').length,posts);
}));

test('cancelled and undersized pointer edits preserve the accepted crop and completed binding',()=>withController(async({click,handlers,cropSurface})=>{
 await click('run-original');click('center-crop');await click('run-crop');
 const before=window.LEAFLAB_WORKBENCH.getState();
 for(const end of ['pointercancel','pointerup']){
  const event={button:0,pointerId:7,clientX:10,clientY:10,target:cropSurface,preventDefault(){}};
  handlers.get('photo-wrap:pointerdown')(event);
  handlers.get('photo-wrap:pointermove')({...event,clientX:20,clientY:20});
  handlers.get('photo-wrap:'+end)(event);
  const after=window.LEAFLAB_WORKBENCH.getState();
  assert.deepEqual(after.draft,before.draft,end+' must not discard the prior valid rectangle');
  assert.equal(after.context.result.current,true);assert.equal(after.context.result.requestId,before.context.result.requestId);
 }
}));

test('pointer movement previews an unscored draft, commits only on release, and retains the old result',()=>withController(async({click,handlers,cropFrame,cropLabel,requests,root})=>{
 await click('run-original');click('center-crop');await click('run-crop');
 const before=window.LEAFLAB_WORKBENCH.getState(),posts=requests.filter(row=>row.method==='POST').length;
 const event={button:0,pointerId:8,clientX:300,clientY:200,target:cropFrame,preventDefault(){}};
 handlers.get('photo-wrap:pointerdown')(event);
 handlers.get('photo-wrap:pointermove')({...event,clientX:320,clientY:210});
 assert.deepEqual(window.LEAFLAB_WORKBENCH.getState().draft,before.draft,'Only a finished gesture commits new bounds');
 assert.match(cropLabel.textContent,/draft.*no prediction/i);assert.doesNotMatch(cropLabel.textContent,/completed/i);
 assert.equal(window.LEAFLAB_WORKBENCH.getState().context.nextAction.phase,'waiting');
 await click('run-crop');assert.equal(requests.filter(row=>row.method==='POST').length,posts,'An unfinished gesture cannot submit');
 handlers.get('photo-wrap:pointerup')({...event,clientX:320,clientY:210});
 const after=window.LEAFLAB_WORKBENCH.getState();
 assert.deepEqual(after.draft,[227,135,641,385]);assert.equal(after.context.result.current,false);
 assert.equal(after.context.result.requestId,before.context.result.requestId);
 assert.match(root.innerHTML,/Previous completed crop · not this draft/);
 assert.equal(requests.filter(row=>row.method==='POST').length,posts);
}));

test('Shift and Alt keyboard edits change only the intended bounds and never submit the draft',()=>withController(async({click,handlers,requests})=>{
 await click('run-original');click('center-crop');await click('run-crop');
 const before=window.LEAFLAB_WORKBENCH.getState(),posts=requests.filter(row=>row.method==='POST').length;
 const event={key:'ArrowRight',shiftKey:true,altKey:true,preventDefault(){},stopPropagation(){}};
 handlers.get('free-crop-frame:keydown')(event);
 assert.deepEqual(window.LEAFLAB_WORKBENCH.getState().draft,[207,125,631,375]);
 handlers.get('free-crop-frame:keydown')({...event,key:'ArrowDown',altKey:false});
 const after=window.LEAFLAB_WORKBENCH.getState();
 assert.deepEqual(after.draft,[207,135,631,385]);assert.equal(after.context.result.current,false);
 assert.equal(after.context.result.requestId,before.context.result.requestId);
 assert.equal(requests.filter(row=>row.method==='POST').length,posts);
}));

for(const edit of ['same coordinates','reset to same crop','click without moving','clamped keyboard move','same preset'])test(edit+' preserves current completion when the pixels did not change',()=>withController(async({click,handlers,nodes,cropFrame,requests,until})=>{
 await click('run-original');click('center-crop');
 if(edit==='clamped keyboard move'){
  for(const [i,name]of ['left','top','right','bottom'].entries())nodes.set('crop-'+name,{value:String([0,0,400,300][i])});
  click('apply-bounds');
 }
 if(edit==='same preset'){await click('view','1');await until(()=>!window.LEAFLAB_WORKBENCH.getState().context.checking);}
 await click('run-crop');
 const before=window.LEAFLAB_WORKBENCH.getState(),posts=requests.filter(row=>row.method==='POST').length;
 if(edit==='same coordinates'){
  for(const [i,name]of ['left','top','right','bottom'].entries())nodes.set('crop-'+name,{value:String(before.draft[i])});
  click('apply-bounds');
 }
 if(edit==='reset to same crop')click('center-crop');
 if(edit==='click without moving'){
  const event={button:0,pointerId:9,clientX:300,clientY:200,target:cropFrame,preventDefault(){}};
  handlers.get('photo-wrap:pointerdown')(event);handlers.get('photo-wrap:pointerup')(event);
 }
 if(edit==='clamped keyboard move')handlers.get('free-crop-frame:keydown')({key:'ArrowLeft',preventDefault(){},stopPropagation(){}});
 if(edit==='same preset'){await click('view','1');await until(()=>!window.LEAFLAB_WORKBENCH.getState().context.checking);}
 const after=window.LEAFLAB_WORKBENCH.getState();
 assert.deepEqual(after.draft,before.draft);
 assert.equal(after.context.result.current,true,'Identical bounds are not a new unscored input');
 assert.equal(after.context.result.requestId,before.context.result.requestId);
 assert.equal(requests.filter(row=>row.method==='POST').length,posts);
}));
