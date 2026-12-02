import test from 'node:test';
import assert from 'node:assert/strict';
import {connectPaint} from '../workshop-paint.mjs';
import {connectTiles} from '../workshop-tiles.mjs';
import {connectReel,connectComparison} from '../workshop-reel.mjs';
import {emptyMask,stroke,paintPlan} from '../workshop-paint-model.mjs';
import {IDENTITY,SCATTER,tilePlan} from '../workshop-tiles-model.mjs';

// Generated records and DOM ports only. Decoders never read image bytes.
async function withWorkbench(run){
 const source={id:'generated',image:{sha256:'a'.repeat(64),width:300,height:240},reference:{class_id:0}},names=Array.from({length:102},(_,i)=>'Class '+i);
 const nodes=new Map(),roots=new Map(),box=()=>({left:0,top:0,right:256,bottom:256,width:256,height:256});
 function element(id){return {id,hidden:false,disabled:false,textContent:'',innerHTML:'',value:'',dataset:{},style:{setProperty(){}},classList:{toggle(){},add(){},remove(){}},setAttribute(k,v){this[k]=v;},removeAttribute(k){delete this[k];},getAttribute(k){return this[k];},focus(){},click(){this.onclick?.();},setPointerCapture(){},scrollIntoView(){},decode:async()=>{},getContext:()=>({drawImage(){}}),getBoundingClientRect:box,parentElement:{getBoundingClientRect:box},querySelector:s=>get(id+':'+s),querySelectorAll:()=>[],closest:()=>get('run-row')};}
 function get(id){if(!nodes.has(id))nodes.set(id,element(id));return nodes.get(id);}
 function root(id){if(!roots.has(id)){const events=new Map(),r=element(id);Object.assign(r,{open:false,querySelector:s=>s.startsWith('.reel-filmstrip')?null:get(id+':'+s),addEventListener(type,fn){if(!events.has(type))events.set(type,[]);events.get(type).push(fn);},showModal(){this.open=true;},close(){if(!this.open)return;this.open=false;for(const fn of events.get('close')||[])fn();}});roots.set(id,r);}return roots.get(id);}
 const mask=stroke(emptyMask(),[128,128],[128,128],16,true,source.image.width/source.image.height);
 const requests=[{case_id:source.id,kind:'original',bounds:null},{case_id:source.id,kind:'control',bounds:null},paintPlan(source,mask,'paint_keep').at(-1),tilePlan(source,IDENTITY).at(-1),tilePlan(source,SCATTER).at(-1)];
 const rows=requests.map((request,i)=>{const probabilities=[i===3?.9:i===4?.6:.8,i===3?.1:i===4?.4:.2,...Array(100).fill(0)];return {id:(i+1).toString(16).repeat(32),status:'completed',source_sha256:source.image.sha256,rgb_sha256:'e'.repeat(64),request,dimensions:[300,240],result:{models:Object.fromEntries(['A','B'].map((arm,j)=>[arm,{model:{checkpoint_sha256:(j?'c':'b').repeat(64)},prediction:{class_id:0,probabilities},branches:{overview_probabilities:probabilities,detail_probabilities:probabilities}}]))}};});
 const state={caseId:source.id,photo:{sha256:source.image.sha256},bounds:[60,48,240,192],reduced:true,selected:rows[0].id,records:new Map(rows.map(r=>[r.id,r])),server:{cases:[source],rows,remaining:0,limit:128,ready:{ready:false}}},executions=[];
 const globals={document:{querySelector:s=>['#paint-lab','#tile-lab','#response-reel','#model-duel'].includes(s)?root(s):get(s),addEventListener(){}},requestAnimationFrame:()=>1,cancelAnimationFrame(){},matchMedia:()=>({matches:true}),Image:class{async decode(){throw Error('Generated no-I/O image decoder');}}};
 const previous=new Map(Object.keys(globals).map(key=>[key,Object.getOwnPropertyDescriptor(globalThis,key)]));Object.assign(globalThis,globals);
 const options={state,current:()=>source,names:()=>names,photo:()=>({}),remember(){},show(row){state.selected=row.id;},inspect(){},say(message){throw Error(message);},execute(){executions.push('execute');},run(){executions.push('run');},recover(){},openTool(){},restoreTrial(){}};
 const apps={paint:connectPaint(options),tiles:connectTiles(options),reel:connectReel(options),compare:connectComparison(options)};
 try{await run({state,rows,apps,executions,node:(panel,id)=>root(panel).querySelector('#'+id)});}
 finally{for(const app of Object.values(apps))app.close();for(let i=0;i<6;i++)await Promise.resolve();for(const [key,descriptor]of previous){if(descriptor)Object.defineProperty(globalThis,key,descriptor);else delete globalThis[key];}}
}

for(const mode of ['image','branches'])test(`Paint's keyboard-matched displayed receipt carries into ${mode} without Run`,async()=>withWorkbench(async f=>{
 f.apps.paint.open();const canvas=f.node('#paint-lab','paint-canvas');canvas.onkeydown({key:' ',code:'Space',preventDefault(){}});
 assert.match(f.node('#paint-lab','paint-results').innerHTML,/Recorded painted input/);
 assert.equal(f.node('#paint-lab','paint-history').value,f.rows[2].id);
 f.apps.paint.close();f.apps.compare.open();f.apps.compare.setMode(mode);
 assert.equal(f.node('#model-duel','md-selected-select').value,f.rows[2].id,'Compare must carry the actual displayed Paint receipt');
 assert.equal(f.state.selected,f.rows[2].id);assert.deepEqual(f.executions,[]);
 // Closing an already hidden owner cannot override the new selection.
 f.state.selected=f.rows[0].id;f.apps.paint.close();assert.equal(f.state.selected,f.rows[0].id);
}));

for(const mode of ['image','branches'])test(`Tile's automatically matched saved layout carries into ${mode} without Run`,async()=>withWorkbench(async f=>{
 f.apps.tiles.open();f.node('#tile-lab','tile-scatter').onclick();
 assert.match(f.node('#tile-lab','tile-results').innerHTML,/Measured layout · response received/);
 assert.equal(f.node('#tile-lab','tile-history').value,f.rows[4].id);
 f.apps.tiles.close();f.apps.compare.open();f.apps.compare.setMode(mode);
 assert.equal(f.node('#model-duel','md-selected-select').value,f.rows[4].id,'Compare must carry the actual displayed Tile receipt');
 assert.equal(f.state.selected,f.rows[4].id);assert.deepEqual(f.executions,[]);
 f.state.selected=f.rows[0].id;f.apps.tiles.close();assert.equal(f.state.selected,f.rows[0].id);
}));

test('Reel swaps exact baseline images while scrubbing and hands the current tile to Compare',async()=>withWorkbench(async f=>{
 f.state.selected=f.rows[4].id;f.apps.reel.open();
 assert.equal(f.node('#response-reel','reel-anchor').src,'/workshop/inputs/'+f.rows[3].id);
 assert.equal(f.node('#response-reel','reel-anchor-label').textContent,'INTACT-GRID CONTROL');
 f.node('#response-reel','reel-scrub').oninput({target:{value:2}});
 assert.equal(f.node('#response-reel','reel-anchor').src,'/workshop/inputs/'+f.rows[1].id);
 assert.equal(f.node('#response-reel','reel-anchor-label').textContent,'WHOLE-IMAGE PNG CONTROL');
 f.node('#response-reel','reel-scrub').oninput({target:{value:3}});f.node('#response-reel','reel-play').onclick();f.apps.reel.close();f.apps.compare.open();
 assert.equal(f.node('#model-duel','md-selected-select').value,f.rows[3].id);assert.deepEqual(f.executions,[]);
}));

test('Play at the last Reel frame restarts at the first; Compare carries that new current receipt',async()=>withWorkbench(async f=>{
 f.state.selected=f.rows[4].id;f.apps.reel.open();f.node('#response-reel','reel-play').onclick();
 assert.equal(f.state.selected,f.rows[0].id);assert.match(f.node('#response-reel','reel-input-label').textContent,/1 \/ 5 · Original bytes/);
 f.apps.reel.close();f.apps.compare.open();assert.equal(f.node('#model-duel','md-selected-select').value,f.rows[0].id);assert.deepEqual(f.executions,[]);
}));

test('Compare inventory labels the mixed-task cap in input units',async()=>withWorkbench(async f=>{
 f.state.server.remaining=42;f.apps.compare.open();
 assert.equal(f.node('#model-duel','md-availability').textContent,'86 / 128 inputs used');assert.deepEqual(f.executions,[]);
}));
