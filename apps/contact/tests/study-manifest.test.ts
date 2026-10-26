import test from 'node:test';
import assert from 'node:assert/strict';
import {catalogFixture} from './study-fixture';
async function api(){return import('../src/studies/manifest');}
test('reviewed manifest covers38exactsourceIDs once with3/8/6/1 and5/7/2/1 chapter memberships',async()=>{
 const a=await api(),catalog=catalogFixture(),before=JSON.stringify(catalog);
 assert.deepEqual(a.STUDY_CHAPTERS.map(c=>c.recordIds.length),[3,8,6,1,5,7,2,1]);
 const ids=[...a.STUDY_CHAPTERS.flatMap(c=>[...c.recordIds]),...a.HISTORICAL_IDS];assert.equal(ids.length,38);assert.equal(new Set(ids).size,38);
 assert.deepEqual([...ids].sort(),catalog.studies.map(r=>r.id).sort());assert.deepEqual(a.manifestIssues(catalog),[]);
 for(const chapter of a.STUDY_CHAPTERS){const rows=a.chapterRecords(catalog,chapter.id);assert.equal(rows.length,chapter.recordIds.length);assert.ok(rows.every(r=>r.task===chapter.study&&a.chapterForRecord(r)===chapter));}
 assert.equal(JSON.stringify(catalog),before);
});
test('source task wins over exact map and unknown future records remain in their actual archive',async()=>{
 const a=await api(),catalog=catalogFixture(),known=catalog.studies.find(r=>r.id==='flowers_final_test')!;
 const wrong={...known,task:'tomato'};assert.equal(a.chapterForRecord(wrong),undefined);assert.equal(a.recordPath(wrong),'/tomato/stages/flowers_final_test');
 const future={...known,id:'new_flowers_record'};assert.equal(a.chapterForRecord(future),undefined);assert.equal(a.recordPath(future),'/flowers/stages/new_flowers_record');
 const historical={...known,id:'not_flower_named',task:'historical'};assert.equal(a.studyForRecord(historical),null);assert.equal(a.recordPath(historical),'/research/stages/not_flower_named');
 const changed={...catalog,studies:catalog.studies.map(r=>r.id===wrong.id?wrong:r)};assert.ok(a.manifestIssues(changed).some(n=>n.includes(wrong.id)));
});
test('reviewed related links preserve checkpoint reuse/repair and never infer Flowers from a substring',async()=>{
 const a=await api(),catalog=catalogFixture(),get=(id:string)=>catalog.studies.find(r=>r.id===id)!;
 const final=a.relatedLinks(get('flowers_final_test'));assert.ok(final.some(l=>l.path==='/flowers/stages/flowers_view_transfer'&&/checkpoint/i.test(l.explanation)));
 const replay=a.relatedLinks(get('flowers_repaired_replay'));assert.ok(replay.some(l=>l.path==='/flowers/stages/flowers_failed_evaluation'&&/repair|replay/i.test(l.explanation)));
 const bridge=a.relatedLinks(get('flowers_vmrel'));assert.ok(bridge.some(l=>l.path==='/flowers/stages/flowers_adaptive'&&/reuse/i.test(l.explanation)));
 assert.ok(a.relatedLinks(get('archive_mixed_organ')).every(l=>!l.path.includes('/tomato/')));
 for(const row of catalog.studies)for(const link of a.relatedLinks(row)){assert.match(link.path,/^\/(?:tomato|flowers|research)(?:\/|\?|$)/);assert.ok(link.label&&link.explanation);}
});
