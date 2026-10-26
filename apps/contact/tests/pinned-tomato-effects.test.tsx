import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import * as page from '../src/experiment-studio/TomatoChallenge';
import {TomatoComparisonJudgments,TomatoOpening} from '../src/TomatoReview';
import {ResultPresentationStore} from '../src/result-effects/presentation';
import {ResultPresentationProvider} from '../src/result-effects/context';
import {MOTION_MS} from '../src/result-effects/motion';
import type {ExperimentResult,ExperimentSource,TomatoExperimentSession} from '../src/experiment-studio/session';
import type {TomatoReviewData,HistoricalPhoto} from '../src/tomato-review';

// Generated presentation fixtures only. Not native evidence or an admission test.
function fixture(probabilities=[.49979052,.500126,.00008348]){
 const source:ExperimentSource={alias:'T013',caseId:'E02',imageId:'generated-pinned-original',reference:'leaf_mold',sha256:'a'.repeat(64),bytes:5,dataBase64:'/9gB/9k=',mime:'image/jpeg',width:828,height:500,preview:'data:image/jpeg;base64,/9gB/9k='};
 const make=(command:string,region:[number,number,number,number]|null,probabilities:number[])=>{
  const width=region?region[2]-region[0]:828,height=region?region[3]-region[1]:500;
  const views=Array.from({length:10},(_,index)=>{const row=Math.floor((index-1)/3),col=(index-1)%3;return {id:command+':'+index,index,kind:index===0?'overview':'detail',bounds:index===0?[0,0,width,height]:[Math.floor(col*width/4),Math.floor(row*height/4),Math.ceil((col+2)*width/4),Math.ceil((row+2)*height/4)],width:224,height:224,mime:'image/png',data_base64:'Z2VuZXJhdGVk',origin:'live_preprocessing',rgb_sha256:'d'.repeat(64)};});
  return {schema:'leaflab_tomato_experiment_v1',origin:'live_inference',request_id:command,original:{sha256:source.sha256,width:828,height:500},region,input:{sha256:'b'.repeat(64),width,height,mime:'image/png',data_base64:'Z2VuZXJhdGVk'},demo_result:{schema:'leaflab_demo_prediction_v1',origin:'live_inference',request_id:command,task_id:'tomato',input:{sha256:'b'.repeat(64),width,height},prediction:{class_id:probabilities.indexOf(Math.max(...probabilities)),label:['early_blight','late_blight','leaf_mold'][probabilities.indexOf(Math.max(...probabilities))],display_name:null,probabilities},views,branches:{overview_probabilities:[.99954551,.00028849,.000166],detail_probabilities:[.00003553,.99996351,.00000096],overview_logits:[1,2,3],detail_logits:[3,2,1],unavailable_reason:null},model:{id:'generated-model',checkpoint_sha256:'c'.repeat(64),recipe:'generated'},runtime:{device:'cpu',dtype:'float32',threads:2,python:'generated',torch:'generated'},execution:{student_forward_calls:1,teacher_forward_calls:0,controller_calls:0},timing:{total_seconds:1,scope:'generated'},uncertainty:{status:'not_calibrated',score_semantics:'uncalibrated_closed_set'},limitations:['Generated UI fixture; not a real model result.']}} as unknown as ExperimentResult;
 };
 const before=make('1'.repeat(32),null,[.48058733,.06907179,.45034088]),after=make('2'.repeat(32),[180,180,440,400],probabilities);
 const attempts=[{command:before.request_id,kind:'baseline',source,region:null,modelId:'generated-model',phase:'completed',submitted:0,sent:true,result:before,compatible:true},{command:after.request_id,kind:'region',source,region:after.region,modelId:'generated-model',phase:'completed',submitted:0,sent:true,result:after,compatible:true,baselineCommand:before.request_id}];
 const snapshot={source,region:after.region,attempts,viewedCommand:after.request_id,checking:false,readiness:{ready:true,model_id:'generated-model'}};
 let forbidden=0;const session={getSnapshot:()=>snapshot,subscribe:()=>()=>{},busy:()=>false,check:async()=>{},run:()=>{forbidden++;throw Error('Display must not run');},recover:()=>{forbidden++;throw Error('Display must not recover');},exportSession:()=>({schema:'generated-ui-export',attempts})} as unknown as TomatoExperimentSession;
 const photo={alias:source.alias,image_id:source.imageId,case_id:source.caseId,image_url:'/api/tomato-review/historical/T013.jpg',sha256:source.sha256,bytes:source.bytes,reference:source.reference,compact:'early_blight',qwen43:'leaf_mold',probabilities:before.demo_result.prediction.probabilities,source:'Generated fixture'} as HistoricalPhoto;
 const data={historical:{population:138,photos:[photo]},public_diagnostic:{}} as unknown as TomatoReviewData;
 const render=(store?:ResultPresentationStore)=>{const element=<page.TomatoChallengePage route="/tomato/challenge" query={new URLSearchParams('case=T013')} navigate={()=>{}} onReceipt={()=>{}} session={session} data={data}/>;return html(store?<ResultPresentationProvider store={store}>{element}</ResultPresentationProvider>:element);};
 return {source,before,after,photo,data,session,attempts,snapshot,render,forbidden:()=>forbidden};
}

test('pinned returned composition leads with the qualified verdict, then all exact scores and the full plot',()=>{
 const f=fixture(),before=JSON.stringify(f.session.exportSession()),markup=f.render();
 const verdict=markup.indexOf('Decision changed.'),plot=markup.indexOf('data-pinned-score-comparison');
 assert.ok(verdict>=0&&plot>verdict,'meaning must precede the fixed score comparison');
 assert.ok(markup.indexOf('Region reference not independently established.')<plot);
 for(const value of ['48.058733%','6.907179%','45.034088%','49.979052%','50.012600%','0.008348%'])assert.ok(markup.includes(value),value);
 for(const label of ['Early blight','Late blight','Leaf mold','0%','100%','Fresh original','Selected region'])assert.ok(markup.includes(label),label);
 assert.match(markup,/data-pinned-original="generated-pinned-original/);assert.match(markup,/data-pinned-returned-input=/);assert.match(markup,/Draft bounds|Not run|Captured region/);
 assert.equal(f.forbidden(),0);assert.equal(JSON.stringify(f.session.exportSession()),before);
});
test('score endpoints commit immediately and only connector paths are eligible for the reveal',()=>{
 const f=fixture(),markup=html(<page.ExperimentScorePlot baseline={f.before} selected={f.after}/>);
 assert.equal((markup.match(/data-fixed-endpoint=/g)||[]).length,6);assert.equal((markup.match(/data-score-connector=/g)||[]).length,3);assert.match(markup,/cx="304\.176199/);
 assert.doesNotMatch(markup,/<animate|animateMotion|count-up/);assert.match(markup,/Full 0–100% scale/);
});
test('near-tie detail derives its leaders, gap and labelled domain from this result, never a fixed E02 inset',()=>{
 const derive=(page as any).nearTieDetail;assert.equal(typeof derive,'function');
 const info=derive(fixture().after);assert.deepEqual(info.indices,[1,0]);assert.ok(Math.abs(info.gapPp-.033548)<1e-8);assert.deepEqual(info.domain,[49.9,50.1]);
 const other=derive(fixture([.0001,.5001,.4998]).after);assert.deepEqual(other.indices,[1,2]);assert.deepEqual(other.domain,[49.9,50.1]);
 assert.equal(derive(fixture([.8,.1,.1]).after),undefined);const edge=derive(fixture([.5,.5,0]).after);assert.equal(edge.gapPp,0);
 const shifted=derive(fixture([.3333,.3334,.3333]).after);assert.ok(shifted.domain[0]>33&&shifted.domain[1]<34);
});
test('capture bounds project by the captured region offset, not thumbnail size or the current draft',()=>{
 const project=(page as any).captureOriginalBounds;assert.equal(typeof project,'function');const f=fixture();
 assert.deepEqual(project(f.after,0),[180,180,440,400]);assert.deepEqual(project(f.after,9),[310,290,440,400]);assert.deepEqual(project(f.before,0),[0,0,828,500]);assert.equal(project(f.after,10),undefined);
 const markup=html(<page.SelectedInputGeometry result={f.after} viewIndex={9}/>);assert.match(markup,/data-capture-original-bounds="310,290,440,400"/);assert.match(markup,/relative to the selected input/);assert.match(markup,/full original/);assert.match(markup,/geometry, not attention/);
});
test('the evidence trail retains ten true capture IDs and aggregate branch meanings',()=>{
 const f=fixture(),markup=f.render();assert.equal((markup.match(/data-captured-view-id=/g)||[]).length,10);for(let i=0;i<10;i++)assert.ok(markup.includes(f.after.request_id+':'+i));
 for(const text of ['See actual inputs','Overview branch','Nine-tile detail','Equal fusion','not per-tile','single student forward'])assert.ok(markup.includes(text),text);
});
test('reference reveal labels each recorded judgment without giving Qwen a confidence score',()=>{
 const f=fixture(),markup=html(<TomatoComparisonJudgments photo={f.photo} revealed onReveal={()=>{}} onChallenge={()=>{}}/>);
 assert.match(markup,/Matches whole-photo reference/);assert.match(markup,/Different from whole-photo reference/);assert.match(markup,/No Qwen confidence supplied/);assert.doesNotMatch(markup,/Qwen[^<]*\d+(?:\.\d+)?%/);
});
test('pinned styles preserve a still coordinate plane and meaning-before-plot order',()=>{
 const css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8');
 assert.match(css,/\.experiment-original\{[^}]*position:sticky/);assert.match(css,/\.pinned-input-dock/);assert.match(css,/\.pinned-score-table/);assert.doesNotMatch(css,/\.experiment-result>\.experiment-response\{[^}]*order:-1/);
 assert.doesNotMatch(css,/\.experiment-original-viewport[^}]*\{[^}]*transform:/);assert.match(css,/@media\(max-width:1000px\)[\s\S]*?position:static/);
});
test('Claim Test opening shows its scoped historical reference without consuming a live reveal state',()=>{
 const f=fixture(),store=new ResultPresentationStore(),key=f.source.imageId+':'+f.source.sha256;
 const render=(data=f.data)=>html(<ResultPresentationProvider store={store}><TomatoOpening data={data} navigate={()=>{}} choose={()=>{}} retained={()=>{}} openingExample={false}/></ResultPresentationProvider>);
 const before=JSON.stringify(store.getSnapshot());assert.match(render(),/Publisher reference: Leaf mold/);assert.match(render(),/Compare saved views/);assert.equal(JSON.stringify(store.getSnapshot()),before);
 store.setReveal(key,true);const changed=structuredClone(f.data);changed.historical.photos[0].case_id='unknown';assert.doesNotMatch(render(changed),/Publisher reference: Leaf mold/);
});
test('capture choice and evidence panel survive remount per command, with correct full-original correspondence',()=>{
 const f=fixture(),store=new ResultPresentationStore(),binding=['tomato-input',f.after.request_id,f.after.input.sha256,f.after.demo_result.model.checkpoint_sha256].join(':'),before=JSON.stringify(f.session.exportSession());
 store.selectInput(f.after.request_id,9);store.setPanel(binding,'inputs',true);store.selectInput('3'.repeat(32),4);
 for(let n=0;n<2;n++){const markup=f.render(store);assert.match(markup,new RegExp('data-selected-original-view="'+f.after.request_id+':9"'));assert.match(markup,/Capture 9 on full original: \[310, 290, 440, 400\]/);assert.match(markup,new RegExp('id="inputs-'+f.after.request_id+'" open=""'));assert.match(markup,/data-capture-original-bounds="310,290,440,400"/);}
 assert.equal(JSON.stringify(f.session.exportSession()),before);assert.equal(f.forbidden(),0);assert.equal(store.selectInput(f.after.request_id,10),false);
});
test('score motion/replay identity binds exact source, input, checkpoint and baseline without changing endpoints or export',()=>{
 const f=fixture(),binding=page.scoreBinding(f.before,f.after),store=new ResultPresentationStore(),before=JSON.stringify(f.session.exportSession());
 for(const field of ['request_id','original','input','demo_result']){const changed=structuredClone(f.after);if(field==='request_id')changed.request_id='3'.repeat(32);else if(field==='original')changed.original.sha256='e'.repeat(64);else if(field==='input')changed.input.sha256='e'.repeat(64);else changed.demo_result.model.checkpoint_sha256='e'.repeat(64);assert.notEqual(page.scoreBinding(f.before,changed),binding);}
 assert.notEqual(page.scoreBinding(undefined,f.after),binding);assert.equal(MOTION_MS.score,260);assert.equal(store.claimMotion('score:'+binding),true);assert.equal(store.claimMotion('score:'+binding),false);
 const markup=f.render(store);store.replay(binding);assert.equal(f.render(store),markup,'visual replay cannot interpolate/rewrite rendered facts');assert.equal(JSON.stringify(f.session.exportSession()),before);assert.equal(f.forbidden(),0);
});
test('incompatible and baseline-only results retain all three scores without manufactured paired connectors',()=>{
 const f=fixture();f.attempts[1].compatible=false;const markup=f.render();assert.match(markup,/Baseline comparison unavailable/);assert.equal((markup.match(/data-fixed-endpoint=/g)||[]).length,3);assert.doesNotMatch(markup,/data-score-connector=/);assert.match(markup,/50\.012600%/);assert.doesNotMatch(markup,/This baseline was run on the actual original|Fresh full-original baseline: <strong>/);assert.match(markup,/Disagrees with the full-photograph reference/);
 const single=html(<page.ExperimentScorePlot selected={f.before}/>);assert.equal((single.match(/data-experiment-score=/g)||[]).length,3);assert.doesNotMatch(single,/data-score-connector=/);assert.match(single,/Fresh original/);
});
test('the new inset and score plot remain legible in the narrower pinned card and completion is polite',()=>{
 const css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8'),narrow=css.slice(css.indexOf('@media(max-width:480px)'));
 assert.match(narrow,/\.experiment-response svg text\{font-size:26px\}/);assert.match(narrow,/\.experiment-response svg \.experiment-score-values\{font-size:26px\}/);assert.match(narrow,/\.pinned-near-tie svg text\{font-size:26px\}/);
 assert.ok(26*(258/520)>=12,'the 320px pinned card includes its own padding/border');assert.match(fixture().render(),/role="status" aria-live="polite"/);
});
test('the authentic returned thumbnail stays open while the detailed input plane belongs to the explicit evidence sheet',()=>{
 const markup=fixture().render(),dock=markup.indexOf('class="pinned-input-dock"'),sheet=markup.indexOf('class="experiment-input-inspector"'),plane=markup.indexOf('class="experiment-linked-input"');
 assert.ok(dock>=0&&dock<sheet);assert.ok(sheet<plane,'do not duplicate a large selected-input plane before the evidence action');
});
test('the primary full plot and exact table share a desktop row, with plot-first narrow flow and no lost scope',()=>{
 const css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8');
 assert.match(css,/\.experiment-result>\.experiment-response\{[^}]*grid-template-columns:minmax\(0,1\.45fr\) minmax\(260px,1fr\)/);
 assert.match(css,/\.experiment-result>\.experiment-response>svg\{[^}]*grid-column:1;grid-row:3/);
 assert.match(css,/\.experiment-result>\.experiment-response>\.pinned-score-table\{[^}]*grid-column:2;grid-row:3/);
 assert.match(css,/@media\(max-width:1279px\)[\s\S]*?\.experiment-result>\.experiment-response>\.pinned-score-table\{grid-column:1;grid-row:4\}/);
 const markup=fixture().render(),comparison=markup.indexOf('data-pinned-score-comparison');
 assert.ok(markup.indexOf('Region reference not independently established.')<comparison);assert.ok(markup.indexOf('A region is not a correction')>comparison,'scope stays open, after the immediate comparison');
});
test('the sticky original is bounded by its own grid row before the separate editable controls',()=>{
 const markup=fixture().render(),css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8');
 assert.match(markup,/<div class="pinned-original-boundary"><section class="experiment-original"/,'the sticky source cannot use the whole result/editor workspace as its containing block');
 assert.match(markup,/<\/section><\/div><section class="experiment-result"/,'the boundary ends around the authentic source only');
 assert.match(css,/\.pinned-original-boundary\{[^}]*grid-column:1;grid-row:1;[^}]*align-self:stretch;[^}]*display:flow-root/);
 assert.match(css,/@media\(max-width:1000px\)[\s\S]*?\.pinned-original-boundary\{grid-column:auto;grid-row:auto;position:static;display:block\}/);
 assert.doesNotMatch(css,/\.pinned-original-boundary\{[^}]*overflow\s*:\s*(?:hidden|clip|auto)/,'do not clip the editor or create a second scroll owner to hide overlap');
});
test('the wide exact-score table avoids wrapped class labels without shrinking values',()=>{
 const css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8');
 assert.match(css,/\.experiment-result \.pinned-score-table th\{font-family:'Instrument Sans',sans-serif;letter-spacing:normal;white-space:nowrap\}/);
 assert.match(css,/\.pinned-score-table :is\(th,td\)\{padding:5px 3px/);assert.match(css,/\.pinned-score-table\{[^}]*font-size:12px/);
 assert.match(css,/grid-template-columns:minmax\(0,1\.45fr\) minmax\(260px,1fr\)/,'reserve readable 6-decimal columns instead of reducing font size');
});
test('the sticky source boundary shares the entire inspector row and releases before the editor',()=>{
 const css=readFileSync(new URL('../src/experiment-studio/studio.css',import.meta.url),'utf8');
 assert.match(css,/\.experiment-workspace>\.experiment-result,\.experiment-workspace>\.experiment-response\{grid-column:2;grid-row:1\}/,'a two-row result span prematurely ends the source boundary during deep inspection');
 assert.match(css,/\.pinned-original-boundary\{grid-column:1;grid-row:1;[^}]*align-self:stretch/);
 assert.match(css,/\.pinned-input-controls\{grid-column:1;grid-row:2/,'editor starts only after the entire source/result row');
 assert.match(css,/@media\(max-width:1000px\)[\s\S]*?\.experiment-workspace>:is\(\.experiment-result,\.experiment-response,\.pinned-input-controls\)\{grid-column:auto;grid-row:auto\}/);
});
