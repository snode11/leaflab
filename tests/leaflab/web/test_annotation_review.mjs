import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';

const url=new URL('../../../src/leaflab/audit/review.mjs',import.meta.url);
async function module(){assert.ok(existsSync(url),'annotation review UI missing');return import(url);}

test('screen coordinates map to native pixels without stretching',async()=>{
  const {nativePoint}=await module();
  assert.deepEqual(nativePoint(110,70,{left:10,top:20,width:200,height:100},[800,400]),[400,200]);
  assert.throws(()=>nativePoint(500,70,{left:10,top:20,width:200,height:100},[800,400]));
});
test('accept requires outline plus explicit disease review and uncertainty',async()=>{
  const {decision}=await module();
  assert.throws(()=>decision('a','accept',[],true,'visible boundary'));
  assert.throws(()=>decision('a','accept',[[0,0],[1,0],[1,1]],false,'visible boundary'));
  assert.throws(()=>decision('a','reject',[],false,''));
  assert.deepEqual(decision('a','accept',[[0,0],[1,0],[1,1]],true,'boundary uncertain'),
    {id:'a',decision:'accept',leaf_polygons:[[[0,0],[1,0],[1,1]]],disease_reviewed:true,uncertainty:'boundary uncertain'});
});
test('export refuses incomplete human review and preserves queue identity',async()=>{
  const {exportReview,decision}=await module();const queue={items:[{id:'a'},{id:'b'}]};
  const reviews={a:decision('a','reject',[],false,'ambiguous')};
  assert.throws(()=>exportReview(queue,'a'.repeat(64),'person',reviews));
  reviews.b=decision('b','reject',[],false,'multiple leaves');
  assert.throws(()=>exportReview(queue,'a'.repeat(64),'',reviews));
  const result=exportReview(queue,'a'.repeat(64),'person',reviews);
  assert.equal(result.queue_sha256,'a'.repeat(64));assert.equal(result.reviewer_type,'human');
  assert.equal(result.items.length,2);
});
