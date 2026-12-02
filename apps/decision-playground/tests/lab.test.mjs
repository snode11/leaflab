import test from 'node:test';
import * as shortcuts from '../lab.mjs';
import assert from 'node:assert/strict';
import * as lab from '../lab.mjs';

const prob = (a,b) => [a,b,...Array(100).fill(0)];
const model = (o,d) => ({branches:{overview_probabilities:o,detail_probabilities:d},prediction:{probabilities:o.map((v,i)=>(v+d[i])/2)}});

test('mix is precise normalized arithmetic with unchanged endpoints',()=>{
  assert.equal(typeof lab.mix,'function');
  const a=prob(.8,.2),b=prob(.2,.8);
  assert.deepEqual(lab.mix(a,b,1),a); assert.deepEqual(lab.mix(a,b,0),b);
  const mix=lab.mix(a,b,.25); assert.ok(Math.abs(mix[0]-.35)<1e-14);
  assert.ok(Math.abs(mix.reduce((x,y)=>x+y,0)-1)<1e-14);
  assert.notEqual(mix,a); assert.equal(a[0],.8);
});
test('missing, malformed and unnormalized vectors refuse rather than make scores',()=>{
  assert.equal(typeof lab.mix,'function');
  for(const value of [[],prob(NaN,0),prob(-.1,1.1),prob(.2,.2)]) assert.throws(()=>lab.mix(value,prob(.5,.5),.5));
  for(const weight of [-.1,1.1,NaN,'0.5',null]) assert.throws(()=>lab.mix(prob(.5,.5),prob(.5,.5),weight));
});
test('ranking has stable class identities and deterministic ties',()=>{
  assert.equal(typeof lab.rank,'function');
  const order=lab.rank(prob(.5,.5)); assert.equal(order[0].id,0); assert.equal(order[1].id,1);
  assert.equal(order.length,102); assert.equal(new Set(order.map(x=>x.id)).size,102);
});
test('upper envelope returns winner regions only, not every pairwise crossing',()=>{
  assert.equal(typeof lab.winnerRegions,'function');
  const d=[.6,.3,.1,...Array(99).fill(0)],o=[.1,.3,.6,...Array(99).fill(0)];
  const regions=lab.winnerRegions(o,d);
  assert.equal(regions.length,2); assert.deepEqual(regions.map(r=>r.id),[0,2]);
  assert.ok(Math.abs(regions[0].end-.5)<1e-12);
  assert.equal(regions[0].start,0); assert.equal(regions[1].end,1);
});
test('all interior winners agree with independent sampled direct calculation',()=>{
  const normalize=a=>a.map(v=>v/a.reduce((x,y)=>x+y,0));
  const o=normalize(Array.from({length:102},(_,i)=>(i*23%103)+1));
  const d=normalize(Array.from({length:102},(_,i)=>(i*79%101)+1));
  for(const region of lab.winnerRegions(o,d)) {
    const w=(region.start+region.end)/2;
    const values=o.map((v,i)=>w*v+(1-w)*d[i]);
    assert.equal(values.indexOf(Math.max(...values)),region.id);
  }
});
test('next turn goes across an actual leading-class boundary, in either direction',()=>{
  assert.equal(typeof lab.nextTurn,'function');
  const o=prob(.8,.2),d=prob(.2,.8);
  const right=lab.nextTurn(o,d,.2,1); assert.ok(right.weight>.5); assert.ok(right.weight<.501);
  assert.equal(right.from,1); assert.equal(right.to,0); assert.ok(Math.abs(right.boundary-.5)<1e-12);
  const left=lab.nextTurn(o,d,.8,-1); assert.ok(left.weight<.5); assert.equal(left.to,1);
  assert.equal(lab.nextTurn(o,d,.8,1),null);
});
test('stable and tied outputs report no invented turn',()=>{
  assert.equal(lab.nextTurn(prob(.8,.2),prob(.6,.4),.5,1),null);
  assert.equal(lab.nextTurn(prob(.5,.5),prob(.5,.5),.5,-1),null);
});
test('frozen half mix uses the exact recorded vector; custom mix is separate',()=>{
  assert.equal(typeof lab.output,'function');
  const m=model(prob(.8,.2),prob(.2,.8));
  const frozen=lab.output(m,.5),scenario=lab.output(m,.4);
  assert.equal(frozen.mode,'recorded'); assert.deepEqual(frozen.values,m.prediction.probabilities);
  assert.equal(scenario.mode,'counterfactual'); assert.notDeepEqual(scenario.values,m.prediction.probabilities);
  m.prediction.probabilities=prob(.7,.3); assert.throws(()=>lab.output(m,.5));
});
test('crop geometry is the actual whole plus overlapping3x3 recipe',()=>{
  assert.equal(typeof lab.captureBounds,'function');
  const boxes=lab.captureBounds(667,500); assert.equal(boxes.length,10);
  assert.deepEqual(boxes[0],[0,0,667,500]); assert.deepEqual(boxes[1],[0,0,334,250]);
  assert.deepEqual(boxes[9],[333,250,667,500]);
  assert.throws(()=>lab.captureBounds(0,500));
});
test('observation/export binds identity and distinguishes a scenario from an execution',()=>{
  assert.equal(typeof lab.observation,'function');
  const context={id:'flowers-74',reference:{class_id:0},inputSha256:'a'.repeat(64),receiptSha256:'b'.repeat(64),requestId:'c'.repeat(32),models:{A:model(prob(.8,.2),prob(.2,.8)),B:model(prob(.9,.1),prob(.7,.3))}};
  const saved=lab.observation(context,.25,2);
  assert.equal(saved.mode,'counterfactual'); assert.equal(saved.native_execution,false);
  assert.equal(saved.case_id,'flowers-74'); assert.equal(saved.selected_capture,2);
  assert.equal(saved.receipt_sha256,'b'.repeat(64)); assert.equal(saved.models.A.winner,1);
  assert.equal(saved.models.B.winner,0); assert.equal(saved.models.A.values.length,102);
});
test('geometry point mapping follows the same original coordinates',()=>{
  assert.equal(typeof lab.normalizedBounds,'function');
  assert.deepEqual(lab.normalizedBounds([0,0,334,250],667,500),{left:0,top:0,width:334/667,height:.5});
});
test('Escape belongs only to the active bench, never an open Studio or evidence dialog',()=>{
 assert.equal(typeof shortcuts.ownsBenchEscape,'function');
 assert.equal(shortcuts.ownsBenchEscape('Escape',true,false),true);
 assert.equal(shortcuts.ownsBenchEscape('Escape',true,true),false);
 assert.equal(shortcuts.ownsBenchEscape('Escape',false,false),false);
 assert.equal(shortcuts.ownsBenchEscape('Enter',true,false),false);
});
