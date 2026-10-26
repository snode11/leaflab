import test from 'node:test';
import assert from 'node:assert/strict';
import {Children,isValidElement,type ReactNode} from 'react';
import {readFileSync} from 'node:fs';
import * as navigation from '../src/navigation';
import * as cases from '../src/demo-experience/TeachingCases';
import {ResearchHomeView} from '../src/ResearchHome';

const parent='/flowers/phases/fixed?contrast=b-a&case_outcome=regression&case_seed=17&case_page=0&case_record=b-a%3A17%3A4',child=parent+'&case_related=c-b%3A17%3A4';
function chooser(){const fn=(navigation as any).navigationPositionTarget;assert.equal(typeof fn,'function','Fresh case entry must not be treated as restoration of cached scroll251');return fn as (path:string,options:any,frame:any,remembered:any)=>any;}

test('Normal explicit case entry/selection ignores cached coordinates without deleting remembered positions or parent frames',()=>{
 const choose=chooser(),cached={top:251},frame={path:parent,position:{top:830}},before=JSON.stringify({cached,frame});
 assert.equal(choose(parent,undefined,frame,cached),undefined);
 assert.equal(choose(parent,{depth:true},frame,cached),undefined);
 assert.equal(choose(child,{depth:true},frame,{top:943.5}),undefined);
 for(const route of ['/flowers/phases/fixed','/evidence/fixed'])for(const outcome of ['correction','regression'])assert.equal(choose(route+'?case_outcome='+outcome,{},undefined,cached),undefined);
 assert.equal(JSON.stringify({cached,frame}),before);
 const app=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');
 assert.match(app,/const target=navigationPositionTarget\(path,options,returnFrames.current.at\(-1\),positions.current\[path\]\)/,'The actual App must use the intent-specific chooser');
});

test('Explicit Back/Resume retains exact matching frame then remembered fallback; unrelated cached navigation remains useful',()=>{
 const choose=chooser(),cached={top:251},parentPosition={top:830},childPosition={top:943.5};
 assert.equal(choose(parent,{restore:true},{path:parent,position:parentPosition},cached),parentPosition);
 assert.equal(choose(child,{restore:true},{path:child,position:childPosition},cached),childPosition);
 assert.equal(choose(parent,{restore:true},{path:'/elsewhere',position:parentPosition},cached),cached);
 assert.equal(choose(parent,{restore:true},undefined,cached),cached);
 for(const path of ['/research?task=flowers','/flowers/phases/fixed?contrast=c-d','/tomato/claim-test?case=E01&comparison=crop'])assert.equal(choose(path,undefined,undefined,cached),cached);
 const app=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');
 assert.match(app,/restoringPosition.current=target/);assert.match(app,/restoreFocus:Boolean\(restoringPosition.current\)/);
});

test('Authoritative restoration leaves case focus pending and untouched; a later explicit fresh entry can own selection focus',()=>{
 const focus=(cases as any).focusTeachingCaseSelection;assert.equal(typeof focus,'function');let moved=0;
 const pane={hasAttribute:()=>true,getAttribute:()=> 'b-a:17:4',scrollIntoView:()=>moved++,focus:()=>moved++},doc={getElementById:()=>pane};
 let previous=focus('b-a:17:4','',doc,true,true);assert.equal(previous,'','Mount focus may not consume the authoritative held-view request');assert.equal(moved,0);
 previous=focus('b-a:17:4',previous,doc,true,false);assert.equal(previous,'b-a:17:4');assert.equal(moved,2);
 const source=readFileSync(new URL('../src/demo-experience/TeachingCases.tsx',import.meta.url),'utf8');
 assert.match(source,/if\(props.restoreFocus\|\|!s.open/);assert.match(source,/!focusInterrupted.current,props.restoreFocus\)/);
 const related=readFileSync(new URL('../src/demo-experience/TeachingRelatedCase.tsx',import.meta.url),'utf8');assert.match(related,/if\(props.restoreFocus\)return/,'Related child heading must not overwrite source→child held focus');
});

test('Home Resume and existing named teaching returns explicitly request restoration, while new study links do not',()=>{
 const calls:any[][]=[],tree=ResearchHomeView({navigate:(...args:any[])=>calls.push(args),counts:null,resume:{flowers:{path:parent,label:'Exact parent record'}}});
 const links:any[]=[];const walk=(node:ReactNode)=>Children.forEach(node,item=>{if(isValidElement<{children?:ReactNode;to?:string}>(item)){if(typeof item.type==='function'&&item.props.to)links.push(item);walk(item.props.children);}});walk(tree);
 const activate=(path:string)=>{const link=links.find(node=>node.props.to===path);assert.ok(link);const anchor=link.type(link.props);anchor.props.onClick({button:0,metaKey:false,ctrlKey:false,shiftKey:false,altKey:false,preventDefault(){}});};
 activate(parent);assert.deepEqual(calls.pop(),[parent,{restore:true}]);activate('/flowers');const open=calls.pop()!;assert.equal(open[0],'/flowers');assert.equal(open[1],undefined);
 for(const file of ['demo-experience/ResearchScenes.tsx','LivePages.tsx','demo-experience/FlowersInspector.tsx']){
  const source=readFileSync(new URL('../src/'+file,import.meta.url),'utf8');
  assert.match(source,/navigate\(props.teachingReturnPath\|\|'\/flowers\/phases\/fixed',props.teachingReturnPath\?\{restore:true\}:undefined\)/,file+' must retain its intentional teaching-return restoration');
 }
});

test('Back to matching rows requests its known ledger position, distinct from selecting a new case or filter',()=>{
 const source=readFileSync(new URL('../src/demo-experience/TeachingCases.tsx',import.meta.url),'utf8');
 assert.match(source,/change\(\{case_record:null,case_related:null\},true\)\}>← Back to matching rows/);
 assert.match(source,/restore\?\{restore:true\}:undefined/);
});
