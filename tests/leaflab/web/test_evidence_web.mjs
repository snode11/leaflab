import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/evidence-view.mjs',import.meta.url);
const v=existsSync(url)?await import(url):{};
const controllerURL=new URL('../../../src/leaflab/web/evidence.mjs',import.meta.url);
const c=existsSync(controllerURL)?await import(controllerURL):{};
const sample={id:'sample-1',title:'Leaf 001',source:'plantseg',split:'train',dataset_label:'early_blight',predictions:[],reasons:[],review_status:'pending'};
test('evidence views are available without browser globals',()=>assert.equal(typeof v.collectionView,'function'));
test('unknown evidence never becomes model agreement',()=>{
 assert.match(v.reasonMarkup?.(sample)??'',/No paired prediction/);
 assert.doesNotMatch(v.reasonMarkup?.(sample)??'',/agree|stable/i);
 assert.match(v.reasonMarkup?.({...sample,reasons:['model_disagreement']})??'',/Models disagree/);
});
test('collection escapes metadata and serves only opaque preview IDs',()=>{
 const html=v.collectionView?.({items:[{...sample,title:'<script>bad</script>',id:'../escape'}],total:1,offset:0,limit:24},{})??'';
 assert.match(html,/&lt;script&gt;/);assert.doesNotMatch(html,/<script>/);
 assert.match(html,/\.\.%2Fescape\/preview/);
});
test('collection uses actual counts and absent counters stay unknown',()=>{
 const html=v.collectionView?.({items:[sample],total:1,offset:0,limit:24},{})??'';
 assert.match(html,/1 image/);assert.doesNotMatch(html,/94%|accuracy/);
});
test('crop validation is finite normalized nonempty and bounded',()=>{
 assert.deepEqual(v.cropBox?.({left:'10',top:'20',right:'90',bottom:'80'}),[.1,.2,.9,.8]);
 assert.throws(()=>v.cropBox({left:'',top:0,right:100,bottom:100}));
 assert.throws(()=>v.cropBox({left:90,top:0,right:10,bottom:100}));
 assert.throws(()=>v.cropBox({left:0,top:'NaN',right:100,bottom:100}));
 assert.throws(()=>v.cropBox({left:-1,top:0,right:100,bottom:100}));
});
test('preview crop keeps pointer coordinates normalized to rendered image',()=>{
 assert.deepEqual(v.pointerBox?.({x:20,y:30},{x:200,y:150},{left:0,top:0,width:200,height:100}),[.1,.3,1,1]);
});
test('practice is blind before a committed answer even if accidental metadata is supplied',()=>{
 const html=v.practiceView?.({id:'attempt-1',item:sample},null)??'';
 assert.doesNotMatch(html,/Leaf 001|plantseg|Early blight<\/strong>|Dataset-provided label:/);
 assert.match(html,/Record answer/);assert.match(html,/Not sure/);
});
test('practice reveal calls labels dataset-provided, not diagnosis or ground truth',()=>{
 const html=v.practiceView?.({id:'attempt-1',item:sample},{answer:'unsure',item:sample})??'';
 assert.match(html,/Dataset-provided label/);assert.match(html,/Early blight/);
 assert.doesNotMatch(html,/ground truth|diagnosis confirmed/i);
});
test('investigation separates human review from immutable original labels',()=>{
 const html=v.investigationView?.({...sample,notes:[{note:'<img onerror=x>',created_at:'2026-09-30'}]}, {})??'';
 assert.match(html,/&lt;img onerror=x&gt;/);assert.match(html,/Save review/);
 assert.match(html,/not.*localization/i);assert.match(html,/Original/);
});
test('missing reference and run evidence has explicit unavailable states',()=>{
 const html=v.investigationView?.(sample,{references:[],runs:[]})??'';
 assert.match(html,/not.*retrieved|unavailable/i);
 assert.doesNotMatch(html,/>\s*(?:0%|100%)\s*</);
});
test('scores are model scores rather than calibrated confidence',()=>{
 const html=v.predictionMarkup?.({model_name:'Compact',predicted_label:'early_blight',labels:['early_blight','late_blight','leaf_mold'],probabilities:[.8,.1,.1]})??'';
 assert.match(html,/Model scores/);assert.match(html,/not calibrated/i);assert.doesNotMatch(html,/confidence/i);
});
test('application opens tomato recognition while keeping collection and saved cases reachable',()=>{
 const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 assert.match(app,/page:'recognize'/);assert.match(html,/data-page="collection"/);
 assert.match(html,/data-page="review"/);assert.match(html,/data-page="practice"/);
 assert.match(html,/data-page="cases"/);assert.match(html,/evidence.css/);
});
test('run commands bind explicit image/model/crop and original investigation identity',()=>{
 assert.deepEqual(c.runPayload?.('image-a','compact',null,null,'command-1'),{command_id:'command-1',item_id:'image-a',model_id:'compact',box:null});
 assert.deepEqual(c.runPayload?.('image-a','dino',[.1,.1,.9,.9],'investigation-1','command-2'),{command_id:'command-2',item_id:'image-a',model_id:'dino',box:[.1,.1,.9,.9],investigation_id:'investigation-1'});
 assert.throws(()=>c.runPayload('a','compact',[.1,.1,.9,.9],null,'c'));
});
test('practice reveal maps persisted answer fields and never guesses missing labels',()=>{
 assert.deepEqual(c.practiceReveal?.({item_id:'a',guess:null,unsure:true,reveal:{label_id:'leaf_mold'}}),{answer:'unsure',item:{id:'a',label_id:'leaf_mold',dataset_label:'leaf_mold'}});
 assert.equal(c.practiceReveal?.({answered:false}),null);
});
test('reference cards map only the explicit retained reference list',()=>{
 assert.deepEqual(c.referenceCards?.({status:'ready',cards:[{image_id:'ref-1'}]}),[{image_id:'ref-1'}]);
 assert.deepEqual(c.referenceCards?.({status:'unavailable',cards:[]}),[]);
});
test('crop overlay markup respects the application no-inline-style security policy',()=>{
 assert.doesNotMatch(v.investigationView(sample,{}),/ style=/);
});
test('selected region preview is visibly distinct from original and model input',()=>{
 const html=v.investigationView(sample,{});
 assert.match(html,/id="lens-selected-preview"/);assert.match(html,/not the resized model input/);
 assert.match(html,/class-conditioned/);
});
test('a failed classifier produces an error state rather than a successful suggestion',()=>{
 const html=v.predictionMarkup({model:'compact',status:'error',error:'invalid_image',predicted_label:null,probabilities:null});
 assert.match(html,/No prediction produced/);assert.match(html,/invalid_image/);
});
test('practice history can resume without exposing answers for unfinished cases',()=>{
 const html=v.practiceView(null,null,[{id:'attempt-a',item_id:'image-a',answered:false},{id:'attempt-b',item_id:'image-b',answered:true}]);
 assert.match(html,/Saved practice/);assert.match(html,/practice-open/);assert.match(html,/Continue unanswered case/);
 assert.doesNotMatch(html,/image-a|image-b/);
});
test('background completion never replaces a legacy workspace page',async()=>{
 const calls=[],main={innerHTML:'Saved cases',addEventListener(){},classList:{add(){}},querySelector(){return null;}};
 const lens=c.createEvidenceWorkspace({main,isActive:()=>false,notice(){},navigate(){},api:async path=>{calls.push(path);if(path.includes('/runs/'))return {id:'run-a',status:'completed'};if(path.endsWith('/references'))return {cards:[]};return sample;}});
 Object.assign(lens.state,{page:'investigate',item:sample,activeRun:'run-a',busy:true,runs:[{id:'run-a'}]});
 await lens.tick();
 assert.equal(main.innerHTML,'Saved cases');assert.equal(lens.state.busy,false);assert.deepEqual(calls,['/api/evidence/runs/run-a']);
});
test('a late collection error cannot overwrite another workspace or a newer request',async()=>{
 for(const destination of ['legacy','newer-evidence']){
  let rejectRequest,active=true;
  const main={innerHTML:'',addEventListener(){},classList:{add(){}},querySelector(){return null;}};
  const lens=c.createEvidenceWorkspace({main,isActive:()=>active,notice(){},navigate(){},api:()=>new Promise((_,reject)=>{rejectRequest=reject;})});
  const loading=lens.enter('collection');
  if(destination==='legacy'){lens.leave();active=false;}else lens.state.request++;
  main.innerHTML='New destination';rejectRequest(Error('late offline error'));
  await loading;
  assert.equal(main.innerHTML,'New destination');
 }
});
test('an active collection error stays visible and propagates to the caller',async()=>{
 const main={innerHTML:'',addEventListener(){},classList:{add(){}},querySelector(){return null;}};
 const lens=c.createEvidenceWorkspace({main,notice(){},navigate(){},api:async()=>{throw Error('current offline error');}});
 await assert.rejects(lens.enter('collection'),/current offline error/);
 assert.match(main.innerHTML,/Collection unavailable/);assert.match(main.innerHTML,/current offline error/);
});
