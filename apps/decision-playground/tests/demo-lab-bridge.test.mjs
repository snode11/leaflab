import test from 'node:test';import assert from 'node:assert/strict';import {existsSync} from 'node:fs';
async function module(){assert.ok(existsSync(new URL('../demo-lab-bridge.mjs',import.meta.url)),'Guarded lab bridge missing');return import('../demo-lab-bridge.mjs');}
test('lab bridge selects and opens only allowlisted read-only destinations',async()=>{
 const {createLabBridge}=await module(),calls=[];let context={caseId:'flowers-74',sourceHash:'a'.repeat(64),locked:false};
 const bridge=createLabBridge({getContext:()=>({...context}),prepare:async id=>{calls.push(['prepare',id]);context.caseId=id;},open:async tool=>calls.push(['open',tool])});
 await bridge.open({scene:'lab',caseId:'flowers-74',sourceHash:'a'.repeat(64),tool:'tiles'});
 assert.deepEqual(calls,[['prepare','flowers-74'],['open','tiles']]);
 context.locked=true;await assert.rejects(()=>bridge.open({scene:'lab',caseId:'flowers-4',tool:'paint'}),/Finish|request/);
 assert.equal(calls.length,2);
});
test('wrong hashes, native commands and invented sources cannot silently open a tool',async()=>{
 const {createLabBridge}=await module(),calls=[],context={caseId:'flowers-74',sourceHash:'a'.repeat(64),locked:false};
 const bridge=createLabBridge({getContext:()=>context,prepare:async id=>{if(id!=='flowers-74')throw new Error('Source unavailable');},open:async tool=>calls.push(tool)});
 for(const request of [{scene:'lab',caseId:'flowers-74',tool:'run'}, {scene:'run',caseId:'flowers-74',tool:'tiles'}, {scene:'lab',caseId:'flowers-4',tool:'tiles'}, {scene:'lab',caseId:'flowers-74',sourceHash:'b'.repeat(64),tool:'tiles'}])await assert.rejects(()=>bridge.open(request));
 assert.deepEqual(calls,[]);
});
test('source loading is locked, while a permanent decode failure remains explicitly unavailable',async()=>{
 const m=await module();assert.equal(typeof m.labContext,'function');
 const source={id:'flowers-74',title:'Flower',image:{sha256:'a'.repeat(64)}};
 const loading=m.labContext({caseId:source.id,sourceLoading:true,photo:null},source,'/photo');assert.equal(loading.locked,true);assert.equal(loading.verified,false);
 const failed=m.labContext({caseId:source.id,sourceLoading:false,photo:null},source,'/photo');assert.equal(failed.locked,false);assert.equal(failed.verified,false);assert.equal(failed.sourceHash,undefined);assert.equal(failed.imageURL,null);
 const verified=m.labContext({caseId:source.id,photo:{sha256:source.image.sha256}},source,'/photo');assert.equal(verified.verified,true);assert.equal(verified.sourceHash,source.image.sha256);
});
test('answer anatomy opens the same source in read-only branch mode and rejects other tool substitutions',async()=>{
 const {createLabBridge}=await module(),calls=[],context={caseId:'upload-current',sourceHash:'a'.repeat(64),verified:true,locked:false};
 const bridge=createLabBridge({getContext:()=>context,prepare:async id=>calls.push(['prepare',id]),open:async(tool,mode)=>calls.push(['open',tool,mode])});await bridge.open({scene:'anatomy',caseId:context.caseId,sourceHash:context.sourceHash,tool:'compare'});assert.deepEqual(calls,[['prepare','upload-current'],['open','compare','branches']]);await assert.rejects(()=>bridge.open({scene:'anatomy',caseId:context.caseId,tool:'paint'}),/Unknown/);assert.equal(calls.length,2);
});
