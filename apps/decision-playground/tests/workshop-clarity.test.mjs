import test from 'node:test';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';import * as model from '../workshop-reel-model.mjs';
const ready={ready:true,models:{A:{id:'flowers_fixed:ordinary:17',checkpoint_sha256:'a'.repeat(64)},B:{id:'flowers_fixed:view_matched:17',checkpoint_sha256:'b'.repeat(64)}}};
const server={ready,rows:[],remaining:0,limit:64},saved={id:'c'.repeat(32),status:'completed'};
test('the model inventory distinguishes available student checkpoints from the training-only teacher',()=>{
 const x=model.comparisonModels(ready);assert.equal(x.every(m=>m.available),true);assert.deepEqual(x.map(m=>m.name),['A17 · Ordinary teaching','B17 · View-matched teaching']);assert.equal(x[0].availability,'Checkpoint found');
 assert.equal(model.comparisonModels({ready:false,models:ready.models}).some(m=>m.available),false);assert.equal(model.comparisonModels({...ready,models:{A:{...ready.models.A,id:'other'},B:ready.models.B}})[0].available,false);
});
test('saved viewing and branch mixing explicitly run no model and make the photo interaction unambiguous',()=>{
 const base={server,row:saved,mode:'image',editing:false,plan:{cost:0,allowed:true}};
 const a=model.comparisonUsage(base);assert.equal(a.title,'Viewing a saved result');assert.equal(a.modelState,'No models running');assert.equal(a.showRun,false);assert.equal(a.interaction,'saved');
 const b=model.comparisonUsage({...base,mode:'branches',editing:true});assert.equal(b.title,'Inspecting saved branch outputs');assert.equal(b.interaction,'reference');assert.equal(b.showRun,false);assert.match(b.guide,/Choose Whole view, Nine details, or Final answer/);assert.match(b.modelState,/No models running/);
});
test('exhausted and cost-zero actions are distinguished without extending the allowance',()=>{
 const draft={server,row:saved,mode:'image',editing:true,plan:{cost:2,allowed:false,reason:'This comparison exceeds the remaining allowance.'}};
 const a=model.comparisonUsage(draft);assert.equal(a.canRun,false);assert.match(a.runLabel,/unavailable/i);assert.match(a.cost,/64.*64|0.*left/);
 const b=model.comparisonUsage({...draft,plan:{cost:0,allowed:true},server:{...server,ready:{ready:false}}});assert.equal(b.canRun,true);assert.equal(b.runLabel,'Load saved comparison');assert.match(b.cost,/No model/);
 assert.match(b.guide,/crop.*covered/i);assert.match(b.guide,/Load/);
});
test('preflight, queued, actual processing and uncertain recovery never masquerade as the same running state',()=>{
 const base={server,row:saved,mode:'image',editing:true,plan:{cost:2,allowed:true}};
 assert.equal(model.comparisonUsage({...base,operation:'preparing'}).title,'Preparing the comparison');assert.match(model.comparisonUsage({...base,busy:true,active:{status:'queued'}}).modelState,/Queued/);
 assert.match(model.comparisonUsage({...base,busy:true,active:{status:'running'}}).modelState,/Processing/);assert.match(model.comparisonUsage({...base,pending:'c'.repeat(32),busy:false}).modelState,/not confirmed/);
 assert.equal(model.comparisonUsage({...base,operation:'failed'}).title,'The action did not complete');
});
test('a new allowed input names both students and refuses absent or mismatched model readiness',()=>{
 const base={server:{...server,remaining:4},mode:'image',editing:true,plan:{cost:2,allowed:true}};
 assert.equal(model.comparisonUsage(base).runLabel,'Run A17 + B17');assert.equal(model.comparisonUsage(base).canRun,true);assert.match(model.comparisonUsage(base).cost,/2 new input/);
 assert.match(model.comparisonUsage(base).guide,/crop.*covered/i);
 assert.equal(model.comparisonUsage({...base,server:{...base.server,ready:{ready:false}}}).canRun,false);
});
test('the page places model inventory, activity feedback and the explicit Run beside the edited input',async()=>{
 const {comparisonMarkup}=await import('../workshop-reel.mjs'),html=comparisonMarkup();for(const id of ['md-models','md-model-state','md-guide','md-check-models'])assert.ok(html.includes('id="'+id+'"'),id);
 assert.ok(html.indexOf('id="md-run"')<html.indexOf('class="md-photo-well"'));assert.ok(html.includes('Run A17 + B17'));assert.ok(html.includes('Whole &amp; details'));assert.ok(html.includes('Drag divider handle'));
});
test('the controller paints an immediate action state, prevents duplicate actions and acknowledges successful cached loading',()=>{
 const view=readFileSync(new URL('../workshop-reel.mjs',import.meta.url),'utf8'),part=view.slice(view.indexOf('export function connectComparison'));
 for(const text of ['actionBusy','comparisonUsage(','operation=','Loading saved comparison','requestAnimationFrame','Loaded saved comparison','checkStatus'])assert.ok(part.includes(text),text);
 assert.ok(part.includes("mode!=='image'"));assert.ok(part.includes("e.target.closest('#md-seam')"));assert.ok(part.includes('balance slider'));
});
function generatedController(){
 const names=Array.from({length:102},(_,i)=>'Class '+i),nodes=new Map(),frames=[],calls=[],vec=[.8,.2,...Array(100).fill(0)];
 const element=id=>({id,hidden:false,disabled:false,open:false,textContent:'',innerHTML:'',value:0,dataset:{},style:{setProperty(){}},classList:{toggle(){},add(){},remove(){}},setAttribute(k,v){this[k]=v;},getAttribute(k){return this[k];},removeAttribute(k){delete this[k];},querySelector(s){return get(s);},querySelectorAll(s){return s==='[data-md-mode]'?modes:s==='[data-md-tool]'?[]:s.startsWith('[data-md-mode],')?[...modes,...['md-edit','md-received','md-class','md-balance','md-reset-balance','md-allclasses'].map(get)]:[];},closest(){return get('run-row');},showModal(){this.open=true;},close(){this.open=false;},scrollIntoView(){},focus(){},decode:async()=>{}});
 const get=id=>{id=id.replace(/^#/,'');if(!nodes.has(id))nodes.set(id,element(id));return nodes.get(id);},root=get('model-duel'),modes=['image','classes','branches'].map(m=>{const n=element(m);n.dataset.mdMode=m;return n;});
 const sourceA={id:'source-a',image:{sha256:'a'.repeat(64),width:500,height:400}},sourceB={id:'source-b',image:{sha256:'b'.repeat(64),width:500,height:400}};let source=sourceA;
 const records=new Map();for(const [j,s]of [sourceA,sourceB].entries())for(const [i,request]of model.comparisonWindow(s,[50,50,250,250],{rows:[],remaining:4,ready}).requests.entries()){const id=(j*4+i+1).toString(16).repeat(32);records.set(id,{id,source_sha256:s.image.sha256,status:'completed',request,dimensions:request.kind==='crop'?[200,200]:[500,400],result:{models:Object.fromEntries(['A','B'].map((a,k)=>[a,{model:{checkpoint_sha256:(k?'b':'a').repeat(64)},prediction:{class_id:0,probabilities:vec},branches:{overview_probabilities:vec,detail_probabilities:vec}}]))}});}
 const state={records,server:{...server,rows:[...records.values()]},caseId:source.id,photo:{sha256:source.image.sha256},bounds:[50,50,250,250],selected:[...records.keys()][3]};
 return {state,nodes,get,root,frames,calls,names,current:()=>source,sourceA,sourceB,setSource(s){source=s;state.caseId=s.id;state.photo={sha256:s.image.sha256};state.selected=[...records.values()].find(r=>r.request.case_id===s.id&&r.request.kind==='cover').id;},globals:{document:{querySelector:()=>root},requestAnimationFrame:fn=>frames.push(fn),matchMedia:()=>({matches:false})}};
}
async function withGeneratedController(run){
 const fixture=generatedController(),old={};for(const [key,value]of Object.entries(fixture.globals)){old[key]=globalThis[key];globalThis[key]=value;}
 try{const {connectComparison}=await import('../workshop-reel.mjs'),app=connectComparison({state:fixture.state,current:fixture.current,names:()=>fixture.names,photo:()=>({src:'unit:photo'}),remember(){},show(r){fixture.state.selected=r.id;},inspect(){},run:async(bounds,identity)=>{fixture.calls.push({bounds,identity});return {rowId:fixture.state.selected,error:false};},recover:async()=>{},openTool(){}});app.open();await run({...fixture,app});}finally{for(const [key,value]of Object.entries(old)){if(value===undefined)delete globalThis[key];else globalThis[key]=value;}}
}
test('a queued Run/Load cannot follow mutable source fields into a later opening',async()=>withGeneratedController(async f=>{
 f.get('md-edit').onclick();const pending=f.get('md-run').onclick();assert.equal(f.frames.length,1);f.app.close();f.setSource(f.sourceB);f.app.open();f.frames.shift()(0);await pending;assert.deepEqual(f.calls,[]);assert.equal(f.get('md-result-state').textContent,'Viewing a saved result');assert.equal(f.root['aria-busy'],'false');
}));
test('recovery and Stop stay visible independently of the hidden draft Run',async()=>withGeneratedController(async f=>{
 f.state.pending='f'.repeat(32);f.app.refresh();assert.equal(f.get('md-recover').hidden,false);assert.equal(f.get('run-row').hidden,false);assert.equal(f.get('md-run').hidden,true);
 f.state.busy=true;f.state.stop=false;f.app.refresh();assert.equal(f.get('md-stop').hidden,false);assert.equal(f.get('run-row').hidden,false);
}));
test('cached loading acknowledges immediately and accepts only one click until it completes',async()=>withGeneratedController(async f=>{
 f.get('md-edit').onclick();const first=f.get('md-run').onclick(),second=f.get('md-run').onclick();assert.equal(f.frames.length,1);assert.match(f.get('md-status').textContent,/Loading saved comparison/);assert.equal(f.get('md-run').disabled,true);f.frames.shift()(0);await Promise.all([first,second]);assert.equal(f.calls.length,1);assert.equal(f.calls[0].identity.id,f.sourceA.id);assert.equal(f.get('md-result-state').textContent,'Saved comparison loaded');assert.match(f.get('md-status').textContent,/Loaded saved comparison.*No models ran/);
}));
test('a late failed reference decode cannot replace the newer selected input image',async()=>withGeneratedController(async f=>{
 for(let i=0;i<5;i++)await Promise.resolve();let rejectOld,decodes=0;f.get('md-reference-image').decode=()=>++decodes===1?new Promise((resolve,reject)=>{rejectOld=reject;}):Promise.resolve();
 f.get('md-pin-current').onclick();const next=[...f.state.records.values()].find(r=>r.request.case_id===f.sourceA.id&&r.request.kind==='crop');f.get('md-selected-select').onchange({target:{value:next.id}});for(let i=0;i<5;i++)await Promise.resolve();assert.equal(f.get('md-changed-image').src,'/workshop/inputs/'+next.id);rejectOld(Error('Generated superseded decode'));for(let i=0;i<5;i++)await Promise.resolve();assert.equal(f.get('md-changed-image').src,'/workshop/inputs/'+next.id);
}));
test('both old pane images hide immediately while a newly selected pair decodes',async()=>withGeneratedController(async f=>{
 for(let i=0;i<5;i++)await Promise.resolve();let release;f.get('md-reference-image').decode=()=>new Promise(resolve=>{release=resolve;});const next=[...f.state.records.values()].find(r=>r.request.case_id===f.sourceA.id&&r.request.kind==='crop');f.get('md-selected-select').onchange({target:{value:next.id}});assert.equal(f.get('md-changed-name').textContent,'Crop');assert.equal(f.get('md-changed-image').hidden,true);assert.equal(f.get('md-reference-image').hidden,true);release();for(let i=0;i<5;i++)await Promise.resolve();
}));
test('View saved input is explicitly unavailable when the exact source has no recorded selection',async()=>withGeneratedController(async f=>{
 f.app.close();f.state.records.clear();f.state.server.rows=[];f.state.selected=null;f.state.comparisonSession=null;f.app.open();assert.equal(f.get('md-received').disabled,true);assert.equal(f.get('md-received').textContent,'No saved input yet');
}));
test('a held cropped reference cannot carry a full-source crop-bounds overlay',async()=>withGeneratedController(async f=>{
 const crop=[...f.state.records.values()].find(r=>r.request.case_id===f.sourceA.id&&r.request.kind==='crop');f.get('md-selected-select').onchange({target:{value:crop.id}});f.get('md-pin-current').onclick();f.get('md-layout').onchange({target:{value:'overlay'}});for(let i=0;i<6;i++)await Promise.resolve();assert.equal(f.root.dataset.crop,'false');assert.equal(f.root.dataset.wipe,'false');
}));

function addCapturedGeometry(row){
 const [width,height]=row.dimensions,input={sha256:'d'.repeat(64),width,height};row.input_sha256=input.sha256;row.result.request_id=row.id;row.result.input={...input};
 for(const arm of ['A','B']){const result=row.result.models[arm];result.request_id=row.id;result.input={...input};result.views=Array.from({length:10},(_,index)=>{const x=(index-1)%3/4,y=Math.floor((index-1)/3)/4;return {id:`${row.id}:${index}`,index,kind:index?'detail':'overview',bounds:index?[Math.floor(x*width),Math.floor(y*height),Math.ceil((x+.5)*width),Math.ceil((y+.5)*height)]:[0,0,width,height],width:224,height:224,mime:'image/png',data_base64:'aGVsbG8=',rgb_sha256:'e'.repeat(64),origin:'live_preprocessing'};});}
 return row;
}
test('a valid capture map returns after an unavailable record without model work',async()=>withGeneratedController(async f=>{
 const row=addCapturedGeometry(f.state.records.get(f.state.selected)),failed={id:'f'.repeat(32),status:'failed',request:{case_id:f.sourceA.id,kind:'cover',bounds:[0,0,40,40]},source_sha256:f.sourceA.image.sha256};
 f.state.records.set(failed.id,failed);f.state.server.rows=[...f.state.records.values()];f.app.refresh();f.app.setMode('branches');f.get('md-capture-source').onload();assert.equal(f.get('md-capture-map').style.visibility,'visible');
 f.get('md-selected-select').onchange({target:{value:failed.id}});assert.equal(f.get('md-capture-map').style.visibility,'hidden');
 f.get('md-selected-select').onchange({target:{value:row.id}});assert.match(f.get('md-capture-map-note').textContent,/Opening exact/);f.get('md-capture-source').onload();assert.equal(f.get('md-capture-map').style.visibility,'visible');assert.equal(f.get('md-capture-map-note').hidden,true);assert.deepEqual(f.calls,[]);
}));
test('late source-map load or error events cannot replace a newer selected input state',async()=>withGeneratedController(async f=>{
 const row=addCapturedGeometry(f.state.records.get(f.state.selected)),next=addCapturedGeometry([...f.state.records.values()].find(r=>r.request.case_id===f.sourceA.id&&r.request.kind==='control'));
 f.app.setMode('branches');const oldLoad=f.get('md-capture-source').onload,oldError=f.get('md-capture-source').onerror;
 f.get('md-selected-select').onchange({target:{value:next.id}});oldLoad();oldError();assert.equal(f.get('md-capture-map').style.visibility,'hidden');assert.match(f.get('md-capture-map-note').textContent,/Opening exact/);
 f.get('md-capture-source').onload();assert.equal(f.get('md-capture-map').style.visibility,'visible');oldError();assert.equal(f.get('md-capture-map-note').hidden,true);
 f.get('md-selected-select').onchange({target:{value:row.id}});f.get('md-capture-source').onload();oldError();assert.equal(f.get('md-capture-map').style.visibility,'visible');assert.equal(f.get('md-capture-map-note').hidden,true);assert.deepEqual(f.calls,[]);
}));
test('a matching source-map load can finish while another inspection mode is visible',async()=>withGeneratedController(async f=>{
 addCapturedGeometry(f.state.records.get(f.state.selected));f.app.setMode('branches');const load=f.get('md-capture-source').onload;f.app.setMode('classes');load();f.app.setMode('branches');assert.equal(f.get('md-capture-map').style.visibility,'visible');assert.equal(f.get('md-capture-map-note').hidden,true);assert.deepEqual(f.calls,[]);
 f.get('md-balance').oninput({target:{value:'30'}});assert.match(f.get('md-capture-geometry').textContent,/The overview supplies the whole-view branch/,'The inspected overview must not claim that what-if cards are saved whole-view scores.');
}));
