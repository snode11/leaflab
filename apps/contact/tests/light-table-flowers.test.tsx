import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import React,{Children,isValidElement,type ReactElement,type ReactNode} from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {FIXED_CLASSES} from '../src/walk/fixed-classes';

const prefix='outputs/preservation/flowers102_final_test_56274021_20261017/retained/';
function read(path:string){const bytes=readFileSync(new URL('../../../'+path,import.meta.url));return {value:JSON.parse(bytes.toString()),pin:{path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')}};}
const canonical=read(prefix+'test/run/canonical.json'),labels=read(prefix+'admission/run/scoring-labels.json');
const register=read('docs/finishing/2026-10-20/evidence-register.json');
const envelope={schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:register.pin,register:register.value};
const references=new Map<number,number>(labels.value.rows.map((r:any)=>[r.image_id,r.label]));
function exported(contrast:string,outcome:'correction'|'regression'){
 const source=canonical.value.metrics.contrasts[contrast.toUpperCase()];
 const records=source.seeds.flatMap((s:any)=>s[outcome+'_ids'].map((image_id:number)=>({id:`${contrast}:${s.seed}:${image_id}`,image_id,seed:s.seed,outcome,reference_class:references.get(image_id),reference_name:FIXED_CLASSES.names[references.get(image_id)!],reference_match:{baseline:outcome==='regression',candidate:outcome==='correction'},image_status:'not_attached'})));
 return {schema:'leaflab_teaching_cases_v1',status:'complete',origin:'saved',live_inference:false,export_scope:'all_matching_seed_photograph_records',population:{id:'canonical',photographs:6149,classes:102,seeds:[17,29,43],paired_records:18447},selection:{contrast,outcome,seed:'all',page:0},counts:{corrections:source.seed_photo_totals.corrections,regressions:source.seed_photo_totals.regressions,net:source.seed_photo_totals.net_correct},total_selected:records.length,pages:Math.max(1,Math.ceil(records.length/25)),page_size:25,records,sources:[canonical.pin,labels.pin],limitations:['Repeated fitted-seed/photograph decisions; original test photographs are not attached.']};
}
async function dataModule(){assert.ok(existsSync(new URL('../src/light-table/flowers-data.ts',import.meta.url)),'source-backed Flowers adapter is absent');return import('../src/light-table/flowers-data');}
async function viewModule(){assert.ok(existsSync(new URL('../src/light-table/FlowersMap.tsx',import.meta.url)),'Flowers light-table instrument is absent');return import('../src/light-table/FlowersMap');}
function nodes(node:ReactNode):ReactElement<any>[]{return Children.toArray(node).flatMap(child=>isValidElement(child)?[child as ReactElement<any>,...nodes((child as ReactElement<any>).props.children)]:[]);}

test('102 stable official classes use exact counts and reconcile all four saved macro effects',async()=>{
 const m=await dataModule(),summary=m.flowersSummary(envelope);
 assert.deepEqual(m.FLOWERS_CONTRASTS,['b-a','c-a','c-b','c-d']);
 for(const contrast of m.FLOWERS_CONTRASTS){
  const rows=m.flowersClasses(contrast);
  assert.equal(rows.length,102);assert.deepEqual(rows.map(r=>r.id),Array.from({length:102},(_,i)=>i));
  assert.deepEqual(rows.map(r=>r.name),FIXED_CLASSES.names);assert.equal(rows.reduce((n,r)=>n+r.support,0),6149);
  assert.ok(Math.abs(rows.reduce((n,r)=>n+r.delta,0)/102-summary[contrast].point)<1e-10);
  assert.deepEqual(rows[43].seeds.map(r=>r.seed),[17,29,43]);
  for(const row of rows)for(const seed of row.seeds)assert.ok(Math.abs(seed.delta-(seed.candidateCorrect-seed.referenceCorrect)/row.support*100)<1e-12);
 }
 const rows=m.flowersClasses('b-a');
 assert.deepEqual(m.flowersDirections(rows),{positive:86,zero:11,negative:5});
 const fire=rows[20];assert.equal(fire.name,'fire lily');assert.equal(fire.delta,0);assert.equal(fire.corrections,1);assert.equal(fire.regressions,1);
 assert.equal(m.flowersDirection(fire),'No net change');
 assert.ok(summary['c-d'].low<0&&summary['c-d'].high>0);assert.ok(Math.abs(summary['c-d'].low-(-.06920594050758145))<1e-12);
});

test('the official label join supplies exact per-class seed record IDs and rejects conflicting counts/source',async()=>{
 const m=await dataModule();
 for(const contrast of m.FLOWERS_CONTRASTS){
  const a=exported(contrast,'correction'),b=exported(contrast,'regression'),before=JSON.stringify([a,b]);
  const joined=m.flowersRecords(contrast,a,b);
  assert.equal(joined.records.length,a.records.length+b.records.length);
  for(const row of joined.records)assert.equal(row.reference_class,references.get(row.image_id));
  assert.equal(JSON.stringify([a,b]),before);
 }
 const joined=m.flowersRecords('b-a',exported('b-a','correction'),exported('b-a','regression'));
 const fire=joined.records.filter(r=>r.reference_class===20);assert.equal(fire.length,2);
 assert.deepEqual(fire.map(r=>r.outcome).sort(),['correction','regression']);
 for(const change of [(v:any)=>v.sources[1].sha256='0'.repeat(64),(v:any)=>v.records[0].reference_class=20,(v:any)=>v.records.pop(),(v:any)=>v.records[0].id='b-a:17:9999']){
  const bad=structuredClone(exported('b-a','correction'));change(bad);assert.throws(()=>m.flowersRecords('b-a',bad,exported('b-a','regression')));
 }
 const changed=structuredClone(envelope);changed.register.studies[1].populations.canonical.contrasts['B-A'].macro_interval.point+=.01;
 assert.throws(()=>m.flowersSummary(changed));
});

test('controlled map/contrast/class/record selection preserves stable IDs, exact seed rows and zero semantics',async()=>{
 const m=await dataModule(),v=await viewModule(),summary=m.flowersSummary(envelope),records=m.flowersRecords('b-a',exported('b-a','correction'),exported('b-a','regression'));
 assert.deepEqual(v.DEFAULT_FLOWERS,{contrast:'b-a',classId:0});
 const changed:any[]=[],observed:any[]=[],props={selection:{contrast:'b-a' as const,classId:20},onChange:(next:unknown)=>changed.push(next),onObserve:(next:unknown)=>observed.push(next),replay:0,reducedMotion:true,summary,records};
 const tree=v.FlowersMapBody(props),markup=html(tree),all=nodes(tree);
 assert.equal((markup.match(/data-flowers-class=/g)||[]).length,102);
 assert.equal((markup.match(/data-flowers-seed=/g)||[]).length,3);
 const text=markup.replace(/<[^>]*>/g,'');
 assert.match(text,/No net change/);assert.match(text,/1 correction/);assert.match(text,/1 regression/);
 assert.doesNotMatch(markup,/<img|unchanged decisions|no changes/i);
 const fireRecords=records.records.filter(r=>r.reference_class===20);
 for(const record of fireRecords)assert.ok(markup.includes(record.id));
 all.find(n=>n.props['data-flowers-class']===76)!.props.onClick();assert.deepEqual(changed.pop(),{contrast:'b-a',classId:76});
 all.find(n=>n.props['data-flowers-contrast']==='c-d')!.props.onClick();assert.deepEqual(changed.pop(),{contrast:'c-d',classId:20});
 all.find(n=>n.props['data-flowers-record']===fireRecords[0].id)!.props.onClick();assert.deepEqual(changed.pop(),{contrast:'b-a',classId:20,recordId:fireRecords[0].id});
 all.find(n=>n.props['data-flowers-observe'])!.props.onClick();assert.equal(observed.length,1);assert.match(observed[0].source,/1b133c918446/);assert.match(observed[0].detail,/fire lily/);
 assert.ok(observed[0].source.includes(register.pin.sha256),'observation must retain the macro interval source identity');
 const stale=html(v.FlowersMapBody({...props,selection:{...props.selection,recordId:'b-a:17:4'}}));assert.match(stale,/record does not belong/);
});

test('saved reading uses only admitted GET sources and returns exact complete class record IDs',async()=>{
 const m=await dataModule(),calls:string[]=[];
 const fetcher:typeof fetch=async(input,init)=>{
  const url=String(input);calls.push(url);assert.equal(init?.method,'GET');assert.equal(init?.credentials,'same-origin');assert.ok(init?.signal);
  if(url==='/api/completed-studies')return new Response(JSON.stringify(envelope));
  assert.match(url,/^\/api\/teaching-cases(?:\/export)?\?/);
  const q=new URL(url,'http://fixture').searchParams,value=exported(q.get('contrast')!,q.get('outcome') as 'correction'|'regression');
  if(!url.startsWith('/api/teaching-cases/export'))value.records=value.records.slice(0,25);
  return new Response(JSON.stringify(value));
 };
 assert.ok((await m.loadFlowersSummary({fetcher}))['b-a'].point>4);
 const result=await m.loadFlowersRecords('b-a',{fetcher});assert.equal(calls.length,5);assert.equal(result.records.length,1599);
 assert.equal(result.records.filter(r=>r.reference_class===20).length,2);
 await assert.rejects(m.loadFlowersSummary({fetcher:async()=>new Response('{}')}));
 await assert.rejects(m.loadFlowersRecords('b-a',{fetcher:async()=>new Response('{}',{status:503})}));
 const abort=new AbortController();abort.abort();const forbidden:typeof fetch=async()=>{throw Error('aborted read must not fetch');};
 await assert.rejects(m.loadFlowersSummary({signal:abort.signal,fetcher:forbidden}),/abort/i);
 await assert.rejects(m.loadFlowersRecords('b-a',{signal:abort.signal,fetcher:forbidden}),/abort/i);
});

test('summary cancellation/deadline settle even if a replaced read ignores its abort signal',async()=>{
 const m=await dataModule(),pending:typeof fetch=async()=>new Promise(()=>{});
 const limit=async(task:Promise<unknown>)=>Promise.race([task.then(()=> 'unexpected success',e=>String(e)),new Promise<string>(resolve=>setTimeout(()=>resolve('read never settled'),50))]);
 assert.match(await limit(m.loadFlowersSummary({fetcher:pending,timeoutMs:5})),/timed out/i);
 const controller=new AbortController(),task=m.loadFlowersSummary({fetcher:pending,signal:controller.signal});controller.abort();
 assert.match(await limit(task),/abort/i);
});

test('signed cell magnitude uses portable percentage sizing rather than dimensional division',async()=>{
 await viewModule();const css=readFileSync(new URL('../src/light-table/flowers-map.css',import.meta.url),'utf8');
 assert.match(css,/\.ltf-cell-magnitude\{[^}]*width:var\(--flower-magnitude\)/);
 assert.doesNotMatch(css,/\/\s*100%/);
});

test('observed macro source retains the exact authenticated register pin',async()=>{
 const m=await dataModule();assert.deepEqual(m.flowersSummary(envelope)['b-a'].source,register.pin);
});

test('three seed rails link exact signed values on one declared scale without moving score values',async()=>{
 const m=await dataModule(),v=await viewModule();
 const markup=html(<v.FlowersMapBody selection={{contrast:'b-a',classId:43}} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={false}/>);
 const rails=[...markup.matchAll(/<svg[^>]*data-flowers-seed-rail="([^"]+)"[^>]*data-seed-value="([^"]+)"/g)];
 assert.deepEqual(rails.map(r=>Number(r[1])),[17,29,43]);
 assert.deepEqual(rails.map(r=>Number(r[2])),m.flowersClasses('b-a')[43].seeds.map(r=>r.delta));
 assert.ok(markup.includes('±'+m.FLOWERS_SEED_LIMIT+' pp'));
 assert.equal((markup.match(/data-seed-zero=/g)||[]).length,3);
 assert.doesNotMatch(markup,/<animate/);
});

test('linked selection emphasis is visible, finite, cancellable and bypassed for reduced motion',async()=>{
 const v=await viewModule();assert.equal(typeof v.emphasizeFlowersSelection,'function');
 let started=0,cancelled=0,queried=0;
 const root={querySelectorAll(selector:string){queried++;assert.match(selector,/data-flowers-seed/);return Array.from({length:4},()=>({animate(frames:any[],options:any){started++;assert.ok(frames[0].backgroundColor);assert.ok(frames[0].boxShadow);assert.equal(options.duration,440);assert.equal(options.iterations,undefined);return {cancel(){cancelled++;}};}}));}};
 const stop=v.emphasizeFlowersSelection(root as any,false);assert.equal(started,4);stop();assert.equal(cancelled,4);
 v.emphasizeFlowersSelection(root as any,true)();assert.equal(queried,1);assert.equal(started,4);
});

test('all four contrasts and keyboard actions retain common signed scales without equivalence or photo claims',async()=>{
 const m=await dataModule(),v=await viewModule(),summary=m.flowersSummary(envelope);
 assert.equal(v.flowersClassForKey(20,'ArrowRight'),21);assert.equal(v.flowersClassForKey(0,'ArrowLeft'),101);
 assert.equal(v.flowersClassForKey(14,'ArrowDown'),26);assert.equal(v.flowersClassForKey(20,'Home'),0);assert.equal(v.flowersClassForKey(20,'End'),101);
 for(let id=0;id<102;id++)assert.equal(v.flowersClassForKey(v.flowersClassForKey(id,'ArrowDown'),'ArrowUp'),id,'vertical wrap must keep its visible column, including the short final row');
 for(const contrast of m.FLOWERS_CONTRASTS){
  const markup=html(<v.FlowersMapBody selection={{contrast,classId:20}} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={false} summary={summary}/>);
  assert.equal((markup.match(/data-flowers-contrast=/g)||[]).length,4);
  assert.match(markup,/shared.*−1.*\+6/);assert.match(markup,/98\.75%/);assert.match(markup,/conditional on three fitted seeds/);
  assert.match(markup,/not independent photographs/);assert.doesNotMatch(markup,/<img/);
  if(contrast==='c-d')assert.match(markup,/crosses zero.*not equivalence/i);
 }
 const css=readFileSync(new URL('../src/light-table/flowers-map.css',import.meta.url),'utf8');
 assert.match(css,/prefers-reduced-motion/);assert.match(css,/focus-visible/);assert.doesNotMatch(css,/infinite/);
 const component=readFileSync(new URL('../src/light-table/FlowersMap.tsx',import.meta.url),'utf8');
 assert.doesNotMatch(component,/import\s+['"][^'"]+\.css|setInterval|\.run\(|method:\s*['"]POST/);
});

test('desktop composition removes the nested card and presents a dense fixed 12-column matrix',async()=>{
 const v=await viewModule(),css=readFileSync(new URL('../src/light-table/flowers-map.css',import.meta.url),'utf8');
 const outer=css.match(/\.lt-flowers\{([^}]*)\}/)![1],cells=css.match(/\.ltf-class-map\{([^}]*)\}/)![1];
 assert.ok(/padding:0[;}]/.test(outer+'}'),'the shell already supplies instrument padding');
 assert.ok(outer.includes('border:0'),'do not put the canvas in a second card');
 assert.match(cells,/repeat\(12,minmax\(0,1fr\)\)/);
 assert.match(css,/\.ltf-cell-name\{[^}]*display:none/,'names remain in accessible labels/tooltips/detail, not 102 tall rows');
 const markup=html(<v.FlowersMapBody selection={{contrast:'b-a',classId:20}} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true}/>);
 assert.match(markup,/data-flowers-columns="12"/);assert.match(markup,/12-column/);
 assert.equal((markup.match(/data-flowers-class=/g)||[]).length,102);
 assert.match(markup,/aria-label="20, fire lily;/);assert.match(markup,/title="20 · fire lily/);
});

test('both Flowers Retry actions transfer only their own active focus before loading, never after',async()=>{
 const v=await viewModule(),selection={contrast:'b-a' as const,classId:20},before=JSON.stringify(selection);
 for(const error of [{summaryError:true},{recordsError:true}]){
  const events:string[]=[],document={activeElement:null as unknown},other={id:'another-control'},duringRetry:unknown[]=[];
  const surface={focus(options:unknown){assert.deepEqual(options,{preventScroll:true});events.push('focus');document.activeElement=surface;}};
  const button={ownerDocument:document,closest(selector:string){assert.equal(selector,'#main-workspace');return surface;}};
  const tree=v.FlowersMapBody({selection,onChange:()=>{throw Error('Retry must not change selection');},onObserve:()=>{},replay:0,reducedMotion:true,...error,onRetry:()=>{events.push('retry');duringRetry.push(document.activeElement);}});
  const retry=nodes(tree).find(n=>n.type==='button'&&n.props.children==='Retry the same source');assert.ok(retry);
  document.activeElement=button;retry.props.onClick({currentTarget:button});
  assert.deepEqual(events,['focus','retry']);assert.equal(duringRetry[0],surface);
  document.activeElement=other;events.length=0;retry.props.onClick({currentTarget:button});
  assert.deepEqual(events,['retry']);assert.equal(duringRetry[1],other);
  await Promise.resolve();assert.equal(document.activeElement,other,'completion cannot take focus back');
  assert.equal(JSON.stringify(selection),before);
 }
});

test('contrast cards distinguish pending intervals from a settled unavailable source',async()=>{
 const v=await viewModule(),props={selection:{contrast:'b-a' as const,classId:20},onChange:()=>{},onObserve:()=>{},replay:0,reducedMotion:true};
 const pending=html(<v.FlowersMapBody {...props}/>),failed=html(<v.FlowersMapBody {...props} summaryError/>);
 assert.equal((pending.match(/Saved interval loading/g)||[]).length,4);assert.doesNotMatch(pending,/Saved interval unavailable/);
 assert.equal((failed.match(/Saved interval unavailable/g)||[]).length,4);assert.doesNotMatch(failed,/Saved interval loading/);
 const m=await dataModule(),recovered=html(<v.FlowersMapBody {...props} summary={m.flowersSummary(envelope)}/>);
 assert.doesNotMatch(recovered,/Saved interval loading|Saved interval unavailable/);assert.match(recovered,/\+4\.3956 pp/);
});

test('whole-study recipe recalls use every class and seed, not a selected favourable example',async()=>{
 const m=await dataModule();assert.equal(typeof m.flowersStudy,'function');
 const sourceBefore=JSON.stringify(FIXED_CLASSES),summary=m.flowersSummary(envelope);
 for(const contrast of m.FLOWERS_CONTRASTS){
  const study=m.flowersStudy(contrast),population=register.value.studies[1].populations.canonical;
  assert.ok(Math.abs(study.referenceRecall-population.arms[study.referenceArm].macro_recall.mean*100)<1e-10);
  assert.ok(Math.abs(study.candidateRecall-population.arms[study.candidateArm].macro_recall.mean*100)<1e-10);
  assert.ok(Math.abs(study.candidateRecall-study.referenceRecall-summary[contrast].point)<1e-10);
  assert.equal(study.classes,102);assert.equal(study.photographs,6149);assert.deepEqual(study.seeds,[17,29,43]);
  assert.equal(study.corrections,summary[contrast].corrections);assert.equal(study.regressions,summary[contrast].regressions);
 }
 const primary=m.flowersStudy('b-a');assert.equal(primary.referenceRecall.toFixed(2),'86.82');assert.equal(primary.candidateRecall.toFixed(2),'91.21');
 assert.equal(primary.delta.toFixed(2),'4.40');assert.equal(primary.corrections,1182);assert.equal(primary.regressions,417);
 assert.deepEqual(primary.directions,{positive:86,zero:11,negative:5});assert.equal(JSON.stringify(FIXED_CLASSES),sourceBefore);
 const contradictory=structuredClone(envelope);const arm=contradictory.register.studies[1].populations.canonical.arms.A;
 arm.seeds[0].macro_recall+=.003;arm.macro_recall.mean+=.001;
 assert.throws(()=>m.flowersSummary(contradictory),'endpoint means must reconcile exact class correct counts, not only their contrast');
});

test('Flowers leads with a named whole-study comparison, general benefit and harms before class drill-down',async()=>{
 const m=await dataModule(),v=await viewModule(),summary=m.flowersSummary(envelope);
 const markup=html(<v.FlowersMapBody selection={{contrast:'b-a',classId:0}} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true} summary={summary}/>);
 const text=markup.replace(/<[^>]*>/g,'');
 assert.match(markup,/data-flowers-study="b-a"/);assert.ok(markup.indexOf('data-flowers-study=')<markup.indexOf('data-flowers-class='));
 assert.match(text,/same compact student/i);assert.match(text,/Ordinary distillation/);assert.match(text,/View-matched distillation/);
 assert.match(text,/86\.82%/);assert.match(text,/91\.21%/);assert.match(text,/\+4\.40 pp/);
 assert.match(text,/whole.study mean macro recall/i);assert.match(text,/102 classes.*three fitted seeds/i);
 assert.match(text,/Average recognition rate across flower classes/);assert.doesNotMatch(text,/extra photos per|pooled accuracy/i);
 assert.match(text,/1,182 corrections/);assert.match(text,/417 regressions/);assert.match(text,/18,447 seed–photograph/);
 assert.match(text,/86 net gains.*11 no net change.*5 net losses/);
 assert.match(text,/official test photographs.*unavailable/i);assert.equal((markup.match(/data-flowers-class=/g)||[]).length,102);
 assert.match(text,/A · Ordinary distillation/);assert.match(text,/B · View-matched distillation/);
 const control=html(<v.FlowersMapBody selection={{contrast:'c-d',classId:0}} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true} summary={summary}/>);
 assert.match(control,/Pairing remains unresolved/);assert.doesNotMatch(control,/Teaching improved this study|proven improvement/);
 for(const contrast of m.FLOWERS_CONTRASTS){
  const study=m.flowersStudy(contrast),view=html(<v.FlowersMapBody selection={{contrast,classId:0}} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true} summary={summary}/>);
  assert.ok(view.includes(`${study.referenceArm} · ${study.referenceRecipe.name}`));assert.ok(view.includes(`${study.candidateArm} · ${study.candidateRecipe.name}`));
 }
});

test('clarity defaults to first official class without replacing existing held selections',async()=>{
 const v=await viewModule();let changes=0;
 assert.deepEqual(v.DEFAULT_FLOWERS,{contrast:'b-a',classId:0});
 for(const classId of [0,20,43,76]){
  const selection={contrast:'c-d' as const,classId},before=JSON.stringify(selection);
  const markup=html(<v.FlowersMapBody selection={selection} onChange={()=>{changes++;}} onObserve={()=>{}} replay={0} reducedMotion={true}/>);
  assert.ok(markup.includes('data-flowers-selection="c-d:'+classId+'"'));assert.equal(JSON.stringify(selection),before);
 }
 assert.equal(changes,0);
});

test('kept observations distinguish the whole-study finding from the selected class detail',async()=>{
 const m=await dataModule(),v=await viewModule(),observed:any[]=[];
 const tree=v.FlowersMapBody({selection:{contrast:'b-a',classId:20},onChange:()=>{},onObserve:value=>observed.push(value),replay:0,reducedMotion:true,summary:m.flowersSummary(envelope)});
 nodes(tree).find(n=>n.props['data-flowers-observe'])!.props.onClick();
 assert.match(observed[0].detail,/Whole study/);assert.match(observed[0].detail,/102 classes/);assert.match(observed[0].detail,/1182 corrections/);assert.match(observed[0].detail,/417 regressions/);
 assert.match(observed[0].detail,/Class detail: fire lily/);assert.ok(observed[0].detail.length<=1000);
});

test('Flowers distinguishes fixed Compact/ten-view procedure from separately trained checkpoints and a training-only teacher',async()=>{
 const v=await viewModule(),markup=html(<v.FlowersMapBody selection={{contrast:'b-a',classId:0}} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true}/>);
 const text=markup.replace(/<[^>]*>/g,'');
 assert.match(text,/Same Compact architecture and ten-view prediction procedure; separately trained checkpoints/);
 assert.match(text,/vision-only DINOv2 teacher.*teaching.*not running.*saved demo/i);
});

test('the result summary exposes all four recipe means without a disclosure or best-recipe filter',async()=>{
 const m=await dataModule(),v=await viewModule(),before=JSON.stringify(FIXED_CLASSES);
 const markup=html(<v.FlowersMapBody selection={{contrast:'b-a',classId:0}} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true}/>);
 assert.equal((markup.match(/data-flowers-recipe="/g)||[]).length,4,'all four endpoint means must be visible together');
 const scores={A:'86.82',B:'91.21',C:'91.69',D:'91.51'};
 for(const [arm,value] of Object.entries(scores)){
  const card=markup.match(new RegExp('<article[^>]*data-flowers-recipe="'+arm+'"[^>]*>[\\s\\S]*?<\\/article>'))?.[0];
  assert.ok(card,arm);assert.ok(card.includes(value+'%'),arm+' must retain its real mean');
  assert.doesNotMatch(card,/<details|<summary/);
 }
 assert.match(markup,/Three fitted-seed means.*not an ensemble/);
 assert.equal(JSON.stringify(FIXED_CLASSES),before);
});

test('the large headline and four-recipe role highlights follow the chosen contrast, not the class',async()=>{
 const m=await dataModule(),v=await viewModule(),summary=m.flowersSummary(envelope);
 for(const contrast of m.FLOWERS_CONTRASTS){
  const study=m.flowersStudy(contrast),render=(classId:number)=>html(<v.FlowersMapBody selection={{contrast,classId}} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true} summary={summary}/>);
  const markup=render(0),hero=markup.match(/<section[^>]*data-flowers-hero="[^"]+"[^>]*>[\s\S]*?<\/section>/)?.[0];
  assert.ok(hero,'the selected whole-study result must be explicit');
  assert.ok(hero.includes('data-flowers-hero="'+contrast+'"'));
  assert.ok(hero.includes('data-flowers-headline-delta="'+study.delta+'"'));
  for(const [arm,role] of [[study.referenceArm,'baseline'],[study.candidateArm,'candidate']] as const){
   assert.match(markup,new RegExp('data-flowers-recipe="'+arm+'" data-study-role="'+role+'"'));
  }
  assert.equal(render(20).match(/<section[^>]*data-flowers-hero="[^"]+"[^>]*>[\s\S]*?<\/section>/)?.[0],hero,'class selection cannot change the whole-study comparison');
  if(contrast==='c-d')assert.match(hero,/Pairing remains unresolved/);
 }
});

test('optional ordering and visual scrub preserve old selections and reject invalid presentation values',async()=>{
 const v=await viewModule();assert.deepEqual(v.DEFAULT_FLOWERS,{contrast:'b-a',classId:0});
 assert.equal(Boolean(v.validFlowersSelection(v.DEFAULT_FLOWERS)),true);
 for(const patch of [{order:'best'},{order:null},{scrub:-1},{scrub:101},{scrub:NaN},{scrub:Infinity},{scrub:'50'},{scrub:true}])assert.equal(Boolean(v.validFlowersSelection({...v.DEFAULT_FLOWERS,...patch} as any)),false,JSON.stringify(patch));
 const tree=v.FlowersMapBody({selection:v.DEFAULT_FLOWERS,onChange:()=>{},onObserve:()=>{},replay:0,reducedMotion:true}),all=nodes(tree);
 assert.equal(all.find(n=>n.props['data-flowers-order']==='id')?.props['aria-pressed'],true);
 assert.equal(all.find(n=>n.props['data-flowers-scrub'])?.props.value,100,'Old selections display the final measured candidate endpoint');
});

test('both map orders retain all 102 source identities and stable signed-change ties in every contrast',async()=>{
 const m=await dataModule(),v=await viewModule();assert.equal(typeof (v as any).orderFlowersClasses,'function');
 const before=JSON.stringify(FIXED_CLASSES);
 for(const contrast of m.FLOWERS_CONTRASTS){
  const source=m.flowersClasses(contrast),original=JSON.stringify(source);
  for(const order of ['id','change'] as const){
   const expected=[...source].sort(order==='id'?(a,b)=>a.id-b.id:(a,b)=>b.delta-a.delta||a.id-b.id),ordered=(v as any).orderFlowersClasses(source,order);
   assert.deepEqual(ordered.map((r:any)=>r.id),expected.map(r=>r.id));assert.equal(new Set(ordered.map((r:any)=>r.id)).size,102);
   for(const row of ordered)assert.equal(row,source[row.id],'Sorting must retain the original class object, not index a different record');
   const markup=html(<v.FlowersMapBody selection={{contrast,classId:20,order} as any} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true}/>);
   assert.deepEqual([...markup.matchAll(/data-flowers-class="(\d+)"/g)].map(match=>Number(match[1])),expected.map(row=>row.id));
   assert.equal((markup.match(/tabindex="0"/g)||[]).length,1);assert.ok(markup.includes('data-flowers-detail="20"'));
  }
  assert.equal(JSON.stringify(source),original);
 }
 assert.equal(JSON.stringify(FIXED_CLASSES),before);
});

test('sort and scrub keep the exact selected class/record and observation source; other choices retain presentation preferences',async()=>{
 const m=await dataModule(),v=await viewModule(),records=m.flowersRecords('b-a',exported('b-a','correction'),exported('b-a','regression')),summary=m.flowersSummary(envelope),record=records.records.find(r=>r.reference_class===20)!;
 const selection={contrast:'b-a' as const,classId:20,recordId:record.id},updates:any[]=[],observed:any[]=[],calls:string[]=[];
 const body=(held:any)=>v.FlowersMapBody({selection:held,onChange:(next:unknown)=>{calls.push('change');updates.push(next);},onObserve:(value:unknown)=>observed.push(value),replay:0,reducedMotion:true,summary,records,onPrepareReorder:()=>calls.push('prepare')} as any);
 let all=nodes(body(selection));all.find(n=>n.props['data-flowers-observe'])!.props.onClick();
 const sort=all.find(n=>n.props['data-flowers-order']==='change');assert.ok(sort);sort.props.onClick();
 assert.deepEqual(calls,['prepare','change']);assert.deepEqual(updates.at(-1),{...selection,order:'change'});
 const sorted=updates.at(-1);all=nodes(body(sorted));const scrub=all.find(n=>n.props['data-flowers-scrub']);assert.ok(scrub);scrub.props.onChange({currentTarget:{valueAsNumber:50}});
 assert.deepEqual(updates.at(-1),{...sorted,scrub:50});const midpoint=updates.at(-1),markup=html(body(midpoint));
 assert.ok(markup.includes('data-flowers-record-detail="'+record.id+'"'));assert.ok(markup.includes('data-flowers-detail="20"'));
 all=nodes(body(midpoint));all.find(n=>n.props['data-flowers-observe'])!.props.onClick();assert.equal(observed[1].source,observed[0].source);assert.equal(observed[1].detail,observed[0].detail);
 all.find(n=>n.props['data-flowers-class']===2)!.props.onClick();assert.deepEqual(updates.at(-1),{contrast:'b-a',classId:2,order:'change',scrub:50});
 all.find(n=>n.props['data-flowers-contrast']==='c-d')!.props.onClick();assert.deepEqual(updates.at(-1),{contrast:'c-d',classId:20,order:'change',scrub:50});
 assert.deepEqual(selection,{contrast:'b-a',classId:20,recordId:record.id});
});

test('class keyboard geometry follows the shown sorted matrix without changing source IDs or roving focus',async()=>{
 const m=await dataModule(),v=await viewModule(),ids=m.flowersClasses('b-a').sort((a,b)=>b.delta-a.delta||a.id-b.id).map(r=>r.id);
 assert.equal((v.flowersClassForKey as any)(20,'Home',ids),ids[0]);assert.equal((v.flowersClassForKey as any)(20,'End',ids),ids[101]);
 for(const id of ids)assert.equal((v.flowersClassForKey as any)((v.flowersClassForKey as any)(id,'ArrowDown',ids),'ArrowUp',ids),id);
 const changes:any[]=[],focused:string[]=[],tree=v.FlowersMapBody({selection:{contrast:'b-a',classId:20,order:'change',scrub:50} as any,onChange:next=>changes.push(next),onObserve:()=>{},replay:0,reducedMotion:true});
 const button=nodes(tree).find(n=>n.props['data-flowers-class']===20)!;
 button.props.onKeyDown({key:'ArrowRight',preventDefault(){},stopPropagation(){},currentTarget:{closest(){return {querySelector(selector:string){focused.push(selector);return {focus(options:unknown){assert.deepEqual(options,{preventScroll:false});}};}};}}});
 const next=ids[(ids.indexOf(20)+1)%102];assert.equal(changes[0].classId,next);assert.deepEqual(focused,['[data-flowers-class="'+next+'"]']);
 assert.equal(changes[0].order,'change');assert.equal(changes[0].scrub,50);
});

test('scrubbing interpolates only visual recall meters, never measured endpoints, deltas, seed counts or intervals',async()=>{
 const m=await dataModule(),v=await viewModule();assert.equal(typeof (v as any).flowersRecallEndpoints,'function');assert.equal(typeof (v as any).flowersVisualRecall,'function');
 const summary=m.flowersSummary(envelope),before=JSON.stringify(FIXED_CLASSES);
 for(const contrast of m.FLOWERS_CONTRASTS){
  const row=m.flowersClasses(contrast)[2],endpoints=(v as any).flowersRecallEndpoints(row);
  assert.equal(endpoints.reference,row.seeds.reduce((n,s)=>n+s.referenceRecall,0)/3);assert.equal(endpoints.candidate,row.seeds.reduce((n,s)=>n+s.candidateRecall,0)/3);
  const views=[0,50,100].map(scrub=>html(<v.FlowersMapBody selection={{contrast,classId:2,order:'change',scrub} as any} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true} summary={summary}/>));
  const section=(text:string,pattern:RegExp)=>text.match(pattern)?.[0];
  for(const pattern of [/<section[^>]*data-flowers-hero=[\s\S]*?<\/section>/,/<section class="ltf-recipes"[\s\S]*?<\/section>/,/<div class="ltf-class-result">[\s\S]*?<\/div>/,/<div class="ltf-case-balance">[\s\S]*?<\/div>/,/<div class="ltf-seed-scroll">[\s\S]*?<\/div>/]){
   const fixed=section(views[0],pattern);assert.ok(fixed);assert.equal(section(views[1],pattern),fixed);assert.equal(section(views[2],pattern),fixed);
  }
  const measured=views.map(markup=>[...markup.matchAll(/data-flowers-measured-recall="([^"]+)"/g)].map(match=>Number(match[1])));
  assert.deepEqual(measured,[[endpoints.reference,endpoints.candidate],[endpoints.reference,endpoints.candidate],[endpoints.reference,endpoints.candidate]]);
  for(const [index,scrub] of [0,50,100].entries()){
   const expected=scrub===0?endpoints.reference:scrub===100?endpoints.candidate:endpoints.reference+(endpoints.candidate-endpoints.reference)/2;
   assert.equal((v as any).flowersVisualRecall(row,scrub),expected);
   const width=views[index].match(/data-flowers-visual-meter="selected"[^>]*style="width:([^%]+)%/);assert.ok(width);assert.equal(Number(width[1]),expected);
   assert.equal((views[index].match(/data-flowers-visual-meter=/g)||[]).length,103);
  }
  assert.ok(views[0].includes('Measured baseline endpoint'));assert.ok(views[2].includes('Measured candidate endpoint'));
  assert.ok(views[1].includes('Visual transition—not an intermediate result'));assert.ok(views[1].includes('recall 0–100%'));assert.ok(views[1].includes('not training, inference or a model mixture'));
 }
 assert.equal(JSON.stringify(FIXED_CLASSES),before);
});

test('sorting/scrubbing retain the zero trade, losing class and unresolved C−D alongside all four big recipe means',async()=>{
 const m=await dataModule(),v=await viewModule(),summary=m.flowersSummary(envelope);
 for(const [contrast,classId] of [['b-a',20],['b-a',2],['c-d',20]] as const){
  const markup=html(<v.FlowersMapBody selection={{contrast,classId,order:'change',scrub:50} as any} onChange={()=>{}} onObserve={()=>{}} replay={0} reducedMotion={true} summary={summary}/>),text=markup.replace(/<[^>]*>/g,'');
  assert.ok(markup.includes('data-flowers-scrub='));assert.equal((markup.match(/data-flowers-class=/g)||[]).length,102);assert.equal((markup.match(/data-flowers-seed=/g)||[]).length,3);assert.equal((markup.match(/data-flowers-recipe="/g)||[]).length,4);
  if(contrast==='b-a'){assert.match(text,/86\.82%/);assert.match(text,/91\.21%/);assert.match(text,/1,182 corrections/);assert.match(text,/417 regressions/);}
  if(contrast==='b-a'&&classId===20){assert.match(text,/1 correction/);assert.match(text,/1 regression/);assert.match(text,/No net change/);}
  if(contrast==='b-a'&&classId===2)assert.match(text,/Net loss/);
  if(contrast==='c-d')assert.match(text,/Pairing remains unresolved.*interval crosses zero/i);
 }
});

class ReorderEvents{
 listeners=new Map<string,Set<(event:any)=>void>>();
 addEventListener(type:string,listener:(event:any)=>void){if(!this.listeners.has(type))this.listeners.set(type,new Set());this.listeners.get(type)!.add(listener);}
 removeEventListener(type:string,listener:(event:any)=>void){this.listeners.get(type)?.delete(listener);}
 fire(type:string,event:any={isTrusted:true}){for(const listener of [...this.listeners.get(type)||[]])listener(event);}
 count(){return [...this.listeners.values()].reduce((total,set)=>total+set.size,0);}
}
function reorderScene(){
 const media=Object.assign(new ReorderEvents(),{matches:false}),win=new ReorderEvents() as any,body={},doc=Object.assign(new ReorderEvents(),{defaultView:win,hidden:false,body,activeElement:body as any}),attrs=new Map<string,string>(),plays:any[]=[],focus:any[]=[];
 let observer:(()=>void)|undefined;
 win.matchMedia=()=>media;win.MutationObserver=class{constructor(callback:()=>void){observer=callback;}observe(){}disconnect(){observer=undefined;}};
 const rows=[0,2,20].map((id,index)=>({id,left:index*120,top:10,isConnected:true,style:{transform:'none'},getAttribute(name:string){return name==='data-flowers-class'?String(id):null;},getBoundingClientRect(){return Object.create(Object.defineProperties({}, {left:{get:()=>this.left},top:{get:()=>this.top}}));},focus(options:unknown){focus.push({id,options});doc.activeElement=this;},animate(frames:any,options:any){let finish!:()=>void,reject!:(error:Error)=>void;const finished=new Promise<void>((resolve,no)=>{finish=resolve;reject=no;});const play={id,frames,options,cancelled:false,finish};plays.push(play);return {finished,cancel(){play.cancelled=true;reject(Error('visual cancellation'));}};}}));
 let ordered=[...rows];const root={ownerDocument:doc,getAttribute(name:string){return attrs.get(name)??null;},setAttribute(name:string,value:string){attrs.set(name,value);},querySelectorAll(){return ordered;},querySelector(selector:string){if(selector==='.lt-flowers')return root;const id=selector.match(/data-flowers-class="(\d+)"/);return id?rows.find(row=>row.id===Number(id[1])):null;}};
 return {root:root as unknown as HTMLElement,rows,doc,win,media,plays,attrs,focus,swap(){ordered=[rows[2],rows[0],rows[1]];ordered.forEach((row,index)=>row.left=index*120);},restore(){ordered=[...rows];ordered.forEach((row,index)=>row.left=index*120);},reduce(){attrs.set('data-reduced-motion','true');observer?.();}};
}
const reorderModule=()=>import('../src/light-table/flowers-map-motion');

test('keyed FLIP uses exact class-node First/Last boxes, finite transforms and no numeric/style mutation',async()=>{
 const motion=await reorderModule(),{VisualEffectCoordinator}=await import('../src/result-effects/motion'),scene=reorderScene(),first=motion.measureFlowersMap(scene.root),styles=scene.rows.map(row=>({...row.style}));
 scene.swap();const stop=motion.playFlowersMapReorder(scene.root,first,false,new VisualEffectCoordinator(),'b-a:change');
 assert.equal(scene.plays.length,3);assert.equal(scene.plays.find(play=>play.id===20).frames[0].transform,'translate(240px, 0px)');assert.equal(scene.plays.find(play=>play.id===0).frames[0].transform,'translate(-120px, 0px)');
 for(const play of scene.plays){assert.ok(play.options.duration>=400&&play.options.duration<=580);assert.equal(play.options.iterations,undefined);assert.equal(play.options.fill,'none');assert.deepEqual(Object.keys(play.frames[0]),['transform']);assert.equal(play.frames.at(-1).transform,'translate(0, 0)');play.finish();}
 await new Promise(resolve=>setImmediate(resolve));assert.equal(scene.attrs.get('data-flowers-reorder-phase'),'settled');assert.equal(scene.doc.count()+scene.win.count()+scene.media.count(),0);assert.deepEqual(scene.rows.map(row=>row.style),styles);stop();
});

test('reduced motion skips FLIP travel and keyed focus restoration cannot steal another control’s focus',async()=>{
 const motion=await reorderModule(),{VisualEffectCoordinator}=await import('../src/result-effects/motion');
 for(const mode of ['manual','system','attribute']){
  const scene=reorderScene();scene.doc.activeElement=scene.rows[1];const first=motion.measureFlowersMap(scene.root);scene.swap();scene.doc.activeElement=scene.doc.body;
  if(mode==='system')scene.media.matches=true;if(mode==='attribute')scene.attrs.set('data-reduced-motion','true');
  motion.playFlowersMapReorder(scene.root,first,mode==='manual',new VisualEffectCoordinator(),'b-a:change')();
  assert.equal(scene.plays.length,0);assert.deepEqual(scene.focus,[{id:2,options:{preventScroll:true}}]);assert.equal(scene.doc.activeElement,scene.rows[1]);
 }
 const scene=reorderScene();scene.doc.activeElement=scene.rows[1];const first=motion.measureFlowersMap(scene.root);scene.swap();const other={id:'sort-control'};scene.doc.activeElement=other;
 motion.playFlowersMapReorder(scene.root,first,true,new VisualEffectCoordinator(),'b-a:change')();assert.equal(scene.focus.length,0);assert.equal(scene.doc.activeElement,other);
});

test('class reorder cancels on the next action, visibility/size change or either reduced-motion preference',async()=>{
 const motion=await reorderModule(),{VisualEffectCoordinator}=await import('../src/result-effects/motion');
 for(const reason of ['pointerdown','click','keydown','wheel','touchmove','hidden','resize','system','manual']){
  const scene=reorderScene(),first=motion.measureFlowersMap(scene.root);scene.swap();const stop=motion.playFlowersMapReorder(scene.root,first,false,new VisualEffectCoordinator(),'b-a:change');assert.equal(scene.plays.length,3);
  if(reason==='hidden'){scene.doc.hidden=true;scene.doc.fire('visibilitychange');}else if(reason==='resize')scene.win.fire('resize');else if(reason==='system'){scene.media.matches=true;scene.media.fire('change');}else if(reason==='manual')scene.reduce();else scene.doc.fire(reason);
  assert.ok(scene.plays.every(play=>play.cancelled));assert.equal(scene.doc.count()+scene.win.count()+scene.media.count(),0);assert.equal(scene.attrs.get('data-flowers-reorder-phase'),'settled');stop();
 }
});

test('replacement/unmount stops the old FLIP and stale completion cannot erase the latest keyed movement',async()=>{
 const motion=await reorderModule(),{VisualEffectCoordinator}=await import('../src/result-effects/motion'),scene=reorderScene(),engine=new VisualEffectCoordinator(),first=motion.measureFlowersMap(scene.root);
 scene.swap();const old=motion.playFlowersMapReorder(scene.root,first,false,engine,'b-a:change'),second=motion.measureFlowersMap(scene.root);scene.restore();const latest=motion.playFlowersMapReorder(scene.root,second,false,engine,'b-a:id');
 assert.ok(scene.plays.slice(0,3).every(play=>play.cancelled));old();for(const play of scene.plays.slice(0,3))play.finish();await new Promise(resolve=>setImmediate(resolve));
 assert.equal(scene.attrs.get('data-flowers-reorder-phase'),'moving');assert.ok(scene.plays.slice(3).every(play=>!play.cancelled));latest();assert.ok(scene.plays.every(play=>play.cancelled));assert.equal(scene.doc.count()+scene.win.count()+scene.media.count(),0);
});

test('the controlled wrapper consumes only prepared reorder snapshots and never queues a delayed meter/model replay',async()=>{
 const code=readFileSync(new URL('../src/light-table/FlowersMap.tsx',import.meta.url),'utf8');
 assert.match(code,/onPrepareReorder=\{prepareReorder\}/);assert.match(code,/measureFlowersMap\(root\.current\)/);assert.match(code,/playFlowersMapReorder\(/);assert.match(code,/useLayoutEffect\(/);
 assert.doesNotMatch(code,/setTimeout|requestAnimationFrame|\.run\(|method:\s*['"]POST/);
 const css=readFileSync(new URL('../src/light-table/flowers-map.css',import.meta.url),'utf8');
 assert.doesNotMatch(css,/transition:[^;}]*\b(?:width|left|transform|all)\b/,'Only the explicit FLIP may move a class; recall meters follow the selected scrub position directly');
});

test('reselecting the current contrast cannot leave a queued reorder intent',async()=>{
 const v=await viewModule(),calls:string[]=[],tree=v.FlowersMapBody({selection:{contrast:'b-a',classId:20,order:'change',scrub:50},onChange:()=>calls.push('change'),onObserve:()=>{},replay:0,reducedMotion:true,onPrepareReorder:()=>calls.push('prepare')});
 nodes(tree).find(n=>n.props['data-flowers-contrast']==='b-a')!.props.onClick();assert.deepEqual(calls,['change']);
});

test('the full nine-row class field has space for both visual recall and signed-delta rails without cropping the last row',()=>{
 const css=readFileSync(new URL('../src/light-table/flowers-map.css',import.meta.url),'utf8'),grid=css.match(/\.ltf-class-map\{([^}]*)\}/)![1],tile=css.match(/\.ltf-class-map>button\{([^}]*)\}/)![1];
 const height=Number(tile.match(/(?:^|;)height:(\d+)px/)![1]),gap=Number(grid.match(/gap:(\d+)px/)![1]),padding=Number(grid.match(/padding:(\d+)px/)![1]),maximum=Number(grid.match(/max-height:(\d+)px/)![1]);
 assert.ok(maximum>=Math.ceil(102/12)*height+8*gap+padding*2+2,'All 102 class tiles and their endpoint meters should fit the default map viewport');
});
