import test from 'node:test';
import assert from 'node:assert/strict';
import {resolveRoute,pageTitle} from '../src/navigation';
import {freshLightTableEntry} from '../src/light-table/state';

test('fresh and bootstrap entries open the connected Tomato tool without replacing existing deep links',()=>{
 for(const hash of ['', '#', '#/', '#token=test-bootstrap-only'])assert.equal(freshLightTableEntry(hash),'#/tomato/light-table?tool=microscope');
 for(const hash of ['#/tomato/live?job=held', '#/flowers/phases/fixed?contrast=C-D', '#/tomato/light-table?tool=flowers', '#/tomato/light-table?tool=surroundings'])assert.equal(freshLightTableEntry(hash),hash);
});

test('the light table is one saved desktop surface and does not become native inference',()=>{
 for(const tool of ['surroundings','microscope','teaching','flowers']){
  const page=resolveRoute('#/tomato/light-table?tool='+tool);
  assert.equal(page.kind,'light-table');assert.equal(page.query.get('tool'),tool);
  assert.equal(page.scope,tool==='flowers'||tool==='teaching'?'flowers':'tomato');
 }
 assert.match(pageTitle('/tomato/light-table'),/Seeing/);
});
test('unknown tool names are normalized explicitly and native selectors are stripped',()=>{
 const page=resolveRoute('#/tomato/light-table?tool=bogus&job=anything&token=secret');
 assert.equal(page.path,'/tomato/light-table?tool=microscope');assert.match(page.notice||'',/Unknown/);
});
