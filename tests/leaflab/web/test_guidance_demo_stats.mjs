import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/guidance-demo-stats.mjs',import.meta.url);
const m=existsSync(url)?await import(url):{};
const report={items:[
 {role:'calibration',correct:true,confidence_review_score:.1,conditions:{qwen:{error_score:.2}}},
 {role:'calibration',correct:false,confidence_review_score:.1,conditions:{qwen:{error_score:.8}}},
 {role:'calibration',correct:true,confidence_review_score:.9,conditions:{qwen:{error_score:.1}}},
 {role:'tune',correct:false,confidence_review_score:0,conditions:{qwen:{error_score:0}}}]};
test('explorer uses Calibration only, preserves ties, and does not mutate policies',()=>{
 assert.equal(typeof m.coverageTable,'function');const before=JSON.stringify(report);
 const rows=m.coverageTable(report,50);
 assert.deepEqual(rows.map(x=>[x.condition,x.total,x.accepted,x.errors,x.review]),[
  ['confidence',3,2,1,1],['qwen',3,2,0,1]]);
 assert.equal(rows[0].coverage,2/3);assert.equal(JSON.stringify(report),before);
 const low=m.coverageTable(report,1);assert.equal(low[0].accepted,2);assert.equal(low[1].accepted,1);
 assert.equal(m.coverageTable(report,100)[1].errors,1);
});
test('missing or invalid saved scores cannot become invented explorer results',()=>{
 assert.equal(typeof m.coverageTable,'function');
 assert.deepEqual(m.coverageTable({items:[]},90),[]);
 assert.throws(()=>m.coverageTable(report,0));assert.throws(()=>m.coverageTable(report,101));
 const altered=structuredClone(report);altered.items[0].conditions.qwen.error_score=NaN;
 assert.throws(()=>m.coverageTable(altered,90));
});
