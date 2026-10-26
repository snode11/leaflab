/** Independent A-060 contract checks; source metadata only, no service/model/image. */
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {registerHooks} from 'node:module';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {filterAtlas,validateCatalog,type CatalogEnvelope,type CatalogStudy} from '../src/evidence/data';
import {AtlasPage} from '../src/evidence/pages';
import {STUDY_CHAPTERS,HISTORICAL_IDS,chapterForRecord,studyForRecord,recordPath,
  chapterRecords,relatedLinks,manifestIssues} from '../src/studies/manifest';
import {resolveRoute,parseRoute,taskSwitchDestination,receiptContextPath} from '../src/navigation';

// Authored from the approved phase map, not inferred from owner exports or IDs.
const expected:Record<string,{task:'tomato'|'flowers';ids:string[]}>= {
  '/tomato/chapters/reference-comparisons':{task:'tomato',ids:[
    'tomato_leaf_matched_history','tomato_full_refinement_history','tomato_leaf_benchmarks']},
  '/tomato/chapters/refinement-reliability':{task:'tomato',ids:[
    'tomato_source_cell_history','tomato_source_refinement','tomato_dino_anchoring','tomato_geometry',
    'tomato_patch','tomato_second_opinion','tomato_semantic_scope','tomato_guided_reliability']},
  '/tomato/chapters/continuation-controls':{task:'tomato',ids:[
    'tomato_augmentation','tomato_crop_screen','tomato_regional_comparison','tomato_reliability',
    'tomato_score_adjustment','tomato_vote']},
  '/tomato/chapters/application-comparison':{task:'tomato',ids:['tomato_comparison']},
  '/flowers/foundations':{task:'flowers',ids:[
    'flowers_baseline','flowers_branch_audit','flowers_coverage','flowers_coverage_audit','flowers_fusion']},
  '/flowers/phases/fixed':{task:'flowers',ids:[
    'flowers_dino','flowers_failed_evaluation','flowers_historical_runtime','flowers_kd',
    'flowers_view_transfer','flowers_final_test','flowers_repaired_replay']},
  '/flowers/phases/adaptive':{task:'flowers',ids:['flowers_adaptive_failure','flowers_adaptive']},
  '/flowers/supplement':{task:'flowers',ids:['flowers_vmrel']},
};
const historical=['archive_mixed_organ','archive_concept_referral','archive_gemma',
  'archive_primary_conditions','archive_qwen_hierarchy'];

// A source-backed metadata envelope for pure helpers, not an actual HTTP response.
// The one catalog file is read once; underlying reports/CSV/images are not replayed.
const catalogBytes=readFileSync(new URL('../../../catalog/research-studies.json',import.meta.url));
const catalog=validateCatalog({...JSON.parse(catalogBytes.toString('utf8')),status:'complete',
  evidence_kind:'synthetic_metadata_envelope',source:{path:'catalog/research-studies.json',
    bytes:catalogBytes.length,sha256:createHash('sha256').update(catalogBytes).digest('hex')}});
const byId=new Map(catalog.studies.map(row=>[row.id,row]));
const primaryById=new Map(Object.entries(expected).flatMap(([path,{ids}])=>ids.map(id=>[id,path] as const)));
const rowsFor=(rows:CatalogStudy[]):CatalogEnvelope=>({...catalog,studies:rows});
const archive=(value:CatalogEnvelope,task:string)=>filterAtlas(value,{task,q:'',statuses:[],order:'catalog'});

test('C study-first exact primary map covers 38 IDs once with approved chapter boundaries',()=>{
  assert.deepEqual(STUDY_CHAPTERS.map(chapter=>chapter.path),Object.keys(expected));
  assert.deepEqual([...HISTORICAL_IDS],historical);
  for(const chapter of STUDY_CHAPTERS){
    const oracle=expected[chapter.path];
    assert.equal(chapter.study,oracle.task);assert.deepEqual([...chapter.recordIds],oracle.ids);
    assert.ok(oracle.ids.includes(chapter.initial),'initial record belongs to its chapter');
    assert.ok(chapter.question.trim()&&chapter.summary.trim());
  }
  const all=[...STUDY_CHAPTERS.flatMap(chapter=>[...chapter.recordIds]),...HISTORICAL_IDS];
  assert.equal(all.length,38);assert.equal(new Set(all).size,38);
  assert.deepEqual([...all].sort(),[...byId.keys()].sort());
  assert.deepEqual(STUDY_CHAPTERS.filter(chapter=>chapter.study==='tomato').map(chapter=>chapter.recordIds.length),[3,8,6,1]);
  assert.deepEqual(STUDY_CHAPTERS.filter(chapter=>chapter.study==='flowers').map(chapter=>chapter.recordIds.length),[5,7,2,1]);
});

test('C study-first all source records keep their task and canonical stage ownership',()=>{
  const before=JSON.stringify(catalog);
  assert.deepEqual(manifestIssues(catalog),[]);
  for(const row of catalog.studies){
    const study=row.task==='historical'?null:row.task;
    assert.equal(studyForRecord(row),study,row.id);
    assert.equal(chapterForRecord(row)?.path,primaryById.get(row.id),row.id);
    assert.equal(recordPath(row),`/${study??'research'}/stages/${row.id}`,row.id);
  }
  assert.deepEqual(['tomato','flowers','historical'].map(task=>archive(catalog,task).length),[18,15,5]);
  assert.equal(JSON.stringify(catalog),before,'navigation metadata must not rewrite source evidence');
});

test('C study-first chapter lists preserve exact source rows and original outcome statuses',()=>{
  const before=JSON.stringify(catalog),statusCounts:Record<string,number>={};
  for(const chapter of STUDY_CHAPTERS){
    const rows=chapterRecords(catalog,chapter.id);
    assert.deepEqual(rows.map(row=>row.id),expected[chapter.path].ids);
    for(const row of rows){assert.deepEqual(row,byId.get(row.id));assert.equal(row.task,chapter.study);}
  }
  for(const row of catalog.studies)statusCounts[row.status]=(statusCounts[row.status]??0)+1;
  assert.deepEqual(statusCounts,{completed_descriptive:11,completed_negative:16,completed_mixed:4,
    completed_positive:4,failed_attempt:2,resolved:1});
  assert.deepEqual(chapterRecords(catalog,'not-a-chapter'),[]);
  assert.equal(JSON.stringify(catalog),before);
});

test('C study-first explicit relationships have real targets without invented history edges',()=>{
  const knownPaths=new Set([...Object.keys(expected),...catalog.studies.map(recordPath)]);
  for(const row of catalog.studies){
    for(const link of relatedLinks(row)){
      assert.ok(knownPaths.has(link.path),`${row.id}: ${link.path}`);
      assert.ok(link.label.trim()&&link.explanation.trim());
    }
  }
  const linked=(from:string,to:string)=>relatedLinks(byId.get(from)!).some(link=>link.path===recordPath(byId.get(to)!));
  assert.ok(linked('flowers_coverage_audit','flowers_coverage'));
  assert.ok(linked('flowers_view_transfer','flowers_final_test'));
  assert.ok(linked('flowers_repaired_replay','flowers_final_test'));
  assert.ok(linked('flowers_vmrel','flowers_adaptive'));
  for(const id of historical)assert.deepEqual(relatedLinks(byId.get(id)!),[]);
});

test('C study-first future unmapped records stay accessible in their actual archive',()=>{
  for(const task of ['tomato','flowers','historical']){
    // Deliberately misleading spelling: source task, not an ID substring, wins.
    const row={...structuredClone(catalog.studies[0]),id:'flowers_future_unassigned',task};
    const future=rowsFor([...catalog.studies,row]);
    assert.equal(chapterForRecord(row),undefined);
    assert.equal(studyForRecord(row),task==='historical'?null:task);
    assert.equal(recordPath(row),`/${task==='historical'?'research':task}/stages/${row.id}`);
    assert.ok(manifestIssues(future).some(issue=>issue.includes(row.id)));
    assert.ok(archive(future,task).some(item=>item.id===row.id));
    assert.ok(STUDY_CHAPTERS.every(chapter=>!chapterRecords(future,chapter.id).includes(row)));
    assert.deepEqual(relatedLinks(row),[]);
  }
});

test('C study-first a known ID with changed source task loses false chapter but not archive access',()=>{
  for(const [id,task]of [['tomato_comparison','flowers'],['flowers_final_test','historical'],
    ['archive_gemma','tomato']]){
    const row={...structuredClone(byId.get(id)!),task};
    const changed=rowsFor(catalog.studies.map(item=>item.id===id?row:item));
    assert.equal(chapterForRecord(row),undefined);
    assert.equal(recordPath(row),`/${task==='historical'?'research':task}/stages/${id}`);
    assert.ok(manifestIssues(changed).some(issue=>issue.includes(id)));
    assert.ok(archive(changed,task).some(item=>item.id===id));
    assert.ok(STUDY_CHAPTERS.every(chapter=>!chapterRecords(changed,chapter.id).some(item=>item.id===id)));
    assert.deepEqual(relatedLinks(row),[]);
  }
});

test('C study-first absent mapped record is reported without borrowing a replacement',()=>{
  const id='flowers_repaired_replay',missing=rowsFor(catalog.studies.filter(row=>row.id!==id));
  assert.ok(manifestIssues(missing).some(issue=>issue.includes(id)));
  const chapter=STUDY_CHAPTERS.find(row=>row.path==='/flowers/phases/fixed')!;
  assert.deepEqual(chapterRecords(missing,chapter.id).map(row=>row.id),
    expected[chapter.path].ids.filter(value=>value!==id));
});

test('C study-first metadata navigation has no network or inference side effect',()=>{
  const originalFetch=globalThis.fetch;let calls=0;
  globalThis.fetch=()=>{calls++;throw Error('Metadata navigation cannot call a service');};
  try{
    manifestIssues(catalog);
    for(const row of catalog.studies){
      studyForRecord(row);chapterForRecord(row);recordPath(row);relatedLinks(row);
      resolveRoute('/atlas/'+row.id,{recordId:row.id,recordTask:row.task});
    }
    for(const chapter of STUDY_CHAPTERS)chapterRecords(catalog,chapter.id);
    assert.equal(calls,0);
  }finally{globalThis.fetch=originalFetch;}
});

const application='/tomato/chapters/application-comparison',job='a'.repeat(32);
const selectors=(query:URLSearchParams)=>Object.fromEntries(query);

test('C study-first home is neutral despite live preference or ambiguous legacy entries',()=>{
  for(const preference of ['tomato','flowers'] as const){
    const home=parseRoute('',preference);
    assert.equal(home.route,'/');assert.equal(home.kind,'home');assert.equal(home.scope,'all');
    assert.equal(home.query.size,0);
  }
  for(const path of ['/#ignored','/bench','/bench?task=invalid','/evidence','/evidence?task=all']){
    const home=resolveRoute(path);assert.equal(home.kind,'home',path);assert.equal(home.path,'/',path);
  }
  assert.equal(resolveRoute('/bench?task=tomato').path,'/tomato/live');
  assert.equal(resolveRoute('/bench?task=flowers').path,'/flowers/live');
});

test('C study-first Open study never silently resumes a counterpart or remembered tool',()=>{
  const saved='/flowers/phases/fixed?contrast=c-d&population=canonical&seed=43&mode=control&score=macro_recall&scale=detail';
  assert.equal(taskSwitchDestination('flowers',application,new URLSearchParams('outcome=compact-only'),saved),'/flowers');
  assert.equal(taskSwitchDestination('tomato','/flowers/phases/adaptive',new URLSearchParams('gate=cost'),'/tomato/live'),'/tomato');
  assert.equal(resolveRoute('/flowers').kind,'overview');assert.equal(resolveRoute('/tomato').kind,'overview');
  // Explicitly resolving a saved local route is distinct from selecting a study.
  const resumed=resolveRoute(saved);assert.equal(resumed.kind,'fixed');assert.equal(resumed.scope,'flowers');
  assert.deepEqual(selectors(resumed.query),{population:'canonical',contrast:'c-d',mode:'control',
    score:'macro_recall',seed:'43',scale:'detail'});
});

test('C study-first legacy routes canonicalize idempotently without losing admitted selectors',()=>{
  const cases:Array<[string,string,Record<string,string>]>=[
    ['/cases/correction','/flowers/cases/correction',{}],
    ['/evidence?task=tomato','/tomato',{}],
    ['/evidence?task=flowers','/flowers',{}],
    ['/evidence/fixed?population=canonical&contrast=c-d&mode=control&score=macro_recall&seed=29&scale=detail',
      '/flowers/phases/fixed',{population:'canonical',contrast:'c-d',mode:'control',score:'macro_recall',seed:'29',scale:'detail'}],
    ['/evidence/adaptive?gate=selection&cost_view=brackets&seed=17&method=nested',
      '/flowers/phases/adaptive',{gate:'selection',cost_view:'brackets',seed:'17',method:'nested'}],
    ['/evidence/bridge?view=primary&contrast=n-rel&metric=accuracy&seed=mean',
      '/flowers/supplement',{view:'primary',contrast:'n-rel',metric:'accuracy',seed:'mean'}],
    ['/atlas?task=tomato&q=negative&order=date_desc','/tomato/archive',{q:'negative',order:'date_desc'}],
    ['/atlas?task=historical&q=Gemma','/research',{task:'historical',q:'Gemma'}],
  ];
  for(const [legacy,path,query]of cases){
    const first=resolveRoute(legacy);assert.equal(first.route,path,legacy);assert.deepEqual(selectors(first.query),query);
    const second=resolveRoute(first.path);assert.equal(second.path,first.path);assert.equal(second.kind,first.kind);
    assert.equal(second.scope,first.scope);
  }
});

test('C study-first Tomato paired intent and new lens preserve meaning through legacy normalization',()=>{
  for(const [legacy,lens]of [['classes','disease'],['sources','source'],['models','runs']]){
    const resolved=resolveRoute('/evidence/tomato?view='+legacy);
    assert.equal(resolved.route,application);assert.equal(resolved.query.get('lens'),lens);
  }
  const explicit=resolveRoute('/evidence/tomato?lens=errors&view=classes');
  assert.equal(explicit.route,application);assert.equal(explicit.query.get('lens'),'errors');
  const paired=resolveRoute('/evidence/tomato?view=paired&lens=errors&outcome=compact_only_correct&source=PlantSeg');
  assert.equal(paired.route,application+'/outcomes');assert.equal(paired.query.get('outcome'),'compact-only');
  assert.equal(paired.query.get('source'),'PlantSeg');assert.equal(paired.query.has('lens'),false);
  for(const [legacy,current]of [['both_correct','both-correct'],['compact_only','compact-only'],
    ['qwen_only','qwen-only'],['qwen43_only_correct','qwen-only'],['both_wrong','both-wrong']]){
    assert.equal(resolveRoute('/compare/tomato?outcome='+legacy).query.get('outcome'),current);
  }
  const invalid=resolveRoute('/compare/tomato?outcome=not-an-outcome');
  assert.equal(invalid.query.get('outcome'),'all');assert.match(invalid.notice??'',/reset/i);
});

test('C study-first new Method and legacy Method retain deliberately different defaults',()=>{
  assert.deepEqual(selectors(resolveRoute('/tomato/method').query),{layer:'deployment'});
  assert.deepEqual(selectors(resolveRoute('/method?context=tomato').query),{layer:'training'});
  assert.deepEqual(selectors(resolveRoute('/tomato/method?context=fixed&arm=c&layer=training').query),{layer:'training'});
  const old=resolveRoute('/method');assert.equal(old.route,'/flowers/method');
  assert.deepEqual(selectors(old.query),{context:'fixed',arm:'b',layer:'training'});
  assert.deepEqual(selectors(resolveRoute('/method?context=adaptive&arm=c&layer=deployment').query),
    {context:'adaptive',layer:'deployment'});
  assert.equal(resolveRoute('/method?context=unknown').kind,'home');
});

test('C study-first every stage and catalog receipt uses source ownership before wrong-prefix data',()=>{
  for(const row of catalog.studies){
    const scope=row.task==='historical'?'historical':row.task,prefix=row.task==='historical'?'research':row.task;
    for(const wrongPrefix of ['tomato','flowers','research']){
      const stage=resolveRoute(`/${wrongPrefix}/stages/${row.id}`,{recordId:row.id,recordTask:row.task});
      assert.equal(stage.kind,'stage');assert.equal(stage.scope,scope);assert.equal(stage.itemId,row.id);
      assert.equal(stage.path,`/${prefix}/stages/${row.id}`);
      const id='catalog:'+row.id;
      const receipt=resolveRoute(`/${wrongPrefix}/records/${encodeURIComponent(id)}`,
        {recordId:id,recordTask:row.task});
      assert.equal(receipt.kind,'receipt');assert.equal(receipt.scope,scope);
      assert.equal(receipt.path,`/${prefix}/records/${encodeURIComponent(id)}`);
    }
  }
  const stale=resolveRoute('/tomato/stages/flowers_final_test',{recordId:'tomato_comparison',recordTask:'tomato'});
  assert.equal(stale.kind,'resolving');assert.equal(stale.scope,'unknown');
  assert.equal(stale.itemId,'flowers_final_test');
});

test('C study-first job ownership defeats prefixes and unknown jobs never inherit a study',()=>{
  const request='/flowers/live/jobs/'+job+'/inputs?task=flowers&class=0&view=1';
  const unknown=resolveRoute(request);assert.equal(unknown.kind,'resolving');assert.equal(unknown.scope,'unknown');
  const stale=resolveRoute(request,{jobId:'b'.repeat(32),jobTask:'flowers'});
  assert.equal(stale.kind,'resolving');assert.equal(stale.scope,'unknown');
  const tomato=resolveRoute(request,{jobId:job,jobTask:'tomato'});
  assert.equal(tomato.kind,'result');assert.equal(tomato.scope,'tomato');
  assert.equal(tomato.route,'/tomato/live/jobs/'+job);assert.match(tomato.notice??'',/not supplied/);
  const flowers=resolveRoute('/bench/jobs/'+job+'/views',{jobId:job,jobTask:'flowers'});
  assert.equal(flowers.kind,'inputs');assert.equal(flowers.route,'/flowers/live/jobs/'+job+'/inputs');
  const receipt=resolveRoute('/tomato/records/'+encodeURIComponent('job:'+job),{jobId:job,jobTask:'flowers'});
  assert.equal(receipt.kind,'receipt');assert.equal(receipt.scope,'flowers');
  assert.equal(receipt.route,'/flowers/records/'+encodeURIComponent('job:'+job));
});

test('C study-first direct receipt returns preserve exact task, chapter and fixed-study selectors',()=>{
  const query=new URLSearchParams('population=canonical&contrast=c-d&mode=control&metric=macro_recall&seed=43&scale=detail');
  const fixed=resolveRoute(receiptContextPath('study:flowers_fixed',query));
  assert.equal(fixed.route,'/flowers/phases/fixed');
  assert.deepEqual(selectors(fixed.query),{population:'canonical',contrast:'c-d',mode:'control',
    score:'macro_recall',seed:'43',scale:'detail'});
  assert.equal(receiptContextPath('job:'+job,new URLSearchParams(),'tomato'),'/tomato/live/jobs/'+job);
  assert.equal(receiptContextPath('job:'+job,new URLSearchParams(),'flowers'),'/flowers/live/jobs/'+job+'/inputs');
  const record=resolveRoute(receiptContextPath('tomato-record:exact-source-id',
    new URLSearchParams('outcome=qwen-only&source=PlantSeg'),'tomato_three_disease'));
  assert.equal(record.route,application+'/outcomes');
  assert.deepEqual(selectors(record.query),{outcome:'qwen-only',source:'PlantSeg',record:'exact-source-id',records:'open'});
  assert.equal(receiptContextPath('catalog:archive_gemma',new URLSearchParams(),'historical'),'/research/stages/archive_gemma');
  assert.equal(receiptContextPath('job:'+job,new URLSearchParams()),'/');
});

test('C study-first invalid destinations stay unavailable and local archive task cannot be overridden',()=>{
  for(const path of ['/tomato/chapters/phase-i','/flowers/live/jobs/invalid',
    '/tomato/stages/..%2Fprivate','/tomato/records/catalog%3A..%2Fprivate']){
    assert.equal(resolveRoute(path).kind,'unavailable',path);
  }
  const pending=resolveRoute('/flowers/stages/unknown_catalog_id');
  assert.equal(pending.kind,'resolving');assert.equal(pending.scope,'unknown');
  const local=resolveRoute('/tomato/archive?task=flowers&q=negative&status=completed_negative');
  assert.equal(local.scope,'tomato');assert.equal(local.query.has('task'),false);
  assert.equal(local.query.get('q'),'negative');assert.match(local.notice??'',/retained/);
  assert.equal(resolveRoute('/tomato/archive').scope,'tomato');
  assert.equal(resolveRoute('/flowers/archive').scope,'flowers');
  assert.equal(resolveRoute('/research?task=historical').scope,'historical');
});

test('C study-first rendered local archive names its 18 or 15 records separately from full export 38',()=>{
  for(const [study,total]of [['tomato',18],['flowers',15]] as const){
    const html=renderToStaticMarkup(createElement(AtlasPage,{route:'/'+study+'/archive',
      query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},catalog}));
    const header=/<header class="ev-atlas-heading">([\s\S]*?)<\/header>/.exec(html)![1]
      .replace(/<[^>]*>/g,' ').replace(/\s+/g,' ');
    assert.ok(header.includes((study==='tomato'?'Tomato':'Flowers')+' · '+total+' retained source records'),header);
    assert.match(header,/Complete catalog · all 38 records/);
  }
});

/** Actual App source rendered with effects inactive; NOT a mounted/browser check. */
async function renderAppAt(hash:string){
  const savedWindow=Object.getOwnPropertyDescriptor(globalThis,'window'),savedFetch=globalThis.fetch;
  const css=registerHooks({load(url,context,nextLoad){
    if(url.endsWith('.css'))return {format:'module',source:'export default {};',shortCircuit:true};
    return nextLoad(url,context);
  }});
  let calls=0;
  Object.defineProperty(globalThis,'window',{configurable:true,value:{
    location:{hash:'#'+hash,pathname:'/',search:''},
    history:{replaceState(){throw Error('Source rendering cannot navigate');}},
  }});
  globalThis.fetch=()=>{calls++;throw Error('Source rendering cannot access a service');};
  try{
    const {default:App}=await import('../src/App');
    const html=renderToStaticMarkup(createElement(App));assert.equal(calls,0);return html;
  }finally{
    css.deregister();globalThis.fetch=savedFetch;
    if(savedWindow)Object.defineProperty(globalThis,'window',savedWindow);else Reflect.deleteProperty(globalThis,'window');
  }
}

for(const task of ['tomato','flowers'])test('C study-first global research filter '+task+' does not become that study workspace',async()=>{
  const html=await renderAppAt('/research?task='+task);
  assert.doesNotMatch(html,/aria-label="(?:Tomato|Flowers) study contents"/);
  assert.doesNotMatch(html,/class="study-breadcrumb"/);
});
