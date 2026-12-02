import test from 'node:test';
import assert from 'node:assert/strict';
import {editBounds,maskPixels,canvasPoint,modelDraft,fitPhoto} from './flower-lab-editor.mjs';
import {draftPlan} from './flower-lab-model.mjs';
import * as editor from './flower-lab-editor.mjs';
test('editor-only brush, eraser and saved-state fields never enter the inference declaration',()=>{const source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};const d={mode:'crop',bounds:[0,0,200,200],mask:new Uint8Array(65536),paintMode:'keep',stress:'blur',brush:16,erase:false,sha:source.image.sha256};assert.equal(draftPlan(source,modelDraft(d)).at(-1).kind,'crop');assert.equal(modelDraft(d).brush,undefined);});
test('photo and editing surface fit wide and tall sources without inner letterboxing',()=>{
 assert.deepEqual(fitPhoto(2000,500,600,300),{width:600,height:150});
 assert.deepEqual(fitPhoto(500,2000,600,300),{width:75,height:300});
 const fitted=fitPhoto(500,505,180,278);assert.equal(fitted.width,180);assert.ok(Math.abs(fitted.height-181.8)<1e-8);
 assert.deepEqual(fitPhoto(500,500,0,300),{width:0,height:0});
});
test('source point conversion clamps a pointer outside the visible photograph',()=>{assert.deepEqual(canvasPoint({clientX:50,clientY:120},{left:100,top:100,width:200,height:100}),[0,.2]);assert.deepEqual(canvasPoint({clientX:400,clientY:500},{left:100,top:100,width:200,height:100}),[1,1]);});
test('keyboard crop moves preserve size and resizing stays above minimum bounds',()=>{assert.deepEqual(editBounds([10,20,110,120],'ArrowRight',false,150,150),[18,20,118,120]);assert.deepEqual(editBounds([10,20,42,52],'ArrowLeft',true,150,150),[10,20,42,52]);assert.deepEqual(editBounds([100,100,150,150],'ArrowDown',false,150,150),[100,100,150,150]);});
test('paint preview uses the same source-pixel-centre mask lookup as the native contract',()=>{const pixels=new Uint8ClampedArray([10,20,30,255,40,50,60,255,70,80,90,255,100,110,120,255]);const mask=new Uint8Array(256*256);mask[64*256+64]=1;const keep=maskPixels(pixels,2,2,mask,'keep');assert.deepEqual([...keep],[10,20,30,255,128,128,128,255,128,128,128,255,128,128,128,255]);const hide=maskPixels(pixels,2,2,mask,'hide');assert.deepEqual([...hide].slice(0,8),[128,128,128,255,40,50,60,255]);assert.equal(pixels[0],10);});

test('new editor controls pass only exact plan fields, not tile selection or preview state',()=>{
 const d={mode:'tiles',order:[1,0,2,3,4,5,6,7,8],focus:[.3,.7],tileSelected:3,scanIndex:4,windowView:'cover'};
 const declared=modelDraft(d);assert.deepEqual(declared.order,d.order);assert.deepEqual(declared.focus,d.focus);
 assert.equal(declared.tileSelected,undefined);assert.equal(declared.scanIndex,undefined);assert.equal(declared.windowView,undefined);
});

test('tile hit testing stays inside the actual nine positions',()=>{
 assert.equal(editor.tileAt([0,0]),0);assert.equal(editor.tileAt([1,1]),8);assert.equal(editor.tileAt([.5,.5]),4);
 assert.equal(editor.tileAt([-.2,1.2]),6);
});

test('tile hit testing uses native floor-sized tile boundaries, not stretched thirds',()=>{
 const source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};
 assert.equal(editor.tileAt([222/667,0],source),1);
 assert.equal(editor.tileAt([0,166/500],source),3);
 assert.equal(editor.tileAt([1,1],source),8);
});

test('scanner selection follows its full-coverage integer boundaries, not the cropped tile grid',()=>{
 const source={image:{width:667,height:500}};
 assert.equal(editor.scanAt([222/667,0],source),1);
 assert.equal(editor.scanAt([0,166/500],source),3);
 assert.equal(editor.scanAt([0,332/500],source),3);
 assert.equal(editor.scanAt([0,333/500],source),6);
});

function withEditor(mode,check){
 const previousDocument=globalThis.document,previousObserver=globalThis.ResizeObserver,listeners=new Map();
 const context=new Proxy({getImageData:()=>({data:new Uint8ClampedArray(667*500*4)}),createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)})},{get:(object,key)=>key in object?object[key]:()=>{}});
 const draft={mode,bounds:[100,100,300,300],focus:[.5,.5],order:[0,1,2,3,4,5,6,7,8],mask:new Uint8Array(65536),paintMode:'keep',brush:16,scanIndex:0};
 const source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};
 const canvas={width:667,height:500,clientWidth:667,parentElement:{style:{},parentElement:{clientWidth:667,clientHeight:500}},getContext:()=>context,addEventListener:(key,fn)=>listeners.set(key,fn),focus(){},setPointerCapture(){},getBoundingClientRect:()=>({left:0,top:0,width:667,height:500})};
 let locked=false;
 globalThis.document={createElement:()=>({width:0,height:0,getContext:()=>context})};globalThis.ResizeObserver=class{observe(){}};
 try{
  const instance=editor.createEditor({canvas,image:{naturalWidth:667,naturalHeight:500},cropBox:{style:{},querySelector:()=>({textContent:''})},preview:{width:100,height:72,getContext:()=>context},stageLabel:{},getDraft:()=>draft,getSource:()=>source,locked:()=>locked,onChange(){},onGesture(){}});
  const event=(x,y,key)=>({clientX:x*667,clientY:y*500,pointerId:1,button:0,key,preventDefault(){}});
  check({draft,instance,emit:(name,x,y,key)=>listeners.get(name)(event(x,y,key)),lock:()=>{locked=true;}});
 }finally{globalThis.document=previousDocument;globalThis.ResizeObserver=previousObserver;}
}

test('Tile Lab drag swaps source tiles, Undo restores, and a locked saved stage cannot edit',()=>withEditor('tiles',({draft,instance,emit,lock})=>{
 emit('pointerdown',.1,.1);emit('pointerup',.9,.1);
 assert.deepEqual(draft.order,[2,1,0,3,4,5,6,7,8]);
 instance.undo();assert.deepEqual(draft.order,[0,1,2,3,4,5,6,7,8]);
 lock();emit('pointerdown',.1,.1);emit('pointerup',.9,.9);assert.equal(draft.order[0],0);
}));

test('preset transactions participate in the same Undo history as direct gestures',()=>withEditor('tiles',({draft,instance,emit,lock})=>{
 emit('pointerdown',.1,.1);emit('pointerup',.9,.1);
 const swapped=[...draft.order];
 instance.edit(d=>{d.order=[8,3,6,1,4,7,2,5,0];});
 assert.equal(instance.canUndo(),true);instance.undo();assert.deepEqual(draft.order,swapped);
 instance.undo();assert.deepEqual(draft.order,[0,1,2,3,4,5,6,7,8]);
 lock();instance.edit(d=>{d.order=[...swapped];});assert.equal(draft.order[0],0);
}));

test('zoom focus follows image click and keyboard; scanner selection changes preview not the experiment',()=>{
 withEditor('zoom',({draft,emit})=>{emit('pointerdown',.2,.8);emit('pointerup',.2,.8);assert.deepEqual(draft.focus,[.2,.8]);emit('keydown',0,0,'ArrowRight');assert.ok(Math.abs(draft.focus[0]-(.2+8/667))<1e-12);});
 withEditor('scan',({draft,emit})=>{emit('pointerdown',.9,.9);emit('pointerup',.9,.9);assert.equal(draft.scanIndex,8);});
});
