import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';

async function moduleUnderTest(){
 assert.ok(existsSync(new URL('../src/evidence/Method.tsx',import.meta.url)),'Method Blueprint not implemented');
 return import('../src/evidence/Method.tsx');
}
const register=JSON.parse(readFileSync(new URL('../../../docs/finishing/2026-10-20/evidence-register.json',import.meta.url),'utf8'));
const envelope={register,source:{path:'test-register',sha256:'a'.repeat(64),bytes:1}} as any;
const props={route:'/method',query:new URLSearchParams(),navigate:()=>{},onReceipt:()=>{},envelope};
test('method selectors use Tomato deployment by default and remove irrelevant arms',async()=>{
 const {methodSelection,methodRoute}=await moduleUnderTest();
 assert.deepEqual(methodSelection(new URLSearchParams()),{context:'tomato',arm:null,layer:'deployment'});
 assert.deepEqual(methodSelection(new URLSearchParams('context=tomato')),{context:'tomato',arm:null,layer:'deployment'});
 assert.deepEqual(methodSelection(new URLSearchParams('context=fixed')),{context:'fixed',arm:'B',layer:'training'});
 assert.deepEqual(methodSelection(new URLSearchParams('context=tomato&arm=d&layer=deployment')),{context:'tomato',arm:null,layer:'deployment'});
 assert.equal(methodRoute({context:'adaptive',arm:'D',layer:'deployment'}),'/method?context=adaptive&layer=deployment');
 assert.deepEqual(methodSelection(new URLSearchParams('context=secret&arm=q&layer=run')),{context:'tomato',arm:null,layer:'deployment'});
});
test('fixed recipe makes the exact D intervention and probability mixture visible',async()=>{
 const {MethodBlueprint}=await moduleUnderTest();
 const html=renderToStaticMarkup(<MethodBlueprint {...props} query={new URLSearchParams('context=fixed&arm=d')}/>);
 for(const text of ['Schematic','0.5','pooled-detail','V stays matched','only inside R','1,700','1,114,194','953,474','224 × 224','448 × 448','576','Pull receipt']) assert.ok(html.includes(text),text);
 assert.equal((html.match(/data-method-detail=/g)||[]).length,9);
 assert.ok(!html.includes('<img'));assert.ok(!html.includes('data:image'));
 assert.match(html,/aria-pressed="true"[^>]*>D/);
 assert.equal((html.match(/class="method-optical-lane"/g)||[]).length,2);
 assert.match(html,/Schematic branch flow, not activations/);
});
test('deployment and alternate contexts never expose a historical-model run selector',async()=>{
 const {MethodBlueprint}=await moduleUnderTest();
 const deployed=renderToStaticMarkup(<MethodBlueprint {...props} query={new URLSearchParams('context=fixed&layer=deployment')}/>);
 assert.match(deployed,/Student only: one forward; no teacher or controller calls/);
 const tomato=renderToStaticMarkup(<MethodBlueprint {...props} query={new URLSearchParams('context=tomato')}/>);
 assert.ok(tomato.includes('1,223,465'));assert.ok(!tomato.includes('953,474'));assert.ok(tomato.includes('does not expose captured inputs'));
 assert.ok(!tomato.includes('data-method-detail'));
 const adaptive=renderToStaticMarkup(<MethodBlueprint {...props} query={new URLSearchParams('context=adaptive')}/>);
 assert.ok(adaptive.includes('5,100'));assert.ok(adaptive.includes('Cubic-additive'));assert.ok(adaptive.includes('not Study 1'));
 assert.ok(!adaptive.includes('data-fixed-arm'));
});
test('unavailable linked evidence keeps schematic instruction without verified source claims',async()=>{
 const {MethodBlueprint}=await moduleUnderTest();
 const html=renderToStaticMarkup(<MethodBlueprint {...props} envelope={undefined}/>);
 assert.ok(html.includes('Checking linked evidence'));assert.ok(html.includes('Schematic'));
 assert.ok(!html.includes('Pull receipt'));assert.ok(!html.includes('Run verified'));
});
test('known Flowers input inspector is offered only in a compatible method context',async()=>{
 const {MethodBlueprint}=await moduleUnderTest();
 const job='a'.repeat(32);
 assert.ok(renderToStaticMarkup(<MethodBlueprint {...props} query={new URLSearchParams('context=fixed')} completedFlowersJobId={job}/>).includes('Open captured inputs'));
 const retained=renderToStaticMarkup(<MethodBlueprint {...props} query={new URLSearchParams('context=fixed')} completedFlowersJobId={job}/>);
 assert.ok(retained.indexOf('method-table-wrap')<retained.indexOf('Open captured inputs'),'A held run does not add another toolbar above the recipe ledger');
 assert.ok(!renderToStaticMarkup(<MethodBlueprint {...props} completedFlowersJobId={job} query={new URLSearchParams('context=tomato')}/>).includes('Open captured inputs'));
 assert.ok(!renderToStaticMarkup(<MethodBlueprint {...props} completedFlowersJobId="../invalid"/>).includes('Open captured inputs'));
});
test('method composition gives one editorial question and discloses technical notes',async()=>{
 const {MethodBlueprint}=await moduleUnderTest();
 const html=renderToStaticMarkup(<MethodBlueprint {...props} query={new URLSearchParams('context=fixed')}/>);
 assert.match(html,/<h1[^>]*class="editorial-question"/);
 assert.equal((html.match(/What changed/g)||[]).length,1);
 assert.ok(!html.includes('class="method-intro"'));
 assert.match(html,/<details class="method-technical"><summary>Architecture, training budget and source scope/);
 assert.ok(html.indexOf('method-proof')<html.indexOf('method-technical'));
 assert.ok(html.indexOf('method-table-wrap')<html.indexOf('method-technical'));
 assert.ok(html.indexOf('method-table-wrap')<html.indexOf('method-objectives'),'The recipes precede the selected-term controls, not another toolbar');
});
test('method working context binds the current recipe and route without a specimen',async()=>{
 const {methodWorkingObject}=await moduleUnderTest();
 assert.equal(typeof methodWorkingObject,'function');
 const fixed=methodWorkingObject(new URLSearchParams('context=fixed&arm=d&layer=deployment'),'/method');
 assert.equal(fixed.id,'method:fixed');assert.equal(fixed.origin,'schematic');
 assert.equal(fixed.selection,'Recipe D · Deployment');
 assert.equal(fixed.returnTo,'/method?context=fixed&arm=d&layer=deployment');
 assert.equal(fixed.task,'flowers');assert.ok(!('thumbnail' in fixed));
 const tomato=methodWorkingObject(new URLSearchParams('context=tomato'),'/method');
 assert.equal(tomato.task,'tomato');assert.ok(!tomato.selection?.includes('Recipe'));
});
test('canonical method prefix owns its study even with a conflicting context selector',async()=>{
 const {methodSelection,methodRoute,methodWorkingObject}=await moduleUnderTest();
 assert.deepEqual(methodSelection(new URLSearchParams('context=fixed&arm=d'),'/tomato/method'),{context:'tomato',arm:null,layer:'deployment'});
 assert.deepEqual(methodSelection(new URLSearchParams('context=tomato'),'/flowers/method'),{context:'fixed',arm:'B',layer:'training'});
 assert.equal(methodRoute({context:'tomato',arm:null,layer:'training'},'/tomato/method'),'/tomato/method?layer=training');
 assert.equal(methodRoute({context:'adaptive',arm:'D',layer:'deployment'},'/flowers/method'),'/flowers/method?context=adaptive&layer=deployment');
 assert.equal(methodWorkingObject(new URLSearchParams('context=fixed'),'/tomato/method').task,'tomato');
});
test('canonical Tomato has no cross-study context control and Flowers limits its local choice',async()=>{
 const {MethodBlueprint}=await moduleUnderTest();
 const tomato=renderToStaticMarkup(<MethodBlueprint {...props} route="/tomato/method" query={new URLSearchParams('context=adaptive')}/>);
 assert.ok(!tomato.includes('<select'));assert.ok(tomato.includes('1,223,465'));assert.ok(!tomato.includes('data-method-detail'));
 const flowers=renderToStaticMarkup(<MethodBlueprint {...props} route="/flowers/method" query={new URLSearchParams()}/>);
 assert.ok(flowers.includes('<select'));assert.ok(!flowers.includes('<option value="tomato"'));assert.ok(flowers.includes('DINOv2'));
 assert.ok(flowers.includes('vision-only'));assert.ok(flowers.includes('not a general vision-language model'));
});

test('adaptive method explains the selection intervention without assigning a fixed-study objective',async()=>{
 const {MethodBlueprint}=await moduleUnderTest();
 const html=renderToStaticMarkup(<MethodBlueprint {...props} route="/flowers/method" query={new URLSearchParams('context=adaptive')}/>);
 for(const phrase of ['What changes: the choice, not the student loss','16 candidate crops','four teaching views','Same student and loss','not an additional interaction loss','compare the selectors'])assert.ok(html.includes(phrase),phrase);
 assert.ok(!html.includes('class="method-selected-objective"'),'The fixed-study V annotation must not be painted onto adaptive training');
 assert.match(html,/data-method-decision="adaptive"/);
});

test('method tells an audience what the schematic comparison can and cannot establish',async()=>{
 const {MethodBlueprint}=await moduleUnderTest();
 const fixed=renderToStaticMarkup(<MethodBlueprint {...props} query={new URLSearchParams('context=fixed')}/>);
 for(const phrase of ['Same compact student','Change the teaching, not the deployed architecture','The control tests the explanation'])assert.ok(fixed.includes(phrase),phrase);
 const tomato=renderToStaticMarkup(<MethodBlueprint {...props} query={new URLSearchParams()}/>);
 assert.ok(tomato.includes('A score is not a diagnosis'));
 assert.ok(tomato.includes('the saved comparison, not one upload'));
});
