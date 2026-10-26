import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {readTomatoReviewFixture} from './python-fixture';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {resolveRoute} from '../src/navigation';
import {LiveSession} from '../src/live';
import {Bench} from '../src/LivePages';

const root=fileURLToPath(new URL('../../../',import.meta.url));
function fixture(){return readTomatoReviewFixture(root);}
async function api(){assert.ok(existsSync(new URL('../src/tomato-review.ts',import.meta.url)),'The saved Tomato review client is missing');return import('../src/tomato-review');}
async function pages(){assert.ok(existsSync(new URL('../src/TomatoReview.tsx',import.meta.url)),'The real-case presentation is missing');return import('../src/TomatoReview');}
const props=(route:string,q='')=>({route,query:new URLSearchParams(q),navigate(){},onReceipt(){}});

test('saved Tomato client admits all exact cases without pooling the two cohorts',async()=>{
 const module=await api(),raw=fixture(),before=JSON.stringify(raw),data=module.validateTomatoReview(raw);
 assert.equal(data.historical.population,138);assert.equal(data.historical.photos.length,10);
 assert.equal(data.public_diagnostic.cases.length,10);assert.equal(data.public_diagnostic.summary.groups,7);
 assert.deepEqual(data.public_diagnostic.summary.by_class.late_blight,{n:7,correct:4});
 assert.equal(JSON.stringify(raw),before);
});
test('photo lookup requires the same full ID and original hash, never just an alias',async()=>{
 const module=await api(),data=module.validateTomatoReview(fixture()),photo=data.historical.photos.find(p=>p.alias==='T007')!;
 const record={alias:'T007',id:photo.image_id,original_sha256:photo.sha256};
 assert.equal(module.historicalPhotoFor(data,record)?.case_id,'E01');
 assert.equal(module.historicalPhotoFor(data,{...record,id:'different'}),undefined);
 assert.equal(module.historicalPhotoFor(data,{...record,original_sha256:'0'.repeat(64)}),undefined);
 assert.equal(module.historicalPhotoFor(data,{...record,alias:'T002'}),undefined);
});
test('malformed scores, source bindings, identity and hostile image routes fail closed',async()=>{
 const module=await api();
 for(const corrupt of [
  (v:any)=>v.live_inference=true,
  (v:any)=>v.public_diagnostic.cases.pop(),
  (v:any)=>v.public_diagnostic.cases[0].probabilities=[1,1,1],
  (v:any)=>v.public_diagnostic.cases[0].image_url='https://evil.example/image.jpg',
  (v:any)=>v.public_diagnostic.cases[0].predicted_label='late_blight',
  (v:any)=>v.public_diagnostic.summary.by_class.late_blight.correct=7,
  (v:any)=>v.historical.photos[0].image_url='/api/tomato-review/historical/T002.jpg',
  (v:any)=>v.source.pins['outputs/tomato_unseen/20261024/cohort.json']='0'.repeat(64),
 ]){const value=fixture();corrupt(value);assert.throws(()=>module.validateTomatoReview(value));}
});
test('loading saved evidence is GET-only and refuses failed responses',async()=>{
 const module=await api();let calls=0;
 const data=await module.loadTomatoReview((async(url,init)=>{calls++;assert.equal(url,'/api/tomato-review');assert.equal(init?.method,'GET');return new Response(JSON.stringify(fixture()),{status:200});}) as typeof fetch);
 assert.equal(calls,1);assert.equal(data.origin,'saved');
 await assert.rejects(()=>module.loadTomatoReview((async()=>new Response('{}',{status:503})) as typeof fetch));
});
test('new diagnostic route stays separate and retains an unknown case without substituting another',()=>{
 const resolved=resolveRoute('#/tomato/public-check?case=eppo-3022&task=flowers');
 assert.equal(resolved.kind,'public-check');assert.equal(resolved.scope,'tomato');
 assert.equal(resolved.query.get('case'),'eppo-3022');assert.equal(resolved.query.has('task'),false);
 assert.equal(resolveRoute('#/tomato/public-check?case=unknown').query.get('case'),'unknown');
 const board=resolveRoute('#/tomato/chapters/application-comparison/outcomes?view=ledger&inspect=open&record=abc&columns=identity');
 assert.equal(board.query.get('view'),'ledger');assert.equal(board.query.get('inspect'),'open');
 assert.equal(board.query.get('columns'),'identity');
});
test('Claim Test opening has the E02 recorded disagreement, scoped reference and saved comparison action',async()=>{
 const {TomatoOpening}=await pages(),page=html(<TomatoOpening navigate={()=>{}} choose={()=>{}} retained={()=>{}} openingExample={false} data={fixture()}/>);
 assert.match(page,/What evidence would make this answer trustworthy/);
 assert.match(page,/T013|E02/);assert.match(page,/Leaf mold/);assert.match(page,/Early blight/);
 assert.match(page,/\/api\/tomato-review\/historical\/T013.jpg/);assert.match(page,/Compare saved views/);assert.match(page,/Publisher reference: Leaf mold/);assert.doesNotMatch(page,/Reveal reference/);
 assert.match(page,/Follow the saved evidence/);assert.match(page,/public-photo check/);
 assert.doesNotMatch(page,/Closer photo|Confirm choice|Underside/);
});
test('public diagnostic explains all outcomes and tiers without claiming field accuracy or a fix',async()=>{
 const {PublicPhotoPage}=await pages(),data=fixture(),page=html(<PublicPhotoPage {...props('/tomato/public-check','case=eppo-3022')} data={data}/>);
 for(const text of ['Early blight','Late blight','Leaf mold','4 / 7','7 families','expert','not representative','Raw scores','No new inference'])assert.ok(page.includes(text),text);
 assert.match(page,/educational/);assert.match(page,/Andrea Minuto/);assert.match(page,/All 10 saved photographs/);
 const missing=html(<PublicPhotoPage {...props('/tomato/public-check','case=unknown')} data={data}/>);
 assert.match(missing,/not available/);assert.doesNotMatch(missing,/src="\/api\/tomato-review\/public\/eppo-3022/);
});
test('empty Bench still preserves current work and cannot submit from its new opening',()=>{
 let calls=0;const session=new LiveSession(async()=>{calls++;throw Error('No new requests');}),before=session.snapshot;
 const page=html(<Bench {...props('/tomato/live')} session={session} presentation/>);
 assert.match(page,/What evidence would make this answer trustworthy/);
 assert.equal(session.snapshot,before);assert.equal(calls,0);
});
test('opening with no admitted saved source does not stage a disease answer or a score',async()=>{
 const {TomatoOpening}=await pages(),page=html(<TomatoOpening navigate={()=>{}} choose={()=>{}} retained={()=>{}} openingExample={false}/>);
 assert.match(page,/Checking the exact retained photograph/);
 assert.doesNotMatch(page,/<strong>Late blight<\/strong>|<strong>Early blight<\/strong>|98\.22%/);
 assert.match(page,/awaiting source check/i);
});
test('normal launcher uses the repository build and a separate teammate workspace while preserving older sessions',()=>{
 const launcher=readFileSync(new URL('../Launch CONTACT.command',import.meta.url),'utf8');
 assert.match(launcher,/LEAF_PYTHON:-\$CONTACT_ROOT\/\.venv\/bin\/python/);
 assert.match(launcher,/CONTACT_WORKSPACE:-\$HOME\/\.local\/share\/leaflab\/contact-team-demo/);
 assert.match(launcher,/LEAFLAB_CONTACT_BUILD_ROOT:-\$CONTACT_ROOT\/src\/leaflab\/web\/contact/);
 assert.doesNotMatch(launcher,/kill|rm -|--restore/);
});
