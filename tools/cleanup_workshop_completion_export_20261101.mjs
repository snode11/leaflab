import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
const root='/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030';
const file=root+'/completion-export.json';
const proof=JSON.parse(await fs.readFile(root+'/completion-proof.json','utf8'));
const stat=await fs.lstat(file);assert.ok(stat.isFile()&&!stat.isSymbolicLink());
const raw=await fs.readFile(file);assert.equal(raw.length,132494877);
const sha=crypto.createHash('sha256').update(raw).digest('hex');
assert.equal(sha,'b89f61ea086d0c46073ac2df70369632b779f1d689057a93809d45ea7f37e6d8');
assert.equal(proof.export_check.sha256,sha);assert.equal(proof.export_check.all68_valid,true);
const data=JSON.parse(raw);assert.equal(data.results.length,68);
for(const row of data.results){
 assert.match(row.id,/^[a-f0-9]{32}$/u);assert.equal(row.status,'completed');
 // Every complete receipt (including scores/captures) still exists in canonical
 // native history. Only the large, generated QA export is disposable.
 assert.deepEqual(JSON.parse(await fs.readFile(root+'/'+row.id+'.json','utf8')),row);
 assert.ok((await fs.stat(root+'/'+row.id+'.input')).size>0);
}
const receipt={schema:'leaflab.qa-export-cleanup.v1',target:file,bytes:raw.length,sha256:sha,canonicalReceiptsVerified:68,allOriginalInputsRetained:true,compactProofRetained:true,disposableQACopyOnly:true};
await fs.writeFile(root+'/completion-export-cleanup-intent.json',JSON.stringify(receipt,null,2),{flag:'wx'});
await fs.unlink(file);
await fs.writeFile(root+'/completion-export-cleanup.json',JSON.stringify({...receipt,removed:true},null,2),{flag:'wx'});
console.log(JSON.stringify({removedBytes:raw.length,canonicalReceipts:68,uniqueDataDeleted:false}));
