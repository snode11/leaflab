import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {Bench,ReadinessConsole} from '../src/LivePages';
import {ReceiptPage} from '../src/ReceiptPage';
import * as receipts from '../src/ReceiptPage';
import {LiveSession,type DemoResult,type PreparedImage} from '../src/live';

const props={route:'/tomato/live',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},presentation:true};
function retained(){
 const raw=JSON.parse(readFileSync(new URL('../../../outputs/contact_redesign/20261022/study-first/session-preservation/flowers-b3d6fa0a49bf4f8ebfcd76213157be6a.json',import.meta.url)).toString());
 return (raw.result??raw) as DemoResult;
}
test('Studio Tomato entry waits for its source, shows no staged prediction and preserves explicit local operation',()=>{
 let calls=0;const session=new LiveSession(async()=>{calls++;return {};});
 const markup=html(<Bench {...props} session={session}/>);
 assert.match(markup,/tomato-question-opening/);
 assert.match(markup,/Checking the exact retained photograph/);
 assert.doesNotMatch(markup,/<strong>Early blight<\/strong>|<strong>Late blight<\/strong>|data-origin="illustration"/);
 assert.match(markup,/Choose a local Tomato specimen image/);
 assert.match(markup,/Start with Tomato/);
 assert.match(markup,/No healthy or unknown class|no healthy or unknown class/);
 assert.ok(!markup.includes('run-button'));assert.equal(calls,0);
 assert.ok(!markup.includes('Fresh run'));
});
test('the same held Bench original keeps display zoom across remounts without retaining another image or calling an API',async()=>{
 const {specimenDisplay}=await import('../src/studio/specimen-display');
 let calls=0;const session=new LiveSession(async()=>{calls++;return {};});
 const image:PreparedImage={name:'display-fixture.jpg',mime:'image/jpeg',encoded:'AQ==',sha256:'a'.repeat(64),preview:'data:image/jpeg;base64,AQ==',bytes:1};
 session.selectPrepared(image);const before=JSON.stringify(session.snapshot),memory=specimenDisplay(session);
 memory.set(image,{fit:false,zoom:1.75});
 for(let mount=0;mount<2;mount++){
  const markup=html(<Bench {...props} session={session}/>);
  assert.match(markup,/specimen-viewport native-image/);
  assert.match(markup,/Native 175%/);
 }
 assert.deepEqual(memory.get(image),{fit:false,zoom:1.75});
 assert.deepEqual(specimenDisplay(new LiveSession()).get(image),{fit:true,zoom:1});
 assert.deepEqual(memory.get({...image}),{fit:true,zoom:1});
 const external=memory.get(image);external.zoom=4;
 assert.equal(memory.get(image).zoom,1.75);
 assert.throws(()=>memory.set(image,{zoom:Infinity}));
 assert.throws(()=>memory.set(image,{zoom:4.25}));
 assert.equal(JSON.stringify(session.snapshot),before);assert.equal(calls,0);
});
test('a recovered result in Readiness is explicitly saved, not fresh inference in this page',async()=>{
 const r=retained(),before=JSON.stringify(r);
 const session=new LiveSession(async()=>({id:r.request_id,task_id:'flowers',status:'completed',result:r}));
 await session.recover(r.request_id);
 const markup=html(<ReadinessConsole {...props} route="/system" session={session}/>);
 assert.match(markup,/Last retained result/);assert.match(markup,/Saved run · completed/);
 assert.ok(!markup.includes('Last actual inference in this page:'));
 assert.equal(JSON.stringify(r),before);
});
test('an unavailable receipt offers explicit study choices and source research without guessing Flowers',()=>{
 const markup=html(<ReceiptPage {...props} route="/research/records/catalog%3Amissing"/>);
 for(const label of ['Open Tomato','Open Flowers','Open research records'])assert.ok(markup.includes(label),label);
 assert.ok(!markup.includes('Open Bench'));
});
test('receipt reference contains exact source locators and pins without mutating its record',()=>{
 const receipt={id:'catalog:example',title:'Example retained record',origin:'saved' as const,task:'flowers',population:'fixture only',data:{x:1},source:{path:'docs/research/example.md',sha256:'a'.repeat(64)}};
 const before=JSON.stringify(receipt),format=(receipts as any).receiptReference;
 assert.equal(typeof format,'function');
 const reference=format(receipt);
 assert.match(reference,/catalog:example/);assert.match(reference,/docs\/research\/example.md/);assert.ok(reference.includes('a'.repeat(64)));
 assert.equal(JSON.stringify(receipt),before);
 const markup=html(<ReceiptPage {...props} route="/research/records/catalog%3Aexample" receipt={receipt}/>);
 assert.match(markup,/Source identities and locators/);
 assert.match(markup,/Original report text is not embedded/);
});
test('pale Studio surfaces retain readable provenance and the narrow primary row fits all three workspaces',()=>{
 const css=readFileSync(new URL('../src/studio/live-surfaces.css',import.meta.url),'utf8');
 assert.match(css,/\.research-studio \.case-photo figcaption\s*\{[^}]*color:\s*var\(--ink\)/);
 assert.match(css,/\.research-studio \.lane-reason\s*\{[^}]*color:\s*var\(--muted\)/);
 const shell=readFileSync(new URL('../src/studio/studio-shell.css',import.meta.url),'utf8');
 assert.match(shell,/\.studio-primary\s*\{[^}]*grid-template-columns:\s*repeat\(3,minmax\(0,1fr\)\)/);
});
