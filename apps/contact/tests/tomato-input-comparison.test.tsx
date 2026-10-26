import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
import React,{Children,isValidElement,type ReactElement} from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import * as live from '../src/experiment-studio/TomatoChallenge';
import {SavedTrialView,resolveSavedTrial,savedTrialSourceRef} from '../src/claim-test/SavedTrialPage';
import {ClaimTurnStore} from '../src/claim-test/turn';
import type {SavedTomatoTrials} from '../src/claim-test/saved-trials';
import type {ExperimentAttempt,ExperimentSource,TomatoExperimentSession} from '../src/experiment-studio/session';
import type {TomatoReviewData} from '../src/tomato-review';
import {ResultPresentationStore} from '../src/result-effects/presentation';
import {ResultPresentationProvider} from '../src/result-effects/context';

// Existing pinned evidence, read in memory only; no decoding, producer or native call.
const bytes=readFileSync(new URL('../../../outputs/experiment_studio/20261024/native-session.raw.json',import.meta.url));
assert.equal(createHash('sha256').update(bytes).digest('hex'),'74ca295c9b66714158f8980154912c7056666e286bfca349bb593f83e3a393eb');
const raw=JSON.parse(bytes.toString());
function saved():SavedTomatoTrials{
 const cases=['E01','E02'].map(id=>{
  const source=raw.sources.find((s:any)=>s.caseId===id);
  const attempts=raw.attempts.filter((a:any)=>a.sourceKey===source.key).map((a:any)=>({command:a.command,kind:a.kind,region:a.region,baselineCommand:a.baselineCommand,role:a.kind==='baseline'?'original':a.region[0]===0&&a.region[1]===0?'identity-control':a.region[0]===0?'earlier-crop':'crop',result:a.result}));
  return {id,alias:source.alias,reference:source.reference,original:{sha256:source.sha256,width:source.width,height:source.height,image_url:'/api/tomato-review/historical/'+source.alias+'.jpg'},baselineCommand:attempts.find((a:any)=>a.role==='original').command,defaultComparison:'crop',comparisons:attempts.filter((a:any)=>a.role!=='original').map((a:any)=>({id:a.role,command:a.command})),attempts};
 });
 return {schema:'leaflab_saved_tomato_trials_v1',status:'complete',origin:'saved',live_inference:false,projection:false,class_order:['early_blight','late_blight','leaf_mold'],source:{path:'outputs/experiment_studio/20261024/native-session.raw.json',bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')},cases} as SavedTomatoTrials;
}
function savedView(panel='compare',id='E02',revealed=true){
 const data=saved(),claims=new ClaimTurnStore(),query=new URLSearchParams({case:id,comparison:'crop',panel}),selection=resolveSavedTrial(data,query),turn=claims.select(selection.case.id,selection.comparison),store=new ResultPresentationStore(),navigation:string[]=[];
 if(revealed)claims.reveal(turn.id,savedTrialSourceRef(data,selection));
 const render=()=>html(<ResultPresentationProvider store={store}><SavedTrialView route="/tomato/claim-test" query={query} navigate={path=>navigation.push(path)} onReceipt={()=>{}} data={data} claims={claims} turn={claims.get(turn.id)!}/></ResultPresentationProvider>);
 return {data,claims,turn,store,selection,render,navigation};
}
function liveView(){
 const sourceRaw=raw.sources.find((s:any)=>s.caseId==='E02'),source:ExperimentSource={...sourceRaw,preview:'data:'+sourceRaw.mime+';base64,'+sourceRaw.dataBase64};
 const retained:ExperimentAttempt[]=raw.attempts.filter((a:any)=>a.sourceKey===sourceRaw.key).map((a:any)=>({...a,source}));
 const selected=retained.find(a=>a.region?.[0]===180)!,attempts=retained.filter(a=>a.kind==='baseline'||a===selected);
 const snapshot={source,region:[...selected.region!],attempts,viewedCommand:selected.command as string|undefined,checking:false,readiness:{ready:true,model_id:selected.modelId}};
 let calls=0;const forbidden=()=>{calls++;throw Error('Presentation must not request, recover or infer');};
 const session={getSnapshot:()=>snapshot,subscribe:()=>()=>{},busy:()=>false,check:forbidden,run:forbidden,recover:forbidden,exportSession:()=>({sources:[source],attempts})} as unknown as TomatoExperimentSession;
 const photo={alias:source.alias,image_id:source.imageId,case_id:source.caseId,image_url:'/api/tomato-review/historical/'+source.alias+'.jpg',sha256:source.sha256,bytes:source.bytes,reference:source.reference,compact:'early_blight',qwen43:'leaf_mold',probabilities:selected.result!.demo_result.prediction.probabilities,source:'Retained fixture'};
 const data={historical:{population:138,photos:[photo]},public_diagnostic:{}} as unknown as TomatoReviewData;
 const render=()=>html(<live.TomatoChallengePage route="/tomato/challenge" query={new URLSearchParams('case=T013')} navigate={()=>{}} onReceipt={()=>{}} session={session} data={data}/>);
 return {source,selected,snapshot,render,calls:()=>calls};
}
test('saved compare and expanded inspection keep both native operands and answers pinned',()=>{
 for(const panel of ['compare','explain']){
  const f=savedView(panel),before=JSON.stringify(f.data),markup=f.render();
  assert.ok(markup.includes('data-comparison-contract="tomato-inputs"'),'saved '+panel+' needs the persistent original/crop stage');
  assert.ok(markup.includes('Keep the model. Change the framing.'));
  assert.ok(markup.includes('data-comparison-mode="saved-replay"'));
  assert.ok(markup.includes('data-inspection-open="'+(panel==='explain')+'"'),'inspection must expose the answer-strip pinning state');
  assert.ok(markup.includes('data-operand="original"')&&markup.includes('data-operand="crop"'),'both named answers must survive inspection');
  assert.ok(markup.includes('Early blight')&&markup.includes('Late blight'));
  assert.ok(markup.includes('data:'+f.selection.selected.result.input.mime+';base64,'+f.selection.selected.result.input.data_base64));
  assert.equal(JSON.stringify(f.data),before);
 }
});
test('saved replay offers explicit inspect/trace/live transition, never a Run action or automatic command',()=>{
 const f=savedView(),before=JSON.stringify(f.claims.exportSummary()),markup=f.render();
 for(const label of ['Replay trace','Inspect saved inputs','Start new live crop'])assert.ok(markup.includes(label),label+' must be a separate action');
 assert.ok(!/Run (?:crop|selected region|this region)|Recover this captured experiment/.test(markup));
 assert.equal(JSON.stringify(f.claims.exportSummary()),before);assert.deepEqual(f.navigation,[]);
});
test('saved Explain continues primarily to Flowers teaching and retains failures as a secondary path',()=>{
 const markup=savedView('explain').render();
 assert.ok(/<button class="primary"[^>]*>Continue to Flowers teaching/.test(markup),'the presenter continuation is teaching, not another diagnostic detour');
 assert.ok(markup.includes('data-continue-to="/flowers/phases/fixed"'));
 assert.ok(markup.includes('Keep the failures in view'));
});
test('E02 retains the actual near-tie margin and common full-scale graph/table in inspection',()=>{
 const markup=savedView('explain').render();
 assert.ok(markup.includes('0.0335484743 pp'),'do not round the real near tie into a different comparison');
 for(const label of ['0%','25%','50%','75%','100%'])assert.ok(markup.includes(label));
 assert.equal((markup.match(/data-comparison-class-row=/g)||[]).length,3,'three typed aggregate classes, not captured-tile scores');
 assert.ok(markup.includes('Whole-photo reference:')&&markup.includes('Crop reference not independently established'));
});
test('optional unrevealed saved turn retains the existing expectation gate without answer leakage',()=>{
 const f=savedView('compare','E02',false),markup=f.render();
 assert.ok(markup.includes('Skip expectation and reveal'));
 assert.ok(!markup.includes('data-comparison-class-row=')&&!markup.includes('0.0335484743 pp'));
 assert.equal(f.claims.get(f.turn.id)!.revealed,false);
});
test('live draft edits retain last completed crop pixels and submitted bounds independently',()=>{
 const f=liveView(),before=JSON.stringify(f.selected.result);f.snapshot.region=[0,0,100,100];f.snapshot.viewedCommand=undefined;
 const markup=f.render();
 assert.ok(markup.includes('data-comparison-contract="tomato-inputs"'),'live needs the same persistent visual grammar');
 assert.ok(markup.includes('Draft · not run')&&markup.includes('Last completed crop'));
 assert.ok(markup.includes('data-submitted-bounds="180,180,440,400"'),'editing must not rebind the result to the draft');
 assert.ok(markup.includes('data-draft-bounds="0,0,100,100"'));
 assert.ok(markup.includes('data:'+f.selected.result!.input.mime+';base64,'+f.selected.result!.input.data_base64));
 assert.equal(JSON.stringify(f.selected.result),before);assert.equal(f.calls(),0);
});
test('failed or uncertain new live command is distinct from the retained completed crop',()=>{
 for(const phase of ['failed','uncertain'] as const){
  const f=liveView(),command='e'.repeat(32),attempt={...f.selected,command,region:[0,0,100,100] as [number,number,number,number],phase,result:undefined,error:'Exact new request '+phase};
  f.snapshot.attempts=[...f.snapshot.attempts,attempt];f.snapshot.viewedCommand=command;
  const markup=f.render();
  assert.ok(markup.includes('Last completed crop'),'one-sided failure must not erase the previous completed input');
  assert.ok(markup.includes('data-active-command="'+command+'"'));
  assert.ok(markup.includes('Exact new request '+phase));assert.ok(markup.includes(f.selected.command));assert.equal(f.calls(),0);
 }
});
test('working-object source keeps completed bounds rather than borrowing a newer draft',()=>{
 const code=readFileSync(new URL('../src/experiment-studio/TomatoChallenge.tsx',import.meta.url),'utf8');
 const effect=code.match(/useEffect\(\(\)=>\{(if\(source\)props\.onWorkingObject\?\.[\s\S]*?)\},\[source\?\.sha256,selected\?\.command/);
 assert.ok(effect,'exercise the actual plain-JavaScript working-object publication');
 const f=liveView(),draft=[0,0,100,100];f.snapshot.region=draft;let published:any;
 new Function('source','selected','s','alias','props',effect[1])(f.source,f.selected,f.snapshot,'T013',{onWorkingObject(value:any){published=value;}});
 assert.equal(published.source.requestId,f.selected.command);
 assert.deepEqual(published.source.region,f.selected.result!.region,'completed command must keep its submitted geometry');
 assert.deepEqual(f.snapshot.region,draft,'publishing the completed source must not roll back the editable draft');
});
test('inspecting an older successful history row does not call it the last completed crop',()=>{
 const f=liveView(),newer={...f.selected,command:'d'.repeat(32),region:[0,0,100,100] as [number,number,number,number],result:{...f.selected.result!,request_id:'d'.repeat(32),region:[0,0,100,100] as [number,number,number,number]}};
 f.snapshot.attempts=[...f.snapshot.attempts,newer];
 const markup=f.render();assert.ok(markup.includes('Selected completed crop'),'history selection is not the latest completion');
 assert.ok(markup.includes('data-submitted-bounds="180,180,440,400"'));assert.equal(f.calls(),0);
});
test('viewing an original-only history row never relabels that original as a submitted crop',()=>{
 const f=liveView();f.snapshot.viewedCommand=f.snapshot.attempts.find(a=>a.kind==='baseline')!.command;
 const markup=f.render(),crop=markup.match(/<section data-operand="crop">([\s\S]*?)<\/section>/)![1];
 assert.ok(crop.includes('No admitted answer yet.'),'the original response cannot fill the crop answer slot');
 assert.ok(!markup.includes('data-pinned-returned-input='));
 assert.ok(!markup.includes('data-score-connector='));
 assert.equal((markup.match(/data-fixed-endpoint=/g)||[]).length,3,'retain the real single-original class vector');
 assert.equal(f.calls(),0);
});
test('class pin is typed and independent of the Claims captured-input selection',()=>{
 const key=(live as any).comparisonClassBinding;assert.equal(typeof key,'function','missing pair-bound class selection');
 const f=savedView('explain'),binding=key(f.selection.baseline.result,f.selection.selected.result);
 f.claims.setView(f.turn.id,8);f.store.selectClass(binding,2);
 const markup=f.render();assert.ok(markup.includes('data-selected-class="leaf_mold"'));assert.equal(f.claims.get(f.turn.id)!.viewIndex,8);
 assert.ok(markup.includes('Detail 8'));assert.ok(!markup.includes('Tile score'));
});
test('class table native buttons select only the exact label and preserve score coordinates',()=>{
 const Rows=(live as any).ComparisonClassRows;assert.equal(typeof Rows,'function','missing linked graph/table rows');
 const f=savedView(),chosen:string[]=[],tree=Rows({baseline:f.selection.baseline.result,selected:f.selection.selected.result,selectedClass:'late_blight',onSelectClass:(label:string)=>chosen.push(label)});
 function nodes(node:React.ReactNode):ReactElement<any>[] {return Children.toArray(node).flatMap(child=>isValidElement(child)?[child,...nodes((child as ReactElement<any>).props.children)]:[]);}
 const buttons=nodes(tree).filter(n=>n.type==='button'&&n.props['data-pin-class']);
 assert.deepEqual(buttons.map(n=>n.props['data-pin-class']),['early_blight','late_blight','leaf_mold']);
 for(const i of [2,0,1])buttons[i].props.onClick();assert.deepEqual(chosen,['leaf_mold','early_blight','late_blight']);
 const markup=html(tree);assert.equal((markup.match(/data-fixed-endpoint=/g)||[]).length,6);assert.ok(!/<animate|count-up/.test(markup));
});
test('graph hover and focus preview the exact class without pinning; graph click pins that same typed label',()=>{
 const Rows=(live as any).ComparisonClassRows,f=savedView(),previews:Array<string|undefined>=[],pinned:string[]=[];
 const tree=Rows({baseline:f.selection.baseline.result,selected:f.selection.selected.result,selectedClass:'late_blight',onPreviewClass:(label?:string)=>previews.push(label),onSelectClass:(label:string)=>pinned.push(label)});
 function nodes(node:React.ReactNode):ReactElement<any>[] {return Children.toArray(node).flatMap(child=>isValidElement(child)?[child,...nodes((child as ReactElement<any>).props.children)]:[]);}
 const all=nodes(tree),svg=all.find(n=>n.type==='svg')!,rows=all.filter(n=>n.type==='g'&&n.props['data-score-class']);
 assert.equal(svg.props.role,'group','an image role would hide its interactive class descendants');
 assert.deepEqual(rows.map(n=>n.props['data-score-class']),['early_blight','late_blight','leaf_mold']);
 for(const row of rows){assert.equal(row.props.role,'button');assert.equal(row.props.tabIndex,0);assert.equal(typeof row.props.onMouseEnter,'function');assert.equal(typeof row.props.onFocus,'function');}
 rows[0].props.onMouseEnter();rows[2].props.onFocus();assert.deepEqual(previews,['early_blight','leaf_mold']);assert.deepEqual(pinned,[]);
 rows[2].props.onBlur();rows[0].props.onMouseLeave();assert.deepEqual(previews.slice(-2),[undefined,undefined]);
 rows[1].props.onClick();assert.deepEqual(pinned,['late_blight']);
 assert.equal(rows[1].props['aria-pressed'],true);
 for(const row of rows){const hit=nodes(row.props.children).find(n=>n.props.className==='comparison-row-hit');assert.ok(hit,'the entire row needs an explicit transparent hit target');assert.equal(hit.props.fill,'transparent');}
 assert.equal(f.claims.get(f.turn.id)!.viewIndex,0,'graph preview/pin is not a capture selection');
});
test('graph Enter and Space pin the label without scrolling, and all endpoints stay at their original coordinates',()=>{
 const Rows=(live as any).ComparisonClassRows,f=savedView(),pinned:string[]=[],props={baseline:f.selection.baseline.result,selected:f.selection.selected.result,onSelectClass:(label:string)=>pinned.push(label)};
 function nodes(node:React.ReactNode):ReactElement<any>[] {return Children.toArray(node).flatMap(child=>isValidElement(child)?[child,...nodes((child as ReactElement<any>).props.children)]:[]);}
 const tree=Rows({...props,selectedClass:'late_blight'}),rows=nodes(tree).filter(n=>n.type==='g'&&n.props['data-score-class']);
 let prevented=0,stopped=0;const event=(key:string)=>({key,preventDefault(){prevented++;},stopPropagation(){stopped++;}});
 assert.equal(typeof rows[1].props.onKeyDown,'function','graph rows need keyboard activation');
 rows[1].props.onKeyDown(event('Enter'));rows[0].props.onKeyDown(event(' '));rows[2].props.onKeyDown(event('ArrowRight'));
 assert.deepEqual(pinned,['late_blight','early_blight']);assert.equal(prevented,2);assert.equal(stopped,2);
 const endpoints=(n:React.ReactNode)=>nodes(n).filter(e=>e.props['data-fixed-endpoint']).map(e=>({type:e.type,cx:e.props.cx,cy:e.props.cy,d:e.props.d,transform:e.props.transform}));
 assert.deepEqual(endpoints(tree),endpoints(Rows({...props,selectedClass:'early_blight'})));
 assert.deepEqual(endpoints(tree),endpoints(Rows({...props,selectedClass:'leaf_mold'})));
 assert.ok(!/<animate|count-up/.test(html(tree)));assert.ok(html(tree).includes('100%'));
});
test('comparison photo plane explicitly releases the legacy 380px cap without losing its true ratio',()=>{
 const css=readFileSync(new URL('../src/experiment-studio/comparison-stage.css',import.meta.url),'utf8');
 const plane=css.match(/\.tomato-input-stage \.saved-original-plane\{([^}]*)\}/)![1];
 assert.ok(/max-width:none/.test(plane),'large photo pane must not retain the old 380px cap');
 assert.ok(plane.includes('--comparison-source-ratio'),'region hit targets still use the real image aspect ratio');
 assert.ok(!plane.includes('transform:'));
});
test('only an explicit matching inspection gesture can focus/scroll the admitted panel',()=>{
 const apply=(live as any).applyComparisonInspectionGesture;assert.equal(typeof apply,'function','missing gesture-only inspection navigation');
 const events:string[]=[],panel={isConnected:true,style:{} as Record<string,string>,parentElement:{querySelector(){return {getBoundingClientRect:()=>({height:136})};}},ownerDocument:{defaultView:{getComputedStyle:()=>({top:'78px'})}},focus(options:unknown){assert.deepEqual(options,{preventScroll:true});events.push('focus:inspection');},scrollIntoView(options:unknown){assert.deepEqual(options,{block:'start',behavior:'instant'});events.push('scroll:inspection');}};
 assert.equal(apply(undefined,'pair-A',true,panel,null),false,'restored-open view has no gesture');
 assert.equal(apply({kind:'inspect',identity:'pair-B'},'pair-A',true,panel,null),false,'obsolete source gesture must not move focus');
 assert.equal(apply({kind:'inspect',identity:'pair-A'},'pair-A',false,panel,null),false,'wait for admitted inspection DOM');
 assert.deepEqual(events,[]);
 assert.equal(apply({kind:'inspect',identity:'pair-A'},'pair-A',true,panel,null),true);
 assert.deepEqual(events,['focus:inspection','scroll:inspection']);assert.equal(panel.style.scrollMarginTop,'230px','heading must clear the sticky answer strip');
});
test('Back restores the real workspace scroll and opener without changing source/capture/class choices',()=>{
 const capture=(live as any).captureComparisonViewport,apply=(live as any).applyComparisonInspectionGesture;
 assert.equal(typeof capture,'function','missing original workspace return position');assert.equal(typeof apply,'function');
 const events:string[]=[],choices={source:'pair-A',capture:8,class:'leaf_mold'},before=JSON.stringify(choices);
 const workspace={isConnected:true,scrollTop:412,scrollLeft:7,scrollTo(options:any){assert.deepEqual(options,{top:412,left:7,behavior:'instant'});events.push('scroll:compare');this.scrollTop=options.top;this.scrollLeft=options.left;}};
 const opener={isConnected:true,closest(selector:string){assert.equal(selector,'#main-workspace');return workspace;},focus(options:unknown){assert.deepEqual(options,{preventScroll:true});events.push('focus:opener');}};
 const position=capture(opener);workspace.scrollTop=900;
 assert.equal(apply({kind:'return',identity:'pair-A',position},'pair-A',false,null,opener),true);
 assert.deepEqual(events,['scroll:compare','focus:opener']);assert.equal(workspace.scrollTop,412);assert.equal(JSON.stringify(choices),before);
});
test('comparison styling owns the forest paired composition and preserves reduced-motion and keyboard states',()=>{
 const path=new URL('../src/experiment-studio/comparison-stage.css',import.meta.url);assert.ok(existsSync(path),'comparison composition stylesheet is missing');
 const css=readFileSync(path,'utf8');
 for(const token of ['.tomato-input-stage','.comparison-photo-panes','.comparison-answer-pair','prefers-reduced-motion','focus-visible'])assert.ok(css.includes(token),token);
 assert.ok(/grid-template-columns\s*:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(css),'equal-weight original/crop panes');
 assert.ok(/#0[123][0-9a-f]{4}/i.test(css),'deep forest stage, not another ivory card');
 assert.ok(/\[data-inspection-open=true\] \.comparison-answer-pair\{[^}]*position:sticky/.test(css),'both answers stay together while scrolling the expanded inspector');
 for(const file of ['../src/experiment-studio/TomatoChallenge.tsx','../src/claim-test/SavedTrialPage.tsx'])assert.ok(!/import\s+['"][^'"]+\.css/.test(readFileSync(new URL(file,import.meta.url),'utf8')),'CSS belongs in Main entry, not Node SSR components');
});
