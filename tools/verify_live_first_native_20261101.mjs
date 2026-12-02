// Compact acceptance evidence; reads receipts/images, never model checkpoints.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';

const presentation='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const workspace='/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030';
const proofRoot=path.join(presentation,'.live-first-native-20261101');
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
async function writeOnce(file,value){await fs.writeFile(file,JSON.stringify(value,null,2)+'\n',{flag:'wx'});}

async function slides(){
 const source=path.join(presentation,'output/LeafLab_Final_Editable_50_Slides_2026-11-01.pptx');
 const candidate=path.join(presentation,'output/LeafLab_Live_First_50_Slides_Candidate_2026-11-01_v2.pptx');
 assert.equal(sha(await fs.readFile(source)),'25d3ad83477c75541591f209f6bb435fbe489f6d7f57f4fd62ae9fc4db41b8fd');
 assert.equal(sha(await fs.readFile(candidate)),'5318644dae461d30099a45437648748c84dfd58eda99b7383fd91191aaff9dbb');
 const order=[1,2,3,6,4,5,...Array.from({length:44},(_,i)=>i+7)],records=[];
 for(let n=1;n<=50;n++){
  const file=path.join(proofRoot,`LeafLab_Live_First_Checked/Slide${n}.png`),image=await fs.readFile(file);
  const previous=await fs.readFile(path.join(presentation,`visual-qa-20261101/LeafLab_Final_Checked_20261101/Slide${order[n-1]}.png`));
  assert.equal(image.readUInt32BE(16),1600);assert.equal(image.readUInt32BE(20),900);
  records.push({slide:n,sourceSlide:order[n-1],bytes:image.length,sha256:sha(image),unchanged:image.equals(previous)});
 }
 const changed=records.filter(r=>!r.unchanged).map(r=>r.slide);
 assert.deepEqual(changed,[4,5,6,17,35,36,38,41]);
 const report={schema:'leaflab.live-first-native-slides.v1',candidate,candidateSha256:sha(await fs.readFile(candidate)),nativePowerPointOpened:true,repairPrompt:false,nativeRenderCount:50,dimensions:[1600,900],unchangedReviewedImages:42,changedIndividuallyReviewed:changed,notes41VisuallyFits:true,records,limits:['Human timed rehearsal and physical projector checks remain.','Native preview and notes fit do not guarantee every possible editing interaction.']};
 await writeOnce(path.join(proofRoot,'native-slides-proof.json'),report);
 console.log(JSON.stringify({...report,records:50}));
}

async function journalBefore(){
 const names=(await fs.readdir(workspace)).filter(n=>/^[a-f0-9]{32}\.intent\.json$/.test(n)).sort();
 assert.equal(names.length,74,'Inspect changed runtime state before another acceptance operation.');
 const files={},ids=[];
 for(const name of names){
  const id=name.slice(0,32);ids.push(id);
  const result=JSON.parse(await fs.readFile(path.join(workspace,id+'.json'),'utf8'));
  assert.equal(result.status,'completed');
  for(const suffix of ['.intent.json','.json','.input']){
   const name=id+suffix,file=path.join(workspace,name),stat=await fs.lstat(file);
   assert.ok(stat.isFile()&&!stat.isSymbolicLink());
   const bytes=await fs.readFile(file);assert.equal(bytes.length,stat.size);
   files[name]={bytes:bytes.length,sha256:sha(bytes)};
   if(suffix==='.input')assert.equal(files[name].sha256,result.input_sha256);
  }
 }
 const report={schema:'leaflab.live-first-journal-baseline.v1',workspace,conditions:74,remaining:54,limit:128,ids,files,scope:'Original Flowers receipt/input/intent bytes before deliberate native API deployment; no model deserialization.'};
 await writeOnce(path.join(proofRoot,'journal-before.json'),report);
 console.log(JSON.stringify({conditions:ids.length,files:Object.keys(files).length,inventorySha256:sha(Buffer.from(JSON.stringify(files))),remaining:54,limit:128}));
}

async function journalAfter(){
 const baseline=JSON.parse(await fs.readFile(path.join(proofRoot,'journal-before.json'),'utf8'));
 for(const [name,expected]of Object.entries(baseline.files)){
  const bytes=await fs.readFile(path.join(workspace,name));assert.equal(bytes.length,expected.bytes,name);assert.equal(sha(bytes),expected.sha256,name);
 }
 const report={schema:'leaflab.live-first-journal-preservation.v1',workspace,priorConditions:74,verifiedFiles:Object.keys(baseline.files).length,allPriorBytesIdentical:true,noReplayClaim:'This checks prior custody bytes, not the truth of new inference; actual new requests are verified separately.'};
 await writeOnce(path.join(proofRoot,'journal-after.json'),report);console.log(JSON.stringify(report));
}

async function tomato(){
 const requests=[['0a1fe6e8f50e40eeb42867deffcc6e52',null],['19612d94815f48ce937e04331b1b2e96',[190,180,450,400]],['f68034d3e5d64fffb3b7f6f41d62474a',[107,80,580,429]]];
 const records=[],original='2a72e37ad5ec482c294cee7c29e3d92a6a3a2a92c42a468de3443ac794345fa6';
 for(const [id,region]of requests){
  const stem=path.join(workspace,'tomato',id),raw=await fs.readFile(stem+'.input'),row=JSON.parse(await fs.readFile(stem+'.json','utf8')),intent=JSON.parse(await fs.readFile(stem+'.intent.json','utf8'));
  assert.equal(row.status,'completed');assert.equal(row.id,id);assert.equal(row.task_id,'tomato');
  assert.equal(sha(raw),original);assert.equal(row.input_sha256,original);assert.equal(intent.input_sha256,original);assert.equal(row.input_bytes,raw.length);
  assert.deepEqual(row.request.region,region);assert.deepEqual(intent.request.region,region);
  const result=row.result,demo=result.demo_result;
  assert.equal(result.schema,'leaflab_tomato_experiment_v1');assert.equal(result.request_id,id);assert.equal(result.origin,'live_inference');assert.equal(result.original.sha256,original);assert.deepEqual(result.region,region);
  assert.equal(demo.task_id,'tomato');assert.equal(demo.request_id,id);assert.equal(demo.origin,'live_inference');
  assert.equal(demo.model.id,'tomato_compact:cross_source:20260926');assert.equal(demo.model.checkpoint_sha256,'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad');
  assert.deepEqual(demo.runtime,{python:'3.11.15',torch:'2.11.0',device:'cpu',dtype:'float32',threads:2});assert.deepEqual(demo.execution,{student_forward_calls:1,teacher_forward_calls:0,controller_calls:0});
  const pixels=Buffer.from(result.input.data_base64,'base64');assert.equal(sha(pixels),result.input.sha256);assert.equal(demo.input.sha256,result.input.sha256);
  const dimensions=region?[region[2]-region[0],region[3]-region[1]]:[828,500];assert.deepEqual([result.input.width,result.input.height],dimensions);assert.deepEqual([demo.input.width,demo.input.height],dimensions);
  assert.equal(demo.views.length,10);assert.ok(demo.views.every((view,i)=>view.index===i&&view.id===id+':'+i&&view.origin==='live_preprocessing'&&view.width===224&&view.height===224));
  const scores=demo.prediction.probabilities;assert.equal(scores.length,3);assert.ok(scores.every(x=>Number.isFinite(x)&&x>=0&&x<=1));assert.ok(Math.abs(scores.reduce((a,b)=>a+b,0)-1)<1e-5);assert.equal(demo.prediction.class_id,scores.indexOf(Math.max(...scores)));
  records.push({id,region,inputSha256:result.input.sha256,inputDimensions:dimensions,completed:true,checkpointSha256:demo.model.checkpoint_sha256,rawUncalibratedScores:scores,label:demo.prediction.label,runtime:demo.runtime,execution:demo.execution,actualCaptures:10,totalSeconds:demo.timing.total_seconds});
 }
 const report={schema:'leaflab.live-first-tomato-actual.v1',requests:records,actualWholeAndTwoCrops:true,newTraining:false,teacherForwards:0,gpu:false,scope:'Three explicit local browser Runs on one supplied Tomato photograph. These prove operation/input binding, not field accuracy or verified crop truth.'};
 await writeOnce(path.join(proofRoot,'actual-tomato-proof.json'),report);console.log(JSON.stringify(report));
}

async function flowers(){
 const requests=[['cc47f95c895f4c079e5eff55a2813511','paint_keep'],['8604a87979374efe87fd27d8aaa9d643','tiles']],records=[];
 const pins={A:['flowers_fixed:ordinary:17','4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e'],B:['flowers_fixed:view_matched:17','b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd']};
 for(const [id,kind]of requests){
  const row=JSON.parse(await fs.readFile(path.join(workspace,id+'.json'),'utf8')),raw=await fs.readFile(path.join(workspace,id+'.input'));
  assert.equal(row.id,id);assert.equal(row.status,'completed');assert.equal(row.request.kind,kind);assert.equal(row.request.case_id,'flowers-74');assert.equal(sha(raw),row.input_sha256);
  const result=row.result;assert.equal(result.schema,'leaflab_flower_guide_v1');assert.equal(result.origin,'live_inference');assert.equal(result.request_id,id);assert.equal(result.input.sha256,row.input_sha256);assert.deepEqual(result.execution,{student_forward_calls:2,teacher_forward_calls:0,controller_calls:0});
  const models={};for(const [arm,[model,pin]]of Object.entries(pins)){
   const r=result.models[arm],scores=r.prediction.probabilities;assert.equal(r.model.id,model);assert.equal(r.model.checkpoint_sha256,pin);assert.equal(r.request_id,id);assert.equal(r.input.sha256,row.input_sha256);assert.equal(r.runtime.device,'cpu');assert.equal(r.execution.teacher_forward_calls,0);assert.equal(r.views.length,10);assert.equal(scores.length,102);assert.ok(scores.every(x=>Number.isFinite(x)&&x>=0&&x<=1));assert.ok(Math.abs(scores.reduce((a,b)=>a+b,0)-1)<1e-5);
   assert.ok(scores.every((x,i)=>Math.abs(x-(r.branches.overview_probabilities[i]+r.branches.detail_probabilities[i])/2)<1e-5));
   models[arm]={id:model,checkpointSha256:pin,classId:r.prediction.class_id,rawTopScore:scores[r.prediction.class_id],runtime:r.runtime,actualCaptures:r.views.length};
  }
  assert.deepEqual(result.models.A.views.map(v=>v.rgb_sha256),result.models.B.views.map(v=>v.rgb_sha256));
  records.push({id,kind,inputSha256:row.input_sha256,models,execution:result.execution});
 }
 const report={schema:'leaflab.live-first-flowers-actual.v1',requests:records,actualPairedCpuConditions:2,studentForwards:4,teacherForwards:0,newTraining:false,scope:'Two explicit manual image-edit browser Runs. Exploratory sensitivity, not a new measured accuracy gain.'};
 await writeOnce(path.join(proofRoot,'actual-flowers-proof.json'),report);console.log(JSON.stringify(report));
}

const mode=process.argv[2];
if(mode==='slides')await slides();else if(mode==='journal-before')await journalBefore();else if(mode==='journal-after')await journalAfter();else if(mode==='tomato')await tomato();else if(mode==='flowers')await flowers();else throw Error('Choose slides, journal-before, journal-after, tomato or flowers; outputs are once-only.');
