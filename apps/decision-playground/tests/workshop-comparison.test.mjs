import test from 'node:test';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';
import * as model from '../workshop-reel-model.mjs';
const vector=(a,b)=>[a,b,...Array(100).fill(0)],source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};
function row(){return {id:'1'.repeat(32),status:'completed',request:{case_id:source.id,kind:'cover',bounds:[100,100,300,300]},source_sha256:source.image.sha256,result:{models:Object.fromEntries(['A','B'].map((arm,i)=>[arm,{model:{checkpoint_sha256:(i?'c':'b').repeat(64)},prediction:{class_id:i,probabilities:i?vector(.2,.8):vector(.7,.3)},branches:{overview_probabilities:i?vector(.3,.7):vector(.9,.1),detail_probabilities:i?vector(.1,.9):vector(.5,.5)}}]))}};}
function control(){const c=row();c.id='2'.repeat(32);c.request={case_id:source.id,kind:'control',bounds:null};c.result.models.A.prediction={class_id:0,probabilities:vector(.8,.2)};c.result.models.B.prediction={class_id:1,probabilities:vector(.4,.6)};return c;}
test('the comparison keeps all102 same-class values, signed gaps and exact control identities',()=>{
 assert.equal(typeof model.comparisonFrame,'function');const f=model.comparisonFrame(row(),control(),0);
 assert.equal(f.differences.length,102);assert.equal(f.agreement,false);assert.equal(f.A.winner,0);assert.equal(f.B.winner,1);
 assert.equal(f.differences[0].A,.7);assert.equal(f.differences[0].B,.2);assert.ok(Math.abs(f.differences[0].gapPP+50)<1e-10);assert.ok(Math.abs(f.A.delta+10)<1e-10);assert.ok(Math.abs(f.B.delta+20)<1e-10);
 const c=control();c.result.models.A.model.checkpoint_sha256='f'.repeat(64);assert.equal(model.comparisonFrame(row(),c,0).A.baseline,null);
 const wrong=control();wrong.source_sha256='e'.repeat(64);assert.equal(model.comparisonFrame(row(),wrong,0).B.baseline,null);
});
test('failed or invalid comparisons have no invented chart values or winners',()=>{
 assert.equal(typeof model.comparisonFrame,'function');const failed={...row(),status:'failed',error:'Generated failure'},f=model.comparisonFrame(failed,control(),0);
 assert.equal(f.A,null);assert.deepEqual(f.differences,[]);assert.equal(f.agreement,null);
 const bad=row();bad.result.models.A.prediction.probabilities[4]=NaN;assert.throws(()=>model.comparisonFrame(bad,control(),0));
});
test('branch balance preserves exact recorded50/50 and independently recomputes both endpoints',()=>{
 assert.equal(typeof model.comparisonMix,'function');const r=row(),f=model.comparisonMix(r,.5);assert.equal(f.recorded,true);assert.deepEqual(f.A.probabilities,r.result.models.A.prediction.probabilities);assert.equal(f.B.winner,1);
 assert.deepEqual(model.comparisonMix(r,0).A.probabilities,r.result.models.A.branches.overview_probabilities);assert.deepEqual(model.comparisonMix(r,1).B.probabilities,r.result.models.B.branches.detail_probabilities);
 assert.ok(Math.abs(model.comparisonMix(r,.25).A.probabilities[0]-.8)<1e-12);assert.equal(model.comparisonMix(r,.25).recorded,false);
});
test('missing or incompatible branches refuse while exact what-if ties remain visible',()=>{
 assert.equal(typeof model.comparisonMix,'function');const r=row();delete r.result.models.B.branches.detail_probabilities;assert.throws(()=>model.comparisonMix(r,.3),/branch/i);
 const mismatch=row();mismatch.result.models.A.branches.detail_probabilities=vector(0,1);assert.throws(()=>model.comparisonMix(mismatch,.5),/branch|final/i);
 for(const a of [-.1,1.1,NaN,Infinity])assert.throws(()=>model.comparisonMix(row(),a));
 const tie=model.comparisonMix(row(),1);assert.equal(tie.A.winner,null);assert.deepEqual(tie.A.ties,[0,1]);
});
test('comparison sessions bind exact source/hash and keep at most three unique same-source receipts',()=>{
 assert.equal(typeof model.comparisonSnapshot,'function');const settings={selected:row().id,classId:0,bounds:[100,100,300,300],mode:'branches',alpha:.3,rack:[row().id,control().id]},s=model.comparisonSnapshot(source,settings);
 const restored=model.restoreComparison(s,source,[row(),control()]);assert.equal(restored.selected,settings.selected);assert.deepEqual(restored.rack,settings.rack);assert.equal(restored.alpha,.3);
 assert.equal(model.restoreComparison(s,{...source,image:{...source.image,sha256:'d'.repeat(64)}},[row(),control()]),null);
 assert.throws(()=>model.comparisonSnapshot(source,{...settings,rack:[row().id,row().id]}));assert.throws(()=>model.comparisonSnapshot(source,{...settings,rack:Array.from({length:4},(_,i)=>String(i+1).repeat(32))}));
 assert.equal(model.restoreComparison({...s,rack:['9'.repeat(32)]},source,[row(),control()]),null);assert.throws(()=>model.comparisonSnapshot(source,{...settings,bounds:[1,1,5,5]}));
});
test('a drawn challenge uses the unchanged microscope plan and refuses invalid geometry or unavailable budget',()=>{
 assert.equal(typeof model.comparisonWindow,'function');const bounds=[100,100,300,300],server={rows:[],remaining:4,ready:{ready:true}},p=model.comparisonWindow(source,bounds,server);
 assert.deepEqual(p.requests.map(r=>r.kind),['original','control','crop','cover']);assert.equal(p.cost,4);assert.equal(p.allowed,true);
 assert.equal(model.comparisonWindow(source,bounds,{...server,remaining:3}).allowed,false);assert.equal(model.comparisonWindow(source,bounds,{...server,ready:{ready:false}}).allowed,false);
 assert.equal(model.comparisonWindow(source,bounds,{rows:p.requests.map(request=>({request})),remaining:0,ready:{ready:false}}).cost,0);
 for(const invalid of [[-1,0,100,100],[0,0,5,5],[0,0,700,700],[1.2,0,80,80]])assert.throws(()=>model.comparisonWindow(source,invalid,server));
});
test('the ambitious comparison is a normal page with real image and branch interactions, not a new native owner',async()=>{
 const view=await import('../workshop-reel.mjs');assert.equal(typeof view.comparisonMarkup,'function');
 const html=view.comparisonMarkup(),labels=html+model.comparisonModels(null).map(m=>m.name).join(' ');for(const text of ['Model Duel','Ordinary teaching','View-matched teaching','MobileNetV3 Small','Class scores','Whole &amp; details','Run A17 + B17','md-wipe','md-balance','md-rack'])assert.ok(labels.includes(text),text);
 const src=readFileSync(new URL('../workshop-reel.mjs',import.meta.url),'utf8'),part=src.slice(src.indexOf('export function connectComparison'));
 assert.ok(part.includes('setPointerCapture'));assert.doesNotMatch(part,/method\s*:\s*['"]POST|\/workshop\/jobs|crypto\.randomUUID|torch|new Worker/);
 const page=readFileSync(new URL('../workshop.html',import.meta.url),'utf8');assert.match(page,/<section id="model-duel" data-lab-panel="compare"/);
});
test('comparison is an allowlisted native section, with no new route or native endpoint',async()=>{
 const {pageURL}=await import('../demo-model.mjs'),{labTools}=await import('../workshop-navigation.mjs');assert.equal(pageURL('lab','compare'),'/workshop#compare');assert.ok(labTools.some(([id])=>id==='compare'));
 const main=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8');assert.match(main,/comparison\?\.close\(\)/);assert.match(main,/comparisonSession/);assert.match(main,/connectComparison/);
});
test('comparison keyboard geometry is integer bounded and resizing never collapses the window',()=>{
 assert.equal(typeof model.comparisonMove,'function');assert.deepEqual(model.comparisonMove(source,[100,100,300,300],'ArrowRight',false),[110,100,310,300]);
 assert.deepEqual(model.comparisonMove(source,[0,0,32,32],'ArrowLeft',true),[0,0,32,32]);assert.deepEqual(model.comparisonMove(source,[467,300,667,500],'ArrowDown',false),[467,300,667,500]);
});
test('the comparison callback revalidates identity and budget and reuses complete windows without native replay',async()=>{
 const sourceCode=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8'),start=sourceCode.indexOf('async function runComparison('),end=sourceCode.indexOf('\nfunction renderSources',start);assert.ok(start>=0&&end>start,'Existing-owner callback missing');
 const calls=[],s={server:{rows:[],remaining:4,ready:{ready:true}},records:new Map(),photo:{sha256:source.image.sha256},bounds:[10,10,110,110]},bounds=[100,100,300,300];
 const run=new Function('state','current','comparisonWindow','renderBounds','execute','show','key',sourceCode.slice(start,end)+';return runComparison;')(s,()=>source,model.comparisonWindow,()=>calls.push('bounds'),async tool=>calls.push(tool),r=>calls.push('show:'+r.id),r=>JSON.stringify(r));
 await assert.rejects(()=>run(bounds,{id:source.id,sha256:'d'.repeat(64)}),/source|photograph|identity/i);assert.deepEqual(calls,[]);
 s.server.remaining=0;await assert.rejects(()=>run(bounds,{id:source.id,sha256:source.image.sha256}),/allowance|budget/i);assert.deepEqual(calls,[]);
 const requests=model.comparisonWindow(source,bounds,{...s.server,remaining:4}).requests;s.server.rows=requests.map((request,i)=>({id:String(i+1).repeat(32),request,status:'completed',source_sha256:source.image.sha256}));s.server.rows.forEach(r=>s.records.set(r.id,r));
 const result=await run(bounds,{id:source.id,sha256:source.image.sha256});assert.equal(result.rowId,'4'.repeat(32));assert.ok(!calls.includes('microscope'));assert.deepEqual(s.bounds,bounds);
});
test('comparison selection follows the actual current receipt, then restoration, then receipt order, never score outcomes',()=>{
 const original={id:'1'.repeat(32),status:'completed',request:{kind:'control'}},edit={id:'2'.repeat(32),status:'completed',request:{kind:'cover'}},later={id:'3'.repeat(32),status:'completed',request:{kind:'paint_keep'}};
 assert.equal(model.initialComparisonSelection([original,edit,later],null,null),edit.id);
 assert.equal(model.initialComparisonSelection([original,edit,later],later.id,edit.id),later.id);
 assert.equal(model.initialComparisonSelection([original,edit,later],'0'.repeat(32),original.id),original.id);
 assert.equal(model.initialComparisonSelection([original],null,null),original.id);assert.equal(model.initialComparisonSelection([],null,null),null);
});
test('malformed completed history stays visibly unavailable rather than breaking the comparison page',()=>{
 assert.equal(model.comparisonRecordStatus({status:'failed',error:'Stopped'}),'failed');
 assert.equal(model.comparisonRecordStatus({status:'completed',result:{models:{}}}),'Response unavailable');
 const r=row();assert.equal(model.comparisonRecordStatus(r),'Different top labels');
 r.result.models.B.prediction=structuredClone(r.result.models.A.prediction);assert.equal(model.comparisonRecordStatus(r),'Same top label');
});
test('deeper comparison controls scroll below both the shared header and instrument navigation',()=>{
 const css=readFileSync(new URL('../workshop-reel.css',import.meta.url),'utf8');assert.ok(/\.md-deeper\{[^}]*scroll-margin-top:84px/.test(css),'The document already budgets shared chrome; add only the68px instrument strip and16px clearance');
});
test('tile comparisons use the same intact-grid control and never the full-PNG baseline',()=>{
 const input=row(),base=control();input.request={case_id:source.id,kind:'tiles',bounds:null,order:[8,1,2,3,4,5,6,7,0]};base.request={case_id:source.id,kind:'tiles',bounds:null,order:[0,1,2,3,4,5,6,7,8]};input.dimensions=base.dimensions=[666,498];
 const f=model.comparisonFrame(input,base,0);assert.equal(f.A.baseline,.8);assert.ok(Math.abs(f.A.delta+10)<1e-10);assert.equal(f.B.baseline,.4);assert.equal(f.compatible,true);
 assert.equal(model.comparisonFrame(input,control(),0).A.baseline,null);const bad=structuredClone(base);bad.dimensions=[667,500];assert.equal(model.comparisonFrame(input,bad,0).A.baseline,null);
 bad.dimensions=[666,498];bad.result.models.B.model.checkpoint_sha256='d'.repeat(64);assert.equal(model.comparisonFrame(input,bad,0).B.baseline,null);
});
test('malformed completed records cannot enter or restore the challenge rack',()=>{
 const bad={...row(),result:{models:{}}},saved=model.comparisonSnapshot(source,{selected:bad.id,classId:0,bounds:[100,100,300,300],mode:'image',alpha:.5,rack:[bad.id]});
 assert.equal(model.comparisonKeepable(row()),true);assert.equal(model.comparisonKeepable(bad),false);assert.equal(model.restoreComparison(saved,source,[bad]),null);
});
test('the agreement badge follows the displayed what-if answers, including exact ties',()=>{
 const frame=model.comparisonFrame(row(),null,0),mix={recorded:false,A:{winner:3},B:{winner:3}};
 assert.deepEqual(model.comparisonAgreement(frame,mix),{label:'What-if: same top label',split:false});mix.B.winner=4;assert.deepEqual(model.comparisonAgreement(frame,mix),{label:'What-if: different top labels',split:true});mix.B.winner=null;assert.deepEqual(model.comparisonAgreement(frame,mix),{label:'What-if: tied top scores',split:false});
 assert.deepEqual(model.comparisonAgreement(frame,null),{label:'Different top labels',split:true});
});
test('pointer coordinates use the SVG transform, including letterboxing and scrolled offsets',()=>{
 const wide={...source,image:{...source.image,width:1200,height:450}},matrix={a:.5,b:0,c:0,d:.5,e:100,f:262.5};
 assert.deepEqual(model.comparisonPoint(wide,{clientX:100,clientY:262.5},matrix),[0,0]);assert.deepEqual(model.comparisonPoint(wide,{clientX:700,clientY:487.5},matrix),[1,1]);
 assert.deepEqual(model.comparisonPoint(wide,{clientX:-10,clientY:900},matrix),[0,1]);assert.throws(()=>model.comparisonPoint(wide,{clientX:1,clientY:2},{a:0,b:0,c:0,d:0,e:0,f:0}));
 const view=readFileSync(new URL('../workshop-reel.mjs',import.meta.url),'utf8');assert.ok(view.includes('comparisonPoint(source,e,svg.getScreenCTM())'),'The pointer handler must use the actual rendered SVG transform');
});
test('an unsubmitted draft remains a draft after page and task restoration',()=>{
 const settings={selected:row().id,classId:0,bounds:[110,100,310,310],mode:'image',alpha:.5,rack:[],editing:true},s=model.comparisonSnapshot(source,settings);
 assert.equal(model.restoreComparison(s,source,[row()]).editing,true);assert.deepEqual(s.bounds,settings.bounds);
 assert.throws(()=>model.comparisonSnapshot(source,{...settings,editing:'yes'}));const legacy={...s};delete legacy.editing;assert.equal(model.restoreComparison(legacy,source,[row()]).editing,false);
 const view=readFileSync(new URL('../workshop-reel.mjs',import.meta.url),'utf8');assert.ok(view.includes('restored?.editing??!selected'));assert.match(view,/comparisonSnapshot\(source,\{selected,classId,bounds,mode,alpha,rack,editing,referenceId,layout\}\)/);
});
test('short desktop windows give space to the photograph without shrinking the main result figures',()=>{
 const css=readFileSync(new URL('../workshop-reel.css',import.meta.url),'utf8');assert.ok(css.includes('@media(min-width:1001px) and (max-height:900px)'));assert.ok(css.includes('height:clamp(250px,37dvh,340px)'));assert.ok(css.includes('min-height:170px'));assert.ok(css.includes('body.leaflab-native.native-lab:has(#model-duel[open]) .demo-header'));
});
test('the live branch balance sits before the large A/B answers, not below them in a disconnected chart',async()=>{
 const {comparisonMarkup}=await import('../workshop-reel.mjs'),html=comparisonMarkup();assert.ok(html.indexOf('id="md-branch-controls"')>=0);assert.ok(html.indexOf('id="md-balance"')<html.indexOf('class="md-arena"'));assert.ok(html.indexOf('id="md-branch-bars"')>html.indexOf('class="md-arena"'));
});
