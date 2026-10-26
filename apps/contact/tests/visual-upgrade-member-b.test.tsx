import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {EvidenceTableShell} from '../src/demo-experience/Shell';
import * as shellExports from '../src/demo-experience/Shell';
import {OutcomeBoard} from '../src/demo-experience/OutcomeBoard';
import * as boardExports from '../src/demo-experience/OutcomeBoard';
import {validateContactDetails} from '../src/evidence/tomato';
import {detailFixture} from './tomato-fixture';
import {groupFor,walkOutcomes,outcomeSubset} from '../src/walk/outcomes';
import * as outcomeExports from '../src/walk/outcomes';
import {studioReturns} from '../src/demo-experience/state';

const route='/tomato/chapters/application-comparison/outcomes';
const details=()=>validateContactDetails(detailFixture());
function board(q='',extra:Record<string,unknown>={}){return html(<OutcomeBoard {...({route,query:new URLSearchParams(q),navigate(){},onReceipt(){},details:details(),reviewData:null,...extra} as any)}/>);}
const decode=(s:string)=>s.replace(/&amp;/g,'&');

test('visual shell leads with only Tomato Flowers Research and keeps utility capabilities in More',()=>{
 const page=html(<EvidenceTableShell path="/flowers/phases/fixed" navigate={()=>{}}>Context</EvidenceTableShell>);
 const nav=page.match(/<nav class="walk-primary"[\s\S]*?<\/nav>/)?.[0]||'';
 assert.deepEqual([...nav.matchAll(/>(Tomato|Flowers|Research)<\/a>/g)].map(m=>m[1]),['Tomato','Flowers','Research']);
 assert.match(page,/<summary[^>]*>More/);
 const more=page.match(/<details[^>]*class="[^"]*visual-more[^"]*"[\s\S]*?<\/details>/)?.[0]||'';
 for(const label of ['Method','Q&amp;A','View','Map','Finish demo'])assert.ok(more.includes(label),label);
 assert.match(nav,/aria-current="page">Flowers/);
});
test('Resume exists only with actual held work and preserves actual caller ownership',()=>{
 const empty=html(<EvidenceTableShell path="/research" navigate={()=>{}}>Context</EvidenceTableShell>);
 assert.doesNotMatch(empty,/data-held-resume/);
 const held=html(<EvidenceTableShell path="/research" returnPath="/flowers/phases/fixed?contrast=c-d&seed=29" navigate={()=>{}}>Context</EvidenceTableShell>);
 assert.match(held,/data-held-resume/);assert.match(held,/>Resume/);
 const source=readFileSync(new URL('../src/demo-experience/Shell.tsx',import.meta.url),'utf8');
 assert.match(source,/navigate\(returnPath,\{restore:true\}\)/);
});
test('system reduced-motion preference is effective in the first render with visible override',()=>{
 const saved=Object.getOwnPropertyDescriptor(globalThis,'window');
 Object.defineProperty(globalThis,'window',{configurable:true,value:{matchMedia:(q:string)=>({matches:q==='(prefers-reduced-motion: reduce)'})}});
 try{const page=html(<EvidenceTableShell path="/tomato/live" navigate={()=>{}}>Context</EvidenceTableShell>);assert.match(page,/data-reduce-motion="true"/);assert.match(page,/Reduced motion · system preference/);assert.doesNotMatch(page,/>Reduce motion[^<]*Off/);}finally{if(saved)Object.defineProperty(globalThis,'window',saved);else Reflect.deleteProperty(globalThis,'window');}
});
test('overview packs all 138 immutable identities into four categorical equal-size dot fields',()=>{
 const value=details(),before=JSON.stringify(value),page=board();
 assert.match(page,/Where do the models disagree/);assert.match(page,/1 dot = 1 recorded photograph/);
 const marks=[...page.matchAll(/data-audit-mark="([^"]+)"/g)].map(m=>decode(m[1]));
 assert.equal(marks.length,138);assert.deepEqual([...marks].sort(),value.tomato.audit!.records.map(r=>r.id).sort());
 const groups=[...page.matchAll(/data-outcome-group="([^"]+)"[\s\S]*?data-group-count="(\d+)"/g)].map(m=>[m[1],Number(m[2])]);
 assert.deepEqual(groups,[['both-correct',119],['compact-only',14],['qwen-only',2],['both-wrong',3]]);
 assert.equal((page.match(/class="visual-record-dot"[^>]*r="4"/g)||[]).length,138);
 assert.match(page,/categorical packing, not biological distance/);assert.match(page,/Inspect cases/);assert.equal(JSON.stringify(details()),before);
});
test('source/reference lenses set denominator while outcome only narrows exact rows, including alternate seeds',()=>{
 const audit=details().tomato.audit!;
 for(const seed of [17,29,43]){
  const q=new URLSearchParams('seed='+seed+'&source=PlantSeg&disease=late_blight&outcome=compact-only'),state=walkOutcomes(audit,q),page=board(q.toString());
  assert.match(page,new RegExp('data-lens-population="'+state.lens.population+'"'));
  const counts=[...page.matchAll(/data-group-count="(\d+)"/g)].map(m=>Number(m[1]));assert.deepEqual(counts,state.lens.counts);
  assert.equal(counts.reduce((a,b)=>a+b,0),state.lens.population);assert.ok(state.rows.every(r=>groupFor(r,seed as 17|29|43)==='compact-only'));
  assert.equal(outcomeSubset(audit,state).selected_count,state.rows.length);
 }
});
test('ledger has five core columns and exactly the selected immutable group rows',()=>{
 const page=board('view=ledger&outcome=both-wrong'),table=page.match(/<table class="visual-case-ledger"[\s\S]*?<\/table>/)?.[0]||'';
 assert.deepEqual([...table.matchAll(/<th scope="col">([^<]+)<\/th>/g)].map(m=>m[1]),['Case','Reference','Compact','Qwen A43','Paired outcome']);
 const expected=details().tomato.audit!.records.filter(r=>r.outcome==='both-wrong').map(r=>r.id);
 assert.deepEqual([...table.matchAll(/data-ledger-record="([^"]+)"/g)].map(m=>decode(m[1])),expected);
 assert.match(page,/Return to comparison/);assert.match(page,/Columns and exact identities/);
});
test('photo availability is declared before opening and no-photo facts remain inspectable',()=>{
 assert.match(board('outcome=compact-only'),/0 originals supplied · 14 saved-facts only/);
 const page=board('view=ledger&outcome=compact-only');
 assert.equal((page.match(/data-photo-availability="unavailable"/g)||[]).length,14);
 assert.match(page,/Saved facts only · original not supplied/);assert.doesNotMatch(page,/<img/);
 const id=details().tomato.audit!.records.find(r=>r.outcome==='compact-only')!.id;
 const selected=board('view=ledger&inspect=open&outcome=compact-only&record='+encodeURIComponent(id));
 assert.match(selected,/Original photograph not included/);assert.match(selected,/Saved labels, not a visual cause/);assert.doesNotMatch(selected,/<img/);
});
test('focused photo sheet consumes only the exact full-ID and original-hash photo match',()=>{
 const record=details().tomato.audit!.records.find(r=>r.alias==='T007')!,photo={alias:record.alias,image_id:record.id,case_id:'E01',image_url:'/api/tomato-review/historical/T007.jpg',sha256:record.original_sha256,bytes:123};
 const reviewData={historical:{photos:[photo]},public_diagnostic:{}};
 const query='view=ledger&inspect=open&outcome=both-wrong&record='+record.id;
 const page=board(query,{reviewData});
 assert.match(page,/src="\/api\/tomato-review\/historical\/T007.jpg"/);assert.match(page,/T007 \/ E01/);assert.match(page,/Open original/);assert.match(page,/No second view supplied/);
 for(const patch of [{image_id:'other-id'},{sha256:'0'.repeat(64)}]){const bad=board(query,{reviewData:{...reviewData,historical:{photos:[{...photo,...patch}]}}});assert.doesNotMatch(bad,/<img/);assert.match(bad,/Original photograph not included/);}
});
test('unknown or filtered-out selected identities never fall back to a nearby record',()=>{
 for(const q of ['view=ledger&inspect=open&record=missing','view=ledger&inspect=open&outcome=compact-only&record='+details().tomato.audit!.records.find(r=>r.outcome==='both-wrong')!.id]){
  const page=board(q);assert.match(page,/Selected identity is unavailable in this lens/);assert.doesNotMatch(page,/<img/);
 }
});
test('ledger and focused-case detours restore exact query, table scroll, disclosure and selected identity',()=>{
 const overview=route+'?seed=29&source=PlantSeg&disease=late_blight&outcome=both-wrong',ledger=overview+'&view=ledger&sort=reference',record=details().tomato.audit!.records[0].id,focus=ledger+'&record='+record+'&inspect=open';
 const position={top:480,details:[true],scrolls:[{top:130,left:180}]};
 let frames=studioReturns([],{path:overview,position},ledger,{depth:true});frames=studioReturns(frames,{path:ledger,position},focus,{depth:true});
 assert.equal(frames.at(-1)?.path,ledger);assert.deepEqual(frames.at(-1)?.position,position);frames=studioReturns(frames,{path:focus},ledger,{restore:true});assert.equal(frames.at(-1)?.path,overview);
 const source=readFileSync(new URL('../src/demo-experience/OutcomeBoard.tsx',import.meta.url),'utf8');assert.match(source,/depth:true/);assert.match(source,/restore:true/);
});
test('advanced source/seed/full identifiers and distinct exports remain reachable without model operations',()=>{
 const page=board();for(const text of ['Filters and comparison context','Qwen seed','Reference disease','Export selected rows','Complete 138-row evidence','138 exposed development photographs','different pipeline inputs'])assert.ok(page.includes(text),text);
 const source=readFileSync(new URL('../src/demo-experience/OutcomeBoard.tsx',import.meta.url),'utf8');assert.match(source,/loadTomatoReview/);assert.match(source,/historicalPhotoFor/);assert.doesNotMatch(source,/new LiveSession|\.submit\(|method:\s*['"]POST['"]/);
});
test('scoped layout has keyboard focus, narrow reflow and immediate reduced-motion-safe state',()=>{
 const css=readFileSync(new URL('../src/demo-experience/visual-comparison.css',import.meta.url),'utf8');
 for(const text of ['.visual-outcomes','.visual-categorical-groups','.visual-case-ledger','.visual-case-sheet','.visual-more',':focus-visible','prefers-reduced-motion','data-reduce-motion=true','@media','120ms'])assert.ok(css.includes(text),text);
 assert.doesNotMatch(css,/overflow-x\s*:\s*(hidden|clip)|animation:\s*[^n]/);
});
test('categorical dots explicitly paint their group color instead of inheriting the legacy mark palette',()=>{
 const css=readFileSync(new URL('../src/demo-experience/visual-comparison.css',import.meta.url),'utf8');
 const groups=css.match(/\.visual-outcomes \.visual-outcome-group \.visual-record-field g\[data-group\]\{([^}]+)\}/)?.[1]||'';
 const circles=css.match(/\.visual-outcomes \.visual-record-field circle\.visual-record-dot\{([^}]+)\}/)?.[1]||'';
 assert.match(groups,/color:var\(--group-color\)/);assert.match(circles,/fill:currentColor/);
 assert.match(css,/\.visual-record-field g\[data-in-lens=false\]\{[^}]*opacity:\.14/);
 assert.match(css,/\.visual-record-field g\[data-selected=true\] \.visual-record-dot\{[^}]*stroke:/);
 const old=readFileSync(new URL('../src/walk/research.css',import.meta.url),'utf8');
 assert.match(old,/g\[data-group=compact-only\]\{color:#647e6d/,'legacy charts remain unchanged; the new scoped selector must outrank this rule');
});
test('desktop overview compacts whitespace and uniform dot geometry while preserving readable action and narrow flow',()=>{
 const css=readFileSync(new URL('../src/demo-experience/visual-comparison.css',import.meta.url),'utf8');
 const desktop=css.split('@media(min-width:1001px){')[1]?.split('@media')[0]||'';
 const short=css.split('@media(min-width:1001px) and (max-height:850px){')[1]?.split('@media')[0]||'';
 assert.match(desktop,/\.visual-comparison-toolbar label\{[^}]*display:flex/,'inline source control removes the stacked toolbar gap');
 assert.match(desktop,/\.visual-record-field\{[^}]*max-width:220px/);
 assert.match(short,/\.visual-record-field\{[^}]*max-width:180px/,'short desktop scales every categorical field identically');
 assert.match(short,/\.visual-inspect-action\{[^}]*padding:8px 0/);
 assert.doesNotMatch(desktop+short,/display:none|overflow:\s*(hidden|clip)|max-height:|font-size:/,'compact spacing must not hide scope or blindly shrink reading text');
 assert.match(css,/\.visual-inspect-action>\.primary\{[^}]*min-height:48px/);
 const page=board();assert.equal((page.match(/data-audit-mark=/g)||[]).length,138);
 for(const text of ['138 exposed development photographs','different pipeline inputs','publisher references','Inspect cases'])assert.ok(page.includes(text),text);
 const narrow=css.split('@media(max-width:760px){')[1]?.split('@media')[0]||'';
 assert.match(narrow,/\.visual-categorical-groups\{[^}]*grid-template-columns:repeat\(2/);assert.doesNotMatch(narrow,/overflow-y:\s*(hidden|clip)/);
});
test('narrow selected case replaces the long ledger visually without dropping its exact rows or return state',()=>{
 const css=readFileSync(new URL('../src/demo-experience/visual-comparison.css',import.meta.url),'utf8'),[desktop,narrow]=css.split('@media(max-width:760px){');
 assert.match(narrow,/\.visual-ledger-layout\.has-case \.visual-ledger-main\{[^}]*display:none/,'only the narrow focused-case state removes the table from display and tab order');
 assert.doesNotMatch(desktop,/\.visual-ledger-layout\.has-case \.visual-ledger-main\{[^}]*display:none/,'desktop keeps the table and inspector side by side');
 assert.doesNotMatch(narrow,/\.visual-case-sheet\{[^}]*display:none|\.visual-return-comparison\{[^}]*display:none/);
 const record=details().tomato.audit!.records.find(r=>r.alias==='T007')!,query='view=ledger&outcome=both-wrong&sort=source&record='+record.id;
 const focused=board(query+'&inspect=open'),ledger=board(query);
 assert.match(focused,/class="visual-ledger-layout has-case"/);assert.match(focused,/aria-label="Close selected case"/);assert.match(focused,/Return to cases/);
 const ids=(page:string)=>[...page.matchAll(/data-ledger-record="([^"]+)"/g)].map(m=>decode(m[1]));
 assert.equal(ids(focused).length,3);assert.deepEqual(ids(focused),ids(ledger));assert.doesNotMatch(ledger,/class="visual-ledger-layout has-case"/);
 for(const text of ['Full identity, hashes and source','Export selected rows','Complete 138-row evidence','different pipeline inputs'])assert.ok(focused.includes(text),text);
 const source=readFileSync(new URL('../src/demo-experience/OutcomeBoard.tsx',import.meta.url),'utf8');
 assert.match(source,/function closeCase\(\)\{\s*if\(localCaller\)navigate\(localCaller,\{restore:true\}\)/);
});
test('complete audit export retains all 138 untouched A43 source rows under a one-row seed-29 display',()=>{
 const build=(outcomeExports as any).completeTomatoAudit;assert.equal(typeof build,'function');
 const value=details(),audit=value.tomato.audit!,before=JSON.stringify(value),query=new URLSearchParams('seed=29&source=PlantSeg&disease=leaf_mold&outcome=qwen-only&view=ledger'),view=walkOutcomes(audit,query);
 assert.equal(view.rows.length,1);query.set('record',view.rows[0].id);query.set('inspect','open');const queryBefore=query.toString(),selected=outcomeSubset(audit,walkOutcomes(audit,query)),full=build(audit);
 assert.equal(selected.scope,'selected_subset');assert.equal(selected.seed,29);assert.equal(selected.records.length,1);
 assert.equal(full.scope,'complete_audit');assert.equal(full.total_population,138);assert.equal(full.stored_outcome_seed,43);assert.equal(full.display_filters_applied,false);
 assert.deepEqual(full.source,audit.source);assert.deepEqual(full.canonical_labels,audit.canonical_labels);assert.deepEqual(full.records,audit.records);
 assert.equal(full.records.length,138);assert.equal(new Set(full.records.map((r:any)=>r.id)).size,138);assert.equal(full.seed,undefined);assert.equal(full.selection,undefined);
 for(const record of full.records){assert.deepEqual(record.predictions,audit.records.find(r=>r.id===record.id)!.predictions);assert.equal(record.outcome,groupFor(record,43));}
 assert.deepEqual(full.definitions.saved_prediction_fields,['compact','qwen17','qwen29','qwen43']);assert.match(full.definitions.outcome,/A43/);assert.match(full.definitions.dino,/unavailable/);
 const page=board(query.toString()),area=page.match(/<textarea aria-label="Exact complete 138-row audit JSON; selectable fallback"[^>]*>([\s\S]*?)<\/textarea>/)?.[1];assert.ok(area);
 const decoded=area.replace(/&quot;/g,'"').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&#x27;/g,"'").replace(/&amp;/g,'&');assert.deepEqual(JSON.parse(decoded),full);
 assert.match(page,/Download complete 138-row audit JSON/);assert.match(page,/Complete study summary — unfiltered/);
 assert.doesNotMatch(page,/Complete 138-row evidence — unfiltered/,'aggregate endpoint is never labelled as record-level evidence');
 assert.equal(query.toString(),queryBefore);assert.equal(JSON.stringify(value),before);
});
test('audit browser download and failure fallback use the same complete JSON without navigation or source mutation',async()=>{
 const download=(boardExports as any).downloadOutcomeJson,build=(outcomeExports as any).completeTomatoAudit;assert.equal(typeof download,'function');assert.equal(typeof build,'function');
 const audit=details().tomato.audit!,before=JSON.stringify(audit),text=JSON.stringify(build(audit),null,2),savedDocument=Object.getOwnPropertyDescriptor(globalThis,'document'),savedCreate=URL.createObjectURL,savedRevoke=URL.revokeObjectURL;
 let blob:Blob|undefined,clicked=0;const anchor={href:'',download:'',click(){clicked++;}},revoked:string[]=[];
 URL.createObjectURL=value=>{blob=value as Blob;return 'blob:leaflab-audit-test';};URL.revokeObjectURL=url=>{revoked.push(url);};Object.defineProperty(globalThis,'document',{configurable:true,value:{createElement(tag:string){assert.equal(tag,'a');return anchor;}}});
 try{
  assert.equal(download(text,'leaflab-tomato-complete-audit-138.json'),true);assert.equal(clicked,1);assert.equal(anchor.download,'leaflab-tomato-complete-audit-138.json');assert.equal(await blob!.text(),text);assert.equal(JSON.parse(await blob!.text()).records.length,138);
  anchor.click=()=>{throw Error('Synthetic browser download failure');};assert.equal(download(text,'leaflab-tomato-complete-audit-138.json'),false);assert.deepEqual(revoked,['blob:leaflab-audit-test']);
  assert.equal(JSON.stringify(audit),before);
 }finally{URL.createObjectURL=savedCreate;URL.revokeObjectURL=savedRevoke;if(savedDocument)Object.defineProperty(globalThis,'document',savedDocument);else Reflect.deleteProperty(globalThis,'document');}
 const source=readFileSync(new URL('../src/demo-experience/OutcomeBoard.tsx',import.meta.url),'utf8');assert.match(source,/downloadOutcomeJson\(fullJson,'leaflab-tomato-complete-audit-138\.json'\)/);
});
test('explicit dialog close removes modal inertness before restoring the visible More opener',()=>{
 const close=(shellExports as any).closeDialogAndRestoreFocus;assert.equal(typeof close,'function');
 for(const panel of ['view','questions'])for(const action of ['Escape','Close']){
  let open=true,focused='BODY',denied=0,closes=0;const order:string[]=[];
  const dialog={get open(){return open;},close(){order.push('close');closes++;open=false;focused='BODY';},showModal(){throw Error('A closed '+panel+' dialog must not reopen');}};
  const opener={isConnected:true,focus(options:{preventScroll:boolean}){assert.deepEqual(options,{preventScroll:true});order.push('focus');if(open)denied++;else focused='More';}};
  // A real modal denies this outside-focus attempt: restoration must follow close().
  opener.focus({preventScroll:true});assert.equal(denied,1);assert.equal(focused,'BODY');order.length=0;denied=0;
  close(dialog,opener);assert.deepEqual(order,['close','focus'],panel+' '+action);assert.equal(denied,0);assert.equal(focused,'More');assert.equal(open,false);
  close(dialog,opener);assert.equal(closes,1,'already-closed native dialog is not closed/reopened again');
  close(null,{isConnected:false,focus(){throw Error('Disconnected opener must not be focused');}});
 }
 const source=readFileSync(new URL('../src/demo-experience/Shell.tsx',import.meta.url),'utf8');
 assert.match(source,/function close\(cancel=true\)\{if\(panel==='questions'&&cancel&&capturedHere\.current\)onQuestionsCancel\?\.\(\);setPanel\(undefined\);closeDialogAndRestoreFocus\(panel==='questions'\?questions\.current:view\.current,opener\.current\);\}/);
 assert.equal((source.match(/onCancel=\{event=>\{event\.preventDefault\(\);close\(\);\}\}/g)||[]).length,2);
 assert.equal((source.match(/onClick=\{\(\)=>close\(\)\}/g)||[]).length,2);
 assert.match(source,/useEffect\(\(\)=>\{setPanel\(undefined\);if\(more\.current\)more\.current\.open=false;\},\[path\]\)/,'route changes close the panel and menu without restoring an unrelated opener');
});
