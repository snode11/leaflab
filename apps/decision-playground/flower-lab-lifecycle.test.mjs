import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import * as model from './flower-lab-model.mjs';
import * as view from './flower-lab-view.mjs';
import * as paint from './workshop-paint-model.mjs';
import * as workshop from './workshop-model.mjs';
import * as picker from './workshop-picker.mjs';
import {modelDraft} from './flower-lab-editor.mjs';
import * as tiles from './workshop-tiles-model.mjs';
import {createClient, MODEL_PINS} from './flower-lab-service.mjs';
import {capacityLabel} from './workshop-capacity.mjs';

// Execute the actual page functions, replacing only browser/device boundaries.
// There is no browser, external fetch, model request or private-image fixture.
const pageCode = readFileSync(new URL('./flower-lab.mjs', import.meta.url), 'utf8')
  .replace(/^import .*;\n/gm, '')
  .replace(/\ninitialize\(\);\s*$/, '');

function source(id, hash) {
  return {id, title:id, origin:{kind:'reviewed', split:'test'}, reference:null,
    image:{sha256:hash.repeat(64), width:667, height:500, mime:'image/jpeg',
      url:`/workshop/source-images/${id}`}};
}

function receipt(photo, id, kind, winner=1) {
  const bounds = kind === 'crop' ? [0,0,100,100] : null;
  const [width,height] = bounds ? [100,100] : [667,500];
  const probabilities = Array(102).fill(0); probabilities[winner] = 1;
  return {id:id.repeat(32), request:{case_id:photo.id, kind, bounds},
    source_sha256:photo.image.sha256, input_sha256:'b'.repeat(64),
    rgb_sha256:'c'.repeat(64), dimensions:[width,height], status:'completed',
    input_mime:'image/png', result:{task_id:'flowers', request_id:id.repeat(32),
      input:{sha256:'b'.repeat(64), width, height},
      execution:{teacher_forward_calls:0, student_forward_calls:2},
      models:Object.fromEntries(['A','B'].map(arm => [arm, {
        model:MODEL_PINS[arm], prediction:{class_id:winner, probabilities:[...probabilities]},
        branches:{overview_probabilities:[...probabilities], detail_probabilities:[...probabilities]},
        views:Array.from({length:10}, (_,index) => ({index, rgb_sha256:String(index).repeat(64),
          bounds:[0,0,width,height], width:224, height:224, mime:'image/png', data_base64:'YWJj'}))
      }]))}};
}

function element() {
  const attributes = new Map();
  return {textContent:'', innerHTML:'', hidden:true, disabled:false, dataset:{},scrolls:[],focuses:[],clicks:0,
    style:{setProperty(){}}, classList:{add(){}, remove(){}, toggle(){}},
    querySelectorAll:()=>[], click(){this.clicks++;}, focus(options){this.focuses.push(options);}, close(){}, scrollIntoView(options){this.scrolls.push(options);},
    setAttribute(name,value){attributes.set(name,String(value));this[name]=String(value);},
    getAttribute(name){return attributes.get(name) ?? this[name] ?? null;},
    removeAttribute(name){attributes.delete(name);delete this[name];},
    naturalWidth:667,naturalHeight:500,decode:async()=>{}};
}

function harness({failControl=false, failImageDecode=false,failSourceId=null,studyResponse=null,uploadSource=null,uploadDecode=async()=>({width:667,height:500,dispose(){}}),uploadError=null,receiptGate=null,stateRows=rows=>rows}={}) {
  const nodes = new Map(), stored = new Map(), requests = [], editorDraws=[], editorTransactions=[];
  let activeElement=null;
  const focusable=()=>{
    const el=element(),focus=el.focus;
    el.focus=function(options){if(!this.disabled){focus.call(this,options);activeElement=this;}};
    return el;
  };
  const node = selector => {
    if (!nodes.has(selector)) nodes.set(selector, focusable());
    return nodes.get(selector);
  };
  const batch=node('#experiment-results'),batchEvents=new Map();let batchHTML='',batchList=null,batchButtons=[];
  batch.addEventListener=(name,listener)=>batchEvents.set(name,listener);
  batch.contains=el=>el===batch||Boolean(el&&el===batchList)||batchButtons.includes(el);
  batch.querySelectorAll=selector=>batchButtons.filter(button=>selector.split(',').some(s=>button.closest(s)));
  batch.querySelector=selector=>selector==='.batch-grid'?batchList:batch.querySelectorAll(selector)[0]??null;
  Object.defineProperty(batch,'innerHTML',{get:()=>batchHTML,set(html){
    if(activeElement&&activeElement!==batch&&batch.contains(activeElement))activeElement=null;
    batchHTML=html;batchList=html.includes('class="batch-grid"')?Object.assign(focusable(),{
      scrollLeft:0,clientWidth:300,clientLeft:0,getBoundingClientRect:()=>({left:44,right:344})
    }):null;
    const list=batchList;
    batchButtons=[...html.matchAll(/<button\b[^>]*>/g)].map(([tag],index)=>{
      const button=focusable();button.id=tag.match(/\bid="([^"]+)"/)?.[1];
      button.dataset.batchRecord=tag.match(/\bdata-batch-record="([^"]+)"/)?.[1];
      button.disabled=/\sdisabled(?:\s|>)/.test(tag);
      button.closest=selector=>(selector==='#batch-back'&&button.id==='batch-back'||selector==='[data-batch-record]'&&button.dataset.batchRecord)?button:null;
      button.getBoundingClientRect=()=>{const left=44+(index-1)*150-list.scrollLeft;return {left,right:left+144};};
      return button;
    });
  }});
  const photo = source('flowers-74','a'), nextPhoto = source('flowers-4','f');
  const original = receipt(photo,'1','original'), edited = receipt(photo,'2','crop',2);
  const control = receipt(photo,'3','control'), rows = [original,edited,control];
  const storage = {getItem:key=>stored.get(key)||null, setItem:(key,value)=>stored.set(key,value)};
  const server = {cases:[photo,nextPhoto], rows, remaining:25, ready:{ready:true}};
  const disposed = {old:0, next:0};
  const browserLocation={port:'test-only',hash:'',pathname:'/flower-lab',search:''},historyCalls=[];
  const browserHistory={replaceState(state,title,url){historyCalls.push(url);browserLocation.hash='';}};
  const windowEvents=new Map(),browserWindow={scrollY:0,
    addEventListener(name,listener){if(!windowEvents.has(name))windowEvents.set(name,new Set());windowEvents.get(name).add(listener);},
    removeEventListener(name,listener){windowEvents.get(name)?.delete(listener);}};
  let client, editorOptions;
  const context = {
    ...model, ...view, ...paint, ...workshop, ...picker, ...tiles, esc:workshop.escape, modelDraft, capacityLabel,
    uploadPayload:file=>picker.uploadPayload(file,{decode:uploadDecode}),
    createClient(options) {
      client = createClient({...options, storage, pause:async()=>{},
        fetcher:async(path,options={})=>{
          requests.push({path, method:options.method||'GET',body:options.body});
          if (path === '/presenter/data/demo-data.json') return {ok:true,json:async()=>({flowers:{classNames:Array.from({length:102},(_,i)=>'class '+i)}})};
          if (path === '/study-lens.json' && studyResponse) return {ok:true,json:studyResponse};
          if (path === '/workshop/state') return {ok:true, json:async()=>({...server,rows:stateRows(server.rows)})};
          if (path === '/workshop/sources' && uploadError) throw new Error(uploadError);
          if (path === '/workshop/sources' && uploadSource) {server.cases.push(uploadSource);return {ok:true,json:async()=>structuredClone(uploadSource)};}
          if (path === '/workshop/jobs/'+control.id && failControl) {
            throw new Error('Simulated control-read failure');
          }
          const row = rows.find(row=>path==='/workshop/jobs/'+row.id);
          if (!row) throw new Error('Unexpected test request: '+path);
          if(receiptGate)await receiptGate(row);
          return {ok:true, json:async()=>structuredClone(row)};
        }});
      return client;
    },
    createEditor:options=>{editorOptions=options;return {render(){editorDraws.push(1);}, resetHistory(){},edit(change){editorTransactions.push(1);change(options.getDraft());}};},
    loadSourcePhoto:async incoming=>{if(incoming.id===failSourceId)throw new Error('Source photograph hash does not match.');return {url:'blob:new', sha256:incoming.image.sha256,
      width:667, height:500, dispose(){disposed.next++;}};},
    document:{querySelector:node, querySelectorAll:()=>[], get activeElement(){return activeElement??this.body;},
      body:{classList:{toggle(){}}, dataset:{}}, addEventListener(){}},
    window:browserWindow, location:browserLocation,history:browserHistory,
    matchMedia:()=>({matches:false}), sessionStorage:storage,
    setTimeout, clearTimeout, requestAnimationFrame:fn=>fn(),
    fetch:async path=>{assert.equal(path,'/workshop');requests.push({path,method:'GET'});return {ok:true};}
  };
  vm.createContext(context);
  vm.runInContext(pageCode+'\nglobalThis.review={state,client,openRecord,choose,blank,renderResult,update,run,setMode,showDraft,restoreDraft,initialize,playNext};',context);
  const review = context.review;
  client.server = server; client.records.set(original.id,original);
  Object.assign(review.state,{source:photo, draft:review.blank(photo), selected:original.id,
    loading:false, names:Array.from({length:102},(_,i)=>'class '+i), classId:1, view:4,
    photo:{url:'blob:old',sha256:photo.image.sha256,width:667,height:500,dispose(){disposed.old++;}}});
  const image = node('#source-photo'); image.src = 'blob:old';
  image.decode = async()=>{
    if (failImageDecode && image.src === 'blob:new') throw new Error('Simulated image.decode failure');
  };
  review.renderResult();
  return {...review, node, photo, nextPhoto, original, edited, control, disposed, requests, editorOptions, editorDraws,editorTransactions,stored,browserWindow,browserLocation,historyCalls,get activeElement(){return context.document.activeElement;},
    batchEvent:name=>batchEvents.get(name)?.({type:name}),windowEvent:name=>Promise.all([...windowEvents.get(name)||[]].map(listener=>listener({type:name})))};
}

const uploadFile=(type='image/png')=>({name:type==='image/png'?'my flower.png':'my flower.jpg',type,size:4,arrayBuffer:async()=>Uint8Array.of(1,2,3,4).buffer});
const uploadedPhoto=type=>({...source('upload-synthetic','e'),origin:{kind:'upload',split:null,scope:'Local upload; label unknown'},image:{...source('upload-synthetic','e').image,mime:type,bytes:4}});

test('tool questions follow the draft while result interpretation stays with the completed input, without running models',async()=>{
 const h=harness();await h.openRecord(h.edited.id);
 const recorded=h.node('#response-meaning').innerHTML;
 assert.match(recorded,/same category/i);
 h.setMode('zoom');
 assert.match(h.node('#experiment-purpose').textContent,/tighter framing/);
 assert.equal(h.node('#response-meaning').innerHTML,recorded);
 assert.equal(h.state.selected,h.edited.id);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
 h.node('#show-saved').onclick();
 assert.match(h.node('#experiment-purpose').textContent,/different window/);
 assert.doesNotMatch(h.node('#experiment-purpose').textContent,/tighter framing/);
});

test('clicking the rendered Load action cannot dispatch Run when refresh loses a saved input',async()=>{
 const h=harness({stateRows:rows=>rows.filter(row=>row.request.kind!=='control')});
 assert.equal(h.node('#run').textContent,'Load saved result');
 await h.node('#run').onclick();
 assert.equal(h.requests.some(r=>r.method==='POST'),false,'The rendered Load action must stay read-only');
 assert.match(h.node('#run-status').textContent,/saved.*unavailable or changed.*no model/i);
 assert.equal(h.node('#run').textContent,'Run A17 + B17');
 assert.equal(h.state.selected,h.original.id);
});

test('a stale rendered Load is not reinterpreted as Run before dispatch',async()=>{
 const h=harness();
 assert.equal(h.node('#run').textContent,'Load saved result');
 h.client.server={...h.client.server,rows:h.client.server.rows.filter(row=>row.request.kind!=='control')};
 await h.node('#run').onclick();
 assert.deepEqual(h.requests,[]);
 assert.match(h.node('#run-status').textContent,/no model was requested/i);
 assert.equal(h.node('#run').textContent,'Run A17 + B17');
});

test('Upload photo is visible beside Change photo and reuses the sole JPEG/PNG input',()=>{
 const html=readFileSync(new URL('./flower-lab.html',import.meta.url),'utf8'),beforeDialog=html.split('<dialog')[0];
 assert.match(beforeDialog,/<div class="photo-actions">\s*<button id="choose-photo">Change photo[\s\S]*?<button id="upload-photo"[^>]*>Upload photo/);
 assert.match(beforeDialog,/<input id="upload-file" type="file" accept="image\/jpeg,image\/png" hidden>/);
 assert.equal((html.match(/id="upload-file"/g)||[]).length,1);
 assert.match(html,/<button id="own-photo">Open your photo/);
 const css=readFileSync(new URL('./flower-lab.css',import.meta.url),'utf8');
 assert.match(css,/\.photo-actions\s*\{[^}]*display:flex[^}]*flex-wrap:wrap/);
});

test('both upload actions open the same file picker without changing source or running a model',()=>{
 const h=harness(),before=structuredClone(h.state.draft),count=h.requests.length;
 for(const action of ['#upload-photo','#own-photo']){assert.equal(typeof h.node(action).onclick,'function');h.node(action).onclick();}
 assert.equal(h.node('#upload-file').clicks,2);
 assert.equal(h.state.source,h.photo);assert.equal(h.state.selected,h.original.id);
 assert.deepEqual(structuredClone(h.state.draft),before);assert.equal(h.requests.length,count);
});

test('both upload actions and file changes are guarded during busy or pending work',async()=>{
 for(const lock of ['busy','pending','loading','reading','gesture']){
  const h=harness();if(lock==='busy')h.client.busy=true;else if(lock==='pending')h.client.pending='a'.repeat(32);else h.state[lock]=true;
  h.update();
  for(const action of ['#upload-photo','#own-photo']){assert.equal(h.node(action).disabled,true,lock+' '+action);h.node(action).onclick();}
  assert.equal(h.node('#upload-file').clicks,0,lock);
  let reads=0;await h.node('#upload-file').onchange({target:{files:[{...uploadFile(),arrayBuffer:async()=>{reads++;return new ArrayBuffer(4);}}],value:'chosen'}});
  assert.equal(reads,0);assert.equal(h.state.source,h.photo);assert.equal(h.requests.some(r=>r.method==='POST'),false);
 }
});

test('invalid upload errors remain visible outside the closed chooser and retain the existing source',async()=>{
 const cases=[
  {file:{...uploadFile(),type:'image/gif'},message:/JPEG or PNG/},
  {file:{...uploadFile(),size:9*1024*1024},message:/8 MiB/},
  {file:uploadFile(),decode:async()=>{throw new Error('Corrupt synthetic image');},message:/Corrupt synthetic image/},
  {file:uploadFile(),decode:async()=>({width:31,height:40,dispose(){}}),message:/at least 32/}
 ];
 for(const sample of cases){
  const h=harness({uploadDecode:sample.decode}),before=structuredClone(h.state.draft);h.node('#photo-dialog').open=false;
  await h.node('#upload-file').onchange({target:{files:[sample.file],value:'chosen'}});
  assert.match(h.node('#run-status').textContent,sample.message);assert.match(h.node('#photo-error').textContent,sample.message);
  assert.equal(h.node('#photo-dialog').open,false);assert.equal(h.state.source,h.photo);assert.equal(h.state.selected,h.original.id);
  assert.deepEqual(structuredClone(h.state.draft),before);assert.equal(h.requests.some(r=>r.method==='POST'),false);
 }
});

test('cancelling upload leaves the existing photograph, draft, selected record and class unchanged',async()=>{
 const h=harness(),before=structuredClone(h.state.draft),count=h.requests.length,target={files:[],value:'cancelled'};h.state.classId=76;
 await h.node('#upload-file').onchange({target});
 assert.equal(target.value,'');assert.equal(h.state.source,h.photo);assert.equal(h.state.selected,h.original.id);assert.equal(h.state.classId,76);
 assert.deepEqual(structuredClone(h.state.draft),before);assert.equal(h.requests.length,count);
});

test('JPEG and PNG selections use validated registration and stay unknown-label drafts without inference',async()=>{
 for(const type of ['image/jpeg','image/png']){
  const incoming=uploadedPhoto(type),h=harness({uploadSource:incoming}),file=uploadFile(type),target={files:[file],value:'chosen'};
  await h.node('#upload-file').onchange({target});
  const posts=h.requests.filter(r=>r.method==='POST');assert.equal(posts.length,1);assert.equal(posts[0].path,'/workshop/sources');
  assert.deepEqual(JSON.parse(posts[0].body),{display_name:file.name,data_base64:'AQIDBA=='});
  assert.equal(h.state.source.id,incoming.id);assert.equal(h.state.source.reference,null);assert.match(h.node('#source-scope').textContent,/reference label unknown/);
  assert.equal(h.state.stage,'draft');assert.equal(h.state.selected,null);assert.equal(h.client.records.get(h.original.id),h.original);
  assert.equal(h.client.server.remaining,25);assert.equal(target.value,'');assert.equal(h.state.loading,false);
 }
});

test('upload validation in flight locks competing controls and Run until validation completes',async()=>{
 let resolve;const decoding=new Promise(done=>{resolve=done;}),h=harness({uploadDecode:()=>decoding,uploadSource:uploadedPhoto('image/png')});
 const accepting=h.node('#upload-file').onchange({target:{files:[uploadFile()],value:'chosen'}});await Promise.resolve();
 assert.equal(h.node('#choose-photo').disabled,true);assert.equal(h.node('#upload-photo').disabled,true);assert.equal(h.node('#run').disabled,true);
 await h.run();assert.equal(h.requests.some(r=>r.path==='/workshop/jobs'),false);
 resolve({width:667,height:500,dispose(){}});await accepting;
 assert.equal(h.node('#upload-photo').disabled,false);assert.equal(h.state.source.id,'upload-synthetic');
 assert.equal(h.requests.some(r=>r.path==='/workshop/jobs'),false);
});

test('failed upload registration keeps the current source and displays its error in the workspace',async()=>{
 const h=harness({uploadError:'Synthetic registration failure'}),before=structuredClone(h.state.draft);
 await h.node('#upload-file').onchange({target:{files:[uploadFile()],value:'chosen'}});
 assert.match(h.node('#run-status').textContent,/Synthetic registration failure/);
 assert.equal(h.state.source,h.photo);assert.equal(h.state.selected,h.original.id);assert.deepEqual(structuredClone(h.state.draft),before);
 assert.equal(h.requests.some(r=>r.path==='/workshop/jobs'),false);assert.equal(h.state.loading,false);
});

test('history selection during delayed upload validation cannot start a receipt read or discard the upload',async()=>{
 let finishDecode,finishRead,reads=0;
 const decoding=new Promise(resolve=>{finishDecode=resolve;}),reading=new Promise(resolve=>{finishRead=resolve;});
 const h=harness({uploadDecode:()=>decoding,uploadSource:uploadedPhoto('image/png'),receiptGate:()=>{reads++;return reading;}});
 h.node('#history-toggle').onclick();assert.equal(h.node('#history').hidden,false);
 const accepting=h.node('#upload-file').onchange({target:{files:[uploadFile()],value:'chosen'}});await Promise.resolve();
 h.node('#history').onclick({target:{closest:()=>({dataset:{record:h.control.id}})}});await Promise.resolve();
 finishDecode({width:667,height:500,dispose(){}});await accepting;
 finishRead();await new Promise(setImmediate);
 assert.equal(h.state.source.id,'upload-synthetic','The validated upload must not be silently lost to a competing history read');
 assert.equal(reads,0);assert.equal(h.state.reading,false);
 assert.equal(h.requests.filter(r=>r.method==='POST'&&r.path==='/workshop/sources').length,1);
 assert.equal(h.requests.some(r=>r.path==='/workshop/jobs'),false);
 await h.choose(h.photo,{restoreId:h.control.id});
 assert.equal(h.state.selected,h.control.id,'Source selection still intentionally restores its saved receipt after source loading');
});

test('opening either upload picker stops playback before cancellation can preserve a queued tick',async()=>{
 for(const action of ['#upload-photo','#own-photo']){
  const h=harness(),before=structuredClone(h.state.draft);h.state.playing=true;h.state.classId=76;
  const version=h.state.playVersion;h.node(action).onclick();
  await h.node('#upload-file').onchange({target:{files:[],value:'cancelled'}});
  const playingAfterCancel=h.state.playing;
  await h.playNext(1,version);clearTimeout(h.state.playTimer);h.state.playing=false;
  assert.equal(playingAfterCancel,false,action);assert.equal(h.state.selected,h.original.id,action);
  assert.equal(h.state.source,h.photo);assert.equal(h.state.classId,76);assert.deepEqual(structuredClone(h.state.draft),before);
  assert.equal(h.requests.length,0,'A stale playback tick must not open another receipt after picker cancellation');
 }
});

test('failed control read keeps the prior result, thumbnail and selection together', async()=>{
  const h = harness({failControl:true});
  const priorCards = h.node('#model-cards').innerHTML;
  const priorLens = h.node('#lens').innerHTML;
  const priorThumbnail = h.node('#completed-input').innerHTML;

  await h.openRecord(h.edited.id);

  assert.equal(h.client.records.has(h.edited.id),true,'The edited receipt did load before its control failed');
  assert.match(h.node('#run-status').textContent,/control-read failure/);
  assert.equal(h.state.selected,h.original.id,'Do not attach old scores to the newly loaded input');
  assert.equal(h.state.view,4,'An unsuccessful selection must not replace the inspected view');
  assert.equal(h.node('#model-cards').innerHTML,priorCards);
  assert.equal(h.node('#lens').innerHTML,priorLens);
  assert.equal(h.node('#completed-input').innerHTML,priorThumbnail);
  assert.equal(h.state.reading,false);
  assert.equal(h.requests.some(request=>request.method==='POST'),false);
});

test('failed source image decode restores the prior photograph before Run can unlock', async()=>{
  const h = harness({failImageDecode:true});
  h.state.draft.mode = 'crop'; h.state.draft.bounds = [50,50,200,200];
  const priorDraft = structuredClone(h.state.draft), priorPhoto = h.state.photo;
  h.update();
  assert.equal(h.node('#run').disabled,false,'The pre-existing verified draft is runnable');

  await h.choose(h.nextPhoto);

  assert.match(h.node('#run-status').textContent,/image.decode failure/);
  assert.equal(h.state.source.id,h.photo.id);
  assert.equal(h.state.photo,priorPhoto);
  assert.deepEqual(structuredClone(h.state.draft),priorDraft);
  assert.equal(h.node('#source-photo').src,'blob:old','Do not leave a revoked new URL beside an enabled old-source Run');
  assert.equal(h.disposed.old,0,'The currently displayed verified photo must remain owned');
  assert.equal(h.disposed.next,1,'The failed new image URL must be released');
  assert.equal(h.state.loading,false);
  assert.equal(h.requests.some(request=>request.method==='POST'),false);
});

test('missing photo locks inference but leaves the source chooser usable for recovery',()=>{
  const h=harness();h.state.photo=null;h.update();
  assert.equal(h.node('#run').disabled,true);
  assert.equal(h.node('#choose-photo').disabled,false,'A missing image must not trap the user');
});

test('keyboard Undo across modes refreshes the visible tool options to the restored mode',()=>{
 const h=harness();h.node('#tool-options').innerHTML='Keep painted / Hide painted';
 h.state.draft.mode='crop';h.editorOptions.onChange(true);
 assert.match(h.node('#tool-options').innerHTML,/Centre crop/);
 assert.doesNotMatch(h.node('#tool-options').innerHTML,/Keep painted/);
});

test('a failed saved-input restore keeps its error rather than announcing success',async()=>{
 const h=harness({failControl:true});h.state.selected=h.edited.id;h.client.records.set(h.edited.id,h.edited);
 h.state.draft.mode='crop';h.state.draft.bounds=[50,50,200,200];h.renderResult();
 await h.node('#edit-saved').onclick();
 assert.match(h.node('#run-status').textContent,/control-read failure/);
 assert.deepEqual(h.state.draft.bounds,[50,50,200,200]);
 assert.doesNotMatch(h.node('#run-status').textContent,/now your editable draft/);
});

test('committing a keyboard paint edit must not clear its just-rendered brush cursor',()=>{
 const h=harness();h.state.draft.mode='paint';const before=h.editorDraws.length;
 h.editorOptions.onChange(true);
 assert.equal(h.editorDraws.length,before,'The editor rendered before calling onChange; refresh controls without redrawing it');
});

test('Reel opens exact completed pixels and locks hidden draft Run without changing the draft',async()=>{
 const h=harness();h.state.draft.mode='crop';h.state.draft.bounds=[50,50,200,200];
 const draft=structuredClone(h.state.draft);
 await h.openRecord(h.edited.id);
 assert.equal(h.state.stage,'saved');assert.equal(h.node('#saved-photo').src,'/workshop/inputs/'+h.edited.id);
 assert.deepEqual(structuredClone(h.state.draft),draft);
 assert.equal(h.node('#run').disabled,true);assert.equal(h.node('.run-bar').hidden,true);
 const count=h.requests.length;await h.run();assert.equal(h.requests.length,count,'A hidden draft must not run while inspecting another saved input');
 h.showDraft();assert.equal(h.state.stage,'draft');assert.deepEqual(structuredClone(h.state.draft),draft);
 assert.equal(h.node('#saved-stage').hidden,true);assert.equal(h.node('.run-bar').hidden,false);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('choosing a tool returns to editing; restoring saved input adopts its exact geometry',async()=>{
 const h=harness();await h.openRecord(h.edited.id);h.setMode('paint');
 assert.equal(h.state.stage,'draft');assert.equal(h.state.draft.mode,'paint');
 await h.openRecord(h.edited.id,{restoreInput:true});
 assert.equal(h.state.stage,'draft');assert.equal(h.state.draft.mode,'crop');
 assert.deepEqual(structuredClone(h.state.draft.bounds),h.edited.request.bounds);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('branch slider updates calculated cards only and resets on a different record',async()=>{
 const h=harness();await h.openRecord(h.control.id);const cards=h.node('#model-cards').innerHTML,receipt=structuredClone(h.client.records.get(h.control.id));
 h.node('#inspection').hidden=false;h.renderResult();
 h.node('#branch-calculator').oninput({target:{id:'overview-weight',value:'55'}});
 assert.equal(h.state.overviewWeight,55);assert.match(h.node('#balance-answers').innerHTML,/What-if calculation/);
 assert.equal(h.node('#model-cards').innerHTML,cards);
 assert.deepEqual(h.client.records.get(h.control.id),receipt);
 await h.openRecord(h.edited.id);assert.equal(h.state.overviewWeight,50);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('branch endpoint presets change only saved-score arithmetic, preserve draft and focus, and reset on another record',async()=>{
 const h=harness();await h.openRecord(h.control.id);
 h.node('#inspection').hidden=false;h.renderResult();
 const cards=h.node('#model-cards').innerHTML,draft=structuredClone(h.state.draft),saved=structuredClone(h.client.records.get(h.control.id)),count=h.requests.length;
 for(const value of [100,0,50]){
  const button={dataset:{balancePreset:String(value)}};
  h.node('#branch-calculator').onclick({target:{closest:selector=>selector==='[data-balance-preset]'?button:null}});
  assert.equal(h.state.overviewWeight,value);
  assert.match(h.node('#branch-calculator').innerHTML,new RegExp('data-balance-preset="'+value+'" aria-pressed="true"'));
  assert.ok(h.node('#branch-calculator [data-balance-preset="'+value+'"]').focuses.length);
  assert.equal(h.node('#model-cards').innerHTML,cards);
  assert.deepEqual(structuredClone(h.state.draft),draft);
  assert.deepEqual(h.client.records.get(h.control.id),saved);
  assert.equal(h.requests.length,count,'A preset must make no service request');
 }
 const invalid={dataset:{balancePreset:'101'}};
 h.node('#branch-calculator').onclick({target:{closest:selector=>selector==='[data-balance-preset]'?invalid:null}});
 assert.equal(h.state.overviewWeight,50);
 await h.openRecord(h.edited.id);assert.equal(h.state.overviewWeight,50);
});

test('inspection jumps focus the intended evidence section without any request or draft change',()=>{
 const h=harness(),before=structuredClone(h.state.draft),count=h.requests.length;
 for(const [handler,choice,target] of [['#inspection-content','calculator','#branch-calculator'],['#inspection-content','captures','#input-captures'],['#branch-calculator','captures','#input-captures']]){
  const jump={dataset:{inspectTarget:choice}};
  h.node(handler).onclick({target:{closest:selector=>selector==='[data-inspect-target]'?jump:null}});
  assert.equal(h.activeElement,h.node(target));assert.ok(h.node(target).scrolls.length);
  assert.deepEqual(structuredClone(h.state.draft),before);assert.equal(h.requests.length,count);
 }
});

test('moving the branch slider synchronises all preset selected states without a request',async()=>{
 const h=harness();await h.openRecord(h.control.id);const count=h.requests.length;
 const buttons=[100,50,0].map(value=>Object.assign(element(),{dataset:{balancePreset:String(value)}}));
 h.node('#branch-calculator').querySelectorAll=()=>buttons;
 for(const value of [0,55,100,50]){
  h.node('#branch-calculator').oninput({target:{id:'overview-weight',value:String(value)}});
  assert.deepEqual(buttons.map(b=>b.getAttribute('aria-pressed')),[100,50,0].map(v=>String(v===value)));
  assert.equal(h.requests.length,count);
 }
});

test('new saved images are hidden until their own decode completes, and stale completions cannot reveal another record',async()=>{
 const h=harness();let releaseFirst,releaseSecond;
 const image=h.node('#saved-photo');
 image.decode=()=>new Promise(resolve=>{if(!releaseFirst)releaseFirst=resolve;else releaseSecond=resolve;});
 await h.openRecord(h.original.id);
 assert.equal(h.node('#saved-stage').dataset.imageState,'loading');
 await h.openRecord(h.control.id);
 releaseFirst();await new Promise(setImmediate);
 assert.equal(h.node('#saved-stage').dataset.imageState,'loading','Stale decode must not expose a new record bitmap');
 releaseSecond();await new Promise(setImmediate);
 assert.equal(h.node('#saved-stage').dataset.imageState,'ready');
});

test('failed recorded image decode displays an explicit unavailable state',async()=>{
 const h=harness();h.node('#saved-photo').decode=async()=>{throw new Error('bad image');};
 await h.openRecord(h.control.id);await Promise.resolve();await Promise.resolve();
 assert.equal(h.node('#saved-stage').dataset.imageState,'error');
 assert.match(h.node('#saved-image-status').textContent,/unavailable/i);
});

test('saved stage locks the actual editor and a live gesture blocks Reel changes',async()=>{
 const h=harness();await h.openRecord(h.control.id);
 assert.equal(h.editorOptions.locked(),true);
 h.showDraft();assert.equal(h.editorOptions.locked(),false);
 h.state.gesture=true;const count=h.requests.length;await h.openRecord(h.edited.id);
 assert.equal(h.requests.length,count);assert.equal(h.state.selected,h.control.id);
});

test('all restored tools remain local drafts until the explicit Run control is used',()=>{
 const h=harness(),before=h.requests.length;
 for(const mode of ['duel','scan','zoom','tiles']){h.setMode(mode);assert.equal(h.state.draft.mode,mode);assert.equal(h.state.stage,'draft');assert.equal(h.node('#run').disabled,false,mode);}
 assert.equal(h.requests.length,before);
 assert.match(h.node('#tool-options').innerHTML,/Scatter tiles/);
 assert.match(h.node('#gesture-hint').textContent,/swap/i);
});

test('restoring a previous keep/remove result is editable without opening the old app',async()=>{
 const h=harness(),row=receipt(h.photo,'4','cover');row.request.bounds=[0,0,100,100];h.client.server.rows.push(row);
 await h.openRecord(row.id,{restoreInput:true});
 assert.equal(h.state.draft.mode,'duel');assert.equal(h.state.draft.windowView,'cover');
 assert.equal(h.state.stage,'draft');assert.equal(h.state.selected,row.id);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('toolbar presets use the editor transaction history, not direct draft mutations',()=>{
 const h=harness();
 for(const [mode,id] of [['tiles','tiles-scatter'],['tiles','tiles-reset'],['zoom','zoom-center'],['crop','crop-center']]){
  h.setMode(mode);const n=h.editorTransactions.length;
  h.node('#tool-options').onclick({target:{closest:()=>({id,dataset:{}})}});
  assert.equal(h.editorTransactions.length,n+1,id);
 }
});

test('Tile Lab rejects tiny sources before changing the visible tool or saved draft',()=>{
 const h=harness();h.photo.image.width=h.photo.image.height=64;
 h.state.draft=h.blank(h.photo);h.setMode('crop');const before=structuredClone(h.state.draft);
 h.setMode('tiles');assert.equal(h.state.draft.mode,'crop');
 assert.deepEqual(structuredClone(h.state.draft),before);
 assert.match(h.node('#run-status').textContent,/96.*96/);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('old persisted tiny-source tile drafts recover to a usable original without rendering a broken tool',()=>{
 const h=harness();h.photo.image.width=h.photo.image.height=64;
 h.state.drafts[h.photo.id]={...h.blank(h.photo),sha:h.photo.image.sha256,mode:'tiles',mask:paint.encodeMask(paint.emptyMask())};
 assert.equal(h.restoreDraft(h.photo).mode,'original');
});

test('Tile Lab discloses integer-grid dimensions and identical omitted borders',()=>{
 const h=harness();h.setMode('tiles');
 assert.match(h.node('#gesture-hint').textContent,/666 × 498/);
 assert.match(h.node('#gesture-hint').textContent,/1.*column.*2.*row.*both/);
});

test('opening a failed record shows its error and never announces measured answers',async()=>{
 const h=harness(),failed={id:'f'.repeat(32),request:{case_id:h.photo.id,kind:'blur',bounds:null},source_sha256:h.photo.image.sha256,status:'failed',error:'Synthetic <failure> detail'};
 h.client.server.rows.push(failed);await h.openRecord(failed.id);
 assert.equal(h.state.selected,failed.id);
 assert.match(h.node('#run-status').textContent,/failed/i);
 assert.doesNotMatch(h.node('#run-status').textContent,/both measured answers loaded/i);
 assert.match(h.node('#model-cards').innerHTML,/Synthetic &lt;failure&gt; detail/);
 assert.match(h.node('#model-cards').innerHTML,/no automatic retry/i);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('restoring a failed selected record preserves its failure announcement',async()=>{
 const h=harness(),failed={id:'f'.repeat(32),request:{case_id:h.photo.id,kind:'blur',bounds:null},source_sha256:h.photo.image.sha256,status:'failed',error:'Synthetic restore failure'};
 h.client.server.rows.push(failed);await h.choose(h.photo,{restoreId:failed.id});
 assert.equal(h.state.selected,failed.id);
 assert.match(h.node('#run-status').textContent,/failed.*Synthetic restore failure/i);
 assert.doesNotMatch(h.node('#run-status').textContent,/Saved starting result loaded/i);
 assert.match(h.node('#model-cards').innerHTML,/This recorded attempt failed/);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('mixed batch reuse is called saved inputs, not all controls',()=>{
 const h=harness(),request=model.draftPlan(h.photo,{mode:'scan'})[2];
 h.client.server.rows.push({...h.edited,id:'e'.repeat(32),request,dimensions:[667,500]});
 h.setMode('scan');
 assert.match(h.node('#plan-detail').textContent,/8 new paired inputs.*3 saved inputs reused/);
 assert.doesNotMatch(h.node('#plan-detail').textContent,/3 saved controls/);
});

function scannerOutcome(h,index=8){
 const row=receipt(h.photo,'9','cover',9);
 row.request=model.experimentSteps(h.photo,{mode:'scan'})[index].request;
 h.client.server.rows.push(row);h.setMode('scan');
 const section=h.node('#experiment-results'),button=section.querySelector('[data-batch-record]');
 assert.equal(button?.dataset.batchRecord,row.id);
 return {row,section,button};
}

test('selecting an experiment outcome updates its exact image and paired answers in place',async()=>{
 const h=harness(),{row,section,button}=scannerOutcome(h,3),draft=structuredClone(h.state.draft);
 section.querySelector('.batch-grid').scrollLeft=230;
 await section.onclick({target:button});
 assert.equal(h.state.selected,row.id);assert.equal(h.state.stage,'saved');
 assert.equal(h.node('#saved-photo').src,'/workshop/inputs/'+row.id);
 assert.equal((h.node('#model-cards').innerHTML.match(/class 9/g)||[]).length,2);
 assert.deepEqual(h.node('#editor-stage').scrolls,[],'Selection should not jump the document back to the editor');
 assert.equal(section.querySelector('.batch-grid').scrollLeft,230,'A direct card choice leaves the strip in place');
 assert.deepEqual(structuredClone(h.state.draft),draft);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

function savedScanner(h){
 const rows=model.experimentSteps(h.photo,{mode:'scan'}).map((step,index)=>({
  ...receipt(h.photo,(index+4).toString(16),'cover',index+2),request:step.request
 }));
 h.client.server.rows.push(...rows);h.setMode('scan');
 assert.equal(h.node('#run').dataset.intent,'completed');
 return {last:rows.at(-1),section:h.node('#experiment-results')};
}

test('loading an untouched batch reveals an offscreen last result only within the strip',async()=>{
 const h=harness(),{last,section}=savedScanner(h),outside=h.node('#motion-toggle');
 outside.focus();await h.run();
 const list=section.querySelector('.batch-grid'),button=section.querySelectorAll('[data-batch-record]').at(-1);
 assert.equal(h.state.selected,last.id);
 assert.ok(list.scrollLeft>0,'The selected last card must be brought into view');
 assert.ok(button.getBoundingClientRect().right<=list.getBoundingClientRect().right);
 assert.equal(h.activeElement,outside);assert.deepEqual(h.node('#editor-stage').scrolls,[]);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('loading a batch leaves the horizontal position alone if the strip has been used',async()=>{
 for(const action of ['focused','wheel','scroll']){
  const h=harness(),{last,section}=savedScanner(h),list=section.querySelector('.batch-grid');list.scrollLeft=100;
  if(action==='focused')section.querySelector('[data-batch-record]').focus();
  const opening=h.run();
  if(action==='wheel')h.batchEvent('wheel');
  else if(action==='scroll')section.querySelector('.batch-grid').scrollLeft=220;
  await opening;
  assert.equal(h.state.selected,last.id,action);
  assert.equal(section.querySelector('.batch-grid').scrollLeft,action==='scroll'?220:100,action);
  if(action==='focused')assert.equal(h.activeElement,section.querySelector('[data-batch-record]'));
 }
});

test('keyboard focus and horizontal position survive a result refresh',async()=>{
 let resume;const waiting=new Promise(done=>{resume=done;}),h=harness({receiptGate:row=>row.request.kind==='cover'?waiting:undefined});
 const {row,section,button}=scannerOutcome(h);
 button.focus();section.querySelector('.batch-grid').scrollLeft=180;
 const opening=section.onclick({target:button});
 assert.equal(button.disabled,false,'A temporary read lock must not blur the focused outcome');
 assert.equal(button.getAttribute('aria-disabled'),'true');
 const requestCount=h.requests.length;
 await section.onclick({target:button});assert.equal(h.requests.length,requestCount,'A locked outcome cannot start a second read');
 resume();await opening;
 const replacement=section.querySelector('[data-batch-record]');
 assert.equal(replacement.dataset.batchRecord,row.id);assert.equal(h.activeElement,replacement);
 assert.equal(replacement.focuses.at(-1)?.preventScroll,true);
 assert.notEqual(replacement.getAttribute('aria-disabled'),'true');
 assert.equal(section.querySelector('.batch-grid').scrollLeft,180);
});

test('a pending outcome read does not reclaim focus after the user moves it',async()=>{
 let resume;const waiting=new Promise(done=>{resume=done;}),h=harness({receiptGate:row=>row.request.kind==='cover'?waiting:undefined});
 const {section,button}=scannerOutcome(h),outside=h.node('#motion-toggle');
 button.focus();const opening=section.onclick({target:button});outside.focus();
 resume();await opening;
 assert.equal(h.activeElement,outside);
});

test('the outcome strip returns to the preserved draft without scrolling or running',async()=>{
 const h=harness(),{section,button}=scannerOutcome(h);
 const draft=structuredClone(h.state.draft);await section.onclick({target:button});
 const before=h.node('#editor-stage').scrolls.length,requestCount=h.requests.length;
 await section.onclick({target:section.querySelector('#batch-back')});
 assert.equal(h.state.stage,'draft');assert.deepEqual(structuredClone(h.state.draft),draft);
 assert.equal(h.node('#editor-stage').scrolls.length,before);
 assert.equal(h.requests.length,requestCount);
});

test('tiny-source Scanner explains the minimum size and Zoom reports its actual unique scales',()=>{
 const h=harness();h.photo.image.width=h.photo.image.height=64;h.state.draft=h.blank(h.photo);
 h.setMode('scan');assert.equal(h.node('#run').disabled,true);
 assert.match(h.node('#plan-detail').textContent,/96.*96/);assert.doesNotMatch(h.node('#plan-detail').textContent,/Finish an edit/);
 assert.match(h.node('#gesture-hint').textContent,/larger photo|96/);
 h.setMode('zoom');assert.match(h.node('#draft-title').textContent,/4.*scales/);
 assert.match(h.node('#gesture-hint').textContent,/32.*minimum|minimum.*32/);
 assert.doesNotMatch(h.node('#draft-title').textContent,/5/);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('the followed class survives reopening the same source and a fresh tab restore',async()=>{
 const h=harness();h.state.classId=76;await h.choose(h.photo,{restoreId:h.control.id});
 assert.equal(h.state.classId,76);
 const saved=JSON.parse(h.stored.get('leaflab.flower-lab.workspace.test-only'));
 assert.equal(saved.drafts[h.photo.id].classId,76);
 h.state.source=null;h.state.draft=null;h.state.classId=0;
 await h.initialize();assert.equal(h.state.classId,76);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

function openingFixture(h){
 const sha='e36323bbaf48d7d3cee5723ac01b4d2f225215c8e83fa6eafbd89147a58ef7d4';
 const photo={...source('upload-'+sha,'7'),title:'bird-of-paradise.jpeg',origin:{kind:'upload'},reference:null};photo.image.sha256=sha;photo.image.bytes=4;
 const row=receipt(photo,'7','control',7);h.client.server.cases.push(photo);h.client.server.rows.push(row);
 return {photo,row};
}

test('a fresh opening loads the selected photograph and both saved whole-image answers without inference',async()=>{
 const h=harness(),opening=openingFixture(h);h.state.source=null;h.state.draft=null;
 await h.initialize();
 assert.equal(h.state.source.id,opening.photo.id);assert.equal(h.state.selected,opening.row.id);assert.equal(h.state.classId,7);
 assert.equal(h.node('#source-title').textContent,'Bird of Paradise');assert.match(h.node('#source-scope').textContent,/selected opening example/i);
 assert.match(h.node('#source-scope').textContent,/reference label unknown/i);assert.equal(h.state.source.reference,null);
 assert.equal(h.state.stage,'saved');assert.equal(h.client.server.remaining,25);assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('normal startup resumes a different saved photograph, result and draft instead of replacing it with the opener',async()=>{
 const h=harness();openingFixture(h);h.state.draft.mode='crop';h.state.draft.bounds=[10,20,250,260];h.state.classId=76;
 await h.choose(h.photo,{restoreId:h.edited.id});const saved=JSON.parse(h.stored.get('leaflab.flower-lab.workspace.test-only'));
 h.state.source=null;h.state.draft=null;await h.initialize();
 assert.equal(h.state.source.id,h.photo.id);assert.equal(h.state.selected,h.edited.id);assert.equal(h.state.classId,76);
 assert.deepEqual([...h.state.draft.bounds],saved.drafts[h.photo.id].bounds);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('an explicit opening link preserves other drafts and consumes itself so future reloads resume normally',async()=>{
 const h=harness(),opening=openingFixture(h);h.state.draft.mode='crop';h.state.draft.bounds=[10,20,250,260];
 await h.choose(h.photo,{restoreId:h.edited.id});const before=JSON.parse(h.stored.get('leaflab.flower-lab.workspace.test-only'));
 h.state.source=null;h.state.draft=null;h.browserLocation.hash='#opening';await h.initialize();
 assert.equal(h.state.source.id,opening.photo.id);assert.equal(h.state.selected,opening.row.id);
 const after=JSON.parse(h.stored.get('leaflab.flower-lab.workspace.test-only'));
 assert.deepEqual(after.drafts[h.photo.id],before.drafts[h.photo.id]);assert.deepEqual(h.historyCalls,['/flower-lab']);
 assert.equal(h.browserLocation.hash,'');assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('the opening link cannot override accepted pending work',async()=>{
 const h=harness();openingFixture(h);await h.choose(h.photo,{restoreId:h.edited.id});
 h.state.source=null;h.state.draft=null;h.client.pending=h.edited.id;h.browserLocation.hash='#opening';await h.initialize();
 assert.equal(h.state.source.id,h.photo.id);assert.equal(h.client.pending,h.edited.id);
 assert.match(h.node('#run-status').textContent,/existing accepted request/i);assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('a fresh machine without the selected private upload keeps the existing safe source fallback',async()=>{
 const h=harness();h.state.source=null;h.state.draft=null;await h.initialize();
 assert.equal(h.state.source.id,h.photo.id);assert.equal(h.state.selected,h.control.id);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('unreadable opening pixels or an invalid saved receipt fall back to the verified existing source',async()=>{
 for(const failure of ['image','receipt']){
  const h=harness(failure==='image'?{failSourceId:'upload-e36323bbaf48d7d3cee5723ac01b4d2f225215c8e83fa6eafbd89147a58ef7d4'}:{receiptGate:row=>{if(row.id==='7'.repeat(32))throw new Error('Saved receipt failed validation');}});
  openingFixture(h);h.state.source=null;h.state.draft=null;h.browserLocation.hash='#opening';await h.initialize();
  assert.equal(h.state.source.id,h.photo.id,failure);assert.equal(h.state.selected,h.control.id,failure);
  assert.match(h.node('#run-status').textContent,/opening example.*unavailable.*fallback/i);
  assert.equal(h.requests.some(r=>r.method==='POST'),false);
 }
});

test('a same-page opening link switches once without resetting a saved draft',async()=>{
 const h=harness(),opening=openingFixture(h);h.state.draft.mode='crop';h.state.draft.bounds=[10,20,250,260];
 await h.choose(h.photo,{restoreId:h.edited.id});const saved=JSON.parse(h.stored.get('leaflab.flower-lab.workspace.test-only'));
 h.browserLocation.hash='#opening';await h.windowEvent('hashchange');
 assert.equal(h.state.source.id,opening.photo.id);assert.equal(h.state.selected,opening.row.id);assert.equal(h.browserLocation.hash,'');
 assert.deepEqual(JSON.parse(h.stored.get('leaflab.flower-lab.workspace.test-only')).drafts[h.photo.id],saved.drafts[h.photo.id]);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('an opening link ignored during an ordinary photo load cannot hijack the next reload',async()=>{
 const h=harness();await h.initialize();openingFixture(h);h.state.loading=true;
 h.browserLocation.hash='#opening';await h.windowEvent('hashchange');
 assert.equal(h.browserLocation.hash,'');assert.equal(h.state.source.id,h.photo.id);
 h.state.loading=false;await h.initialize();assert.equal(h.state.source.id,h.photo.id);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('legacy followed-class restoration requires matching source bytes and a valid class',async()=>{
 for(const [classId,sha,expected] of [[76,'a'.repeat(64),76],[102,'a'.repeat(64),0],[76,'f'.repeat(64),0]]){
  const h=harness();h.stored.set('leaflab.flower-lab.workspace.test-only',JSON.stringify({sourceId:h.photo.id,selected:h.control.id,classId,drafts:{[h.photo.id]:{...h.blank(h.photo),sha,mask:paint.encodeMask(paint.emptyMask())}}}));
  h.state.source=null;h.state.draft=null;await h.initialize();assert.equal(h.state.classId,expected);
 }
});

function studyProjection(correct=8){return {schema:'leaflab.study-lens.v1',seeds:[17,29,43],source:{path:'canonical-study.json',sha256:'f'.repeat(64)},classes:Array.from({length:102},()=>({support:10,fits:Object.fromEntries([17,29,43].map(seed=>[seed,{A:{correct},B:{correct:9},corrections:1,regressions:0}]))}))};}

test('opening Pull apart focuses the populated section and closing restores the action focus',()=>{
 const h=harness(),section=h.node('#inspection'),button=h.node('#inspect');
 button.onclick();
 assert.equal(section.hidden,false);
 assert.match(h.node('#inspection-content').innerHTML,/Nine detail crops/);
 assert.equal(section.focuses.length,1);
 assert.equal(section.focuses[0].preventScroll,true);
 assert.equal(section.scrolls.length,1);
 assert.equal(section.scrolls[0].behavior,'instant','Section navigation must arrive immediately even with normal tool motion');
 h.node('#close-inspection').onclick();
 assert.equal(section.hidden,true);
 assert.equal(button.focuses.length,1);
 assert.equal(h.requests.length,0);
});

test('Whole study scrolls and focuses only after the delayed content is rendered, preserving the selected image and class',async()=>{
 let resolve;const response=new Promise(done=>{resolve=done;}),h=harness({studyResponse:()=>response});
 h.state.reduced=false;h.state.classId=76;const selected=h.state.selected,draft=structuredClone(h.state.draft),section=h.node('#research');
 const opening=h.node('#research-toggle').onclick();
 assert.equal(section.scrolls.length,0,'An empty section must not determine the scroll destination');
 resolve(studyProjection());await opening;
 assert.match(h.node('#study-content').innerHTML,/80.00%/);
 assert.equal(section.scrolls.length,1);assert.equal(section.scrolls[0].behavior,'instant');
 assert.equal(section.focuses.length,1);assert.equal(section.focuses[0].preventScroll,true);
 assert.equal(h.state.selected,selected);assert.equal(h.state.classId,76);assert.deepEqual(structuredClone(h.state.draft),draft);
 h.node('#close-research').onclick();assert.equal(section.hidden,true);assert.equal(h.state.selected,selected);assert.equal(h.state.classId,76);
 assert.equal(h.requests.some(r=>r.method==='POST'),false);
});

test('a delayed Whole study response never pulls focus or scroll back after later user navigation',async()=>{
 for(const move of ['scroll','pointerdown','keydown','close','record']){
  let resolve;const response=new Promise(done=>{resolve=done;}),h=harness({studyResponse:()=>response}),section=h.node('#research');
  const opening=h.node('#research-toggle').onclick();
  if(move==='scroll')h.browserWindow.scrollY=100;
  else if(move==='close')h.node('#close-research').onclick();
  else if(move==='record')h.state.selected=h.control.id;
  else h.windowEvent(move);
  resolve(studyProjection());await opening;
  assert.equal(section.scrolls.length,0,move);assert.equal(section.focuses.length,0,move);
  if(move==='close')assert.equal(section.hidden,true);
  assert.equal(h.requests.some(r=>r.method==='POST'),false);
 }
});

test('an older Whole study response cannot replace a newer open request',async()=>{
 const resolvers=[],h=harness({studyResponse:()=>new Promise(resolve=>resolvers.push(resolve))});
 const first=h.node('#research-toggle').onclick();await Promise.resolve();
 const second=h.node('#research-toggle').onclick();await Promise.resolve();
 resolvers[1](studyProjection(7));await second;assert.match(h.node('#study-content').innerHTML,/70.00%/);
 resolvers[0](studyProjection(8));await first;assert.match(h.node('#study-content').innerHTML,/70.00%/);
 assert.doesNotMatch(h.node('#study-content').innerHTML,/80.00%/);
 assert.equal(h.node('#research').scrolls.length,1);
});
