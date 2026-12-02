import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/research.mjs',import.meta.url);
const c=existsSync(url)?await import(url):{};
const unavailable={schema_version:1};
function setup(api,extras={}){
  const handlers={},opened=[],notices=[];
  const main={innerHTML:'',querySelector(){return null;},querySelectorAll(){return [];},
    addEventListener(name,fn){handlers[name]=fn;}};
  assert.equal(typeof c.createResearch,'function');
  const w=c.createResearch({api,main,notice:(...args)=>notices.push(args),
    navigate:page=>opened.push(page),...extras});
  return {main,handlers,opened,notices,w};
}
test('enter and explicit refresh are GET only; changing sections and sources does not fetch',async()=>{
  const calls=[];const {w}=setup(async(path,options)=>{calls.push([path,options]);return unavailable;});
  await w.enter();w.setSource('plantseg');w.setSection('timing');
  assert.equal(calls.length,1);await w.enter();
  assert.deepEqual(calls,[['/api/research/snapshot',undefined],['/api/research/snapshot',undefined]]);
  assert.throws(()=>w.setSource('../../private'),/source/);
  assert.throws(()=>w.setSection('jobs'),/section/);
});
test('a response after leaving cannot replace another page or retained state',async()=>{
  let resolve;let active=true;
  const {w,main}=setup(()=>new Promise(r=>resolve=r),{isActive:()=>active});
  const pending=w.enter();w.leave();active=false;main.innerHTML='Saved Inspector report';
  resolve(unavailable);await pending;
  assert.equal(main.innerHTML,'Saved Inspector report');assert.equal(w.state.snapshot,null);
});
test('transport failure is sanitized and does not retry or retain stale numbers',async()=>{
  let calls=0;const {w,main,notices}=setup(async()=>{calls++;throw Error('/private/secret');});
  await w.enter();assert.equal(calls,1);assert.equal(w.state.snapshot,null);
  assert.match(main.innerHTML,/Research evidence unavailable/);
  assert.doesNotMatch(main.innerHTML,/private\/secret/);
  assert.doesNotMatch(JSON.stringify(notices),/private\/secret/);
});
test('overlapping explicit refreshes only accept the latest response',async()=>{
  const resolvers=[];const {w}=setup(()=>new Promise(r=>resolvers.push(r)));
  const first=w.enter(),second=w.enter();
  const latest={schema_version:1,marker:'latest'};resolvers[1](latest);await second;
  resolvers[0]({schema_version:1,marker:'old'});await first;
  assert.equal(w.state.snapshot,latest);assert.equal(w.state.loading,false);
});
test('keyboard focus survives a section or source re-render',async()=>{
  const {w,main}=setup(async()=>unavailable);await w.enter();
  const focused={dataset:{researchAction:'source',id:'plantseg'}};let refocused=0;
  main.querySelector=()=>focused;
  main.querySelectorAll=()=>[{dataset:{researchAction:'source',id:'plantseg'},
    focus:options=>{assert.deepEqual(options,{preventScroll:true});refocused++;}}];
  w.setSource('plantseg');assert.equal(refocused,1);
});
test('a selected evidence download uses one fixed GET URL and attachment name',async()=>{
  assert.equal(typeof c.downloadResearchDocument,'function');
  const bytes=new TextEncoder().encode('policy,panel\nsynthetic,all\n');
  const calls=[],saved=[];
  await c.downloadResearchDocument('second-opinion-all-arms',async(path,options)=>{
    calls.push([path,options]);return {ok:true,
      headers:{get:name=>name==='Content-Length'?String(bytes.length):'text/csv; charset=utf-8'},
      arrayBuffer:async()=>bytes.buffer};
  },(...args)=>saved.push(args));
  assert.deepEqual(calls,[['/api/research/documents/second-opinion-all-arms',{method:'GET',credentials:'same-origin'}]]);
  assert.equal(saved.length,1);assert.equal(saved[0][2],'second-opinion-all-arms.csv');
  await assert.rejects(()=>c.downloadResearchDocument('../../private',async()=>assert.fail('Unknown ID fetched')),/Unknown/);
});
test('the browser save holds its object URL through download dispatch and then releases it',async()=>{
  const previous={document:globalThis.document,timer:globalThis.setTimeout,
    create:URL.createObjectURL,revoke:URL.revokeObjectURL};
  const events=[];let release,delay;
  try{
    URL.createObjectURL=()=>{events.push('create');return 'blob:generated';};
    URL.revokeObjectURL=url=>events.push(['revoke',url]);
    globalThis.setTimeout=(fn,ms)=>{release=fn;delay=ms;};
    globalThis.document={body:{append:()=>events.push('append')},
      createElement:()=>({click:()=>events.push('click'),remove:()=>events.push('remove')})};
    const bytes=new TextEncoder().encode('Generated narrative');
    await c.downloadResearchDocument('core-narrative',async()=>({ok:true,
      headers:{get:n=>n==='Content-Length'?String(bytes.length):'text/plain; charset=utf-8'},
      arrayBuffer:async()=>bytes.buffer}));
    assert.deepEqual(events,['create','append','click','remove']);
    assert.ok(delay>=1000,'do not revoke the URL in the same immediate task as dispatch');
    release();assert.deepEqual(events.at(-1),['revoke','blob:generated']);
  }finally{
    globalThis.document=previous.document;globalThis.setTimeout=previous.timer;
    URL.createObjectURL=previous.create;URL.revokeObjectURL=previous.revoke;
  }
});
test('unsafe document responses are refused before a save or retry',async()=>{
  assert.equal(typeof c.downloadResearchDocument,'function');
  for(const [ok,length,mime,size] of [[false,'3','text/plain; charset=utf-8',3],
    [true,null,'text/plain; charset=utf-8',3],[true,'40000','text/plain; charset=utf-8',3],
    [true,'3','text/html',3],[true,'4','text/plain; charset=utf-8',3],[true,'0','text/plain; charset=utf-8',0]]){
    let saved=0,calls=0;
    await assert.rejects(()=>c.downloadResearchDocument('core-narrative',async()=>{
      calls++;return {ok,headers:{get:n=>n==='Content-Length'?length:mime},
        arrayBuffer:async()=>new Uint8Array(size).buffer};
    },()=>saved++),/unavailable/);
    assert.equal(saved,0);assert.equal(calls,1);
  }
});
test('duplicate pending download clicks perform only one transfer',async()=>{
  let finish,downloads=0;const {w}=setup(async()=>unavailable,{download:()=>{
    downloads++;return new Promise(r=>finish=r);}});
  await w.enter();assert.equal(downloads,0);
  const first=w.downloadDocument('core-narrative');await w.downloadDocument('core-narrative');
  assert.equal(downloads,1);finish();await first;assert.equal(w.state.downloading,'');
});
test('a failed selected document preserves snapshot and permits a later explicit click',async()=>{
  const snapshot={schema_version:1};let attempts=0;
  const {w,notices}=setup(async()=>snapshot,{download:async()=>{attempts++;throw Error('/private/path');}});
  await w.enter();await w.downloadDocument('core-narrative');
  assert.equal(w.state.snapshot,snapshot);assert.equal(attempts,1);
  assert.match(notices.at(-1)[0],/document unavailable/i);
  assert.doesNotMatch(JSON.stringify(notices),/private\/path/);
  await w.downloadDocument('core-narrative');assert.equal(attempts,2);
});
test('Inspector action navigates to the existing page without saving or scheduling work',async()=>{
  const calls=[];const {w,handlers,opened}=setup(async(path)=>{calls.push(path);return unavailable;});
  await w.enter();handlers.click({target:{closest:()=>({dataset:{researchAction:'inspector'}})}});
  await Promise.resolve();assert.deepEqual(opened,['inspector']);
  assert.deepEqual(calls,['/api/research/snapshot']);
});
