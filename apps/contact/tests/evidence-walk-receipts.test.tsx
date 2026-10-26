import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {SourceReader,sourceChoices} from '../src/walk/SourceReader';
import {ExportPanel} from '../src/walk/ExportPanel';
import {resultReceipt} from '../src/components';
import {ReceiptPage,selectedFinding} from '../src/ReceiptPage';
import {LiveSession,sha256} from '../src/live';
import {prepareCaseOriginal,type SavedCase} from '../src/Casebook';
import pins from '../src/walk/data/pins.json';

test('receipt reader names supplied copies and never turns a private locator into a read action',()=>{
 const markup=html(<SourceReader source={{path:'/private/key'}} receiptId="study:flowers_fixed"/>);
 assert.match(markup,/Read supplied source reports/);assert.match(markup,/not an arbitrary local-file browser/);
 assert.ok(!markup.includes('/private/key'));assert.match(markup,/FLOWERS102_FINAL_TEST_FINDINGS/);
 assert.equal(sourceChoices({},'study:flowers_fixed')[0],'docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md');
 const exported=html(<ExportPanel text="exact source" name="one.txt" scope="This one report only"/>);
 assert.match(exported,/Show selectable exact text/);assert.match(exported,/This one report only/);
 const unmatched=html(<SourceReader source={{path:'/private/not-supplied.md'}} receiptId="job:abc"/>);
 assert.match(unmatched,/No matching supplied report text/);assert.match(unmatched,/Choose a report explicitly/);
});
test('retained example receipts preserve historical result bytes while disclosing presentation provenance',()=>{
 const raw=JSON.parse(readFileSync(new URL('../src/walk/data/retained-tomato.txt',import.meta.url),'utf8')),session=new LiveSession();
 session.admitRetained(raw,{...pins.examples.tomato,task:'tomato'});const a=session.snapshot.attempts[0],r=resultReceipt(raw,true,a),before=JSON.stringify(raw);
 const markup=html(<ReceiptPage route={'/tomato/records/'+encodeURIComponent(r.id)} query={new URLSearchParams()} navigate={()=>{}} onReceipt={()=>{}} receipt={r}/>);
 assert.match(markup,/Retained example/);assert.match(markup,/no new model run/);assert.ok(!markup.includes('Fresh run'));
 assert.equal(r.data,raw);assert.equal(JSON.stringify(raw),before);
});
test('Use this original prepares exact pinned bytes without submitting inference',async()=>{
 const bytes=new Uint8Array([1,2,3]),item={image:{url:'/api/demo/cases/fixture/image',sha256:await sha256(bytes),bytes:3},source_id:'fixture'} as SavedCase;
 let calls=0;const image=await prepareCaseOriginal(item,async(path,options)=>{calls++;assert.equal(path,item.image.url);assert.ok(!options?.method||options.method==='GET');return new Response(bytes,{headers:{'Content-Type':'image/jpeg'}});});
 assert.equal(image.sha256,item.image.sha256);assert.equal(image.encoded,'AQID');assert.equal(calls,1);
 await assert.rejects(prepareCaseOriginal(item,async()=>new Response(new Uint8Array([3,2,1]),{headers:{'Content-Type':'image/jpeg'}})),/did not match/);
});
test('a selected fixed class receipt keeps its population and printed per-seed detail separate from aggregate intervals',()=>{
 const register=JSON.parse(readFileSync(new URL('../../../docs/finishing/2026-10-20/evidence-register.json',import.meta.url),'utf8'));
 const receipt={id:'study:flowers_fixed',title:'Fixed teaching',origin:'saved' as const,task:'flowers',population:'Official test',data:register.studies[1]};
 const finding=selectedFinding(receipt,new URLSearchParams('population=exact&contrast=c-d&class_id=43&seed=29'));
 assert.ok(finding.facts.some(([key,value])=>key==='Selected class'&&value.includes('43')));
 assert.ok(finding.facts.some(([key,value])=>key==='Class population'&&value.includes('6,145')));
 assert.ok(finding.facts.some(([key,value])=>key==='Class seed 29'&&value.includes('corrected')&&value.includes('pp')));
 assert.ok(finding.limitations.some(x=>x.includes('Printed class values')));
});
