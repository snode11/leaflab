import test from 'node:test';
import assert from 'node:assert/strict';
import {detailFixture} from './tomato-fixture';
async function api(){return import('../src/evidence/tomato');}
test('Tomato record adapter admits all exact labels and receipt identities without image capability',async()=>{
 const a=await api(),raw=detailFixture(),before=JSON.stringify(raw),value=a.validateContactDetails(raw);
 assert.equal(value.tomato.audit!.records.length,138);
 const row=value.tomato.audit!.records[0],receipt=a.tomatoRecordReceipt(value,row.id)!;
 assert.equal(receipt.id,'tomato-record:'+row.id);assert.equal(receipt.task,'tomato_three_disease');assert.equal(receipt.origin,'saved');
 assert.equal((receipt.data as typeof row).original_sha256,row.original_sha256);
 assert.equal(a.tomatoRecordReceipt(value,row.alias),null);assert.equal(a.tomatoRecordReceipt(value,'../../private'),null);
 assert.equal(JSON.stringify(raw),before);
});
test('Tomato filter selectors never replace whole-panel totals or Qwen43 comparator',async()=>{
 const a=await api(),v=a.validateContactDetails(detailFixture()),audit=v.tomato.audit!;
 for(const [outcome,n]of [['all',138],['compact-only',14],['qwen-only',2],['both-correct',119],['both-wrong',3]] as const){
  const s=a.tomatoSelectors(new URLSearchParams('outcome='+outcome));assert.equal(a.tomatoRecords(audit,s).length,n);
 }
 assert.equal(a.tomatoRecords(audit,a.tomatoSelectors(new URLSearchParams('outcome=compact-only&disease=leaf_mold'))).length,5);
 assert.equal(a.tomatoRecords(audit,a.tomatoSelectors(new URLSearchParams('outcome=qwen-only&source=PlantSeg'))).length,2);
 assert.equal(a.tomatoRecords(audit,a.tomatoSelectors(new URLSearchParams('q=not-a-real-id'))).length,0);
 assert.equal(audit.records.length,138);
 assert.equal(a.tomatoSelectors(new URLSearchParams('outcome=compact_only')).outcome,'compact-only');
 assert.equal(a.tomatoSelectors(new URLSearchParams('view=classes')).lens,'disease');
 assert.equal(a.tomatoSelectors(new URLSearchParams('lens=unknown&source=/private')).lens,'runs');
});
test('Tomato strict record admission rejects reordered identity, labels, booleans, hashes and numeric corruption',async()=>{
 const a=await api();
 const mutations=[
  (v:ReturnType<typeof detailFixture>)=>{v.tomato.audit.records[1].id=v.tomato.audit.records[0].id;},
  (v:ReturnType<typeof detailFixture>)=>{v.tomato.audit.canonical_labels.reverse();},
  (v:ReturnType<typeof detailFixture>)=>{v.tomato.audit.records[0].predictions.compact='healthy';},
  (v:ReturnType<typeof detailFixture>)=>{(v.tomato.audit.records[0] as unknown as {shared_error:unknown}).shared_error='False';},
  (v:ReturnType<typeof detailFixture>)=>{v.tomato.audit.records[0].prepared_sha256='x';},
  (v:ReturnType<typeof detailFixture>)=>{v.tomato.sources[0].qwen43_correct=118;},
  (v:ReturnType<typeof detailFixture>)=>{(v.tomato.audit.records[0] as unknown as Record<string,unknown>).image_url='/private';},
  (v:ReturnType<typeof detailFixture>)=>{(v.tomato as unknown as {audit:unknown}).audit=false;v.tomato.sources=[];},
 ];
 for(const mutate of mutations){const raw=detailFixture();mutate(raw);assert.throws(()=>a.validateContactDetails(raw));}
 const noRecords=detailFixture();(noRecords.tomato as unknown as {audit:null}).audit=null;noRecords.tomato.sources=[];
 assert.equal(a.validateContactDetails(noRecords).tomato.audit,null);assert.equal(a.tomatoRecordReceipt(a.validateContactDetails(noRecords),'anything'),null);
});
