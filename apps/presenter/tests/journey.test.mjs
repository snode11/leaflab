import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const path=new URL('../journey.mjs',import.meta.url);
async function journey(){
  assert.ok(fs.existsSync(path),'The connected journey module is not implemented');
  return import(path);
}

test('Tomato opens first and the branch stop stays locked before a current pair',async()=>{
  const {renderJourneyTabs}=await journey();
  const html=renderJourneyTabs({task:'tomato',branchOpen:false,canPullApart:false});
  assert.equal((html.match(/role="tab"/g)||[]).length,3);
  assert.match(html,/data-journey-step="tomato"[^>]*aria-selected="true"/);
  assert.match(html,/data-journey-step="branches"[^>]*disabled/);
  assert.match(html,/Compare a Flowers photograph first/);
});

test('Pull apart is the sole current stop when a measured branch is open',async()=>{
  const {renderJourneyTabs}=await journey();
  const html=renderJourneyTabs({task:'flowers',branchOpen:true,canPullApart:true});
  assert.equal((html.match(/aria-selected="true"/g)||[]).length,1);
  assert.match(html,/data-journey-step="branches"[^>]*aria-selected="true"/);
  assert.doesNotMatch(html,/data-journey-step="branches"[^>]*disabled/);
});

test('keyboard navigation skips a locked branch and enables it after comparison',async()=>{
  const {nextJourneyStep}=await journey();
  assert.equal(nextJourneyStep('tomato','End',false),'flowers');
  assert.equal(nextJourneyStep('flowers','ArrowRight',false),'tomato');
  assert.equal(nextJourneyStep('flowers','ArrowRight',true),'branches');
  assert.equal(nextJourneyStep('branches','Home',true),'tomato');
  assert.equal(nextJourneyStep('branches','ArrowLeft',true),'flowers');
});

test('only a completed Tomato crop offers an explicitly labelled mode-preserving handoff',async()=>{
  const {renderJourneyHandoff}=await journey();
  assert.equal(renderJourneyHandoff({task:'tomato',completed:false,replay:true}),'');
  const saved=renderJourneyHandoff({task:'tomato',completed:true,replay:true});
  assert.match(saved,/data-action="journey-flowers"/);
  assert.match(saved,/Saved replay/);
  assert.match(saved,/different input/);
  assert.match(saved,/same photograph/);
  const native=renderJourneyHandoff({task:'tomato',completed:true,replay:false});
  assert.match(native,/Local controls/);
  assert.doesNotMatch(native,/Saved replay/);
  assert.doesNotMatch(saved+native,/teacher runs|accuracy|confidence|diagnos/i);
});

test('late receipt entry transfers focus only while the loading workspace still owns it',async()=>{
  const {shouldFocusBranchEntry}=await journey();
  assert.equal(typeof shouldFocusBranchEntry,'function','The delayed-load focus guard is missing');
  assert.equal(shouldFocusBranchEntry(true,'workspace',false),true);
  assert.equal(shouldFocusBranchEntry(true,'another-control',false),false);
  assert.equal(shouldFocusBranchEntry(true,'workspace',true),false);
  assert.equal(shouldFocusBranchEntry(false,'workspace',false),false);
});

test('receipt headings distinguish pending, missing and failed reads',async()=>{
  const {branchReceiptTitle}=await journey();
  assert.equal(typeof branchReceiptTitle,'function','The truthful receipt heading policy is missing');
  assert.match(branchReceiptTitle({loading:true}),/Reading/);
  assert.doesNotMatch(branchReceiptTitle({loading:true}),/unavailable/);
  assert.match(branchReceiptTitle({unavailableKind:'missing-receipt'}),/not included/);
  assert.match(branchReceiptTitle({unavailableKind:'read-failed'}),/could not/);
});
