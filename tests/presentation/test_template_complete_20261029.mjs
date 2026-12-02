import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';

const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const saved=JSON.parse(fs.readFileSync(path.join(root,'template-full-final.json')));
const before=JSON.parse(fs.readFileSync(path.join(root,'template-before-47.json')));
const receipt=JSON.parse(fs.readFileSync(path.join(root,'.codex-finalizer/LeafLab_Complete_40_Diagrams_Final.validation.json')));
const ppt=path.join(root,'output/LeafLab_Complete_Editable_40_Slides_2026-10-29_Diagrams_Final.pptx');
const files=execFileSync('unzip',['-Z1',ppt],{encoding:'utf8'}).trim().split('\n');
const xml=p=>execFileSync('unzip',['-p',ppt,p],{encoding:'utf8',maxBuffer:4*1024*1024});
const slideParts=files.filter(f=>/^ppt\/slides\/slide\d+\.xml$/u.test(f));
const slideText=n=>saved[n-1].shapes.map(s=>s.text||'').join('\n');

test('exactly 34 main slides, six hidden backups and forty note pages',()=>{
  assert.equal(saved.length,40);assert.equal(slideParts.length,40);
  assert.deepEqual(saved.flatMap((s,i)=>s.hidden?[i+1]:[]),[35,36,37,38,39,40]);
  assert.equal(files.filter(f=>/^ppt\/notesSlides\/notesSlide\d+\.xml$/u.test(f)).length,40);
  for(let n=1;n<=40;n++)assert.equal(/<p:sld\b[^>]*\bshow="0"/u.test(xml(`ppt/slides/slide${n}.xml`)),n>34);
});

test('expert masters, eleven layouts, fonts and native objects survive export',()=>{
  assert.equal(files.filter(f=>/^ppt\/slideMasters\/slideMaster\d+\.xml$/u.test(f)).length,2);
  assert.equal(files.filter(f=>/^ppt\/slideLayouts\/slideLayout\d+\.xml$/u.test(f)).length,11);
  const payload=slideParts.map(xml).join('\n');
  assert.equal((payload.match(/<a:tbl>/gu)||[]).length,15);
  assert.equal((payload.match(/<c:chart\b/gu)||[]).length,1);
  assert.equal(saved.reduce((n,s)=>n+s.images.length,0),64);
  assert.ok(saved.every(s=>s.shapes.some(v=>v.placeholderType==='title'&&v.text?.trim())));
  assert.deepEqual(receipt.fontSelection.observed_font_families,['Instrument Sans','Instrument Serif']);
  assert.equal(receipt.nativeQuantitativeCharts.report.passed,true);
  assert.equal(receipt.firstPartyImport.slideCount,40);
});

test('native evidence retains the exact source cells and chart values',()=>{
  for(const n of [24,25,29,35,39,40])assert.deepEqual(saved[n-1].tables.map(t=>t.cellsReadback),before[n-1].tables.map(t=>t.cellsReadback),'source cells on '+n);
  assert.deepEqual(saved[24].charts[0].categoriesReadback,before[24].charts[0].categoriesReadback);
  assert.deepEqual(saved[24].charts[0].seriesReadback,before[24].charts[0].seriesReadback);
  assert.deepEqual(saved[24].charts[0].seriesReadback[0].values,[1182,417]);
});

test('all speaker notes are preserved except the deliberate Tomato clarification',()=>{
  assert.equal(saved.filter(s=>s.notes?.text).length,40);
  assert.deepEqual(saved.flatMap((s,i)=>s.notes.text===before[i].notes.text?[]:[i+1]),[30]);
  assert.match(saved[29].notes.text,/Rejection alone is not a proven repair for late-blight errors/u);
  let words=0,seconds=0;
  for(let i=0;i<34;i++){
    const notes=saved[i].notes.text;assert.match(notes,/Presenter cue:/u);
    if(i===31)continue;
    const match=notes.match(/Narration budget: (\d+) seconds[\s\S]*?Spoken script:\n([\s\S]*?)\n\nPresenter action:/u);
    assert.ok(match,'script on '+(i+1));const count=match[2].trim().split(/\s+/u).length;
    assert.ok(count<=Math.ceil(Number(match[1])*110/60));words+=count;seconds+=Number(match[1]);
  }
  assert.equal(seconds,1020);assert.ok(words<=1870);
});

test('study boundaries and unresolved control remain visible',()=>{
  assert.match(slideText(23),/86\.82/u);assert.match(slideText(23),/91\.21/u);assert.match(slideText(23),/4\.40/u);
  assert.match(slideText(18),/keeps all 10 correctly matched/u);
  assert.match(slideText(27),/interval crosses zero/u);
  assert.match(slideText(4),/Crop truth is unknown/u);
  assert.match(slideText(30),/reliability remains unresolved/u);
  assert.match(slideText(38),/0\.457516/u);
});

test('no blank editing placeholders or full-slide image flattening',()=>{
  assert.equal(saved.flatMap(s=>s.shapes.filter(x=>x.placeholderType&&x.text==='')).length,0);
  for(const part of slideParts){
    const empty=[...xml(part).matchAll(/<p:sp\b[\s\S]*?<\/p:sp>/gu)].filter(m=>/<p:ph\b/u.test(m[0])&&!/<a:t>\s*[^\s<]/u.test(m[0]));
    assert.equal(empty.length,0,'empty native PowerPoint placeholder in '+part);
  }
  for(const s of saved){assert.ok(s.shapes.some(x=>x.text?.trim()));assert.ok(s.shapes.some(x=>x.name==='folio'));assert.equal(s.images.some(im=>im.frame.width>=1216&&im.frame.height>=684),false,'full-slide image on '+(s.index+1));}
  assert.equal(receipt.finalSha256,createHash('sha256').update(fs.readFileSync(ppt)).digest('hex'));
});

test('all fourteen original demo files remain byte-identical',()=>{
  const m=JSON.parse(fs.readFileSync('/Users/virayatta/Library/Application Support/LeafLab-Unified-20261029-qc1M5J/composition-v3.json'));
  assert.equal(m.source_files.length,14);
  for(const r of m.source_files){
    const b=fs.readFileSync(path.join(m.source_root,r.path.replace(/^demo\//u,'')));
    assert.equal(b.length,r.bytes);assert.equal(createHash('sha256').update(b).digest('hex'),r.sha256,r.path);
  }
});
