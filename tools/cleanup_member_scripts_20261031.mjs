import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const qa=root+'/visual-qa-20261031';
const exportDir='/Users/virayatta/Library/Application Support/Codex/artifact-sessions/exports/latest/30243e3e9f6e55ebef47efe14c777fe78a6c14ce2493291df84aa9b471edd884';
const sha=b=>createHash('sha256').update(b).digest('hex');
const proof=JSON.parse(await fs.readFile(qa+'/member-scripts-verification.json','utf8'));
assert.equal(sha(await fs.readFile(proof.file)),proof.sha256);
const targets=[
 [root+'/output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Member_Scripts.pptx','819b57b9963be782ced2bd87c2874884002c76ef52f7c424fadef29abb5987ae'],
 [root+'/output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Scripts_Ready.pptx','1966c49c1a4aca496b5d5c41080954ba2f833a0b27360cc17728c498f592412b'],
 [root+'/output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Scripts_Final.pptx','fbbc0a08099d6ea416e0e8f8ef538123045c6826c797bf7a5b12bfe3a42f2d7d'],
 [root+'/.codex-finalizer/LeafLab_Member_Scripts_Text_Notes_Candidate_20261031.pptx','fbbc0a08099d6ea416e0e8f8ef538123045c6826c797bf7a5b12bfe3a42f2d7d'],
 [root+'/.codex-finalizer/LeafLab_Member_Scripts_Notes_Layout_Candidate_20261031.pptx','1966c49c1a4aca496b5d5c41080954ba2f833a0b27360cc17728c498f592412b'],
 [root+'/.codex-finalizer/LeafLab_Member_Scripts_Print_Fit_Candidate_20261031.pptx',proof.sha256],
];
const rawA=root+'/.codex-finalizer/LeafLab_Member_Scripts_Candidate_20261031.pptx';
const rawB=exportDir+'/LeafLab_Member_Scripts_Candidate_20261031.pptx';
const rawHash=sha(await fs.readFile(rawA));
assert.equal(sha(await fs.readFile(rawB)),rawHash);
targets.push([rawA,rawHash],[rawB,rawHash]);
for(const record of proof.nativeRecords)targets.push([record.path,record.sha256]);
const records=[];
for(const [file,expected] of targets){
 assert.notEqual(file,proof.file);
 assert.ok(file.startsWith(root+'/')||file===rawB);
 const stat=await fs.lstat(file);
 assert.ok(stat.isFile()&&!stat.isSymbolicLink(),file);
 const actual=sha(await fs.readFile(file));
 assert.equal(actual,expected,file);
 records.push({file,bytes:stat.size,sha256:actual,reason:file.endsWith('.png')?'native render hash retained in verified receipt':'superseded task-only candidate, no user original'});
}
const receipt=qa+'/member-scripts-cleanup.json';
await fs.writeFile(receipt,JSON.stringify({finalFile:proof.file,finalSha256:proof.sha256,retained:['final editable PPTX','three member scripts','authoring snapshot','source fingerprints','finalizer receipts','native render hash proof','all pre-existing user/expert artifacts'],records,files:records.length,bytes:records.reduce((s,r)=>s+r.bytes,0),recovery:'These task-generated intermediates can be regenerated; no user original or unique research asset is removed.'},null,2),{flag:'wx'});
for(const record of records)await fs.unlink(record.file);
await fs.rmdir(path.join(qa,'LeafLab_Native_Member_Scripts'));
console.log(JSON.stringify({files:records.length,bytes:records.reduce((s,r)=>s+r.bytes,0),receipt,finalFileUnchanged:sha(await fs.readFile(proof.file))===proof.sha256}));
