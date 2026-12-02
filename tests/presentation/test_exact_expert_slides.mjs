import test from 'node:test';
import assert from 'node:assert/strict';
import { planSlide } from '../../tools/leaflab_exact_artwork_20261029.mjs';

const before={aid:'sl/original',index:0,title:'Original',hidden:false,shapes:[{aid:'sh/owned',text:'Original'}],images:[],tables:[],charts:[],artifacts:[],notes:{text:'Member 1. Narration.\n\nSource: supplied original.'}};
const art={number:1,sha256:'a'.repeat(64),pixel_identical:true,path:'/essential/page-01.webp',frame:{left:0,top:0,width:1280,height:720}};
const source='b'.repeat(64);

test('only owned visual elements are replaced; identity, visibility and narration remain',()=>{
 const p=planSlide({current:before,before,art,source,title:'Original'});
 assert.deepEqual(p.deleteIds,['sh/owned']);
 assert.equal(p.hidden,false);assert.equal(p.aid,before.aid);
 assert.ok(p.notes.startsWith(before.notes.text));
 assert.ok(p.notes.includes('image-based'));
 assert.ok(!p.deleteIds.some(x=>x.startsWith('nt/')||x.startsWith('sl/')));
});
test('concurrent changes fail before replacing anything',()=>{
 assert.throws(()=>planSlide({current:{...before,notes:{text:'User changed this'}},before,art,source,title:'Original'}),/changed/);
});
test('a JSON snapshot and a live snapshot with absent optional fields agree',()=>{
 const live={...before,optional:undefined,shapes:[{...before.shapes[0],textClassName:undefined}]};
 assert.deepEqual(planSlide({current:live,before,art,source,title:'Original'}).deleteIds,['sh/owned']);
});
test('unverified artwork is refused',()=>{
 assert.throws(()=>planSlide({current:before,before,art:{...art,pixel_identical:false},source,title:'Original'}),/verified/);
});
test('a completed slide is recognized rather than duplicated',()=>{
 const p=planSlide({current:before,before,art,source,title:'Original'});
 const done={...before,shapes:[],images:[{aid:'im/exact',alt:p.alt,fit:'contain',frame:art.frame}],notes:{text:p.notes}};
 const next=planSlide({current:done,before,art,source,title:'Original'});
 assert.equal(next.done,true);assert.deepEqual(next.deleteIds,[]);
});
test('the current branch demo replaces the obsolete operated script and address',()=>{
 const b={...before,index:31,notes:{text:'Member 3. Demo slot 300 seconds.\n\nOBSOLETE 60896\n\nSource: original32'}};
 const p=planSlide({current:b,before:b,art:{...art,number:32},source,title:'Demo',demoScript:'Current Pull apart the answer script'});
 assert.ok(p.notes.includes('Pull apart the answer'));
 assert.ok(p.notes.includes('64834'));
 assert.ok(!p.notes.includes('OBSOLETE'));
 assert.ok(p.notes.includes('Source: original32'));
});
