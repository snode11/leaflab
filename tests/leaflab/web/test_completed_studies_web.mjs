import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';

const moduleURL=new URL('../../../src/leaflab/web/completed-studies.mjs',import.meta.url);
const m=existsSync(moduleURL)?await import(moduleURL):{};
const seeds=[17,29,43],hash='a'.repeat(64);

// Generated complete contract fixtures only; none of these values are study results.
function fixture(){
 const checkpoint={sha256:hash,bytes:100,path:'generated/checkpoint.pt'};
 const metric=(correct,images)=>({correct,images,accuracy:correct/images,macro_recall:.6});
 const interval=confidence=>({bounds:[.01,.03],confidence,method:'basic',point:.02,quantiles:'linear',degenerate:false});
 const arms=names=>Object.fromEntries(Object.entries(names).map(([arm,condition])=>[arm,{condition}]));
 const fixedArms=arms({A:'ordinary',B:'view_matched',C:'relative',D:'disrupted'});
 for(const [arm,value] of Object.entries(fixedArms))value.id='flowers_fixed:'+arm;
 const populations=Object.fromEntries([['canonical',6149],['exact_sensitivity',6145],['candidate_sensitivity',6111]].map(([id,images])=>[id,{
  images,source:'generated/'+id+'.json',exposure:'official_test_outcomes_held_until_frozen_Study_1_evaluation',
  arms:Object.fromEntries(Object.keys(fixedArms).map((arm,index)=>[arm,{
   accuracy:{mean:.7+index*.01,range:[.6,.8],sample_sd:.02},
   macro_recall:{mean:.8+index*.01,range:[.7,.9],sample_sd:.03},
   seeds:seeds.map(seed=>({seed,...metric(images-1,images)}))
  }])),
  contrasts:Object.fromEntries(['B-A','C-A','C-B','C-D'].map(id=>[id,{
   mean_macro_difference:.02,mean_accuracy_difference:.01,
   seed_photo_totals:{corrections:10,regressions:4,net_correct:6},
   macro_interval:interval(images===6149?.9875:.95),accuracy_interval:interval(.95)
  }]))
 }]));
 const adaptiveArms=arms({R:'random',A:'additive',N:'nested',C:'cubic'});
 for(const [arm,value] of Object.entries(adaptiveArms))value.id='flowers_adaptive:'+arm;
 const recognition={passed:false,mean_macro_pp:-.1,mean_accuracy_pp:-.2,ci95_pp:[-.4,.2],adjusted_lower_pp:-.5,conditional_on_trained_seeds:true};
 const studies=[{
  id:'tomato_case',title:'Tomato application case study',task:'tomato_three_disease',report:'generated/tomato.md',
  population:{images:138,classes:3,split:'exposed_development',source_support:{PlantVillage:119,PlantSeg:19}},
  metric_role:'Accuracy and macro recall; uneven disease/source support.',
  runs:[...seeds.map(seed=>({id:'tomato_case:qwen_continuation:'+seed,arm:'qwen_continuation',seed,
   metrics:metric(69,138),checkpoint,training_budget:null,training_budget_status:'Not normalized in this generated fixture.',
   endpoint_rule:'Original retained adapter; all seeds.',cost_basis:'No matched training-cost contrast.'})),
   {id:'tomato_case:compact:retained',arm:'compact',seed:null,metrics:metric(100,138),checkpoint,
    training_budget:null,training_budget_status:'Not normalized.',endpoint_rule:'Original deployment selection.',cost_basis:'Unknown, not zero.'}],
  paired_compact_vs_qwen43:{both_correct:60,both_wrong:29,compact_only_correct:40,qwen43_only_correct:9},
  claim_status:'Exposed development only, not independent disease confirmation.',limitations:['Different views; no architecture-only attribution.']
 },{
  id:'flowers_fixed',title:'Flowers Study 1 — fixed teaching',task:'flowers102',archived_phase:'Phase I',report:'generated/fixed.md',
  arms:fixedArms,seeds,training_budget:{epochs:20,updates_per_fit:1700,batch:12},
  endpoint_rule:'Earliest-best validation checkpoint; never test-selected.',
  checkpoints:seeds.flatMap(seed=>Object.keys(fixedArms).map(arm=>({arm,seed,condition:fixedArms[arm].condition,selected_epoch:10,...checkpoint}))),
  primary_metric:'macro_recall',secondary_metric:'accuracy',cost_basis:'Original fit timing; no cross-study cost claim.',
  populations,decisions:Object.fromEntries(['B-A','C-A','C-B','C-D'].map(id=>[id,{
   directionally_supported:id!=='C-D',overlap_direction_robust:id!=='C-D',automatic_promotion:false,practical_margin:null,
   scope:'Conditional checkpoints; unresolved is not equivalence.'
  }])),claim_status:'Teaching improvement supported; C−D mechanism unresolved.',
  limitations:['Seeds reuse photographs; no test-based seed choice.','Test now exposed for later development.']
 },{
  id:'flowers_adaptive',title:'Flowers Study 2 — adaptive teaching',task:'flowers102',archived_phase:'Phase II',report:'generated/adaptive.md',
  arms:adaptiveArms,cubic_name:'Coefficient-count-matched cubic additive control',seeds,
  population:{images:1020,classes:102,per_class:10,split:'exposed_validation',test_images:0},
  training_budget:{epochs:60,updates_per_fit:5100,batch:12},endpoint_rule:'Fixed epoch 60; last Random checkpoint before budget.',
  primary_metric:'macro_recall',secondary_metric:'accuracy',
  runs:seeds.flatMap(seed=>Object.keys(adaptiveArms).map(arm=>({id:'flowers_adaptive:'+arm+':'+seed,arm,condition:adaptiveArms[arm].condition,seed,
   metrics:{...metric(900,1020),nll:.3},checkpoint,cost:{physical_seconds:90,standalone_seconds:100,diagnostic_seconds:10,shared_teacher_and_preparation_seconds:20},
   real_updates:5100,endpoint_epoch:60,retained:seed===17}))),
  continuations:seeds.map(seed=>({seed,complete:true,cap_total_epochs:200,stored_loop_counter:152,stopped_during_epoch:151,
   cost:{physical_seconds:190,standalone_seconds:200,diagnostic_seconds:10,shared_teacher_and_preparation_seconds:20},
   matched:Object.fromEntries(['additive','nested','cubic'].map(condition=>[condition,{budget:100,random_cost:99.8,next_cost:100.1,residual:.2,step:7000,checkpoint}]))})),
  cost_basis:'Standalone = shared preparation + nondiagnostic cost; continuations cumulative.',
  gates:{measurement:{passed:false,distinct_anchors:1,epsilon:1e-8,stages:[0,1,2].map(stage=>({stage,episodes:10,qualifying:stage===0?1:0,fraction:stage===0?.1:0,zero_ranges:0}))},
   selection:{passed:false,contrasts:{additive:{passed:true,mean_gain:1e-6,mean_range:4e-6,seed_gains:[1e-6,1e-6,1e-6]},cubic:{passed:false,mean_gain:0,mean_range:4e-6,seed_gains:[0,0,0]}}},
   fixed_recognition:Object.fromEntries(['additive','cubic','random'].map(key=>[key,{...recognition}])),
   cost_recognition:Object.fromEntries(['additive','cubic','nested'].map(key=>[key,{...recognition}])),all_hurdles_passed:false},
  claim_status:'Overall benefit hurdles not met; complete conditional negative result.',
  limitations:['Random mean does not establish general superiority.','Matched coefficient count is not equal effective capacity.','Method-time is not cloud-price savings.']
 }];
 return {schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,
  source:{path:'generated/evidence-register.json',bytes:1000,sha256:hash},
  register:{schema:'leaflab_completion_register_v1',title:'GENERATED contract fixture',date:'2026-10-20',source_scope:'Generated saved JSON, no measured evidence.',
   live_inference:false,app_imported:false,bridge_new_fits:0,studies,sources:{'generated/report.json':{bytes:10,sha256:hash}},
   lifecycle:{instance_id:123,state:'stopped',basis:'Historical receipt, not a provider query.'},
   verification_scope:'Generated metadata fixture only.',human_review:'Scientific interpretation remains human review.'}};
}

function page(envelope=fixture(),extra={}){return m.renderCompletedStudies({envelope,loaded:true,studyId:'tomato_case',population:'canonical',seed:'all',metric:'macro_recall',...extra});}
function setup(api){
 const events={},notices=[],focus=[];let active=true;
 const main={innerHTML:'',addEventListener(k,fn){events[k]=fn;},querySelector(selector){return {focus(){focus.push(selector);}};}};
 const controller=m.createCompletedStudies({api,main,isActive:()=>active,notice:(...v)=>notices.push(v)});
 return {controller,main,events,notices,focus,setActive(value){active=value;}};
}

test('completed-study controller and pure panel renderers exist',()=>{
 for(const name of ['createCompletedStudies','renderCompletedStudies','renderTomatoStudy','renderFixedStudy','renderAdaptiveStudy','completedExportUrl'])
  assert.equal(typeof m[name],'function',name);
});
test('loading, unavailable and empty states are distinct and never invent metrics',()=>{
 const loading=m.renderCompletedStudies({loading:true});assert.match(loading,/Loading completed studies/);assert.match(loading,/role="status"/);
 const error=m.renderCompletedStudies({error:'Unavailable <source>'});assert.match(error,/role="alert"/);assert.match(error,/Unavailable &lt;source&gt;/);
 const empty=fixture();empty.register.studies=[];const html=page(empty);assert.match(html,/No completed studies/);
 for(const value of [loading,error,html]){assert.doesNotMatch(value,/0\.00%|NaN|data-completed-export/);}
});
test('the envelope register supplies three distinct studies without a pooled leaderboard',()=>{
 const value=fixture(),before=JSON.stringify(value),html=page(value);
 assert.match(html,/Tomato application case study/);assert.match(html,/Flowers Study 1/);assert.match(html,/Flowers Study 2/);
 assert.match(html,/Saved results.*not live inference/i);assert.match(html,/not a pooled leaderboard/i);
 assert.match(html,/138.*exposed development/i);assert.match(html,/6149.*official test/i);assert.match(html,/1020.*exposed validation/i);
 assert.equal(JSON.stringify(value),before);
});
test('tomato keeps source imbalance, true denominator, unknown seed/budget and both metrics',()=>{
 const html=page();assert.match(html,/119/);assert.match(html,/PlantVillage/);assert.match(html,/PlantSeg/);
 assert.match(html,/69 \/ 138/);assert.match(html,/50\.00%/);assert.match(html,/60\.00%/);
 assert.match(html,/Not recorded/);assert.match(html,/Not normalized/);assert.match(html,/no architecture-only attribution/i);
 assert.match(html,/not field accuracy/);assert.doesNotMatch(html,/healthy.*screening/);
});
test('Study 1 selects populations without pooling and labels primary versus secondary intervals',()=>{
 const envelope=fixture();let html=page(envelope,{studyId:'flowers_fixed'});
 assert.match(html,/flowers_fixed:C/);assert.match(html,/relative/);assert.match(html,/6149 unique photographs/);
 assert.match(html,/98\.75%/);assert.match(html,/95\.00%/);assert.match(html,/Primary.*macro recall/i);assert.match(html,/Secondary.*accuracy/i);
 assert.match(html,/seed–photo|seed-photo/);assert.match(html,/not.*independent photographs/i);
 html=page(envelope,{studyId:'flowers_fixed',population:'exact_sensitivity'});assert.match(html,/6145 unique photographs/);
 html=page(envelope,{studyId:'flowers_fixed',population:'candidate_sensitivity',seed:'29',metric:'accuracy'});
 assert.match(html,/6111 unique photographs/);assert.doesNotMatch(html,/98\.75%/);assert.match(html,/data-seed="29"/);assert.doesNotMatch(html,/data-seed="17"/);
 assert.match(html,/C−D mechanism unresolved/);assert.match(html,/never test-selected/);
});
test('Study 1 shows retained directional decisions without inventing promotion or equivalence',()=>{
 const html=page(fixture(),{studyId:'flowers_fixed'});
 assert.match(html,/Direction supported/);assert.match(html,/Unresolved/);assert.match(html,/No automatic promotion/);
 assert.match(html,/Conditional checkpoints; unresolved is not equivalence/);
 assert.match(html,/range/i);assert.match(html,/sample SD/i);
});
test('missing numeric evidence is not converted into zero while actual zero remains visible',()=>{
 const value=fixture(),contrast=value.register.studies[1].populations.canonical.contrasts['B-A'];
 contrast.mean_macro_difference=null;contrast.macro_interval.bounds=[null,.03];contrast.mean_accuracy_difference=0;
 const html=m.renderFixedStudy(value.register.studies[1]);
 const displayed=html.split('flowers_fixed:B − flowers_fixed:A</th>')[1].split('</tr>')[0];
 assert.match(displayed,/Not recorded/);assert.equal((displayed.match(/0\.0000 pp/g)||[]).length,1);
});
test('overview population counts come from the served register, not duplicated constants',()=>{
 const value=fixture();value.register.studies[0].population.images=139;
 value.register.studies[1].populations.canonical.images=6150;value.register.studies[2].population.images=1021;
 const html=page(value);assert.match(html,/139 photos/);assert.match(html,/6150 photos/);assert.match(html,/1021 photos/);
});
test('Study 2 retains failed overall gates and successful individual selection contrast',()=>{
 const html=page(fixture(),{studyId:'flowers_adaptive'});
 assert.match(html,/Overall benefit hurdles not met/);assert.match(html,/flowers_adaptive:C/);assert.match(html,/cubic/);
 for(const gate of ['measurement','selection','fixed_recognition','cost_recognition'])assert.match(html,new RegExp('data-gate="'+gate+'"'));
 assert.match(html,/data-selection-contrast="additive"[\s\S]*?Met/);
 assert.match(html,/data-selection-contrast="cubic"[\s\S]*?Not met/);
 assert.match(html,/1e-8/);assert.match(html,/Adjusted lower bound/);assert.match(html,/95%/);
 assert.match(html,/Coefficient-count-matched/);assert.match(html,/not equal effective capacity/);
 assert.equal((html.match(/data-measurement-stage=/g)||[]).length,3);
 assert.equal((html.match(/data-seed=/g)||[]).length,12);
});
test('all nine cost brackets and cumulative continuation costs survive seed selection',()=>{
 const html=page(fixture(),{studyId:'flowers_adaptive',seed:'17'});
 assert.equal((html.match(/data-cost-bracket=/g)||[]).length,9);
 assert.equal((html.match(/data-continuation=/g)||[]).length,3);
 assert.equal((html.match(/data-seed=/g)||[]).length,4);
 assert.match(html,/random_cost ≤ budget &lt; next_cost/);assert.match(html,/99\.8/);assert.match(html,/100\.1/);
 assert.match(html,/method-time.*not cloud-price/i);assert.match(html,/diagnostic/i);assert.match(html,/physical/i);
 assert.match(html,/conditional on.*trained seeds/i);
});
test('provenance preserves original import flag, source version and exact checkpoint record',()=>{
 const html=page();assert.match(html,new RegExp(hash));assert.match(html,/generated\/evidence-register.json/);
 assert.match(html,/app_imported/);assert.match(html,/false/);assert.match(html,/Generated metadata fixture only/);
 assert.match(html,/Scientific interpretation remains human review/);assert.match(html,/generated\/checkpoint.pt/);
});
test('all source strings are text, never markup, links or event handlers',()=>{
 const value=fixture(),payload='<img src=x onerror="boom()"><script>bad</script>';
 value.register.studies[0].title=payload;value.register.studies[0].limitations=[payload];value.source.path=payload;
 value.register.studies[0].checkpoint=payload;value.register.studies[0].runs[0].checkpoint.path=payload;
 value.register.human_review=payload;
 const html=page(value);assert.match(html,/&lt;img/);assert.match(html,/&lt;script&gt;/);
 assert.doesNotMatch(html,/<img|<script|href="(?:https?:|javascript:)|onerror="/);
});
test('only valid completed envelopes are shown; no unwrapped or malformed fallback',()=>{
 for(const envelope of [fixture().register,{...fixture(),live_inference:true},{...fixture(),pooled_leaderboard:true},
  {...fixture(),register:{schema:'unsupported',studies:[]}}]){
  const html=page(envelope);assert.match(html,/Completed studies unavailable/);assert.doesNotMatch(html,/data-seed=|data-completed-export/);
 }
});
test('JSON/CSV selected and all links use only the authenticated server export route',()=>{
 const html=page(fixture(),{studyId:'flowers_fixed',population:'exact_sensitivity',seed:'29'});
 for(const study of ['flowers_fixed','all'])for(const format of ['json','csv']){
  assert.equal(m.completedExportUrl(study,format),'/api/completed-studies/export?format='+format+'&study='+study);
  assert.ok(html.includes('format='+format+'&amp;study='+study));
 }
 assert.match(html,/all populations.*not just.*display/i);
 assert.doesNotMatch(html,/blob:|createObjectURL|data:application/);
 for(const args of [['unknown','json'],['tomato_case','html'],['../files','csv']])assert.throws(()=>m.completedExportUrl(...args));
});
test('controller fetches only saved GET metadata and selection never runs inference',async()=>{
 const calls=[],ui=setup(async(...args)=>{calls.push(args);assert.equal(args[0],'/api/completed-studies');return fixture();});
 await ui.controller.enter();assert.equal(ui.controller.state.studyId,'tomato_case');
 ui.controller.chooseStudy('flowers_fixed');ui.controller.setFilter('population','exact_sensitivity');ui.controller.setFilter('seed','29');
 ui.controller.setFilter('metric','accuracy');assert.match(ui.main.innerHTML,/6145 unique photographs/);
 ui.controller.chooseStudy('flowers_adaptive');assert.match(ui.main.innerHTML,/data-cost-bracket/);
 ui.controller.chooseStudy('bad');assert.equal(ui.controller.state.studyId,'flowers_adaptive');
 assert.equal(calls.length,1);assert.ok(calls.every(c=>c[1]===undefined));
});
test('loading/error controller state is honest while inference could be offline or busy',async()=>{
 let resolve;const ui=setup(()=>new Promise(r=>resolve=r));const pending=ui.controller.enter();
 assert.match(ui.main.innerHTML,/Loading completed studies/);resolve(fixture());await pending;assert.match(ui.main.innerHTML,/Saved results/);
 const failure=setup(async()=>{throw Error('Offline <service>');});await failure.controller.enter();
 assert.match(failure.main.innerHTML,/Offline &lt;service&gt;/);assert.match(failure.main.innerHTML,/No fallback/);
 assert.equal(failure.notices.length,1);
});
test('leaving and reentering discards stale requests and notices',async()=>{
 const resolvers=[],ui=setup(()=>new Promise((resolve,reject)=>resolvers.push({resolve,reject})));
 const first=ui.controller.enter();ui.controller.leave();ui.setActive(false);ui.main.innerHTML='Other page';
 const second=ui.controller.enter();ui.setActive(true);resolvers[1].resolve(fixture());await second;
 const expected=ui.main.innerHTML;resolvers[0].reject(Error('stale error'));await first;
 assert.equal(ui.main.innerHTML,expected);assert.equal(ui.notices.length,0);
});
test('delegated controls validate identifiers and remain usable with normal keyboard form events',async()=>{
 const ui=setup(async()=>fixture());await ui.controller.enter();
 ui.events.click({target:{closest:()=>({dataset:{completedStudy:'flowers_fixed'}})}});
 ui.events.change({target:{dataset:{completedFilter:'population'},value:'candidate_sensitivity'}});
 assert.equal(ui.controller.state.studyId,'flowers_fixed');assert.match(ui.main.innerHTML,/6111 unique photographs/);
 ui.controller.setFilter('population','../../bad');ui.controller.setFilter('seed','999');ui.controller.setFilter('metric','nll');
 assert.equal(ui.controller.state.population,'candidate_sensitivity');assert.equal(ui.controller.state.seed,'all');assert.equal(ui.controller.state.metric,'macro_recall');
 assert.match(ui.main.innerHTML,/aria-pressed="true"/);assert.match(ui.main.innerHTML,/<caption>/);assert.match(ui.main.innerHTML,/aria-label="[^"]+"/);
});
test('navigation and responsive styles add completed studies without changing tomato startup',()=>{
 const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 assert.match(app,/page:'recognize'/);assert.match(app,/createCompletedStudies/);assert.match(app,/await completedStudies.enter\(\)/);assert.match(app,/completedStudies.leave\(\)/);
 assert.match(html,/data-page="completed-studies"[^>]*>Studies/);assert.match(html,/data-page="studies"/);assert.match(html,/completed-studies.css/);
 const cssURL=new URL('../../../src/leaflab/web/completed-studies.css',import.meta.url);assert.ok(existsSync(cssURL));
 const css=readFileSync(cssURL,'utf8');assert.match(css,/@media/);assert.match(css,/focus-visible/);assert.match(css,/overflow-x:\s*auto/);
});

function bridge(){
 const summary={point:.812345,nominal95:[.79,.83],replicates:10000,seed:20261020,coverage:'Conditional percentile interval'};
 const methods=['adaptive:R','adaptive:A','adaptive:N','adaptive:C_cubic','bridge:VM','bridge:REL'];
 const point=method=>(830+methods.indexOf(method))/1020;
 const estimate=value=>({...summary,point:value,nominal95:[value-.02,value+.02]});
 const pairs=[['adaptive:N','bridge:VM'],['adaptive:N','bridge:REL'],...['bridge:VM','bridge:REL'].flatMap(left=>['adaptive:R','adaptive:A','adaptive:C_cubic'].map(right=>[left,right])),['bridge:REL','bridge:VM']];
 return {schema:'generated_bridge_projection_v1',status:'complete',experiment_id:'generated-bridge',source:{path:'generated/bridge-projection.json',bytes:1200,sha256:hash},
  source_analysis:{path:'generated/final-analysis.json',bytes:2000,sha256:hash,input_sha256:hash,schema:'bridge-analysis-v1',manifest:{path:'generated/complete.json',bytes:200,sha256:hash}},
  sample_count:1020,prediction_count:18360,new_fits:6,reused_endpoints:12,endpoint_count:18,seeds,
  method_metrics:methods.map(method=>({method,accuracy:estimate(point(method)),macro_recall:estimate(point(method)),nll:estimate(.3)})),
  per_seed_metrics:methods.flatMap(method=>seeds.map(seed=>({method,seed,correct:830+methods.indexOf(method),support:1020,accuracy:point(method),macro_recall:point(method),nll:.3}))),
  contrasts:pairs.map(([left,right],i)=>{
   const delta=100*(point(left)-point(right)),interval={...estimate(delta),...(i<2?{primary975:[delta-.03,delta+.03]}:{})};
   const a=830+methods.indexOf(left),b=830+methods.indexOf(right),both=Math.min(a,b)-10;
   return {left,right,role:i<2?'primary':'exploratory',macro_recall_delta_pp:interval,accuracy_delta_pp:interval,nll_delta:estimate(0),
    paired_counts_by_seed:seeds.map(seed=>({seed,both_correct:both,both_wrong:1020-a-b+both,left_only_correct:a-both,right_only_correct:b-both}))};
  }),
  costs:{new_shared_seconds:null,new_measured_execution_seconds:100,new_physical_seconds:null,historical_retained_physical_seconds:200,standalone_counterfactual_seconds:Object.fromEntries(methods.map(method=>[method,300])),actual_billed_wall_seconds:null,actual_billed_currency:null,
   interpretation:'Unknown is not zero. Standalone counterfactual is not measured/billed cost.'},
  bootstrap_unit:'Within-class photograph carrying its entire three-seed vector; no seed-photo independence.',
  claim_boundary:'Supplementary exposed-validation comparison, not independent confirmation or general superiority.',original_adaptive_hurdles_unchanged:true};
}
test('versioned bridge supplement stays only in Study 2 outside the unchanged v1 register and negative gates',()=>{
 const value=fixture(),original=JSON.stringify(value.register);value.supplements={flowers_adaptive_bridge:bridge()};
 const html=page(value,{studyId:'flowers_adaptive',seed:'29'});
 assert.match(html,/Bridge supplement/);assert.match(html,/Overall benefit hurdles not met/);assert.match(html,/81\.37/);
 assert.match(html,/-0\.1961 pp/);assert.match(html,/97\.5/);assert.match(html,/exploratory|Exploratory/);assert.match(html,/1020/);assert.match(html,/18360/);
 assert.match(html,/<dt>New fits<\/dt><dd>6<\/dd>/);assert.match(html,/<dt>Reused endpoints<\/dt><dd>12<\/dd>/);
 assert.match(html,/generated\/final-analysis.json/);assert.match(html,/Within-class photograph/);assert.match(html,/not independent confirmation/);
 assert.match(html,/Not recorded/);assert.match(html,/counterfactual/);assert.match(html,/Unknown is not zero/);
 assert.equal(JSON.stringify(value.register),original);assert.equal((html.match(/data-cost-bracket=/g)||[]).length,9);
 for(const id of ['tomato_case','flowers_fixed'])assert.doesNotMatch(page(value,{studyId:id}),/generated-bridge|Bridge supplement/);
 assert.match(html,/format=csv&amp;study=flowers_adaptive/);assert.match(html,/all populations.*not just/i);
});
test('missing or unavailable bridge supplement is explicit and never zero or a replacement for original results',()=>{
 for(const supplement of [undefined,{status:'unavailable',reason:'Pinned analysis absent'}]){
  const value=fixture();value.supplements={flowers_adaptive_bridge:supplement};const html=page(value,{studyId:'flowers_adaptive'});
  assert.match(html,/Bridge supplement unavailable/);assert.match(html,/Overall benefit hurdles not met/);
  assert.doesNotMatch(html,/bridge[^<]*0\.00%/i);
 }
});
test('case drawer makes only explicit read-only GETs and returns focus on close',async()=>{
 const item={id:'generated-correction',category:'correction',source_id:'generated',origin:'saved_study_prediction',split:'validation',exposure:'exposed_validation',
  reference:{class_id:4},image:{sha256:hash,bytes:100,url:'/api/demo/cases/generated-correction/image'},baseline:{class_id:5,correct:false,model:{id:'A17'}},candidate:{class_id:4,correct:true,model:{id:'B17'}}};
 const cases={schema:'leaflab_demo_cases_v1',status:'complete',origin:'saved_study_prediction',pair:{baseline:'A17',candidate:'B17'},cases:[item]},calls=[];
 const ui=setup(async(path,options)=>{calls.push([path,options]);if(path==='/api/completed-studies')return fixture();if(path==='/api/demo/cases')return cases;if(path==='/api/demo/cases/generated-correction')return {...cases,cases:undefined,case:item};assert.fail(path);});
 await ui.controller.enter();ui.controller.chooseStudy('flowers_fixed');assert.match(ui.main.innerHTML,/Browse A17\/B17 saved cases/);assert.equal(calls.length,1);
 await ui.controller.openCases();await ui.controller.chooseCase(item.id);assert.match(ui.main.innerHTML,/saved_study_prediction/);assert.match(ui.main.innerHTML,/src="\/api\/demo\/cases\/generated-correction\/image"/);
 ui.controller.closeCases();assert.doesNotMatch(ui.main.innerHTML,/<img/);assert.ok(calls.every(([,options])=>options===undefined));
 assert.equal(ui.focus.at(-1),'[data-demo-cases-action="open"]');
});
test('leaving the study ignores late saved-case replies and never triggers an inference route',async()=>{
 let resolve;const ui=setup(async path=>path==='/api/completed-studies'?fixture():new Promise(r=>resolve=r));
 await ui.controller.enter();ui.controller.chooseStudy('flowers_fixed');const pending=ui.controller.openCases();ui.controller.chooseStudy('flowers_adaptive');
 resolve({schema:'generated_cases_v1',status:'unavailable',reason:'stale source'});await pending;
 assert.doesNotMatch(ui.main.innerHTML,/stale source|Saved case unavailable/);assert.match(ui.main.innerHTML,/Overall benefit hurdles not met/);
});
test('study chart scaling never coerces null or nonfinite source numbers into zero',()=>{
 const choices=[
  value=>{value.register.studies[0].runs[0].metrics.macro_recall=null;return 'tomato_case';},
  value=>{value.register.studies[1].populations.canonical.arms.A.macro_recall.mean=null;return 'flowers_fixed';},
  value=>{value.register.studies[1].populations.canonical.arms.A.macro_recall.range[0]=null;return 'flowers_fixed';},
  value=>{value.register.studies[1].populations.canonical.contrasts['B-A'].mean_macro_difference=null;return 'flowers_fixed';},
  value=>{value.register.studies[1].populations.canonical.contrasts['B-A'].macro_interval.bounds[0]=null;return 'flowers_fixed';},
  value=>{value.register.studies[2].runs[0].metrics.macro_recall=null;return 'flowers_adaptive';}
 ];
 for(const mutate of choices){const value=fixture(),studyId=mutate(value),study=value.register.studies.find(study=>study.id===studyId);
  const html=m.renderStudyVisuals(study,{seed:'all',population:'canonical',metric:'macro_recall'});assert.match(html,/Visualization unavailable/);
 }
});
test('study interactive comparison binds exact population, metric, seed and paired contrast with text alternatives',async()=>{
 const ui=setup(async()=>fixture());await ui.controller.enter();ui.controller.chooseStudy('flowers_fixed');
 ui.controller.setFilter('population','candidate_sensitivity');ui.controller.setFilter('metric','accuracy');ui.controller.setFilter('seed','29');ui.controller.setFilter('contrast','C-B');
 const html=ui.main.innerHTML;assert.match(html,/6111 photographs · seed 29/);assert.match(html,/C − B · paired change/);
 assert.match(html,/seed-photo events, not independent/);assert.match(html,/data-chart-row="A"/);assert.match(html,/Exact values &amp; accessible table/);
 assert.match(html,/all populations.*not just/i);assert.match(html,/Full results, original decisions/);assert.match(html,/98\.75|95\.00/);
});
test('default chart selection labels canonical macro intervals with their retained 98.75 percent coverage',()=>{
 const html=m.renderStudyVisuals(fixture().register.studies[1],{});assert.match(html,/98\.75% conditional intervals/);
});
