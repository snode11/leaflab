import test from 'node:test';import assert from 'node:assert/strict';
import {ResultPresentationStore} from '../src/result-effects/presentation';
import {captureQuestionHold} from '../src/demo-experience/state';
const command='b'.repeat(32),other='c'.repeat(32),sha='1'.repeat(64),input='2'.repeat(64);
async function helpers(){return import('../src/result-effects/question-selection');}
function fixture(){
 const source={imageId:'case:full-original',sha256:sha};
 const result={input:{sha256:input},demo_result:{model:{id:'retained-model'},views:Array.from({length:10},(_,index)=>({index}))}};
 const attempt={command,source,phase:'completed',result};let snapshot:any={source,viewedCommand:command,attempts:[attempt]};
 let choices=0;return {session:{getSnapshot:()=>snapshot,selectAttempt:(id:string)=>{choices++;snapshot={...snapshot,viewedCommand:id};}},snapshot:()=>snapshot,set:(value:any)=>{snapshot=value;},choices:()=>choices};
}
test('Q&A holds only exact crop references and display choices',async()=>{
 const {captureCropQuestionSelection}=await helpers(),f=fixture(),p=new ResultPresentationStore();
 p.selectInput(command,8);p.selectClass('tomato-score:'+command,1);p.setReveal('case:full-original:'+sha,true);
 const selection=captureCropQuestionSelection(f.session as any,'/tomato/challenge?case=E02',p);
 assert.deepEqual(selection.crop,{command,imageId:'case:full-original',sha256:sha,inputSha256:input,modelId:'retained-model',viewIndex:8,classIndex:1,referenceRevealed:true});
 const hold=captureQuestionHold(undefined,{path:'/tomato/challenge?case=E02',frames:[],callers:{flowersTeaching:'a',adaptiveTeaching:'a',bridgeAdaptive:'a',depthActive:false},position:{top:12},label:'Exact crop',...selection});
 assert.deepEqual((hold as any).crop,selection.crop);assert.ok(!JSON.stringify(hold).includes('demo_result'));
});
test('rejoin resolves a current admitted attempt without rewinding background completion',async()=>{
 const {captureCropQuestionSelection,restoreCropQuestionSelection}=await helpers(),f=fixture(),p=new ResultPresentationStore();p.selectInput(command,7);
 const held=captureCropQuestionSelection(f.session as any,'/tomato/challenge',p);
 const complete={...f.snapshot().attempts[0],command:other};f.set({...f.snapshot(),viewedCommand:other,attempts:[...f.snapshot().attempts,complete]});p.selectInput(command,2);
 assert.equal(restoreCropQuestionSelection(f.session as any,held,p),true);
 assert.equal(f.snapshot().viewedCommand,command);assert.equal(f.snapshot().attempts[1],complete);assert.equal(f.snapshot().attempts[1].phase,'completed');
 assert.equal(p.getSnapshot().inputs[command],7);assert.equal(f.choices(),1);
});
test('a changed source, input or model refuses the held identity without any write',async()=>{
 const {captureCropQuestionSelection,restoreCropQuestionSelection}=await helpers();
 for(const changed of ['source','input','model']){
  const f=fixture(),p=new ResultPresentationStore(),held=captureCropQuestionSelection(f.session as any,'/tomato/challenge',p),a=f.snapshot().attempts[0];
  const mismatched=changed==='source'?{...a,source:{...a.source,sha256:'different'}}:changed==='input'?{...a,result:{...a.result,input:{sha256:'different'}}}:{...a,result:{...a.result,demo_result:{...a.result.demo_result,model:{id:'different'}}}};
  f.set({...f.snapshot(),attempts:[mismatched]});const before=p.getSnapshot();
  assert.equal(restoreCropQuestionSelection(f.session as any,held,p),false);assert.equal(f.choices(),0);assert.equal(p.getSnapshot(),before);
 }
});
test('ordinary navigation and unrun input do not invent a held result',async()=>{
 const {captureCropQuestionSelection}=await helpers(),f=fixture(),p=new ResultPresentationStore();
 assert.deepEqual(captureCropQuestionSelection(f.session as any,'/flowers',p),{});f.set({...f.snapshot(),viewedCommand:undefined});assert.deepEqual(captureCropQuestionSelection(f.session as any,'/tomato/challenge',p),{});
});
