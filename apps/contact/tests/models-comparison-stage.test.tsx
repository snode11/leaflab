import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {TomatoOpening} from '../src/TomatoReview';
import {readTomatoReviewFixture} from './python-fixture';
import {ResultPresentationStore} from '../src/result-effects/presentation';
import {ResultPresentationProvider} from '../src/result-effects/context';
import {OPENING_CASE_REFERENCE} from '../src/claim-test/question-selection';

const root=fileURLToPath(new URL('../../../',import.meta.url));
let source:ReturnType<typeof readTomatoReviewFixture>;
const data=()=>source??=readTomatoReviewFixture(root);
function render(store=new ResultPresentationStore()){
 return renderToStaticMarkup(<ResultPresentationProvider store={store}><TomatoOpening data={data()} navigate={()=>{}} choose={()=>{}} retained={()=>{}} openingExample={false}/></ResultPresentationProvider>);
}

test('opening presents the two named systems around one authentic source photograph',()=>{
 const html=render();
 assert.match(html,/Two approaches\. One photograph\./);
 assert.match(html,/data-comparison-contract="tomato-models"/);
 assert.match(html,/data-comparison-operand="compact"/);
 assert.match(html,/data-comparison-operand="qwen43"/);
 assert.match(html,/Same source photograph/);
 assert.match(html,/different recorded input pipelines/);
 assert.match(html,/Score not supplied/);
 assert.match(html,/Inspect the difference/);
 assert.match(html,/Whole-photo reference/);
 assert.doesNotMatch(html,/Will changing what the model sees/);
});

test('selecting E01 changes the actual hero identity, photo and both answers together',()=>{
 const store=new ResultPresentationStore();store.selectReference(OPENING_CASE_REFERENCE,'E01');
 const html=render(store),photo=data().historical.photos.find((p:any)=>p.case_id==='E01')!;
 assert.match(html,/data-comparison-case="E01"/);
 assert.ok(html.includes('data-source-sha256="'+photo.sha256+'"'));
 assert.match(html,/src="\/api\/tomato-review\/historical\/T007.jpg"/);
 const stage=html.slice(html.indexOf('data-comparison-contract='),html.indexOf('data-comparison-stage-end'));
 assert.doesNotMatch(stage,/\/historical\/T013.jpg/);
 assert.equal((stage.match(/Does not match reference/g)||[]).length,2);
 assert.match(stage,/Early blight/);
 assert.match(html,/Whole-photo reference[\s\S]*Late blight/);
});

test('historical systems expose unavailable evidence without manufacturing Qwen scores or native results',()=>{
 const html=render();
 assert.match(html,/Saved comparison/);
 assert.match(html,/Exposed development/);
 assert.match(html,/Uncalibrated Compact score/);
 assert.match(html,/Qwen A43/);
 assert.doesNotMatch(html,/Qwen confidence: \d|Qwen attention|50\.012600/);
 assert.match(html,/Try a crop/);
 assert.match(html,/138/);
});

test('source-bound inline inspection retains the model pair and exposes only recorded pipeline facts',()=>{
 const store=new ResultPresentationStore(),photo=data().historical.photos.find((p:any)=>p.case_id==='E02')!;
 store.setPanel('tomato-models:'+photo.image_id+':'+photo.sha256,'inspect',true);
 const html=render(store);
 assert.match(html,/data-models-inspection="open"/);
 assert.match(html,/data-pinned-model-answers/);
 assert.match(html,/Prepared JPEG/);
 assert.match(html,/No captured Qwen inputs/);
 assert.match(html,/Back to comparison/);
 assert.match(html,/data-comparison-operand="compact"/);
 assert.match(html,/data-comparison-operand="qwen43"/);
});

test('an unadmitted historical source keeps the comparison unavailable rather than substituting a photo',()=>{
 const html=renderToStaticMarkup(<TomatoOpening navigate={()=>{}} choose={()=>{}} retained={()=>{}} openingExample={false}/>);
 assert.match(html,/Checking the exact retained photograph/);
 assert.match(html,/Awaiting source check/);
 assert.doesNotMatch(html,/src="\/api\/tomato-review\/historical/);
 assert.doesNotMatch(html,/49\.41%|50\.01%/);
});

test('historical evidence routes select the exact shared-failure group for E01',async()=>{
 const module=await import('../src/TomatoReview');
 assert.equal(typeof (module as any).modelsEvidencePath,'function');
 const e01=data().historical.photos.find((p:any)=>p.case_id==='E01')!;
 const e02=data().historical.photos.find((p:any)=>p.case_id==='E02')!;
 assert.match((module as any).modelsEvidencePath(e01),/outcome=both-wrong/);
 assert.match((module as any).modelsEvidencePath(e02),/outcome=qwen-only/);
 assert.equal(new URLSearchParams((module as any).modelsEvidencePath(e01).split('?')[1]).get('seed'),'43');
 assert.ok((module as any).modelsEvidencePath(e01).endsWith('&record='+e01.image_id));
});

test('a failed source load offers an explicit retry without admitting a photograph',async()=>{
 const {ModelsCompareStage}=await import('../src/comparison/ModelsCompareStage');
 const markup=renderToStaticMarkup(<ModelsCompareStage {...({status:'Saved evidence unavailable',imageFailed:false,retryAvailable:true,inspectionOpen:false,onImageFailure(){},onRetry(){},onInspect(){},onClose(){},onCrop(){},onEvidence(){}} as any)}/>);
 assert.match(markup,/Retry saved source/);
 assert.doesNotMatch(markup,/<img/);
});

test('the comparison receipt keeps both historical operands, null missing values and exact source identity',async()=>{
 const module=await import('../src/comparison/ModelsCompareStage');
 assert.equal(typeof (module as any).modelsComparisonReceipt,'function');
 const photo=data().historical.photos.find((p:any)=>p.case_id==='E02')!,before=JSON.stringify(photo);
 const receipt=(module as any).modelsComparisonReceipt(photo,data().source);
 assert.equal(receipt.mode,'saved');assert.equal(receipt.identical_prepared_inputs,false);
 assert.equal(receipt.source.sha256,photo.sha256);assert.equal(receipt.left.model,'Compact');assert.equal(receipt.right.model,'Qwen A43');
 assert.deepEqual(receipt.left.uncalibrated_scores,photo.probabilities);
 assert.equal(receipt.right.scores,null);assert.equal(receipt.right.captured_inputs,null);
 assert.deepEqual(receipt.source_pins,data().source.pins);assert.equal(JSON.stringify(photo),before);
});

test('the main comparison action stays a single readable label and preserves reduced-motion behavior',()=>{
 const css=readFileSync(new URL('../src/comparison/compare.css',import.meta.url),'utf8');
 assert.match(css,/\.mc-inspect-action\{[^}]*white-space:nowrap/);
 assert.match(css,/prefers-reduced-motion:reduce/);
 assert.match(css,/\.mc-inspect-action:hover[^}]*color:#fff9eb/);
});
