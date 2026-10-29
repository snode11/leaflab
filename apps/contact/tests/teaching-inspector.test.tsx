import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React,{Children,isValidElement,type ReactElement,type ReactNode} from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {FlowersTeachingBody} from '../src/light-table/FlowersTeaching';
import {loadTeachingExample} from '../src/light-table/teaching-data';
function nodes(tree:ReactNode):ReactElement<any>[] {return Children.toArray(tree).flatMap(child=>isValidElement(child)?[child as ReactElement<any>,...nodes((child as ReactElement<any>).props.children)]:[]);}
const example=()=>loadTeachingExample({fetcher:async()=>new Response(readFileSync(new URL('../src/walk/data/retained-flowers.txt',import.meta.url)))});
const base={selection:{recipe:'B' as const,viewIndex:5},onChange:(_next:unknown)=>{},onObserve:(_note:unknown)=>{},replay:0,reducedMotion:true};

test('every main-page input choice opens the large viewer, while its ten internal options keep selection local',async()=>{
 const opened:unknown[]=[],changes:unknown[]=[],opener={id:'initiator'},data=await example();
 const all=nodes(FlowersTeachingBody({...base,example:data,onChange:next=>changes.push(next),onInspect:(node?:HTMLElement)=>opened.push(node)}));
 const open=all.find(n=>n.props['data-teaching-open-inspector']!==undefined);assert.ok(open,'a visible input inspector opener is required');
 open.props.onClick({currentTarget:opener});assert.equal(opened.pop(),opener);
 all.find(n=>n.props['data-teaching-student-view']===2)!.props.onClick({currentTarget:opener});
 assert.deepEqual(changes.pop(),{recipe:'B',viewIndex:2});assert.equal(opened.pop(),opener);
 const dialog=all.find(n=>n.type==='dialog');assert.ok(dialog,'selected input and controls must share one focused viewer');
 const controls=nodes(dialog).filter(n=>n.props['data-teaching-view']!==undefined);assert.equal(controls.length,10);
 controls[9].props.onClick();assert.deepEqual(changes.pop(),{recipe:'B',viewIndex:9});assert.equal(opened.length,0);
});

test('all ten viewer choices visibly bind the exact selected pixels, view name and crop location, never an invented prediction',async()=>{
 const data=await example();
 for(let index=0;index<10;index++){
  const dialog=nodes(FlowersTeachingBody({...base,selection:{recipe:'B',viewIndex:index},example:data})).find(n=>n.type==='dialog');assert.ok(dialog);
  const all=nodes(dialog),view=data.result.views[index],picture=all.find(n=>n.props['data-teaching-photo']==='inspector');assert.ok(picture);
  assert.equal(picture.props.src,'data:'+view.mime+';base64,'+view.data_base64);
  assert.equal(all.filter(n=>n.props['data-teaching-view']!==undefined&&n.props['aria-pressed']).length,1);
  assert.match(html(dialog),new RegExp(view.bounds.join(', ')));
  assert.equal(all.find(n=>n.props['data-teaching-inspector-selection']!==undefined)!.props['data-teaching-inspector-selection'],index);
  assert.match(html(dialog),/Changes here: the saved pixels and their location/);
  assert.match(html(dialog),/not a new prediction/);assert.doesNotMatch(html(dialog),/data-teaching-outcome|teacher-illustration/);
 }
});

test('viewer offers native close and cancellation, preserves explicit unavailable captures and blocks background chapter keys',async()=>{
 const data=await example();let closed=0,cancelled=0;
 const all=nodes(FlowersTeachingBody({...base,example:data,failedCaptures:[data.result.views[5].id],error:'same source unavailable',onCloseInspector:()=>closed++}));
 const dialog=all.find(n=>n.type==='dialog');assert.ok(dialog);assert.equal(dialog.props['aria-labelledby'],'teaching-inspector-title');
 dialog.props.onCancel({preventDefault(){cancelled++;}});assert.equal(closed,1);assert.equal(cancelled,1);
 nodes(dialog).find(n=>n.props['data-teaching-close-inspector']!==undefined)!.props.onClick();assert.equal(closed,2);
 assert.equal(nodes(dialog).filter(n=>n.props['data-teaching-photo']==='inspector').length,0);
 assert.match(html(dialog),/Exact capture unavailable/);assert.match(html(dialog),/last authenticated/i);
 const shell=readFileSync(new URL('../src/light-table/LightTable.tsx',import.meta.url),'utf8');assert.ok(shell.includes('dialog[open]'));
});

test('viewer keeps forward and reverse Tab on its own current focusable controls, including recovery',async()=>{
 const data=await example(),dialog=nodes(FlowersTeachingBody({...base,example:data})).find(n=>n.type==='dialog')!;
 assert.equal(typeof dialog.props.onKeyDown,'function','native browser chrome must not interrupt the inspector Tab cycle');
 let focus='',prevented=0;const close={focus(){focus='close';}},tile={focus(){focus='tile';}},retry={focus(){focus='retry';}},heading={};
 function key(active:unknown,shiftKey:boolean,targets=[close,tile]){dialog.props.onKeyDown({key:'Tab',shiftKey,preventDefault(){prevented++;},currentTarget:{ownerDocument:{activeElement:active},querySelectorAll(){return targets;}}});}
 key(close,true);assert.equal(focus,'tile');assert.equal(prevented,1);
 key(tile,false);assert.equal(focus,'close');assert.equal(prevented,2);
 key(heading,true);assert.equal(focus,'tile');assert.equal(prevented,3);
 key(retry,false,[close,tile,retry]);assert.equal(focus,'close');assert.equal(prevented,4);
 key(close,false);assert.equal(prevented,4,'ordinary Tab advances natively');
});
