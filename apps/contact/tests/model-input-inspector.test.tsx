import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import type {ExperimentResult} from '../src/experiment-studio/session';
import {ResultPresentationProvider} from '../src/result-effects/context';
import {ResultPresentationStore} from '../src/result-effects/presentation';
import {ClaimTurnStore} from '../src/claim-test/turn';

const source=JSON.parse(readFileSync(new URL('../../../outputs/experiment_studio/20261024/native-session.raw.json',import.meta.url),'utf8'));
const results:ExperimentResult[]=source.attempts.map((a:any)=>a.result);
async function module_(){assert.ok(existsSync(new URL('../src/claim-test/ModelInputInspector.tsx',import.meta.url)),'prominent model-input instrument is missing');return import('../src/claim-test/ModelInputInspector');}

test('complete pixel path joins only the same original, submitted input and selected capture',async()=>{
 const {ModelInputInspector}=await module_(),result=results.find(r=>r.region&&r.original.width===828)!;
 const originalContext={...result.original,image_url:'/api/tomato-review/historical/T013.jpg'};
 const snapshot=JSON.stringify(result);
 for(const viewIndex of [0,8,9]){
  const v=result.demo_result.views[viewIndex],offset=result.region!;
  const bounds=[v.bounds[0]+offset[0],v.bounds[1]+offset[1],v.bounds[2]+offset[0],v.bounds[3]+offset[1]];
  const markup=html(<ModelInputInspector result={result} viewIndex={viewIndex} originalContext={originalContext} onView={()=>{}}/>);
  assert.ok(markup.includes('data-pixel-path="complete"'),'complete three-image path missing');
  assert.ok(markup.includes('data-original-context="'+result.original.sha256+'"'));
  assert.ok(markup.includes('data-original-capture-bounds="'+bounds.join(',')+'"'));
  assert.ok(markup.includes('Original photograph'));assert.ok(markup.includes('Submitted input'));
  assert.equal((markup.match(/data-captured-view-id=/g)||[]).length,10);
 }
 assert.equal(JSON.stringify(result),snapshot);
});

test('mismatching original context never supplies a replacement photograph to the pixel path',async()=>{
 const {ModelInputInspector}=await module_(),result=results.find(r=>r.region)!;
 for(const patch of [{sha256:'0'.repeat(64)},{width:result.original.width+1},{image_url:'https://untrusted.example/replacement.jpg'}]){
  const originalContext={...result.original,image_url:'/api/tomato-review/historical/T013.jpg',...patch};
  const markup=html(<ModelInputInspector result={result} viewIndex={8} originalContext={originalContext} onView={()=>{}}/>);
  assert.ok(markup.includes('Original photograph unavailable for this exact request'),'mismatch must be explicit');
  assert.ok(!/data-original-context=|data-pixel-path="complete"|src="https:/.test(markup),'mismatching photo must not render');
 }
});

test('comparison inspection pins a compact answer rail to its actual main scroll owner',()=>{
 const css=readFileSync(new URL('../src/experiment-studio/comparison-stage.css',import.meta.url),'utf8');
 assert.ok(/\[data-inspection-open=true\] \.comparison-answer-pair\{[^}]*top:0[;}]/.test(css),'main already starts below navigation; do not apply a second header offset');
 assert.ok(css.includes('.comparison-answer-pair>section>small{display:none}'),'full request identities remain in source detail instead of covering the pixel path');
});

test('instrument shows ten exact input choices and source-bound geometry for every saved response',async()=>{
 const {ModelInputInspector}=await module_();
 for(const result of results)for(const viewIndex of [0,5,9]){
  const markup=html(<ModelInputInspector result={result} viewIndex={viewIndex} onView={()=>{}}/>),v=result.demo_result.views[viewIndex];
  assert.equal((markup.match(/data-captured-view-id=/g)||[]).length,10);
  assert.match(markup,new RegExp('data-selected-capture="'+viewIndex+'"'));
  assert.ok(markup.includes('data-highlight-bounds="'+v.bounds.join(',')+'"'));
  assert.ok(markup.includes('data:'+v.mime+';base64,'+v.data_base64));
  assert.match(markup,/Geometry, not attention/);assert.match(markup,/not individual-tile predictions/);
 }
});
test('three branch score rows use full zero-to-one scale and never change with tile selection',async()=>{
 const {ModelInputInspector}=await module_(),result=results.at(-2)!;
 const render=(i:number)=>html(<ModelInputInspector result={result} viewIndex={i} onView={()=>{}}/>);
 const vector=(s:string)=>[...s.matchAll(/data-branch-score="([^"]+)"/g)].map(m=>m[1]);
 assert.equal(vector(render(0)).length,9);assert.deepEqual(vector(render(0)),vector(render(9)));
 for(const row of [result.demo_result.branches.overview_probabilities!,result.demo_result.branches.detail_probabilities!,result.demo_result.prediction.probabilities])for(const p of row)assert.ok(vector(render(1)).includes(String(p)));
 assert.match(render(1),/0–100%/);assert.match(render(1),/½ overview \+ ½ detail/);
});
test('branch selection restores only for the exact retained response binding',async()=>{
 const {ModelInputInspector,inspectorBinding}=await module_(),store=new ResultPresentationStore(),a=results[0],b=results[1];
 store.selectReference(inspectorBinding(a),'detail');
 const render=(result:ExperimentResult)=>html(<ResultPresentationProvider store={store}><ModelInputInspector result={result} viewIndex={0} onView={()=>{}}/></ResultPresentationProvider>);
 assert.match(render(a),/data-focused-branch="detail"/);assert.match(render(b),/data-focused-branch="fusion"/);
 assert.notEqual(inspectorBinding(a),inspectorBinding({...a,input:{...a.input,sha256:'f'.repeat(64)}}));
});
test('invalid capture refuses, keyboard stepping is bounded and all geometry is returned-input-relative',async()=>{
 const {ModelInputInspector,captureStep,capturePosition}=await module_();
 assert.match(html(<ModelInputInspector result={results[0]} viewIndex={10} onView={()=>{}}/>),/exact capture is unavailable/);
 for(const i of [0,1,9])for(const key of ['ArrowRight','ArrowLeft','Home','End'])assert.ok(captureStep(i,key)>=0&&captureStep(i,key)<10);
 assert.equal(captureStep(9,'ArrowRight'),0);assert.equal(captureStep(0,'ArrowLeft'),9);
 assert.equal(captureStep(4,'Home'),0);assert.equal(captureStep(4,'End'),9);
 assert.deepEqual(capturePosition([65,55,195,165],260,220),{left:50,top:50});
});
test('instrument never creates inference and cancels visual-only motion on source/selection changes',async()=>{
 await module_();const code=readFileSync(new URL('../src/claim-test/ModelInputInspector.tsx',import.meta.url),'utf8');
 assert.doesNotMatch(code,/fetch\(|\/api\/|TomatoExperimentSession|\.run\(|setInterval|setTimeout/);
 const css=readFileSync(new URL('../src/claim-test/model-input-inspector.css',import.meta.url),'utf8');
 assert.match(css,/prefers-reduced-motion/);assert.match(css,/data-reduce-motion/);assert.doesNotMatch(css,/animation[^;]*infinite/);
});
test('capture transfer starts at the exact photographed rectangle, including responsive scale',async()=>{
 assert.ok(existsSync(new URL('../src/claim-test/input-inspector-motion.ts',import.meta.url)),'spatial input correspondence is missing');
 const {captureFlight}=await import('../src/claim-test/input-inspector-motion');
 const path=captureFlight([65,55,195,165],260,220,{left:20,top:100,width:520,height:440},{left:600,top:120,width:224,height:224});
 assert.deepEqual(path,{translateX:-450,translateY:90,scaleX:260/224,scaleY:220/224});
 assert.equal(captureFlight([0,0,260,220],260,220,{left:0,top:0,width:0,height:0},{left:1,top:1,width:10,height:10}),undefined);
});
test('geometry spotlight fills override the inherited unfilled ROI rectangle rule',async()=>{
 const {ModelInputInspector}=await module_(),markup=html(<ModelInputInspector result={results[0]} viewIndex={4} onView={()=>{}}/>);
 assert.ok(markup.includes('style="fill:white"'));assert.ok(markup.includes('style="fill:black"'));assert.ok(markup.includes('style="fill:#0c2725"'));
});
test('instrument controls have enough scoped specificity to retain their theme inside the saved page',()=>{
 const css=readFileSync(new URL('../src/claim-test/model-input-inspector.css',import.meta.url),'utf8');
 for(const selector of ['.mii-location','.mii-branch-selector button','.mii-contact-sheet button','.mii-footer button'])assert.ok(css.includes('.research-studio .model-input-instrument '+selector),'missing scoped rule '+selector);
});
test('prominent labels do not round nonzero scores to zero or subunit scores to certainty',async()=>{
 const {inspectorPercent}=await module_();
 assert.equal(inspectorPercent(.9999635219573975),'>99.99%');
 assert.equal(inspectorPercent(9.285903388445149e-7),'<0.01%');
 assert.equal(inspectorPercent(.5001260042190552),'50.01%');
 assert.equal(inspectorPercent(0),'0.00%');assert.equal(inspectorPercent(1),'100.00%');
 assert.equal(inspectorPercent(.9999635219573975,6),'99.996352%');
});
test('capture contact sheet has one roving Tab entry and geometry pins do not add duplicate Tab stops',async()=>{
 const {ModelInputInspector}=await module_();
 for(const selected of [0,7,9]){
  const markup=html(<ModelInputInspector result={results[0]} viewIndex={selected} onView={()=>{}}/>);
  const captures=[...markup.matchAll(/<button\b([^>]*data-captured-view-id=[^>]*)>/g)];assert.equal(captures.length,10);
  assert.equal(captures.filter(m=>/tabindex="0"/.test(m[1])).length,1);
  assert.ok(captures[selected][1].includes('tabindex="0"'));
  const pins=[...markup.matchAll(/<button\b([^>]*class="mii-location"[^>]*)>/g)];assert.equal(pins.length,9);
  for(const pin of pins)assert.match(pin[1],/tabindex="-1"/);
 }
});
test('rapid capture arrows derive from the focused capture, never an out-of-date selected prop',async()=>{
 const m=await module_(),select:number[]=[],focus:string[]=[];
 assert.equal(typeof (m as any).handleCaptureKey,'function');
 const event=(index:number,key:string)=>({key,preventDefault(){},currentTarget:{dataset:{viewIndex:String(index)},parentElement:{querySelector(selector:string){focus.push(selector);return {focus(){}};}}}});
 (m as any).handleCaptureKey(event(7,'ArrowRight'),(i:number)=>select.push(i));
 (m as any).handleCaptureKey(event(8,'ArrowRight'),(i:number)=>select.push(i));
 (m as any).handleCaptureKey(event(9,'ArrowRight'),(i:number)=>select.push(i));
 (m as any).handleCaptureKey(event(0,'End'),(i:number)=>select.push(i));
 assert.deepEqual(select,[8,9,0,9]);assert.deepEqual(focus,['[data-view-index="8"]','[data-view-index="9"]','[data-view-index="0"]','[data-view-index="9"]']);
 const count=select.length;(m as any).handleCaptureKey(event(9,'Tab'),()=>assert.fail('Tab must leave the composite'));assert.equal(select.length,count);
});
test('Explain leads with aggregate winners and keeps selected pixels separate from branch predictions',async()=>{
 const m=await module_(),result=results.find(r=>r.request_id==='f97ee48bd89d43b99207f4c224ce5fa8')!;
 assert.equal(typeof (m as any).savedBranchSummary,'function');
 const summary=(m as any).savedBranchSummary(result);
 assert.equal(summary.overview,'early_blight');assert.equal(summary.detail,'late_blight');assert.equal(summary.fusion,'late_blight');assert.equal(summary.disagrees,true);
 const markup=html(<m.ModelInputInspector result={result} viewIndex={5} onView={()=>{}}/>);
 assert.match(markup,/Nine inputs → one aggregate detail output/);assert.match(markup,/Selected pixels · no individual prediction/);
 assert.ok(markup.indexOf('data-aggregate-summary')<markup.indexOf('data-selected-pixels'));
 assert.doesNotMatch(markup,/data-score-connector="capture-to-branch"/);
});
test('retrying an unselected failed thumbnail is outside the roving capture group and changes no held choice',async()=>{
 const m=await module_();assert.equal(typeof (m as any).CaptureContactSheet,'function');
 const result=results[0],failed=result.demo_result.views[5],claims=new ClaimTurnStore(),presentation=new ResultPresentationStore(),turn=claims.select('E02','crop');
 claims.reveal(turn.id,'a'.repeat(64)+':'+'b'.repeat(32)+':'+'c'.repeat(32)+':'+'d'.repeat(64));
 presentation.selectReference(m.inspectorBinding(result),'overview');
 const before=claims.getSnapshot(),branch= presentation.getSnapshot();let selects=0,retries=0,retried='';
 const props={views:result.demo_result.views,viewIndex:0,failedIds:[failed.id],onSelect:(index:number)=>{selects++;claims.setView(turn.id,index);},onFail(){},onRetry:(id:string)=>{retries++;retried=id;}};
 const tree=(m as any).CaptureContactSheet(props),markup=html(tree);
 let depth=0,maxDepth=0;for(const tag of markup.matchAll(/<button\b[^>]*>|<\/button>/g)){depth+=tag[0].startsWith('</')?-1:1;maxDepth=Math.max(maxDepth,depth);}assert.equal(maxDepth,1);
 const children=React.Children.toArray(tree.props.children) as React.ReactElement<any>[],sheet=children.find(n=>n.props.className==='mii-contact-sheet')!,recovery=children.find(n=>n.props.className==='mii-thumbnail-recovery')!;
 assert.ok(sheet&&recovery);assert.equal((html(sheet).match(/tabindex="0"/g)||[]).length,1);assert.doesNotMatch(html(sheet),/data-retry-capture=/);
 const button=(React.Children.toArray(recovery.props.children) as React.ReactElement<any>[]).flatMap(n=>n?.type==='button'?[n]:[])[0];
 assert.equal(button.props['data-retry-capture'],failed.id);button.props.onClick({currentTarget:{ownerDocument:{activeElement:null}}});
 assert.equal(retries,1);assert.equal(retried,failed.id);assert.equal(selects,0);assert.equal(claims.getSnapshot(),before);assert.equal(presentation.getSnapshot(),branch);
 const after=html((m as any).CaptureContactSheet({...props,failedIds:[]}));
 assert.ok(after.includes('data:'+failed.mime+';base64,'+failed.data_base64));assert.doesNotMatch(after,/data-retry-capture=/);
 assert.equal((after.match(/tabindex="0"/g)||[]).length,1);
});
