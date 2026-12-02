import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
async function model(){assert.ok(existsSync(new URL('../workshop-reel-model.mjs',import.meta.url)),'Response Reel model missing');return import('../workshop-reel-model.mjs');}
export const source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500},reference:{class_id:1}};
const pred=(id,p)=>({class_id:id,probabilities:Array.from({length:102},(_,i)=>i===id?p:i===1-id?1-p:0)});
export function row(id='1',kind='crop',status='completed'){
 return {id:id.repeat(32),status,source_sha256:source.image.sha256,request:{case_id:source.id,kind,bounds:kind==='crop'?[0,0,100,100]:null},dimensions:[100,100],result:status==='completed'?{models:Object.fromEntries(['A','B'].map((arm,i)=>[arm,{model:{checkpoint_sha256:(i?'b':'c').repeat(64)},prediction:pred(0,i?.7:.6)}]))}:undefined};
}
export const control=row('2','control');control.dimensions=[667,500];
test('one exact source retains every accepted outcome in supplied order',async()=>{
 const m=await model(),rows=[row(),row('3','cover','failed'),row('4','keep','running')];
 const selected=m.reelRows([...rows,{...row('5'),source_sha256:'f'.repeat(64)},{...row('6'),request:{case_id:'other'}}],source);
 assert.deepEqual(selected.map(r=>r.id),rows.map(r=>r.id));assert.equal(selected[1].status,'failed');
 assert.throws(()=>m.reelRows([rows[0],rows[0]],source),/Duplicate/);
});
test('both arms track the same named class, independently of each winning class',async()=>{
 const m=await model(),changed=row('3');changed.result.models.B.prediction=pred(1,.9);
 const frame=m.reelFrame(changed,control,1);
 assert.equal(frame.A.winner,0);assert.equal(frame.B.winner,1);assert.ok(Math.abs(frame.A.tracked-.4)<1e-12);assert.equal(frame.B.tracked,.9);
 assert.ok(Math.abs(frame.A.delta)<1e-10);assert.ok(Math.abs(frame.B.delta-60)<1e-10);
 assert.equal(m.defaultReelClass(source,control),1);
 assert.equal(m.defaultReelClass({...source,reference:null},control),0);
});
test('failed and incompatible frames create graph gaps rather than zero or cross-gap lines',async()=>{
 const m=await model(),bad=row('4');bad.result.models.A.model.checkpoint_sha256='f'.repeat(64);
 const rows=[row('1'),row('3','cover','failed'),bad,row('5')],series=m.reelSeries(rows,control,1);
 assert.deepEqual(series.points.map(p=>p.A===null?null:p.index),[0,null,null,3]);
 assert.deepEqual(series.segments.A.map(s=>s.map(p=>p.index)),[[0],[3]]);
 assert.equal(m.reelFrame(rows[1],control,1).A,null);
 assert.equal(m.reelFrame(row(),{...control,source_sha256:'f'.repeat(64)},1).compatible,false);
 assert.equal(m.reelFrame({...row(),source_sha256:undefined},{...control,source_sha256:undefined},1).compatible,false);
});
test('invalid vectors/winners/classes cannot acquire fabricated values',async()=>{
 const m=await model(),bad=row();bad.result.models.A.prediction.probabilities[4]=NaN;
 assert.throws(()=>m.reelFrame(bad,control,1));
 const wrong=row();wrong.result.models.A.prediction.class_id=101;assert.throws(()=>m.reelFrame(wrong,control,1),/winning class/);
 for(const id of [-1,102,.5,null])assert.throws(()=>m.reelFrame(row(),control,id));
 const series=m.reelSeries([bad],control,1);assert.equal(series.points[0].A,null);assert.ok(series.points[0].error);
});
test('selection snapshots bind source bytes and actual row identities without outputs',async()=>{
 const m=await model(),r=row(),saved=m.reelSnapshot(source,r.id,1);
 assert.deepEqual(m.restoreReel(saved,source,[r]),{selected:r.id,classId:1});assert.equal('result' in saved,false);
 assert.equal(m.restoreReel({...saved,source_sha256:'f'.repeat(64)},source,[r]),null);
 assert.equal(m.restoreReel({...saved,extra:true},source,[r]),null);assert.equal(m.restoreReel(saved,source,[]),null);
});
