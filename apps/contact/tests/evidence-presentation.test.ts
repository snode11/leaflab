import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const root=new URL('../../../',import.meta.url);
async function api(){assert.ok(existsSync(new URL('../src/evidence/presentation.ts',import.meta.url)),'pilot presentation helper is missing');return import('../src/evidence/presentation');}
function catalog(){const path='catalog/research-studies.json',raw=readFileSync(new URL(path,root));return {...JSON.parse(raw.toString()),status:'complete',source:{path,bytes:raw.length,sha256:createHash('sha256').update(raw).digest('hex')}};}

test('effect presentation is concise but never erases a nonzero sign or zero boundary',async()=>{
 const a=await api();assert.equal(a.formatEffect(4.395594499743916),'+4.40');assert.equal(a.formatEffect(-.06920594050758146),'-0.07');
 assert.equal(a.formatEffect(0),'0.00');assert.equal(a.formatEffect(-0),'0.00');
 for(const v of [.00001,-.00001,1e-12,-1e-12]){const text=a.formatEffect(v);assert.notEqual(Number(text),0);assert.equal(Math.sign(Number(text)),Math.sign(v));}
 assert.match(a.formatEffectInterval(-1e-8,2e-8),/^\[-.*\+.*\]$/);
 assert.match(a.formatEffectInterval(1e-8,2e-8),/^\[\+.*\+.*\]$/);
 assert.throws(()=>a.formatEffect(NaN));assert.throws(()=>a.formatEffectInterval(1,-1));
});

test('all 38 authored navigation titles preserve source identities and independent source-title sorting',async()=>{
 const a=await api(),v=catalog(),before=JSON.stringify(v);
 assert.equal(v.studies.length,38);for(const row of v.studies){assert.ok(a.ATLAS_TITLES[row.id]);assert.ok(a.atlasTitle(row).length<=36);}
 assert.equal(a.atlasTitle(v.studies.find((r:any)=>r.id==='flowers_kd')),'Ordinary distillation');
 assert.equal(a.atlasTitle(v.studies.find((r:any)=>r.id==='flowers_final_test')),'Frozen test');
 const matched=a.atlasRows(v,{q:'ordinary distillation',task:'all',statuses:[],order:'catalog'});assert.deepEqual(matched.map((r:any)=>r.id),['flowers_kd']);
 const original=a.atlasRows(v,{q:'',task:'all',statuses:[],order:'title_asc'});assert.ok(original.every((r:any,i:number)=>i===0||original[i-1].title.localeCompare(r.title)<=0));
 assert.equal(JSON.stringify(v),before);assert.equal(matched[0],v.studies.find((r:any)=>r.id==='flowers_kd'));
});
test('Atlas list restoration is bound to the same filter/order context',async()=>{
 const a=await api();assert.equal(typeof a.restoreAtlasScroll,'function');
 const workspace={scrollTop:0},saved={key:'flowers|catalog',top:420};
 assert.equal(a.restoreAtlasScroll(saved,'tomato|catalog',workspace),false);assert.equal(workspace.scrollTop,0);
 assert.equal(a.restoreAtlasScroll(saved,'flowers|catalog',workspace),true);assert.equal(workspace.scrollTop,420);
 assert.equal(a.restoreAtlasScroll(saved,'flowers|catalog',null),false);
});
test('Atlas detail capacity uses its real top and workspace bottom, not viewport height alone',async()=>{
 const a=await api();assert.equal(typeof a.atlasDetailCapacity,'function');
 assert.equal(a.atlasDetailCapacity(828,234),582);
 assert.equal(a.atlasDetailCapacity(736,234),490);
 assert.equal(a.atlasDetailCapacity(828,279.39),536);
 assert.equal(a.atlasDetailCapacity(500,510),0);
});
test('saved working objects retain exact current URLs and cannot carry an unrelated specimen',async()=>{
 const a=await api();assert.equal(typeof a.savedWorkingObject,'function');const source={sha256:'a'.repeat(64)};
 const value=a.savedWorkingObject({route:'/evidence/adaptive',query:new URLSearchParams('gate=cost&seed=all')},{id:'study:flowers_adaptive',title:'Adaptive gates',task:'flowers102',population:'1,020 exposed validation',selection:'Cost',source,image:'unrelated'} as any);
 assert.equal(value.origin,'saved');assert.equal(value.returnTo,'/evidence/adaptive?gate=cost&seed=all');assert.equal(value.source,source);assert.ok(!('image'in value));
});
test('archive working scope follows validated global task and reacts to a filter change',()=>{
 const source=readFileSync(new URL('../src/evidence/pages.tsx',import.meta.url),'utf8');
 const effect=source.split('\n').find(line=>line.includes('useEffect(')&&line.includes("title:selected?atlasTitle(selected):'Research archive'"));
 assert.ok(effect);
 assert.match(effect,/task:selected\?\.task\?\?local\?\?f\.task/);
 assert.match(effect,/\},\[[^\]]*f\.task[^\]]*\]\);/);
});
