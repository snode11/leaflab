import test from 'node:test';import assert from 'node:assert/strict';import {existsSync,readFileSync} from 'node:fs';
import {createProtocol} from '../workshop-protocols.mjs';
import {paintMarkup} from '../workshop-paint.mjs';import {experimentMarkup} from '../workshop-experiment-view.mjs';
import {sessionSnapshot} from '../workshop-model.mjs';
async function nav(){assert.ok(existsSync(new URL('../workshop-navigation.mjs',import.meta.url)),'Shared lab navigation missing');return import('../workshop-navigation.mjs');}
const source={id:'flowers-74',image:{sha256:'a'.repeat(64),width:667,height:500}};
test('the seven image tools and Model Duel share source-preserving navigation and lock state',async()=>{
 const m=await nav(),html=m.labNavigation('paint',false);
 for(const kind of ['bench','paint','duel','scan','zoom','reel'])assert.match(html,new RegExp(`data-lab="${kind}"`));
 assert.match(html,/aria-current="page"/);assert.equal((m.labNavigation('paint',true).match(/ disabled/g)||[]).length,8);
 assert.throws(()=>m.labNavigation('missing',false));
});
test('geometric drafts restore by source hash and tool, without overwriting other tools',async()=>{
 const m=await nav(),zoom=createProtocol('zoom',source,{focus:[.4,.6]}),duel=createProtocol('duel',source,{bounds:[10,10,110,110]});
 let cache=m.rememberDraft([],zoom,zoom.steps[2].id,[source]);cache=m.rememberDraft(cache,duel,duel.steps[1].id,[source]);
 assert.equal(cache.length,2);const restored=m.recallDraft(cache,'zoom',source);assert.deepEqual(restored.protocol,zoom);assert.equal(restored.selectedStep,zoom.steps[2].id);
 restored.protocol.case_id='mutated';assert.equal(cache[0].protocol.case_id,source.id);
 assert.equal(m.recallDraft(cache,'zoom',{...source,image:{...source.image,sha256:'f'.repeat(64)}}),null);
});
test('paint and geometric tools expose the same six destinations',()=>{
 for(const html of [paintMarkup(),experimentMarkup({})])for(const id of ['bench','paint','duel','scan','zoom','reel'])assert.ok(html.includes(`data-lab="${id}"`),id);
});
test('new session metadata deep-copies draft cache/reel selection without altering old snapshots',()=>{
 const state={hydrating:false,reelSession:{selected:'a'},experimentDrafts:[{selectedStep:'x'}]},snapshot=sessionSnapshot(state);
 assert.deepEqual(snapshot.reelSession,state.reelSession);assert.deepEqual(snapshot.experimentDrafts,state.experimentDrafts);snapshot.reelSession.selected='b';assert.equal(state.reelSession.selected,'a');
 assert.equal('reelSession' in sessionSnapshot({hydrating:false}),false);
});
test('one entry strip and all new static modules stay with the existing workshop owner',()=>{
 const html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8'),main=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8'),server=readFileSync(new URL('../../../tools/workshop/serve_counterexample_workshop.py',import.meta.url),'utf8');
 assert.match(html,/id="open-reel"/);assert.match(html,/<section id="response-reel" data-lab-panel="reel"/);assert.doesNotMatch(html,/class="paint-launch"/);
 assert.match(main,/function switchLab/);assert.match(main,/reel_session/);
 for(const file of ['workshop-navigation.mjs','workshop-reel-model.mjs','workshop-reel.mjs','workshop-reel.css'])assert.ok(server.includes(`'${file}'`));
});
test('read-only tool navigation stays available when native readiness alone is false',()=>{
 const protocol=createProtocol('zoom',source),html=experimentMarkup({protocol,source,ready:false,busy:false,pending:null});
 const navigation=html.split('<nav class="lab-navigation"')[1].split('</nav>')[0];
 assert.doesNotMatch(navigation,/ disabled/);
 assert.match(html,/data-action="run"[^>]+disabled/);
});
