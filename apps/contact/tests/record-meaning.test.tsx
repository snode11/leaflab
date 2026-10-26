import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import type {CatalogStudy} from '../src/evidence/data';

const catalog=JSON.parse(readFileSync(new URL('../../../catalog/research-studies.json',import.meta.url),'utf8'));
async function subject(){
 assert.ok(existsSync(new URL('../src/studies/RecordMeaning.tsx',import.meta.url)),'The stage reader guide is missing');
 return import('../src/studies/RecordMeaning');
}
test('all 38 retained stages have a specific question, comparison and consequence',async()=>{
 const {recordMeaning,EXPLAINED_RECORD_IDS}=await subject();
 assert.equal(catalog.studies.length,38);
 assert.deepEqual([...EXPLAINED_RECORD_IDS].sort(),catalog.studies.map((r:CatalogStudy)=>r.id).sort());
 const before=JSON.stringify(catalog);
 for(const row of catalog.studies){
  const m=recordMeaning(row);
  assert.equal(m.supplied,true,row.id);
  for(const k of ['question','comparison','consequence'] as const)assert.ok(m[k].length>30,row.id+' '+k);
  assert.equal(m.outcome,row.claim);assert.equal(m.scope,row.population);
 }
 assert.equal(JSON.stringify(catalog),before,'Reader explanation never rewrites a scientific record');
});
test('reader guide preserves the finding and makes data absence explicit rather than invented',async()=>{
 const {RecordMeaning}=await subject();
 const row=catalog.studies.find((r:CatalogStudy)=>r.id==='archive_primary_conditions');
 const html=renderToStaticMarkup(<RecordMeaning record={row}/>);
 for(const phrase of ['Research question','Compared with','What this means','Exact comparative quantities are not supplied in this catalog entry'])assert.ok(html.includes(phrase),phrase);
 assert.ok(html.includes('data-record-meaning="archive_primary_conditions"'));
 assert.ok(!html.includes('99.61'));assert.ok(!html.includes('133/138'));
});
test('negative, failed, engineering and unresolved records have different consequences',async()=>{
 const {recordMeaning}=await subject();
 const m=(id:string)=>recordMeaning(catalog.studies.find((r:CatalogStudy)=>r.id===id));
 assert.match(m('flowers_adaptive').consequence,/not establish|not demonstrated/);
 assert.match(m('flowers_repaired_replay').consequence,/reproducibility|numerical/);
 assert.match(m('flowers_failed_evaluation').consequence,/failure|failed/);
 assert.match(m('flowers_final_test').consequence,/unresolved/);
 assert.match(m('tomato_semantic_scope').consequence,/trade-off|tradeoff/);
 assert.match(m('flowers_historical_runtime').consequence,/historical|current Mac/);
});
test('unknown stage has an honest unavailable guide and remains inspectable',async()=>{
 const {recordMeaning,RecordMeaning}=await subject();
 const row={...catalog.studies[0],id:'future_stage',claim:'A retained source claim.',population:'A separate population.'};
 const m=recordMeaning(row);assert.equal(m.supplied,false);assert.equal(m.outcome,row.claim);assert.equal(m.scope,row.population);
 const html=renderToStaticMarkup(<RecordMeaning record={row}/>);
 assert.match(html,/Reader guide unavailable/);assert.match(html,/original source/);assert.ok(!html.includes('Research question'));
});
