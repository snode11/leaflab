import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {comparisonSpec} from '../workshop-model.mjs';
import {createProtocol} from '../workshop-protocols.mjs';

const source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};
const code=name=>readFileSync(new URL(name,import.meta.url),'utf8');

test('keep is inspected on its whole-image canvas, never stretched as a crop',()=>{
 const control={id:'a',status:'completed',request:{case_id:source.id,kind:'control',bounds:null},source_sha256:source.image.sha256,dimensions:[667,500]};
 const row={...control,id:'b',request:{case_id:source.id,kind:'keep',bounds:[222,166,444,333]}};
 assert.deepEqual(comparisonSpec(row,control),{mode:'wipe',bounds:[222,166,444,333],dimensions:[667,500]});
 assert.throws(()=>comparisonSpec({...row,dimensions:[222,167]},control));
 assert.throws(()=>comparisonSpec({...row,source_sha256:'b'.repeat(64)},control));
});

test('duel opens with an independent copy of current source geometry and refuses invalid bounds',async()=>{
 const {experimentOptions}=await import('../workshop-experiments.mjs');
 assert.equal(typeof experimentOptions,'function','The source-bound duel options helper is missing');
 const bounds=[222,166,444,333],options=experimentOptions('duel',source,bounds);
 assert.deepEqual(options,{bounds});bounds[0]=1;assert.equal(options.bounds[0],222);
 assert.deepEqual(experimentOptions('scan',source,bounds),{});
 assert.deepEqual(experimentOptions('zoom',source,bounds),{});
 const centred=experimentOptions('duel',source,null).bounds;
 assert.ok(centred.every(Number.isInteger));assert.ok(centred[2]-centred[0]>=32&&centred[3]-centred[1]>=32);
 for(const bad of [[0,0,20,32],[-1,0,32,32],[0,0,668,500],[0,0,32.5,32]])assert.throws(()=>experimentOptions('duel',source,bad));
 assert.throws(()=>experimentOptions('duel',{...source,image:{...source.image,width:31}},null));
});

test('independent tools have explicit names; an unknown kind is not silently called Zoom',async()=>{
 const {experimentTitle}=await import('../workshop-experiments.mjs');
 assert.equal(typeof experimentTitle,'function','Experiment names have not been extended');
 assert.equal(experimentTitle('duel'),'Keep / Remove');
 assert.equal(experimentTitle('scan'),'Region Scanner');
 assert.equal(experimentTitle('zoom'),'Zoom Ladder');assert.throws(()=>experimentTitle('other'));
});

test('round strip keeps source-bound partial and failed rounds, with global restore identities',async()=>{
 const {measuredDuelRounds}=await import('../workshop-experiments.mjs');
 assert.equal(typeof measuredDuelRounds,'function','Source-bound round history is missing');
 const first=createProtocol('duel',source,{bounds:[222,166,444,333]});
 const next=createProtocol('duel',source,{bounds:[256,192,410,308]});
 const other=createProtocol('duel',{...source,id:'flowers-4'},{bounds:[222,166,444,333]});
 const rows=[{id:'1'.repeat(32),status:'failed',request:first.steps[0].request,source_sha256:source.image.sha256,dimensions:[667,500]}];
 const history=[createProtocol('scan',source),first,other,next];
 const rounds=measuredDuelRounds(history,source,rows);
 assert.deepEqual(rounds.map(r=>r.index),[1,3]);assert.equal(rounds[0].view.failed,1);
 assert.equal(rounds[0].view.total,2);assert.equal(rounds[1].view.completed,0);
 assert.deepEqual(measuredDuelRounds(history,{...source,image:{...source.image,sha256:'b'.repeat(64)}},rows),[]);
});

test('duel launch and complete export remain attached to the existing owner and history',()=>{
 const html=code('../workshop.html'),controller=code('../workshop-experiments.mjs'),main=code('../workshop.mjs');
 assert.match(html,/id="open-duel"/);assert.match(html,/Seven connected tools/);assert.match(html,/id="open-paint"/);
 assert.match(controller,/onRestore:/);assert.match(controller,/measuredDuelRounds\(state.experiments/);
 assert.match(controller,/await execute\(protocol.kind,protocol\)/);
 assert.match(main,/keep:'Keep window · grey outside'/);
 assert.match(main,/Everything outside the recorded rectangle was replaced with grey/);
 assert.match(main,/experiments\?\.export\(payload\)/);
 assert.doesNotMatch(controller,/fetch\(|XMLHttpRequest|method:'POST'/);
});

test('drawing on the workbench does not rebuild a closed instrument; opening still paints fresh state',()=>{
 const controller=code('../workshop-experiments.mjs');
 assert.match(controller,/function render\(force=false\)/);
 assert.match(controller,/if\(!root.open&&!force\)return/);
 assert.match(controller,/render\(true\);view.open\(\)/);
 assert.match(controller,/restoring=false;render\(true\)/);
});

test('saved-window links pin source bytes and exact geometry and can never request inference',async()=>{
 const {parseExperimentLink}=await import('../workshop-experiments.mjs');
 assert.equal(typeof parseExperimentLink,'function','A fresh browser cannot yet reopen the exact saved window');
 const search='?experiment=duel&source=flowers-74&sha256='+source.image.sha256+'&bounds=222,166,444,333';
 assert.deepEqual(parseExperimentLink(search,[source]),createProtocol('duel',source,{bounds:[222,166,444,333]}));
 assert.deepEqual(parseExperimentLink('#'+search.slice(1),[source]),createProtocol('duel',source,{bounds:[222,166,444,333]}));
 assert.equal(parseExperimentLink('',[source]),null);
 for(const bad of [search.replace('flowers-74','missing'),search.replace(source.image.sha256,'b'.repeat(64)),search.replace('222,166,444,333','0,0,1,1'),search+'&run=true',search+'&source=flowers-74',search.replace('experiment=duel','experiment=unknown')])assert.throws(()=>parseExperimentLink(bad,[source]));
 const controller=code('../workshop-experiments.mjs');
 const opener=controller.slice(controller.indexOf('async function openLink('),controller.indexOf('function close(){'));
 assert.match(opener,/await choose\(protocol.case_id\)/);
 assert.doesNotMatch(opener,/execute\(|\.run\(|submit\(|fetch\(/);
 assert.match(code('../workshop.mjs'),/await experiments\?\.openLink\(location.hash\|\|location.search\)/);
});
