import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const file=new URL('../../tools/leaflab_fifty_manifest_20261030.mjs',import.meta.url);
test('the approved fifty-page manifest exists',()=>assert.ok(fs.existsSync(file),'missing 50-page manifest'));
if(fs.existsSync(file)){
 const {PAGES}=await import(file.href);
 test('44 main pages and 6 backups preserve all forty source pages',()=>{
  assert.equal(PAGES.length,50);assert.deepEqual(PAGES.map(p=>p.n),Array.from({length:50},(_,i)=>i+1));
  assert.deepEqual(PAGES.filter(p=>p.backup).map(p=>p.n),[45,46,47,48,49,50]);
  assert.equal(PAGES.filter(p=>p.add).length,10);
  assert.deepEqual(PAGES.filter(p=>!p.add).map(p=>p.source).sort((a,b)=>a-b),Array.from({length:40},(_,i)=>i+1));
 });
 test('all scripts fit their allocated time and have one concrete point cue',()=>{
  for(const p of PAGES){assert.ok(p.script&&p.cue&&p.point&&p.title);if(!p.backup&&p.n!==41){const count=p.script.trim().split(/\s+/u).length;assert.ok(count<=Math.floor(p.seconds*110/60),`slide ${p.n}: ${count} words exceeds ${p.seconds}s`);assert.ok(count>=20);}}
  assert.equal(PAGES.filter(p=>!p.backup&&p.n!==41).reduce((a,p)=>a+p.seconds,0),1020);
  assert.equal(PAGES[40].seconds,300);
  assert.deepEqual([1,2,3].map(m=>PAGES.filter(p=>!p.backup&&p.member===m&&p.n!==41).reduce((a,p)=>a+p.seconds,0)),[420,420,180]);
 });
 test('notes keep study boundaries and regression evidence in the main talk',()=>{
  assert.match(PAGES[22].script,/relative/u);assert.match(PAGES[30].script,/417/u);assert.match(PAGES[31].script,/86.*11.*5/u);
  assert.match(PAGES[33].script,/zero/u);assert.match(PAGES[36].script,/not promoted|did not promote/u);assert.match(PAGES[38].script,/five.*ten/u);
  assert.match(PAGES[39].script,/no verified diagnosis|crop truth is unknown/u);assert.match(PAGES[40].script,/saved/u);
 });
}
