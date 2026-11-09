import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {PAGES} from '../../tools/leaflab_fifty_manifest_20261030.mjs';
const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const file=root+'/fifty-final.json';
test('fifty native slides have been authored',()=>assert.ok(fs.existsSync(file),'missing final fifty-slide snapshot'));
if(fs.existsSync(file)){
 const slides=JSON.parse(fs.readFileSync(file));
 const str=n=>slides[n-1].shapes.map(x=>x.text||'').concat(slides[n-1].tables.flatMap(t=>t.cellsReadback.flat())).join('\n');
 test('all fifty slides have the right notes, folios and visibility',()=>{
  assert.equal(slides.length,50);
  for(const p of PAGES){const s=slides[p.n-1];assert.equal(s.hidden,p.backup);assert.match(s.notes.text,/Cue:/u);assert.ok(s.notes.text.includes(p.script));assert.equal(s.shapes.find(x=>x.name==='folio').text,String(p.n).padStart(2,'0'));}
 });
 test('every diagram connector has two valid, distinct endpoints on its own page',()=>{
  for(const s of slides){const ids=new Set(s.shapes.map(x=>x.id));for(const c of s.connectorReadback||[]){assert.ok(ids.has(c.fromElementId),`missing start on ${s.index+1}`);assert.ok(ids.has(c.toElementId),`missing end on ${s.index+1}`);assert.notEqual(c.fromElementId,c.toElementId);}}
 });
 test('new method pages separate classification, attention and pooling correctly',()=>{
  assert.match(str(12),/102 raw logits/u);assert.match(str(13),/across 9 views/u);assert.match(str(13),/each class/u);
  assert.match(str(14),/Weighted sum/u);assert.match(str(14),/softmax/iu);
  assert.equal(slides[10].connectorReadback.length,11);
  assert.match(str(21),/448 × 448/u);assert.match(str(21),/224 × 224/u);assert.match(str(21),/not recovered teacher pixels/u);
 });
 test('primary evidence and all main-talk limitations stay explicit',()=>{
  assert.match(str(29),/86\.82/u);assert.match(str(29),/91\.21/u);assert.match(str(29),/4\.40/u);
  assert.deepEqual(slides[30].charts[0].seriesReadback[0].values,[1182,417]);
  assert.deepEqual(slides[31].tables[0].cellsReadback,[['Improved','Unchanged','Declined'],['86','11','5']]);
  assert.match(str(34),/zero/u);assert.match(str(35),/Not met/u);assert.match(str(36),/92\.647/u);assert.match(str(37),/−0\.46/u);
  assert.match(str(40),/Crop truth is unknown/u);assert.match(str(41),/saved/iu);
 });
 test('no full-page flattening, blank placeholders or obsolete demo URL',()=>{
  for(const s of slides){assert.ok(s.shapes.some(x=>x.placeholderType==='title'&&x.text?.trim()));assert.equal(s.shapes.filter(x=>x.placeholderType&&!x.text?.trim()).length,0);assert.equal(s.images.some(x=>x.frame.width>1216&&x.frame.height>684),false);assert.ok(!s.notes.text.includes('64834'));}
 });
 test('review findings are reflected in visible endpoints and speaking cues',()=>{
  assert.match(str(36),/Accuracy = macro recall/u);assert.match(str(37),/Mean macro recall/u);assert.match(str(48),/Mean macro recall/u);
  assert.match(str(47),/Bridge accuracy \/ macro recall/u);assert.match(str(49),/sensitivity photos/u);
  assert.ok(slides[19].notes.text.includes('matching Overview and Detail labels'));
  assert.ok(!slides[39].notes.text.includes('high score can therefore accompany a background crop'));
  assert.ok(slides[40].notes.text.includes('Start the five-minute clock with this introduction'));
  assert.ok(!slides[49].notes.text.includes('This table links those contributions'));
 });
}
