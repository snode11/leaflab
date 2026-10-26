import test from 'node:test';
import assert from 'node:assert/strict';
import {ResultPresentationStore} from '../src/result-effects/presentation';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {ResultPresentationProvider} from '../src/result-effects/context';
import {SourceReader} from '../src/walk/SourceReader';
const path='/flowers/records/study%3Aflowers_fixed?contrast=c-d';
const first='docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md',other='docs/research/FLOWERS102_FINAL_TEST_METHODS.md';
async function helpers(){return import('../src/walk/source-selection').catch(()=>({} as any));}
test('a report binding includes receipt and current source identity, without a report payload',async()=>{
 const h=await helpers();assert.equal(typeof h.sourceReportBinding,'function');
 const a=h.sourceReportBinding({sha256:'a'.repeat(64)},'study:flowers_fixed');
 assert.notEqual(a,h.sourceReportBinding({sha256:'b'.repeat(64)},'study:flowers_fixed'));
 assert.notEqual(a,h.sourceReportBinding({sha256:'a'.repeat(64)},'study:flowers_adaptive'));
 assert.ok(a.length<=512);assert.ok(!a.includes('report text'));
});
test('held source report restores the selected allowlisted path and open state',async()=>{
 const h=await helpers();assert.equal(typeof h.captureSourceReportSelection,'function');
 const p=new ResultPresentationStore(),binding=h.sourceReportBinding({sha256:'a'.repeat(64)},'study:flowers_fixed');
 p.selectReference(h.sourceReportPointer(path),binding);p.selectReference(binding,first);p.setPanel(binding,'reports',true);
 const held=h.captureSourceReportSelection(p,path);assert.equal(held.sourceReport.reportPath,first);
 p.selectReference(binding,other);p.setPanel(binding,'reports',false);
 assert.equal(h.restoreSourceReportSelection(p,held),true);
 assert.equal(p.getSnapshot().references[binding],first);assert.equal(p.isPanelOpen(binding,'reports'),true);
 assert.ok(!JSON.stringify(held).includes('data_base64'));
 assert.deepEqual(h.captureSourceReportSelection(p,'/tomato/live'),{});
});
test('changed source or a nonallowlisted report refuses restoration without another write',async()=>{
 const h=await helpers();assert.equal(typeof h.restoreSourceReportSelection,'function');
 const p=new ResultPresentationStore(),binding=h.sourceReportBinding({sha256:'a'.repeat(64)},'study:flowers_fixed');
 p.selectReference(h.sourceReportPointer(path),binding);p.selectReference(binding,first);
 const held=h.captureSourceReportSelection(p,path);
 p.selectReference(h.sourceReportPointer(path),h.sourceReportBinding({sha256:'b'.repeat(64)},'study:flowers_fixed'));
 const before=JSON.stringify(p.getSnapshot());assert.equal(h.restoreSourceReportSelection(p,held),false);assert.equal(JSON.stringify(p.getSnapshot()),before);
 p.selectReference(h.sourceReportPointer(path),binding);
 const invalid={sourceReport:{...held.sourceReport,reportPath:'/private/not-allowlisted'}};
 const original=JSON.stringify(p.getSnapshot());assert.equal(h.restoreSourceReportSelection(p,invalid),false);assert.equal(JSON.stringify(p.getSnapshot()),original);
});
test('the reader paints its held report choice and disclosure instead of the first matching report',async()=>{
 const h=await helpers(),p=new ResultPresentationStore(),source={sha256:'a'.repeat(64)};
 const binding=h.sourceReportBinding(source,'study:flowers_fixed');
 p.selectReference(binding,other);p.setPanel(binding,'reports',true);
 const page=html(<ResultPresentationProvider store={p}><SourceReader source={source} receiptId="study:flowers_fixed"/></ResultPresentationProvider>);
 assert.ok(page.includes('value="'+other+'" selected=""'));
 assert.match(page,/<details[^>]*open=""/);
});
