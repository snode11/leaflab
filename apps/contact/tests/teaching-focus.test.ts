import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as cases from '../src/demo-experience/TeachingCases';

function fixture(identity='b-a:17:4'){
 const scrolls:unknown[]=[],focus:unknown[]=[],lookups:string[]=[],nodes=new Map<string,any>();
 const pane={getAttribute:(key:string)=>key==='data-evidence-identity'?identity:null,hasAttribute:(key:string)=>key==='data-case-selected',scrollIntoView:(options:unknown)=>scrolls.push(options),focus:(options:unknown)=>focus.push(options)};
 const doc={getElementById(id:string){lookups.push(id);return nodes.get(id)||null;}};
 return {pane,doc,nodes,scrolls,focus,lookups};
}
function focusSelection(){const fn=(cases as any).focusTeachingCaseSelection;assert.equal(typeof fn,'function','Admitted selection focus must not be consumed before its exact pane exists');return fn as (record:string,previous:string,doc:any,allowFocus?:boolean)=>string;}

test('Loading → admitted exact pane consumes the selection only when present, scrolls to its start and focuses once',()=>{
 const apply=focusSelection(),f=fixture();let previous='';
 previous=apply('b-a:17:4',previous,f.doc);assert.equal(previous,'');assert.equal(f.focus.length,0);
 f.nodes.set('teaching-pinned-case',f.pane);
 previous=apply('b-a:17:4',previous,f.doc);assert.equal(previous,'b-a:17:4');
 assert.deepEqual(f.scrolls,[{block:'start'}]);assert.deepEqual(f.focus,[{preventScroll:true}]);
 previous=apply('b-a:17:4',previous,f.doc);assert.equal(previous,'b-a:17:4');assert.equal(f.focus.length,1,'Ordinary same-record data rerenders cannot refocus');assert.equal(f.scrolls.length,1);
});

test('An absent, excluded or differently identified pane never substitutes another record or consumes the request',()=>{
 const apply=focusSelection(),f=fixture('b-a:17:40');
 f.nodes.set('teaching-pinned-case',f.pane);
 assert.equal(apply('b-a:17:4','',f.doc),'');assert.equal(f.focus.length,0);assert.equal(f.scrolls.length,0);
 f.nodes.clear();assert.equal(apply('b-a:17:4','',f.doc),'');
 assert.ok(f.lookups.every(id=>id==='teaching-pinned-case'),'Never query or focus the first available case');
});

test('User interaction while loading suppresses late focus and cannot be undone by a same-record rerender',()=>{
 const apply=focusSelection(),f=fixture();let previous='';
 previous=apply('b-a:17:4',previous,f.doc,false);assert.equal(previous,'','Even an interrupted request is not consumed before admission');
 f.nodes.set('teaching-pinned-case',f.pane);
 previous=apply('b-a:17:4',previous,f.doc,false);assert.equal(previous,'b-a:17:4');
 apply('b-a:17:4',previous,f.doc,true);assert.equal(f.focus.length,0);assert.equal(f.scrolls.length,0);
 const source=readFileSync(new URL('../src/demo-experience/TeachingCases.tsx',import.meta.url),'utf8');
 assert.match(source,/previousRecord=useRef\(''\)/,'Initial selected URLs must still wait for admission');
 assert.match(source,/focusTeachingCaseSelection\(s.record,previousRecord.current,document,!focusInterrupted.current,props.restoreFocus\)/);
 assert.match(source,/\['pointerdown','keydown','wheel','touchstart'\]/);assert.match(source,/removeEventListener/);
});

test('Clearing selection returns only to that exact existing row, without adjacent-row fallback',()=>{
 const apply=focusSelection(),f=fixture();
 assert.equal(apply('','b-a:17:4',f.doc),'b-a:17:4');assert.equal(f.focus.length,0);
 f.nodes.set('teaching-open-b-a:17:4',f.pane);
 assert.equal(apply('','b-a:17:4',f.doc),'');assert.deepEqual(f.focus,[{preventScroll:true}]);assert.equal(f.scrolls.length,0);
 assert.ok(f.lookups.every(id=>id==='teaching-open-b-a:17:4'));
});
