import test from 'node:test';
import assert from 'node:assert/strict';
import React,{Children,isValidElement,type ReactElement} from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {existsSync,readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {requireContextTrial} from '../src/context-trial';

const root=fileURLToPath(new URL('../../../',import.meta.url));
let admitted:any;
function fixture(){
 if(!admitted){
  const result=spawnSync(process.env.LEAF_PYTHON||'python3',['-B','-c','import json; from pathlib import Path; from leaflab.app.context_demo import ContextTrialService; print(json.dumps(ContextTrialService(Path.cwd()).read()))'],{cwd:root,encoding:'utf8',env:{...process.env,PYTHONDONTWRITEBYTECODE:'1',PYTHONPATH:root+'/src'}});
  assert.equal(result.status,0,result.stderr);admitted=JSON.parse(result.stdout);
 }
 return structuredClone(admitted);
}
async function helpers(){
 assert.ok(existsSync(new URL('../src/light-table/surroundings-data.ts',import.meta.url)),'Missing bounded surroundings selection/evidence/motion helpers');
 return import('../src/light-table/surroundings-data');
}
async function instrument(){
 assert.ok(existsSync(new URL('../src/light-table/Surroundings.tsx',import.meta.url)),'Missing botanical light-table Surroundings instrument');
 return import('../src/light-table/Surroundings');
}
function elements(tree:React.ReactNode):ReactElement<any>[] {
 return Children.toArray(tree).flatMap(child=>isValidElement(child)?[child as ReactElement<any>,...elements((child.props as any).children)]:[]);
}
const selection=(variant:'original'|'light'|'dark'='dark')=>({caseId:'05',variant,outlineVisible:true});
const props=(variant:'original'|'light'|'dark'='dark')=>({selection:selection(variant),onChange(){},onObserve(){},replay:0,reducedMotion:false});

test('the source projection admits exact optional ROI geometry without breaking older Context Trial consumers',()=>{
 const raw=fixture(),before=JSON.stringify(raw),value=requireContextTrial(raw);
 assert.equal((value.cases[4] as any).preserved_region.polygon.length,33);assert.equal(JSON.stringify(raw),before);
 for(const item of raw.cases)delete item.preserved_region;
 assert.equal(requireContextTrial(raw).cases.length,12,'the additive field must preserve existing context consumers');
});
for(const [name,mutate] of [
 ['coordinate outside original',(r:any)=>{r.polygon[0][0]=256;}],
 ['fractional coordinate',(r:any)=>{r.polygon[0][1]=1.5;}],
 ['nonfinite coordinate',(r:any)=>{r.polygon[0][1]=NaN;}],
 ['boolean coordinate',(r:any)=>{r.polygon[0][0]=true;}],
 ['unreviewed ROI',(r:any)=>{r.reviewed=false;}],
 ['missing approximate qualification',(r:any)=>{r.approximate=false;}],
 ['invalid original hash',(r:any)=>{r.original_sha256='wrong';}],
 ['mismatched coordinate plane',(r:any)=>{r.width=512;}],
 ['degenerate polygon',(r:any)=>{r.polygon=[[0,0],[1,1],[2,2]];}],
] as const)test('outline admission refuses '+name,()=>{
 const raw=fixture();mutate(raw.cases[4].preserved_region);
 assert.throws(()=>requireContextTrial(raw),/unavailable/);
});
test('controlled selection defaults to first source-order specimen01 Dark and preserves older restored choices',async()=>{
 const h=await helpers();assert.deepEqual(h.DEFAULT_SURROUNDINGS,{caseId:'01',variant:'dark',outlineVisible:true});
 const raw=selection(),before=JSON.stringify(raw);assert.deepEqual(h.requireSurroundingsSelection(raw),raw);assert.equal(JSON.stringify(raw),before);
 const older=selection('original');assert.equal(h.requireSurroundingsSelection(older),older);assert.equal(older.caseId,'05');
 for(const bad of [{...raw,caseId:'case05'},{...raw,caseId:'13'},{...raw,variant:'purple'},{...raw,outlineVisible:'yes'},null])assert.throws(()=>h.requireSurroundingsSelection(bad),/unavailable/);
});
test('the light table requires all twelve exact outlines, never guesses a missing shape',async()=>{
 const h=await helpers(),raw=fixture();assert.equal(h.requireSurroundingsData(raw).cases.length,12);
 delete raw.cases[4].preserved_region;assert.throws(()=>h.requireSurroundingsData(raw),/unavailable/);
});
test('all36 saved readings preserve raw three-class vectors and the original winning-score reference',async()=>{
 const h=await helpers(),value=h.requireSurroundingsData(fixture()),before=JSON.stringify(value);
 for(const item of value.cases)for(const variant of ['original','light','dark'] as const){
  const result=h.surroundingsReading(value,{caseId:item.id,variant,outlineVisible:true});
  assert.equal(result.item.id,item.id);assert.equal(result.input,item.conditions[variant]);
  assert.deepEqual(result.rows.map(r=>r.value),item.conditions[variant].probabilities);
  assert.deepEqual(result.rows.map(r=>r.original),item.conditions.original.probabilities);
  const i=value.classes.findIndex(c=>c.id===item.conditions.original.predicted_label);
  assert.equal(result.originalScore,item.conditions.original.probabilities[i]);assert.equal(result.sameLabel,true);
 }
 assert.equal(JSON.stringify(value),before);
});
test('case05 discovery exposes an actual17.48458pp shift without inventing a label flip or calibrated confidence',async()=>{
 const h=await helpers(),r=h.surroundingsReading(h.requireSurroundingsData(fixture()),selection());
 assert.equal(r.predictedLabel,'Late blight');assert.equal(r.sameLabel,true);
 assert.equal(r.originalScore,0.9999783039093018);assert.equal(r.currentScore,0.8251324892044067);
 assert.ok(Math.abs(r.deltaPP-(-17.484581470489502))<1e-10);
});
test('specimen keyboard movement reaches every exact case and leaves non-navigation keys alone',async()=>{
 const h=await helpers();assert.equal(h.surroundingsNeighbour('01','ArrowLeft'),'12');assert.equal(h.surroundingsNeighbour('12','ArrowRight'),'01');
 assert.equal(h.surroundingsNeighbour('05','Home'),'01');assert.equal(h.surroundingsNeighbour('05','End'),'12');assert.equal(h.surroundingsNeighbour('05','Enter'),undefined);
});
test('saved-source loading is GET-only, bounded, abortable and has no alternate/model endpoint',async()=>{
 const h=await helpers(),calls:any[]=[],controller=new AbortController();
 const fetcher=(async(url:any,init:any)=>{calls.push({url,init});return {ok:true,text:async()=>JSON.stringify(fixture())} as Response;}) as typeof fetch;
 assert.equal((await h.loadSurroundings(fetcher,controller.signal)).cases.length,12);assert.equal(calls.length,1);
 assert.equal(calls[0].url,'/api/context-trial');assert.equal(calls[0].init.method,'GET');assert.equal(calls[0].init.credentials,'same-origin');assert.equal(calls[0].init.body,undefined);
 let signal:AbortSignal|undefined;
 await assert.rejects(h.loadSurroundings(((_url:any,init:any)=>{signal=init.signal;return new Promise(()=>{});}) as typeof fetch,undefined,5),/unavailable/);
 assert.equal(signal?.aborted,true);
 const stopped=new AbortController();stopped.abort();let started=0;
 await assert.rejects(h.loadSurroundings((async()=>{started++;throw Error();}) as typeof fetch,stopped.signal),/unavailable/);assert.equal(started,0);
});
test('source admission failure never supplies a replacement photograph, score vector or inferred outline',async()=>{
 const h=await helpers();for(const payload of [{}, {...fixture(),origin:'live'}, {...fixture(),cases:[]}])await assert.rejects(h.loadSurroundings((async()=>({ok:true,text:async()=>JSON.stringify(payload)} as Response)) as typeof fetch),/unavailable/);
 const {SurroundingsUnavailable}=await instrument(),page=html(<SurroundingsUnavailable retry={()=>{}}/>);
 assert.ok(page.includes('Retry saved source'));assert.ok(!/<img|data-sur-score|<svg/.test(page));
});
test('the instrument export and initial loading render do not run a model or fetch during SSR',async()=>{
 const m=await instrument();assert.deepEqual(m.DEFAULT_SURROUNDINGS,{caseId:'01',variant:'dark',outlineVisible:true});assert.equal(typeof m.Surroundings,'function');
 const page=html(<m.Surroundings {...props('original')}/>);assert.ok(page.includes('Checking saved surroundings'));assert.ok(!/<img|data-sur-score/.test(page));
});
test('the dominant saved image binds all twelve cases and three conditions without changing data',async()=>{
 const m=await instrument(),value=fixture(),before=JSON.stringify(value);
 for(const item of value.cases)for(const variant of ['original','light','dark'] as const){
  const page=html(<m.SurroundingsView {...props(variant)} selection={{caseId:item.id,variant,outlineVisible:true}} value={value}/>);
  assert.ok(page.includes('data-selected-sha256="'+item.conditions[variant].input_sha256+'"'));
  assert.ok(page.includes('src="/api/context-trial/images/'+item.id+'/'+variant+'.png"'));
  assert.equal((page.match(/data-sur-case=/g)||[]).length,12);assert.equal((page.match(/data-sur-score=/g)||[]).length,3);
  assert.ok(!/data:image|data_base64|Run model|Submit|Qwen prediction/.test(page));
 }
 assert.equal(JSON.stringify(value),before);
});
test('the preserved-region outline remains in the same source coordinate plane across the three saved images',async()=>{
 const m=await instrument(),value=fixture(),region=value.cases[4].preserved_region,points=region.polygon.map((p:number[])=>p.join(',')).join(' ');
 for(const variant of ['original','light','dark'] as const){
  const page=html(<m.SurroundingsView {...props(variant)} value={value}/>);
  assert.ok(page.includes('viewBox="0 0 256 256"'));assert.ok(page.includes('points="'+points+'"'));
  assert.ok(page.includes('data-outline-original-sha256="'+region.original_sha256+'"'));assert.ok(page.includes('Approximate preserved region'));
 }
 const hidden=html(<m.SurroundingsView {...props()} selection={{...selection(),outlineVisible:false}} value={value}/>);
 assert.ok(!hidden.includes('data-sur-preserved-outline='));assert.ok(hidden.includes('not a lesion mask'));
});
test('all three current values and pinned original score change immediately rather than counting up',async()=>{
 const m=await instrument(),value=fixture(),input=value.cases[4].conditions.dark;
 const page=html(<m.SurroundingsView {...props()} value={value}/>);
 assert.ok(page.includes('data-pinned-original-score="0.9999783039093018"'));assert.ok(page.includes('Label stays the same'));
 for(const p of input.probabilities)assert.ok(page.includes('data-raw-score="'+p+'"'));
 for(const text of ['82.5132%','99.9978%','-17.4846 pp','uncalibrated','not independent','12 exposed'])assert.ok(page.includes(text),text);
});
test('native condition/outline controls only report the next controlled selection',async()=>{
 const m=await instrument(),held=selection('original'),before=JSON.stringify(held),changes:any[]=[];
 const tree=m.SurroundingsControls({selection:held,onChange:next=>changes.push(next),radioName:'sur-test'});
 const controls=elements(tree),radios=controls.filter(c=>c.type==='input'&&c.props.type==='radio');assert.equal(radios.length,3);
 radios.find(c=>c.props.value==='dark')!.props.onChange();assert.deepEqual(changes.pop(),{...held,variant:'dark'});
 controls.find(c=>c.type==='input'&&c.props.type==='checkbox')!.props.onChange({currentTarget:{checked:false}});assert.deepEqual(changes.pop(),{...held,outlineVisible:false});
 assert.equal(JSON.stringify(held),before);
});
test('observation actions retain short, exact saved identities and never image bytes',async()=>{
 const h=await helpers(),m=await instrument(),value=h.requireSurroundingsData(fixture()),observations:any[]=[];
 const record=h.surroundingsObservation(value,selection());
 assert.ok(record.source.includes('05/dark'));assert.ok(record.source.includes(value.cases[4].conditions.dark.input_sha256));
 assert.ok(record.source.includes(value.source.scores_sha256));assert.ok(record.source.includes(value.source.outlines_sha256));assert.ok(record.source.length<500);
 assert.ok(!/data_base64|data:image|hypothetical|live result/i.test(JSON.stringify(record)));
 const tree=m.SurroundingsReadout({value,selection:selection(),onObserve:entry=>observations.push(entry)});
 elements(tree).find(c=>c.type==='button'&&c.props['data-keep-surroundings']!==undefined)!.props.onClick();assert.deepEqual(observations,[record]);
});
test('exact-image failure has an explicit same-image retry and never replaces selected evidence',async()=>{
 const {SurroundingsImageFailure}=await instrument();let retries=0;
 const tree=SurroundingsImageFailure({condition:'Dark',retry:()=>retries++}),page=html(tree);
 assert.ok(page.includes('Dark input unavailable'));assert.ok(page.includes('Retry exact image'));assert.ok(page.includes('No substitute'));
 assert.ok(!/<img|<svg/.test(page));elements(tree).find(c=>c.type==='button')!.props.onClick({currentTarget:{ownerDocument:{activeElement:null}}});assert.equal(retries,1);
});
test('wipe is finite520ms, cancels on replacement, and never animates scientific values or the outline',async()=>{
 const h=await helpers(),animations:any[]=[],events:string[]=[];
 const image={animate(frames:any,options:any){const listeners=new Map(),animation={cancel(){events.push('cancel');},addEventListener(name:string,fn:()=>void){listeners.set(name,fn);},finish(){listeners.get('finish')?.();}};animations.push({frames,options,animation});return animation;}};
 let finishes=0;const cancel=h.startSurroundingsWipe(image as any,false,()=>finishes++);
 assert.equal(animations.length,1);assert.equal(animations[0].options.duration,520);assert.equal(animations[0].options.iterations,1);
 assert.deepEqual(Object.keys(animations[0].frames[0]),['clipPath']);cancel();animations[0].animation.finish();assert.equal(finishes,0,'stale completion must not affect a replacement');
 h.startSurroundingsWipe(image as any,false,()=>finishes++);animations[1].animation.finish();animations[1].animation.finish();assert.equal(finishes,1);assert.equal(events.length,2);
});
test('reduced motion and an unavailable animation API both expose the immediate final image',async()=>{
 const h=await helpers();let animated=0,finished=0;
 const stop=h.startSurroundingsWipe({animate(){animated++;throw Error();}} as any,true,()=>finished++);stop();assert.equal(animated,0);assert.equal(finished,1);
 h.startSurroundingsWipe({} as any,false,()=>finished++);assert.equal(finished,2);
});
test('warm scoped styling and motion lifecycle preserve the photograph, accessibility and SSR boundary',async()=>{
 await instrument();const css=readFileSync(new URL('../src/light-table/surroundings.css',import.meta.url),'utf8'),source=readFileSync(new URL('../src/light-table/Surroundings.tsx',import.meta.url),'utf8');
 for(const text of ['.lt-surroundings','.sur-photo-plane','.sur-specimens','prefers-reduced-motion',':focus-visible','aspect-ratio:1','Instrument Serif'])assert.ok(css.includes(text),text);
 assert.ok(!/infinite|filter:.*(?:blur|hue-rotate)|background:\s*#0[0123]/.test(css));assert.ok(!/transition:[^;}]*\bwidth\b/.test(css));
 assert.ok(!/import\s+['"].*\.css|setInterval|LiveSession|method:['"]POST|data_base64/.test(source));assert.ok(source.includes('return startSurroundingsWipe('),'replacement/unmount must own animation cleanup');
});
test('desktop first-fold budget keeps a substantial photo, all current scores and Keep together',async()=>{
 const css=readFileSync(new URL('../src/light-table/surroundings.css',import.meta.url),'utf8');
 const desktop=css.match(/@media\(min-width:761px\)\{([\s\S]*?)\n\}/)?.[1]||'';
 assert.ok(desktop.includes('clamp(320px,40dvh,460px)'),'photo must fit the desktop workbench without becoming a thumbnail');
 assert.ok(desktop.includes('.sur-heading{margin-bottom:12px}'));
 assert.ok(desktop.includes('.sur-scores li>small{display:none}'),'duplicate baseline numbers belong below the first fold');
 assert.ok(desktop.includes('.sur-keep{min-height:44px'),'Keep must remain a full keyboard/tap target');
 const {SurroundingsView}=await instrument(),page=html(<SurroundingsView {...props()} value={fixture()}/>);
 assert.equal((page.match(/data-sur-score=/g)||[]).length,3);assert.ok(page.includes('Exact saved probabilities'));assert.ok(page.includes('data-pinned-original-score='));
 assert.ok(!/\.sur-keep\{[^}]*display:none|\.sur-readout\{[^}]*overflow:(?:hidden|clip)/.test(css));
});
test('short desktop saves vertical space by reflow and spacing without shrinking or hiding the instrument',()=>{
 const css=readFileSync(new URL('../src/light-table/surroundings.css',import.meta.url),'utf8');
 const compact=css.match(/@media\(min-width:1100px\) and \(max-height:850px\)\{([\s\S]*?)\n\}/)?.[1]||'';
 assert.ok(compact,'1280×800 needs its own bounded desktop-height adjustment');
 assert.ok(/\.sur-heading\{[^}]*display:grid/.test(compact),'reflow the existing introduction rather than hiding it');
 assert.ok(/\.sur-heading h2\{[^}]*grid-column:1\/-1/.test(compact),'keep the question full-width and readable');
 assert.ok(compact.includes('.sur-score-focus{margin:6px 0}'));
 assert.ok(compact.includes('.sur-scores li{padding:4px 0 3px}'));
 assert.ok(!/font-size:|line-height:|display:none|visibility:hidden|overflow:(?:hidden|clip)|transform:|zoom:|\.sur-photo-(?:plane|mat)\{/.test(compact),'do not solve the fit by clipping, shrinking text or reducing the photo');
});
for(const kind of ['source','image'] as const)for(const ownsFocus of [true,false])test('surroundings '+kind+' Retry preserves focus before loading; owns focus='+ownsFocus,async()=>{
 const m=await instrument(),events:string[]=[],doc={activeElement:null as unknown},elsewhere={id:'another-control'};
 const surface={focus(options:unknown){assert.deepEqual(options,{preventScroll:true});events.push('focus:workspace');doc.activeElement=surface;}};
 const button={ownerDocument:doc,closest(selector:string){assert.equal(selector,'#main-workspace');return surface;}};
 doc.activeElement=ownsFocus?button:elsewhere;
 const retry=()=>{events.push('retry:'+kind);if(doc.activeElement===button)doc.activeElement='BODY';};
 const tree=kind==='source'?m.SurroundingsUnavailable({retry}):m.SurroundingsImageFailure({condition:'Dark',retry});
 elements(tree).find(c=>c.type==='button')!.props.onClick({currentTarget:button});
 assert.deepEqual(events,ownsFocus?['focus:workspace','retry:'+kind]:['retry:'+kind]);
 assert.equal(doc.activeElement,ownsFocus?surface:elsewhere);
 doc.activeElement=elsewhere;await Promise.resolve();assert.equal(doc.activeElement,elsewhere,'completion must not reclaim focus after the reader moves');
});
test('Original alone is a single reference, not an Original-versus-itself comparison',async()=>{
 const m=await instrument(),h=await helpers(),value=h.requireSurroundingsData(fixture());
 const page=html(m.SurroundingsReadout({value,selection:selection('original'),onObserve(){}}));
 assert.ok(page.includes('data-sur-reference-only="true"'));assert.ok(page.includes('Original · reference'));
 assert.equal((page.match(/data-pinned-original-score=/g)||[]).length,1);assert.equal((page.match(/data-sur-score=/g)||[]).length,3);
 assert.ok(!/sur-score-arrow|sur-baseline-mark|Original · selected|0\.0000 pp/.test(page));
 const view=html(<m.SurroundingsView {...props('original')} value={value}/>);assert.ok(!view.includes('Original selected'));
 const record=h.surroundingsObservation(value,selection('original'));
 assert.ok(record.detail.includes('Reference input only'));assert.ok(!record.detail.includes('→'));assert.ok(record.source.includes('05/original'));
});
test('complete overview contains all24 exact Light/Dark deltas in immutable source order on one symmetric domain',async()=>{
 const m=await instrument(),h=await helpers(),value=h.requireSurroundingsData(fixture()),before=JSON.stringify(value);
 const markup=html(m.SurroundingsOverview({value,selection:selection('dark'),onChange(){}}));
 assert.ok(markup.includes('aria-label="12 photographs, 24 Light and Dark comparisons"'));
 assert.equal(typeof h.surroundingsOverview,'function','missing complete-set delta projection');
 const all=h.surroundingsOverview(value);
 assert.deepEqual(all.rows.map(r=>r.caseId),value.cases.map(c=>c.id));assert.equal(all.rows.flatMap(r=>r.changes).length,24);
 const deltas:number[]=[];
 for(const row of all.rows){
  const item=value.cases.find(c=>c.id===row.caseId)!,i=value.classes.findIndex(c=>c.id===item.conditions.original.predicted_label);
  assert.deepEqual(row.changes.map(c=>c.variant),['light','dark']);
  for(const change of row.changes){const expected=(item.conditions[change.variant].probabilities[i]-item.conditions.original.probabilities[i])*100;
   assert.equal(change.deltaPP,expected);assert.equal(change.originalScore,item.conditions.original.probabilities[i]);assert.equal(change.inputSha256,item.conditions[change.variant].input_sha256);deltas.push(expected);
  }
 }
 assert.equal(all.extent,Math.max(...deltas.map(Math.abs)));assert.deepEqual(all.domain,[-all.extent,all.extent]);assert.equal(JSON.stringify(value),before);
});
function generatedComparison(){
 const value=fixture();
 for(const item of value.cases){const i=value.classes.findIndex((c:any)=>c.id===item.conditions.original.predicted_label);
  for(const variant of ['original','light','dark'])item.conditions[variant].probabilities=value.classes.map((_:unknown,j:number)=>j===i?.6:.2);
 }
 return value;
}
test('generated increases, drops, zero and tiny changes remain present without normalization or a minimum effect size',async()=>{
 const h=await helpers(),value=h.requireSurroundingsData(generatedComparison());
 const update=(caseIndex:number,variant:'light'|'dark',peak:number)=>{const item=value.cases[caseIndex],i=value.classes.findIndex(c=>c.id===item.conditions.original.predicted_label);item.conditions[variant].probabilities=value.classes.map((_,j)=>j===i?peak:(1-peak)/2);};
 update(0,'light',.7);update(1,'dark',.5);update(2,'light',.6+1e-12);
 assert.equal(typeof h.surroundingsOverview,'function');const all=h.surroundingsOverview(value);
 const up=all.rows[0].changes[0],down=all.rows[1].changes[1],tiny=all.rows[2].changes[0],zero=all.rows[3].changes[1];
 assert.ok(up.deltaPP>0&&down.deltaPP<0&&tiny.deltaPP>0&&tiny.deltaPP<1e-6);assert.equal(zero.deltaPP,0);
 assert.equal(all.rows.flatMap(r=>r.changes).length,24);assert.equal(h.surroundingsDeltaPosition(up.deltaPP,all.extent),160);assert.equal(h.surroundingsDeltaPosition(down.deltaPP,all.extent),0);assert.equal(h.surroundingsDeltaPosition(zero.deltaPP,all.extent),80);
 assert.match(h.surroundingsDelta(tiny.deltaPP),/e-/);assert.notEqual(h.surroundingsDelta(tiny.deltaPP),'0.0000 pp');assert.equal(h.surroundingsDelta(-0),'0.0000 pp');
});
test('an entirely zero generated comparison retains all24 center markers and a finite symmetric scale',async()=>{
 const h=await helpers(),value=h.requireSurroundingsData(generatedComparison());assert.equal(typeof h.surroundingsOverview,'function');
 const all=h.surroundingsOverview(value);assert.equal(all.rows.length,12);assert.equal(all.extent,1);assert.deepEqual(all.domain,[-1,1]);
 for(const point of all.rows.flatMap(row=>row.changes)){assert.equal(point.deltaPP,0);assert.equal(h.surroundingsDeltaPosition(point.deltaPP,all.extent),80);}
});
test('complete-set overview offers every exact condition by keyboard-native buttons without promoting a selected case',async()=>{
 const m=await instrument(),h=await helpers(),value=h.requireSurroundingsData(fixture()),changes:any[]=[],held={caseId:'01',variant:'dark' as const,outlineVisible:false};
 assert.equal(typeof m.SurroundingsOverview,'function','missing complete-set overview');
 const tree=m.SurroundingsOverview({value,selection:held,onChange:next=>changes.push(next)}),buttons=elements(tree).filter(c=>c.type==='button'&&c.props['data-sur-delta']!==undefined);
 assert.equal(buttons.length,24);assert.deepEqual(buttons.map(c=>c.props['data-sur-delta']),value.cases.flatMap(c=>[c.id+':light',c.id+':dark']));assert.equal(buttons.filter(c=>c.props['aria-pressed']).length,1);
 buttons.at(-1)!.props.onClick();assert.deepEqual(changes,[{caseId:'12',variant:'dark',outlineVisible:false}]);
 const page=html(tree);for(const text of ['0 label flips','12 exposed','Source order','original winning class','not better accuracy'])assert.ok(page.includes(text),text);
 assert.equal((page.match(/data-sur-delta=/g)||[]).length,24);assert.equal((page.match(/data-delta-zero=/g)||[]).length,24);assert.ok(!/largest|best case|only successful/i.test(page));
});
test('background framing is optional and reference observations keep older source identities without self-comparison',async()=>{
 const m=await instrument(),h=await helpers(),value=h.requireSurroundingsData(fixture());
 const page=html(<m.SurroundingsView {...props()} selection={h.DEFAULT_SURROUNDINGS} value={value}/>);
 for(const text of ['Optional background check','A higher score is not better accuracy','0 label flips','12 exposed'])assert.ok(page.includes(text),text);
 assert.ok(page.includes('data-surroundings-case="01"'));assert.ok(page.includes('data-surroundings-variant="dark"'));
 const older=selection('original'),record=h.surroundingsObservation(value,older);assert.equal(older.caseId,'05');assert.ok(record.source.includes(value.cases[4].conditions.original.input_sha256));assert.ok(record.detail.includes('Reference input only'));
});
test('an unchanged selected winning score is not described as different scores',async()=>{
 const m=await instrument(),h=await helpers(),value=h.requireSurroundingsData(fixture()),held={caseId:'02',variant:'dark' as const,outlineVisible:true};
 assert.equal(h.surroundingsReading(value,held).deltaPP,0);
 const page=html(m.SurroundingsReadout({value,selection:held,onObserve(){}}));
 assert.ok(page.includes('Winning-class score unchanged.'));assert.ok(!page.includes('Different scores'));
});
test('a generated nonzero tiny winning-score change is not rounded into an unchanged claim',async()=>{
 const m=await instrument(),h=await helpers(),raw=generatedComparison(),item=raw.cases[0],i=raw.classes.findIndex((c:any)=>c.id===item.conditions.original.predicted_label),peak=.6+1e-12;
 item.conditions.dark.probabilities=raw.classes.map((_:unknown,j:number)=>j===i?peak:(1-peak)/2);
 const value=h.requireSurroundingsData(raw),held={caseId:'01',variant:'dark' as const,outlineVisible:true},r=h.surroundingsReading(value,held);
 assert.notEqual(r.deltaPP,0);const page=html(m.SurroundingsReadout({value,selection:held,onObserve(){}}));
 assert.ok(page.includes('Winning-class score changed.'));assert.ok(page.includes(h.surroundingsDelta(r.deltaPP)));assert.ok(!page.includes('Winning-class score unchanged.'));
});
test('complete-set delta matrix keeps equal columns, full hit targets and condition colors without amplifying small bars',()=>{
 const css=readFileSync(new URL('../src/light-table/surroundings.css',import.meta.url),'utf8');
 assert.ok(/\.sur-overview-table\{[^}]*table-layout:fixed/.test(css));
 assert.ok(/\.sur-delta-cell\{[^}]*min-height:44px/.test(css));
 assert.ok(css.includes('.sur-delta-cell[data-condition=light]'));assert.ok(css.includes('.sur-delta-cell[data-condition=dark]'));
 assert.ok(/\.sur-score-focus\.sur-reference-focus\{[^}]*grid-template-columns:1fr/.test(css));
 const rect=css.match(/\.sur-delta-cell rect\{([^}]*)\}/)?.[1]||'';
 assert.ok(rect);assert.ok(!/min-width|transition|animation|transform/.test(rect),'effect length must come only from the unchanged delta/shared extent');
});
test('delta axis labels align with the shared plot region rather than extending across the value column',()=>{
 const css=readFileSync(new URL('../src/light-table/surroundings.css',import.meta.url),'utf8');
 const axis=css.match(/\.sur-overview-axis\{([^}]*)\}/)?.[1]||'';
 assert.ok(axis.includes('margin:7px 123px 0 9px'),'match the plot inset: 8px padding + 1px border on the left; 104px value + 10px gap + inset on the right');
});
