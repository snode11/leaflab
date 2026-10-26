import test from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {detailFixture} from './tomato-fixture';
import {validateContactDetails} from '../src/evidence/tomato';

test('Evidence Table opens Tomato without changing exact deep links or legacy entry',async()=>{
 const {demoEntry}=await import('../src/demo-experience/state');
 assert.equal(demoEntry('#/'), '#/tomato/live');
 assert.equal(demoEntry(''), '#/tomato/live');
 assert.equal(demoEntry('#/flowers/phases/fixed?contrast=C-D'), '#/flowers/phases/fixed?contrast=C-D');
 assert.equal(demoEntry('#/',true),'#/');
});
test('Evidence Table accounting changes population, totals and membership together',async()=>{
 const {outcomeProjection}=await import('../src/demo-experience/state');
 const audit=validateContactDetails(detailFixture()).tomato.audit!;
 const all=outcomeProjection(audit,new URLSearchParams());
 assert.deepEqual(all.counts,[119,14,2,3]); assert.equal(all.population,138);
 assert.equal(all.compact,133);assert.equal(all.qwen,121);
 const pv=outcomeProjection(audit,new URLSearchParams('source=PlantVillage&outcome=qwen-only'));
 assert.deepEqual(pv.counts,[107,11,0,1]);assert.equal(pv.population,119);assert.equal(pv.selected.length,0);
 const seg=outcomeProjection(audit,new URLSearchParams('source=PlantSeg'));
 assert.deepEqual(seg.counts,[12,3,2,2]);assert.equal(seg.population,19);
});
test('Signature reveal resets every lens and selects both exact losses, changes show all16',async()=>{
 const {lossesPath,outcomeProjection}=await import('../src/demo-experience/state');
 const {resolveRoute}=await import('../src/navigation');
 const audit=validateContactDetails(detailFixture()).tomato.audit!;
 const route=resolveRoute(lossesPath());
 const result=outcomeProjection(audit,route.query);
 assert.equal(result.source,'all');assert.deepEqual(result.selected.map(r=>r.alias),['T013','T017']);
 assert.deepEqual(result.selected.map(r=>r.id),['plantseg-tomato_leaf_mold_46','plantseg-tomato_leaf_mold_google_0017']);
 assert.equal(outcomeProjection(audit,new URLSearchParams('records=changes')).selected.length,16);
});
test('Paired board displays authenticated records, absent-photo wording and no invented images',async()=>{
 const {OutcomeBoard}=await import('../src/demo-experience/OutcomeBoard');
 const html=renderToStaticMarkup(createElement(OutcomeBoard,{route:'/tomato/chapters/application-comparison/outcomes',query:new URLSearchParams('outcome=qwen-only&view=ledger&inspect=open&record=plantseg-tomato_leaf_mold_46'),navigate:()=>{},onReceipt:()=>{},details:validateContactDetails(detailFixture()),reviewData:null}));
 for(const text of ['Compare the cases.','T013','T017','Original photograph not included','Show where it lost','138','133'])assert.ok(html.includes(text),text);
 assert.ok(!html.includes('<img'));assert.ok(!html.includes('attention map'));
});
test('Studio shell visibly connects the workspaces, depth and finish without a legacy chapter sidebar',async()=>{
 const {EvidenceTableShell}=await import('../src/demo-experience/Shell');
 const html=renderToStaticMarkup(createElement(EvidenceTableShell,{path:'/tomato/live',navigate:()=>{},children:'Main object'}));
 for(const text of ['LeafLab','Research Studio','Tomato application','Flowers laboratory','Research','Evidence','Finish demo','Present'])assert.ok(html.includes(text),text);
 for(const path of ['#/tomato/live','#/flowers','#/research'])assert.ok(html.includes(path),path);
 assert.ok(!html.includes('study-contents'));assert.ok(html.includes('Main object'));
});
