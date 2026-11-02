import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {renderLiveImage,renderLiveTomato,renderLiveFlowers} from '../presenter-view.mjs';
import {PresenterSession} from '../presenter-session.mjs';
const image={name:'generated.jpg',preview:'data:image/jpeg;base64,eA==',sha256:'a'.repeat(64)},candidate={image,width:800,height:400,source:null};
const base={capture:{kind:'original',candidate,photoVersion:1,region:null},envelope:{requestId:'b'.repeat(32)},result:{region:null,input:{mime:'image/jpeg',data_base64:'eA==',sha256:image.sha256,width:800,height:400},demo_result:{prediction:{class_id:0,display_name:'Early blight',probabilities:[.7,.2,.1]}}}};
const crop={capture:{kind:'crop',candidate,photoVersion:1,region:[100,50,300,200]},envelope:{requestId:'c'.repeat(32)},result:{region:[100,50,300,200],input:{mime:'image/png',data_base64:'eQ==',sha256:'d'.repeat(64),width:200,height:150},demo_result:{prediction:{class_id:1,display_name:'Late blight',probabilities:[.1,.8,.1]}}}};
function session(override={}){const tomato={candidate,selectionVersion:1,draft:[150,80,350,230],ready:true,checking:false,reading:false,inputError:null,original:base,crop:null,...override},flowers={candidate,pair:null,ready:true};return {getSnapshot:()=>({tomato,flowers,working:null,pending:null}),canRun:()=>true,isCurrent:(task,kind)=>kind!=='crop'};}
const icon=()=>'',classLabel=i=>['Early blight','Late blight','Leaf mold'][i];
function scorePair({originalScores=[.7,.2,.1],cropScores=[.1,.8,.1],originalWinner=0,cropWinner=1}={}){
 const current=new PresenterSession(),original=structuredClone(base),completed=structuredClone(crop);
 original.capture.intent=1;original.capture.draftRevision=1;completed.capture.intent=1;completed.capture.draftRevision=3;
 original.result.demo_result.prediction={class_id:originalWinner,display_name:classLabel(originalWinner),probabilities:originalScores};
 completed.result.demo_result.prediction={class_id:cropWinner,display_name:classLabel(cropWinner),probabilities:cropScores};
 current.patch('tomato',{candidate,selectionVersion:1,draft:[...completed.capture.region],draftRevision:3,intents:{original:1,crop:1,pair:0},ready:true,original,crop:completed});
 return current;
}
const renderScores=current=>renderLiveTomato({session:current,classLabel,icon});
const meaning=html=>{const match=html.match(/<section class="tomato-result-meaning"[^>]*>([\s\S]*?)<\/section>/);assert.ok(match,'A source-bound score interpretation is required');return match[1];};
const text=html=>html.replace(/<[^>]+>/g,'');
const rankingRow=(block,input)=>{const match=block.match(new RegExp('<tr data-result-input="'+input+'"[^>]*>([\\s\\S]*?)</tr>'));assert.ok(match,'A labelled '+input+' ranking row is required');return match[1];};
const exactGaps=block=>{const match=block.match(/<details class="tomato-exact-gaps">[\s\S]*?<\/details>/);assert.ok(match,'One closed exact-gap disclosure is required');return match[0];};
const defaultMeaning=block=>block.replace(exactGaps(block),'');
const renderInput=current=>renderLiveImage({task:'tomato',session:current,fallback:{},icon});
const toolbar=html=>{const match=html.match(/<div class="experiment-toolbar">([\s\S]*?)<\/div>/);assert.ok(match);return match[1];};
const runButton=(html,action)=>{const match=toolbar(html).match(new RegExp('<button[^>]*data-action="'+action+'"[^>]*>[\\s\\S]*?</button>'));assert.ok(match);return match[0];};
const primaryRuns=html=>['run-original','run-crop'].filter(action=>/class="[^"]*\bprimary\b/.test(runButton(html,action)));

test('real controls make only the runnable whole photograph primary before a baseline, even with a draft',()=>{
 const current=new PresenterSession();current.patch('tomato',{candidate,selectionVersion:1,ready:true});
 for(const draft of [null,[100,50,300,200]]){
  current.setDraft(draft);const html=renderInput(current);
  assert.deepEqual(primaryRuns(html),['run-original']);
  assert.doesNotMatch(runButton(html,'run-original'),/\bdisabled\b/);
  assert.match(runButton(html,'run-crop'),/class="secondary"/);
  assert.match(runButton(html,'run-crop'),/\bdisabled\b/);
 }
});

test('real controls promote a valid unscored crop only after its current whole-photo baseline',()=>{
 const current=scorePair();current.patch('tomato',{crop:null});current.setDraft(null);
 let html=renderInput(current);
 assert.deepEqual(primaryRuns(html),[],'A retained baseline is not a request to rerun it');
 assert.match(runButton(html,'run-original'),/class="secondary"/);
 assert.match(runButton(html,'run-crop'),/\bdisabled\b/);
 current.setDraft([100,50,300,200]);html=renderInput(current);
 assert.deepEqual(primaryRuns(html),['run-crop']);
 assert.match(runButton(html,'run-original'),/class="secondary"/);
 assert.doesNotMatch(runButton(html,'run-crop'),/\bdisabled\b/);
});

test('real controls keep completed repeats secondary; a changed draft promotes crop without changing previous results',()=>{
 const current=scorePair(),completed=current.getSnapshot().tomato.crop,before=structuredClone(completed);
 assert.deepEqual(primaryRuns(renderInput(current)),[]);
 for(const action of ['run-original','run-crop'])assert.match(runButton(renderInput(current),action),/class="secondary"/);
 current.setDraft([120,60,320,210]);
 assert.deepEqual(primaryRuns(renderInput(current)),['run-crop']);
 const results=renderScores(current);
 assert.match(results,/Pinned whole photograph/);assert.match(results,/Previous completed crop · not this draft/);
 assert.match(results,/\[100, 50, 300, 200\]/);assert.match(results,/0\.8000/);
 assert.equal(current.getSnapshot().tomato.crop,completed);assert.deepEqual(completed,before);
});

test('real controls restore whole-photo priority for a new accepted source without relabelling previous results',()=>{
 const current=scorePair();current.patch('tomato',{selectionVersion:2,candidate:{...candidate,image:{...image,sha256:'e'.repeat(64)}}});
 const html=renderInput(current);
 assert.deepEqual(primaryRuns(html),['run-original']);assert.match(runButton(html,'run-crop'),/\bdisabled\b/);
 assert.match(renderScores(current),/Previous completed whole photograph/);
});

for(const guard of ['unavailable','checking','reading','rejected','working','pending'])test('real controls keep both Runs disabled and non-primary while '+guard,()=>{
 const current=scorePair();current.setDraft([120,60,320,210]);
 if(guard==='unavailable')current.patch('tomato',{ready:false});
 if(guard==='checking')current.patch('tomato',{checking:true});
 if(guard==='reading')current.beginSelection('tomato');
 if(guard==='rejected')current.patch('tomato',{inputError:'Generated rejected selection'});
 if(guard==='working'){current.running=true;current.publish({working:{task:'tomato',kind:'crop',status:'queued'}});}
 if(guard==='pending'){current.pendingCapture=current.getSnapshot().tomato.crop.capture;current.publish({pending:{task:'tomato',kind:'crop',requestId:'c'.repeat(32)}});}
 const html=renderInput(current);
 assert.deepEqual(primaryRuns(html),[]);
 for(const action of ['run-original','run-crop'])assert.match(runButton(html,action),/\bdisabled\b/);
 assert.match(html,/Crop truth is unknown/);
});

test('native action help is plain model text beside the real controls, with no proxy or rendering side effect',()=>{
 const current=scorePair(),before=structuredClone(current.getSnapshot()),old=globalThis.fetch;
 globalThis.fetch=()=>assert.fail('Rendering cannot use transport');
 try{
  const html=renderInput(current),controls=toolbar(html),help=controls.match(/<p class="native-action-help">([^<]+)<\/p>/);
  assert.ok(help,'Help is an unboxed paragraph, not an interactive element');
  assert.match(help[1],/Tomato Compact/);assert.match(help[1],/fixed checkpoint/);assert.match(help[1],/local CPU/);
  assert.match(help[1],/Edits stay drafts until you run them/);
  assert.doesNotMatch(help[0],/role=|tabindex=|data-action=|onclick=|<button/);
  assert.equal((controls.match(/data-action="run-original"/g)||[]).length,1);
  assert.equal((controls.match(/data-action="run-crop"/g)||[]).length,1);
  assert.doesNotMatch(html,/data-demo-proxy|demo-guide/);
  assert.deepEqual(current.getSnapshot(),before);
 }finally{globalThis.fetch=old;}
});

test('draft stays on the unchanged original and exposes explicit native actions and bounded coordinates',()=>{
 const html=renderLiveImage({task:'tomato',session:session(),fallback:{url:'not-used.jpg',width:1,height:1},icon});assert.ok(html.includes(image.preview));assert.ok(html.includes('run-original'));assert.ok(html.includes('run-crop'));assert.ok(html.includes('Draft'));assert.ok(html.includes('no prediction'));for(const name of ['left','top','right','bottom'])assert.ok(html.includes('id="crop-'+name+'"'));assert.ok(html.includes('Crop truth is unknown'));assert.equal(html.includes('not-used.jpg'),false);
});
test('current completed crop overlay agrees with its side card; moving the draft retains the exact completion',()=>{
 const current=new PresenterSession(),original={...base,capture:{...base.capture,intent:1,draftRevision:1}},completed={...crop,capture:{...crop.capture,intent:1,draftRevision:3}};
 current.patch('tomato',{candidate,selectionVersion:1,draft:[...crop.capture.region],draftRevision:3,intents:{original:1,crop:1,pair:0},ready:true,original,crop:completed});
 assert.equal(current.isCurrent('tomato','crop'),true);
 const recorded=JSON.stringify(completed),card=renderLiveTomato({session:current,classLabel,icon}),html=renderLiveImage({task:'tomato',session:current,fallback:{},icon});
 assert.match(html,/>Completed crop · results beside photo<\/span>/);
 assert.match(html,/aria-label="Completed crop, results beside photo\. Arrow keys move/);
 assert.doesNotMatch(html,/Draft · no prediction|Crop draft, no prediction/);
 assert.match(card,/>Completed crop<\/span>/);assert.equal(renderLiveTomato({session:current,classLabel,icon}),card);
 assert.equal(current.getSnapshot().tomato.crop,completed);assert.equal(JSON.stringify(completed),recorded);
 current.setDraft([120,60,320,210]);assert.equal(current.isCurrent('tomato','crop'),false);
 const changed=renderLiveImage({task:'tomato',session:current,fallback:{},icon}),retained=renderLiveTomato({session:current,classLabel,icon});
 assert.match(changed,/>Draft · no prediction<\/span>/);assert.match(changed,/aria-label="Crop draft, no prediction\. Arrow keys move/);
 assert.doesNotMatch(changed,/Completed crop · results beside photo/);
 assert.equal(current.getSnapshot().tomato.crop,completed);assert.equal(JSON.stringify(completed),recorded);
 assert.match(retained,/Previous completed crop · not this draft/);assert.match(retained,/\[100, 50, 300, 200\]/);assert.match(retained,/0\.8000/);
});
test('completed crop uses returned bytes, keeps the baseline and shows all3 scores with a previous-draft warning',()=>{
 const html=renderLiveTomato({session:session({crop}),classLabel,icon});assert.ok(html.includes('data:image/png;base64,eQ=='));assert.ok(html.includes('Pinned whole photograph'));assert.ok(html.includes('Previous completed crop'));for(const score of ['0.7000','0.8000','0.2000','0.1000'])assert.ok(html.includes(score));assert.ok(html.includes('[100, 50, 300, 200]'));assert.ok(html.includes('Crop truth is unknown'));assert.equal(html.includes('Matches source label'),false);
});
test('no completed native output renders no fabricated numeric prediction or saved success',()=>{
 const html=renderLiveTomato({session:session({original:null,crop:null}),classLabel,icon});
 assert.match(html,/<h2>The answer appears here\.<\/h2>/);
 assert.match(html,/whole-photo result stays pinned beside completed crop results/i);assert.match(html,/draft has no prediction/i);
 assert.doesNotMatch(html,/Run the whole photograph|Then change its pixels|<button/);
 assert.equal(html.includes('Early blight'),false);assert.equal(html.includes('0.0000'),false);assert.equal(html.includes('Saved replay'),false);
 assert.match(html,/No model runs on startup/);
 const flowers=renderLiveFlowers({session:session(),modelCard:()=>{throw new Error('No pair exists');},icon,studyButton:'STUDY'});assert.ok(flowers.includes('compare'));assert.ok(flowers.includes('actual'));assert.equal(flowers.includes('STUDY'),false);
});

test('actual Flowers raw scores are not presented as comparable confidence or study accuracy',()=>{
 const pair={capture:{candidate},envelope:{requestId:'e'.repeat(32)},result:{models:{A:{},B:{}}}};
 const state={flowers:{candidate,pair,ready:true}};
 const html=renderLiveFlowers({session:{getSnapshot:()=>state,isCurrent:()=>true,canRun:()=>true},modelCard:()=>'<article>Generated model output</article>',icon,studyButton:'STUDY'});
 assert.match(html,/uncalibrated/);assert.match(html,/not comparable confidence or study accuracy/);
 assert.match(html,/class="secondary repeat-compare"[^>]*data-action="compare"/,'Repeating a completed fit must not compete with read-only inspection');
 const changed=renderLiveFlowers({session:{getSnapshot:()=>state,isCurrent:()=>false,canRun:()=>true},modelCard:()=>'<article>Generated model output</article>',icon,studyButton:'STUDY'});
 assert.match(changed,/Compare students · actual CPU run/);
 assert.doesNotMatch(changed,/Run A17 \+ B17 again/);
});
test('unavailable native service offers an explicit saved route, never a fabricated result',()=>{
 const inactive=session({ready:false,original:null,crop:null});
 const tomato=renderLiveTomato({session:inactive,classLabel,icon});
 assert.match(tomato,/Open saved Tomato comparison/);assert.match(tomato,/data-action="replay"/);assert.match(tomato,/not available/);
 assert.doesNotMatch(tomato,/0\.7000|Late blight/);
 const flowers=renderLiveFlowers({session:{getSnapshot:()=>({flowers:{ready:false,pair:null}}),canRun:()=>false},modelCard:()=>{throw new Error('No result');},icon,studyButton:''});
 assert.match(flowers,/Open saved Flowers comparison/);assert.doesNotMatch(flowers,/91\.21/);
});

test('near tie exposes native winner, runner-up and the unrounded raw gap without changing score rows or inputs',()=>{
 const current=scorePair({originalScores:[.500079,.498230,.001691]}),before=structuredClone(current.getSnapshot()),old=globalThis.fetch;
 globalThis.fetch=()=>assert.fail('Rendering cannot use transport');
 try{
  const html=renderScores(current),block=meaning(html),row=rankingRow(block,'original'),readable=text(defaultMeaning(block));
  assert.match(row,/<b>Early blight<\/b><span>50\.0079%<\/span>/);assert.match(row,/<b>Late blight<\/b><span>49\.8230%<\/span>/);
  assert.match(row,/class="tomato-rank-gap"><b>0\.1849<\/b>/);assert.match(block,/aria-label="Gap in percentage points"/);
  assert.ok(text(exactGaps(block)).includes(String(.500079)+' − '+String(.498230)+' = '+String(.500079-.498230)));
  assert.ok(!readable.includes(String(.500079-.498230)));
  assert.match(html,/<td>0\.5001<\/td>/);assert.match(html,/<td>0\.4982<\/td>/);assert.match(html,/<td>0\.0017<\/td>/);
  for(const label of ['Early blight','Late blight','Leaf mold'])assert.ok(html.includes('<th scope="row">'+label+'</th>'));
  assert.match(readable,/Uncalibrated scores—not diagnostic confidence/);assert.doesNotMatch(readable,/high confidence|low confidence|confident diagnosis|accuracy improved/i);
  assert.deepEqual(current.getSnapshot(),before);
 }finally{globalThis.fetch=old;}
});

test('an exact score tie retains the incoming native winner instead of relabelling the first class',()=>{
 const current=scorePair({originalScores:[.5,.5,0],originalWinner:1}),before=structuredClone(current.getSnapshot()),block=meaning(renderScores(current)),row=rankingRow(block,'original');
 assert.match(row,/<b>Late blight<\/b><span>50\.0000%<\/span>/);assert.match(row,/<b>Early blight<\/b><span>50\.0000%<\/span>/);
 assert.match(row,/class="tomato-rank-gap"><b>0\.0000<\/b>/);assert.match(text(exactGaps(block)),/0\.5 − 0\.5 = 0/);assert.match(text(defaultMeaning(block)),/Exact tie; native winner retained/);
 assert.deepEqual(current.getSnapshot(),before);
});

test('the factual paired takeaway notices a changed runner-up even when the native winner stays the same',()=>{
 const current=scorePair({originalScores:[.6,.3,.1],cropScores:[.6,.1,.3],cropWinner:0}),readable=text(meaning(renderScores(current)));
 assert.match(readable,/Top choice stayed Early blight/);assert.match(readable,/Runner-up: Late blight → Leaf mold/);
 assert.match(readable,/Gap: 30\.0000 → 30\.0000 pp/);assert.doesNotMatch(readable,/improved|more accurate|corrected diagnosis/i);
});

test('a changed native top label is factual, with original/crop gaps and no accuracy or correctness claim',()=>{
 const readable=text(meaning(renderScores(scorePair())));
 assert.match(readable,/Top choice: Early blight → Late blight/);assert.match(readable,/Runner-up: Late blight → Early blight/);
 assert.match(readable,/Gap: 50\.0000 → 70\.0000 pp/);
 assert.doesNotMatch(readable,/improved|more accurate|corrected diagnosis|accuracy gain/i);
});

for(const absent of ['original','crop'])test('a missing '+absent+' cannot manufacture a paired takeaway or zero-valued result',()=>{
 const current=scorePair();current.patch('tomato',{[absent]:null});const block=meaning(renderScores(current));
 assert.doesNotMatch(block,/class="tomato-result-takeaway"/);
 if(absent==='crop'){
  assert.match(text(block),/No completed crop prediction yet/);
  assert.doesNotMatch(text(block),/Ranking unavailable|Paired interpretation unavailable/);
 }else{assert.match(text(block),/Paired interpretation unavailable/);assert.match(text(block),/Ranking unavailable/);}
 const missing=rankingRow(block,absent),unavailable=missing.match(/<td class="tomato-ranking-(?:unavailable|pending)"[^>]*>[\s\S]*?<\/td>/);assert.ok(unavailable);
 assert.doesNotMatch(unavailable[0],/%|raw 0–1 gap/);
});

for(const draft of [true,false])test('a baseline with '+(draft?'an unrun draft':'no crop yet')+' explains the next input without a malformed-score warning',()=>{
 const current=scorePair();current.patch('tomato',{crop:null});if(!draft)current.setDraft(null);
 const before=structuredClone(current.getSnapshot()),block=meaning(renderScores(current));
 assert.match(text(block),draft?/Run this crop to compare its answer\./:/Draw a crop, then run it to compare its answer\./);
 assert.match(text(rankingRow(block,'crop')),/Crop · no result yet.*No completed crop prediction yet/);
 assert.doesNotMatch(text(block),/unavailable|finite three-class|malformed/i);
 assert.deepEqual(current.getSnapshot(),before);
});

for(const state of ['working','pending','failed'])test('an empty crop row does not claim '+state+' work was never run or invite an overlapping request',()=>{
 const current=scorePair();current.patch('tomato',{crop:null});
 if(state==='working'){current.running=true;current.publish({working:{task:'tomato',kind:'crop',status:'queued'}});}
 if(state==='pending'){current.pendingCapture={};current.publish({pending:{task:'tomato',kind:'crop'}});}
 if(state==='failed')current.patch('tomato',{error:'The generated request failed'});
 const block=meaning(renderScores(current));
 assert.match(text(block),/No completed crop prediction yet/);assert.doesNotMatch(text(block),/not run|Ranking unavailable/i);
 if(state!=='failed')assert.doesNotMatch(text(block),/Run this crop to compare/);
});

for(const invalid of [NaN,Infinity])test('a '+String(invalid)+' score cannot acquire a finite ranking or comparison',()=>{
 const current=scorePair({originalScores:[.7,invalid,.1]}),block=meaning(renderScores(current));
 assert.match(text(block),/Ranking unavailable/);assert.doesNotMatch(block,/class="tomato-result-takeaway"/);assert.doesNotMatch(block,/NaN|Infinity/);
});

test('a changed draft keeps old completed ranking/bounds but removes the current paired takeaway',()=>{
 const current=scorePair();assert.match(meaning(renderScores(current)),/class="tomato-result-takeaway"/);
 const completed=current.getSnapshot().tomato.crop,before=structuredClone(completed);current.setDraft([120,60,320,210]);
 const html=renderScores(current),block=meaning(html);
 assert.doesNotMatch(block,/class="tomato-result-takeaway"/);assert.match(text(block),/current rectangle is an unscored draft/);
 assert.match(text(block),/Previous completed crop · not this draft/);assert.match(html,/\[100, 50, 300, 200\]/);
 assert.equal(current.getSnapshot().tomato.crop,completed);assert.deepEqual(completed,before);
});

test('a new photograph selection cannot inherit a paired takeaway from older completed inputs',()=>{
 const current=scorePair();current.beginSelection('tomato');const block=meaning(renderScores(current));
 assert.doesNotMatch(block,/class="tomato-result-takeaway"/);assert.match(text(block),/Previous completed inputs only/);
});

test('a failed later crop attempt leaves its older scores previous, never a new successful takeaway',()=>{
 const current=scorePair(),row=current.getSnapshot().tomato,completed=row.crop;
 current.patch('tomato',{intents:{...row.intents,crop:2},error:'Generated failed attempt'});
 const block=meaning(renderScores(current));assert.doesNotMatch(block,/class="tomato-result-takeaway"/);assert.match(text(block),/unscored draft/);
 assert.equal(current.getSnapshot().tomato.crop,completed);
});

test('even matching versions cannot produce a same-original takeaway for different captured source hashes',()=>{
 const current=scorePair(),row=current.getSnapshot().tomato,other=structuredClone(row.crop);other.capture.candidate.image.sha256='e'.repeat(64);current.patch('tomato',{crop:other});
 const block=meaning(renderScores(current));assert.doesNotMatch(block,/class="tomato-result-takeaway"/);assert.match(text(block),/same original/);
});

test('result interpretation styling is one readable, scoped block without a new scrollport or animation',()=>{
 const css=readFileSync(new URL('../../decision-playground/demo.css',import.meta.url),'utf8'),start='/* BEGIN Tomato result meaning (Member B) */',end='/* END Tomato result meaning (Member B) */';
 assert.equal(css.split(start).length,2);assert.equal(css.split(end).length,2);
 const block=css.slice(css.indexOf(start)+start.length,css.indexOf(end));
 assert.match(block,/body\.leaflab-native\.native-story #app \.tomato-result-meaning/);assert.match(block,/font-size:\s*16px/);assert.match(block,/overflow-wrap:\s*anywhere/);
 assert.match(block,/\.tomato-ranking-table/);assert.match(block,/\.tomato-exact-gaps/);
 assert.match(block,/table-layout:\s*auto/,'Natural table columns keep photograph and crop words intact at desktop widths.');
 assert.doesNotMatch(block,/font-size:\s*(?:[0-9]|1[0-5])px|overflow:\s*(?:auto|scroll|hidden)|max-height|position:\s*fixed|animation:/);
});

test('compact default shows a labelled two-input comparison and formatted pp takeaway, with exact subtractions only in one closed disclosure',()=>{
 const whole=[.515123,.484877,0],detail=[.500079,.498230,.001691],block=meaning(renderScores(scorePair({originalScores:whole,cropScores:detail,cropWinner:0}))),shown=defaultMeaning(block),raw=exactGaps(block);
 assert.match(shown,/<h3>How close was the top choice\?<\/h3>/);
 assert.match(shown,/<table class="tomato-ranking-table"/);assert.equal((shown.match(/<th scope="col"/g)||[]).length,4);
 assert.match(shown,/>Native winner<\/th>/);assert.match(shown,/>Runner-up<\/th>/);
 assert.equal((shown.match(/<tr data-result-input=/g)||[]).length,2);
 assert.match(text(shown),/Gap: 3\.0246 → 0\.1849 pp/);
 assert.equal((block.match(/<details\b/g)||[]).length,1);assert.match(raw,/<summary>Exact score gaps<\/summary>/);assert.doesNotMatch(raw,/<details[^>]*\bopen\b/);
 for(const values of [whole,detail]){const difference=String(values[0]-values[1]);assert.ok(text(raw).includes(String(values[0])+' − '+String(values[1])+' = '+difference));assert.ok(!text(shown).includes(difference));}
});
