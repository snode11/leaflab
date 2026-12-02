import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as render from '../render.mjs';
const p=(a,b)=>[a,b,...Array(100).fill(0)];
const m=(a,b)=>({branches:{overview_probabilities:a,detail_probabilities:b},prediction:{probabilities:a.map((v,i)=>(v+b[i])/2)}});
const c={id:'flowers-74',imageId:74,image:{url:'assets/flowers-74.jpg',width:667,height:500},reference:{class_id:0,display_name:'Source flower'},models:{A:m(p(.8,.2),p(.2,.8)),B:m(p(.9,.1),p(.7,.3))},views:Array.from({length:10},(_,i)=>({index:i,data_base64:'fixture'+i,bounds:i?[0,0,334,250]:[0,0,667,500]}))};
const names=Array.from({length:102},(_,i)=>i===0?'Source flower':'Other '+i);

test('shell exposes one bench and no page-tour progression',()=>{
 assert.equal(typeof render.shell,'function'); const html=render.shell();
 assert.match(html,/Decision Playground/);assert.match(html,/type="range"/);
 assert.match(html,/Pull apart/);assert.match(html,/50\/50/);assert.doesNotMatch(html,/Next page|data-presentation-stop/);
});
test('the main balance is an always-visible operable dock, not buried below charts',()=>{
 const html=render.shell();
 assert.match(html,/class="balance-dock"/);
 assert.equal((html.match(/id="balance"/g)||[]).length,1);
 assert.match(html,/Change the mix—not the pixels/);
});
test('the photograph itself is a native operable input, not only a decorated picture',()=>{
 assert.match(render.shell(),/<button class="original-wrap"[^>]*data-action="split"/);
});
test('the workbench reserves a scrollport above the dock so controls cannot hide beneath it',()=>{
 const css=readFileSync(new URL('../dock.css',import.meta.url),'utf8');
 assert.match(css,/#app\s*\{[^}]*height:calc\(100dvh - var\(--dock-height/);
 assert.match(css,/#app\s*\{[^}]*overflow-y:auto/);
 const app=readFileSync(new URL('../app.mjs',import.meta.url),'utf8');
 assert.match(app,/ResizeObserver/);
});
test('both model cards use actual arithmetic and preserve the reference distinction',()=>{
 assert.equal(typeof render.results,'function'); const html=render.results(c,.25,names,[]);
 assert.match(html,/What-if/);assert.match(html,/65\.00/);assert.match(html,/Ordinary teaching/);
 assert.match(html,/View-matched/);assert.match(html,/Does not match/);assert.match(html,/Matches reference/);
 assert.match(render.results(c,.5,names,[]),/Recorded 50\/50/);
});
test('a small class lead is visible instead of suggesting a decisive answer',()=>{
 const html=render.results(c,.5,names,[]);
 assert.match(html,/Exact tie/);
});
test('a tiny positive higher-ID lead is a near-tie, not an exact lower-ID tie',()=>{
 const values=p(.5-1e-12,.5+1e-12),context={...c,models:{...c.models,A:m(values,values)}};
 const html=render.results(context,.5,names,[]);
 assert.match(html,/data-model="A" data-winner="1"/);
 assert.match(html,/Near tie/);assert.doesNotMatch(html,/Exact tie/);
});
test('selected capture pixels have their own decode and latest-selection guard',()=>{
 const app=readFileSync(new URL('../app.mjs',import.meta.url),'utf8');
 assert.match(app,/await \$\('#capture-image'\)\.decode\(\)/);
 assert.match(app,/captureGeneration/);
});
test('all102 class rows retain IDs through comparison and escape content',()=>{
 assert.equal(typeof render.classRows,'function');const html=render.classRows(c,.5,names);
 assert.equal((html.match(/data-class-row=/g)||[]).length,102);
 assert.match(html,/data-class-row="101"/);
 assert.doesNotMatch(render.classRows(c,.5,['<script>','x',...names.slice(2)]),/<script>/);
});
test('view strip has ten exact images and selection does not invent tile scores',()=>{
 assert.equal(typeof render.captures,'function');const html=render.captures(c,3);
 assert.equal((html.match(/data-capture=/g)||[]).length,10);
 assert.match(html,/fixture3/);assert.match(html,/aria-pressed="true"/);
 assert.doesNotMatch(html,/attention|tile probability/);
});
