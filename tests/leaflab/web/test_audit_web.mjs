import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const path=new URL('../../../src/leaflab/web/audit.mjs',import.meta.url);
const m=existsSync(path)?await import(path):{};
const sha='a'.repeat(64);
const result=(variant,raw='early_blight')=>({id:variant,item_id:'a',condition:'before',variant,order:['early_blight','late_blight','leaf_mold'],answer_format:'names',image_sha256:sha,prompt:'prompt <unsafe>',raw_text:raw,parsed_label:raw==='early_blight'?raw:null,parser_status:raw==='early_blight'?'valid':'invalid',status:'returned'});
const item={id:'a',source:'Source <one>',label:'early_blight',group_id:'g1',variants:{original:sha,disease_removed:sha},annotation:{reviewer:'Test reviewer',uncertainty:'Generated'},mask_pixels:{leaf:20,disease:2,control:2},leaf_mask_sha256:sha,disease_mask_sha256:sha,control_mask_sha256:sha,results:[result('original'),result('disease_removed','<script>') ]};
const report={kind:'generated',status:'complete',notice:'not an independent test',counts:{expected:28,returned:28,invalid:1,missing:0,failed:0},conditions:[{id:'before',title:'Before <one>'}],items:[item,{...item,id:'b'}],summaries:[{source:'Source <one>',condition:'before',leaf_groups:1,recognition:{total:2,valid:1,correct:1,accuracy:.5,macro_f1_supported:.33,unanswered:1,supported_classes:2,recall:{early_blight:.5,late_blight:0,leaf_mold:null}},evidence:{matched_pairs:0,disease_minus_control_flip:null},option_order:{complete_leaves:0,consistent_leaves:0},answer_ids:{pairs:0,same_label:0},sensitivity:{disease_removed:{pairs:0,flips:0,rate:null}}}],comparison:[]};
function setup(api){const events={};const main={innerHTML:'',addEventListener(k,f){events[k]=f;},querySelector(){return null;}};const a=m.createAudit({api,main,isActive:()=>true});return {a,main,events};}
test('missing real audit is honest and example is an explicit separate choice',()=>{
 assert.equal(typeof m.auditView,'function');const html=m.auditView({loaded:true});
 assert.match(html,/No measured evidence audit yet/);assert.match(html,/Open generated walkthrough/);
 assert.doesNotMatch(html,/accuracy improved|disease proven|<img/);
});
test('audit is a compact tool, not a research presentation',()=>{
 const html=m.auditView({report,example:true,tab:'inspect'});
 assert.match(html,/<h1>Evidence check<\/h1>/);
 assert.match(html,/<h2>Compare images<\/h2>/);
 assert.doesNotMatch(html,/What did the model learn\?|What changes when we remove evidence\?/);
 const empty=m.auditView({loaded:true});assert.doesNotMatch(empty,/<ol>/);
});
test('pending real annotation packet has a download, never invented model metrics',()=>{
 const html=m.auditView({review:{items:19},loaded:true});
 assert.match(html,/19 development images/);assert.match(html,/\/api\/audit\/review-page/);
 assert.match(html,/No measured evidence audit yet/);
 assert.match(html,/Optional validation/);assert.doesNotMatch(html,/Review the whole-leaf and disease masks on development images/);
});
test('automatic disease audit never shows unmeasured whole-leaf controls or claims review',()=>{
 const automatic={...report,protocol:'leaf_evidence_disease_audit_v2',items:[{...item,
   leaf_mask_sha256:undefined,annotation:{reviewed:false,reviewer:'Published annotation',uncertainty:'No new review',mode:'published_disease_only'}}]};
 const html=m.auditView({report:automatic,example:true,tab:'inspect'});
 assert.doesNotMatch(html,/<option value="leaf_only"|<option value="background_only"|Whole-leaf mask/);
 assert.match(html,/not verified healthy/);assert.match(html,/12 trials/);
 assert.doesNotMatch(html,/Reviewed regions and annotation limitations/);
});
test('generated labels, paired visual controls and raw text are displayed safely',()=>{
 assert.equal(typeof m.auditView,'function');const html=m.auditView({report,example:true,selectedId:'a',variant:'disease_removed',tab:'inspect'});
 assert.match(html,/GENERATED WALKTHROUGH/);assert.match(html,/Scripted answers/);assert.match(html,/Disease region removed/);
 assert.match(html,/&lt;script&gt;/);assert.doesNotMatch(html,/<script>/);assert.match(html,/Invalid answer/);
 assert.match(html,/equal.area|Equal.area/i);assert.match(html,/Source &lt;one&gt;/);
 assert.match(html,/\/api\/audit\/example\/images\//);
});
test('summary denominators stay explicit and complete export ignores selected leaf',()=>{
 assert.equal(typeof m.auditView,'function');const html=m.auditView({report,example:true,selectedId:'a',tab:'summary'});
 assert.match(html,/1 \/ 2/);assert.match(html,/Not available/);assert.match(html,/All 2 leaves/);
 assert.match(html,/\/api\/audit\/example\/report/);assert.match(html,/Original images only/);
});
test('model differences in evidence sensitivity use the same valid leaves',()=>{
 assert.equal(typeof m.auditView,'function');const comparison=[{before:'before',after:'before',source:'Source',matched_originals:2,corrected:1,regressed:0,unchanged_correct:1,unchanged_wrong:0,paired_evidence:{leaves:1,after_minus_before:.5,corrected_originals:{higher:1,same:0,lower:0}}}];
 const html=m.auditView({report:{...report,comparison},tab:'summary'});
 assert.match(html,/50.0 pp/);assert.match(html,/1 common complete leaves/);assert.match(html,/not a causal finding/);
});
test('controller reads only GET, switches cohorts explicitly, and rejects stale responses',async()=>{
 assert.equal(typeof m.createAudit,'function');const calls=[];
 const {a,main}=setup(async(...args)=>{calls.push(args);return args[0].includes('example')?{status:'available',report}:{status:'not_run'};});
 await a.enter();assert.match(main.innerHTML,/No measured evidence audit/);await a.load(true);
 assert.equal(a.state.selectedId,'a');a.choose('b');assert.equal(a.state.selectedId,'b');a.choose('unknown');assert.equal(a.state.selectedId,'b');
 assert.ok(calls.every(c=>c[1]===undefined));a.leave();await a.enter();assert.equal(calls.length,2);
 let resolve;const slow=setup(()=>new Promise(r=>resolve=r));const waiting=slow.a.enter();slow.a.leave();resolve({status:'available',report});await waiting;assert.equal(slow.a.state.report,null);
});
test('loading and failure do not masquerade as missing or available results',async()=>{
 assert.equal(typeof m.auditView,'function');assert.match(m.auditView({loading:true}),/Loading audit/);
 const {a,main}=setup(async()=>{throw Error('Refused <input>');});await a.enter();
 assert.match(main.innerHTML,/Could not open audit/);assert.match(main.innerHTML,/Refused &lt;input&gt;/);
});
test('existing demo and app have working evidence-audit entry routes',()=>{
 const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 const demo=readFileSync(new URL('../../../src/leaflab/web/demo-journey.mjs',import.meta.url),'utf8');
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 assert.match(app,/createAudit/);assert.match(app,/await audit.enter\(\)/);assert.match(app,/audit.leave\(\)/);
 assert.match(demo,/data-page="audit"/);assert.match(html,/audit.css/);
});
