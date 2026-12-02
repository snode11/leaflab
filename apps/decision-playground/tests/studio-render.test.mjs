import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const ui=await import('../studio-render.mjs').catch(()=>({}));
const need=key=>{assert.equal(typeof ui[key],'function',`${key} is an explicit rendered operation`);return ui[key];};
const reference={image_url:'/api/demo/field-guide/images/ref-0',credit:'Oxford Flowers 102 training photograph'};
const lens={seeds:[17,29,43],classes:Array.from({length:102},(_,id)=>({id,name:id===0?'<flower>':`Flower ${id}`,support:20,reference,fits:Object.fromEntries([17,29,43].map(s=>[s,{A:{correct:15,confusion:Array.from({length:102},(_,k)=>k===id?15:k===(id+1)%102?5:0)},B:{correct:14,confusion:Array.from({length:102},(_,k)=>k===id?14:k===(id+1)%102?6:0)},corrections:1,regressions:2}]))}))};
test('class field has 102 accessible photo choices without claiming test-case images',()=>{
 const x=need('classTiles')(lens,[0],0,'all');assert.equal((x.match(/data-lens-class=/g)||[]).length,102);
 assert.match(x,/Training reference/);assert.match(x,/&lt;flower&gt;/);assert.match(x,/aria-pressed="true"/);assert.doesNotMatch(x,/data:image/);
});
test('empty and unfavorable cohorts remain visible rather than becoming the complete study',()=>{
 const render=need('cohortFigures');
 assert.match(render({empty:true}),/Select a flower/);
 const x=render({empty:false,classCount:1,photos:20,decisions:60,seeds:[17,29,43],macro:{A:.75,B:.7},difference:-.05,corrections:3,regressions:6,bothCorrect:39,bothWrong:12});
 assert.match(x,/−5.00/);assert.match(x,/Regressions/);assert.match(x,/60/);assert.match(x,/20/);
});
test('error trails label training-reference destinations and keep the undisplayed remainder',()=>{
 const x=need('confusionHTML')(lens,0,'all');assert.match(x,/Where the wrong answers went/);
 assert.match(x,/15/);assert.match(x,/18/);assert.match(x,/data-to-class="1"/);assert.match(x,/not attention/);
});
test('case ledger offers actual branch replay only for exact seed17 and supported photo identities',()=>{
 const records=[{id:'b-a:17:4',image_id:4,seed:17,reference_class:76,outcome:'regression'},{id:'b-a:29:4',image_id:4,seed:29,reference_class:76,outcome:'correction'},{id:'b-a:17:999',image_id:999,seed:17,reference_class:76,outcome:'correction'}];
 const x=need('ledger')(records,0,Array(102).fill('flower'));
 assert.equal((x.match(/data-open-retained=/g)||[]).length,1);assert.match(x,/Original not included/);assert.match(x,/Saved reference-match facts/);
 assert.doesNotMatch(x,/<img/);
});
test('extension uses a bounded separate dialog and an explicit return to the unchanged photo bench',()=>{
 const x=need('extensionShell')();assert.match(x,/id="extension"/);assert.match(x,/Back to photo bench/);
 assert.match(x,/id="wall-balance"/);assert.match(x,/id="lens-seed"/);assert.match(x,/aria-live="polite"/);
});
test('tool switching keeps stable heading IDs across repeated openings',async()=>{
 const source=await readFile(new URL('../studio.mjs',import.meta.url),'utf8');
 assert.doesNotMatch(source,/q\('#extension-title'\)\.id\s*=/,'Do not destroy a selector used by later openings');
});
test('a combined cohort is headed by the selected classes, not one unrelated focused class',()=>{
 const f=need('selectionHeading');const x=f(lens,[0,1]);
 assert.match(x,/2 selected classes/);assert.match(x,/&lt;flower&gt;/);assert.match(x,/Flower 1/);
 assert.match(f(lens,Array.from({length:102},(_,i)=>i)),/All 102 flower classes/);
 assert.doesNotMatch(f(lens,[]),/<img/);
});
