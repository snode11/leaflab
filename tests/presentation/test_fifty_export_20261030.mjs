import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {PAGES, DEMO_ROUTE} from '../../tools/leaflab_fifty_manifest_20261030.mjs';

const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const ppt=path.join(root,'output/LeafLab_Complete_Editable_50_Slides_2026-10-30.pptx');
const scripts=fs.readFileSync(path.join(root,'output/LeafLab_50_Slides_Scripts_and_Run_Sheet_2026-10-30.md'),'utf8');
const receipt=JSON.parse(fs.readFileSync(path.join(root,'.codex-finalizer/LeafLab_Fifty_Final.validation.json')));
const files=execFileSync('unzip',['-Z1',ppt],{encoding:'utf8'}).trim().split('\n');
const xml=p=>execFileSync('unzip',['-p',ppt,p],{encoding:'utf8',maxBuffer:4*1024*1024});
const text=s=>s.replace(/<[^>]*>/gu,'').replaceAll('&lt;','<').replaceAll('&gt;','>').replaceAll('&quot;','"').replaceAll('&apos;',"'").replaceAll('&amp;','&');
const slides=files.filter(f=>/^ppt\/slides\/slide\d+\.xml$/u.test(f));

test('export contains fifty editable slides, fifty notes and exactly six hidden backups',()=>{
  assert.equal(slides.length,50);
  assert.equal(files.filter(f=>/^ppt\/notesSlides\/notesSlide\d+\.xml$/u.test(f)).length,50);
  for(const p of PAGES){
    const slide=xml(`ppt/slides/slide${p.n}.xml`);
    assert.equal(/<p:sld\b[^>]*\bshow="0"/u.test(slide),p.backup);
    assert.ok((slide.match(/<a:t>/gu)||[]).length>3,'native text on '+p.n);
    assert.ok(text(xml(`ppt/notesSlides/notesSlide${p.n}.xml`)).includes(p.script),'speaker script on '+p.n);
  }
});

test('expert masters, layouts, native tables and workbook-backed quantitative chart survive export',()=>{
  assert.equal(files.filter(f=>/^ppt\/slideMasters\/slideMaster\d+\.xml$/u.test(f)).length,2);
  assert.equal(files.filter(f=>/^ppt\/slideLayouts\/slideLayout\d+\.xml$/u.test(f)).length,11);
  const payload=slides.map(xml).join('\n');
  assert.equal((payload.match(/<a:tbl>/gu)||[]).length,17);
  assert.equal((payload.match(/<c:chart\b/gu)||[]).length,1);
  assert.equal(files.filter(f=>/^ppt\/embeddings\/.*\.xlsx$/u.test(f)).length,1);
  assert.deepEqual(receipt.fontSelection.observed_font_families,['Instrument Sans','Instrument Serif']);
  assert.equal(receipt.nativeQuantitativeCharts.report.passed,true);
  assert.equal(receipt.firstPartyImport.slideCount,50);
});

test('all fifty directed native connectors attach to distinct objects on the same slide',()=>{
  let total=0;
  for(const part of slides){
    const s=xml(part);
    const ids=new Set([...s.matchAll(/<p:cNvPr\b[^>]*\bid="(\d+)"/gu)].map(m=>m[1]));
    for(const m of s.matchAll(/<p:cxnSp\b[\s\S]*?<\/p:cxnSp>/gu)){
      const start=m[0].match(/<a:stCxn\b[^>]*\bid="(\d+)"/u);
      const end=m[0].match(/<a:endCxn\b[^>]*\bid="(\d+)"/u);
      assert.ok(start&&end,'bound connector in '+part);
      assert.ok(ids.has(start[1])&&ids.has(end[1]),'existing endpoints in '+part);
      assert.notEqual(start[1],end[1]);total++;
    }
  }
  assert.equal(total,50);
});

test('companion scripts agree with every slide and preserve the unchanged demo route',()=>{
  for(const p of PAGES){assert.ok(scripts.includes(p.script),'script '+p.n);assert.ok(scripts.includes(p.cue),'cue '+p.n);assert.ok(scripts.includes(p.point),'point '+p.n);}
  assert.ok(scripts.includes(DEMO_ROUTE.split('\n').map(line=>'- '+line).join('\n')));
  assert.match(scripts,/1,720 words/u);assert.match(scripts,/23 minutes/u);
});

test('final archive bytes match the finalizer receipt with zero structural findings',()=>{
  const b=fs.readFileSync(ppt);
  assert.equal(b.length,receipt.byteCount);
  assert.equal(createHash('sha256').update(b).digest('hex'),receipt.finalSha256);
  assert.equal(receipt.packageIntegrity.findingCount,0);
  assert.equal(receipt.presentationLayout.findingCount,0);
});

test('all fourteen original demo sources remain byte-identical',()=>{
  const m=JSON.parse(fs.readFileSync('/Users/virayatta/Library/Application Support/LeafLab-Unified-20261029-qc1M5J/composition-v3.json'));
  assert.equal(m.source_files.length,14);
  for(const r of m.source_files){
    const b=fs.readFileSync(path.join(m.source_root,r.path.replace(/^demo\//u,'')));
    assert.equal(b.length,r.bytes);
    assert.equal(createHash('sha256').update(b).digest('hex'),r.sha256,r.path);
  }
});
