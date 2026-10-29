import test from 'node:test';
import assert from 'node:assert/strict';
import {containedImageRect,pixelPoint,regionFromDrag,requireCrop,moveRegion,resizeRegion} from '../crop-geometry.mjs';

test('contain geometry removes letterboxing before mapping to oriented image pixels',()=>{
 const box={left:10,top:20,width:400,height:400},rect=containedImageRect(box,800,400);
 assert.deepEqual(rect,{left:10,top:120,width:400,height:200});
 assert.deepEqual(pixelPoint(210,220,box,800,400),{x:400,y:200});
 assert.deepEqual(pixelPoint(-50,0,box,800,400),{x:0,y:0});
 assert.deepEqual(pixelPoint(900,900,box,800,400),{x:800,y:400});
});
test('forward/reverse drags become deterministic enclosing integer bounds and clamp to the original',()=>{
 assert.deepEqual(regionFromDrag({x:600.2,y:350.1},{x:100.7,y:50.8},800,400),[100,50,601,351]);
 assert.deepEqual(regionFromDrag({x:100.7,y:50.8},{x:600.2,y:350.1},800,400),[100,50,601,351]);
 assert.deepEqual(regionFromDrag({x:-20,y:-10},{x:1000,y:600},800,400),[0,0,800,400]);
 assert.equal(regionFromDrag({x:0,y:0},{x:31,y:100},800,400),null);
 assert.equal(regionFromDrag({x:30,y:30},{x:30,y:30},800,400),null);
 assert.deepEqual(requireCrop([0,0,32,32],800,400),[0,0,32,32]);
});
test('moving preserves size, resizing respects the32px minimum, and keyboard deltas stay bounded',()=>{
 const before=[100,50,300,200];assert.deepEqual(moveRegion(before,-1000,1000,800,400),[0,250,200,400]);
 assert.deepEqual(moveRegion(before,1,0,800,400),[101,50,301,200]);
 assert.deepEqual(resizeRegion(before,-1000,-1000,800,400),[100,50,132,82]);
 assert.deepEqual(resizeRegion(before,1000,1000,800,400),[100,50,800,400]);assert.deepEqual(before,[100,50,300,200]);
});
test('malformed dimensions, fractional/outside/undersized bounds and nonfinite points refuse',()=>{
 for(const region of [[0,0,31,32],[-1,0,32,32],[0,0,801,32],[0,0,32,401],[0,0,32.5,32],[30,20,0,0],null,[0,0,32,32,5]])assert.throws(()=>requireCrop(region,800,400));
 for(const dimensions of [[0,400],[800,NaN],[1.5,400]])assert.throws(()=>containedImageRect({left:0,top:0,width:200,height:200},...dimensions));
 assert.throws(()=>pixelPoint(NaN,0,{left:0,top:0,width:200,height:200},800,400));
});
