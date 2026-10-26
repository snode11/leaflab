import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pageTitle} from '../src/navigation';

test('View Table and Receipt document titles name their instrument without duplicated CONTACT',()=>{
  assert.equal(pageTitle('/bench/jobs/'+'a'.repeat(32)+'/views'),'View table · CONTACT');
  assert.equal(pageTitle('/record/study%3Aflowers_fixed'),'Evidence receipt · CONTACT');
  assert.equal(pageTitle('/bench'),'Specimen bench · CONTACT');
  assert.equal(pageTitle('/evidence/fixed'),'Teaching contrast bench · CONTACT');
  assert.ok(!pageTitle('/unknown').includes('CONTACT · CONTACT'));
});

test('desktop density guard pins toolbar and bounds the optical workspace, without cropping scientific inputs',()=>{
  const css=readFileSync(new URL('../src/styles.css',import.meta.url),'utf8');
  // These guard the specific regression causes, not rendered visual acceptance.
  assert.match(css,/grid-template-rows:\s*72px minmax\(0,1fr\)/);
  assert.match(css,/\.views-page\s*>\s*\.page-head\s*\{[^}]*padding:\s*14px 32px/);
  assert.match(css,/\.views-page \.view-workspace\s*\{[^}]*height:\s*520px/);
  assert.match(css,/\.views-page \.view-plate img\s*\{[^}]*object-fit:\s*contain/);
  assert.match(css,/\.views-page \.contact-sheet.stacked\s*\{[^}]*grid-template-rows:\s*repeat\(2,minmax\(0,1fr\)\)/);
  assert.match(css,/\.casebook-page \.paired-prediction \.score-rail\s*\{[^}]*grid-template-columns:\s*80px minmax\(40px,1fr\) 74px/);
});
