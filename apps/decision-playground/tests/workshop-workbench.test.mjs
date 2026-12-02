import test from 'node:test';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';import * as model from '../workshop-reel-model.mjs';
const vector=(a,b)=>[a,b,...Array(100).fill(0)],source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};
function record(id='1',kind='cover'){return {id:id.repeat(32),status:'completed',source_sha256:source.image.sha256,request:{case_id:source.id,kind,bounds:kind==='control'?null:[100,100,300,300]},dimensions:[667,500],result:{models:Object.fromEntries(['A','B'].map((a,i)=>[a,{model:{checkpoint_sha256:(i?'c':'b').repeat(64)},prediction:{class_id:i,probabilities:i?vector(.2,.8):vector(.7,.3)}}]))}};}
function reference(){const r=record('2','control');r.result.models.A.prediction={class_id:1,probabilities:vector(.1,.9)};r.result.models.B.prediction={class_id:1,probabilities:vector(.4,.6)};return r;}
test('a two-version comparison reports reference and changed answers for each fixed student',()=>{
 assert.equal(typeof model.comparisonPair,'function');const p=model.comparisonPair(record(),reference(),0);assert.equal(p.compatible,true);assert.equal(p.identical,false);assert.equal(p.A.referenceWinner,1);assert.equal(p.A.winner,0);assert.equal(p.A.labelChanged,true);assert.ok(Math.abs(p.A.deltaPP-60)<1e-9);assert.ok(Math.abs(p.B.deltaPP+20)<1e-9);assert.equal(p.B.labelChanged,false);assert.equal(p.B.referenceScore,.6);assert.equal(p.B.score,.8);
 const same=model.comparisonPair(record(),record(),0);assert.equal(same.identical,true);assert.equal(same.A.deltaPP,0);
});
test('cross-source, changed checkpoints and failed or malformed references never acquire invented pair values',()=>{
 assert.equal(typeof model.comparisonPair,'function');for(const mutate of [r=>r.request.case_id='other',r=>r.source_sha256='d'.repeat(64),r=>r.result.models.B.model.checkpoint_sha256='d'.repeat(64),r=>r.status='failed',r=>r.result.models.A.prediction.probabilities[1]=NaN]){const r=reference();mutate(r);const p=model.comparisonPair(record(),r,0);assert.equal(p.compatible,false);assert.equal(p.A,null);assert.equal(p.B,null);assert.ok(p.reason.length>8);}
 assert.equal(model.comparisonPair(record(),null,0).compatible,false);assert.throws(()=>model.comparisonPair(record(),reference(),102));
});
test('pinned input and paired/overlay layout restore only against the exact compatible source',()=>{
 const row=record(),ref=reference(),settings={selected:row.id,classId:0,bounds:[100,100,300,300],mode:'image',alpha:.5,rack:[],editing:false,referenceId:ref.id,layout:'paired'},s=model.comparisonSnapshot(source,settings);
 assert.equal(s.referenceId,ref.id);assert.equal(s.layout,'paired');assert.equal(model.restoreComparison(s,source,[row,ref]).referenceId,ref.id);
 assert.equal(model.restoreComparison({...s,referenceId:'9'.repeat(32)},source,[row,ref]),null);ref.result.models.A.model.checkpoint_sha256='d'.repeat(64);assert.equal(model.restoreComparison(s,source,[row,ref]),null);
 assert.throws(()=>model.comparisonSnapshot(source,{...settings,layout:'new-model'}));
 const old={...s};delete old.referenceId;delete old.layout;assert.ok(model.restoreComparison(old,source,[row]));
});
test('paired photo panes and accessible reference controls have no model transport of their own',async()=>{
 const {comparisonMarkup}=await import('../workshop-reel.mjs'),html=comparisonMarkup();for(const id of ['md-version-stage','md-reference-image','md-changed-image','md-reference-select','md-reference-reset','md-layout','md-drop-dock'])assert.ok(html.includes('id="'+id+'"'),id);
 assert.match(html,/data-md-drop="reference"/);assert.match(html,/data-md-drop="selected"/);
 const view=readFileSync(new URL('../workshop-reel.mjs',import.meta.url),'utf8');assert.match(view,/comparisonPair\(/);assert.match(view,/referenceId/);assert.doesNotMatch(view,/method\s*:\s*['"]POST|\/workshop\/jobs|crypto\.randomUUID/);
});
test('Flowers primary navigation has three jobs while all older destinations remain secondary',async()=>{
 const nav=await import('../demo-model.mjs');assert.equal(typeof nav.demoDestinations,'function');const x=nav.demoDestinations('flowers');assert.deepEqual(x.primary.map(d=>d.id),['lab','compare','anatomy']);assert.deepEqual(x.secondary.map(d=>d.id),['flowers','branches','study','mixer']);assert.equal(nav.demoDestinations('tomato').primary[0].id,'tomato');assert.equal(x.primary[1].tool,'compare');assert.equal(nav.pageURL('anatomy','compare'),'/workshop#anatomy');assert.deepEqual(nav.pageScene('#anatomy','lab'),{scene:'anatomy',tool:'compare'});
});
test('answer anatomy admits ten identical actual captures, never generated teacher or per-tile scores',()=>{
 assert.equal(typeof model.comparisonCaptures,'function');const r=record();for(const arm of ['A','B'])r.result.models[arm].views=Array.from({length:10},(_,i)=>({index:i,kind:i?'detail':'overview',width:224,height:224,mime:'image/png',rgb_sha256:'a'.repeat(64),data_base64:'aGVsbG8=',bounds:[0,0,200,200]}));assert.equal(model.comparisonCaptures(r).available,true);assert.equal(model.comparisonCaptures(r).views.length,10);
 r.result.models.B.views[2].data_base64='d29ybGQ=';assert.equal(model.comparisonCaptures(r).available,false);assert.equal(model.comparisonCaptures({...r,status:'failed'}).available,false);
});
test('exact branch endpoints are named saved branch outputs rather than new final-model results',()=>{
 const frame={agreement:false},mix={recorded:false,detailWeight:0,A:{winner:1},B:{winner:1}};assert.equal(model.comparisonAgreement(frame,mix).label,'Whole-view: same top label');mix.detailWeight=1;assert.equal(model.comparisonAgreement(frame,mix).label,'Pooled details: same top label');mix.detailWeight=.3;assert.match(model.comparisonAgreement(frame,mix).label,/What-if/);
});
test('opening the Response Reel follows the current actual input before older reel memory',()=>{
 assert.equal(typeof model.reelOpeningIndex,'function');const rows=[record('1'),record('2'),record('3')];assert.equal(model.reelOpeningIndex(rows,rows[1].id,rows[0].id),1);assert.equal(model.reelOpeningIndex(rows,'f'.repeat(32),rows[0].id),0);assert.equal(model.reelOpeningIndex(rows,null,null),2);
});
test('the shared model summary distinguishes local work from saved pages and exhausted allowance',async()=>{
 const nav=await import('../demo-model.mjs');assert.equal(typeof nav.executionSummary,'function');const x=nav.executionSummary({task:'flowers',remaining:0,limit:64,execution:'idle',models:[{name:'A17 · Ordinary teaching',available:true},{name:'B17 · View-matched teaching',available:true}]},'lab');assert.match(x.title,/No models running/);assert.match(x.allowance,/64.*64/);assert.equal(x.models.length,2);
 assert.match(nav.executionSummary({task:'flowers',execution:'queued'},'lab').title,/Queued/);assert.match(nav.executionSummary({task:'flowers',execution:'running'},'lab').title,/Processing/);assert.match(nav.executionSummary({task:'flowers'},'story').description,/saved|recorded/i);assert.match(nav.executionSummary({task:'tomato'},'story').description,/three|3/i);
 assert.match(nav.executionSummary({task:'flowers',execution:'preparing'},'lab').title,/not.*confirmed/);
});
test('paired image pixels are bounded independently of their intrinsic size and cannot cover the response cards',()=>{
 const css=readFileSync(new URL('../workshop-reel.css',import.meta.url),'utf8');assert.match(css,/\.md-version-photo\s*\{[^}]*overflow:\s*hidden/);assert.match(css,/\.md-version-photo>img\s*\{[^}]*position:\s*absolute[^}]*inset:\s*0[^}]*object-fit:\s*contain/);
});
test('the answer view leads with recorded whole/detail outputs, not instructions to use a hidden what-if slider',async()=>{
 const {comparisonMarkup}=await import('../workshop-reel.mjs'),html=comparisonMarkup(),view=readFileSync(new URL('../workshop-reel.mjs',import.meta.url),'utf8');assert.ok(html.includes('Whole &amp; details'));assert.ok(view.includes('Choose Whole view, Nine details, or Final answer above.'));
});
test('the default paired view presents image responses before secondary reference editing controls',()=>{
 const css=readFileSync(new URL('../workshop-reel.css',import.meta.url),'utf8');assert.ok(/\[data-editing=false\] #md-version-stage\{[^}]*grid-row:2/.test(css));assert.ok(/\[data-editing=false\] #md-version-controls\{[^}]*grid-row:5/.test(css));
});
test('the whole/nine-input composition cannot expand the image well with intrinsic photo sizes',()=>{
 const css=readFileSync(new URL('../workshop-reel.css',import.meta.url),'utf8');assert.ok(/#md-capture-composition\{[^}]*grid-template-rows:minmax\(0,1fr\)/.test(css));assert.ok(/\.md-whole-capture\{[^}]*min-height:0/.test(css));
});
test('a failed module import exposes an explicit reload state without retrying or submitting model work',()=>{
 const html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8'),controller=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8');assert.ok(/<section id="workshop-boot-failure"[^>]*role="status">/.test(html),'The not-ready state must remain visible even if the entry module never executes');assert.ok(/<main inert>/.test(html));assert.ok(html.includes('Reload image tools'));assert.ok(html.includes('href="/workshop"'));assert.ok(!/onerror=|onclick=/.test(html),'Recovery cannot rely on inline script blocked by the existing CSP');assert.ok(controller.includes("$('#workshop-boot-failure').hidden=true"));
});
