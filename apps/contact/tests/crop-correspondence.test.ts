import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import type {ExperimentResult} from '../src/experiment-studio/session';
async function module_(){assert.ok(existsSync(new URL('../src/claim-test/crop-correspondence.ts',import.meta.url)),'recorded crop-to-pixel trace is missing');return import('../src/claim-test/crop-correspondence');}
test('crop correspondence uses exact region on original and actual contained returned pixels',async()=>{
 const {recordedCropFlight}=await module_();
 const result={region:[180,180,440,400],original:{width:828,height:500},input:{width:260,height:220}} as ExperimentResult;
 // Original drawn at half scale. Returned img has a 300x110 object-fit:contain
 // box: real pixels occupy 130x110, centred with 85px side letterboxing.
 const flight=recordedCropFlight(result,{left:10,top:20,width:414,height:250},{left:600,top:350,width:300,height:110});
 assert.deepEqual(flight,{left:685,top:350,width:130,height:110,translateX:-585,translateY:-240,scaleX:1,scaleY:1});
});
test('absent source/target dimensions never invent a crop trace',async()=>{
 const {recordedCropFlight}=await module_(),result={region:[0,0,20,10],original:{width:20,height:10},input:{width:20,height:10}} as ExperimentResult;
 assert.equal(recordedCropFlight(result,{left:0,top:0,width:0,height:10},{left:20,top:20,width:20,height:10}),undefined);
});
test('crop and capture flights are source-bound, once per view unless explicitly replayed, cancellable and reduced-motion safe',async()=>{
 await module_();
 for(const file of ['crop-correspondence.ts','input-inspector-motion.ts']){
  const source=readFileSync(new URL('../src/claim-test/'+file,import.meta.url),'utf8');
  for(const contract of ['playPixelTrace','VisualEffectCoordinator'])assert.ok(source.includes(contract),file+' '+contract);
  assert.doesNotMatch(source,/fetch\(|\/api\/|\.run\(|setInterval|setTimeout/);
 }
 const shared=readFileSync(new URL('../src/claim-test/input-inspector-motion.ts',import.meta.url),'utf8');
 for(const contract of ['claimMotion','prefers-reduced-motion','visibilitychange','resize'])assert.ok(shared.includes(contract),'shared pixel trace '+contract);
 assert.match(shared,/ghost\.remove\(\)/,'both source paths use the same cancellable copy cleanup');
});
