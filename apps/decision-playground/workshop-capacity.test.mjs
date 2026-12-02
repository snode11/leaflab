import test from 'node:test';
import assert from 'node:assert/strict';
import {canRunInputs,unlimitedRuns,capacityLabel} from './workshop-capacity.mjs';
import {planAvailability} from './workshop-model.mjs';

const local={run_policy:'local_unlimited',limit:null,remaining:null,used:160,rows:[],ready:{ready:true}};
test('no-cap permission is explicit, with readable text and retained usage counts',()=>{
 assert.equal(unlimitedRuns(local),true);
 assert.equal(canRunInputs(local,11),true);
 assert.match(capacityLabel(local),/no cumulative run cap/i);
 assert.equal(local.used,160);
 for(const value of [{remaining:null},{...local,limit:160},{...local,run_policy:'other'}])assert.equal(canRunInputs(value,1),false);
 for(const cost of [-1,NaN,Infinity,1.5])assert.equal(canRunInputs(local,cost),false);
 assert.equal(canRunInputs({remaining:2},2),true);assert.equal(canRunInputs({remaining:2},3),false);
});
test('legacy workbench plans share no-cap admission but retain readiness requirements',()=>{
 const requests=[{case_id:'generated',kind:'control',bounds:null}];
 assert.equal(planAvailability(requests,local).allowed,true);
 assert.equal(planAvailability(requests,{...local,ready:{ready:false}}).allowed,false);
});
