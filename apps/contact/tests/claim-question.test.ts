import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {ClaimTurnStore} from '../src/claim-test/turn';
import {ResultPresentationStore} from '../src/result-effects/presentation';
import {captureQuestionHold} from '../src/demo-experience/state';
import type {ExperimentResult} from '../src/experiment-studio/session';

const file=new URL('../src/claim-test/question-selection.ts',import.meta.url),ref='a'.repeat(64)+':'+'b'.repeat(32)+':'+'c'.repeat(32)+':'+'d'.repeat(64);
async function helper(){assert.ok(existsSync(file),'Saved Claim Test held selection is not implemented.');return import(file.href);}
function fixture(h:any){const claims=new ClaimTurnStore(),presentation=new ResultPresentationStore(),turn=claims.select('E02','crop');claims.setExpectation(turn.id,'different');claims.reveal(turn.id,ref);claims.setView(turn.id,7);presentation.selectReference('saved-trial:'+turn.id+':'+ref,'b'.repeat(32));
 // Generated reference-only page-boundary fixture, not scientific evidence.
 const result={request_id:'b'.repeat(32),input:{sha256:'e'.repeat(64)},demo_result:{model:{checkpoint_sha256:'f'.repeat(64)}}} as ExperimentResult;
 assert.equal(typeof h.publishClaimInspectorReference,'function');h.publishClaimInspectorReference(presentation,claims.get(turn.id)!,result);
 return {claims,presentation,turn,result,path:'/tomato/claim-test?case=E02&comparison=crop&turn='+turn.id};}
test('Q&A captures only exact Claim Turn and display references, never a scientific payload',async()=>{
 const h=await helper(),f=fixture(h),selection=h.captureClaimQuestionSelection(f.claims,f.presentation,f.path);
 assert.equal(selection.claim?.turnId,f.turn.id);assert.equal(selection.claim?.viewIndex,7);assert.equal(selection.claim?.inputReference,'b'.repeat(32));assert.equal(selection.claim?.sourceRef,ref);
 assert.deepEqual(h.captureClaimQuestionSelection(f.claims,f.presentation,'/flowers/phases/fixed'),{});
 const hold=captureQuestionHold(undefined,{path:f.path,position:{top:33},frames:[],callers:{flowersTeaching:'a',adaptiveTeaching:'a',bridgeAdaptive:'a',depthActive:false},label:'Saved region',...selection});assert.deepEqual(hold.claim,selection.claim);assert.doesNotMatch(JSON.stringify(hold),/data_base64|probabilities|job_status/);
});
test('rejoining restores the exact held turn, selected capture and original-input reference',async()=>{
 const h=await helper(),f=fixture(h),hold=h.captureClaimQuestionSelection(f.claims,f.presentation,f.path);f.claims.setView(f.turn.id,2);f.presentation.selectReference('saved-trial:'+f.turn.id+':'+ref,'c'.repeat(32));f.claims.select('E01','crop');
 assert.equal(h.restoreClaimQuestionSelection(f.claims,f.presentation,hold),true);assert.equal(f.claims.getSnapshot().activeId,f.turn.id);assert.equal(f.claims.get(f.turn.id)?.viewIndex,7);assert.equal(f.presentation.getSnapshot().references['saved-trial:'+f.turn.id+':'+ref],'b'.repeat(32));
});
test('missing, mismatching and restarted held turns fail without borrowing another source',async()=>{
 const h=await helper(),f=fixture(h),hold=h.captureClaimQuestionSelection(f.claims,f.presentation,f.path),snapshot=f.claims.getSnapshot();assert.equal(h.restoreClaimQuestionSelection(f.claims,f.presentation,{claim:{...hold.claim,sourceRef:ref.replace(/^a/,'f')}}),false);assert.equal(f.claims.getSnapshot(),snapshot);f.claims.clear();f.claims.select('E01','crop');const after=f.claims.getSnapshot();assert.equal(h.restoreClaimQuestionSelection(f.claims,f.presentation,hold),false);assert.equal(f.claims.getSnapshot(),after);
});
test('restoring a held expectation cannot erase the fact that it was revised after reveal',async()=>{
 const h=await helper(),f=fixture(h),hold=h.captureClaimQuestionSelection(f.claims,f.presentation,f.path);f.claims.setExpectation(f.turn.id,'same');assert.equal(h.restoreClaimQuestionSelection(f.claims,f.presentation,hold),true);assert.equal(f.claims.get(f.turn.id)?.expectation,'different');assert.equal(f.claims.get(f.turn.id)?.revisedAfterReveal,true);
});
test('opening choice and predict preference survive an exact Q&A hold without result payloads',async()=>{
 const h=await helper(),claims=new ClaimTurnStore(),presentation=new ResultPresentationStore();
 presentation.selectReference('tomato-opening:case','E01');presentation.selectReference('tomato-opening:predict','predict');
 const hold=h.captureClaimQuestionSelection(claims,presentation,'/tomato/live');
 assert.deepEqual(hold,{claim:{kind:'opening',caseId:'E01',predictFirst:true}});
 presentation.selectReference('tomato-opening:case','E02');presentation.selectReference('tomato-opening:predict','direct');
 assert.equal(h.restoreClaimQuestionSelection(claims,presentation,hold),true);
 assert.equal(presentation.getSnapshot().references['tomato-opening:case'],'E01');assert.equal(presentation.getSnapshot().references['tomato-opening:predict'],'predict');
 assert.equal(claims.getSnapshot().turns.length,0);
});
test('Q&A holds the exact page-published inspector and restores branch independently from capture',async()=>{
 const h=await helper(),f=fixture(h),binding='input-inspector:'+f.result.request_id+':'+f.result.input.sha256+':'+f.result.demo_result.model.checkpoint_sha256;
 f.presentation.selectReference(binding,'overview');
 const hold=h.captureClaimQuestionSelection(f.claims,f.presentation,f.path);
 assert.equal(hold.claim.inspectorBinding,binding);assert.equal(hold.claim.branch,'overview');
 f.presentation.selectReference(binding,'detail');f.claims.setView(f.turn.id,9);
 assert.equal(h.restoreClaimQuestionSelection(f.claims,f.presentation,hold),true);
 assert.equal(f.presentation.getSnapshot().references[binding],'overview');assert.equal(f.claims.get(f.turn.id)?.viewIndex,7);
 assert.doesNotMatch(JSON.stringify(hold),/probabilities|data_base64/);
});
test('missing or mismatched page-published inspector refuses before changing a held selection',async()=>{
 const h=await helper(),f=fixture(h),hold=h.captureClaimQuestionSelection(f.claims,f.presentation,f.path),before=f.claims.getSnapshot();
 assert.equal(h.restoreClaimQuestionSelection(f.claims,f.presentation,{claim:{...hold.claim,inspectorBinding:hold.claim.inspectorBinding.replace(/f$/,'e')}}),false);
 assert.equal(f.claims.getSnapshot(),before);
 f.presentation.clear();const unavailable=h.captureClaimQuestionSelection(f.claims,f.presentation,f.path);
 assert.equal(unavailable.claim.inspectorMissing,true);assert.equal(h.restoreClaimQuestionSelection(f.claims,f.presentation,unavailable),false);
});
