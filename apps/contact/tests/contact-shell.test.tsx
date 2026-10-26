import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {Bench, ViewTable, ReadinessConsole} from '../src/LivePages.tsx';
import {Casebook, requireCases, requireCase, verifyCaseBytes} from '../src/Casebook.tsx';
import * as casebook from '../src/Casebook.tsx';
import {ReceiptPage, resolveReceipt,selectedFinding} from '../src/ReceiptPage.tsx';
import {parseRoute, modeForRoute,skipToWorkSurface,captureControl,restoreControl,receiptContextPath,receiptContextTitle} from '../src/navigation.ts';
import {LiveSession} from '../src/live.ts';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {detailFixture} from './tomato-fixture';

const props={route:'/bench',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{}};
test('hash route parsing uses safe selectors and neutral home without bytes',()=>{
  assert.equal(parseRoute('').route,'/'); assert.equal(parseRoute('').query.size,0);
  assert.equal(parseRoute('#/evidence/fixed?contrast=c-d').query.get('contrast'),'c-d');
  assert.equal(modeForRoute('/record/study%3Aflowers_fixed'),'Record');
});
test('canonical live routes own pending study even when a redundant query disagrees',()=>{
  const session=new LiveSession(async()=>({}));
  const page=html(<Bench {...props} route="/flowers/live" query={new URLSearchParams('task=tomato')} session={session}/>);
  assert.match(page,/What did the model see/);assert.ok(!page.includes('Early blight'));
});
test('empty Tomato Bench is an image-led instrument with an explicit action, not a staged result',()=>{
  const session=new LiveSession(async()=>({})); const page=html(<Bench {...props} session={session}/>);
  for(const text of ['Choose a tomato leaf photograph','Read the leaf','Run leaf','Choose image','Early blight','Late blight','Leaf mold','Local CPU'])assert.ok(page.includes(text),text);
  assert.ok(!page.includes('Live result'));assert.ok(!page.includes('<img'));assert.match(page,/disabled/);
});
test('unsupported View Table cannot fabricate any thumbnails or branch scores',()=>{
  const page=html(<ViewTable {...props} session={new LiveSession(async()=>({}))} jobId={'a'.repeat(32)}/>);
  assert.match(page,/completed Flowers|Loading known job/);assert.ok(!page.includes('<img'));
});
test('Readiness does not claim absence of a worker from absence of a known ID',()=>{
  const page=html(<ReadinessConsole {...props} session={new LiveSession(async()=>({}))}/>);
  for(const text of ['Can this session run?','No job is known to this page','Tomato','Flowers','3 of 816','408','projector'])assert.ok(page.includes(text),text);
  assert.ok(!page.includes('Cancel'));assert.ok(!page.includes('100%'));
});
test('direct unknown Receipt is readable and does not invent source or export',()=>{
  const page=html(<ReceiptPage {...props} receipt={undefined}/>);
  assert.match(page,/record.*not.*available|record.*unavailable/i);assert.ok(!page.includes('verified result'));
});
test('Casebook empty state identifies curated saved illustrations, never synthetic photos',()=>{
  const page=html(<Casebook {...props} session={new LiveSession(async()=>({}))}/>);
  assert.match(page,/One photograph. Two outcomes/);assert.match(page,/exposed validation/);assert.ok(!page.includes('data:image'));
});
const makeCase=()=>({id:'correction-685',category:'correction' as const,source_id:'685',origin:'saved_study_prediction',split:'validation',exposure:'exposed validation',
  reference:{class_id:1,display_name:'test reference'},image:{url:'/api/demo/cases/correction-685/image',sha256:'a'.repeat(64),bytes:1},
  baseline:{class_id:0,correct:false,model:{seed:17,selected_epoch:15}},candidate:{class_id:1,correct:true,model:{seed:17,selected_epoch:20}}});
test('saved case wrapper and pinned image route reject wrong identity before fresh run',()=>{
  const item=makeCase();const env={schema:'leaflab_demo_cases_v1',status:'complete',pair:{},cases:[item]};
  assert.equal(requireCases(env),env);assert.equal(requireCase({case:item},env,item.id),item);
  assert.throws(()=>requireCase(item,env,item.id));assert.throws(()=>requireCase({case:{...item,image:{...item.image,url:'file:///private'}}},env,item.id));
});
test('fresh case bytes must match source digest before becoming an upload',async()=>{
  await assert.rejects(()=>verifyCaseBytes(new Uint8Array([1]),makeCase()));
});
test('selected Casebook comparison presents one specimen, one reference and aligned retained outcomes',()=>{
  assert.equal(typeof casebook.CaseComparison,'function');
  const item=makeCase();item.baseline.class_id=0;item.candidate.class_id=1;const before=JSON.stringify(item);
  const page=html(React.createElement(casebook.CaseComparison,{item,onImageError:()=>{}}));
  assert.equal((page.match(/<img/g)||[]).length,1);assert.equal((page.match(/Dataset reference:/g)||[]).length,1);
  for(const text of ['paired-columns','Matches reference','Does not match reference','ordinary','view-matched','Same specimen'])assert.ok(page.includes(text),text);
  assert.equal(JSON.stringify(item),before);assert.ok(!page.includes('Run specimen'));
});
test('Casebook working object is saved, source-bound and rejects stale selected-case identity',()=>{
  assert.equal(typeof casebook.caseWorkingObject,'function');
  const item={...makeCase(),source_provenance:{path:'synthetic-test-source'}};
  const object=casebook.caseWorkingObject(item,'/cases/'+item.id+'?selection=retained');
  assert.equal(object?.id,'case:'+item.id);assert.equal(object?.origin,'saved');assert.equal(object?.population,item.exposure);
  assert.equal(object?.returnTo,'/cases/'+item.id+'?selection=retained');assert.equal(object?.source,item.source_provenance);
  assert.equal(casebook.caseWorkingObject(item,'/cases/another'),undefined);assert.equal(casebook.caseWorkingObject(undefined,'/cases'),undefined);
  assert.equal(casebook.caseWorkingObject(item,'/flowers/cases/'+item.id)?.returnTo,'/flowers/cases/'+item.id);
});
test('Receipt has focusable labelled section targets and readable unchanged data, without route-fragment navigation',()=>{
  const receipt={id:'catalog:synthetic',title:'Synthetic source test',origin:'saved' as const,task:'flowers',population:'Synthetic test only',data:{value:0.123456789},source:{path:'test/source.json'}};
  const page=html(<ReceiptPage {...props} route="/record/catalog%3Asynthetic" receipt={receipt}/>);
  for(let i=0;i<5;i++){
    assert.ok(page.includes('href="#receipt-'+i+'"'));assert.match(page,new RegExp('<section id="receipt-'+i+'"[^>]*tabindex="-1"[^>]*aria-labelledby="receipt-heading-'+i+'"'));
  }
  assert.ok(page.includes('0.123456789'));assert.match(page,/Complete retained record · unchanged values/);assert.ok(!page.includes('<details open'));
});
test('receipt resolver rejects unknown namespace without calling arbitrary API',async()=>{
  let calls=0;await assert.rejects(()=>resolveReceipt('private:secret',async()=>{calls++;return {};},new LiveSession(async()=>({}))));assert.equal(calls,0);
});
test('selected fixed finding retains contrast, population, interval role and non-equivalence',()=>{
  const study={id:'flowers_fixed',populations:{canonical:{images:6149,contrasts:{'C-D':{macro_interval:{point:.00176404,bounds:[-.001,.004],confidence:.9875},seed_photo_totals:{corrections:10,regressions:8}}}}},limitations:['Conditional on fitted seeds']};
  const finding=selectedFinding({id:'study:flowers_fixed',title:'Pairing control',origin:'saved',task:'flowers',population:'official test',data:study},new URLSearchParams('contrast=c-d&population=canonical&metric=macro_recall'));
  assert.match(finding.headline,/Pairing mechanism unresolved/);assert.ok(finding.facts.some(x=>x[1].includes('98.75%')));assert.ok(finding.facts.some(x=>x[1].includes('6149')));
  assert.ok(finding.facts.some(x=>x[1].includes('0.176404')));assert.match(finding.limitations.join(' '),/equivalence/);
});
test('skip link focuses the work surface without mutating the hash route',()=>{
  let prevented=false,focused=false,scrolled=false;
  skipToWorkSurface({preventDefault(){prevented=true;}},{focus(){focused=true;},scrollIntoView(){scrolled=true;}} as any);
  assert.ok(prevented&&focused&&scrolled);
});
test('receipt return identifies a newly mounted source control, not a disconnected node',()=>{
  const old={id:'',textContent:'Pull receipt',getAttribute:(k:string)=>k==='data-receipt-id'?'study:flowers_fixed':null};
  const key=captureControl(old as any);let focused=false;
  const fresh={...old,focus(){focused=true;}};
  assert.ok(restoreControl(key,{querySelectorAll:()=>[fresh],getElementById:()=>null} as any));assert.ok(focused);
});
test('real fixed receipt resolves through the admitted source adapter and keeps full export independent of filters',async()=>{
  const raw=readFileSync(new URL('../../../docs/finishing/2026-10-20/evidence-register.json',import.meta.url));
  const envelope={schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,source:{path:'docs/finishing/2026-10-20/evidence-register.json',bytes:raw.length,sha256:createHash('sha256').update(raw).digest('hex')},register:JSON.parse(raw.toString())};
  const receipt=await resolveReceipt('study:flowers_fixed',async()=>envelope,new LiveSession(async()=>({})));
  const page=html(<ReceiptPage {...props} route={'/record/'+encodeURIComponent(receipt.id)} query={new URLSearchParams('contrast=c-d&population=canonical&metric=macro_recall')} receipt={receipt}/>);
  for(const text of ['Pairing mechanism unresolved','98.75%','6149','percentage points','Population and method','not equivalence'])assert.ok(page.includes(text),text);
  assert.equal(receipt.exportLinks?.[0].href,'/api/completed-studies/export?format=json&study=flowers_fixed');
  assert.ok(!page.includes('<details open=""'));
});
test('a direct receipt has a meaningful source return route with score/metric selectors preserved',()=>{
  const path=receiptContextPath('study:flowers_fixed',new URLSearchParams('contrast=c-d&population=exact&metric=macro_recall&mode=control'));
  assert.match(path,/^\/flowers\/phases\/fixed\?/);assert.ok(path.includes('score=macro_recall'));assert.ok(path.includes('contrast=c-d'));assert.ok(path.includes('population=exact'));assert.ok(path.includes('mode=control'));
  assert.equal(receiptContextPath('case:correction-685',new URLSearchParams()),'/flowers/cases/correction-685');
});
test('an unavailable receipt route cannot reuse the previous receipt title in the footer',()=>{
  const previous={id:'study:flowers_fixed',title:'Controlled teaching comparison'};
  assert.equal(receiptContextTitle(previous,'study:flowers_fixed'),previous.title);
  assert.equal(receiptContextTitle(previous,'bridge:phase_ii_bridge'),'Requested record · not available in this page');
  assert.equal(receiptContextTitle(undefined,'bridge:phase_ii_bridge'),'Requested record · not available in this page');
});
test('direct and pulled bridge receipts retain the same bridge source pin and selected NLL scope',async()=>{
  const root=new URL('../../../',import.meta.url),read=(p:string)=>readFileSync(new URL(p,root));
  const pin=(p:string)=>({path:p,bytes:read(p).length,sha256:createHash('sha256').update(read(p)).digest('hex')});
  const register='docs/finishing/2026-10-20/evidence-register.json',bridgePath='outputs/final_demo/20261021/bridge-projection.json';
  const bridge={...JSON.parse(read(bridgePath).toString()),source:pin(bridgePath)};
  const envelope={schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,source:pin(register),register:JSON.parse(read(register).toString()),supplements:{flowers_adaptive_bridge:bridge}};
  const direct=await resolveReceipt('bridge:flowers_adaptive_bridge',async()=>envelope,new LiveSession(async()=>({})));
  const pulled={...direct,data:{record:bridge},source:bridge.source};
  const query=new URLSearchParams('view=exploratory&contrast=rel-vm&metric=nll');
  assert.deepEqual(direct.source,bridge.source);assert.deepEqual(selectedFinding(direct,query),selectedFinding(pulled,query));
  assert.ok(selectedFinding(direct,query).facts.some(([k,v])=>k==='Metric'&&v.includes('NLL')));
  assert.ok(selectedFinding(direct,query).facts.some(([k,v])=>k==='Interval'&&v.includes('95%')));
});
test('direct Tomato audit receipt resolves exact original ID through A’s admitted projection, never alias or image fallback',async()=>{
  const details=detailFixture(),row=details.tomato.audit.records[0],calls:string[]=[];
  const receipt=await resolveReceipt('tomato-record:'+row.id,async path=>{calls.push(path);return details;},new LiveSession(async()=>{throw Error('No model operation');}));
  assert.deepEqual(calls,['/api/contact-details']);assert.equal(receipt.id,'tomato-record:'+row.id);assert.equal(receipt.task,'tomato_three_disease');
  assert.equal(receipt.data,row);assert.equal(receipt.origin,'saved');assert.equal(receipt.source,details.tomato.audit.source);
  assert.ok(!JSON.stringify(receipt).includes('image_url'));
  await assert.rejects(()=>resolveReceipt('tomato-record:'+row.alias,async()=>details,new LiveSession(async()=>({}))));
  const missing={...details,tomato:{...details.tomato,audit:null,sources:[]}};
  await assert.rejects(()=>resolveReceipt('tomato-record:'+row.id,async()=>missing,new LiveSession(async()=>({}))));
});
