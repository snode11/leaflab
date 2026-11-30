import test from 'node:test';
import assert from 'node:assert/strict';
import * as view from './flower-lab-view.mjs';
import {branchBalance} from './flower-lab-model.mjs';
import {MODEL_PINS} from './flower-lab-service.mjs';

// Generated numerical examples only. No photograph, native model or real output fixture.
const vector=(a,b)=>[a,b,...Array(100).fill(0)];
const names=Array.from({length:102},(_,i)=>i===0?'Bird of Paradise':i===1?'Fire Lily':'Flower '+i);
function row(){
 const models={};
 for(const arm of ['A','B']){
  const overview=arm==='A'?vector(.99,.01):vector(.98,.02);
  const detail=arm==='A'?vector(.35,.65):vector(.97,.03);
  const probabilities=overview.map((n,i)=>(n+detail[i])/2);
  models[arm]={model:MODEL_PINS[arm],prediction:{class_id:0,probabilities},
   branches:{overview_probabilities:overview,detail_probabilities:detail},
   views:Array.from({length:10},(_,index)=>({index,bounds:[0,0,160,100],width:224,height:224,mime:'image/png',data_base64:'YWJj',rgb_sha256:'a'.repeat(64)}))};
 }
 return {id:'1'.repeat(32),status:'completed',source_sha256:'a'.repeat(64),input_sha256:'b'.repeat(64),
  dimensions:[160,100],request:{case_id:'flowers-synthetic',kind:'control',bounds:null},result:{task_id:'flowers',models}};
}

test('inspection leads with overview/detail/final disagreement, not a hidden caption after the captures',()=>{
 const html=view.inspectionMarkup(row(),names);
 assert.match(html,/Do the overview and details agree\?/);
 assert.match(html,/data-agreement="disagree"/);
 assert.match(html,/data-agreement="agree"/);
 assert.match(html,/Deployed final/);
 assert.match(html,/Same final label/);
 assert.ok(html.indexOf('branch-evidence')<html.indexOf('capture-composition'));
 assert.match(html,/50\/50/);
 assert.match(html,/complete 102-class vectors/);
 assert.match(html,/99\.00%[^<]*35\.00%[^<]*67\.00%/);
 assert.match(html,/not proof/);
});

test('branch evidence derives all three outputs from the retained probabilities without mutation',()=>{
 assert.equal(typeof view.branchEvidence,'function');
 const input=row(),before=structuredClone(input),e=view.branchEvidence(input,names);
 assert.equal(e.sameFinal,true);assert.equal(e.A.agreement,false);assert.equal(e.B.agreement,true);
 assert.equal(e.A.overview.winner,0);assert.equal(e.A.detail.winner,1);assert.equal(e.A.final.winner,0);
 assert.ok(Math.abs(e.A.final.score-.67)<1e-12);assert.ok(Math.abs(e.B.final.score-.975)<1e-12);
 assert.deepEqual(input,before);
});

test('the explanation follows reversed A/B evidence rather than assuming B agrees or wins',()=>{
 const input=row();
 for(const field of ['branches','prediction'])[input.result.models.A[field],input.result.models.B[field]]=[input.result.models.B[field],input.result.models.A[field]];
 const html=view.branchEvidenceMarkup(input,names);
 assert.match(html,/A17[^<]* branches agree/);
 assert.match(html,/B17[^<]* branches disagree/);
 assert.doesNotMatch(html,/B17[^<]* branches agree/);
});

test('ties and invalid or incompatible branch receipts cannot be promoted to branch agreement',()=>{
 const input=row();
 input.result.models.A.branches.overview_probabilities=vector(.5,.5);
 input.result.models.A.prediction.probabilities=vector(.425,.575);
 input.result.models.A.prediction.class_id=1;
 const html=view.branchEvidenceMarkup(input,names);
 assert.match(html,/Tied top classes/);assert.match(html,/data-agreement="tie"/);
 const corrupt=row();corrupt.result.models.A.branches.detail_probabilities[0]=NaN;
 assert.match(view.branchEvidenceMarkup(corrupt,names),/unavailable/i);
 const inconsistent=row();inconsistent.result.models.A.prediction.probabilities=vector(.6,.4);
 assert.match(view.branchEvidenceMarkup(inconsistent,names),/unavailable/i);
 assert.match(view.branchEvidenceMarkup(null,names),/unavailable/i);
});

test('branch labels are escaped and no class identity is replaced with a visual guess',()=>{
 const classNames=[...names];classNames[0]='<img src=x onerror=bad()> & Flower';
 const html=view.branchEvidenceMarkup(row(),classNames);
 assert.doesNotMatch(html,/<img src=x/);assert.match(html,/&lt;img/);assert.match(html,/&amp; Flower/);
 assert.match(view.branchEvidenceMarkup(row(),[]),/unavailable/i);
});

test('a tied deployed output is disclosed without claiming that recorded class labels differ',()=>{
 const input=row();input.result.models.A.branches.overview_probabilities=vector(.9,.1);
 input.result.models.A.branches.detail_probabilities=vector(.1,.9);
 input.result.models.A.prediction={class_id:0,probabilities:vector(.5,.5)};
 const html=view.branchEvidenceMarkup(input,names);
 assert.match(html,/deployed output has tied top classes/);
 assert.match(html,/Top score tied/);
 assert.doesNotMatch(html,/Different final labels|NaN|undefined/);
});

test('an unpaired whole input asks about actual pixels rather than asserting an edit comparison',()=>{
 const html=view.inspectionMarkup(row(),names);
 assert.match(html,/What pixels went into these branches\?/);
 assert.doesNotMatch(html,/Which inputs did the edit actually change/);
});

test('calculator exposes three explicit presets and retains a clearly labelled non-model what-if',()=>{
 const html=view.balanceMarkup(row(),names,50);
 assert.match(html,/Overview only/);assert.match(html,/Deployed 50\/50/);assert.match(html,/Details only/);
 for(const value of [0,50,100])assert.match(html,new RegExp('data-balance-preset="'+value+'"'));
 assert.match(html,/data-balance-preset="50" aria-pressed="true"/);
 assert.match(html,/Move the balance/);assert.match(html,/NO MODEL RUN/);
 const calculated=view.balanceAnswersMarkup(branchBalance(row(),0),row(),names);
 assert.match(calculated,/A17[^<]* changes label/);assert.match(calculated,/B17[^<]* keeps/);
 assert.match(calculated,/not the deployed model/);
 assert.doesNotMatch(calculated,/better|improved accuracy|corrected/);
});

test('each image tool has a research question, not an implied accuracy experiment',()=>{
 assert.equal(typeof view.experimentPurpose,'function');
 for(const mode of ['original','crop','duel','paint','scan','zoom','tiles','stress']){
  const purpose=view.experimentPurpose({mode},null,'draft');
  assert.ok(purpose.question.endsWith('?'),mode);assert.ok(purpose.connection.length>30,mode);
  assert.doesNotMatch(purpose.connection,/proves|more accurate|B wins|B is better/i);
 }
 assert.match(view.experimentPurpose({mode:'zoom'},null,'draft').connection,/ten inputs/);
 assert.match(view.experimentPurpose({mode:'tiles'},null,'draft').connection,/intact.*grid/);
});

test('a saved result retains its own question when the unrelated draft uses another tool',()=>{
 const input=row();input.request.kind='paint_hide';
 const purpose=view.experimentPurpose({mode:'tiles'},input,'saved',false);
 assert.match(purpose.question,/hidden|revealed/);assert.doesNotMatch(purpose.question,/arrange/);
 const zoom=row();zoom.request.kind='crop';
 assert.match(view.experimentPurpose({mode:'zoom'},zoom,'saved',true).question,/tighter framing/);
 assert.match(view.experimentPurpose({mode:'tiles'},zoom,'draft').question,/arrange/);
});

test('result meaning follows actual branches, retains ties, and never crowns the higher score',()=>{
 assert.equal(typeof view.responseMeaningMarkup,'function');
 const input=row(),before=structuredClone(input),html=view.responseMeaningMarkup(input,names);
 assert.match(html,/Same final label.*different branch behaviour/);
 assert.match(html,/A17.*disagree/);assert.match(html,/B17.*agree/);
 assert.match(html,/50\/50/);assert.doesNotMatch(html,/B wins|better accuracy|correct|more reliable|more robust/);
 assert.deepEqual(input,before);
 for(const field of ['branches','prediction'])[input.result.models.A[field],input.result.models.B[field]]=[input.result.models.B[field],input.result.models.A[field]];
 assert.match(view.responseMeaningMarkup(input,names),/B17.*disagree/);
 const tied=row();tied.result.models.A.branches.overview_probabilities=vector(.9,.1);tied.result.models.A.branches.detail_probabilities=vector(.1,.9);tied.result.models.A.prediction={class_id:0,probabilities:vector(.5,.5)};
 assert.match(view.responseMeaningMarkup(tied,names),/tied top/);
 assert.doesNotMatch(view.responseMeaningMarkup(tied,names),/NaN|undefined/);
 assert.equal(view.responseMeaningMarkup({...row(),status:'running'},names),'');
 const corrupt=row();corrupt.result.models.A.prediction.probabilities[0]=NaN;
 assert.equal(view.responseMeaningMarkup(corrupt,names),'');
});
