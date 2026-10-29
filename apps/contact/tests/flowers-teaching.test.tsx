import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import React,{Children,isValidElement,type ReactElement,type ReactNode} from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {LiveSession} from '../src/live';
import pins from '../src/walk/data/pins.json';

const payload=()=>new Uint8Array(readFileSync(new URL('../src/walk/data/retained-flowers.txt',import.meta.url)));
const response=(bytes:Uint8Array)=>new Response(new Uint8Array(bytes));
async function model(){assert.ok(existsSync(new URL('../src/light-table/teaching-data.ts',import.meta.url)),'private pinned teaching reader missing');return import('../src/light-table/teaching-data');}
async function view(){assert.ok(existsSync(new URL('../src/light-table/FlowersTeaching.tsx',import.meta.url)),'controlled teaching instrument missing');return import('../src/light-table/FlowersTeaching');}
async function example(){return (await model()).loadTeachingExample({fetcher:async()=>response(payload())});}
function nodes(tree:ReactNode):ReactElement<any>[] {return Children.toArray(tree).flatMap(child=>isValidElement(child)?[child as ReactElement<any>,...nodes((child as ReactElement<any>).props.children)]:[]);}
const props=(recipe:'A'|'B'='A')=>({selection:{recipe,viewIndex:5},onChange:(_next:unknown)=>{},onObserve:(_next:unknown)=>{},replay:0,reducedMotion:true});

test('the opening inspector gives the ten retained captures a visible local consequence without scrolling away from their preview',async()=>{
 const v=await view(),data=await example(),before=JSON.stringify(data);let opened=0;
 const all=nodes(v.FlowersTeachingBody({...props('B'),example:data,onInspect:()=>opened++}));
 const opener=all.find(n=>n.props['data-teaching-open-inspector']!==undefined);assert.ok(opener);
 opener.props.onClick({currentTarget:{}});assert.equal(opened,1);
 const dialog=all.find(n=>n.type==='dialog');assert.ok(dialog);
 const choices=nodes(dialog).filter(n=>n.props['data-teaching-view']!==undefined);assert.deepEqual(choices.map(n=>n.props['data-teaching-view']),Array.from({length:10},(_,i)=>i));
 assert.equal(JSON.stringify(data),before);
 const markup=html(v.FlowersTeachingBody({...props('B'),example:data}));
 assert.ok(markup.indexOf('data-teaching-open-inspector')<markup.indexOf('class="ltt-workspace"'));
 assert.ok(nodes(dialog).some(n=>n.props['data-teaching-photo']==='inspector'),'the enlarged picture shares the same focused viewer as its options');
 assert.ok(markup.indexOf('class="ltt-view-guidance"')<markup.indexOf('<dialog'),'the input viewer is secondary to the A/B guidance diagram');
 const details=markup.match(/<details class="ltt-source">[\s\S]*?<\/details>/)![0];
 assert.match(details,/0\.75 H \+ 0\.25 K\(global → fused\)/,'exact notation remains in method/source details');
});

test('healthy recovery stays in source details and the single selected image preserves complete square capture pixels',async()=>{
 const v=await view(),data=await example(),markup=html(v.FlowersTeachingBody({...props(),example:data,onRetry(){}}));
 const source=markup.match(/<details class="ltt-source">[\s\S]*?<\/details>/)![0];
 assert.ok(source.includes('data-teaching-retry'),'the healthy re-read action is secondary evidence, not a primary full-width row');
 const css=readFileSync(new URL('../src/light-table/teaching.css',import.meta.url),'utf8');
 assert.equal((markup.match(/data-teaching-photo="student"/g)||[]).length,1);
 assert.equal(markup.includes('data-teaching-photo="teacher-illustration"')||markup.includes('ltt-teacher'),false);
 assert.match(css,/\.ltt-photo-plane\{[^}]*height:156px/);
 assert.match(css,/\.ltt-photo-plane>img\{[^}]*object-fit:contain/);
 const plane=css.match(/\.ltt-photo-plane\{([^}]*)\}/)![1],image=css.match(/\.ltt-photo-plane>img\{([^}]*)\}/)![1];
 assert.ok(/grid-template-rows:minmax\(0,1fr\)/.test(plane),'the selected photo track must use the actual inner-plane height, not an intrinsic auto minimum');
 assert.ok(/min-height:0/.test(image)&&/max-height:100%/.test(image),'the selected image must fit its inner track without the old 244px overflow allowance');
 assert.ok(/\.ltt-global-arrow\{[^}]*display:flex/.test(css),'K and its arrow share one compact row instead of adding a second inherited line box');
 assert.doesNotMatch(css,/\.ltt-pair|\.ltt-teacher|\.ltt-matching/,'obsolete duplicate-photo layout must be removed, not overridden');
});

test('both recipes keep global supervision at the final fused answer; only B adds matched targets for all ten views',async()=>{
 const v=await view(),data=await example();
 assert.deepEqual(v.DEFAULT_TEACHING,{recipe:'A',viewIndex:5});
 for(const recipe of ['A','B'] as const){
  const tree=v.FlowersTeachingBody({...props(recipe),example:data}),all=nodes(tree),markup=html(tree);
  assert.match(markup,/Global teacher target/);assert.match(markup,/Final fused student answer/);
  assert.match(markup,/data-teaching-global="fused"/);assert.match(markup,/0\.75 H \+ 0\.25 K\(global → fused\)/);
  assert.equal(all.find(n=>n.props.className==='ltt-shared-note')!.props.children,'Both retain supervised learning H. Global K supervises the fused answer.');
  assert.match(markup.match(/<figcaption>[\s\S]*?<\/figcaption>/)![0],/Historical B\/17 student input/,'the visible input caption must identify its historical source, not imply paired A/B evidence');
  const global=all.find(n=>n.props['data-teaching-global']==='fused')!;
  assert.equal(nodes(global).filter(n=>n.props['data-teaching-target-view']!==undefined).length,0,'global guidance is not a bus to individual views');
  const targetIndices=all.filter(n=>n.props['data-teaching-target-view']!==undefined).map(n=>n.props['data-teaching-target-view']);
  const edgeIndices=all.filter(n=>n.props['data-teaching-edge-view']!==undefined).map(n=>n.props['data-teaching-edge-view']);
  assert.deepEqual(targetIndices,recipe==='B'?Array.from({length:10},(_,i)=>i):[]);
  assert.deepEqual(edgeIndices,targetIndices);
  assert.equal(all.filter(n=>n.props['data-teaching-photo']==='teacher-illustration').length,0);
  assert.match(markup,/symbolic/i);assert.match(markup,/not.*teacher.*scores|teacher.*scores.*not/i);
  assert.match(markup,/not.*checkpoint|checkpoint.*not/i);assert.match(markup,/not.*paired A\/B|paired A\/B.*not/i);
  if(recipe==='B')assert.match(markup,/0\.25 V.*all ten views/);
  else assert.match(markup,/no individual-view teacher targets/i);
 }
 const shared=await import('../src/light-table/flowers-data');
 assert.match(shared.FLOWERS_RECIPES.A.teaching,/final fused student answer/i);
});

test('ten real captures link one authentic input to its diagram index and coordinates, without a teacher-photo duplicate',async()=>{
 const v=await view(),data=await example(),updates:any[]=[],before=JSON.stringify(data);
 const tree=v.FlowersTeachingBody({...props('B'),example:data,onChange:next=>updates.push(next)}),all=nodes(tree),markup=html(tree);
 const controls=all.filter(n=>n.props['data-teaching-view']!==undefined);
 assert.equal(controls.length,10);assert.deepEqual(controls.map(n=>n.props['data-teaching-view']),Array.from({length:10},(_,i)=>i));
 const selected=data.result.views[5],expected='data:'+selected.mime+';base64,'+selected.data_base64;
 assert.equal(all.filter(n=>n.props['data-teaching-photo']==='student').length,1);
 assert.equal(all.find(n=>n.props['data-teaching-photo']==='student')!.props.src,expected);
 assert.equal(all.filter(n=>n.props['data-teaching-photo']==='teacher-illustration').length,0);
 const diagram=all.filter(n=>n.props['data-teaching-student-view']!==undefined);
 assert.deepEqual(diagram.map(n=>n.props['data-teaching-student-view']),Array.from({length:10},(_,i)=>i));
 assert.equal(diagram.find(n=>n.props['data-teaching-student-view']===5)!.props['aria-pressed'],true);
 assert.match(markup,/166, 125, 501, 375/);assert.match(markup,/667 × 500/);assert.match(markup,/224 × 224/);
 assert.match(markup,/not.*per-view prediction|per-view prediction.*not/i);
 controls[9].props.onClick();assert.deepEqual(updates.pop(),{recipe:'B',viewIndex:9});
 diagram[0].props.onClick();assert.deepEqual(updates.pop(),{recipe:'B',viewIndex:0});
 all.find(n=>n.props['data-teaching-recipe']==='A')!.props.onClick();assert.deepEqual(updates.pop(),{recipe:'A',viewIndex:5});
 assert.equal(JSON.stringify(data),before);
});

test('private admission reads only the pinned bundle and never uses or alters a user LiveSession',async()=>{
 const m=await model();let liveCalls=0,reads=0;
 const user=new LiveSession(async()=>{liveCalls++;return {};});
 user.selectPrepared({name:'held.png',mime:'image/png',encoded:'AQ==',preview:'data:image/png;base64,AQ==',sha256:'a'.repeat(64),bytes:1});
 const held=user.snapshot;
 const data=await m.loadTeachingExample({fetcher:async(input,init)=>{
  reads++;assert.match(String(input),/retained-flowers/);assert.equal(init?.method,'GET');assert.equal(init?.credentials,'same-origin');assert.ok(init?.signal);return response(payload());
 }});
 assert.equal(reads,1);assert.equal(liveCalls,0);assert.equal(user.snapshot,held);
 assert.equal(data.source.sha256,pins.examples.flowers.sha256);assert.equal(data.result.request_id,pins.examples.flowers.requestId);
 assert.equal(data.result.origin,'live_inference','raw historical origin is not rewritten');
 const changed=payload();changed[50]^=1;await assert.rejects(m.loadTeachingExample({fetcher:async()=>response(changed)}),/pin|identity|changed/i);
});

test('bounded cancellation settles even with ignored abort and failed re-read retains last authenticated data',async()=>{
 const m=await model(),data=await example();
 const last={example:data,loading:false},loading=m.teachingReadState(last,{kind:'loading'});
 assert.equal(loading.example,data);assert.equal(loading.loading,true);
 const failed=m.teachingReadState(loading,{kind:'failure',message:'same source failed'});
 assert.equal(failed.example,data);assert.equal(failed.loading,false);assert.match(failed.error!,/same source/);
 const controller=new AbortController();controller.abort();let reads=0;
 await assert.rejects(m.loadTeachingExample({signal:controller.signal,fetcher:async()=>{reads++;throw Error('must not fetch');}}),/abort/i);assert.equal(reads,0);
 const pending:typeof fetch=async()=>new Promise(()=>{});
 const settled=await Promise.race([m.loadTeachingExample({fetcher:pending,timeoutMs:5}).then(()=>'',e=>String(e)),new Promise<string>(resolve=>setTimeout(()=>resolve('never settled'),70))]);
 assert.match(settled,/timed out/i);
 const active=new AbortController(),reading=m.loadTeachingExample({fetcher:pending,signal:active.signal});active.abort();await assert.rejects(reading,/abort/i);
});

test('keyboard selections and Continue are controlled presentation callbacks; observations bind the source',async()=>{
 const v=await view(),data=await example(),updates:any[]=[],notes:any[]=[];let continued=0,prevented=0;
 assert.equal(v.teachingViewForKey(9,'ArrowRight'),0);assert.equal(v.teachingViewForKey(0,'ArrowLeft'),9);
 assert.equal(v.teachingViewForKey(5,'Home'),0);assert.equal(v.teachingViewForKey(5,'End'),9);
 const tree=v.FlowersTeachingBody({...props(),example:data,onChange:next=>updates.push(next),onObserve:note=>notes.push(note),onContinue:()=>{continued++;}}),all=nodes(tree);
 all.find(n=>n.props['data-teaching-view']===5)!.props.onKeyDown({key:'ArrowRight',preventDefault(){prevented++;},currentTarget:{parentElement:null}});
 assert.equal(prevented,1);assert.deepEqual(updates.pop(),{recipe:'A',viewIndex:6});
 let focused='';
 all.find(n=>n.props['data-teaching-student-view']===5)!.props.onKeyDown({key:'ArrowDown',preventDefault(){prevented++;},currentTarget:{closest(){return {querySelector(selector:string){focused=selector;return {focus(){}};}};}}});
 assert.equal(prevented,2);assert.deepEqual(updates.pop(),{recipe:'A',viewIndex:6});assert.equal(focused,'[data-teaching-student-view="6"]');
 all.find(n=>n.props['data-teaching-continue'])!.props.onClick();assert.equal(continued,1);
 all.find(n=>n.props['data-teaching-observe'])!.props.onClick();
 assert.ok(notes[0].source.includes(pins.examples.flowers.sha256));assert.ok(notes[0].source.includes(pins.examples.flowers.requestId));
 assert.match(notes[0].detail,/166, 125, 501, 375/);assert.match(notes[0].detail,/illustration/i);
 assert.match(notes[0].detail,/schematic|guidance/i);assert.doesNotMatch(notes[0].detail,/teacher picture uses student/);
 assert.equal(v.teachingViewForKey(5,'ArrowDown'),6);assert.equal(v.teachingViewForKey(5,'ArrowUp'),4);
});

test('last-valid failure remains inspectable; invalid held selection never borrows a different view',async()=>{
 const v=await view(),data=await example();let retried=0;
 const tree=v.FlowersTeachingBody({...props(),example:data,error:'same source failed',onRetry:()=>{retried++;}}),markup=html(tree),all=nodes(tree);
 assert.match(markup,/last authenticated/i);assert.match(markup,/data-teaching-photo="student"/);
 assert.ok(markup.indexOf('data-teaching-retry')<markup.indexOf('class="ltt-workspace"'),'recovery must be available before the input/diagram workspace');
 all.find(n=>n.props['data-teaching-retry'])!.props.onClick({currentTarget:{ownerDocument:{activeElement:null}}});assert.equal(retried,1);
 const missing=nodes(v.FlowersTeachingBody({...props('B'),example:data,failedCaptures:[data.result.views[5].id],onRetry(){}}));
 assert.equal(missing.filter(n=>n.props['data-teaching-photo']==='student').length,0,'a failed selected image is never replaced by another capture');
 assert.equal(missing.filter(n=>n.props['data-teaching-photo']==='thumbnail').length,9);
 assert.ok(missing.find(n=>n.props['data-teaching-retry']));
 for(const selection of [{recipe:'C',viewIndex:5},{recipe:'A',viewIndex:10},{recipe:'B',viewIndex:1.5}]){
  const bad=html(v.FlowersTeachingBody({...props(),selection:selection as any,example:data}));
  assert.match(bad,/Exact teaching selection unavailable/);assert.doesNotMatch(bad,/data-teaching-photo=/);
 }
});

test('A/B changes only symbolic guidance: global route and actual selected pixels remain invariant at every index',async()=>{
 const v=await view(),data=await example(),before=JSON.stringify(data);
 for(let viewIndex=0;viewIndex<10;viewIndex++){
  const a=nodes(v.FlowersTeachingBody({...props('A'),selection:{recipe:'A',viewIndex},example:data}));
  const b=nodes(v.FlowersTeachingBody({...props('B'),selection:{recipe:'B',viewIndex},example:data}));
  assert.equal(html(a.find(n=>n.props['data-teaching-global']==='fused')!),html(b.find(n=>n.props['data-teaching-global']==='fused')!));
  assert.equal(a.find(n=>n.props['data-teaching-photo']==='student')!.props.src,b.find(n=>n.props['data-teaching-photo']==='student')!.props.src);
  const edges=b.filter(n=>n.props['data-teaching-edge-view']!==undefined);
  assert.equal(edges.length,10,'B must draw ten actual corresponding guidance edges, including view zero');
  for(const edge of edges){
   assert.equal(edge.props['data-teaching-edge-from'],edge.props['data-teaching-edge-view']);
   assert.equal(edge.props['data-teaching-edge-to'],edge.props['data-teaching-edge-view']);
  }
 }
 assert.equal(JSON.stringify(data),before);
});

test('correspondence emphasis is finite/cancellable and bypassed for reduced motion; presentation CSS stays scoped',async()=>{
 const v=await view();let starts=0,cancels=0,queries=0;
 const root={querySelectorAll(selector:string){queries++;assert.ok(selector.includes('[data-teaching-edge-view]'));assert.ok(!selector.includes('[data-teaching-global]'),'the invariant global lesson is not animated as an added B connection');return Array.from({length:3},()=>({animate(_frames:unknown,options:any){starts++;assert.equal(options.duration,440);assert.notEqual(options.iterations,Infinity);return {cancel(){cancels++;}};}}));}};
 const stop=v.emphasizeTeaching(root as any,false);assert.equal(starts,3);stop();assert.equal(cancels,3);
 v.emphasizeTeaching(root as any,true)();assert.equal(queries,1);
 const css=readFileSync(new URL('../src/light-table/teaching.css',import.meta.url),'utf8');
 assert.match(css,/prefers-reduced-motion/);assert.match(css,/focus-visible/);assert.doesNotMatch(css,/infinite/);
 const source=readFileSync(new URL('../src/light-table/FlowersTeaching.tsx',import.meta.url),'utf8');
 assert.doesNotMatch(source,/setInterval|method:\s*['"]POST|\.run\(|import\s+['"][^'"]+\.css/);
});

test('an interaction without ready data is settled, never replayed later by an asynchronous source arrival',async()=>{
 const v=await view(),initial={recipe:'A' as const,viewIndex:5,replay:0},changed={...initial,recipe:'B' as const,replay:1};
 assert.equal(v.teachingEmphasisRequested(undefined,initial,false),false);
 assert.equal(v.teachingEmphasisRequested(initial,changed,false),false);
 assert.equal(v.teachingEmphasisRequested(changed,changed,true),false,'source arrival is not a queued action');
 assert.equal(v.teachingEmphasisRequested(changed,{...changed,viewIndex:6},true),true);
 assert.equal(v.teachingEmphasisRequested(changed,{...changed,replay:2},true),true);
});
