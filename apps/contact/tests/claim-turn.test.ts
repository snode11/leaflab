import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';

const file=new URL('../src/claim-test/turn.ts',import.meta.url);
const binding='a'.repeat(64)+':'+ 'b'.repeat(32)+':'+ 'c'.repeat(32)+':'+ 'd'.repeat(64);
async function store(){
 assert.ok(existsSync(file),'The presentation-only Claim Turn owner has not been implemented.');
 const module=await import(file.href);return new module.ClaimTurnStore();
}

test('Claim Turn starts empty and owns only bounded presentation state',async()=>{
 const s=await store();assert.deepEqual(s.getSnapshot(),{turns:[],revision:0});
 const turn=s.select('E02','crop');assert.equal(turn.id,'ct-1');assert.equal(turn.revealed,false);assert.equal(turn.viewIndex,0);
 assert.equal(s.getSnapshot().activeId,turn.id);assert.equal(s.get(turn.id),turn);
});
test('only the known case and comparison combinations can be selected',async()=>{
 const s=await store();for(const [c,v] of [['E03','crop'],['E01','identity-control'],['E02','new-run'],['E01','earlier-crop']])assert.throws(()=>s.select(c,v));
 assert.equal(s.getSnapshot().turns.length,0);
});
test('revisiting a case restores the same turn and captured-input selection',async()=>{
 const s=await store(),turn=s.select('E02','crop');s.setExpectation(turn.id,'different');s.reveal(turn.id,binding);s.setView(turn.id,7);
 s.select('E01','crop');const back=s.select('E02','crop',turn.id);assert.equal(back.id,turn.id);assert.equal(back.viewIndex,7);assert.equal(back.expectation,'different');assert.equal(back.revealed,true);
});
test('predict-first reveal requires an answer or skip and every reveal requires exact source',async()=>{
 const s=await store(),t=s.select('E02','crop');s.requestPrediction(t.id);assert.throws(()=>s.reveal(t.id,binding));s.setExpectation(t.id,'unsure');
 for(const invalid of ['',{},'data:image/png;base64,private','https://other.example/result','../private.json'])assert.throws(()=>s.reveal(t.id,invalid));
 const revealed=s.reveal(t.id,binding);assert.equal(revealed.sourceRef,binding);assert.equal(revealed.revealed,true);
});
test('repeated reveal is display-only and changing its source is refused',async()=>{
 const s=await store(),t=s.select('E01','crop');s.setExpectation(t.id,'same');s.reveal(t.id,binding);const snapshot=s.getSnapshot();s.reveal(t.id,binding);assert.equal(s.getSnapshot(),snapshot);
 assert.throws(()=>s.reveal(t.id,binding.replace(/^a/,'e')));assert.equal(s.get(t.id)?.sourceRef,binding);
});
test('editing an expectation after reveal is labelled as revised, never a prescient guess',async()=>{
 const s=await store(),t=s.select('E02','crop');s.setExpectation(t.id,'same');s.reveal(t.id,binding);s.setExpectation(t.id,'different');
 assert.equal(s.get(t.id)?.revisedAfterReveal,true);assert.equal(s.get(t.id)?.expectation,'different');s.setExpectation(t.id,'same');assert.equal(s.get(t.id)?.revisedAfterReveal,true);
});
test('no-op expectation updates do not produce spurious revisions',async()=>{
 const s=await store(),t=s.select('E01','crop');s.setExpectation(t.id,'same');s.reveal(t.id,binding);const snapshot=s.getSnapshot();s.setExpectation(t.id,'same');assert.equal(s.getSnapshot(),snapshot);assert.equal(s.get(t.id)?.revisedAfterReveal,false);
});
test('unknown and mismatching turn URLs cannot borrow another turn',async()=>{
 const s=await store(),t=s.select('E01','crop'),snapshot=s.getSnapshot();assert.throws(()=>s.select('E02','crop',t.id));assert.throws(()=>s.select('E01','crop','ct-99'));assert.equal(s.getSnapshot(),snapshot);
});
test('capture selection is an integer zero through nine on a revealed turn',async()=>{
 const s=await store(),t=s.select('E02','crop');assert.throws(()=>s.setView(t.id,1));s.setExpectation(t.id,'unsure');s.reveal(t.id,binding);
 for(const index of [-1,10,1.2,NaN,Infinity,'2'])assert.throws(()=>s.setView(t.id,index));assert.equal(s.setView(t.id,9).viewIndex,9);
});
test('presentation state is immutable to consumers and limited to four known turns',async()=>{
 const s=await store();for(const [c,v] of [['E01','crop'],['E02','crop'],['E02','earlier-crop'],['E02','identity-control']])s.select(c,v);
 for(let i=0;i<30;i++)s.select('E02','crop');assert.equal(s.getSnapshot().turns.length,4);assert.ok(Object.isFrozen(s.getSnapshot()));assert.ok(Object.isFrozen(s.getSnapshot().turns));assert.ok(Object.isFrozen(s.getSnapshot().turns[0]));
});
test('restart clears only presentation choices and never recycles stale turn IDs',async()=>{
 const s=await store(),t=s.select('E01','crop');s.setExpectation(t.id,'same');s.clear();assert.equal(s.get(t.id),undefined);assert.deepEqual(s.getSnapshot().turns,[]);assert.notEqual(s.select('E01','crop').id,t.id);assert.throws(()=>s.select('E01','crop',t.id));
});
test('summary export is explicitly presentation-only and contains no native payload',async()=>{
 const s=await store(),t=s.select('E02','crop');s.setExpectation(t.id,'different');s.reveal(t.id,binding);const out=s.exportSummary(['observe','fixed']);
 assert.equal(out.schema,'leaflab_claim_turn_summary_v1');assert.equal(out.scientific_record,false);assert.equal(out.new_inference,false);assert.equal(out.turns.length,1);assert.equal(out.turns[0].sourceRef,binding);assert.deepEqual(out.visited,['observe','fixed']);
 const text=JSON.stringify(out);for(const forbidden of ['data_base64','probabilities','job_status','checkpoint','api_key'])assert.equal(text.includes(forbidden),false);
});
test('listeners observe atomic presentation revisions and can unsubscribe',async()=>{
 const s=await store();let calls=0;const stop=s.subscribe(()=>calls++);const t=s.select('E02','crop');s.setExpectation(t.id,'same');assert.equal(calls,2);stop();s.reveal(t.id,binding);assert.equal(calls,2);
});
