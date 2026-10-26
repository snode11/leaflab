import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {Bench} from '../src/LivePages';
import {LiveSession,type DemoResult,type PreparedImage} from '../src/live';

const props={route:'/tomato/live',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},presentation:true};
function recorded():DemoResult {
 const data=JSON.parse(readFileSync(new URL('../../../outputs/contact_redesign/20261022/study-first/session-preservation/flowers-b3d6fa0a49bf4f8ebfcd76213157be6a.json',import.meta.url),'utf8'));
 return data.result??data;
}
test('Evidence Walk empty Tomato bench opens with the research promise and separate retained evidence',()=>{
 let calls=0;const session=new LiveSession(async()=>{calls++;return {};});
 const markup=html(<Bench {...props} session={session}/>);
 assert.match(markup,/What evidence would make this answer trustworthy/);
 assert.match(markup,/tomato-question-opening/);
 assert.match(markup,/Checking the exact retained photograph/);
 assert.match(markup,/Follow the saved evidence/);
 assert.match(markup,/Open retained example/);
 for(const label of ['public-photo check','Flowers teaching','adaptive finding'])assert.ok(markup.includes(label));
 assert.ok(!markup.includes('Fresh run'));assert.equal(calls,0);
});
test('an admitted upload owns the Tomato workbench without keeping decorative art behind its prediction',()=>{
 const session=new LiveSession(async()=>{throw Error('No request');});
 const image:PreparedImage={name:'chosen.jpg',mime:'image/jpeg',encoded:'AQ==',preview:'data:image/jpeg;base64,AQ==',sha256:'a'.repeat(64),bytes:1};
 session.selectPrepared(image);
 const markup=html(<Bench {...props} session={session}/>);
 assert.match(markup,/Chosen image · no result yet/);
 assert.ok(!markup.includes('walk-opening'));
 assert.ok(!markup.includes('walk-botanical-tomato'));
 assert.equal(session.snapshot.image,image);
});
test('retained presentation admission preserves raw result and pending bytes without any native request',()=>{
 let calls=0;const session=new LiveSession(async()=>{calls++;return {};});
 const raw=recorded(),before=JSON.stringify(raw),pending:PreparedImage={name:'other.jpg',mime:'image/jpeg',encoded:'AQ==',preview:'data:image/jpeg;base64,AQ==',sha256:'a'.repeat(64),bytes:1};
 session.selectPrepared(pending);
 assert.equal(typeof (session as any).admitRetained,'function');
 const source={id:'fixture-flowers',path:'retained-qa-flowers-response.json',sha256:'b'.repeat(64),task:'flowers',requestId:raw.request_id,modelId:raw.model.id,inputSha256:raw.input.sha256};
 (session as any).admitRetained(raw,source);
 const a=session.snapshot.attempts.find(x=>x.command===raw.request_id)!;
 assert.equal((a as any).presentationOrigin,'retained');
 assert.equal(a.recovered,true);assert.equal(a.image,undefined);
 assert.equal(a.result,raw);assert.equal(JSON.stringify(raw),before);
 assert.equal(session.snapshot.image,pending);assert.equal(session.snapshot.task,'tomato');
 assert.equal(calls,0);
 assert.throws(()=>(session as any).admitRetained({...raw,task_id:'tomato'},source));
 assert.equal(session.snapshot.attempts.length,1);
});
test('even identical example bytes cannot answer a pending upload; explicit recorded-result route still works',()=>{
 let calls=0;const session=new LiveSession(async()=>{calls++;return {};});const raw=recorded();
 const image:PreparedImage={name:'same-photo.jpg',mime:'image/jpeg',encoded:'AQ==',preview:'data:image/jpeg;base64,AQ==',sha256:raw.input.sha256,bytes:1};
 session.setTask('flowers');session.selectPrepared(image);
 session.admitRetained(raw,{id:'same-source',path:'recorded-flowers.json',sha256:'b'.repeat(64),task:'flowers',requestId:raw.request_id,modelId:raw.model.id,inputSha256:raw.input.sha256});
 const markup=html(<Bench {...props} route="/flowers/live" session={session}/>);
 assert.ok(markup.includes('Chosen image · no result yet'),'an example must not answer the selected image');assert.ok(!markup.includes('class="bench-result"'));
 assert.equal(session.current(),undefined);assert.equal(session.snapshot.image,image);
 const explicit=html(<Bench {...props} route={'/flowers/live/jobs/'+raw.request_id} jobId={raw.request_id} session={session}/>);
 assert.match(explicit,/Retained example · recorded result/);assert.match(explicit,/class="bench-result"/);assert.equal(calls,0);
});
