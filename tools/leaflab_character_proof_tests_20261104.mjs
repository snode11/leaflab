import test from 'node:test';
import assert from 'node:assert/strict';
const c=await import('./leaflab_character_proof_contract_20261104.mjs').catch(()=>null);
test('exactly four mapped source pages remain in speaking order',()=>assert.deepEqual(c?.SOURCE_PAGES,[1,14,23,32]));
test('the approved source identity is locked',()=>assert.equal(c?.SOURCE_SHA,'6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b'));
test('candidate remains in the authorized private workspace',()=>{
 assert.equal(c?.BUILD,'/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.character-proof-20261104.4CrpKa');
 assert.doesNotMatch(c?.OUTPUT??'',/\/Downloads\//);
});
test('source canvas and reference fonts stay exact',()=>{
 assert.deepEqual(c?.CANVAS,[12192000,6858000]);
 assert.deepEqual(c?.FONTS,['Instrument Serif','Instrument Sans']);
});
test('the headline values and conditional interval keep exact display precision',()=>assert.deepEqual(c?.RESULT,{a:'86.82%',b:'91.21%',gain:'+4.40',interval:'+3.6805 to +5.1030',level:'98.75%',photos:'6,149',classes:'102',seeds:'3'}));
test('both enlarged pairs connect a training target to the same-view student logits',()=>assert.deepEqual(c?.CONNECTIONS,[['overview-photo-anchor','overview-student'],['overview-teacher','overview-student'],['detail-photo-anchor','detail-student'],['detail-teacher','detail-student']]));
test('all ten actual student inputs remain available in the contact sheet',()=>{
 assert.equal(c?.STUDENT_VIEWS?.length,10);
 assert.equal(c?.STUDENT_VIEWS?.[0],'Historical_Flower_Overview.png');
 assert.equal(c?.STUDENT_VIEWS?.[9],'Historical_Detail_09.png');
});
test('speaker-note text is passed through without whitespace changes',()=>{
 const s='Say:\n  exact source  \n\nSources (not spoken):\nOriginal source\n';
 assert.equal(c?.preserveNote?.(s),s);
});
