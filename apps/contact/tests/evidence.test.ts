import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
const root=new URL('../../../',import.meta.url);
const raw=(path:string)=>readFileSync(new URL(path,root));
const json=(path:string)=>JSON.parse(raw(path).toString());
const pin=(path:string)=>({path,bytes:raw(path).length,sha256:createHash('sha256').update(raw(path)).digest('hex')});
function fixture(){return {schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,
 source:pin('docs/finishing/2026-10-20/evidence-register.json'),register:json('docs/finishing/2026-10-20/evidence-register.json'),
 supplements:{flowers_adaptive_bridge:{...json('outputs/final_demo/20261021/bridge-projection.json'),source:pin('outputs/final_demo/20261021/bridge-projection.json')}}};}
function catalog(){return {...json('catalog/research-studies.json'),status:'complete',evidence_kind:'retained',source:pin('catalog/research-studies.json')};}
async function api(){assert.ok(existsSync(new URL('../src/evidence/data.ts',import.meta.url)),'CONTACT evidence adapters are missing');return import('../src/evidence/data.ts');}

test('real backend envelopes retain identity, counts and full raw source objects',async()=>{
 const a=await api(),input=fixture(),before=JSON.stringify(input),out=a.validateStudies(input);
 assert.equal(out,input);assert.equal(JSON.stringify(input),before);
 assert.equal(out.register.studies.length,3);
 const t=a.tomatoModel(out);assert.equal(t.population,138);assert.equal(t.outcomes.reduce((n:any,x:any)=>n+x.count,0),138);
 assert.equal(t.net,12);assert.equal(t.models.find((x:any)=>x.arm==='compact')!.seed,null);
 assert.equal(t.models.find((x:any)=>x.seed===43)!.correct,121);
});

test('malformed, nonfinite or wrong-population retained envelopes refuse before display',async()=>{
 const a=await api();
 for(const change of ['schema','origin','pin','population','nan','interval','count','gate']){
  const v:any=fixture();
  if(change==='schema')v.schema='other';if(change==='origin')v.live_inference=true;
  if(change==='pin')v.source.sha256='bad';
  if(change==='population')v.register.studies[1].populations.canonical.images=1020;
  if(change==='nan')v.register.studies[0].runs[0].metrics.accuracy=NaN;
  if(change==='interval')v.register.studies[1].populations.canonical.contrasts['C-D'].macro_interval.bounds.reverse();
  if(change==='count')v.register.studies[0].paired_compact_vs_qwen43.both_correct=0;
  if(change==='gate')v.register.studies[2].gates.all_hurdles_passed=true;
  assert.throws(()=>a.validateStudies(v),/evidence/i,change);
 }
});

test('fixed selectors normalize query-only state without importing unknown controls',async()=>{
 const a=await api();
 const valid=a.fixedSelectors(new URLSearchParams('contrast=c-d&population=candidate&mode=control&scale=detail&seed=29'));
 assert.equal(valid.contrast,'c-d');assert.equal(valid.population,'candidate');assert.equal(valid.mode,'control');
 const bad=a.fixedSelectors(new URLSearchParams('contrast=bad&population=canonical&population=candidate&path=/private&score=nll&scale=detail'));
 assert.equal(bad.contrast,'b-a');assert.equal(bad.population,'canonical');assert.equal(bad.score,'macro_recall');assert.equal(bad.scale,'overview');assert.ok(bad.notice);
 const path=a.fixedPath(valid,{contrast:'c-b'});assert.ok(!path.includes('/private'));assert.ok(path.includes('contrast=c-b'));
});
test('entering control mode selects only its visible C-B/C-D contrasts',async()=>{
 const a=await api(),before=a.fixedSelectors(new URLSearchParams());
 const path=a.fixedPath(before,{mode:'control'}),control=a.fixedSelectors(new URLSearchParams(path.split('?')[1]));
 assert.equal(control.mode,'control');assert.equal(control.contrast,'c-d');assert.match(path,/contrast=c-d/);
 assert.equal(a.fixedSelectors(new URLSearchParams('mode=control&contrast=c-a')).contrast,'c-d');
 assert.equal(a.fixedSelectors(new URLSearchParams('mode=control&contrast=c-b')).contrast,'c-b');
});

test('canonical, sensitivity and accuracy intervals keep their own source roles',async()=>{
 const a=await api(),data=a.validateStudies(fixture());
 const canonical=a.fixedModel(data,a.fixedSelectors(new URLSearchParams()));
 assert.equal(canonical.images,6149);assert.equal(canonical.rows[0].confidence,.9875);assert.ok(canonical.paired);
 const control=a.fixedModel(data,a.fixedSelectors(new URLSearchParams('contrast=c-d&mode=control&scale=detail')));
 const row=control.rows.find((x:any)=>x.id==='c-d');assert.ok(row);assert.ok(row.low<0&&row.high>0);assert.equal(control.pairingResolved,false);
 const filtered=a.fixedModel(data,a.fixedSelectors(new URLSearchParams('population=exact&contrast=c-b')));
 assert.equal(filtered.images,6145);assert.equal(filtered.rows[0].confidence,.95);assert.equal(filtered.paired,null);
 assert.notEqual(filtered.rows[0].point,canonical.rows[0].point);
 const accuracy=a.fixedModel(data,a.fixedSelectors(new URLSearchParams('score=accuracy')));
 assert.equal(accuracy.rows[0].confidence,.95);assert.notEqual(accuracy.rows[0].low,canonical.rows[0].low);
 assert.equal(JSON.stringify(data),JSON.stringify(fixture()));
});

test('score-table seed selection does not turn all-seed effects into seed intervals',async()=>{
 const a=await api(),data=a.validateStudies(fixture());
 const mean=a.fixedModel(data,a.fixedSelectors(new URLSearchParams())),seed=a.fixedModel(data,a.fixedSelectors(new URLSearchParams('seed=17&mode=scores')));
 assert.deepEqual(seed.rows,mean.rows);assert.equal(seed.scoreRows.length,4);assert.ok(seed.scoreRows.every((r:any)=>r.seed===17));
 assert.equal(seed.allSeedRows.length,12);
});

test('all four adaptive requirements and successful subcontrast remain distinct',async()=>{
 const a=await api(),v=a.validateStudies(fixture()),m=a.adaptiveModel(v);
 assert.equal(m.measurement.stages.length,3);assert.equal(m.measurement.stages[0].qualifying,1);
 assert.equal(m.selection.contrasts.additive.passed,true);assert.equal(m.selection.passed,false);
 assert.equal(m.recognition.length,3);assert.equal(m.cost.length,3);assert.equal(m.allPassed,false);
 assert.ok(m.selection.contrasts.cubic.seed_gains.some((x:number)=>x<0));
});

test('adaptive workbench controls are admitted independently of cost-bracket filters',async()=>{
 const a=await api();
 const value=a.adaptiveSelectors(new URLSearchParams('gate=measurement&bench_mode=paired&bench_metric=accuracy&bench_seed=29&bench_arm=C'));
 assert.equal(value.notice,undefined);
 assert.equal(value.gate,'measurement');assert.equal(value.seed,'all');assert.equal(value.method,'all');
 const bracket=a.adaptiveSelectors(new URLSearchParams('gate=cost&cost_view=brackets&seed=17&method=n&bench_seed=43'));
 assert.equal(bracket.notice,undefined);assert.equal(bracket.seed,'17');assert.equal(bracket.method,'n');
});

test('all nine budget brackets use exact predecessor/budget/next values without interpolation',async()=>{
 const a=await api(),v=a.validateStudies(fixture()),rows=a.adaptiveBrackets(v);
 assert.equal(rows.length,9);assert.equal(new Set(rows.map((r:any)=>r.id)).size,9);
 assert.ok(rows.every((r:any)=>r.previous<=r.budget&&r.budget<r.next));
 const filtered=a.adaptiveBrackets(v,{seed:'17',method:'n'});assert.equal(filtered.length,1);assert.equal(filtered[0].step,12802);
 const bad:any=fixture();bad.register.studies[2].continuations[0].matched.nested.next_cost=0;
 assert.throws(()=>a.validateStudies(bad),/evidence/i);
 const selectors=a.adaptiveSelectors(new URLSearchParams('gate=selection&seed=17&method=n'));
 assert.equal(selectors.seed,'all');assert.equal(selectors.method,'all');
});

test('bridge primary/exploratory/NLL switches never share a misleading role or scale',async()=>{
 const a=await api(),v=a.validateStudies(fixture());
 const primary=a.bridgeModel(v,a.bridgeSelectors(new URLSearchParams()));assert.ok(primary);
 assert.equal(primary.rows.length,2);assert.ok(primary.rows.every((r:any)=>r.high<0&&r.confidence===.975));
 assert.deepEqual(primary.domain,[-3.5,.5]);assert.equal(primary.unit,'pp');
 const exploratory=a.bridgeModel(v,a.bridgeSelectors(new URLSearchParams('view=exploratory')));assert.ok(exploratory);
 assert.equal(exploratory.rows.length,7);assert.equal(exploratory.selected,'rel-vm');
 const nll=a.bridgeModel(v,a.bridgeSelectors(new URLSearchParams('view=exploratory&contrast=rel-vm&metric=nll')));assert.ok(nll);
 assert.equal(nll.unit,'NLL');assert.deepEqual(nll.domain,[-.025,.005]);assert.equal(nll.rows.length,1);assert.ok(nll.rows[0].high<0);
 const unsupported=a.bridgeSelectors(new URLSearchParams('view=primary&metric=nll&contrast=n-vm'));
 assert.equal(unsupported.metric,'accuracy');assert.ok(unsupported.notice);
 assert.equal(primary.endpoints.length,6);assert.equal(primary.execution.billed,null);
});

test('missing optional bridge does not invent zeros or erase the original studies',async()=>{
 const a=await api(),v:any=fixture();delete v.supplements.flowers_adaptive_bridge;
 const admitted=a.validateStudies(v);assert.equal(admitted.register.studies.length,3);
 assert.equal(a.bridgeModel(admitted,a.bridgeSelectors(new URLSearchParams())),null);
});

test('catalog keeps 38 stable stage identities, search scope and nonnumeric findings',async()=>{
 const a=await api(),input=catalog(),before=JSON.stringify(input),v=a.validateCatalog(input);
 assert.equal(v.studies.length,38);assert.equal(new Set(v.studies.map((r:any)=>r.id)).size,38);
 const results=a.filterAtlas(v,{q:'pairing',task:'all',statuses:[],order:'catalog'});
 assert.ok(results.length>0&&results.length<38);assert.ok(a.filterAtlas(v,{q:'no-such-evidence',task:'all',statuses:[],order:'catalog'}).length===0);
 assert.equal(JSON.stringify(input),before);assert.ok(v.studies.some((r:any)=>r.metrics.length===0));
 const sorted=a.filterAtlas(v,{q:'',task:'all',statuses:[],order:'title_asc'});assert.notEqual(sorted[0].id,v.studies[0].id);
 assert.equal(a.fullExport('catalog','csv'),'/api/research-catalog/export?format=csv');
});

test('source validation never silently drops an invalid catalog stage',async()=>{
 const a=await api(),v:any=catalog();v.studies[0].sources[0].sha256='bad';assert.throws(()=>a.validateCatalog(v),/evidence/i);
 const missing:any=catalog();missing.studies.pop();assert.throws(()=>a.validateCatalog(missing),/evidence/i);
});

test('method control changes R pairing only while keeping V matched',async()=>{
 const a=await api(),c=a.methodDefinition('fixed','c','training'),d=a.methodDefinition('fixed','d','training');
 assert.equal(c.view,'matched');assert.equal(d.view,'matched');assert.equal(d.relative,'disrupted');
 const deployed=a.methodDefinition('fixed','b','deployment');assert.equal(deployed.teacherCalls,0);assert.equal(deployed.controllerCalls,0);assert.equal(deployed.studentCalls,1);
 const tomato=a.methodDefinition('tomato','b','deployment');assert.equal(tomato.totalParameters,1223465);assert.equal(tomato.capturedInputs,false);
});
