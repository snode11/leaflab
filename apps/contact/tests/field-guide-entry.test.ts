import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {resolveRoute,pageTitle} from '../src/navigation';
import {freshFieldGuideEntry} from '../src/field-guide-entry';

test('new and authenticated entries open Tomato while explicit old work is never rewritten',()=>{
 for(const hash of ['', '#', '#/', '#token=generated-only'])assert.equal(freshFieldGuideEntry(hash),'#/tomato/guide');
 for(const hash of ['#/tomato/live?job=held','#/tomato/light-table?tool=teaching','#/flowers/phases/adaptive','#/flowers/guide'])assert.equal(freshFieldGuideEntry(hash),hash);
});

test('both guide tasks have explicit study-bound routes and no native selector from the URL',()=>{
 for(const task of ['tomato','flowers']){
  const result=resolveRoute('#/'+task+'/guide?model=guessed&job=other');
  assert.equal(result.kind,'field-guide');
  assert.equal(result.scope,task);
  assert.equal(result.path,'/'+task+'/guide');
  assert.match(pageTitle(result.route),/Field Guide/);
 }
});

test('legacy research, crop and retained-input routes still resolve to their original surfaces',()=>{
 assert.equal(resolveRoute('#/tomato/light-table?tool=teaching').kind,'light-table');
 assert.equal(resolveRoute('#/flowers/phases/fixed').kind,'fixed');
 assert.equal(resolveRoute('#/tomato/challenge').kind,'challenge');
 assert.equal(resolveRoute('#/flowers/live').kind,'live');
});

test('the shared App blocks older native instruments while a Field Guide request is unresolved',()=>{
 const source=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');
 assert.match(source,/<Bench[^\n]+externalBusy=\{experiment\.busy\(\)\|\|fieldGuide\.busy\(\)\}/);
 assert.match(source,/<TomatoChallengePage[^\n]+externalBusy=\{session\.busy\(\)\|\|fieldGuide\.busy\(\)\}/);
 assert.match(source,/new FieldGuideSession\(session\.api\)/);
});
