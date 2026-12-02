import test from 'node:test';import assert from 'node:assert/strict';import {existsSync,readFileSync} from 'node:fs';
async function model(){assert.ok(existsSync(new URL('../demo-model.mjs',import.meta.url)),'Continuous demo coordinator missing');return import('../demo-model.mjs');}
test('native Tomato identifies its CPU recognizer while saved and historical models stay separate',async()=>{
 const {executionSummary}=await model(),context={task:'tomato',mode:'native',execution:'idle',ready:true,models:[{id:'tomato_compact:cross_source:20260926',name:'Tomato Compact · three classes',available:true}]};
 const summary=executionSummary(context,'story');assert.match(summary.title,/Tomato Compact.*CPU.*(?:Idle|No models running)/);assert.doesNotMatch(summary.title,/Saved Tomato/);
 assert.equal(summary.models.length,1);assert.match(summary.models[0].availability,/Checkpoint|available/i);assert.match(summary.description,/Qwen.*historical|historical.*Qwen/i);assert.match(summary.description,/DINOv2.*training.only/i);assert.match(summary.allowance,/explicit.*Run|Run.*explicit/i);
 assert.match(executionSummary({...context,mode:'saved'},'story').title,/Saved Tomato.*no models running/);
 assert.match(executionSummary({task:'tomato'},'story').title,/Saved Tomato/,'legacy saved callers must stay saved');
});
test('native summary distinguishes preparation, queue, processing, recovery, retained completion and failure',async()=>{
 const {executionSummary}=await model();
 for(const [execution,pattern]of [['preparing',/Preparing.*not.*confirmed/],['queued',/Queued.*not.*processing/],['running',/Processing.*CPU/],['recovering',/recovery|Recover/i],['uncertain',/recovery|Recover/i],['completed',/Complete.*(?:native|CPU)|(?:native|CPU).*Complete/i],['previous',/Previous.*not run/i],['failed',/Failed|failed/]]){
  const value=executionSummary({task:'tomato',mode:'native',execution,ready:true},'story');assert.match(value.title,pattern,execution);assert.doesNotMatch(value.title,/Saved Tomato/);
 }
 const lab=executionSummary({task:'flowers',execution:'idle',models:[{name:'A17 · Ordinary teaching',available:true},{name:'B17 · View-matched teaching',available:true}]},'lab');
 assert.match(lab.title,/A17.*B17.*CPU/);assert.equal(lab.models.length,2);assert.match(lab.description,/DINOv2.*training.only/);
});
test('native Tomato navigation keeps the actual view instead of applying an old saved preset',async()=>{
 const {pageRequest,readPageMemory}=await model(),memory=readPageMemory(null);memory.tomato={task:'tomato',caseId:'T013',view:2};
 const current={task:'tomato',mode:'native',caseId:'upload-current',sourceHash:'a'.repeat(64),view:0,locked:false};
 assert.equal(pageRequest(memory,'tomato',current,{arriving:true}).view,0);assert.equal(pageRequest(memory,'tomato-evidence',current).view,0);
 assert.equal(pageRequest(memory,'tomato',{...current,mode:'saved'}).view,2);
});
test('saved replay or evidence cannot claim no models running while a separate accepted request is processing',async()=>{
 const {executionSummary}=await model();
 for(const scene of ['tomato','tomato-evidence']){const summary=executionSummary({task:'tomato',mode:'saved',scene,execution:'running'},'story');assert.match(summary.title,/Processing/);assert.doesNotMatch(summary.title,/no models running/i);}
});
test('model status describes the shared input allowance without counting every input as a Flowers pair',async()=>{
 const {executionSummary}=await model();
 const summary=executionSummary({task:'flowers',remaining:42,limit:128},'lab');
 assert.match(summary.allowance,/42 new inputs remain of 128/);
 assert.match(summary.allowance,/shared.*Tomato.*Flowers/i);
 assert.doesNotMatch(summary.allowance,/paired-input tests/);
});
test('Flowers explains the global teaching baseline and extra matched views with a training-only teacher',async()=>{
 const {executionSummary,SCENES}=await model(),summary=executionSummary({task:'flowers',execution:'idle'},'lab');
 assert.deepEqual(summary.models.map(m=>m.name),['A17 · Ordinary teaching','B17 · View-matched teaching']);
 assert.match(summary.description,/A17: ordinary global teaching/);
 assert.match(summary.description,/B17: global and view-matched teaching/);
 assert.match(summary.description,/Same Compact102 architecture, separately learned weights/);
 assert.match(summary.description,/DINOv2 teacher is training-only, never run here/);
 assert.doesNotMatch(summary.description,/Qwen|Tomato/);
 assert.match(SCENES.lab.cue,/explicit.*Run A17 \+ B17.*Load.*exact saved input/);
});
function setup(DemoFlow){const loads=[],calls=[],shown=[],bridges=new Map();
 return {loads,calls,shown,bridges,flow:new DemoFlow({load:async frame=>{loads.push(frame);const bridge={context:{task:frame==='story'?'tomato':'flowers',caseId:frame==='story'?'T013':'flowers-74',locked:false},getContext(){return this.context;},async open(request){calls.push({frame,...request});if(this.fail)throw new Error('Generated unavailable receipt');const tomato=['tomato','tomato-evidence'].includes(request.scene);this.context={task:tomato?'tomato':'flowers',caseId:tomato?'T013':request.caseId,locked:false,tool:request.tool};}};bridges.set(frame,bridge);return bridge;},display:(scene,context)=>shown.push({scene,context})})};
}
test('one shell lazily opens each engine once and preserves the same flower across the route',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);
 for(const scene of ['tomato','flowers','branches','lab','branches','lab','mixer'])await f.flow.go(scene);
 assert.deepEqual(f.loads,['story','lab','mixer']);assert.equal(f.flow.current,'mixer');
 assert.ok(f.calls.filter(r=>r.scene!=='tomato').every(r=>r.caseId==='flowers-74'));
 f.bridges.get('lab').context.caseId='flowers-4';await f.flow.go('lab');f.bridges.get('lab').context.caseId='flowers-4';await f.flow.go('branches');
 assert.equal(f.calls.at(-1).caseId,'flowers-4');
});
test('two workspaces describe real tasks, with the workshop as the Flowers entry rather than a fourth step',async()=>{
 const {WORKSPACES,SCENES,DemoFlow}=await model();assert.deepEqual(Object.keys(WORKSPACES||{}),['tomato','flowers']);
 assert.equal(WORKSPACES.tomato.defaultScene,'tomato');assert.equal(WORKSPACES.flowers.defaultScene,'lab');
 for(const [scene,spec]of Object.entries(SCENES))assert.ok(WORKSPACES[spec.task].scenes.includes(scene));
 const f=setup(DemoFlow);await f.flow.goWorkspace('tomato');await f.flow.goWorkspace('flowers');
 assert.equal(f.flow.current,'lab');assert.equal(f.calls.at(-1).tool,'bench');
 await f.flow.go('branches');await f.flow.goWorkspace('tomato');await f.flow.goWorkspace('flowers');
 assert.equal(f.flow.current,'branches','Return to the last view, not the beginning of a tour');
 await assert.rejects(()=>f.flow.goWorkspace('unknown'),/Unknown/);
});
test('returning from Tomato restores the actual uploaded workshop source hash and tool',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('lab');const lab=f.bridges.get('lab'),open=lab.open.bind(lab);
 lab.context={...lab.context,caseId:'upload-example',sourceHash:'b'.repeat(64),verified:true,tool:'reel'};
 lab.open=async request=>{await open(request);lab.context.sourceHash=request.sourceHash;};
 await f.flow.go('tomato');await f.flow.go('lab');
 assert.equal(f.calls.at(-1).caseId,'upload-example');assert.equal(f.calls.at(-1).sourceHash,'b'.repeat(64));
 assert.equal(f.calls.at(-1).tool,'reel');assert.equal(f.flow.context().caseId,'upload-example');
 await assert.rejects(()=>f.flow.go('branches'),error=>error.code==='saved-source-required');
});
test('a retained Flowers comparison deliberately carries its selected source into the workshop',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('lab');f.bridges.get('lab').context.caseId='upload-example';
 await f.flow.go('tomato');await f.flow.go('flowers');f.bridges.get('story').context.caseId='flowers-4';await f.flow.go('lab');
 assert.equal(f.calls.at(-1).caseId,'flowers-4','The current Flowers comparison overrides an older lab source');
});
test('Tomato evidence stays in the Tomato task and never requests a Flowers case or hash',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('tomato');f.bridges.get('story').context.sourceHash='c'.repeat(64);
 await f.flow.go('tomato-evidence');assert.equal(f.flow.current,'tomato-evidence');
 assert.equal(f.calls.at(-1).caseId,undefined);assert.equal(f.calls.at(-1).sourceHash,undefined);
 await f.flow.go('tomato');assert.equal(f.calls.at(-1).caseId,undefined);
});
test('child-owned Back to photo updates the selected view without opening or resetting another scene',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('branches');const count=f.calls.length;
 f.bridges.get('story').context.scene='flowers';assert.equal(f.flow.observe(),true);
 assert.equal(f.flow.current,'flowers');assert.equal(f.flow.lastScenes.flowers,'flowers');assert.equal(f.calls.length,count);
 assert.equal(f.flow.observe(),false);f.bridges.get('story').context.scene='lab';assert.equal(f.flow.observe(),false,'Cannot claim an inactive engine');
 f.bridges.get('story').context.scene='tomato';assert.equal(f.flow.observe(),false,'Cannot cross task by relabelling');
 f.bridges.get('story').context.scene='study';f.bridges.get('story').context.locked=true;assert.equal(f.flow.observe(),false,'Accepted ownership wins over a reported view');
});
test('immediate task departure reconciles a child Back action before remembering its last view',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('branches');f.bridges.get('story').context.scene='flowers';
 await f.flow.goWorkspace('tomato');await f.flow.goWorkspace('flowers');assert.equal(f.flow.current,'flowers');
 // Also clicking the current task before the next periodic observation must rejoin the visible view.
 await f.flow.go('branches');f.bridges.get('story').context.scene='flowers';await f.flow.goWorkspace('flowers');assert.equal(f.flow.current,'flowers');
});
test('a valid child task shortcut synchronizes the same active saved engine but cannot activate another engine',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('tomato');const count=f.calls.length;
 f.bridges.get('story').context={task:'flowers',scene:'flowers',caseId:'flowers-74',locked:false};
 assert.equal(f.flow.observe(),true);assert.equal(f.flow.current,'flowers');assert.equal(f.calls.length,count);
 f.bridges.get('story').context.scene='lab';assert.equal(f.flow.observe(),false);
 f.bridges.get('story').context={task:'tomato',scene:'tomato',caseId:'T013',locked:false};
 await f.flow.goWorkspace('flowers');assert.equal(f.flow.current,'flowers');
});
test('unknown live source never borrows saved branches; explicit saved-example return is required',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('lab');f.bridges.get('lab').context.caseId='upload-example';
 await assert.rejects(()=>f.flow.go('branches'),error=>error.code==='saved-source-required');
 assert.equal(f.flow.current,'lab');assert.equal(f.loads.length,1);
 await f.flow.go('branches',{savedExample:true});assert.equal(f.calls.at(-1).caseId,'flowers-74');
});
test('native locks and unknown destinations cannot load or navigate another engine',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('lab');f.bridges.get('lab').context.locked=true;
 await assert.rejects(()=>f.flow.go('tomato'),/request|busy|pending|Finish/i);await assert.rejects(()=>f.flow.go('https://elsewhere'),/Unknown/);
 assert.equal(f.loads.length,1);assert.equal(f.flow.current,'lab');
});
test('departure ownership is rechecked after asynchronous loading and lab tool selection survives return',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('lab');f.bridges.get('lab').context.tool='paint';
 await f.flow.go('flowers');await f.flow.go('lab');assert.equal(f.calls.at(-1).tool,'paint');
 // A separate fresh coordinator delays the next engine until the old owner locks.
 const g=setup(DemoFlow);await g.flow.go('lab');const load=g.flow.load;g.flow.load=async id=>{g.bridges.get('lab').context.locked=true;return load(id);};
 await assert.rejects(()=>g.flow.go('flowers'),/request|owner|busy/i);assert.equal(g.flow.current,'lab');
});
test('leaving a live frame pauses its display playback without resetting its selection',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('lab');const b=f.bridges.get('lab');b.context.tool='reel';b.context.selected='same-input';let pauses=0;
 b.suspend=()=>{pauses++;};await f.flow.go('flowers');assert.equal(pauses,1);assert.equal(b.context.selected,'same-input');assert.equal(f.flow.lastLabTool,'reel');
});
test('a partial same-engine scene failure restores the previously confirmed scene',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('flowers');const bridge=f.bridges.get('story');
 bridge.open=async request=>{bridge.context={...bridge.context,caseId:request.caseId,tool:request.scene};if(request.scene==='branches')throw new Error('Missing branch receipt after mutation');};
 await assert.rejects(()=>f.flow.go('branches'),/Missing/);assert.equal(f.flow.current,'flowers');assert.equal(bridge.context.tool,'flowers');assert.equal(f.flow.unconfirmed,false);
});
test('an unconfirmed lab transition keeps its accepted native owner recoverable in the same frame',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('lab');const bridge=f.bridges.get('lab');
 bridge.open=async()=>{bridge.context.locked=true;throw new Error('Fresh preflight discovered accepted request');};
 await assert.rejects(()=>f.flow.go('lab'),/accepted request/);
 assert.equal(f.flow.unconfirmed,true);assert.equal(f.flow.recoveryAccess,true);
 assert.equal(f.flow.frameOperable('lab'),true);assert.equal(f.flow.frameOperable('story'),false);
 bridge.context.locked=false;assert.equal(f.flow.frameOperable('lab'),false);
});
test('failed compensation rejoins the last manually selected verified photograph, not an older shell snapshot',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('flowers');const bridge=f.bridges.get('story'),open=bridge.open.bind(bridge);
 bridge.context.caseId='flowers-4';bridge.open=async request=>{bridge.context.caseId=request.caseId;throw new Error('Generated partial receipt failure');};
 await assert.rejects(()=>f.flow.go('branches'));assert.equal(f.flow.unconfirmed,true);bridge.open=open;
 await f.flow.go('flowers');assert.equal(f.calls.at(-1).caseId,'flowers-4');
});
test('failed transition cannot confirm a new scene or discard the prior selection',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('flowers');f.bridges.get('story').fail=true;
 await assert.rejects(()=>f.flow.go('branches'),/unavailable/);assert.equal(f.flow.current,'flowers');assert.equal(f.shown.length,1);assert.equal(f.flow.busy,false);
});
test('a carried source hash cannot be replaced by a different photograph under the same ID',async()=>{
 const {DemoFlow}=await model(),f=setup(DemoFlow);await f.flow.go('flowers');f.bridges.get('story').context.sourceHash='a'.repeat(64);
 await assert.rejects(()=>f.flow.go('lab'),/photograph|source|hash/i);assert.equal(f.flow.current,'flowers');
});
test('new entry and adapters cannot call native execution or embed an application',async()=>{
 const m=await model();assert.equal(m.sceneSpec('tomato').frame,'story');assert.throws(()=>m.sceneSpec('arbitrary'));
 const html=readFileSync(new URL('../demo.html',import.meta.url),'utf8'),main=readFileSync(new URL('../demo.mjs',import.meta.url),'utf8');
 assert.match(html,/data-leaflab-entry="true"/);assert.match(main,/location\.replace\(demoEntryURL\(location\.hash\)\)/);
 assert.match(main,/id="demo-export"/);assert.match(main,/querySelector\('#export'\)/);
 assert.doesNotMatch(main,/method\s*:\s*['"]POST|\/workshop\/jobs|execute\(/);
 assert.doesNotMatch(main,/contentWindow|createElement\(['"]iframe/);assert.doesNotMatch(html,/<iframe/i);
 assert.match(main,/closest\('button\[data-scene\]'\)/);assert.doesNotMatch(main,/body\.dataset\.scene=/);
});
