import test from 'node:test';
import assert from 'node:assert/strict';

test('persistent experiment footer keeps raw-score limits visible and uses the singular test count',async()=>{
 const {experimentMarkup}=await viewModule(),s=duelFixture();s.needed=1;
 const html=experimentMarkup(s),footer=html.slice(html.lastIndexOf('<footer'));
 assert.ok(footer.includes('Raw class scores—not certainty.'),'The persistent footer must disclose what the percentages mean');
 assert.ok(footer.includes('1 new paired test ·'),'A single new input pair is one test');
});
import {existsSync,readFileSync} from 'node:fs';

async function viewModule(){
 assert.ok(existsSync(new URL('../workshop-experiment-view.mjs',import.meta.url)),'Experiment view is not implemented');
 return import('../workshop-experiment-view.mjs');
}
const names=Array.from({length:102},(_,i)=>`flower class ${i}`);
const rowId=i=>(i+1).toString(16).padStart(32,'0');
const measured=(class_id,score,tracked_class_id,tracked_score,baseline_score,delta_pp,label_changed)=>({class_id,score,tracked_class_id,tracked_score,baseline_score,delta_pp,label_changed});
function fixture(kind='scan'){
 const bounds=kind==='scan'?Array.from({length:9},(_,i)=>[(i%3)*100,Math.floor(i/3)*80,(i%3+1)*100,(Math.floor(i/3)+1)*80]):[[0,0,300,240],[30,24,270,216],[60,48,240,192],[90,72,210,168],[120,96,180,144]];
 const steps=bounds.map((b,i)=>({id:`step-${i}`,label:`Sample ${i+1}`,bounds:b,area_fraction:(b[2]-b[0])*(b[3]-b[1])/(300*240),skipped:false,request:{case_id:'reference-1',kind:kind==='scan'?'cover':i?'crop':'control',bounds:kind==='zoom'&&i===0?null:b},row_id:null,status:'missing',A:null,B:null}));
 return {protocol:{schema:'test-protocol',kind,case_id:'reference-1',source_sha256:'a'.repeat(64),width:300,height:240,options:{focus:[.5,.5],protectedBounds:null},steps,requests:steps.map(s=>s.request)},view:{steps,tracked:{A:null,B:null},completed:0,total:steps.length,failed:0,domain:null,firstChanges:{A:null,B:null}},source:{id:'reference-1',title:'The selected photograph',image:{url:'/workshop/source-images/reference-1',width:300,height:240,sha256:'a'.repeat(64)},reference:null,origin:{kind:'upload'}},names,busy:false,pending:null,remaining:31,needed:9,ready:true,reduced:false,selectedStep:'step-0',message:'',error:false,draftBounds:[100,80,200,160]};
}
function complete(s,index=0){
 Object.assign(s.view.steps[index],{row_id:rowId(index),status:'completed',A:measured(1,.7,0,.4,.8,-40,true),B:measured(2,.65,2,.65,.6,5,false)});
 s.view.tracked={A:{class_id:0,score:.8},B:{class_id:2,score:.6}};s.view.domain=[-40,40];s.view.completed++;
 if(s.contextView){
  Object.assign(s.contextView.views[0],{row_id:rowId(10),status:'completed',A:measured(0,.8,0,.8,.8,0,false),B:measured(2,.6,2,.6,.6,0,false)});
  Object.assign(s.contextView.auxiliary,{row_id:rowId(11),status:'completed'});
  s.contextView.completed=s.contextView.views.filter(v=>v.status==='completed').length;
  s.contextView.request_counts={total:4,new:3-s.contextView.completed,reused:s.contextView.completed+1,recorded:0};
  s.needed=s.contextView.request_counts.new;
 }
 return s;
}
test('scanner and zoom commands name the actual students and distinguish cached loading',async()=>{
 const {experimentMarkup}=await viewModule();
 for(const kind of ['scan','zoom']){
  const s=fixture(kind);assert.match(experimentMarkup(s),/Run (scan|zoom ladder) · A17 \+ B17/);
  s.needed=0;for(let i=0;i<s.view.steps.length;i++)complete(s,i);assert.match(experimentMarkup(s),/Load completed (scan|ladder)/);
  s.view.steps[0].status='failed';const failed=experimentMarkup(s);assert.match(failed,/Recorded failure/);assert.doesNotMatch(failed,/Load completed (scan|ladder)/);assert.match(failed,/data-action="run"[^>]*disabled/);
 }
});
function basicDuelFixture(){
 const s=fixture(),bounds=[60,48,240,192];s.protocol.kind='duel';s.protocol.options={bounds};
 s.protocol.steps=['keep','cover'].map(kind=>({id:'duel-'+kind,label:kind==='keep'?'Keep only this window':'Remove this window',bounds:[...bounds],area_fraction:.36,skipped:false,request:{case_id:s.source.id,kind,bounds:[...bounds]},status:'missing',row_id:null,A:null,B:null}));
 s.protocol.requests=s.protocol.steps.map(step=>step.request);s.view.steps=s.protocol.steps;s.view.total=2;s.needed=2;s.selectedStep='duel-keep';s.duelRounds=[];s.activeExperiment=null;return s;
}
function contextFixture(){
 const s=basicDuelFixture(),bounds=[0,0,s.protocol.width,s.protocol.height];
 const whole={id:'duel-control',label:'Whole image · PNG control',bounds,area_fraction:1,skipped:false,
  request:{case_id:s.source.id,kind:'control',bounds:null},status:'missing',row_id:null,A:null,B:null};
 s.contextView={case_id:s.source.id,source_sha256:s.protocol.source_sha256,width:s.protocol.width,height:s.protocol.height,bounds:[...s.protocol.options.bounds],
  views:[whole,...s.view.steps],auxiliary:{...whole,id:'duel-original',label:'Original-byte auxiliary control',
   request:{case_id:s.source.id,kind:'original',bounds:null}},completed:0,total:3,failed:0,
  request_counts:{total:4,new:4,reused:0,recorded:0}};
 s.protocol.requests=[s.contextView.auxiliary.request,whole.request,...s.protocol.requests];s.needed=4;
 return s;
}
function duelFixture(){return contextFixture();}
test('every experiment keeps one original Run with plain model and cost help, never a header/footer duplicate',async()=>{
 const {experimentMarkup}=await viewModule();
 for(const s of [fixture('scan'),fixture('zoom'),duelFixture()]){
  const html=experimentMarkup(s),run=html.match(/<button[^>]*data-action="run"[^>]*>/)?.[0]||'';
  assert.equal((html.match(/data-action="run"/g)||[]).length,1);
  assert.match(run,/aria-describedby="xlab-action-note"/);
  const note=html.match(/<(p|span)\b[^>]*id="xlab-action-note"[^>]*>[\s\S]*?<\/\1>/)?.[0]||'';
  assert.match(note,/A17.*B17/);assert.match(note,/local CPU/);
  assert.doesNotMatch(note,/tabindex|role="button"|data-action|<button|onclick/);
 }
});
test('zero-new-input experiment help describes saved responses and leaves recovery and partial receipts intact',async()=>{
 const {experimentMarkup}=await viewModule();
 for(const kind of ['scan','zoom']){
  const s=fixture(kind);for(let i=0;i<s.view.steps.length;i++)complete(s,i);s.needed=0;
  const html=experimentMarkup(s);assert.match(html,/Load completed/);assert.match(html,/0 new inputs.*[Nn]o models run/);
  s.pending='a'.repeat(32);const pending=experimentMarkup(s);
  assert.match(pending,/data-action="run"[^>]*disabled/);
  assert.doesNotMatch(pending.match(/<button[^>]*data-action="recover"[^>]*>/)?.[0]||'',/disabled|hidden/);
  assert.match(pending,/existing request/i);
 }
 const partial=experimentMarkup(complete(duelFixture(),0));assert.match(partial,/Partial response · 2 of 3/);assert.match(partial,/Complete missing views/);
 const finished=experimentMarkup(complete(complete(duelFixture(),0),1));assert.match(finished,/0 new inputs.*[Nn]o models run/);
 assert.match(finished,/data-action="run"[^>]*disabled[^>]*>Completed/);
});
test('Duel draft status is plain text rather than a second button-like card',()=>{
 const css=readFileSync(new URL('../workshop-experiments.css',import.meta.url),'utf8');
 const rule=css.match(/\.xlab-duel-state\{([^}]*)\}/)?.[1]||'';
 assert.match(rule,/border:0(?:;|$)/);assert.match(rule,/background:transparent(?:;|$)/);assert.match(rule,/border-radius:0(?:;|$)/);
 assert.doesNotMatch(css,/\.xlab-duel-state\[data-draft=true\]\{[^}]*background:(?!transparent)/);
});
test('context experiment presents one question and three primary views with the explicit auxiliary cost',async()=>{
 const {experimentMarkup}=await viewModule(),s=contextFixture(),html=experimentMarkup(s);
 assert.match(html,/How does retaining the selected region or its surroundings change each student/);
 assert.deepEqual([...html.matchAll(/data-context-view="(control|keep|cover)"/g)].map(m=>m[1]),['control','keep','cover']);
 assert.match(html,/Whole image · PNG control/);assert.match(html,/Selected region retained/);assert.match(html,/Surroundings retained/);
 assert.match(html,/original-byte auxiliary/i);assert.match(html,/4 new · 0 reused/);
 assert.equal((html.match(/data-action="run"/g)||[]).length,1);assert.match(html,/Run 3-view comparison/);
 assert.doesNotMatch(html,/xlab-duel-summary-score|\/workshop\/inputs\//);
 assert.match(html,/manual.*not.*segmentation/i);
});
test('context experiment cannot finish when the whole or auxiliary condition is missing',async()=>{
 const {experimentMarkup}=await viewModule(),s=contextFixture();
 for(const [i,view] of s.contextView.views.entries())Object.assign(view,{status:'completed',row_id:rowId(i),
  A:measured(1,.7,1,.7,.7,0,false),B:measured(2,.65,2,.65,.65,0,false)});
 s.contextView.completed=3;s.contextView.auxiliary.status='missing';s.contextView.request_counts={total:4,new:1,reused:3,recorded:0};s.needed=1;
 let html=experimentMarkup(s);assert.match(html,/3 primary views measured/);assert.match(html,/Complete auxiliary check/);
 assert.doesNotMatch(html,/data-action="run"[^>]*disabled/);assert.match(html,/1 new · 3 reused/);
 Object.assign(s.contextView.views[0],{status:'failed',A:null,B:null});s.contextView.completed=2;
 html=experimentMarkup(s);const whole=html.slice(html.indexOf('data-context-view="control"'),html.indexOf('data-context-view="keep"'));
 assert.match(whole,/Failed/);assert.doesNotMatch(whole,/xlab-duel-summary-score/);
 assert.doesNotMatch(html,/Completed response ·/);
});
test('context experiment keeps old geometry and actual responses separate from a new rectangle preview',async()=>{
 const {experimentMarkup}=await viewModule(),s=contextFixture();
 for(const [i,view] of s.contextView.views.entries())Object.assign(view,{status:'completed',row_id:rowId(i),
  A:measured(1,.7,1,.7,.7,0,false),B:measured(2,.65,2,.65,.65,0,false)});
 s.contextView.completed=3;
 const html=experimentMarkup({...s,previewBounds:[80,60,200,180]});
 assert.match(html,/Previous measured input/);assert.match(html,/not this draft/);
 assert.match(html,/Recorded bounds \[60, 48, 240, 192\]/);
 assert.match(html,/Whole-image control · this exact source/);
 assert.match(html,/data-action="run"[^>]*disabled/);
});
test('context inspection opens only actual primary or auxiliary receipts and never executes',async()=>{
 const {mountExperimentLab}=await viewModule(),s=contextFixture(),port=dialogPort(),calls=[];
 for(const [i,view] of [...s.contextView.views,s.contextView.auxiliary].entries())Object.assign(view,{status:'completed',row_id:rowId(i)});
 const lab=mountExperimentLab({root:port.root,onRun:()=>calls.push('run'),onInspect:id=>calls.push(id)});
 lab.render(s);
 port.listeners.click({target:target({action:'inspect',row:rowId(0)})});
 port.listeners.click({target:target({action:'inspect',row:rowId(3)})});
 port.listeners.click({target:target({action:'inspect',row:rowId(20)})});
 assert.deepEqual(calls,[rowId(0),rowId(3)]);
});
test('context source mismatch clears primary attribution and blocks stale receipt inspection',async()=>{
 const {experimentMarkup,mountExperimentLab}=await viewModule(),s=contextFixture();
 for(const [i,view] of s.contextView.views.entries())Object.assign(view,{status:'completed',row_id:rowId(i)});
 s.source.image.sha256='f'.repeat(64);
 const html=experimentMarkup(s);
 assert.match(html,/Source\/protocol mismatch/);
 assert.ok(html.includes('<strong>0<span> / 3</span>'),'Mismatched-source context must not retain completed primary attribution');
 const port=dialogPort(),calls=[],lab=mountExperimentLab({root:port.root,onInspect:id=>calls.push(id)});
 lab.render(s);port.listeners.click({target:target({action:'inspect',row:rowId(0)})});
 assert.deepEqual(calls,[]);
});
test('each experiment exposes one focusable active guide editor without a new execution target',async()=>{
 const {experimentMarkup}=await viewModule();
 for(const [s,target] of [[fixture('scan'),/type="checkbox"[^>]*data-guide-editor/],[fixture('zoom'),/data-focus-plane="true"[^>]*data-guide-editor/],[duelFixture(),/data-duel-plane="true"[^>]*data-guide-editor/]]){
  const html=experimentMarkup(s);assert.equal((html.match(/data-guide-editor/g)||[]).length,1);
  assert.match(html,target);
 }
});
test('duel places its only Run action above the image previews and names both actual students',async()=>{
 const {experimentMarkup}=await viewModule(),html=experimentMarkup(duelFixture()),body=html.indexOf('<div class="xlab-body"');
 assert.equal((html.match(/data-action="run"/g)||[]).length,1);
 assert.ok(html.indexOf('data-action="run"')<body,'Run must be visible beside the draft status, before the long image/result panels');
 assert.match(html,/Run 3-view comparison/);assert.match(html,/A17/);assert.match(html,/B17/);
 const css=readFileSync(new URL('../workshop-experiments.css',import.meta.url),'utf8');
 assert.match(css,/\.xlab-completion-action\{[^}]*display:flex/);
 assert.match(css,/\.xlab-completion-action \.xlab-run\{[^}]*min-height:48px/);
});
test('duel distinguishes not-run, partial and genuinely complete responses',async()=>{
 const {experimentMarkup}=await viewModule(),fresh=experimentMarkup(duelFixture());
 assert.match(fresh,/not run yet/i);assert.doesNotMatch(fresh,/Completed response ·/);
 const partial=experimentMarkup(complete(duelFixture(),0));
 assert.match(partial,/Partial response · 2 of 3/);assert.doesNotMatch(partial,/Completed response ·/);
 assert.match(partial,/Complete missing views/);
 const finished=experimentMarkup(complete(complete(duelFixture(),0),1));
 assert.match(finished,/Completed response · 3 primary views · 6 model responses/);
 assert.match(finished,/data-action="run"[^>]*disabled[^>]*>Completed/);
 assert.doesNotMatch(finished,/ONE SOURCE WINDOW \/ NO MODEL RUNS/);
});
test('duel marks an edited completed window as a draft, never as its completed response',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(complete(duelFixture(),0),1);
 const html=experimentMarkup({...s,previewBounds:[80,60,200,180]}),status=html.match(/data-duel-result-state="true"[^>]*>([^<]*)</)?.[1];
 assert.match(status,/Previous measured input/);assert.doesNotMatch(status,/Completed response ·/);
 assert.match(html,/data-action="run"[^>]*disabled/);
});
test('duel has one source editor and opposite full-canvas previews without invented responses',async()=>{
 const {experimentMarkup}=await viewModule(),s=duelFixture(),html=experimentMarkup(s);
 assert.match(html,/Keep \/ Remove/);assert.match(html,/data-duel-plane=/);
 for(const kind of ['keep','cover'])assert.ok(html.includes(`data-duel-preview="${kind}"`));
 assert.match(html,/clipPath/);assert.match(html,/fill="#808080"/);assert.match(html,/viewBox="0 0 300 240"/);
 assert.match(html,/Draft preview/);assert.match(html,/No score has been substituted/);assert.match(html,/Run 3-view comparison/);
 assert.doesNotMatch(html,/\/workshop\/inputs\//);assert.match(html,/data-action="tighten"/);
});
test('duel draft pixels cannot acquire the last completed scores or input identity',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(complete(duelFixture(),0),1);
 const html=experimentMarkup({...s,previewBounds:[80,60,200,180]});
 assert.match(html,/Previous measured input/);assert.match(html,/not this draft/);assert.match(html,/Recorded bounds \[60, 48, 240, 192\]/);
 assert.match(html,/flower class 1/);assert.match(html,/flower class 2/);assert.match(html,/ORDINARY TEACHING/);assert.match(html,/VIEW-MATCHED TEACHING/);
 assert.ok(html.includes(`/workshop/inputs/${rowId(0)}`));assert.ok(html.includes(`/workshop/inputs/${rowId(1)}`));
 const failed=duelFixture();failed.view.steps[0].status='failed';failed.view.steps[1].status='running';failed.pending=rowId(9);
 assert.match(experimentMarkup(failed),/Failed/);assert.match(experimentMarkup(failed),/Running/);assert.match(experimentMarkup(failed),/data-action="run"[^>]*disabled/);
});
test('a local uncommitted duel draft cannot run the previous declared bounds',async()=>{
 const {experimentMarkup}=await viewModule(),s=duelFixture();
 assert.match(experimentMarkup({...s,previewBounds:[80,60,200,180]}),/data-action="run"[^>]*disabled/);
 const busy=experimentMarkup({...s,busy:true});assert.match(busy,/data-duel-plane="true"[^>]*aria-disabled="true"/);
});
test('actual duel winners are prominent before each preview; draft summaries never invent scores',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(complete(duelFixture(),0),1),html=experimentMarkup(s);
 for(const kind of ['keep','cover']){
  const panel=html.slice(html.indexOf('class="xlab-duel-side xlab-duel-'+kind+'"'));
  const summary=panel.indexOf('class="xlab-duel-summary"'),preview=panel.indexOf('data-duel-preview="'+kind+'"');
  assert.ok(summary>=0&&summary<preview,'Big actual A/B winner summary must precede the preview');
 }
 assert.ok(html.includes('data-duel-summary-step="duel-keep"'));assert.ok(html.includes('70.00%'));
 const draft=experimentMarkup(duelFixture());assert.ok(!draft.includes('class="xlab-duel-summary-score"'),'Unmeasured drafts must not receive a score');
});
test('duel uses one compact header status and horizontal winner rows without reducing main type',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(complete(duelFixture(),0),1);s.message='Both conditions measured. Compare the inputs.';
 const html=experimentMarkup(s),headerEnd=html.indexOf('<div class="xlab-body"'),state=html.indexOf('data-duel-result-state="true"');
 assert.ok(state>=0&&state<headerEnd,'Draft/recorded association belongs in the compact header, not another tall body row');
 assert.equal((html.match(/data-duel-result-state="true"/g)||[]).length,1);
 assert.ok(html.includes('xlab-header-duel'));assert.ok(html.includes('xlab-execution-note'));
 const css=readFileSync(new URL('../workshop-experiments.css',import.meta.url),'utf8');
 assert.ok(css.includes('Short desktop Duel composition'));
 assert.match(css,/\.xlab-duel-summary-arm h4\{[^}]*font:25px/);assert.match(css,/\.xlab-duel-summary-score\{[^}]*font:36px/);
});
test('duel round strip preserves all matching-source rounds and restores by declared index',async()=>{
 const {experimentMarkup,mountExperimentLab}=await viewModule(),s=complete(complete(duelFixture(),0),1),wrong=duelFixture();wrong.protocol.case_id='other';
 s.duelRounds=[{index:0,protocol:s.protocol,view:s.view},{index:1,protocol:wrong.protocol,view:wrong.view},{index:2,protocol:duelFixture().protocol,view:duelFixture().view}];s.activeExperiment=0;
 const html=experimentMarkup(s);assert.match(html,/data-round-index="0"/);assert.match(html,/data-round-index="2"/);assert.doesNotMatch(html,/data-round-index="1"/);
 const port=dialogPort(),calls=[],lab=mountExperimentLab({root:port.root,onRun:()=>calls.push('run'),onRestore:index=>calls.push(index)});lab.render(s);
 port.listeners.click({target:target({action:'restore-round',index:'2'})});assert.deepEqual(calls,[2]);
 lab.render({...s,busy:true});port.listeners.click({target:target({action:'restore-round',index:'0'})});assert.deepEqual(calls,[2]);
});
test('empty scan retains all linked cells without fabricated zeros or input receipts',async()=>{
 const {experimentMarkup}=await viewModule(),s=fixture(),before=structuredClone(s),html=experimentMarkup(s);
 assert.equal((html.match(/data-map-step=/g)||[]).length,18);assert.match(html,/Not measured/);assert.match(html,/Scale unavailable/);
 assert.doesNotMatch(html,/data-delta-pp=|\/workshop\/inputs\//);assert.deepEqual(s,before);
 assert.match(html,/role="button" tabindex="0"/);assert.match(html,/Run scan/);
});
test('measured maps name each arm’s baseline and share one signed percentage-point domain',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(fixture()),html=experimentMarkup(s);
 assert.match(html,/Tracking: flower class 0/);assert.match(html,/Tracking: flower class 2/);
 assert.match(html,/Shared symmetric scale/);assert.match(html,/−40\.00 to \+40\.00 pp/);
 assert.match(html,/data-delta-pp="-40"/);assert.match(html,/data-delta-pp="5"/);
 assert.match(html,/−40\.00 pp/);assert.match(html,/\+5\.00 pp/);assert.match(html,new RegExp(`/workshop/inputs/${rowId(0)}`));
 assert.match(html,/Actual covered input/);assert.match(html,/not attention/);
});
test('failed, skipped, pending and zero measurements remain visibly different',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(fixture());
 Object.assign(s.view.steps[0].A,{delta_pp:0,tracked_score:.8,label_changed:false});
 s.view.steps[1].status='failed';s.view.steps[2].status='skipped';s.view.steps[2].skipped=true;s.view.steps[3].status='running';s.view.steps[4].status='invalid';
 const html=experimentMarkup(s);assert.match(html,/data-delta-pp="0"/);assert.match(html,/0\.00 pp/);
 for(const status of ['failed','skipped','running','invalid'])assert.ok(html.includes(`data-status="${status}"`));
 assert.match(html,/Not measured/);assert.match(html,/Protected/);assert.match(html,/Invalid receipt/);
});
test('a completed winner without a control shows its actual winner, not an invented delta',async()=>{
 const {experimentMarkup}=await viewModule(),s=fixture();
 Object.assign(s.view.steps[0],{row_id:rowId(0),status:'completed',A:measured(4,.73,null,null,null,null,null),B:measured(5,.82,null,null,null,null,null)});s.view.completed=1;
 const html=experimentMarkup(s);assert.match(html,/flower class 4/);assert.match(html,/73\.00%/);assert.match(html,/Control unavailable/);
 assert.doesNotMatch(html,/data-delta-pp=|NaN|undefined/);
});
test('zoom shows actual areas, real completed filmstrip and fixed tracked-score plots',async()=>{
 const {experimentMarkup}=await viewModule(),s=fixture('zoom');
 for(let i=0;i<5;i++)complete(s,i);s.selectedStep='step-1';s.view.firstChanges.A=s.view.steps[1];
 const html=experimentMarkup(s);assert.equal((html.match(/data-zoom-boundary=/g)||[]).length,5);
 assert.match(html,/Actual area: 64\.00%/);assert.match(html,/data-area-fraction="0\.64"/);
 assert.equal((html.match(/data-film-step=/g)||[]).length,5);assert.match(html,/data-action="scrub"/);
 assert.match(html,/First observed sampled change/);assert.match(html,/not an exact decision boundary/);
 assert.match(html,/REPLAY · MEASURED RESULTS ONLY/);assert.match(html,/Tracked whole-image class score/);
 assert.match(html,/aria-label="Horizontal focal point/);assert.match(html,/aria-label="Vertical focal point/);
});
test('running freezes configuration and Run but preserves Stop, Close and completed selection',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(fixture());s.busy=true;
 const html=experimentMarkup(s);assert.match(html,/data-action="run"[^>]*disabled/);assert.match(html,/data-action="protect"[^>]*disabled/);
 assert.doesNotMatch(html,/data-action="stop"[^>]*disabled/);assert.doesNotMatch(html,/data-action="close"[^>]*disabled/);
 assert.match(html,/Stop after this pair/);assert.match(html,/data-map-step="step-0"/);
 const z=complete(fixture('zoom'));z.pending=rowId(8);assert.match(experimentMarkup(z),/data-action="recover"(?![^>]*disabled)/);
});
test('return-to-trial names its actual action and waits for running/pending ownership',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(fixture());
 assert.match(experimentMarkup(s),/Return to this completed trial ↗/);
 for(const state of [{busy:true},{pending:rowId(8)}])assert.match(experimentMarkup({...s,...state}),/data-action="inspect"[^>]*disabled/);
});
test('zoom markup has balanced grid and shell containers',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(fixture('zoom'));let depth=0;
 for(const tag of experimentMarkup(s).match(/<\/?div\b[^>]*>/g)||[]){depth+=tag.startsWith('</')?-1:1;assert.ok(depth>=0,'An extra closing div was emitted');}
 assert.equal(depth,0);
});
test('source mismatch refuses substitute-image attribution and no missing value becomes zero',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(fixture());s.source.image.sha256='b'.repeat(64);
 const html=experimentMarkup(s);assert.match(html,/Source\/protocol mismatch/);assert.match(html,/data-action="run"[^>]*disabled/);
 assert.doesNotMatch(html,/data-delta-pp=|\/workshop\/inputs\//);
});
test('source and model names are escaped; status/error and scope remain explicit',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(fixture());s.source.title='<img onerror="bad">';s.names[0]='<script>bad</script>';s.error=true;s.message='Receipt failed <unsafe>';
 const html=experimentMarkup(s);assert.match(html,/&lt;img onerror=&quot;bad&quot;&gt;/);assert.match(html,/&lt;script&gt;bad&lt;\/script&gt;/);
 assert.doesNotMatch(html,/<script>|<img onerror/);assert.match(html,/role="alert"/);assert.match(html,/uncalibrated/);assert.match(html,/102 flower classes/);
});
test('view has no source execution or persistence and styles retain large controls/reduced motion',async()=>{
 await viewModule();const js=readFileSync(new URL('../workshop-experiment-view.mjs',import.meta.url),'utf8'),css=readFileSync(new URL('../workshop-experiments.css',import.meta.url),'utf8');
 assert.doesNotMatch(js,/\bfetch\s*\(|localStorage|sessionStorage|\/workshop\/jobs|new Worker|\.animate\(/);
 assert.match(css,/font-size:\s*18px/);assert.match(css,/prefers-reduced-motion/);assert.match(css,/xlab-reduced/);assert.match(css,/overflow:\s*auto/);
});

// Only the native dialog port is substituted; rendering/callback routing use real code.
function dialogPort(){
 const listeners={},focus=[],nodes=new Map(),opener={isConnected:true,disabled:false,focus:()=>focus.push('opener')};
 const node=key=>{if(!nodes.has(key))nodes.set(key,{dataset:{},textContent:'',setAttribute(){},focus:()=>focus.push(key)});return nodes.get(key);};
 const classes=new Set();
 const root={open:false,innerHTML:'',dataset:{},ownerDocument:{activeElement:opener},classList:{add:x=>classes.add(x),toggle:(x,on)=>on?classes.add(x):classes.delete(x)},setAttribute(){},contains:()=>false,querySelector:s=>node(s),querySelectorAll:()=>[],addEventListener:(name,fn)=>listeners[name]=fn,showModal(){this.open=true;},close(){this.open=false;listeners.close?.({});}};
 return {root,listeners,focus};
}
function target(dataset){return {dataset,disabled:false,focus(){},closest(selector){if(selector.includes('data-action')&&dataset.action||selector.includes('data-step')&&dataset.step)return this;return null;}};}
test('mount routes selection/inspection/configuration without running a model and closes once',async()=>{
 const {mountExperimentLab}=await viewModule(),port=dialogPort(),calls=[],s=complete(fixture());
 const lab=mountExperimentLab({root:port.root,onSelect:id=>calls.push(['select',id]),onInspect:id=>calls.push(['inspect',id]),onConfigure:(...args)=>calls.push(['configure',...args]),onRun:()=>calls.push(['run']),onClose:()=>calls.push(['close'])});
 lab.render(s);lab.open();assert.equal(port.root.open,true);assert.ok(port.focus.length);
 port.listeners.click({target:target({step:'step-0'})});port.listeners.click({target:target({action:'inspect',row:rowId(0)})});
 assert.deepEqual(calls,[['select','step-0'],['inspect',rowId(0)]]);
 port.listeners.change({target:{dataset:{action:'protect'},checked:true}});assert.deepEqual(calls.at(-1),['configure','scan',{focus:[.5,.5],protectedBounds:s.draftBounds}]);
 lab.close();assert.equal(calls.filter(c=>c[0]==='close').length,1);assert.equal(port.root.open,false);
});
test('replay advances only completed steps through onSelect and never calls Run',async t=>{
 const {mountExperimentLab}=await viewModule(),port=dialogPort(),s=complete(complete(fixture('zoom'),0),2),calls=[];
 t.mock.timers.enable({apis:['setInterval']});
 const lab=mountExperimentLab({root:port.root,onRun:()=>calls.push('run'),onSelect:id=>{calls.push(id);s.selectedStep=id;lab.render(s);}});
 lab.render(s);lab.open();port.listeners.click({target:target({action:'play'})});t.mock.timers.tick(2000);
 assert.ok(calls.includes('step-2'));assert.ok(!calls.includes('step-1'));assert.ok(!calls.includes('run'));
 lab.close();const count=calls.length;t.mock.timers.tick(6000);assert.equal(calls.length,count);
});

test('one quick scrub/play is in the sticky footer; idle Stop/Recover are hidden',async()=>{
 const {experimentMarkup}=await viewModule(),s=complete(complete(fixture('zoom'),0),1),html=experimentMarkup(s),footer=html.slice(html.indexOf('<footer'));
 assert.equal((html.match(/data-action="scrub"/g)||[]).length,1);assert.equal((html.match(/data-action="play"/g)||[]).length,1);
 assert.ok(footer.includes('data-action="scrub"'),'Scrub must be directly reachable in the fixed footer');
 assert.ok(footer.includes('data-action="play"'),'Play must be directly reachable in the fixed footer');
 assert.match(footer,/data-action="stop"[^>]*hidden/);assert.match(footer,/data-action="recover"[^>]*hidden/);
 assert.ok(html.includes('data-film-step="step-0"'),'The body retains the complete filmstrip');
});

// A small DOM port models node attachment, not browser pointer internals.
// The actual markup is still generated by experimentMarkup; Main owns browser proof.
function rangeDialogPort(){
 let document;const listeners={};
 class Node{
  constructor(name,attrs={},text=null){this.nodeName=name;this.nodeType=text===null?1:3;this.nodeValue=text;this.attrs={...attrs};this.value=attrs.value||'';this.type=attrs.type;this.childNodes=[];this.parentNode=null;this.dataset=Object.fromEntries(Object.entries(attrs).filter(([key])=>key.startsWith('data-')).map(([key,value])=>[key.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase()),value]));}
  get attributes(){return Object.entries(this.attrs).map(([name,value])=>({name,value}));}
  get firstElementChild(){return this.childNodes.find(node=>node.nodeType===1)||null;}
  get textContent(){return this.nodeType===3?this.nodeValue:this.childNodes.map(node=>node.textContent).join('');}
  set textContent(value){this.childNodes=[];this.appendChild(new Node('#text',{},value));}
  get isConnected(){return root.contains(this);}
  getAttribute(name){return this.attrs[name]??null;}
  hasAttribute(name){return this.attrs[name]!==undefined;}
  setAttribute(name,value){this.attrs[name]=String(value);}
  removeAttribute(name){delete this.attrs[name];}
  appendChild(node){node.parentNode=this;this.childNodes.push(node);return node;}
  insertBefore(node,reference){if(!reference)return this.appendChild(node);node.parentNode=this;this.childNodes.splice(this.childNodes.indexOf(reference),0,node);return node;}
  remove(){if(this.parentNode){const parent=this.parentNode;parent.childNodes.splice(parent.childNodes.indexOf(this),1);this.parentNode=null;}}
  replaceWith(node){const parent=this.parentNode,index=parent.childNodes.indexOf(this);parent.childNodes[index]=node;node.parentNode=parent;this.parentNode=null;}
  contains(node){return this===node||this.childNodes.some(child=>child.contains(node));}
  closest(selector){for(let node=this;node;node=node.parentNode){if(selector.startsWith('[')){const attr=selector.slice(1,-1);if(node.hasAttribute(attr))return node;}}return null;}
  setPointerCapture(id){this.captured=id;}
  releasePointerCapture(){this.captured=null;}
  cloneNode(deep){const copy=new Node(this.nodeName,this.attrs,this.nodeValue);if(deep)for(const child of this.childNodes)copy.appendChild(child.cloneNode(true));return copy;}
  isEqualNode(other){return Boolean(other)&&this.nodeName===other.nodeName&&this.nodeValue===other.nodeValue&&JSON.stringify(Object.entries(this.attrs).sort())===JSON.stringify(Object.entries(other.attrs).sort())&&this.childNodes.length===other.childNodes.length&&this.childNodes.every((child,i)=>child.isEqualNode(other.childNodes[i]));}
  querySelectorAll(selector){const match=node=>selector.startsWith('.')?(node.attrs.class||'').split(' ').includes(selector.slice(1)):(()=>{const result=selector.match(/^\[([^=\]]+)(?:="([^"]*)")?\]$/);return result&&node.attrs[result[1]]!==undefined&&(result[2]===undefined||node.attrs[result[1]]===result[2]);})();return this.childNodes.flatMap(child=>[...(match(child)?[child]:[]),...child.querySelectorAll(selector)]);}
  querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
  focus(){document.activeElement=this;}
 }
 const element=(name,attrs,...children)=>{const node=new Node(name,attrs);for(const child of children)node.appendChild(typeof child==='string'?new Node('#text',{},child):child);return node;};
 function parsed(markup){
  const ranges=action=>{const tag=markup.match(new RegExp('<input[^>]*data-action="'+action+'"[^>]*>'))?.[0];if(!tag)return element('SPAN',{});const attrs=Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(match=>[match[1],match[2]]));return element('LABEL',{},action,element('INPUT',attrs));};
  const duel=markup.includes('data-kind="duel"'),nodes=duel?[element('SVG',{'data-duel-plane':'true','data-focus-key':'duel-plane'},element('RECT',{'data-duel-window':'source',x:'60',y:'48',width:'180',height:'144'})),element('RECT',{'data-duel-window':'keep',x:'60',y:'48',width:'180',height:'144'}),element('RECT',{'data-duel-window':'cover',x:'60',y:'48',width:'180',height:'144'}),element('P',{'data-duel-bounds':'true'},'Bounds'),element('P',{'data-duel-result-state':'true'},'State')]:[ranges('focus-x'),ranges('focus-y')];
  const actual=markup.match(/<img class="xlab-actual-input" src="([^"]+)"/);
  return element('DIV',{class:'xlab-shell'},element('HEADER',{},'Heading'),element('DIV',{'data-scroll-key':'body'},element('SECTION',{},...nodes),element('DIV',{'data-visual-copy':'true'},markup),element('IMG',{class:'xlab-actual-input',src:actual?.[1]||''}),element('SVG',{class:'xlab-track'})),element('FOOTER',{},ranges('scrub')));
 }
 const root=element('DIALOG',{});let writes=0;
 Object.defineProperty(root,'innerHTML',{set(markup){writes++;for(const child of [...this.childNodes])child.remove();this.appendChild(parsed(markup));}});
 const frames=new Map();let frameId=0;
 root.ownerDocument=document={activeElement:null,defaultView:{requestAnimationFrame:callback=>{frames.set(++frameId,callback);return frameId;},cancelAnimationFrame:id=>frames.delete(id)},createElement(name){assert.equal(name,'template');return {content:null,set innerHTML(markup){this.content=element('FRAGMENT',{},parsed(markup));}};}};
 root.classList={add(){},toggle(){}};root.addEventListener=(name,fn)=>listeners[name]=fn;root.open=false;root.showModal=()=>root.open=true;root.close=()=>{root.open=false;listeners.close?.({});};
 return {root,listeners,frames,flush(){const queued=[...frames.values()];frames.clear();queued.forEach(callback=>callback());},writes:()=>writes,range:action=>root.querySelectorAll('[data-focus-key]').find(node=>node.dataset.action===action),visuals:()=>root.querySelector('[data-visual-copy]').textContent};
}
test('duel pointer preview is frame-coalesced and commits once on release, never Run',async()=>{
 const {mountExperimentLab}=await viewModule(),port=rangeDialogPort(),s=duelFixture(),calls=[];
 const lab=mountExperimentLab({root:port.root,onRun:()=>calls.push('run'),onConfigure:(kind,options)=>calls.push([kind,options])});lab.render(s);lab.open();
 const plane=port.root.querySelector('[data-duel-plane]');assert.ok(plane,'The source gesture plane is required');plane.getBoundingClientRect=()=>({left:0,top:0,width:300,height:240});
 const event=(x,y)=>({target:plane,button:0,pointerId:7,clientX:x,clientY:y,preventDefault(){}});
 port.listeners.pointerdown(event(10,20));port.listeners.pointermove(event(100,80));port.listeners.pointermove(event(120,100));
 assert.equal(calls.length,0);assert.equal(port.frames.size,1);port.flush();
 assert.equal(port.root.querySelector('[data-duel-window]').getAttribute('x'),'10');assert.ok(port.root.contains(plane));assert.equal(port.writes(),1);
 assert.match(port.root.querySelector('[data-duel-result-state]').textContent,/Draft|Previous measured/);
 port.listeners.pointerup(event(140,120));assert.deepEqual(calls,[['duel',{bounds:[10,20,140,120]}]]);assert.equal(port.frames.size,0);
});
test('duel source coordinates prefer the inverse SVG matrix over the bordered viewport',async()=>{
 const {mountExperimentLab}=await viewModule(),port=rangeDialogPort(),s=duelFixture(),calls=[];
 const lab=mountExperimentLab({root:port.root,onConfigure:(_,options)=>calls.push(options.bounds)});lab.render(s);lab.open();
 const plane=port.root.querySelector('[data-duel-plane]');plane.getScreenCTM=()=>({a:.5,b:0,c:0,d:.5,e:11,f:21});plane.getBoundingClientRect=()=>({left:10,top:20,width:152,height:122});
 const event=(x,y)=>({target:plane,button:0,pointerId:8,clientX:11+.5*x,clientY:21+.5*y,preventDefault(){}});
 port.listeners.pointerdown(event(60,60));port.listeners.pointerup(event(220,180));assert.deepEqual(calls,[[60,60,220,180]]);
});
test('cancelled duel gestures drop pending frames and never configure or run',async()=>{
 const {mountExperimentLab}=await viewModule(),port=rangeDialogPort(),s=duelFixture(),calls=[];
 const lab=mountExperimentLab({root:port.root,onRun:()=>calls.push('run'),onConfigure:()=>calls.push('configure')});lab.render(s);lab.open();
 const plane=port.root.querySelector('[data-duel-plane]');plane.getBoundingClientRect=()=>({left:0,top:0,width:300,height:240});
 port.listeners.pointerdown({target:plane,button:0,pointerId:3,clientX:5,clientY:10,preventDefault(){}});
 port.listeners.click({target:target({action:'run'})});assert.deepEqual(calls,[],'Run is blocked until the gesture is committed');
 port.listeners.pointercancel({pointerId:3});assert.equal(port.frames.size,0);port.flush();assert.deepEqual(calls,[]);
});
test('duel keyboard and Tighten keep valid integer bounds and exact duel-only options',async()=>{
 const {mountExperimentLab}=await viewModule(),port=rangeDialogPort(),s=duelFixture(),calls=[];
 const lab=mountExperimentLab({root:port.root,onRun:()=>calls.push('run'),onConfigure:(kind,options)=>{assert.equal(kind,'duel');assert.deepEqual(Object.keys(options),['bounds']);calls.push(options.bounds);s.protocol.options=options;lab.render(s);}});lab.render(s);lab.open();
 port.listeners.click({target:target({action:'tighten'})});assert.ok(calls.length,'Tighten should configure a smaller draft');
 assert.equal(calls[0][2]-calls[0][0],126);assert.equal(calls[0][3]-calls[0][1],101);
 const plane=port.root.querySelector('[data-duel-plane]'),before=[...calls.at(-1)];
 port.listeners.keydown({target:plane,key:'ArrowRight',shiftKey:false,preventDefault(){}});assert.equal(calls.at(-1)[0],before[0]+10);
 port.listeners.keydown({target:plane,key:'ArrowUp',shiftKey:true,preventDefault(){}});assert.equal(calls.at(-1)[3],before[3]-10);
 for(let i=0;i<10;i++)port.listeners.click({target:target({action:'tighten'})});
 for(const bounds of calls){assert.ok(bounds.every(Number.isInteger));assert.ok(bounds[2]-bounds[0]>=32&&bounds[3]-bounds[1]>=32);}
 assert.ok(!calls.includes('run'));
});
test('ordinary selection preserves image and graph nodes rather than replacing the dialog',async()=>{
 const {mountExperimentLab}=await viewModule(),port=rangeDialogPort(),s=complete(complete(fixture('zoom'),0),1);
 const lab=mountExperimentLab({root:port.root});lab.render(s);lab.open();const image=port.root.querySelector('.xlab-actual-input'),graph=port.root.querySelector('.xlab-track');
 lab.render({...s,selectedStep:'step-1'});assert.equal(port.root.querySelector('.xlab-actual-input'),image);assert.equal(port.root.querySelector('.xlab-track'),graph);assert.equal(image.getAttribute('src'),'/workshop/inputs/'+rowId(1));assert.equal(port.writes(),1);
});
for(const action of ['focus-x','focus-y','scrub'])test(`${action} stays attached through repeated input renders while linked visuals update`,async()=>{
 const {mountExperimentLab}=await viewModule(),port=rangeDialogPort(),s=fixture('zoom'),calls=[];
 for(let i=0;i<5;i++)complete(s,i);
 const lab=mountExperimentLab({root:port.root,onRun:()=>calls.push('run'),onConfigure:(_,options)=>{s.protocol.options=options;lab.render(s);},onSelect:id=>{s.selectedStep=id;lab.render(s);}});
 lab.render(s);lab.open();const range=port.range(action);port.root.ownerDocument.activeElement=range;
 const ancestors=[];for(let node=range;node&&node!==port.root;node=node.parentNode)ancestors.push(node);
 for(const value of action==='scrub'?['1','3','4']:['65','70','80']){
  range.value=value;port.listeners.input({target:range});
  assert.ok(port.root.contains(range),'The native range must not be detached during its input event');
  assert.ok(ancestors.every(node=>port.root.contains(node)),'The range ancestors must also remain attached');
  assert.equal(port.writes(),1,'Live interaction must not replace root.innerHTML');
  if(action==='scrub')assert.ok(port.visuals().includes(`/workshop/inputs/${rowId(Number(value))}`),'Selected actual input updates before release');
  else assert.ok(port.visuals().includes(`${action==='focus-x'?'Horizontal':'Vertical'} ${value}%`),'Focal geometry updates before release');
 }
 assert.equal(range.value,action==='scrub'?'4':'80');assert.equal(calls.length,0);
});
test('closed history restore resets native range values instead of preserving the old drag',async()=>{
 const {mountExperimentLab}=await viewModule(),port=rangeDialogPort(),s=fixture('zoom');
 const lab=mountExperimentLab({root:port.root,onConfigure:(_,options)=>{s.protocol.options=options;lab.render(s);}});
 lab.render(s);lab.open();const old=port.range('focus-x');port.root.ownerDocument.activeElement=old;old.value='80';port.listeners.input({target:old});lab.close();
 lab.render(fixture('zoom'));assert.equal(port.range('focus-x').value,'50');assert.notEqual(port.range('focus-x'),old);
});
test('focal pointer uses the displayed portrait image, not letterbox margins',async()=>{
 const {mountExperimentLab}=await viewModule(),port=dialogPort(),s=fixture('zoom'),calls=[];
 s.protocol.width=s.source.image.width=100;s.protocol.height=s.source.image.height=200;
 const lab=mountExperimentLab({root:port.root,onConfigure:(_,options)=>calls.push(options.focus)});lab.render(s);
 const plane={querySelector:()=>({getBoundingClientRect:()=>({left:10,top:20,width:400,height:200})})};
 const click=(x,y)=>port.listeners.pointerdown({button:0,clientX:x,clientY:y,target:{closest:selector=>selector==='[data-focus-plane]'?plane:null}});
 click(160.4,120);assert.ok(Math.abs(calls[0][0]-.004)<1e-10,'Visible portrait left edge must map near 0%, not 23%');assert.equal(calls[0][1],.5);
 click(20,120);assert.equal(calls.length,1,'Clicking the left letterbox margin must not configure a focal point');
 click(260,220);assert.deepEqual(calls[1],[1,1]);
});
test('a deferred old close event cannot close a newly reopened history view',async()=>{
 const {mountExperimentLab}=await viewModule(),port=dialogPort(),events=[],calls=[];
 port.root.close=function(){if(!this.open)return;this.open=false;events.push(()=>port.listeners.close({}));};
 const lab=mountExperimentLab({root:port.root,onClose:()=>{calls.push('close');lab.close();}});
 lab.render(fixture('zoom'));lab.open();lab.close();assert.equal(calls.length,1);
 const next=fixture('scan');next.source.title='Another retained history';lab.render(next);lab.open();
 events.shift()();assert.equal(port.root.open,true,'Stale native close must not dismiss the reopened instrument');assert.equal(calls.length,1);
 lab.close();assert.equal(calls.length,2);
});
