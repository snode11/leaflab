import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import * as state from '../src/demo-experience/state';
import * as structure from '../src/studio/structure';
import * as pages from '../src/studio/StudioPages';
import * as shell from '../src/demo-experience/Shell';
import {resolveRoute,connectStudioHistory} from '../src/navigation';
import {LiveSession} from '../src/live';
import {specimenDisplay} from '../src/studio/specimen-display';

const {EvidenceTableShell}=shell;
const callerPath='/flowers/phases/fixed?contrast=c-d&population=exact&seed=43',position={top:600,documentScroll:{top:1700,left:0},details:[true],scrolls:[{top:0,left:140}],focus:{id:'',receipt:null,label:null,text:'Exact teaching contrasts',tag:'summary'}};
const callers={flowersTeaching:callerPath,adaptiveTeaching:callerPath,bridgeAdaptive:'/flowers/phases/adaptive?gate=cost',depthActive:false};
const snapshot=()=>({path:callerPath,frames:[],callers,position,presentationEpoch:0});
test('outer Q&A captures the caller once and rejoin restores the original local stack and position',()=>{
 const capture=(state as any).captureQuestionHold,rejoin=(state as any).rejoinQuestion;assert.equal(typeof capture,'function');assert.equal(typeof rejoin,'function');
 const from={...snapshot(),label:'Pairing control · exact sensitivity',result:{data_base64:'must-not-copy'},image:{encoded:'must-not-copy'}};
 const hold=capture(undefined,from);assert.equal(hold.path,callerPath);assert.deepEqual(hold.position,position);assert.ok(!JSON.stringify(hold).includes('must-not-copy'));
 assert.equal(capture(hold,{...snapshot(),path:'/flowers/phases/adaptive?gate=cost',label:'Cost'}),hold);
 const inner={...snapshot(),path:'/flowers/records/study%3Aflowers_fixed',frames:[{path:callerPath},{path:'/flowers/phases/adaptive?gate=cost'}],questionHold:hold};
 const resumed=rejoin(inner);assert.equal(resumed.path,callerPath);assert.deepEqual(resumed.frames,[]);assert.deepEqual(resumed.position,position);assert.equal(resumed.questionHold,undefined);assert.equal(resumed.callers.flowersTeaching,callerPath);
});
test('presentation restart clears only presentation metadata while the live session/input/active attempt stay unchanged',()=>{
 const restart=(state as any).restartPresentation;assert.equal(typeof restart,'function');
 const session=new LiveSession(async()=>{throw Error('No API allowed');});
 const image={name:'synthetic.jpg',mime:'image/jpeg',encoded:'synthetic-only',sha256:'a'.repeat(64),preview:'blob:synthetic',bytes:1};
 session.snapshot={...session.snapshot,image,pending:{tomato:image},attempts:[{command:'b'.repeat(32),task:'tomato',sha256:image.sha256,phase:'running',submitted:1,image}]};
 const before=session.getSnapshot(),hold={path:callerPath,label:'Control',position,frames:[],callers};
 const restarted=restart({...snapshot(),frames:[{path:'/research'}],questionHold:hold,presentationEpoch:3});
 assert.equal(restarted.path,'/tomato/live');assert.deepEqual(restarted.frames,[]);assert.equal(restarted.questionHold,undefined);assert.equal(restarted.presentationEpoch,4);assert.equal(restarted.position,undefined);assert.equal(restarted.callers.depthActive,false);
 assert.equal(session.getSnapshot(),before);assert.equal(session.snapshot.image,image);assert.equal(session.snapshot.attempts[0].phase,'running');assert.equal(session.snapshot.attempts[0].image,image);
});
test('outer Q&A retains inspection/display metadata only and restores no raw result or job status',()=>{
 const capture=(state as any).captureQuestionSelection,restore=(state as any).restoreQuestionSelection;assert.equal(typeof capture,'function');assert.equal(typeof restore,'function');
 let calls=0;const session=new LiveSession(async()=>{calls++;throw Error('No API');}),command='d'.repeat(32),sha256='e'.repeat(64),image={name:'synthetic.jpg',mime:'image/jpeg',encoded:'private-synthetic-bytes',sha256,preview:'blob:synthetic',bytes:1};
 const result:any={model:{id:'synthetic-model'},views:Array.from({length:10},(_,index)=>({index})),prediction:{probabilities:Array(102).fill(1/102)}};
 session.snapshot={...session.snapshot,task:'flowers',image,pending:{flowers:image},attempts:[{command,task:'flowers',sha256,phase:'completed',submitted:1,result,image,viewIndex:7,classIndex:12,display:{fit:false,zoom:1.5,bounds:true,branches:true,scores:true}}]};
 specimenDisplay(session).set(image,{fit:false,zoom:1.5});const selection=capture(session,'/flowers/live/jobs/'+command+'/inputs');assert.ok(!JSON.stringify(selection).includes('private-synthetic-bytes'));assert.ok(!JSON.stringify(selection).includes('probabilities'));
 const raw=JSON.stringify(result);session.setInspection(command,{viewIndex:2,classIndex:4});session.setDisplay(command,{zoom:2,branches:false});specimenDisplay(session).set(image,{zoom:2});
 assert.equal(restore(session,selection),true);assert.equal(session.snapshot.attempts[0].viewIndex,7);assert.equal(session.snapshot.attempts[0].classIndex,12);assert.equal(session.snapshot.attempts[0].display?.zoom,1.5);assert.equal(specimenDisplay(session).get(image).zoom,1.5);assert.equal(session.snapshot.attempts[0].phase,'completed');assert.equal(JSON.stringify(result),raw);assert.equal(calls,0);
 const before=session.snapshot;assert.equal(restore(session,{inspection:{...selection.inspection,sha256:'f'.repeat(64)}}),false);assert.equal(session.snapshot,before);
});
test('Q&A holds rendered default capture/class/display values before inner inspection changes',()=>{
 const session=new LiveSession(async()=>{throw Error('No API');}),command='9'.repeat(32),result:any={model:{id:'synthetic'},views:Array.from({length:10},(_,index)=>({index})),prediction:{class_id:5,probabilities:Array(102).fill(1/102)}};
 session.snapshot={...session.snapshot,attempts:[{command,task:'flowers',sha256:'8'.repeat(64),phase:'completed',submitted:0,result}]};
 const selection=(state as any).captureQuestionSelection(session,'/flowers/live/jobs/'+command+'/inputs');session.setInspection(command,{viewIndex:8,classIndex:42});session.setDisplay(command,{fit:false,zoom:2,bounds:false,branches:true,scores:true});
 assert.equal((state as any).restoreQuestionSelection(session,selection),true);assert.equal(session.snapshot.attempts[0].viewIndex,0);assert.equal(session.snapshot.attempts[0].classIndex,5);assert.deepEqual(session.snapshot.attempts[0].display,{fit:true,zoom:1,bounds:true,branches:false,scores:false});
});
test('deferred rejoin applies controls only after the exact known result is available without requesting it',()=>{
 let calls=0;const session=new LiveSession(async()=>{calls++;throw Error('No request from display restoration');}),command='7'.repeat(32),sha256='6'.repeat(64),hold:any={inspection:{command,task:'flowers',sha256,modelId:'synthetic',viewIndex:7,classIndex:12,display:{fit:false,zoom:1.5,bounds:true,branches:true,scores:false}}};
 session.snapshot={...session.snapshot,attempts:[{command,task:'flowers',sha256,phase:'completed',submitted:0}]};const before=session.snapshot;
 assert.equal((state as any).restoreQuestionSelection(session,hold),false);assert.equal(session.snapshot,before);
 const result:any={model:{id:'synthetic'},views:Array.from({length:10},(_,index)=>({index})),prediction:{class_id:5,probabilities:Array(102).fill(1/102)}};
 session.snapshot={...session.snapshot,attempts:[{...session.snapshot.attempts[0],result}]};assert.equal((state as any).restoreQuestionSelection(session,hold),true);assert.equal(session.snapshot.attempts[0].viewIndex,7);assert.equal(session.snapshot.attempts[0].classIndex,12);assert.equal(calls,0);
 const source=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');assert.match(source,/pendingQuestionRestore/);assert.match(source,/restoreQuestionSelection\(session,pending\)/);
});
test('paired-outcome seed is explicitly admitted and malformed seed input cannot relabel A43',()=>{
 const path='/tomato/chapters/application-comparison/outcomes';
 for(const seed of ['17','29','43'])assert.equal(resolveRoute(path+'?seed='+seed+'&outcome=qwen-only').query.get('seed'),seed);
 for(const seed of ['0','42','017','43x',''])assert.equal(resolveRoute(path+'?seed='+seed).query.get('seed'),null);
 assert.equal(resolveRoute(path).query.get('seed'),null);assert.equal(resolveRoute('/research?task=tomato').scope,'tomato');assert.equal(structure.studioWorkspace('/research?task=tomato'),'research');
});
test('fixed class selection admits only exact canonical class IDs and stays scoped to fixed receipts',()=>{
 for(const value of ['0','17','101'])for(const path of ['/flowers/phases/fixed','/flowers/records/study%3Aflowers_fixed'])assert.equal(resolveRoute(path+'?class_id='+value).query.get('class_id'),value);
 for(const value of ['-1','102','017','1.0','true',''])assert.equal(resolveRoute('/flowers/phases/fixed?class_id='+value).query.get('class_id'),null);
 assert.equal(resolveRoute('/flowers/records/study%3Aflowers_adaptive?class_id=17').query.get('class_id'),null);
});
function historyFixture(path:string){
 const entries:Array<{state:any;url:string}>=[{state:null,url:'/demo#'+path}],listeners=new Map<string,Set<()=>void>>();let index=0;
 const location={pathname:'/demo',search:'',get hash(){return entries[index].url.slice(entries[index].url.indexOf('#'));}},history={scrollRestoration:'auto',get state(){return entries[index].state;},replaceState(value:unknown,_title:string,url:string){entries[index]={state:structuredClone(value),url};},pushState(value:unknown,_title:string,url:string){entries.splice(index+1);entries.push({state:structuredClone(value),url});index++;}};
 const host={history,location,addEventListener(name:string,callback:()=>void){if(!listeners.has(name))listeners.set(name,new Set());listeners.get(name)!.add(callback);},removeEventListener(name:string,callback:()=>void){listeners.get(name)?.delete(callback);}};
 return {host,back(){index--;for(const type of ['popstate','hashchange'])for(const callback of listeners.get(type)||[])callback();},forward(){index++;for(const type of ['popstate','hashchange'])for(const callback of listeners.get(type)||[])callback();}};
}
test('a presentation restart prevents browser history from resurrecting an old outer Q&A hold',()=>{
 const fixture=historyFixture(callerPath),hold={path:callerPath,label:'Control',position,frames:[],callers};
 let current:any={...snapshot(),questionHold:hold};const history=connectStudioHistory(()=>current,value=>{current=value;},fixture.host as any);
 history.push({...current,path:'/flowers/phases/adaptive?gate=cost'});
 history.push({...snapshot(),path:'/tomato/live',questionHold:undefined,presentationEpoch:1});
 fixture.back();assert.equal(current.questionHold,undefined);assert.equal(current.frames.length,0);assert.equal(current.presentationEpoch,1);fixture.forward();assert.equal(current.questionHold,undefined);history.dispose();
});
test('outer hold survives inner history traversal and rejoins with its pre-question local stack intact',()=>{
 const originalFrames=[{path:'/research?task=flowers&q=bridge',position}],hold=(state as any).captureQuestionHold(undefined,{...snapshot(),frames:originalFrames,label:'Selected pairing control'}),fixture=historyFixture(callerPath);
 let current:any={...snapshot(),frames:originalFrames,questionHold:hold};const history=connectStudioHistory(()=>current,value=>{current=value;},fixture.host as any);
 history.push({...current,path:'/flowers/phases/adaptive?gate=cost',frames:[...originalFrames,{path:callerPath,position}]});history.push({...current,path:'/flowers/records/study%3Aflowers_fixed'});
 fixture.back();assert.equal(current.questionHold.path,callerPath);fixture.forward();assert.deepEqual(current.questionHold.position,position);history.push((state as any).rejoinQuestion(current));assert.deepEqual(current.frames,originalFrames);assert.equal(current.questionHold,undefined);history.dispose();
});
test('question lenses identify mechanism, cost, earlier Tomato history and explicit deployed-model roles',()=>{
 const questions=(structure as any).walkQuestions;assert.equal(typeof questions,'function');
 for(const path of ['/flowers/phases/fixed?contrast=c-d&mode=control','/flowers/phases/adaptive?gate=cost&cost_view=brackets','/research?task=tomato'])assert.ok(questions().some((item:any)=>item.path===path),path);
 assert.ok(questions('tomato').some((item:any)=>item.path==='/tomato/method?layer=deployment'));
 assert.ok(questions('flowers').some((item:any)=>item.path==='/flowers/method?context=fixed&arm=b&layer=deployment'));
 assert.ok(questions().some((item:any)=>item.path==='/tomato/method?layer=deployment'));assert.ok(questions().some((item:any)=>item.path.includes('/flowers/method')));
});
test('the shell is a quiet Evidence Walk with separate local close and outer rejoin controls',()=>{
 const hold={path:callerPath,label:'Pairing control · exact sensitivity',position,frames:[],callers};
 const page=html(<EvidenceTableShell {...({path:'/flowers/phases/adaptive?gate=cost',navigate(){},questionHold:hold,onQuestionsOpen(){},onQuestionsCancel(){},onRejoin(){},onRestart(){},returnPath:'/flowers/records/study%3Aflowers_fixed',footer:<footer>Current source</footer>,children:<h1>Cost</h1>} as any)}/>);
 for(const text of ['evidence-walk','The Claim Test','Tomato','Flowers','Research','More','Method','Q&amp;A','Exploring from','Pairing control','Rejoin exact view','Restart the walk','keep current inputs and results','Tomato application','Flowers laboratory'])assert.ok(page.includes(text),text);
 assert.match(page,/aria-label="Study workspaces"/);assert.match(page,/id="studio-evidence"/);assert.match(page,/id="studio-finish"/);assert.ok(!page.includes('Reset everything'));
});
test('editorial primary navigation has one current destination and closes stale panels on history movement',()=>{
 for(const [path,label] of [['/flowers/phases/fixed','Flowers'],['/tomato/method?layer=deployment','Tomato'],['/research?task=tomato','Research']]){
  const page=html(<EvidenceTableShell path={path} navigate={()=>{}}>Context</EvidenceTableShell>),nav=page.match(/<nav class="walk-primary"[\s\S]*?<\/nav>/)?.[0]||'';
  assert.equal((nav.match(/aria-current="page"/g)||[]).length,1);assert.ok(nav.includes('aria-current="page">'+label));
 }
 const source=readFileSync(new URL('../src/demo-experience/Shell.tsx',import.meta.url),'utf8');
 assert.match(source,/useEffect\(\(\)=>\{setPanel\(undefined\);if\(more\.current\)more\.current\.open=false;\},\[path\]\)/);
 assert.match(source,/addEventListener\('popstate',closeOnHistory\)/);assert.match(source,/removeEventListener\('popstate',closeOnHistory\)/);
});
test('dialog keyboard boundaries wrap only between visible enabled controls in View and Q&A',()=>{
 const wrap=(shell as any).wrapDialogTab;assert.equal(typeof wrap,'function');
 for(const labels of [['Close view','Present','Reduce motion','Restart'],['Close evidence','Question','Rejoin','Reduce motion']]){
  let active:any,prevented=0,queries=0;
  const control=(label:string,options:{disabled?:boolean;hidden?:boolean;inert?:boolean;visibility?:string;tabIndex?:number}={})=>({label,tabIndex:options.tabIndex??0,visibility:options.visibility||'visible',matches:(selector:string)=>selector===':disabled'&&Boolean(options.disabled),closest:()=>options.inert?{}:null,getClientRects:()=>options.hidden?[]:[{}],focus(){active=this;}});
  const controls=labels.map(label=>control(label)),excluded=[control('Disabled',{disabled:true}),control('Hidden',{hidden:true}),control('Invisible',{visibility:'hidden'}),control('Inert',{inert:true}),control('Not tabbable',{tabIndex:-1})];
  const dialog={open:true,ownerDocument:{get activeElement(){return active;},defaultView:{getComputedStyle:(element:any)=>({visibility:element.visibility})}},querySelectorAll(){queries++;return [...excluded,...controls,...excluded];},focus(){active=dialog;}};
  const event=(shiftKey=false,key='Tab',extra={})=>({key,shiftKey,altKey:false,ctrlKey:false,metaKey:false,currentTarget:dialog,preventDefault(){prevented++;},...extra});
  active=controls.at(-1);wrap(event());assert.equal(active,controls[0]);assert.equal(prevented,1);
  active=controls[0];wrap(event(true));assert.equal(active,controls.at(-1));assert.equal(prevented,2);
  active=controls[1];wrap(event());assert.equal(active,controls[1]);wrap(event(true));assert.equal(active,controls[1]);assert.equal(prevented,2);
  const beforeQueries=queries;wrap(event(false,'Escape'));wrap(event(false,'Tab',{ctrlKey:true}));assert.equal(prevented,2);assert.equal(queries,beforeQueries);
 }
});
test('both native dialogs wire the keyboard boundary without replacing Escape or opener return',()=>{
 const source=readFileSync(new URL('../src/demo-experience/Shell.tsx',import.meta.url),'utf8'),dialogs=[...source.matchAll(/<dialog\b[^>]*onCancel=/g)].map(match=>match[0]);
 assert.equal(dialogs.length,2);for(const dialog of dialogs)assert.match(dialog,/onKeyDown=\{wrapDialogTab\}/);
 assert.equal((source.match(/onCancel=\{event=>\{event\.preventDefault\(\);close\(\);\}\}/g)||[]).length,2);
 assert.match(source,/closeDialogAndRestoreFocus\(panel==='questions'\?questions\.current:view\.current,opener\.current\)/);
 assert.match(source,/if\(dialog\?\.open\)dialog\.close\(\);\s*if\(opener\?\.isConnected\)opener\.focus\(\{preventScroll:true\}\)/);
});
test('map retains every canonical capability and distinguishes main walk from optional depth',()=>{
 const page=html(<pages.StudioMap navigate={()=>{}}/>);
 for(const workspace of structure.STUDIO_WORKSPACES)for(const destination of structure.studioSections(workspace.id))assert.ok(page.includes('#'+destination.path),destination.path);
 assert.match(page,/Main evidence walk/);assert.match(page,/Optional inspection and research depth/);assert.match(page,/different populations/i);assert.match(page,/vision-only/);
});
function studies(){const path='docs/finishing/2026-10-20/evidence-register.json',raw=readFileSync(new URL('../../../'+path,import.meta.url));return {schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,source:{path,bytes:raw.length,sha256:createHash('sha256').update(raw).digest('hex')},register:JSON.parse(raw.toString())};}
test('conclusion first-view findings, visit handback and restart remain source-scoped and nondestructive',()=>{
 const envelope=studies(),before=JSON.stringify(envelope);
 const page=html(<pages.StudioConclusion {...({navigate(){},envelope,visited:['observe','tomato','fixed'],resumePath:callerPath,onQuestionsOpen(){},onRestart(){},session:{fresh:1,retained:1,examples:1}} as any)}/>);
 for(const text of ['Four bounded claims','133/138','121/138','6,149','1,020','Your route','Opened this session','Not opened','Ask a question','Resume work','Restart the walk','keep current inputs and results','recorded example contexts'])assert.ok(page.includes(text),text);
 assert.equal(JSON.stringify(envelope),before);assert.ok(!page.includes('pooled accuracy'));
});
test('handback is deterministic validated source/route metadata, not a result or input archive',()=>{
 const envelope=studies(),before=JSON.stringify(envelope),handback=pages.walkHandback(envelope,['tomato','fixed','untrusted-key']);
 assert.equal(handback.schema,'leaflab_walk_handback_v1');assert.equal(handback.source.sha256,envelope.source.sha256);assert.equal(handback.findings.length,3);assert.equal(handback.route.find(item=>item.id==='tomato')?.opened,true);assert.ok(!JSON.stringify(handback).includes('untrusted-key'));assert.ok(!JSON.stringify(handback).includes('data_base64'));assert.ok(!JSON.stringify(handback).includes('probabilities'));assert.equal(JSON.stringify(handback),JSON.stringify(pages.walkHandback(envelope,['tomato','fixed','untrusted-key'])));assert.equal(JSON.stringify(envelope),before);
 const altered=structuredClone(envelope);altered.register.studies[0].runs[0].metrics.correct++;assert.throws(()=>pages.walkHandback(altered,[]));
});
test('new style defines the actual warm-paper editorial frame and preserves SSR/no-raster imports',()=>{
 const css=readFileSync(new URL('../src/walk/walk-shell.css',import.meta.url),'utf8');
 for(const name of ['.evidence-walk','.walk-masthead','.walk-question-hold','.walk-map','.walk-conclusion','@media'])assert.ok(css.includes(name),name);
 assert.match(css,/#f4f1e9/i);assert.match(css,/#183d30/i);assert.match(css,/prefers-reduced-motion/);
 for(const file of ['demo-experience/Shell.tsx','studio/StudioPages.tsx'])assert.doesNotMatch(readFileSync(new URL('../src/'+file,import.meta.url),'utf8'),/import\s+['"][^'"]+\.(?:css|png|jpe?g)['"]/);
});
test('narrow study links override inherited anchor padding and reflow without clipping either workspace',()=>{
 const css=readFileSync(new URL('../src/walk/walk-shell.css',import.meta.url),'utf8'),mobile=css.slice(css.indexOf('@media(max-width:760px),(max-height:699px)'));
 // The retained .studio-context-row nav a rule otherwise wins the cascade,
 // adding 20px per link and pushing Flowers to x=321.1875 in Main's 320px check.
 const links=mobile.match(/\.evidence-walk \.walk-domains a\{([^}]+)\}/)?.[1]||'',domains=mobile.match(/\.walk-domains\{([^}]+)\}/)?.[1]||'';
 assert.match(links,/padding:8px 0(?:;|$)/,'the narrow override must outrank the retained anchor rule and remove its horizontal padding');
 assert.match(links,/min-height:44px(?:;|$)/);assert.match(links,/font-size:13px(?:;|$)/);assert.match(domains,/flex-wrap:wrap(?:;|$)/);
 assert.doesNotMatch(css,/overflow-x\s*:\s*(?:hidden|clip)/);
 for(const path of ['/tomato/live','/flowers','/research']){
  const page=html(<EvidenceTableShell path={path} navigate={()=>{}}>Context</EvidenceTableShell>),nav=page.match(/<nav class="walk-domains[^"]*"[\s\S]*?<\/nav>/)?.[0]||'';
  assert.match(nav,/Tomato application/);assert.match(nav,/Flowers laboratory/);assert.doesNotMatch(nav,/aria-hidden="true"/);
 }
});
test('App supplies the actual local Atlas caller and explicit question/restart callbacks without a second session',()=>{
 const source=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');
 assert.match(source,/depthReturnPath:returnFrames\.current\.at\(-1\)\?\.path/);assert.match(source,/onQuestionsOpen=/);assert.match(source,/onRejoin=/);assert.match(source,/onRestart=/);
 assert.equal((source.match(/new LiveSession\(/g)||[]).length,1);assert.doesNotMatch(source,/session\.(?:reset|clear|cancel)\(/);
});
test('App pending-image matching excludes retained examples while explicit job and native same-SHA matching remain intact',()=>{
 const source=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8'),pending=source.match(/const pending=kind==='live'\?[^\n]+/)?.[0]||'';
 assert.match(pending,/attempt\.presentationOrigin!=='retained'/);
 assert.match(pending,/attempt\.task===task/);assert.match(pending,/attempt\.sha256===pendingImage\?\.sha256/);
 assert.match(source,/const inspected=s\.attempts\.find\(attempt=>attempt\.command===requestedJob\)/);
 assert.match(source,/const liveAttempt=inspected\|\|pending/);
});
