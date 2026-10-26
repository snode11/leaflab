import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {OutcomeBoard} from '../src/demo-experience/OutcomeBoard';
import {validateContactDetails} from '../src/evidence/tomato';
import {detailFixture} from './tomato-fixture';
import {outcomeSubset,walkOutcomes} from '../src/walk/outcomes';

const stylesheet=new URL('../src/studio/advanced-polish.css',import.meta.url);
const readFinish=()=>readFileSync(stylesheet,'utf8');
const route='/tomato/chapters/application-comparison/outcomes';
function board(query:string){return renderToStaticMarkup(<OutcomeBoard {...({route,query:new URLSearchParams(query),navigate(){},onReceipt(){},details:validateContactDetails(detailFixture()),reviewData:null} as any)}/>);}

test('targeted finish is imported last without replacing the active Flowers palette or adding a dependency',()=>{
 assert.ok(existsSync(stylesheet),'the scoped advanced instrument finish must exist');
 const css=readFinish(),main=readFileSync(new URL('../src/main.tsx',import.meta.url),'utf8');
 assert.ok(main.indexOf("'./studio/advanced-polish.css'")>main.indexOf("'./studio/focused-shell.css'"));
 for(const token of ['--polish-selection-surface:#eee8f3','--polish-selection-edge:#705782','--polish-preview-edge:','--polish-panel-shadow:0 4px 12px rgba(20,44,41,.08)'])assert.ok(css.includes(token),token);
 assert.doesNotMatch(css,/--(?:chalk|ink|oxide|teal|paper|action)\s*:/,'the approved active palette is retained, not reskinned');
 assert.doesNotMatch(css,/@import|backdrop-filter|@keyframes|animation\s*:/,'a settled paper finish has no dependency, blur or idle animation');
});

test('historical committed identity comes from the query, not preview or a second local selection store',()=>{
 const page=board('outcome=compact-only');
 assert.match(page,/data-polish-instrument="focus"/);
 assert.match(page,/data-committed-outcome="compact-only"/);
 assert.match(page,/data-outcome-group="compact-only" data-group-selected="true"/);
 assert.match(page,/data-outcome-group="qwen-only" data-group-selected="false"/);
 assert.match(page,/Compact only correct · 14 records selected/);
 assert.equal((page.match(/data-audit-mark=/g)||[]).length,138);
 const source=readFileSync(new URL('../src/demo-experience/OutcomeBoard.tsx',import.meta.url),'utf8');
 assert.doesNotMatch(source,/onMouse(?:Enter|Over)|onPointer(?:Enter|Over)|setHovered|setPreview/,'hover is decoration only, never a state/query write');
});

test('unselected hover uses a neutral edge while committed groups retain their own rail and count',()=>{
 const css=readFinish();
 const selected=css.match(/\.visual-outcome-group\[data-group-selected=true\]\{([^}]+)\}/)?.[1]||'';
 const preview=css.match(/\.visual-outcome-group\[data-group-selected=false\]:hover\{([^}]+)\}/)?.[1]||'';
 assert.match(selected,/background:var\(--polish-selection-surface\)/);
 assert.match(selected,/inset 3px 0 var\(--polish-selection-edge\)/);
 assert.match(preview,/border-color:var\(--polish-preview-edge\)/);
 assert.match(preview,/background:transparent/);
 assert.doesNotMatch(preview,/--group-color|--polish-selection|transform|filter/,'preview cannot impersonate committed or semantic series paint');
 assert.match(css,/:focus-visible\{[^}]*outline:3px solid var\(--oxide\);outline-offset:3px/,'keyboard focus stays independent of the lilac rail');
});

test('a preview-capable group does not change exact selected export scope or source rows',()=>{
 const details=validateContactDetails(detailFixture()),audit=details.tomato.audit!,before=JSON.stringify(audit),query=new URLSearchParams('outcome=compact-only');
 const state=walkOutcomes(audit,query),selected=outcomeSubset(audit,state);
 assert.equal(selected.selected_count,14);assert.equal(selected.records.length,14);
 assert.ok(selected.records.every(record=>record.outcome==='compact-only'));
 const page=board(query.toString());assert.match(page,/data-group-count="2"/);assert.match(page,/14 selected \/ 138 full panel/);
 assert.equal(query.toString(),'outcome=compact-only');assert.equal(JSON.stringify(audit),before);
});

test('the same full identity remains on the selected ledger row, evidence trail and case sheet',()=>{
 const record=validateContactDetails(detailFixture()).tomato.audit!.records.find(row=>row.outcome==='compact-only')!;
 const page=board('outcome=compact-only&view=ledger&inspect=open&record='+encodeURIComponent(record.id));
 assert.ok((page.match(new RegExp('data-evidence-identity="'+record.id+'"','g'))||[]).length>=3);
 assert.match(page,/data-committed-outcome="compact-only"/);
 assert.match(page,/Original photograph not included/);assert.doesNotMatch(page,/<img/);
 const css=readFinish();assert.match(css,/\.visual-case-ledger tr\[aria-selected=true\]/);assert.match(css,/\.visual-case-sheet\[data-evidence-identity\]/);
});

test('the shared finish cannot add a toolbar, mask a photograph or spatially delay selected data',()=>{
 const css=readFinish();
 assert.doesNotMatch(css,/content\s*:\s*['"][^'"]+['"]|position\s*:\s*fixed|overflow(?:-x|-y)?\s*:\s*(?:hidden|clip)|backdrop-filter|\btransform\s*:/);
 assert.doesNotMatch(css,/\b(?:height|min-height|max-height)\s*:/,'existing short-screen geometry is owned by its components');
 assert.doesNotMatch(css,/\.mii-location|\.saved-region/,'authentic photographic overlays keep their separately verified local transparent styles');
});

test('opening a historical case emphasizes its identity instead of translating the evidence panel',()=>{
 const source=readFileSync(new URL('../src/demo-experience/OutcomeBoard.tsx',import.meta.url),'utf8');
 assert.match(source,/const caseRef=useBoundVisual[^\n]*'emphasis'/);
 assert.doesNotMatch(source,/const caseRef=useBoundVisual[^\n]*'panel'/);
});

test('exact historical returns keep all selected facts but suppress ledger, row and case autoplay',()=>{
 const source=readFileSync(new URL('../src/demo-experience/OutcomeBoard.tsx',import.meta.url),'utf8');
 assert.match(source,/const animateSelection=!props\.restoreFocus/);
 for(const ref of ['ledgerRef','caseRef','rowRef'])assert.match(source,new RegExp('const '+ref+'=useBoundVisual[^\\n]*animateSelection'),ref);
 const page=renderToStaticMarkup(<OutcomeBoard {...({route,query:new URLSearchParams('view=ledger&outcome=compact-only'),navigate(){},onReceipt(){},details:validateContactDetails(detailFixture()),reviewData:null,restoreFocus:true} as any)}/>);
 assert.equal((page.match(/data-ledger-record=/g)||[]).length,14);assert.match(page,/data-committed-outcome="compact-only"/);
});
