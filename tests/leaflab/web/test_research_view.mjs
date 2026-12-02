import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/research-view.mjs',import.meta.url);
const v=existsSync(url)?await import(url):{};
test('fractions format once; null SD is not a zero',()=>{
  assert.equal(typeof v.formatFraction,'function');
  assert.equal(v.formatFraction(.125),'12.50%');
  assert.equal(v.formatFraction(-.0035,true),'-0.35 pp');
  assert.equal(v.formatFraction(.0035,true),'+0.35 pp');
  assert.equal(v.formatFraction(null),'Not estimated');
  assert.throws(()=>v.formatFraction(NaN),/finite/);
  for(const value of [Infinity,'0.5',undefined,-.1,1.1])
    assert.throws(()=>v.formatFraction(value),/finite/);
  assert.equal(v.formatFraction(0),'0.00%');
  assert.equal(v.formatFraction(1),'100.00%');
  assert.equal(v.formatFraction(-1,true),'-100.00 pp');
  assert.equal(v.formatFraction(-.000001,true),'0.00 pp');
});
test('rational transport preserves exact integers and rounds only once',()=>{
  assert.equal(typeof v.formatRational,'function');
  assert.equal(v.formatRational({numerator:'9007199254740993',denominator:'90071992547409930'}),'10.00%');
  assert.equal(v.formatRational({numerator:'-7',denominator:'2000'},true),'-0.35 pp');
  assert.equal(v.formatRational({numerator:'1',denominator:'8'},true),'+12.50 pp');
  assert.equal(v.formatRational({numerator:'1',denominator:'20000'}),'0.01%');
  assert.equal(v.formatRational({numerator:'-1',denominator:'1000000'},true),'0.00 pp');
  assert.equal(v.formatRational(null),'Not estimated');
  const boundary='1'+'0'.repeat(1023);
  assert.equal(v.formatRational({numerator:'-'+boundary,denominator:boundary},true),'-100.00 pp');
  for(const value of [
    {numerator:9007199254740993,denominator:'10'},
    {numerator:'1',denominator:'0'}, {numerator:'-0',denominator:'1'},
    {numerator:'01',denominator:'1'}, {numerator:'1',denominator:'01'},
    {numerator:'2',denominator:'1'}, {numerator:'-1',denominator:'1'},
    {numerator:'1'.repeat(1025),denominator:'1'.repeat(1025)}])
    assert.throws(()=>v.formatRational(value),/rational/);
});

const provenance={record_id:'synthetic',path:'outputs/synthetic.json',pointer:'/value',verification:'retained_record_only'};
const available=data=>({status:'available',reason_code:null,data});
const missing=()=>({status:'unavailable',reason_code:'missing_evidence',data:null});
const scalar=value=>({kind:'scalar',value});
const ratio=(numerator,denominator)=>({kind:'rational',numerator,denominator});
const conditions=['cross_source','finetune','frozen','supcon','qwen_pretrained','qwen_lora',
  'qwen8b_pretrained','qwen8b_lora','resnet50','efficientnet_b0','handcrafted_svm',
  'openclip','gemma4b','dino_b','dino_r'];
export function researchSnapshot(){
  const datasets=[['plantcity','PlantCity',842,[318,214,310]],['plantseg','PlantSeg',39,[19,6,14]],
    ['imtiaz','Imtiaz',59,[36,22,1]]].map(([dataset_id,title,n_images,class_support])=>({
      dataset_id,title,n_images,class_support,split:'Retained comparison',rows:conditions.map((condition_id,i)=>({
        condition_id,label:'Synthetic '+condition_id,aggregation:i===4?'single recorded run':'three-seed mean',
        n_images,seeds:i===4?null:[20260926,20260927,20260928],correct:1,valid:n_images,
        correct_by_seed:i===4?null:[1,2,3],valid_by_seed:i===4?null:[n_images,n_images,n_images],
        accuracy_fraction:.5,macro_f1_fraction:.4,accuracy_sample_sd_fraction:i===4?null:.01,
        macro_f1_sample_sd_fraction:i===4?null:.02,evidence:{accuracy_fraction:[provenance]}}))}));
  const checkpoint=condition_id=>available({condition_id,seed:20260926,parameters:123,
    checkpoint_bytes:1024**2,checkpoint_sha256:'a'.repeat(64),selection_note:'Recorded selected state',
    metrics:datasets.map(d=>({dataset_id:d.dataset_id,n_images:d.n_images,correct:1,
      accuracy_fraction:.125,macro_f1_fraction:.2})),evidence:[provenance],limitations:['Not working RAM']});
  const runtime=(title,unit,scope)=>available({title,hardware:'Synthetic CPU',precision:'FP32',device:'cpu',
    scope,exclusions:['No browser HTTP/render'],measurements:[{id:'p95',label:'p95',value:12,
      unit,observations:24,scope}],evidence:[provenance],limitations:['Unmatched measurement scopes']});
  const study=(title,recorded_status)=>available({title,mechanism:'Groups within six source/class cells for E',
    control:'Matched simpler control',population:{scope:'Source-only',n_images:580,n_groups:452,
      excluded_validation_images:138,excluded_comparison_images:940,exposure_note:'Excluded pixels are not read'},
    recorded_status,adoption:'Not promoted',execution_evidence:{basis:'retained_records',
      statement:'Retained completion, not current readiness',provenance:[provenance]},metrics:[{id:'delta',
        arm:null,contrast:'C-AE',metric:'balanced_E',unit:'fraction_delta',value:scalar(-.0125),
        sample_sd:scalar(.002),by_base:null,evidence:[provenance]}],rules:[{id:'primary_rule',passed:false}],
    references:[],uncertainty:{kind:'not_available',reason:'No independent interval available'},
    limitations:['Source-development evidence only'],evidence:[provenance]});
  const source_studies={anchored_dino:study('Anchored DINO','Anchoring not adopted'),
    geometry:study('Geometry study','no_go_source_development'),patch:study('Patch study','complete_source_no_go'),
    second_opinion:study('Source-only second opinion','completed negative readout')};
  source_studies.anchored_dino.data.uncertainty={kind:'retained_conditional_bootstrap',contrast:'R-B',
    metric:'balanced_E',low:scalar(-.02),high:scalar(.01),replicates:10000,seed:20260925,
    scope_note:'Conditional descriptive paired groups, not retraining uncertainty'};
  source_studies.patch.data.metrics[0].value=ratio('-9007199254740993','720575940379279440');
  source_studies.patch.data.metrics[0].sample_sd=scalar(.002);
  source_studies.patch.data.metrics[0].by_base=[{base_seed:20260926,value:ratio('-1','100')}];
  const second=source_studies.second_opinion.data;
  second.mechanism='Group-within-source then equal-source weighted gain, not six-cell E';
  second.execution_evidence={basis:'separate_retained_completion_records',
    statement:'Durable writer false; independent closeout writer true, exit 0 and cleanup complete',provenance:[provenance]};
  second.limitations.push('Incomplete replay costs; not measured routed latency');
  second.references=['benefit:S','benefit:S+D+A+T','confidence','specialist','qwen'].flatMap(policy=>
    ['all','PlantSeg','PlantVillage'].map(panel=>({policy,panel,budget_fraction:.2,n_images:580,n_groups:452,
      calls:2,correct:1,corrections:1,harms:2,net:-1,accuracy_fraction:.5,macro_f1_fraction:null,
      pooled_gain_fraction:-.01,weighted_gain_fraction:-.02,evidence:[provenance]})));
  return {schema_version:1,read_only:true,comparison:available({labels:['early_blight','late_blight','leaf_mold'],
    datasets,metric_notes:['Sample SD is not a confidence interval'],limitations:['Exposed panels'],evidence:[provenance]}),
    checkpoints:{compact:checkpoint('cross_source'),dino_b:checkpoint('dino_b')},
    timing:{dino_b:runtime('DINO B','ms','Two 24-observation source loops'),
      compact_classifier:runtime('Compact classifier','seconds','One image, ten views; 20 repeats'),
      compact_application:runtime('Compact application','ms','Older reference application only'),
      missing_measurements:['VLM CPU timing not measured']},source_studies,
    documents:[['core-narrative','Core narrative','text/plain; charset=utf-8','leaf-core-comparison.md'],
      ['second-opinion-narrative','Second opinion','text/plain; charset=utf-8','second-opinion-readout.md'],
      ['second-opinion-all-arms','All retained arms','text/csv; charset=utf-8','second-opinion-all-arms.csv']]
      .map(([id,title,mime,filename])=>({id,title,mime,filename,url:'/api/research/documents/'+id})),
    limitations:['No new experiments']};
}
test('each source shows all fifteen conditions and independent selected metrics',()=>{
  assert.equal(typeof v.researchView,'function');
  for(const [sourceId,count] of [['plantcity',842],['plantseg',39],['imtiaz',59]]){
    const html=v.researchView({snapshot:researchSnapshot(),sourceId});
    assert.equal((html.match(/data-condition-id=/g)||[]).length,15);
    assert.match(html,new RegExp(count+' images'));
    assert.ok(html.indexOf('cross_source')<html.indexOf('dino_r'));
    assert.match(html,/Selected checkpoints/);assert.match(html,/12.50%/);assert.match(html,/50.00%/);
    assert.match(html,/SD not estimated/);assert.match(html,/sample SD/);
    assert.doesNotMatch(html,/universal winner|overall accuracy|new model run/i);
  }
  assert.match(v.researchView({snapshot:researchSnapshot(),sourceId:'imtiaz'}),/36 \/ 22 \/ 1/);
});
test('missing comparison or study never hides other valid independent cards',()=>{
  const s=researchSnapshot();s.comparison=missing();s.source_studies.patch=missing();
  const html=v.researchView({snapshot:s});
  assert.match(html,/Comparison evidence unavailable/);assert.match(html,/Selected checkpoints/);
  assert.match(html,/12.50%/);
  const studies=v.researchView({snapshot:s,section:'studies'});
  assert.match(studies,/Patch study evidence unavailable/);assert.match(studies,/Source-only second opinion/);
});
test('labels, provenance, notes and runtime text are escaped, never linked as a path',()=>{
  const s=researchSnapshot(),injection='<script>alert(1)</script>';
  s.comparison.data.datasets[0].rows[0].label=injection;
  s.comparison.data.evidence=[{...provenance,path:injection}];s.limitations=[injection];
  const html=v.researchView({snapshot:s});
  assert.doesNotMatch(html,/<script>|href="outputs\//);assert.match(html,/&lt;script&gt;/);
  s.timing.dino_b.data.hardware=injection;
  assert.doesNotMatch(v.researchView({snapshot:s,section:'timing'}),/<script>/);
});
test('timing retains distinct units, scope, exclusions and missing measurements',()=>{
  const html=v.researchView({snapshot:researchSnapshot(),section:'timing'});
  assert.match(html,/12 ms/);assert.match(html,/12 seconds/);assert.match(html,/FP32/);
  assert.match(html,/24 observations/);assert.match(html,/ten views/);assert.match(html,/Older reference/);
  assert.match(html,/Not measured in this record/);assert.match(html,/No browser HTTP\/render/);
});
test('source negatives, exact rational delta and conditional interval stay distinct',()=>{
  const html=v.researchView({snapshot:researchSnapshot(),section:'studies'});
  assert.match(html,/complete_source_no_go/);assert.match(html,/no_go_source_development/);
  assert.match(html,/-1.25 pp/);assert.match(html,/0.20 pp sample SD/);assert.match(html,/-1.00 pp/);
  assert.match(html,/Retained conditional descriptive interval/);assert.match(html,/10000 draws/);
  assert.match(html,/Not available/);assert.match(html,/580 source images \/ 452/);
  assert.match(html,/138/);assert.match(html,/940/);assert.match(html,/durable writer false/i);
  assert.match(html,/incomplete replay costs/i);assert.match(html,/Macro-F1/);
  assert.match(html,/null convention/);assert.match(html,/Pooled gain/);assert.match(html,/Weighted gain/);
});
test('malformed numeric card fails closed and only finite document IDs are exposed',()=>{
  const s=researchSnapshot();s.comparison.data.datasets[0].rows[0].accuracy_fraction=NaN;
  s.documents.push({id:'../../private',title:'BAD DOCUMENT'});
  const html=v.researchView({snapshot:s});
  assert.match(html,/Comparison evidence unavailable/);assert.match(html,/Selected checkpoints/);
  assert.doesNotMatch(html,/BAD DOCUMENT|NaN/);
  assert.equal((html.match(/data-research-action="document"/g)||[]).length,3);
  assert.match(v.researchView({snapshot:{schema_version:2,read_only:true}}),/Research evidence unavailable/);
});
test('Results retains research and existing Inspector beside default tomato recognition',()=>{
  const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
  const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
  assert.match(html,/data-page="research"[^>]*>Results<\/button>/);
  assert.match(html,/data-page="describe"[^>]*>Describe an image<\/button>/);
  assert.match(html,/data-page="inspector-reports"/);assert.match(html,/href="\/research.css"/);
  assert.match(app,/page:'recognize'/);assert.match(app,/inspector\.enter\(page\)/);
  assert.match(app,/research\.enter\(\)/);assert.match(app,/research\.leave\(\)/);
  assert.match(app,/aria-current/);
  for(const page of ['testbench','testbench-saved','description-saved','settings','find','curation',
    'understand','saved','decision','lab','reports','collection','cases','review','practice','jobs','storage','about'])
    assert.ok(html.includes(`data-page="${page}"`),page);
});
test('malformed top-level transport renders safe unavailable copy, never throws',()=>{
  for(const field of ['documents','limitations']){
    const s=researchSnapshot();s[field]={private:'not a list'};
    assert.match(v.researchView({snapshot:s}),/Research evidence unavailable/);
  }
  const s=researchSnapshot();s.documents.push(null);
  assert.doesNotThrow(()=>v.researchView({snapshot:s}));
});
