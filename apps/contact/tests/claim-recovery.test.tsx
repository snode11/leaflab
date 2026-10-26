import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import React,{Children,type ReactElement} from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {loadSavedTomatoTrials} from '../src/claim-test/saved-trials';

test('a never-settling saved read reaches a bounded same-source failure and aborts its GET',async()=>{
 let signal:AbortSignal|undefined,called='';
 const fetcher=((path:string,init:RequestInit)=>{called=path;signal=init.signal as AbortSignal;return new Promise(()=>{});}) as typeof fetch;
 const result=loadSavedTomatoTrials(fetcher,undefined,5);
 const outcome=await Promise.race([result.then(()=>false,()=>true),new Promise<boolean>(resolve=>setTimeout(()=>resolve(false),70))]);
 assert.equal(outcome,true,'saved read must not remain pending forever');assert.equal(called,'/api/tomato-review/saved-trials');assert.equal(signal?.aborted,true);
});
test('caller cancellation remains AbortError and clears the deadline without a substitute read',async()=>{
 const controller=new AbortController();let count=0;
 const result=loadSavedTomatoTrials((()=>{count++;return new Promise(()=>{});}) as typeof fetch,controller.signal,40);
 controller.abort();
 const outcome=await Promise.race([result.then(()=>null,error=>error),new Promise(resolve=>setTimeout(()=>resolve(null),70))]);
 assert.equal((outcome as Error)?.name,'AbortError');assert.equal(count,1);
});
test('failed retained image offers only exact same-image retry and keeps its identity visible',async()=>{
 assert.ok(existsSync(new URL('../src/claim-test/SavedEvidenceImage.tsx',import.meta.url)),'same-image recovery is missing');
 const {SavedEvidenceImageFrame}=await import('../src/claim-test/SavedEvidenceImage');
 const props={src:'data:image/png;base64,c2F2ZWQ=',alt:'Exact saved pixels',identity:'a'.repeat(64),failed:true,onFail(){},onRetry(){retries++;}};let retries=0;
 const frame=SavedEvidenceImageFrame(props),markup=html(frame);
 assert.match(markup,/Retry this exact image/);assert.ok(markup.includes(props.identity));assert.doesNotMatch(markup,/<img|https:|Run|another image/);
 const buttons=Children.toArray(frame.props.children).filter((child:any)=>child?.type==='button') as ReactElement<any>[];
 assert.equal(buttons.length,1);buttons[0].props.onClick({currentTarget:{ownerDocument:{activeElement:null}}});assert.equal(retries,1);
 const recovered=html(SavedEvidenceImageFrame({...props,failed:false}));assert.ok(recovered.includes(props.src));assert.match(recovered,/alt="Exact saved pixels"/);
});
test('failed image retry remains above photo hit targets without changing their normal stacking',()=>{
 const css=readFileSync(new URL('../src/claim-test/saved-trial.css',import.meta.url),'utf8');
 const failure=css.match(/\.saved-original-plane>\.saved-image-missing,\.saved-returned-plane>\.saved-image-missing\{([^}]*)\}/)?.[1];
 assert.ok(failure);assert.match(failure,/position:relative/);assert.match(failure,/z-index:2/);
});
test('a failed public wall photograph can retry its exact item without a nested button or substitute URL',()=>{
 const source=readFileSync(new URL('../src/TomatoReview.tsx',import.meta.url),'utf8'),card=source.slice(source.indexOf('function PublicWallCard'));
 assert.match(card,/onClick=\{\(\)=>\{setFailed\(false\);select\(item\.id\);\}\}/);
 assert.match(card,/Select to retry this exact image/);assert.match(card,/src=\{item\.image_url\}/);
 assert.equal((card.match(/<button/g)||[]).length,1);
});
test('failed image inside a capture control has a noninteractive fallback, never a nested Retry button',async()=>{
 const {SavedEvidenceImageFrame}=await import('../src/claim-test/SavedEvidenceImage');
 const props={src:'data:image/png;base64,c2F2ZWQ=',alt:'Exact capture 5',identity:'capture-5',failed:true,showRetry:false,onFail(){},onRetry(){assert.fail('thumbnail fallback must not own a Retry action');}};
 const markup=html(<button type="button" data-view-index="5">{SavedEvidenceImageFrame(props)}</button>);
 let depth=0,maxDepth=0;for(const tag of markup.matchAll(/<button\b[^>]*>|<\/button>/g)){depth+=tag[0].startsWith('</')?-1:1;maxDepth=Math.max(maxDepth,depth);}
 assert.equal(maxDepth,1,'failed capture fallback must not nest an interactive control');
 assert.doesNotMatch(markup,/<div|<p>|Retry this exact image/);assert.match(markup,/capture-5/);
});

for(const scenario of ['retry-owns-focus','user-moved-focus','selected-control-absent'] as const)test('exact thumbnail Retry focus: '+scenario,async()=>{
 const {CaptureContactSheet}=await import('../src/claim-test/ModelInputInspector');
 const retained=JSON.parse(readFileSync(new URL('../../../outputs/experiment_studio/20261024/native-session.raw.json',import.meta.url),'utf8'));
 const result=retained.attempts.find((a:any)=>a.result.request_id==='f97ee48bd89d43b99207f4c224ce5fa8').result;
 const before=JSON.stringify(result),failed=result.demo_result.views[5],events:string[]=[];let selections=0;
 const doc={activeElement:null as unknown},elsewhere={id:'another-control'};
 const selected={focus(options:FocusOptions){assert.deepEqual(options,{preventScroll:true});events.push('focus:8');doc.activeElement=selected;}};
 const trace={focus(options:FocusOptions){assert.deepEqual(options,{preventScroll:true});events.push('focus:trace');doc.activeElement=trace;}};
 const root={querySelector(selector:string){return selector.includes('.mii-contact-sheet')?(scenario==='selected-control-absent'?null:selected):selector==='[data-capture-trace]'?trace:null;}};
 const retry={ownerDocument:doc,closest(selector:string){assert.equal(selector,'.model-input-instrument');return root;}};
 doc.activeElement=scenario==='user-moved-focus'?elsewhere:retry;
 const tree=CaptureContactSheet({views:result.demo_result.views,viewIndex:8,failedIds:[failed.id],onSelect(){selections++;},onFail(){},onRetry(id){
  assert.equal(id,failed.id);events.push('retry:5');if(doc.activeElement===retry)doc.activeElement='BODY';
 }});
 const recovery=(Children.toArray(tree.props.children) as ReactElement<any>[]).find(child=>child.props.className==='mii-thumbnail-recovery')!;
 const button=(Children.toArray(recovery.props.children) as ReactElement<any>[]).find(child=>child.type==='button')!;
 button.props.onClick({currentTarget:retry});
 assert.deepEqual(events,scenario==='user-moved-focus'?['retry:5']:['focus:'+(scenario==='selected-control-absent'?'trace':'8'),'retry:5']);
 assert.equal(doc.activeElement,scenario==='user-moved-focus'?elsewhere:scenario==='selected-control-absent'?trace:selected);
 doc.activeElement=elsewhere;await Promise.resolve();assert.equal(doc.activeElement,elsewhere,'no late load/completion may reclaim focus');
 assert.equal(selections,0);assert.equal(JSON.stringify(result),before);
});

for(const scenario of ['selected-capture','user-moved-focus','trace-fallback','crop-trace','crop-region'] as const)test('generic retained-image Retry focus: '+scenario,async()=>{
 const {SavedEvidenceImageFrame}=await import('../src/claim-test/SavedEvidenceImage');
 const events:string[]=[],doc={activeElement:null as unknown},elsewhere={id:'different-control'};
 const owner=(id:string)=>({focus(options:FocusOptions){assert.deepEqual(options,{preventScroll:true});events.push('focus:'+id);doc.activeElement=this;}});
 const selected=owner('capture-8'),trace=owner('capture-trace'),cropTrace=owner('crop-trace'),region=owner('selected-region');
 const inspector={querySelector(selector:string){return selector.includes('.mii-contact-sheet')?(scenario==='trace-fallback'?null:selected):selector==='[data-capture-trace]'?trace:null;}};
 const crop={querySelector(selector:string){return selector==='[data-crop-trace]'?(scenario==='crop-region'?null:cropTrace):selector.includes('.saved-region-controls')?region:null;}};
 const button={ownerDocument:doc,closest(selector:string){return selector==='.model-input-instrument'?scenario.startsWith('crop-')?null:inspector:selector==='.saved-crop-instrument'?crop:null;}};
 doc.activeElement=scenario==='user-moved-focus'?elsewhere:button;
 const props={src:'data:image/png;base64,c2F2ZWQ=',alt:'Exact selected pixels',identity:'selected-rgb-sha',failed:true,onFail(){},onRetry(){events.push('retry:exact');if(doc.activeElement===button)doc.activeElement='BODY';}};
 const frame=SavedEvidenceImageFrame(props),retry=(Children.toArray(frame.props.children) as ReactElement<any>[]).find(child=>child.type==='button')!;
 retry.props.onClick({currentTarget:button});
 const destination=scenario==='user-moved-focus'?elsewhere:scenario==='trace-fallback'?trace:scenario==='crop-trace'?cropTrace:scenario==='crop-region'?region:selected;
 const focusName=scenario==='trace-fallback'?'capture-trace':scenario==='crop-trace'?'crop-trace':scenario==='crop-region'?'selected-region':'capture-8';
 assert.deepEqual(events,scenario==='user-moved-focus'?['retry:exact']:['focus:'+focusName,'retry:exact']);assert.equal(doc.activeElement,destination);
 doc.activeElement=elsewhere;await Promise.resolve();assert.equal(doc.activeElement,elsewhere,'late completion or repeated failure must not reclaim focus');
 const recovered=html(SavedEvidenceImageFrame({...props,failed:false}));assert.ok(recovered.includes(props.src));assert.match(recovered,/alt="Exact selected pixels"/);
});
