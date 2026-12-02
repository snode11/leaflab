import test from 'node:test';
import assert from 'node:assert/strict';
let C=null;
try{C=await import('./leaflab_botanical_polish_contract_20261104.mjs');}catch(e){if(e.code!=='ERR_MODULE_NOT_FOUND')throw e;}
function contract(){assert.ok(C,'the focused refinement contract is not implemented yet');return C;}
test('the released original is the sole source',()=>{
 const c=contract();assert.equal(c.SOURCE,'/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx');
 assert.equal(c.SOURCE_SHA,'6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b');
});
test('the full source canvas and page count remain exact',()=>{
 const c=contract();assert.equal(c.PAGE_COUNT,32);assert.deepEqual(c.CANVAS,[12192000,6858000]);
});
test('the refinement remains private and additive',()=>{
 const c=contract();assert.ok(c.BUILD.endsWith('/.botanical-polish-20261104.WeDFT8'));assert.ok(c.OUTPUT.startsWith(c.BUILD+'/output/'));assert.notEqual(c.OUTPUT,c.SOURCE);
});
test('only the approved ten content pages may change',()=>assert.deepEqual(contract().CHANGED_PAGES,[1,4,5,6,13,14,15,24,30,32]));
test('evidence tables and chart workbooks are declared',()=>{
 const c=contract();assert.deepEqual(c.TABLE_PAGES,[18,19,20,21,24,26,29,31]);assert.deepEqual(c.CHART_PAGES,[24,25,28]);
});
test('the bound method inputs and authorized saved demo pair are explicit',()=>{
 const c=contract();assert.deepEqual(c.METHOD_PAGES,[4,5,6,13,14,15]);assert.ok(c.PHOTO_PAGES.includes(30));assert.ok(!c.BYTE_IDENTICAL_PAGES.includes(30));assert.deepEqual(c.DECORATION_PAGES,[]);
});
test('the original three-figure result page cannot be restyled',()=>{
 const c=contract();assert.ok(c.BYTE_IDENTICAL_PAGES.includes(23));assert.ok(!c.CHANGED_PAGES.includes(23));
});
test('selected examples always disclose exposure and uncalibrated score scope',()=>{
 const c=contract();assert.match(c.SELECTED_QUALIFIER,/Selected demonstration/);assert.match(c.SELECTED_QUALIFIER,/training reference/);assert.match(c.SELECTED_QUALIFIER,/uncalibrated/);assert.match(c.SELECTED_QUALIFIER,/not test accuracy/);
});
