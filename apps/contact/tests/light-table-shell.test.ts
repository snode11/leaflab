import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as shell from '../src/light-table/LightTable';
import {LightTableStore} from '../src/light-table/state';
const css=readFileSync(new URL('../src/light-table/light-table.css',import.meta.url),'utf8');
test('the compact desktop menu resets legacy details margins that inflated the masthead',()=>{
 assert.match(css,/\.light-table \.lt-menu\{[^}]*margin:0/);
});
test('presenter mode enlarges actual instrument questions and class cells, not only inherited type',()=>{
 assert.match(css,/data-presenter=true[^\n]*sur-heading h2[^\n]*font-size:clamp/);
 assert.match(css,/data-presenter=true[^\n]*ltf-class-map button[^\n]*min-height:42px/);
});

test('the teaching result action opens B-A while preserving class/display context and existing notes',()=>{
 assert.equal(typeof shell.teachingComparisonSelection,'function','explicit A/B result selection is missing');
 const held=Object.freeze({contrast:'c-d' as const,classId:20,recordId:'c-d:29:6801',order:'change' as const,scrub:50});
 assert.deepEqual(shell.teachingComparisonSelection(held),{contrast:'b-a',classId:20,order:'change',scrub:50});
 const ab=Object.freeze({contrast:'b-a' as const,classId:2,recordId:'b-a:17:6622'});
 assert.deepEqual(shell.teachingComparisonSelection(ab),ab);
 const store=new LightTableStore();store.select('flowers',held);
 const note=store.observe({title:'Unit control note',detail:'Generated navigation fixture, not scientific evidence.',source:'unit:teaching-navigation'});
 const before=JSON.stringify(note);store.select('teaching',{recipe:'A',viewIndex:5});
 store.select('flowers',shell.teachingComparisonSelection(held));
 assert.equal(store.getSnapshot().tool,'flowers');
 assert.equal(store.getSnapshot().selections.flowers?.contrast,'b-a');
 assert.equal(JSON.stringify(store.getSnapshot().observations[0]),before);
 assert.equal(store.getSnapshot().observations[0].selection.recordId,'c-d:29:6801');
});
