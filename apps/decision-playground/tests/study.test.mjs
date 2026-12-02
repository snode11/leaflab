import test from 'node:test';
import assert from 'node:assert/strict';
const api=await import('../study.mjs').catch(()=>({}));
function need(name){assert.equal(typeof api[name],'function',`${name} implements the retained-study operation`);return api[name];}
const fits=[17,29,43];
function fixture(){return {seeds:fits,classes:Array.from({length:102},(_,id)=>{
 const support=id===0?10:id===1?100:2;
 const rows=Object.fromEntries(fits.map((seed,i)=>{
  const a=id===0?[4,6,5][i]:id===1?90:1,b=id===0?[6,5,8][i]:id===1?90:1;
  const corrections=id===0?[3,0,3][i]:id===1?2:0,regressions=id===0?[1,1,0][i]:id===1?2:0;
  const model=correct=>({correct,confusion:Array.from({length:102},(_,to)=>to===id?correct:to===(id+1)%102?support-correct:0)});
  return [seed,{A:model(a),B:model(b),corrections,regressions}];
 }));return {id,support,name:`class ${id}`,fits:rows};})};}

test('macro recall gives classes equal weight rather than pooling their photo counts',()=>{
 const x=need('cohort')(fixture(),[0,1],17);
 assert.equal(x.photos,110);assert.equal(x.decisions,110);assert.equal(x.classCount,2);
 assert.equal(x.macro.A,.65);assert.equal(x.macro.B,.75);assert.ok(Math.abs(x.difference-.1)<1e-12);
 assert.equal(x.correct.A,94);assert.equal(x.correct.B,96);
});
test('three-fit cohort separates unique photos from seed-photo outcomes',()=>{
 const x=need('cohort')(fixture(),[0],'all');
 assert.equal(x.photos,10);assert.equal(x.decisions,30);assert.equal(x.correct.A,15);assert.equal(x.correct.B,19);
 assert.equal(x.corrections,6);assert.equal(x.regressions,2);assert.equal(x.bothCorrect,13);assert.equal(x.bothWrong,9);
 assert.ok(Math.abs(x.macro.A-.5)<1e-12);assert.ok(Math.abs(x.macro.B-19/30)<1e-12);
});
test('empty selection remains empty, never silently returns the favorable complete study',()=>{
 const x=need('cohort')(fixture(),[],'all');
 assert.equal(x.empty,true);assert.equal(x.macro.A,null);assert.equal(x.photos,0);assert.equal(x.decisions,0);
});
test('class duplicates cannot change weighting and unknown fits/classes are refused',()=>{
 const f=need('cohort'),d=fixture();assert.deepEqual(f(d,[0,0,1],17),f(d,[0,1],17));
 assert.throws(()=>f(d,[102],17));assert.throws(()=>f(d,[0],18));assert.throws(()=>f(d,[-1],17));
});
test('confusion destinations preserve mistakes outside the displayed leading destinations',()=>{
 const d=fixture();for(const seed of fits){d.classes[0].fits[seed].A.confusion=[4,2,2,2,...Array(98).fill(0)];d.classes[0].fits[seed].A.correct=4;}
 const x=need('confusions')(d,0,'all',2).A;
 assert.equal(x.total,30);assert.equal(x.correct,12);assert.equal(x.errors,18);assert.equal(x.other,6);
 assert.deepEqual(x.destinations,[{id:1,count:6},{id:2,count:6}]);
});
test('changed-case selection preserves exact photo and seed identities and both harms and gains',()=>{
 const r=[{id:'17:4',reference_class:0,seed:17,outcome:'regression'},{id:'29:4',reference_class:0,seed:29,outcome:'correction'},{id:'17:74',reference_class:1,seed:17,outcome:'correction'}];
 const f=need('changedCases');assert.deepEqual(f(r,[0],17,'all'),[r[0]]);assert.deepEqual(f(r,[0],'all','correction'),[r[1]]);
 assert.deepEqual(f(r,[],'all','all'),[]);assert.throws(()=>f(r,[0],17,'best'));
});
test('a shared wall mix recomputes both exact sources without changing the recorded finals',()=>{
 const f=need('wall');const probabilities=(a,b)=>[a,b,...Array(100).fill(0)];
 const model={branches:{overview_probabilities:probabilities(.9,.1),detail_probabilities:probabilities(.1,.9)},prediction:{probabilities:probabilities(.5,.5)}};
 const contexts=[{id:'one',reference:{class_id:0},models:{A:model,B:model}},{id:'two',reference:{class_id:1},models:{A:model,B:model}}];
 const original=JSON.stringify(contexts),x=f(contexts,1);
 assert.equal(x[0].models.A.winner,0);assert.equal(x[0].models.A.reference_match,true);assert.equal(x[1].models.B.reference_match,false);
 assert.equal(x[1].models.B.mode,'counterfactual');assert.equal(JSON.stringify(contexts),original);
 assert.equal(f(contexts,.5)[0].models.A.mode,'recorded');
});
test('snapshots deep-copy state, keep the source binding and reject a fifth slot',()=>{
 const f=need('appendSnapshot'),p={kind:'lens',ids:[0,1],seed:17,source_sha256:'a'.repeat(64)};
 const saved=f([],p);p.ids.push(2);assert.deepEqual(saved[0].ids,[0,1]);assert.equal(saved[0].source_sha256,'a'.repeat(64));
 assert.throws(()=>f(Array(4).fill(saved[0]),p));
});
test('a failed current tool cannot prevent export of previously kept challenges',()=>{
 const f=need('challengeSession'),pins=[{kind:'wall',weight:.5,observations:[{request_id:'exact'}]}];
 const value=f(pins,null);assert.equal(value.current,null);assert.equal(value.saved_challenges.length,1);assert.equal(value.native_execution,false);
 pins[0].weight=1;assert.equal(value.saved_challenges[0].weight,.5);
 assert.match(value.current_unavailable,/preserved/);
});
test('wall reports actual ties and near-tie margins instead of hiding them behind a winner badge',()=>{
 const f=need('wall'),v=(a,b)=>[a,b,...Array(100).fill(0)],m={branches:{overview_probabilities:v(.9,.1),detail_probabilities:v(.1,.9)},prediction:{probabilities:v(.5,.5)}};
 const c=[{id:'one',reference:{class_id:0},models:{A:m,B:m}},{id:'two',reference:{class_id:1},models:{A:m,B:m}}];
 assert.equal(f(c,.5)[0].models.A.lead_pp,0);assert.equal(f(c,.5)[0].models.A.runner_up.id,1);
 const near=f(c,.5000000001)[0].models.A;assert.ok(near.lead_pp>0&&near.lead_pp<.00001);
});
test('removing a focused class moves the error trail to a remaining selected class',()=>{
 const f=need('classSelection');assert.deepEqual(f([2,76],2,true),{ids:[76],focus:76});
 assert.deepEqual(f([76],2,true),{ids:[2,76],focus:2});assert.deepEqual(f([2,76],37,false),{ids:[37],focus:37});
 assert.deepEqual(f([76],76,true),{ids:[],focus:76});assert.throws(()=>f([76],102,true));
});
