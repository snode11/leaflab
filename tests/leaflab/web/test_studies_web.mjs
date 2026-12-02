import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const url=new URL('../../../src/leaflab/web/studies.mjs',import.meta.url);
async function api(){assert.ok(existsSync(url),'Study comparison view missing');return import(url);}
const record={schema:'leaflab_study_record_v1',study:'score_adjustment',run_id:'fixture',kind:'generated',status:'complete',
 evidence:{status:'passed',scope:'Generated JSON check'},identity:{seeds:[17],checkpoints:{},scoring:'likelihood'},
 population:{unique_photos:2,partitions:{evaluation:2,calibration:119}},default_partition:'evaluation',
 methods:['archived_greedy','zero_offset','adjusted'],default_baseline:'zero_offset',default_alternative:'adjusted',
 contrasts:[{baseline:'archived_greedy',alternative:'zero_offset',purpose:'Scoring-procedure change'},{baseline:'zero_offset',alternative:'adjusted',purpose:'Offset effect'}],
 limitations:['Exposed development, not a held-out test.'],cases:[
 {image_id:'<script>',truth:'early_blight',dataset:'plantseg',partition:'evaluation',seed:17,checkpoint:'17-equal_uniform',predictions:{archived_greedy:'late_blight',zero_offset:'late_blight',adjusted:'early_blight'}},
 {image_id:'x',truth:'late_blight',dataset:'plantseg',partition:'evaluation',seed:17,checkpoint:'17-equal_uniform',predictions:{archived_greedy:'late_blight',zero_offset:'late_blight',adjusted:'early_blight'}}]};

test('Explicit baseline, corrections/regressions, real denominator and fixture warning',async()=>{
 const m=await api(),state={record,filters:{seed:17,checkpoint:'17-equal_uniform',partition:'evaluation',baseline:'zero_offset',alternative:'adjusted'}};
 const v=m.selection(state);assert.equal(v.rows.length,2);assert.equal(v.fixed,1);assert.equal(v.regressed,1);
 const html=m.renderStudy(state);assert.match(html,/GENERATED FIXTURE/);assert.match(html,/Offset effect/);assert.match(html,/Scoring-procedure change/);
 assert.match(html,/119/);assert.doesNotMatch(html,/<script>/);assert.match(html,/zero_offset/);
});
test('Export matches filters and includes definitions/limitations/provenance',async()=>{
 const m=await api(),state={record,filters:{seed:17,checkpoint:'17-equal_uniform',partition:'evaluation',disease:'early_blight',baseline:'zero_offset',alternative:'adjusted'}};
 const out=m.exportStudy(state);assert.equal(out.rows.length,1);assert.equal(out.denominator,1);
 assert.equal(out.filters.disease,'early_blight');assert.equal(out.baseline,'zero_offset');assert.equal(out.kind,'generated');assert.equal(out.limitations.length,1);assert.equal(out.contrasts.length,2);
});
test('Partial or failed verification never produces headline metrics',async()=>{
 const m=await api();for(const r of [{...record,status:'failed'},{...record,evidence:{status:'failed'}}]){
  assert.equal(m.selection({record:r}).rows.length,0);assert.doesNotMatch(m.renderStudy({record:r}),/comparison-table/);
 }
});
test('Crop oracle cannot be selected as automatic method or baseline',async()=>{
 const m=await api(),r={...record,study:'crop_screen',methods:['original','wider','max_separation'],default_baseline:'original',default_alternative:'wider',
  contrasts:[{baseline:'original',alternative:'wider',purpose:'Automatic rule'}],cases:record.cases.map(c=>({...c,predictions:{original:'late_blight',wider:'early_blight',max_separation:'early_blight'},oracle_correct:true}))};
 const v=m.selection({record:r,filters:{baseline:'wider',alternative:'oracle'}});
 assert.equal(v.baseline,'original');assert.equal(v.alternative,'wider');
 const html=m.renderStudy({record:r});assert.match(html,/uses the true disease label/i);assert.match(html,/not an automatic prediction method/);
});
test('Missing class support and empty filters do not invent macro recall',async()=>{
 const m=await api(),o=m.exportStudy({record,filters:{disease:'leaf_mold'}});
 assert.equal(o.denominator,0);assert.equal(o.metrics.adjusted.macro,null);
});
test('Seed summary is an average of separate seeds, not a pooled photo count',async()=>{
 const m=await api(),r={...record,study:'balanced_v2',identity:{...record.identity,seeds:[17,29]},cases:[...record.cases,...record.cases.map(c=>({...c,seed:29,checkpoint:'29-equal_uniform'}))]};
 const out=m.exportStudy({record:r});assert.equal(out.seed_summary.adjusted.seeds,2);
 assert.equal(out.seed_summary.adjusted.unique_photos,2);assert.equal(out.seed_summary.adjusted.accuracy.mean,.5);
});
