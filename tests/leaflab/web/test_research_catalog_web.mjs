import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
const path=new URL('../../../src/leaflab/web/research-catalog.mjs',import.meta.url);
const m=existsSync(path)?await import(path):{};
const source={id:'generated_report',path:'generated/report.md',bytes:100,sha256:'e'.repeat(64)};
function fixture(){return {schema:'leaflab_research_catalog_v1',status:'complete',evidence_kind:'retained',pooled_leaderboard:false,live_inference:false,
 title:'Generated research journey',scope:'Separate exposed-development, validation and test populations',source:{path:'generated/catalog.json',bytes:300,sha256:'f'.repeat(64)},
 studies:[{id:'baseline',title:'Generated Flowers baseline',task:'flowers',date:'2026-10-15',stage:'baseline',status:'completed_positive',population:'1020 exposed validation photographs',
  claim:'Selected validation, not test evidence.',limitations:['Checkpoint selection reused validation.'],linked_study_id:null,sources:[source],
  metrics:[{id:'mean',label:'Full Compact mean accuracy',value:87.12,unit:'%',arm:'Compact three-seed mean',split:'exposed_validation',population:'1020 photographs; seeds 17/29/43',source_id:source.id,locator:'Mean row'},
   {id:'runtime',label:'Historical full pipeline',value:26.74,unit:'ms',arm:'Compact 17',split:'historical_timing',population:'RTX 4090 batch 1, not Mac demo timing',source_id:source.id,locator:'Timing row'}]},
 {id:'negative',title:'Generated Tomato negative outcome',task:'tomato',date:'2026-10-14',stage:'augmentation',status:'completed_negative',population:'138 exposed development photographs',
  claim:'No overall improvement established.',limitations:['Not independent confirmation.'],linked_study_id:'tomato_case',metrics:[],sources:[source]}]};}
function setup(api){let active=true;const events={},focus=[];const main={innerHTML:'',addEventListener(id,fn){events[id]=fn;},querySelector(selector){return {focus(){focus.push(selector);}};}};
 return {ui:m.createResearchCatalog({api,main,isActive:()=>active}),main,events,focus,setActive(v){active=v;}};}
test('catalog renders all completed history with qualified populations and distinct units',()=>{
 assert.equal(typeof m.renderResearchCatalog,'function');const html=m.renderResearchCatalog({envelope:fixture(),task:'all',selectedId:'baseline'});
 assert.match(html,/Generated Flowers baseline/);assert.match(html,/Generated Tomato negative outcome/);assert.match(html,/87.12%/);assert.match(html,/26.74 ms/);
 assert.match(html,/RTX 4090.*not Mac demo/);assert.match(html,/not test evidence/);assert.match(html,/generated\/report.md/);assert.match(html,/<table/);
 assert.equal((html.match(/class="botanical-chart\b/g)||[]).length,2);assert.doesNotMatch(html,/pooled leaderboard|best model for all/i);
 assert.match(html,/\/api\/research-catalog\/export\?format=csv/);assert.match(html,/all.*(?:stages|studies).*filters/i);
});
test('catalog filters/selection use GET metadata only and retain negative history',async()=>{
 const calls=[],view=setup(async(...args)=>{calls.push(args);return fixture();});await view.ui.enter('research-catalog');
 view.ui.chooseTask('tomato');assert.match(view.main.innerHTML,/No overall improvement established/);assert.doesNotMatch(view.main.innerHTML,/data-catalog-select="baseline"/);
 view.ui.chooseTask('all');view.ui.chooseStudy('baseline');assert.match(view.main.innerHTML,/87.12%/);
 assert.deepEqual(calls,[['/api/research-catalog']]);assert.ok(view.focus.length);view.ui.chooseTask('invalid');assert.equal(view.ui.state.task,'all');
});
test('catalog never fabricates unavailable metrics or exposes arbitrary file URLs',()=>{
 const broken=fixture();broken.studies[0].metrics[0].value=NaN;assert.match(m.renderResearchCatalog({envelope:broken}),/unavailable/i);
 const escaped=fixture();escaped.studies[0].title='<img src=x onerror="bad()">';escaped.studies[0].sources[0].path='file:///private/report';
 const html=m.renderResearchCatalog({envelope:escaped});assert.match(html,/&lt;img/);assert.doesNotMatch(html,/<img|href="file:|onerror="/);
 assert.match(m.renderResearchCatalog({error:'Pinned source unavailable'}),/Pinned source unavailable/);
});
test('catalog late replies cannot redraw another destination',async()=>{
 let resolve;const view=setup(()=>new Promise(r=>resolve=r));const pending=view.ui.enter('research-catalog');view.ui.leave();view.setActive(false);view.main.innerHTML='Other destination';
 resolve(fixture());await pending;assert.equal(view.main.innerHTML,'Other destination');
});
test('methods screen retains provenance and actual demo exceptions without implying a new scientific clearance',()=>{
 const html=m.renderMethodsAndEvidence();assert.match(html,/D11/);assert.match(html,/D21/);assert.match(html,/D24/);
 assert.match(html,/uncalibrated/i);assert.match(html,/live.*saved|saved.*live/i);assert.match(html,/research-catalog/);assert.match(html,/source|provenance/i);
 assert.doesNotMatch(html,/all checks passed|field-ready|validated diagnosis/i);
});
test('historical mixed-plant studies stay discoverable without being relabeled Tomato or Flowers',async()=>{
 const value=fixture();value.studies.push({...value.studies[1],id:'historical_qwen',title:'Generated hierarchy archive',task:'historical',population:'360 mixed-crop paired records',linked_study_id:null});
 const view=setup(async()=>value);await view.ui.enter();assert.match(view.main.innerHTML,/Generated hierarchy archive/);
 view.ui.chooseTask('historical');assert.match(view.main.innerHTML,/360 mixed-crop paired records/);assert.doesNotMatch(view.main.innerHTML,/data-catalog-select="negative"/);
});
