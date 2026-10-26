import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {ClaimTurnStore} from '../src/claim-test/turn';

const source='a'.repeat(64)+':'+'b'.repeat(32)+':'+'c'.repeat(32)+':'+'d'.repeat(64);
test('direct saved reveal never invents an audience expectation',()=>{
 const store=new ClaimTurnStore(),turn=store.select('E02','crop');
 assert.equal((turn as any).participation,'not-requested');
 store.reveal(turn.id,source);
 assert.equal(store.get(turn.id)?.expectation,undefined);
 assert.equal((store.get(turn.id) as any).participation,'not-requested');
 assert.equal(store.get(turn.id)?.revisedAfterReveal,false);
 assert.equal(store.exportSummary().scientific_record,false);
});
test('predict-first awaits an answer or explicit skip, with Not sure distinct from skipped',()=>{
 const store=new ClaimTurnStore(),turn=store.select('E01','crop');
 assert.equal(typeof (store as any).requestPrediction,'function');
 (store as any).requestPrediction(turn.id);
 assert.equal((store.get(turn.id) as any).participation,'awaiting');
 assert.throws(()=>store.reveal(turn.id,source));
 store.setExpectation(turn.id,'unsure');store.reveal(turn.id,source);
 assert.equal((store.get(turn.id) as any).participation,'answered');
 assert.equal(store.get(turn.id)?.expectation,'unsure');
 const other=store.select('E02','crop');(store as any).requestPrediction(other.id);(store as any).skipPrediction(other.id);store.reveal(other.id,source);
 assert.equal((store.get(other.id) as any).participation,'skipped');
 assert.equal(store.get(other.id)?.expectation,undefined);
});
test('a revealed direct turn cannot become an advance prediction on re-entry',()=>{
 const store=new ClaimTurnStore(),turn=store.select('E02','crop');
 assert.equal(typeof (store as any).requestPrediction,'function');store.reveal(turn.id,source);
 const before=store.getSnapshot();(store as any).requestPrediction(turn.id);assert.equal(store.getSnapshot(),before);
 store.setExpectation(turn.id,'same');assert.equal(store.get(turn.id)?.revisedAfterReveal,true);
 assert.equal((store.get(turn.id) as any).participation,'answered');
 const out=store.exportSummary();assert.equal((out.turns[0] as any).participation,'answered');assert.equal(out.turns[0].revisedAfterReveal,true);
});
test('all four participation states are explicit presentation-only summary metadata',()=>{
 const store=new ClaimTurnStore();
 assert.equal(typeof (store as any).skipPrediction,'function');
 const turns=[store.select('E01','crop'),store.select('E02','crop'),store.select('E02','earlier-crop'),store.select('E02','identity-control')];
 (store as any).requestPrediction(turns[1].id);store.setExpectation(turns[2].id,'different');(store as any).skipPrediction(turns[3].id);
 assert.deepEqual(store.exportSummary().turns.map((t:any)=>t.participation),['not-requested','awaiting','answered','skipped']);
 assert.doesNotMatch(JSON.stringify(store.exportSummary()),/data_base64|probabilities|checkpoint/);
});
async function selectors(){assert.ok(existsSync(new URL('../src/claim-test/selectors.ts',import.meta.url)),'saved presentation selectors are missing');return import('../src/claim-test/selectors');}
test('Compare/Explain and predict-first are strict presentation selectors, not source authority',async()=>{
 const s=await selectors();
 assert.deepEqual(s.savedTrialSelection(new URLSearchParams()),{caseId:'E02',comparisonId:'crop',panel:'compare',predictFirst:false});
 const q=new URLSearchParams('case=E01&comparison=crop&turn=ct-9&panel=explain&predict=1');
 assert.deepEqual(s.savedTrialSelection(q),{caseId:'E01',comparisonId:'crop',turnId:'ct-9',panel:'explain',predictFirst:true});
 for(const bad of ['panel=other','predict=0','predict=true','case=E01&comparison=identity-control','turn=unknown'])assert.throws(()=>s.savedTrialSelection(new URLSearchParams(bad)));
 assert.equal(s.savedTrialPath({...s.savedTrialSelection(q),panel:'compare'}),'/tomato/claim-test?case=E01&comparison=crop&turn=ct-9&panel=compare&predict=1');
});
test('public diagnostic return preserves its real saved caller, with an honest direct-entry fallback',async()=>{
 const s=await selectors();
 for(const caller of ['/tomato/claim-test?case=E01&comparison=crop&turn=ct-4&panel=explain','/tomato/claim-test?case=E02&comparison=identity-control&turn=ct-3&panel=compare'])assert.deepEqual(s.savedTrialReturn(caller),{path:caller,label:'Return to this saved trial',restore:true});
 for(const caller of [undefined,'/flowers/phases/fixed','https://other.example','/tomato/claim-test?case=E03'])assert.deepEqual(s.savedTrialReturn(caller),{path:'/tomato/claim-test?case=E02&comparison=crop&panel=compare',label:'Open E02 saved crop',restore:false});
});
