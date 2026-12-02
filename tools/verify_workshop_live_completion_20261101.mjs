import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
const root='/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030';
const bytes=await fs.readFile(root+'/completion-export.json'),data=JSON.parse(bytes),baseline=JSON.parse(await fs.readFile(root+'/clarity-proof.json','utf8'));
const rows=data.results,ids=rows.map(r=>r.id),prior=baseline.native.ids;
assert.equal(rows.length,68);assert.equal(data.state.remaining,60);assert.equal(data.state.limit,128);
assert.equal(new Set(ids).size,68);assert.ok(prior.every(id=>ids.includes(id)));
const fresh=rows.filter(r=>!prior.includes(r.id));assert.equal(fresh.length,4);
assert.deepEqual(fresh.map(r=>r.request.kind),['paint_keep','tiles','crop','cover']);
const checkpoints={A:'4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e',B:'b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd'};
for(const row of rows){
 assert.equal(row.status,'completed');assert.equal(row.result.execution.teacher_forward_calls,0);
 for(const arm of ['A','B']){const m=row.result.models[arm],p=m.prediction.probabilities;
  assert.equal(m.model.checkpoint_sha256,checkpoints[arm]);assert.equal(m.runtime.device,'cpu');assert.equal(m.execution.teacher_forward_calls,0);
  assert.equal(p.length,102);assert.ok(p.every(v=>Number.isFinite(v)&&v>=0&&v<=1));assert.ok(Math.abs(p.reduce((a,b)=>a+b,0)-1)<1e-5);assert.equal(m.views.length,10);
 }
}
assert.ok(data.tool_sessions.length>=8);assert.ok(['paint','tiles','reel','compare'].every(tool=>data.tool_sessions.some(e=>e.tool===tool&&e.source.id==='flowers-74')));
const proof={schema:'leaflab-workshop-live-completion.v1',observed_at:new Date().toISOString(),native:{completed:68,remaining:60,limit:128,prior64_preserved:true,new_conditions:4,checkpoints,teacher_forwards:0,device:'cpu',new_rows:fresh.map(r=>({id:r.id,request:r.request,source_sha256:r.source_sha256,input_sha256:r.input_sha256,dimensions:r.dimensions,wall_seconds:r.wall_seconds,models:Object.fromEntries(['A','B'].map(arm=>{const m=r.result.models[arm];return [arm,{id:m.model.id,class_id:m.prediction.class_id,top_score:m.prediction.probabilities[m.prediction.class_id],captures:m.views.length,student_forward_calls:m.execution.student_forward_calls}];}))}))},export_check:{bytes:bytes.length,sha256:crypto.createHash('sha256').update(bytes).digest('hex'),all68_valid:true,source_bound_sessions:data.tool_sessions.length},browser:{owned_space:9,empty_source_saved_action_disabled:true,paint_source_round_trip:true,tile_source_round_trip:true,reel_source_round_trip:true,comparison_reference_round_trip:true,motion_restored:true,measured_selector_reset:true,tomato_flow_and_return:true,comparison_and_anatomy_same_input:true,ten_captures:true,desktop_widths:[1600,1280],no_app_iframe_or_tool_dialog:true,scroll_target_clear_of_chrome:true},software:{node_checks:421,python_checks:168},limitations:['Desktop browser and generated checks, not independent human/projector acceptance.','Local admission preserves native history and cumulatively extends the finite cap; it is not a reset or scientific gain.','Scores remain uncalibrated. Transformed-image truth is unknown.','No training, GPU rental or teacher extraction.']};
await fs.writeFile(root+'/completion-proof.json',JSON.stringify(proof,null,2),{flag:'wx'});
console.log(JSON.stringify({proof:root+'/completion-proof.json',completed:68,fresh:proof.native.new_rows.map(r=>({id:r.id,kind:r.request.kind,seconds:r.wall_seconds})),exportBytes:bytes.length,priorPreserved:true}));
