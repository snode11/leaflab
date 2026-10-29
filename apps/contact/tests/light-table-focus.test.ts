import test from 'node:test';
import assert from 'node:assert/strict';
import {focusRetrySurface} from '../src/light-table/focus';
test('a focused disappearing retry hands focus to its stable instrument before loading',()=>{
 const calls:unknown[]=[];const surface={focus:(options:unknown)=>calls.push(options)};
 const button={ownerDocument:{activeElement:undefined as unknown},closest:(selector:string)=>selector==='#main-workspace'?surface:null};button.ownerDocument.activeElement=button;
 assert.equal(focusRetrySurface(button as unknown as HTMLElement),true);assert.deepEqual(calls,[{preventScroll:true}]);
});
test('retry never takes focus from another control and never schedules a delayed focus steal',()=>{
 let calls=0;const button={ownerDocument:{activeElement:{}},closest:()=>({focus:()=>calls++})};
 assert.equal(focusRetrySurface(button as unknown as HTMLElement),false);assert.equal(calls,0);
 const missing={ownerDocument:{activeElement:undefined as unknown},closest:()=>null};missing.ownerDocument.activeElement=missing;
 assert.equal(focusRetrySurface(missing as unknown as HTMLElement),false);
});
