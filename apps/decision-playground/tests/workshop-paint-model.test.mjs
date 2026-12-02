import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {key,resultScope,comparisonSpec,sessionSnapshot} from '../workshop-model.mjs';

async function model(){
 assert.ok(existsSync(new URL('../workshop-paint-model.mjs',import.meta.url)),'Pixel Reveal model has not been implemented');
 return import('../workshop-paint-model.mjs');
}
const source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};
test('binary grid has canonical row-major MSB packing and strict restoration',async()=>{
 const m=await model(),mask=m.emptyMask();assert.equal(mask.length,65536);
 for(const i of [0,7,8,65535])mask[i]=1;
 const encoded=m.encodeMask(mask),packed=Buffer.from(encoded,'base64');
 assert.equal(packed.length,8192);assert.equal(packed[0],129);assert.equal(packed[1],128);assert.equal(packed.at(-1),1);
 assert.deepEqual(m.decodeMask(encoded),mask);
 for(const bad of [null,{},'',encoded.slice(1),encoded+'A',encoded.replace(/=$/,'!')])assert.throws(()=>m.decodeMask(bad));
 const invalid=mask.slice();invalid[12]=2;assert.throws(()=>m.encodeMask(invalid));
});
test('freehand strokes connect samples without changing the input snapshot',async()=>{
 const m=await model(),empty=m.emptyMask(),paint=m.stroke(empty,[20,20],[180,160],8);
 assert.equal(empty.reduce((a,b)=>a+b,0),0);assert.ok(paint.reduce((a,b)=>a+b,0)>2000);
 for(const [x,y] of [[20,20],[100,90],[179,159]])assert.equal(paint[y*256+x],1);
 assert.equal(paint[0],0);assert.equal(paint[255*256+255],0);
 const erased=m.stroke(paint,[20,20],[180,160],8,false);assert.deepEqual(erased,empty);
 assert.throws(()=>m.stroke(empty,[NaN,0],[0,0],8));assert.throws(()=>m.stroke(empty,[0,0],[0,0],0));
});
test('source coverage counts expanded source pixels, not grid area',async()=>{
 const m=await model(),mask=m.emptyMask();
 for(let y=0;y<256;y++)for(let x=0;x<100;x++)mask[y*256+x]=1;
 const c=m.coverage(mask,97,81);let independent=0;
 for(let y=0;y<81;y++)for(let x=0;x<97;x++)if(Math.floor((x+.5)*256/97)<100)independent++;
 assert.deepEqual(c,{selected:independent,total:97*81});
 assert.throws(()=>m.coverage(mask,1.5,81));assert.throws(()=>m.coverage(mask,0,81));
});
test('closed paint plans preserve original/PNG control first and exact mask identity',async()=>{
 const m=await model(),mask=m.stroke(m.emptyMask(),[70,80],[150,140],14);
 const plans=m.paintPlan(source,mask,'paint_keep');
 assert.deepEqual(plans.slice(0,2),[{case_id:source.id,kind:'original',bounds:null},{case_id:source.id,kind:'control',bounds:null}]);
 assert.deepEqual(Object.keys(plans[2]).sort(),['bounds','case_id','kind','mask']);
 assert.equal(plans[2].bounds,null);assert.equal(plans[2].mask,m.encodeMask(mask));
 assert.notEqual(key(plans[2]),key({...plans[2],mask:m.encodeMask(m.stroke(mask,[200,20],[200,20],8))}));
 assert.equal(key(plans[0]),JSON.stringify([source.id,'original',null]));
 for(const kind of ['crop','invent'])assert.throws(()=>m.paintPlan(source,mask,kind));
 assert.throws(()=>m.paintPlan({...source,image:{...source.image,sha256:'bad'}},mask,'paint_keep'));
 assert.throws(()=>m.paintPlan(source,m.emptyMask(),'paint_keep'));
 assert.throws(()=>m.paintPlan(source,new Uint8Array(65536).fill(1),'paint_keep'));
});
test('painted result scope never mislabels it a whole-image response',async()=>{
 await model();
 const row={request:{case_id:source.id,kind:'paint_keep',bounds:null,mask:'manual'}};
 assert.match(resultScope(row,source.id,[0,0,40,40]),/painted/i);
 assert.match(resultScope(row,'other',[0,0,40,40]),/Previous photograph/);
});
test('source-bound saved masks cannot attach to another photograph or changed bytes',async()=>{
 const m=await model(),mask=m.stroke(m.emptyMask(),[70,80],[70,80],12);
 const snapshot=m.paintSnapshot(source,mask,'paint_hide',32);
 assert.equal(snapshot.source_sha256,source.image.sha256);
 const restored=m.restorePaint(snapshot,source);assert.deepEqual(restored.mask,mask);assert.equal(restored.kind,'paint_hide');
 assert.equal(m.restorePaint(snapshot,{...source,id:'other'}),null);
 assert.equal(m.restorePaint({...snapshot,source_sha256:'b'.repeat(64)},source),null);
 assert.equal(m.restorePaint({...snapshot,extra:true},source),null);
 assert.equal(m.restorePaint({...snapshot,brush:Infinity},source),null);
});
test('malformed brush samples are refused with a useful validation error',async()=>{
 const m=await model();
 for(const from of [null,{},[0],[0,0,0],'00'])assert.throws(()=>m.stroke(m.emptyMask(),from,[0,0],8),/finite brush/);
});
test('session snapshots retain independent source-bound paint drafts',async()=>{
 const m=await model(),draft=m.paintSnapshot(source,m.emptyMask(),'paint_keep',32);
 const saved=sessionSnapshot({hydrating:false,caseId:source.id,paintDraft:draft});
 assert.deepEqual(saved.paintDraft,draft);saved.paintDraft.brush=96;assert.equal(draft.brush,32);
});
