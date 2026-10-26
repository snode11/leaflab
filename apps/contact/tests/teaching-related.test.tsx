import test from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {existsSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {TeachingCases,validateTeachingCases,type TeachingCasesData} from '../src/demo-experience/TeachingCases';
import {TeachingScene} from '../src/demo-experience/ResearchScenes';
import {validateStudies} from '../src/evidence/data';
import {readStudioPosition,applyStudioPosition} from '../src/navigation';
import {fixedStudyQuery,fixedViewPath,FIXED_CLASSES} from '../src/walk/fixed-classes';

const prefix='outputs/preservation/flowers102_final_test_56274021_20261017/retained/';
const read=(path:string)=>{const bytes=readFileSync(new URL('../../../'+path,import.meta.url));return {value:JSON.parse(bytes.toString()),pin:{path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')}};};
const canonical=read(prefix+'test/run/canonical.json'),labels=read(prefix+'admission/run/scoring-labels.json');
const references=new Map<number,number>(labels.value.rows.map((r:any)=>[r.image_id,r.label]));
const selection=(contrast='b-a',outcome='regression',seed='17',page='0')=>new URLSearchParams({contrast,case_outcome:outcome,case_seed:seed,case_page:page});
function page(contrast='b-a',outcome:'correction'|'regression'='regression',seed='17',index=0,full=false):TeachingCasesData{
 const source=canonical.value.metrics.contrasts[contrast.toUpperCase()],rows=source.seeds.filter((r:any)=>seed==='all'||String(r.seed)===seed).flatMap((r:any)=>r[outcome+'_ids'].map((image_id:number)=>({id:`${contrast}:${r.seed}:${image_id}`,image_id,seed:r.seed,outcome,reference_class:references.get(image_id)!,reference_name:FIXED_CLASSES.names[references.get(image_id)!],reference_match:{baseline:outcome==='regression',candidate:outcome==='correction'},image_status:'not_attached' as const})));
 return {schema:'leaflab_teaching_cases_v1',status:'complete',origin:'saved',live_inference:false,population:{id:'canonical',photographs:6149,seeds:[17,29,43],classes:102,paired_records:18447},selection:{contrast,outcome,seed,page:index},counts:{corrections:source.seed_photo_totals.corrections,regressions:source.seed_photo_totals.regressions,net:source.seed_photo_totals.net_correct},total_selected:rows.length,pages:Math.max(1,Math.ceil(rows.length/25)),page_size:25,records:full?rows:rows.slice(index*25,(index+1)*25),sources:[canonical.pin,labels.pin],limitations:['Retained seed–photograph records; original photos and wrong-class vectors not attached.']};
}
async function records(){assert.ok(existsSync(new URL('../src/demo-experience/teaching-records.ts',import.meta.url)),'The bounded teaching reader and explicit join are missing');return import('../src/demo-experience/teaching-records');}

test('Existing page admission stays strict: a complete export is not a 25-row page',()=>{
 const value=page();assert.equal(validateTeachingCases(value,'b-a',selection()).records[0].id,'b-a:17:4');
 assert.throws(()=>validateTeachingCases(page('b-a','regression','17',0,true),'b-a',selection()));
});

test('All-seed pages reject zero totals despite otherwise exact frozen count and source pins',()=>{
 const value=page('b-a','regression','all');value.total_selected=0;value.pages=1;value.records=[];
 assert.equal(value.counts.regressions,417);
 assert.throws(()=>validateTeachingCases(value,'b-a',selection('b-a','regression','all')));
});

test('All-seed pages and exports reject one-short totals for either direction of every frozen contrast',async()=>{
 const mod=await records();
 for(const contrast of ['b-a','c-a','c-b','c-d'])for(const outcome of ['correction','regression'] as const){
  const query=selection(contrast,outcome,'all'),value=page(contrast,outcome,'all');
  value.total_selected--;value.pages=Math.ceil(value.total_selected/25);
  assert.throws(()=>validateTeachingCases(value,contrast,query),contrast+' / '+outcome+' page must retain the entire all-seed count');
  const exported={...page(contrast,outcome,'all',0,true),export_scope:'all_matching_seed_photograph_records'};
  exported.records.pop();exported.total_selected--;exported.pages=Math.ceil(exported.total_selected/25);
  assert.throws(()=>mod.validateTeachingExport(exported,contrast,query,exported.total_selected),contrast+' / '+outcome+' export cannot authorize its own smaller count');
 }
});

test('A malformed all-seed page cannot bootstrap an empty complete-export admission chain',async()=>{
 const mod=await records(),query=selection('b-a','regression','all');
 const value={...page('b-a','regression','all'),total_selected:0,pages:1,records:[]};
 assert.throws(()=>{
  const admitted=validateTeachingCases(value,'b-a',query);
  return mod.validateTeachingExport({...value,export_scope:'all_matching_seed_photograph_records'},'b-a',query,admitted.total_selected);
 });
 assert.throws(()=>mod.validateTeachingExport({...value,export_scope:'all_matching_seed_photograph_records'},'b-a',query,0));
});

test('Correct all-seed totals and smaller genuine seed-filtered pages/exports remain admitted without changing pagination',async()=>{
 const mod=await records();
 for(const contrast of ['b-a','c-a','c-b','c-d'])for(const outcome of ['correction','regression'] as const)for(const seed of ['all','17','29','43']){
  const query=selection(contrast,outcome,seed),value=page(contrast,outcome,seed),before=JSON.stringify(value);
  assert.equal(validateTeachingCases(value,contrast,query).total_selected,value.total_selected);
  assert.equal(JSON.stringify(value),before);assert.equal(value.records.length,Math.min(25,value.total_selected));
  const exported={...page(contrast,outcome,seed,0,true),export_scope:'all_matching_seed_photograph_records'};
  assert.equal(mod.validateTeachingExport(exported,contrast,query,value.total_selected).records.length,value.total_selected);
  if(exported.records.length>25)assert.throws(()=>validateTeachingCases(exported,contrast,query),'A multi-page full export is still not a page');
 }
});

test('The one allowed related join admits only canonical seed17 photo4 with exact references, source pins and explicit A/B/C outcomes',async()=>{
 const mod=await records(),parent=page(),child=page('c-b','correction'),before=JSON.stringify([parent,child]);
 const trace=mod.joinKnownTeachingRecords(parent,child);
 assert.equal(trace.schema,'leaflab_related_teaching_case_v1');assert.equal(trace.scientific_record,false);assert.equal(trace.new_inference,false);
 assert.deepEqual(trace.join,{population:'canonical',seed:17,image_id:4,reference_class:76,reference_name:'passion flower'});
 assert.deepEqual(trace.records.map((r:any)=>r.id),['b-a:17:4','c-b:17:4']);assert.deepEqual(trace.arm_reference_match,{A:true,B:false,C:true});
 assert.equal('D' in trace.arm_reference_match,false);assert.equal(JSON.stringify([parent,child]),before);
 for(const mutate of [
  (v:any)=>v.population.id='exact_sensitivity',(v:any)=>v.selection.seed='29',(v:any)=>v.selection.page=1,
  (v:any)=>v.records[0].seed=29,(v:any)=>v.records[0].image_id=40,(v:any)=>v.records[0].id='c-b:17:40',
  (v:any)=>v.records[0].reference_class=75,(v:any)=>v.records[0].reference_name='rose',
  (v:any)=>v.sources[0].sha256='0'.repeat(64),(v:any)=>v.records[0].reference_match.baseline=true,
  (v:any)=>v.records[0].image_status='available',(v:any)=>v.records=v.records.slice(1),
 ]){const altered=structuredClone(child);mutate(altered);assert.throws(()=>mod.joinKnownTeachingRecords(parent,altered));}
 assert.throws(()=>mod.joinKnownTeachingRecords(child,parent));
});

test('Known-record loading uses exactly two strict seed17/page0 GET slices, never the complete-export route',async()=>{
 const mod=await records(),calls:string[]=[];
 const fetcher:typeof fetch=async(input,init)=>{const url=String(input);calls.push(url);assert.equal(init?.method,'GET');assert.equal(init?.credentials,'same-origin');assert.ok(init?.signal);const q=new URL(url,'http://local').searchParams;return new Response(JSON.stringify(page(q.get('contrast')!,q.get('outcome') as 'correction'|'regression')));};
 const trace=await mod.loadKnownTeachingTrace({fetcher});assert.equal(trace.records[1].id,'c-b:17:4');assert.equal(calls.length,2);
 for(const url of calls){assert.match(url,/^\/api\/teaching-cases\?/);assert.doesNotMatch(url,/export/);const q=new URL(url,'http://local').searchParams;assert.equal(q.get('seed'),'17');assert.equal(q.get('page'),'0');}
});

test('The read deadline, explicit abort and rejected child fail closed without a replacement or real request',async()=>{
 const mod=await records();
 const pending:typeof fetch=async()=>new Promise(()=>{});
 await assert.rejects(mod.loadTeachingCasePage('b-a',selection(),{fetcher:pending,timeoutMs:5}),/timed out/);
 const controller=new AbortController();const work=mod.loadTeachingCasePage('b-a',selection(),{fetcher:pending,signal:controller.signal});controller.abort();await assert.rejects(work,/abort/i);
 await assert.rejects(mod.loadTeachingCasePage('b-a',selection(),{fetcher:async()=>new Response('{}',{status:503})}),/unavailable/);
 await assert.rejects(mod.loadTeachingCasePage('b-a',selection(),{fetcher:async()=>new Response('x'.repeat(256*1024+1))}),/too large/);
 await assert.rejects(mod.loadKnownTeachingTrace({fetcher:async(input)=>new Response(JSON.stringify(String(input).includes('c-b')?page('c-b','regression'):page()))}));
});

test('Complete export admission enforces all matching rows, ordered unique IDs and the exact selected source/filter',async()=>{
 const mod=await records(),exported={...page('b-a','regression','17',0,true),export_scope:'all_matching_seed_photograph_records'};
 assert.equal(mod.validateTeachingExport(exported,'b-a',selection('b-a','regression','17','4'),146).records.length,146);
 assert.throws(()=>mod.validateTeachingExport({...page(),export_scope:'all_matching_seed_photograph_records'},'b-a',selection(),undefined as any));
 assert.throws(()=>validateTeachingCases(exported,'b-a',selection()));
 for(const mutate of [
  (v:any)=>v.records=v.records.slice(0,25),(v:any)=>{v.records=v.records.slice(0,25);v.total_selected=25;v.pages=1;},
  (v:any)=>v.records[1]=v.records[0],(v:any)=>v.records.reverse(),(v:any)=>v.selection.seed='all',
  (v:any)=>v.export_scope='current_page',(v:any)=>v.sources[1].bytes++,
 ]){const altered=structuredClone(exported);mutate(altered);assert.throws(()=>mod.validateTeachingExport(altered,'b-a',selection(),146));}
});

test('The admitted related view shows only explicit A/B/C statuses and both source IDs, not a D outcome or photo',async()=>{
 const mod=await records(),trace=mod.joinKnownTeachingRecords(page(),page('c-b','correction'));
 assert.ok(existsSync(new URL('../src/demo-experience/TeachingRelatedCase.tsx',import.meta.url)));
 const {TeachingRelatedTraceView}=await import('../src/demo-experience/TeachingRelatedCase');
 const html=renderToStaticMarkup(createElement(TeachingRelatedTraceView,{trace,inspectSource:()=>{}}));
 for(const id of ['b-a:17:4','c-b:17:4'])assert.ok(html.includes('data-evidence-identity="'+id+'"'));
 assert.match(html,/Ordinary distillation \(A\)/);assert.match(html,/View-matched teaching \(B\)/);assert.match(html,/Relative transfer \(C\)/);
 assert.equal((html.match(/Matches reference/g)||[]).length,2);assert.equal((html.match(/Differs from reference/g)||[]).length,1);
 assert.match(html,/one fitted seed/i);assert.match(html,/does not identify the mechanism/);assert.match(html,/remain unspecified/);
 assert.doesNotMatch(html,/<img|Disrupted relative pairing \(D\)|D matches|score vector:|wrong class:/);
 assert.match(html,/Two-record trace/);
});

test('Full export keeps the exact admitted text and scope; blocked delivery leaves selectable recovery, never a success-to-disk claim',async()=>{
 const mod=await records(),value={...page('b-a','regression','17',0,true),export_scope:'all_matching_seed_photograph_records'},text='\n'+JSON.stringify(value,null,1)+'\n';
 let calls=0;const result=await mod.loadTeachingExport('b-a',selection('b-a','regression','17','3'),146,{fetcher:async(input)=>{calls++;const q=new URL(String(input),'http://local').searchParams;assert.equal(q.has('page'),false);assert.equal(q.get('seed'),'17');return new Response(text);}});
 assert.equal(result.text,text);assert.equal(result.data.records.length,146);assert.equal(calls,1);
 let attempted='';assert.equal(mod.attemptTeachingDownload(result.text,'exact.json',(payload:string)=>{attempted=payload;throw Error('Browser blocked download');}),false);assert.equal(attempted,text);
 assert.equal(mod.attemptTeachingDownload(result.text,'exact.json',()=>{}),true);
 const source=readFileSync(new URL('../src/demo-experience/TeachingExport.tsx',import.meta.url),'utf8');
 assert.match(source,/ExportPanel/);assert.match(source,/AbortController/);assert.match(source,/Download requested/);assert.doesNotMatch(source,/saved to disk|Download complete/);
});

test('Related paths pin the full parent and remain presentation selectors, not a new scientific contrast',async()=>{
 const mod=await records(),parent=selection();parent.set('case_record','b-a:17:4');parent.set('class_id','76');
 const path=mod.relatedTeachingPath('/flowers/phases/fixed',parent),q=new URLSearchParams(path.split('?')[1]);
 assert.equal(q.get('contrast'),'b-a');assert.equal(q.get('case_related'),'c-b:17:4');assert.equal(q.get('case_record'),'b-a:17:4');assert.equal(q.get('case_seed'),'17');assert.equal(q.get('case_page'),'0');
 assert.equal(mod.relatedTeachingParentPath('/flowers/phases/fixed',q),'/flowers/phases/fixed?'+parent);
 const roundTrip=new URLSearchParams(fixedViewPath('/flowers/phases/fixed?contrast=b-a',q).split('?')[1]);assert.equal(roundTrip.get('case_related'),'c-b:17:4');
 assert.equal(fixedStudyQuery(q).has('case_related'),false);
});

test('The exact parent offers the explicit child and a compact missing-asset notice, never a substituted photograph',()=>{
 const query=selection();query.set('case_record','b-a:17:4');
 const html=renderToStaticMarkup(createElement(TeachingCases,{route:'/flowers/phases/fixed',query,contrast:'b-a',initialData:page(),navigate:()=>{},onReceipt:()=>{}}));
 assert.match(html,/Follow this photograph in C−B/);assert.match(html,/data-open-related="c-b:17:4"/);assert.match(html,/data-restore-key="teaching-case/);
 assert.match(html,/Test photograph not attached/);assert.doesNotMatch(html,/<img/);
 assert.match(html,/All 146 matching rows/);assert.match(html,/Export all matching rows/);
 const css=readFileSync(new URL('../src/demo-experience/claim-teaching.css',import.meta.url),'utf8');assert.match(css,/\.teaching-unavailable-photo[^}]*min-height:0/);
});

test('A related request whose parent is excluded stays explicitly unavailable instead of selecting an adjacent parent',()=>{
 const query=selection('b-a','regression','17','1');query.set('case_record','b-a:17:4');query.set('case_related','c-b:17:4');
 const html=renderToStaticMarkup(createElement(TeachingCases,{route:'/flowers/phases/fixed',query,contrast:'b-a',initialData:page('b-a','regression','17',1),navigate:()=>{},onReceipt:()=>{}}));
 assert.match(html,/data-excluded-record="b-a:17:4"/);assert.match(html,/Related record unavailable/);assert.doesNotMatch(html,/data-related-record=|data-case-selected/);
});

function fixedScrollFixture(){
 const completed=read('docs/finishing/2026-10-20/evidence-register.json');
 const envelope=validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:completed.pin,register:completed.value});
 const props={route:'/flowers/phases/fixed',query:new URLSearchParams('contrast=b-a'),navigate:()=>{},onReceipt:()=>{}};
 // Compose the actual scene tables and an admitted ledger; no production-only test injection.
 const scene=renderToStaticMarkup(createElement(TeachingScene,{...props,envelope}));
 const ledger=renderToStaticMarkup(createElement(TeachingCases,{...props,query:selection(),contrast:'b-a',initialData:page()}));
 const tags=[...(scene+ledger).matchAll(/<div[^>]*class="[^"]*\bev-table-scroll\b[^"]*"[^>]*>/g)].map(match=>match[0]);
 const nodes=tags.map((tag,index)=>{
  const attrs=Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(match=>[match[1],match[2]]));
  return {id:attrs.id||'',getAttribute:(name:string)=>attrs[name]??null,scrollTop:11*(index+1),scrollLeft:17*(index+1)};
 });
 let order=[...nodes];const main={scrollTop:702,querySelectorAll:(selector:string)=>selector==='details'?[]:order};
 const scrolling={scrollTop:7,scrollLeft:5},root={activeElement:null,getElementById:()=>main,scrollingElement:scrolling,documentElement:scrolling};
 return {tags,nodes,main,scrolling,root,reorder(){order.reverse();}};
}

test('The rendered fixed scene plus admitted ledger declares unique identities for all four actual table scroll owners',()=>{
 const f=fixedScrollFixture();assert.equal(f.tags.length,4);
 const identities=f.nodes.map(node=>node.getAttribute('data-restore-key')||node.getAttribute('aria-label')||node.id);
 assert.ok(identities.every(Boolean),'No actual scroll owner may be omitted from keyed restoration');assert.equal(new Set(identities).size,4);
 for(const key of ['fixed-exact-contrast-table','fixed-all-seed-arm-table'])assert.ok(identities.includes(key));
 const saved=readStudioPosition(f.root as unknown as Document);assert.equal(saved.scrolls?.length,4);assert.equal(Object.keys(saved.keyedScrolls||{}).length,4);
});

test('Actual rendered scroll keys permit ready restoration of all nonzero table positions after DOM order changes',()=>{
 const f=fixedScrollFixture(),saved=readStudioPosition(f.root as unknown as Document),before=f.nodes.map(node=>({top:node.scrollTop,left:node.scrollLeft}));
 f.reorder();for(const node of f.nodes){node.scrollTop=0;node.scrollLeft=0;}f.main.scrollTop=0;f.scrolling.scrollTop=0;f.scrolling.scrollLeft=0;
 assert.equal(applyStudioPosition(saved,f.main as unknown as HTMLElement,f.root as unknown as Document),true,'Four saved owners require four stable keys, not a positional guess');
 assert.deepEqual(f.nodes.map(node=>({top:node.scrollTop,left:node.scrollLeft})),before);assert.equal(f.main.scrollTop,702);assert.deepEqual(f.scrolling,{scrollTop:7,scrollLeft:5});
});

test('A missing saved scroll key still refuses readiness instead of weakening cardinality to force focus restoration',()=>{
 const f=fixedScrollFixture(),saved=readStudioPosition(f.root as unknown as Document),keys=Object.keys(saved.keyedScrolls||{});assert.equal(keys.length,4);
 for(const key of keys)if(key.includes('fixed-exact-contrast-table')||key.includes('fixed-all-seed-arm-table'))delete saved.keyedScrolls![key];
 assert.equal(saved.scrolls?.length,4);assert.equal(Object.keys(saved.keyedScrolls!).length,2,'Reproduce the previously captured four-owner/two-key mismatch');
 assert.equal(applyStudioPosition(saved,f.main as unknown as HTMLElement,f.root as unknown as Document),false);
});
