import test from 'node:test';import assert from 'node:assert/strict';import {existsSync} from 'node:fs';
import {key,sessionSnapshot,outcome,measurementControlFor,comparisonSpec} from '../workshop-model.mjs';
const source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};
const identity=[0,1,2,3,4,5,6,7,8],changed=[8,1,2,3,4,5,6,7,0];
async function model(){assert.ok(existsSync(new URL('../workshop-tiles-model.mjs',import.meta.url)),'Tile Lab model is missing');return import('../workshop-tiles-model.mjs');}
test('permutations swap exact positions without mutating the source order',async()=>{
 const m=await model();assert.deepEqual(m.swapTiles(identity,0,8),changed);assert.deepEqual(identity,[0,1,2,3,4,5,6,7,8]);
 for(const bad of [[],Array(9).fill(0),[...identity.slice(0,8),9],[...identity.slice(0,8),'8']])assert.throws(()=>m.tileOrder(bad));
 assert.throws(()=>m.swapTiles(identity,-1,2));assert.throws(()=>m.swapTiles(identity,1,9));
 assert.deepEqual(m.tileGeometry(source),{tileSize:[222,166],size:[666,498],bounds:[0,0,666,498],omitted:[1,2]});
});
test('plan is source-bound and contains separate exact identity-grid control',async()=>{
 const m=await model(),p=m.tilePlan(source,changed);
 assert.deepEqual(p.map(r=>r.kind),['original','control','tiles','tiles']);
 assert.deepEqual(p[2].order,identity);assert.deepEqual(p[3].order,changed);
 assert.equal(m.tilePlan(source,identity).length,3);
 assert.notEqual(key(p[2]),key(p[3]));assert.equal(key({case_id:'x',kind:'crop',bounds:[1,2,3,4]}),'["x","crop",[1,2,3,4]]');
 assert.throws(()=>m.tilePlan({...source,image:{...source.image,width:95}},identity));
});
test('draft snapshots are closed source/hash bound copies and optional in old sessions',async()=>{
 const m=await model(),s=m.tileSnapshot(source,changed);
 assert.deepEqual(m.restoreTiles(s,source),changed);s.order[0]=0;assert.equal(m.restoreTiles(s,source),null);
 const good=m.tileSnapshot(source,changed);assert.equal(m.restoreTiles({...good,unexpected:1},source),null);
 assert.equal(m.restoreTiles(good,{...source,image:{...source.image,sha256:'f'.repeat(64)}}),null);
 const saved=sessionSnapshot({hydrating:false,tileDraft:good});assert.deepEqual(saved.tileDraft,good);saved.tileDraft.order[0]=0;assert.equal(good.order[0],8);
 assert.equal('tileDraft' in sessionSnapshot({hydrating:false}),false);
});
function row(order,probs,id='b'){
 const model=p=>({model:{checkpoint_sha256:'c'.repeat(64)},prediction:{class_id:p.indexOf(Math.max(...p)),probabilities:p}});
 return{id:id.repeat(32),status:'completed',source_sha256:source.image.sha256,request:{case_id:source.id,kind:'tiles',bounds:null,order},dimensions:[666,498],result:{models:{A:model(probs),B:model(probs)}}};
}
test('same-class deltas require the actual same-grid checkpoint control, never full PNG',async()=>{
 const m=await model(),p=Array(102).fill(0);p[0]=.8;p[1]=.2;const q=[...p];q[0]=.3;q[1]=.7;
 const base=row(identity,p,'a'),input=row(changed,q),v=m.tileComparison(input,base,0);
 assert.equal(v.A.winner,1);assert.equal(v.A.tracked,.3);assert.equal(v.A.baseline,.8);assert.equal(v.A.delta,-50);
 assert.throws(()=>m.tileComparison(input,{...base,request:{...base.request,kind:'control'}},0));
 assert.throws(()=>m.tileComparison(input,{...base,source_sha256:'f'.repeat(64)},0));
 assert.throws(()=>m.tileComparison(input,{...base,dimensions:[667,500]},0));
 const wrong=structuredClone(base);wrong.result.models.B.model.checkpoint_sha256='d'.repeat(64);assert.throws(()=>m.tileComparison(input,wrong,0));
 assert.equal(outcome(input,base).label,'Both labels changed');
 assert.equal(outcome({...base,request:{...base.request,order:changed}},base).label,'Both held their labels');
 const png={...base,request:{...base.request,kind:'control'}};
 assert.equal(measurementControlFor(input,[png,base]),base);
 assert.deepEqual(comparisonSpec(input,base),{mode:'wipe',bounds:null,dimensions:[666,498]});
});
test('measured tile preview admits only the exact intact PNG dimensions and native RGB hash',async()=>{
 const m=await model();assert.equal(typeof m.loadTileControl,'function','Exact native PNG preview admission missing');
 const base={id:'a'.repeat(32),status:'completed',source_sha256:source.image.sha256,rgb_sha256:'d'.repeat(64),dimensions:[666,498],request:{case_id:source.id,kind:'tiles',bounds:null,order:identity}};
 const image={naturalWidth:666,naturalHeight:498},calls=[],io={decode:async path=>{calls.push(path);return image;},rgb:()=>new Uint8Array(666*498*3),hash:async()=>base.rgb_sha256};
 assert.equal(await m.loadTileControl(source,base,io),image);assert.deepEqual(calls,['/workshop/inputs/'+base.id]);
 await assert.rejects(()=>m.loadTileControl(source,{...base,source_sha256:'f'.repeat(64)},io));
 await assert.rejects(()=>m.loadTileControl(source,base,{...io,hash:async()=>'e'.repeat(64)}),/pixels|hash/i);
 await assert.rejects(()=>m.loadTileControl(source,base,{...io,decode:async()=>({...image,naturalWidth:667})}),/dimension/i);
});
