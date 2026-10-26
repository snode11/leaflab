import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {readTomatoReviewFixture} from './python-fixture';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {TomatoOpening,PublicPhotoPage} from '../src/TomatoReview';
import {ClaimTurnStore} from '../src/claim-test/turn';
import type {SavedTomatoTrials} from '../src/claim-test/saved-trials';
import {ResultPresentationStore} from '../src/result-effects/presentation';
import {ResultPresentationProvider} from '../src/result-effects/context';

const root=fileURLToPath(new URL('../../../',import.meta.url));
const props=(query='case=E02&comparison=crop')=>({route:'/tomato/claim-test',query:new URLSearchParams(query),navigate(){},onReceipt(){}});
let reviewData:any;
function review(){return reviewData??=readTomatoReviewFixture(root);}
// Existing retained readbacks, read in memory only: no producer, image decode or fixture copy.
function saved():SavedTomatoTrials{
 const bytes=readFileSync(root+'outputs/experiment_studio/20261024/native-session.raw.json'),raw=JSON.parse(bytes.toString());
 const cases=['E01','E02'].map(id=>{
  const source=raw.sources.find((s:any)=>s.caseId===id),attempts=raw.attempts.filter((a:any)=>a.sourceKey===source.key).map((a:any)=>({command:a.command,kind:a.kind,region:a.region,...(a.baselineCommand?{baselineCommand:a.baselineCommand}:{}),role:a.kind==='baseline'?'original':a.region[0]===0&&a.region[1]===0?'identity-control':a.region[0]===0?'earlier-crop':'crop',result:a.result}));
  const baseline=attempts.find((a:any)=>a.role==='original');
  return {id,alias:source.alias,reference:source.reference,original:{sha256:source.sha256,width:source.width,height:source.height,image_url:'/api/tomato-review/historical/'+source.alias+'.jpg'},baselineCommand:baseline.command,defaultComparison:'crop',comparisons:attempts.filter((a:any)=>a.role!=='original').map((a:any)=>({id:a.role,command:a.command})),attempts};
 });
 return {schema:'leaflab_saved_tomato_trials_v1',status:'complete',origin:'saved',live_inference:false,projection:false,class_order:['early_blight','late_blight','leaf_mold'],source:{path:'outputs/experiment_studio/20261024/native-session.raw.json',bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')},cases} as SavedTomatoTrials;
}
async function page(){assert.ok(existsSync(new URL('../src/claim-test/SavedTrialPage.tsx',import.meta.url)),'Saved-only comparison page is missing');return import('../src/claim-test/SavedTrialPage');}
async function setup(query='case=E02&comparison=crop',reveal=true){
 const m=await page(),data=saved(),claims=new ClaimTurnStore(),p=props(query),s=m.resolveSavedTrial(data,p.query),turn=claims.select(s.case.id,s.comparison);
 if(reveal){claims.setExpectation(turn.id,'different');claims.reveal(turn.id,m.savedTrialSourceRef(data,s));}
 const render=()=>html(<m.SavedTrialView {...p} data={data} claims={claims} turn={claims.get(turn.id)!}/>);
 return {m,data,claims,p,s,turn,render};
}

test('F01 shows the historical E02 disagreement and both exposed choices, with saved test as primary',()=>{
 const markup=html(<TomatoOpening navigate={()=>{}} choose={()=>{}} retained={()=>{}} openingExample={false} data={review()}/>);
 assert.match(markup,/Two approaches\. One photograph/);
 for(const text of ['E01 / T007','E02 / T013','Inspect the difference','Whole-photo reference','different recorded input pipelines'])assert.ok(markup.includes(text),text);
 assert.match(markup,/data-saved-test-choice="E01"/);assert.match(markup,/data-saved-test-choice="E02"/);
 assert.doesNotMatch(markup,/Challenge the specialist →|Reveal reference →/);
});
test('F03 puts every outcome and reference tier/family in an always-visible ten-case wall',()=>{
 const data=review(),markup=html(<PublicPhotoPage {...props('case=eppo-3022')} data={data}/>),start=markup.indexOf('data-diagnostic-wall'),end=markup.indexOf('data-diagnostic-wall-end'),wall=markup.slice(start,end);
 assert.ok(start>=0&&end>start);assert.doesNotMatch(wall,/<details|carousel/);
 assert.equal((wall.match(/data-diagnostic-case=/g)||[]).length,10);
 assert.equal((wall.match(/data-outcome="disagreement"/g)||[]).length,5);
 assert.equal((wall.match(/data-outcome="agreement"/g)||[]).length,5);
 for(const c of data.public_diagnostic.cases){assert.ok(wall.includes(c.id));assert.ok(wall.includes(c.group_id));assert.ok(wall.includes(c.reference_tier==='expert_publisher'?'Expert publisher':'Community publisher'));}
 assert.match(markup,/0 \/ 2/);assert.match(markup,/1 \/ 1/);assert.match(markup,/4 \/ 7/);assert.match(markup,/7 families/);
});
test('saved selection joins exactly the known case/comparison/command; never falls back',async()=>{
 const m=await page(),data=saved();
 assert.equal(data.cases.flatMap(c=>c.attempts).length,6);
 for(const c of data.cases)for(const comparison of c.comparisons){const s=m.resolveSavedTrial(data,new URLSearchParams({case:c.id,comparison:comparison.id}));assert.equal(s.selected.command,comparison.command);assert.equal(s.baseline.command,c.baselineCommand);assert.equal(s.selected.baselineCommand,s.baseline.command);}
 for(const query of ['case=other','case=E01&comparison=identity-control','case=E02&comparison=missing'])assert.throws(()=>m.resolveSavedTrial(data,new URLSearchParams(query)));
});
test('unrevealed saved turn offers all expectations and legitimate skip, but no response/capture leak',async()=>{
 const f=await setup(undefined,false),markup=f.render();
 for(const text of ['Same label','Different label','Not sure','Skip expectation','Reveal saved response'])assert.ok(markup.includes(text),text);
 assert.doesNotMatch(markup,/data-saved-score=|data-captured-view-id=|Answer changed; correction not established/);
 assert.match(markup,/geometry, not lesion/);assert.equal(f.claims.get(f.turn.id)!.revealed,false);
});
test('source action has an inline target before reveal without leaking retained results',async()=>{
 const f=await setup(undefined,false),markup=f.render();
 assert.match(markup,/id="saved-trial-source"/);assert.ok(markup.includes(f.data.source.sha256));
 assert.doesNotMatch(markup,/data-saved-score=|data-captured-view-id=|50\.012600%/);
});
test('the actual strict saved reader admits the in-memory source wrapper used by the view',async()=>{
 const {validateSavedTomatoTrials}=await import('../src/claim-test/saved-trials'),data=await validateSavedTomatoTrials(saved());
 assert.equal(data.cases.length,2);assert.equal(data.cases.flatMap(c=>c.attempts).length,6);
});
test('saved reveal commits three exact full-scale rows and honest E02 verdict immediately',async()=>{
 const f=await setup(),markup=f.render();
 assert.match(markup,/Decision changed\./);assert.match(markup,/A changed decision is not a demonstrated correction/);
 assert.match(markup,/Whole-photo reference: <strong>Leaf mold/);assert.match(markup,/not independently established/);
 assert.equal((markup.match(/data-saved-score=/g)||[]).length,3);assert.equal((markup.match(/data-fixed-endpoint=/g)||[]).length,6);
 for(const text of ['Saved original','Early blight','Late blight','Leaf mold','0%','100%','0.03355 pp','49.979052%','50.012600%'])assert.ok(markup.includes(text),text);
 assert.doesNotMatch(markup,/Fresh original|Run selected|Recover|<animate|count-up/);
 assert.match(markup,/All six saved responses/);for(const a of f.data.cases.flatMap(c=>c.attempts))assert.ok(markup.includes(a.command));
});
test('near-tie inset names its true zoom and never replaces the common full-scale comparison',async()=>{
 const f=await setup(),markup=f.render();
 assert.match(markup,/explicit 49\.90–50\.10% zoom/);assert.match(markup,/data-saved-near-tie/);
 assert.ok(markup.indexOf('data-saved-score=')<markup.indexOf('data-saved-near-tie'));
 assert.match(markup,/0\.03355 pp/);assert.match(markup,/full 0–100%/);
});
test('explicit unknown or mismatched held turn never displays another turn response',async()=>{
 const f=await setup(),p={...f.p,query:new URLSearchParams('case=E02&comparison=crop&turn=ct-unknown')};
 const markup=html(<f.m.SavedTrialView {...p} data={f.data} claims={f.claims} turn={f.claims.get(f.turn.id)!}/>);
 assert.match(markup,/exact saved comparison is unavailable/i);assert.doesNotMatch(markup,/data-saved-score=|data-captured-view-id=/);
});
test('E01 uses its genuine recorded crop and all ten exact captures rather than a placeholder',async()=>{
 const f=await setup('case=E01&comparison=crop'),markup=f.render(),selected=f.s.selected.result;
 assert.match(markup,/Scores changed; same decision|Same decision and scores/);assert.match(markup,/Neither response matches the whole-photo reference/);assert.match(markup,/Whole-photo reference: <strong>Late blight/);
 const explain=await setup('case=E01&comparison=crop&panel=explain');
 assert.match(markup,/86, 72, 488, 409/);assert.equal((explain.render().match(/data-captured-view-id=/g)||[]).length,10);
 for(const v of selected.demo_result.views)assert.ok(explain.render().includes(v.id));
 assert.ok(markup.includes('data:'+selected.input.mime+';base64,'+selected.input.data_base64));
 assert.match(markup,/data-saved-input="680cf3dc565c4e819902272b49f8e8d5"/);
});
test('full-frame control and earlier crop remain distinct comparisons without corrective claims',async()=>{
 const f=await setup('case=E02&comparison=identity-control'),markup=f.render();
 assert.match(markup,/Same decision and scores/);assert.match(markup,/RGB capture hashes and outputs match/);assert.match(markup,/encoded input files differ/);
 assert.match(markup,/0, 0, 828, 500/);assert.match(markup,/Earlier crop/);assert.match(markup,/Full-frame control/);
 const earlier=await setup('case=E02&comparison=earlier-crop');assert.match(earlier.render(),/0, 120, 520, 480/);
});
test('turn/source mismatch refuses rather than borrowing a response, and revised expectation stays labelled',async()=>{
 const f=await setup(),before=JSON.stringify(f.data);f.claims.setExpectation(f.turn.id,'same');assert.match(f.render(),/Revised after reveal/);
 const bad={...f.claims.get(f.turn.id)!,sourceRef:'f'.repeat(64)+':'+f.s.baseline.command};
 const markup=html(<f.m.SavedTrialView {...f.p} data={f.data} claims={f.claims} turn={bad}/>);
 assert.match(markup,/saved source does not match/i);assert.doesNotMatch(markup,/data-saved-score=|data-captured-view-id=/);assert.equal(JSON.stringify(f.data),before);
});
test('all ten view choices restore on the same turn and display exact offset bounds without mutation',async()=>{
 const f=await setup('case=E02&comparison=crop&panel=explain'),before=JSON.stringify(f.data);f.claims.setView(f.turn.id,9);const markup=f.render();
 assert.match(markup,/data-capture-original-bounds="310,290,440,400"/);assert.match(markup,/data-selected-capture="9"/);
 assert.equal(f.claims.select('E02','crop').viewIndex,9);assert.equal(JSON.stringify(f.data),before);
});
test('saved path has no native producer/readiness and leaves loading source explicit',async()=>{
 const m=await page(),claims=new ClaimTurnStore(),markup=html(<m.SavedTrialPage {...props()} claims={claims}/>);
 assert.match(markup,/Reading saved trial evidence/);assert.doesNotMatch(markup,/data-saved-score=|Run selected|Recover/);
 const code=readFileSync(new URL('../src/claim-test/SavedTrialPage.tsx',import.meta.url),'utf8');
 assert.doesNotMatch(code,/TomatoExperimentSession|createExperimentApi|admitExperiment|\/api\/demo|\.run\(|\.recover\(|setTimeout|requestAnimationFrame/);
 assert.match(code,/loadSavedTomatoTrials/);assert.match(code,/new AbortController/);assert.match(code,/depth:true/);
});
test('saved layouts retain real narrow-screen labels, complete wall/list and reduced-motion final state',()=>{
 const css=readFileSync(new URL('../src/claim-test/saved-trial.css',import.meta.url),'utf8'),wall=readFileSync(new URL('../src/tomato-review.css',import.meta.url),'utf8');
 assert.match(css,/@media\(max-width:760px\)/);assert.match(css,/@media\(max-width:390px\)/);
 assert.match(css,/\.saved-score-row>div\{[^}]*font-size:14px/);assert.match(css,/prefers-reduced-motion:reduce/);
 assert.doesNotMatch(css,/animation-delay|overflow-x:hidden|position:fixed/);
 assert.match(wall,/\.claim-diagnostic-wall \.review-photo-strip\{[^}]*grid-template-columns:minmax\(0,1fr\)/);
});

const attr=(attributes:string,name:string)=>attributes.match(new RegExp('(?:^|\\s)'+name+'="([^"]*)"'))?.[1];
function rulerPixel(attributes:string,coordinate:number,width:number,height:number){
 const [, ,viewWidth,viewHeight]=attr(attributes,'viewBox')!.split(' ').map(Number);
 if(attr(attributes,'preserveAspectRatio')==='none')return coordinate*width/viewWidth;
 const scale=Math.min(width/viewWidth,height/viewHeight);
 return (width-viewWidth*scale)/2+coordinate*scale; // SVG's default xMidYMid meet.
}
test('one shared full-score SVG and optional zoom keep image ROI planes in their own mapping',async()=>{
 const markup=(await setup()).render(),explain=(await setup('case=E02&comparison=crop&panel=explain')).render();
 const full=[...markup.matchAll(/<svg\b([^>]*aria-label="Three class rows on the unchanged zero to one hundred percent scale"[^>]*)>/g)];
 const zoom=[...markup.matchAll(/class="saved-tie-row"[\s\S]*?<svg\b([^>]*)>/g)];
 assert.equal(full.length,1);assert.equal(zoom.length,2);
 assert.equal(attr(full[0][1],'viewBox'),'0 0 520 224','all rows, ticks and endpoints share one affine ruler');
 for(const row of zoom)assert.equal(attr(row[1],'preserveAspectRatio'),'none','the optional legacy zoom keeps its explicit 400-unit ruler');
 for(const plane of ['saved-original-plane','saved-returned-plane']){
  const attributes=(plane==='saved-returned-plane'?explain:markup).match(new RegExp('class="'+plane+'"[\\s\\S]*?<svg\\b([^>]*)>'))![1];
  assert.notEqual(attr(attributes,'preserveAspectRatio'),'none','photo ROI aspect ratio must stay unchanged');
 }
});
test('full SVG ticks share endpoint coordinates and near-tie HTML ticks keep their declared zoom ruler',async()=>{
 const markup=(await setup()).render(),axes=[...markup.matchAll(/<div class="saved-score-axis"[^>]*>([\s\S]*?)<\/div>/g)];
 assert.equal(axes.length,1);
 const full=markup.match(/<svg\b[^>]*aria-label="Three class rows on the unchanged zero to one hundred percent scale"[^>]*>([\s\S]*?)<\/svg>/)![1];
 const ticks=[...full.matchAll(/<text x="([\d.]+)" y="214" text-anchor="middle">([^<]+)<\/text>/g)];
 assert.deepEqual(ticks.map(m=>({x:Number(m[1]),label:m[2]})),[0,25,50,75,100].map(p=>({x:160+300*p/100,label:p+'%'})));
 const readTicks=(axis:string)=>[...axis.matchAll(/<span[^>]*style="left:([\d.]+)%"[^>]*>([^<]*)<\/span>/g)].map(m=>({left:Number(m[1]),label:m[2]}));
 assert.deepEqual(readTicks(axes[0][1]),[{left:3,label:'49.90%'},{left:50,label:'50.00%'},{left:97,label:'50.10%'}]);
 const css=readFileSync(new URL('../src/claim-test/saved-trial.css',import.meta.url),'utf8');
 const axis=css.match(/(?:^|\n)\.saved-score-axis\{([^}]*)\}/)![1],tick=css.match(/(?:^|\n)\.saved-score-axis>span\{([^}]*)\}/)![1];
 assert.match(axis,/position:relative/);assert.doesNotMatch(axis,/display:flex|margin:[^;]*%/);
 assert.match(tick,/position:absolute/);assert.match(tick,/transform:translateX\(-50%\)/);
});
test('affine ruler mapping aligns grids and both endpoint centres at wide, short and narrow widths',async()=>{
 const f=await setup(),markup=f.render(),full=markup.match(/<svg\b([^>]*aria-label="Three class rows on the unchanged zero to one hundred percent scale"[^>]*)>([\s\S]*?)<\/svg>/)!;
 const rows=[...full[2].matchAll(/<g\b[^>]*data-saved-score="[^"]+"[^>]*>([\s\S]*?)<\/g>/g)];
 assert.equal(rows.length,3);
 const zoom=[...markup.matchAll(/class="saved-tie-row"[\s\S]*?<svg\b([^>]*)>([\s\S]*?)<\/svg>/g)];
 for(const width of [646,548,354,284,258])for(const height of [28,24]){
  rows.forEach((row,i)=>{
   const grid=[...full[2].matchAll(/<line\b([^>]*)class="experiment-score-grid"/g)].map(m=>Number(attr(m[1],'x1')));
   assert.equal(grid.length,5);
   const scale=Math.min(width/520,height/224),pixel=(p:number)=>(width-520*scale)/2+(160+300*p)*scale;
   for(const [n,p] of [0,.25,.5,.75,1].entries())assert.ok(Math.abs(rulerPixel(full[1],grid[n],width,height)-pixel(p))<1e-9,'grid/tick centre at '+width+'px');
   const circle=row[1].match(/<circle\b([^>]*)>/)![1],diamond=row[1].match(/<path\b[^>]*transform="translate\(([\d.]+) [\d.]+\)"[^>]*data-fixed-endpoint="selected-region"/)!;
   const coordinates=[Number(attr(circle,'cx')),Number(diamond[1])];
   const probabilities=[f.s.baseline.result.demo_result.prediction.probabilities[i],f.s.selected.result.demo_result.prediction.probabilities[i]];
   probabilities.forEach((p,n)=>assert.ok(Math.abs(rulerPixel(full[1],coordinates[n],width,height)-pixel(p))<1e-9,'endpoint centre at '+width+'px'));
  });
  zoom.forEach((row,i)=>{
   const circle=row[2].match(/<circle\b([^>]*)>/)![1],p=f.s.selected.result.demo_result.prediction.probabilities[[1,0][i]],normalised=(p*100-49.9)/(50.1-49.9);
   assert.ok(Math.abs(rulerPixel(row[1],Number(attr(circle,'cx')),width,height)-width*(12+376*normalised)/400)<1e-9,'zoom endpoint at '+width+'px');
   for(const fraction of [0,.5,1])assert.ok(Math.abs(rulerPixel(row[1],12+376*fraction,width,height)-width*(12+376*fraction)/400)<1e-9,'zoom low/mid/high centre at '+width+'px');
  });
 }
});

test('crop instrument links exact before/after scores with per-class changes and no hidden classes',async()=>{
 const f=await setup(),markup=f.render();
 assert.match(markup,/Instrument 01 \/ Crop comparison/);
 assert.equal((markup.match(/data-recorded-region=/g)||[]).length,3);
 for(const [index,label] of ['early_blight','late_blight','leaf_mold'].entries()){
  const delta=(f.s.selected.result.demo_result.prediction.probabilities[index]-f.s.baseline.result.demo_result.prediction.probabilities[index])*100;
  assert.ok(markup.includes('data-score-change="'+label+'"'));
  assert.ok(markup.includes((delta>0?'+':'')+delta.toFixed(2)+' pp'));
 }
 assert.match(markup,/Score change, not accuracy improvement/);
});
test('input inspector is prominent outside provenance and stays bound to exact baseline or selected reference',async()=>{
 const f=await setup('case=E02&comparison=crop&panel=explain'),store=new ResultPresentationStore(),binding='saved-trial:'+f.turn.id+':'+f.m.savedTrialSourceRef(f.data,f.s);
 const render=()=>html(<ResultPresentationProvider store={store}><f.m.SavedTrialView {...f.p} data={f.data} claims={f.claims} turn={f.claims.get(f.turn.id)!}/></ResultPresentationProvider>);
 const selected=render(),at=selected.indexOf('data-input-instrument="'+f.s.selected.command+'"'),provenance=selected.indexOf('id="saved-trial-source"');
 assert.ok(at>=0&&at<provenance,'inspector must be visible before the provenance disclosure');
 assert.equal((selected.match(/data-captured-view-id=/g)||[]).length,10);
 store.selectReference(binding,f.s.baseline.command);f.claims.setView(f.turn.id,9);
 const baseline=render();assert.ok(baseline.includes('data-input-instrument="'+f.s.baseline.command+'"'));
 assert.match(baseline,/data-selected-capture="9"/);
 store.selectReference(binding,f.s.selected.command);
 assert.ok(render().includes('data-input-instrument="'+f.s.selected.command+'"'));
 const source=readFileSync(new URL('../src/claim-test/SavedTrialPage.tsx',import.meta.url),'utf8');
 assert.match(source,/import \{ModelInputInspector[^}]*\} from '\.\/ModelInputInspector'/);
 assert.doesNotMatch(source,/function SavedCaptures/);
});
test('saved admission prepares direct reveal, while predict=1 awaits voluntary participation',async()=>{
 const m=await page(),data=saved(),claims=new ClaimTurnStore();
 assert.equal(typeof (m as any).prepareSavedTrialTurn,'function');
 const direct=(m as any).prepareSavedTrialTurn(data,claims,new URLSearchParams('case=E01&panel=compare'));
 assert.equal(direct.revealed,true);assert.equal(direct.participation,'not-requested');assert.equal(direct.expectation,undefined);
 const optional=(m as any).prepareSavedTrialTurn(data,claims,new URLSearchParams('case=E02&predict=1'));
 assert.equal(optional.revealed,false);assert.equal(optional.participation,'awaiting');
 assert.throws(()=>(m as any).prepareSavedTrialTurn(data,claims,new URLSearchParams('case=E02&turn='+direct.id)));
});
test('opening E01 and predict-first preference are read from the existing presentation owner',()=>{
 const store=new ResultPresentationStore();store.selectReference('tomato-opening:case','E01');store.selectReference('tomato-opening:predict','predict');
 const markup=html(<ResultPresentationProvider store={store}><TomatoOpening navigate={()=>{}} choose={()=>{}} retained={()=>{}} openingExample={false} data={review()}/></ResultPresentationProvider>);
 assert.match(markup,/<input[^>]*checked=""[^>]*value="E01"|<input[^>]*value="E01"[^>]*checked=""/);
 assert.match(markup,/Compare saved views/);assert.match(markup,/Predict before the crop reveal/);assert.match(markup,/Saved comparison/);assert.match(markup,/data-comparison-case="E01"/);
});
test('Compare and Explain present different evidence panels without changing the held selection',async()=>{
 const f=await setup(),store=new ResultPresentationStore();
 const render=(panel:string)=>html(<ResultPresentationProvider store={store}><f.m.SavedTrialView {...f.p} query={new URLSearchParams('case=E02&comparison=crop&panel='+panel)} data={f.data} claims={f.claims} turn={f.claims.get(f.turn.id)!}/></ResultPresentationProvider>);
 const before=JSON.stringify(f.claims.getSnapshot()),compare=render('compare'),explain=render('explain');
 assert.match(compare,/data-saved-panel="compare"/);assert.match(compare,/data-saved-input=/);assert.equal((compare.match(/data-saved-score=/g)||[]).length,3);
 assert.match(compare,/Decision changed\./);assert.match(compare,/A changed decision is not a demonstrated correction/);assert.match(compare,/0\.03355 pp/);
 assert.doesNotMatch(compare,/data-captured-view-id=|Your expectation/);
 assert.match(explain,/data-saved-panel="explain"/);assert.match(explain,/Follow the evidence\./);
 assert.doesNotMatch(explain,/Why did the two branches disagree|native trial baseline/);
 assert.match(explain,/Same frozen specialist · same inference recipe/);
 assert.equal((explain.match(/data-saved-score=/g)||[]).length,3,'inspection retains the same aggregate comparison');
 assert.match(explain,/data-operand="original"/);assert.match(explain,/data-operand="crop"/);
 assert.equal((explain.match(/data-captured-view-id=/g)||[]).length,10);assert.equal((explain.match(/data-branch-score=/g)||[]).length,9);
 assert.equal(JSON.stringify(f.claims.getSnapshot()),before);
});
test('public direct entry names its fallback and saved depth entry promises only the exact caller',()=>{
 const data=review(),caller='/tomato/claim-test?case=E01&comparison=crop&turn=ct-3&panel=explain';
 const direct=html(<PublicPhotoPage {...props('case=eppo-3022')} data={data}/>);
 assert.match(direct,/Open E02 saved crop/);assert.doesNotMatch(direct,/Return to saved trial|Return to this saved trial/);
 const held=html(<PublicPhotoPage {...props('case=eppo-3022')} depthReturnPath={caller} data={data}/>);
 assert.match(held,/Return to this saved trial/);
});
test('comparison-first opening keeps its named operands and scientific limits visible before inspection',()=>{
 const markup=html(<TomatoOpening navigate={()=>{}} choose={()=>{}} retained={()=>{}} openingExample={false} data={review()}/>);
 const action=markup.match(/<div class="mc-actions">([\s\S]*?)<\/div>/)?.[1];
 assert.ok(action,'the comparison has one primary Inspect action');
 assert.match(action,/Inspect the difference/);assert.match(action,/Try a crop/);
 const visible=markup.slice(0,markup.indexOf('<details'));
 for(const text of ['Saved comparison','Compact','Qwen A43','Uncalibrated Compact score','Whole-photo reference','different recorded input pipelines','separate baselines','not an independent field test'])assert.ok(visible.includes(text),text);
 assert.match(visible,/data-saved-test-choice="E01"/);assert.match(visible,/data-saved-test-choice="E02"/);
});
test('comparison rules adapt large operands without hiding essential qualifiers or motion preferences',()=>{
 const opening=readFileSync(new URL('../src/comparison/compare.css',import.meta.url),'utf8'),saved=readFileSync(new URL('../src/claim-test/saved-trial.css',import.meta.url),'utf8');
 assert.match(opening,/\.mc-stage\{[^}]*grid-template-columns/);
 assert.match(opening,/@media\(max-width:760px\)/);
 assert.match(opening,/@media\(prefers-reduced-motion:reduce\)/);
 const short=opening.slice(opening.indexOf('@media(max-width:760px)'));
 const comparison=saved.slice(saved.indexOf('/* Short desktop evidence:'));
 assert.match(comparison,/\.saved-score-row\{display:grid/);
 assert.match(comparison,/\.saved-score-row>svg\{grid-column:1\/-1/);
 assert.match(comparison,/\.saved-result-qualification\{display:grid/);
 assert.doesNotMatch(short,/(?:^|[;{])(?:overflow:hidden|height:[0-9]+px)/);
 for(const css of [short,comparison])assert.doesNotMatch(css,/\.(?:experiment-reference|review-opening-limit|saved-result-qualification|saved-trial-consequence|saved-trial-scope)[^{]*\{[^}]*display:none/);
});
