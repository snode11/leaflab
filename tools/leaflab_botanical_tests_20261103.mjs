import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const module=await import('./leaflab_botanical_contract_20261103.mjs').catch(()=>null);
test('approved botanical contract exists independently of previous releases',()=>assert.ok(module));
test('all 32 visible pages have the approved real layout assignment',()=>{
  assert.deepEqual(module?.LAYOUTS,[1,2,3,4,4,5,5,5,6,6,5,6,6,6,4,6,6,7,8,8,8,5,9,8,10,10,11,11,8,12,8,13]);
  assert.deepEqual(module?.PROOF_PAGES,[1,5,8,18,23,25,28,30]);
  assert.deepEqual(module?.CANVAS,[12192000,6858000]);
});
test('inputs are immutable and candidate stays private',()=>{
  assert.equal(module?.SOURCE_SHA,'d8aa4370e4c105c09d2140952b0f020cfe4933d6fffefec51b428f1ba67d44d2');
  assert.equal(module?.PROOF_SHA,'4c3002064d0003b6f412108515920c0b0ec7c2f15ecda9e935a68d8ba37a6268');
  assert.equal(module?.TEMPLATE_SHA,'b8867f96f96e8a2a471b2fd1ef9995e80dcd292f68e754f0d806f91f6ee821ed');
  assert.match(module?.BUILD??'',/\/\.botanical-editorial-20261103\./);
  assert.doesNotMatch(module?.CANDIDATE??'',/\/Downloads\//);
});
test('nine windows retain exact half-size offsets and only three receive visible outlines',()=>{
  assert.equal(module?.WINDOWS?.length,9);
  assert.deepEqual(module?.WINDOWS?.map(w=>[w.x,w.y,w.w,w.h]),[0,.25,.5].flatMap(y=>[0,.25,.5].map(x=>[x,y,.5,.5])));
  assert.deepEqual(module?.VISIBLE_WINDOWS,[1,5,9]);
});
test('approved refinements distinguish architecture, saved replay and explicit inference',()=>{
  assert.match(module?.REFINEMENTS?.page18??'',/Same architecture/);
  assert.match(module?.REFINEMENTS?.page18??'',/separately trained/);
  assert.match(module?.REFINEMENTS?.load??'',/exact saved measured response/);
  assert.match(module?.REFINEMENTS?.run??'',/edited image with A17\/B17/);
  assert.match(module?.REFINEMENTS?.closing??'',/Same compact architecture at deployment/);
  assert.equal(module?.REFINEMENTS?.windowsCaption,'3 of 9 windows shown');
});
test('all evidence tables and original expert chart workbooks remain required',()=>{
  assert.deepEqual(module?.TABLE_PAGES,[18,19,20,21,24,26,29,31]);
  assert.deepEqual(module?.ORIGINAL_CHART_PAGES,[25,28]);
  assert.deepEqual(module?.CHART_PAGES,[25,28]);
});
test('original note strings pass through byte-for-byte',()=>{
  const text='Say:\nA keeps its global target.\n\nSources (not spoken):\n  original  \n';
  assert.equal(module?.preserveNote?.(text),text);
});
test('equivalent class outcome columns use the same centered alignment',()=>{
  assert.equal(module?.CLASS_OUTCOME_ALIGN,'center');
});
