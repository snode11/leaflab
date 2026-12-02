import test from 'node:test';import assert from 'node:assert/strict';import {existsSync,readFileSync} from 'node:fs';
async function view(){assert.ok(existsSync(new URL('../workshop-tiles.mjs',import.meta.url)),'Tile Lab view is missing');return import('../workshop-tiles.mjs');}
test('tile surface has an image-operated grid and one explicit native test',async()=>{
 const m=await view(),html=m.tileMarkup();
 for(const id of ['tile-grid','tile-intact','tile-run','tile-undo','tile-restore','tile-scatter','tile-results'])assert.match(html,new RegExp('id="'+id+'"'));
 assert.match(html,/Drag|drag/);assert.match(html,/Draft/);assert.match(html,/no model|No model/);
 assert.equal((html.match(/data-tile-slot=/g)||[]).length,9);
 assert.ok(html.indexOf('id="tile-run"')<html.indexOf('id="tile-grid"'),'Explicit test must be visible before the tall photograph');
 for(const id of ['bench','paint','duel','scan','zoom','tiles','reel'])assert.ok(html.includes(`data-lab="${id}"`));
});
function assertInitialTilePositions(html,order){
 const tags=[...html.matchAll(/<button type="button" data-origin="(\d+)" data-tile-slot="(\d+)"[^>]*>/g)];
 assert.equal(tags.length,9);
 for(const [tag,origin,declaredSlot]of tags){
  const slot=order.indexOf(Number(origin));
  assert.equal(Number(declaredSlot),slot);
  assert.equal(tag.match(/style="transform:([^";]*)/)?.[1],`translate(${slot%3*100}%,${Math.floor(slot/3)*100}%)`,`Tile ${origin} must have its final position before display`);
 }
}
test('initial Tile Lab markup is already assembled for intact and restored arrangements',async()=>{
 const {tileMarkup}=await view(),{IDENTITY,SCATTER}=await import('../workshop-tiles-model.mjs');
 assertInitialTilePositions(tileMarkup(),IDENTITY);
 assertInitialTilePositions(tileMarkup(SCATTER),SCATTER);
 assert.match(readFileSync(new URL('../workshop-tiles.css',import.meta.url),'utf8'),/transition:transform 260ms/,'Deliberate swaps retain their animation');
});
test('opening Tile Lab places the exact restored draft before showing its panel without model work',async()=>{
 const {connectTiles}=await view(),{tileSnapshot,SCATTER}=await import('../workshop-tiles-model.mjs');
 const previous=globalThis.document,nodes=new Map(),source={id:'generated',image:{sha256:'a'.repeat(64),width:300,height:240}};
 const node=id=>{if(!nodes.has(id))nodes.set(id,{id,value:'',hidden:false,disabled:false,dataset:{},style:{setProperty(){}},classList:{toggle(){}},setAttribute(){},focus(){},getContext:()=>({drawImage(){}}),querySelector:s=>node(id+s),querySelectorAll:()=>[]});return nodes.get(id);};
 let visibleMarkup='',executions=0;
 const root={open:false,dataset:{},style:{setProperty(){}},querySelector:s=>node(s),querySelectorAll:()=>[],showModal(){visibleMarkup=this.innerHTML;this.open=true;},addEventListener(){}};
 globalThis.document={querySelector:s=>s==='#tile-lab'?root:node(s)};
 const snapshot=tileSnapshot(source,SCATTER),state={caseId:source.id,server:{rows:[],remaining:12,ready:{ready:true}},records:new Map(),photo:{sha256:source.image.sha256},tileDraft:structuredClone(snapshot)};
 try{
  const tiles=connectTiles({state,current:()=>source,names:()=>[],photo:()=>({}),execute:()=>executions++,recover(){},remember(){},show(){},inspect(){},say(message){throw Error(message);}});
  tiles.open();assertInitialTilePositions(visibleMarkup,SCATTER);assert.deepEqual(state.tileDraft,snapshot);assert.equal(executions,0);
 }finally{globalThis.document=previous;}
});
test('missing and previous-layout results stay honest and raw scores are never certainty',async()=>{
 const m=await view();assert.match(m.tileReadout(null,null,[],null),/No measured|No result|Test/);
 assert.match(m.tileReadout({status:'failed',error:'<bad>'},null,[],null),/&lt;bad&gt;/);
 const p=Array(102).fill(0);p[0]=.8;p[1]=.2;const model={model:{checkpoint_sha256:'c'.repeat(64)},prediction:{class_id:0,probabilities:p}};
 const base={status:'completed',source_sha256:'a'.repeat(64),dimensions:[99,99],request:{case_id:'x',kind:'tiles',bounds:null,order:[0,1,2,3,4,5,6,7,8]},result:{models:{A:model,B:model}}};
 const html=m.tileReadout(base,base,Array.from({length:102},(_,i)=>'Class '+i),{...base.request,order:[8,1,2,3,4,5,6,7,0]},0);
 assert.match(html,/Previous measured|previous measured/);assert.match(html,/80\.00%/);assert.match(html,/uncalibrated|raw/);
});
test('integration keeps execution with sole owner and retains exact order in export/reopen',()=>{
 const main=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8'),html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8');
 assert.match(html,/id="open-tiles"/);assert.match(html,/id="tile-lab"/);
 assert.match(main,/connectTiles/);assert.match(main,/tile_draft/);assert.match(main,/tiling\.restoreRow/);
});
test('tile original control distinguishes CPU work from saved Load with no execution during refresh',async()=>{
 const {connectTiles,tileMarkup}=await view(),{tilePlan,IDENTITY}=await import('../workshop-tiles-model.mjs');
 const previous=globalThis.document,nodes=new Map(),source={id:'generated',image:{sha256:'a'.repeat(64),width:300,height:240}};
 const node=id=>{if(!nodes.has(id))nodes.set(id,{id,value:'',hidden:false,disabled:false,dataset:{},style:{setProperty(){}},classList:{toggle(){}},setAttribute(){},focus(){},getContext:()=>({drawImage(){}}),querySelector:s=>node(id+s),querySelectorAll:()=>[]});return nodes.get(id);};
 const root={open:false,dataset:{},style:{setProperty(){}},querySelector:s=>node(s),querySelectorAll:()=>[],showModal(){this.open=true;},addEventListener(){}};
 globalThis.document={querySelector:s=>s==='#tile-lab'?root:node(s)};
 const state={caseId:source.id,server:{rows:[],remaining:12,ready:{ready:true}},records:new Map(),photo:{sha256:source.image.sha256}};let executions=0;
 try{
  const tiles=connectTiles({state,current:()=>source,names:()=>[],photo:()=>({}),execute:()=>executions++,recover(){},remember(){},show(){},inspect(){},say(message){throw Error(message);}});tiles.open();
  assert.match(node('#tile-cost').textContent,/3 new paired.*A17 \+ B17.*local CPU/);
  state.server.rows=tilePlan(source,IDENTITY).map((request,i)=>({id:String(i+1).repeat(32),request,status:'completed',source_sha256:source.image.sha256}));tiles.refresh();
  assert.match(node('#tile-run').textContent,/Load completed/);assert.match(node('#tile-cost').textContent,/0 new inputs.*no models run/i);
  state.pending='f'.repeat(32);tiles.refresh();assert.equal(node('#tile-recover').hidden,false);assert.equal(node('#tile-run').disabled,true);assert.match(node('#tile-cost').textContent,/existing request/i);
  assert.equal(executions,0);assert.match(tileMarkup(),/id="tile-run"[^>]*aria-describedby="tile-cost"/);
 }finally{globalThis.document=previous;}
});
