import test from 'node:test';
import assert from 'node:assert/strict';
import {LightTableStore,readLightTable,lightTableTool,lightTableExport,LIGHT_TABLE_KEY,LAB_TOOLS} from '../src/light-table/state';
import * as flow from '../src/light-table/state';

test('the connected table opens on Tomato crops and keeps independent instrument selections',()=>{
 const store=new LightTableStore();
 assert.equal(store.getSnapshot().tool,'microscope');
 store.select('surroundings',{caseId:'05',variant:'dark',outlineVisible:true});
 store.select('microscope',{caseId:'E02',weight:.5002,capture:9});
 assert.equal(store.getSnapshot().selections.surroundings?.variant,'dark');
 assert.equal(store.getSnapshot().selections.microscope?.capture,9);
 assert.equal(lightTableTool(new URLSearchParams('tool=flowers')),'flowers');
 assert.equal(lightTableTool(new URLSearchParams('tool=unknown')),'microscope');
});
test('the main path leads from Tomato through a teaching illustration to comparison, with backgrounds optional',()=>{
 assert.deepEqual(LAB_TOOLS,['microscope','teaching','flowers','surroundings']);
 assert.equal(typeof flow.nextLightTableTool,'function');
 assert.equal(flow.nextLightTableTool('microscope'),'teaching');
 assert.equal(flow.nextLightTableTool('teaching'),'flowers');
 assert.equal(flow.nextLightTableTool('flowers'),undefined);
 assert.equal(flow.nextLightTableTool('surroundings'),'flowers');
});
test('teaching choices are independent and survive the existing observation schema without replacing old notes',()=>{
 const store=new LightTableStore();store.select('microscope',{caseId:'E02',comparisonId:'crop',overviewWeight:.5});
 const tomato=store.observe({title:'Original crop choice',detail:'An existing illustration',source:'saved:E02'});
 store.select('teaching',{recipe:'B',viewIndex:7});
 const method=store.observe({title:'Matching target',detail:'Illustration only',source:'retained:flower:view7'});
 store.select('flowers',{contrast:'c-d',classId:20});
 assert.equal(lightTableTool(new URLSearchParams('tool=teaching')),'teaching');
 const restored=readLightTable(JSON.stringify(store.getSnapshot()));assert.ok(restored);
 const next=new LightTableStore(restored);next.restore(method.id);
 assert.equal(next.getSnapshot().tool,'teaching');assert.deepEqual(next.getSnapshot().selections.teaching,{recipe:'B',viewIndex:7});
 next.restore(tomato.id);assert.equal(next.getSnapshot().tool,'microscope');
 assert.equal(next.getSnapshot().observations.length,2);
});
test('earlier background-first notes remain readable without a silent selection migration',()=>{
 const store=new LightTableStore();store.select('surroundings',{caseId:'05',variant:'original',outlineVisible:true});
 const slip=store.observe({title:'Original reference',detail:'Original condition, not a changed view',source:'context:05:original'});
 const restored=readLightTable(JSON.stringify(store.getSnapshot()));assert.ok(restored);
 assert.equal(restored.tool,'surroundings');assert.equal(restored.observations[0].id,slip.id);
 assert.deepEqual(restored.selections.surroundings,{caseId:'05',variant:'original',outlineVisible:true});
});
test('an observation captures a copy and restores its exact source-bound selection',()=>{
 const store=new LightTableStore();const selection={caseId:'05',variant:'dark'};
 store.select('surroundings',selection);
 const slip=store.observe({title:'Stable label, moving score',detail:'Recorded dark condition',source:'context:05:dark'});
 selection.variant='light';store.select('surroundings',{caseId:'09',variant:'original'});
 store.restore(slip.id);
 assert.deepEqual(store.getSnapshot().selections.surroundings,{caseId:'05',variant:'dark'});
 assert.equal(store.getSnapshot().observations[0].source,'context:05:dark');
 assert.throws(()=>store.restore('missing'),/unavailable/);
});
test('same selection/source is deduplicated without dropping different observations',()=>{
 const store=new LightTableStore();store.select('flowers',{contrast:'b-a',classId:20});
 const first=store.observe({title:'No net change',detail:'One correction and one regression',source:'b-a:20'});
 assert.equal(store.observe({title:'No net change',detail:'One correction and one regression',source:'b-a:20'}).id,first.id);
 store.select('flowers',{contrast:'c-d',classId:20});store.observe({title:'Control',detail:'Different contrast',source:'c-d:20'});
 assert.equal(store.getSnapshot().observations.length,2);
});
test('serialization retains display choices only and labels hypothetical state as non-scientific',()=>{
 const store=new LightTableStore();store.select('microscope',{weight:.5002,caseId:'E02'});store.setPresenter(true);store.setReducedMotion(true);
 store.observe({title:'Fragile winner',detail:'Hypothetical weighting, not inference',source:'saved:E02'});
 const restored=readLightTable(JSON.stringify(store.getSnapshot()));assert.ok(restored);
 const out=lightTableExport(restored!);
 assert.equal(out.new_inference,false);assert.equal(out.scientific_record,false);
 assert.equal(out.state.selections.microscope?.weight,.5002);
 assert.equal(out.state.presenter,true);assert.equal(out.state.reducedMotion,true);
 assert.match(out.scope,/hypothetical/i);assert.equal(LIGHT_TABLE_KEY,'leaflab.lighttable.v1');
});
test('corrupt, oversized and unsafe persisted payloads are rejected rather than admitted',()=>{
 for(const value of ['{','{}','x'.repeat(70000)])assert.equal(readLightTable(value),undefined);
 const store=new LightTableStore();assert.throws(()=>store.select('microscope',{weight:NaN}),/selection/);
 assert.throws(()=>store.select('microscope',JSON.parse('{"__proto__":"bad"}')),/selection/);
 store.select('surroundings',{caseId:'05'});assert.throws(()=>store.observe({title:'',detail:'x',source:'x'}),/observation/);
 const state=JSON.parse(JSON.stringify(store.getSnapshot()));state.tool='wrong';assert.equal(readLightTable(JSON.stringify(state)),undefined);
});
test('subscribers receive immutable replacement snapshots and can unsubscribe',()=>{
 const store=new LightTableStore();const before=store.getSnapshot();let n=0;const stop=store.subscribe(()=>n++);
 store.select('flowers',{classId:2});assert.notEqual(before,store.getSnapshot());assert.equal(n,1);stop();store.setPresenter(true);assert.equal(n,1);
 assert.ok(Object.isFrozen(store.getSnapshot().selections.flowers));
});
