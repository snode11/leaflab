import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {openRetainedExample,openRetainedView,loadSourceLibrary,sourceCandidates} from '../src/walk/assets';
import {LiveSession} from '../src/live';
import pins from '../src/walk/data/pins.json';

const body=(name:string)=>readFileSync(new URL('../src/walk/data/'+name,import.meta.url));
const response=(value:Uint8Array)=>new Response(new Uint8Array(value),{status:200});
test('a pinned retained example opens without a native request, preserving uploaded bytes and raw origin',async()=>{
 let apiCalls=0,staticCalls=0;const session=new LiveSession(async()=>{apiCalls++;return {};});
 const image={name:'held.jpg',mime:'image/jpeg',encoded:'AQ==',preview:'data:image/jpeg;base64,AQ==',sha256:'a'.repeat(64),bytes:1};session.selectPrepared(image);
 const raw=JSON.parse(body('retained-tomato.txt').toString()),before=JSON.stringify(raw);
 const id=await openRetainedExample('tomato',session,async()=>{staticCalls++;return response(body('retained-tomato.txt'));});
 const attempt=session.snapshot.attempts.find(a=>a.command===id)!;
 assert.equal(id,pins.examples.tomato.requestId);assert.equal(attempt.presentationOrigin,'retained');
 assert.equal(attempt.result?.origin,'live_inference');assert.equal(attempt.retainedSource?.sha256,pins.examples.tomato.sha256);
 assert.equal(JSON.stringify(attempt.result),before);assert.equal(session.snapshot.image,image);assert.equal(apiCalls,0);assert.equal(staticCalls,1);
});
test('a changed retained payload cannot be admitted and cannot overwrite a known native result',async()=>{
 const session=new LiveSession(),changed=body('retained-tomato.txt');changed[10]^=1;
 await assert.rejects(openRetainedExample('tomato',session,async()=>response(changed)),/identity|changed|pin/i);
 assert.equal(session.snapshot.attempts.length,0);
 const raw=JSON.parse(body('retained-tomato.txt').toString());
 session.snapshot={...session.snapshot,attempts:[{command:raw.request_id,task:'tomato',sha256:raw.input.sha256,phase:'completed',submitted:1,result:raw}]};
 await assert.rejects(openRetainedExample('tomato',session,async()=>response(body('retained-tomato.txt'))),/conflicts with a known request/);
 assert.equal(session.snapshot.attempts[0].presentationOrigin,undefined);assert.equal(session.snapshot.attempts[0].result,raw);
});
test('source library is allowlisted and distinguishes original pins from delivered transformed copies',async()=>{
 const library=await loadSourceLibrary(async()=>response(body('reports.txt')));
 assert.equal(library.reports.length,44);
 const redacted=library.reports.find((x:any)=>!x.archived_hash_matches_supplied_copy);
 assert.ok(redacted);assert.notEqual(redacted.archived_source_sha256,redacted.supplied_copy_sha256);
 assert.ok(redacted.inherited_transformations.length+redacted.handoff_transformations.length>0);
 const path='docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md';
 assert.deepEqual(sourceCandidates({path,private:'/etc/passwd',nested:[{path}]}),[path]);
 assert.deepEqual(sourceCandidates({path:'../../private'}),[]);
 const broken=body('reports.txt');broken[50]^=1;
 await assert.rejects(loadSourceLibrary(async()=>response(broken)),/identity|changed|pin/i);
});
test('late retained display cannot take over a newer input selection on the same route',async()=>{
 let release!:(value:Response)=>void;const transport=new Promise<Response>(resolve=>{release=resolve;}),session=new LiveSession(),paths:string[]=[];
 const pending={name:'newer.jpg',mime:'image/jpeg',encoded:'AQ==',preview:'data:image/jpeg;base64,AQ==',sha256:'a'.repeat(64),bytes:1};
 const opening=openRetainedView('tomato',session,path=>paths.push(path),()=>true,async()=>transport);
 session.selectPrepared(pending);release(response(body('retained-tomato.txt')));
 assert.equal(await opening,false);assert.equal(paths.length,0);assert.equal(session.snapshot.image,pending);
 assert.equal(session.snapshot.attempts.length,0,'a stale display must not consume a retained-result slot');
});
test('late rejected example is silent after new input intent; unchanged deliberate target still opens',async()=>{
 let release!:(value:Response)=>void;const transport=new Promise<Response>(resolve=>{release=resolve;}),session=new LiveSession(),paths:string[]=[];
 const opening=openRetainedView('tomato',session,path=>paths.push(path),()=>true,async()=>transport);
 session.selectPrepared({name:'newer.jpg',mime:'image/jpeg',encoded:'AQ==',preview:'data:image/jpeg;base64,AQ==',sha256:'a'.repeat(64),bytes:1});release(new Response('unavailable',{status:503}));
 assert.equal(await opening,false);assert.equal(paths.length,0);
 assert.equal(await openRetainedView('tomato',session,path=>paths.push(path),()=>true,async()=>response(body('retained-tomato.txt'))),true);
 assert.equal(paths[0],'/tomato/live/jobs/'+pins.examples.tomato.requestId);
});
