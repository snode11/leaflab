import test from 'node:test';import assert from 'node:assert/strict';import {existsSync,readFileSync} from 'node:fs';
import {reelSeries} from '../workshop-reel-model.mjs';
async function view(){assert.ok(existsSync(new URL('../workshop-reel.mjs',import.meta.url)),'Response Reel interface missing');return import('../workshop-reel.mjs');}
const source={id:'flowers-74',title:'Passion flower',image:{sha256:'a'.repeat(64),width:667,height:500},reference:{class_id:1}};
const names=Array.from({length:102},(_,i)=>`Flower ${i}`);
const models=()=>Object.fromEntries(['A','B'].map(a=>[a,{model:{checkpoint_sha256:(a==='A'?'b':'c').repeat(64)},prediction:{class_id:0,probabilities:Array.from({length:102},(_,i)=>i===0?.7:i===1?.3:0)}}]));
const control={id:'1'.repeat(32),source_sha256:source.image.sha256,status:'completed',request:{case_id:source.id,kind:'control',bounds:null},dimensions:[667,500],result:{models:models()}};
const input={...control,id:'2'.repeat(32),request:{case_id:source.id,kind:'paint_keep',bounds:null,mask:'manual'}};
const failed={...control,id:'3'.repeat(32),status:'failed',error:'Native request failed',result:undefined};
test('reel shows real original/input identity, large winners, one tracked class and all outcomes',async()=>{
 const m=await view(),html=m.reelMarkup({source,names,rows:[control,input,failed],control,selected:1,classId:1,locked:false});
 for(const label of ['Response Reel','Play saved','All 102 scores','Actual inputs','Track one class','Recorded input order'])assert.ok(html.includes(label),label);
 assert.match(html,/70\.00%/);assert.match(html,/30\.00%/);assert.match(html,/Native request failed|failed/);
 assert.match(html,/id="reel-scrub"/);assert.match(html,/data-reel-index="2"/);assert.match(html,/102-class/);
 assert.match(html,/id="reel-return"/);
 assert.doesNotMatch(html,/>Run|>Train|>Test painted/);
});
test('plots have a fixed common axis and missing frames are not drawn as zero',async()=>{
 const m=await view(),series=reelSeries([control,failed,input],control,1),html=m.reelPlot(series,1);
 assert.match(html,/100%/);assert.match(html,/0%/);assert.match(html,/data-reel-index="1"/);
 assert.equal((html.match(/class="reel-dot a"/g)||[]).length,2);assert.equal((html.match(/class="reel-dot b"/g)||[]).length,2);
 assert.match(html,/No comparable response/);
 assert.match(html,/class="reel-native-axis"/);assert.match(html,/preserveAspectRatio="none"/);
});
test('empty and invalid scores have honest unavailable states and safe escaped source copy',async()=>{
 const m=await view();assert.match(m.reelMarkup({source,names,rows:[],control:null,selected:0,classId:null}),/No recorded inputs/);
 const bad=structuredClone(input);bad.result.models.A.prediction.probabilities[1]=NaN;
 assert.match(m.reelReadouts(bad,control,1,names),/unavailable/i);assert.doesNotMatch(m.reelReadouts(bad,control,1,names),/NaN%/);
 const html=m.reelMarkup({source:{...source,title:'<bad>'},names,rows:[control],control,selected:0,classId:1});assert.match(html,/&lt;bad&gt;/);assert.doesNotMatch(html,/<bad>/);
});
test('controller has no native execution dependency and stable image/decode ownership',async()=>{
 await view();const text=readFileSync(new URL('../workshop-reel.mjs',import.meta.url),'utf8');
 assert.doesNotMatch(text,/\bfetch\(|\bexecute\(|method\s*:\s*['"]POST/);
 assert.match(text,/decodeGeneration/);assert.match(text,/reel-scrub/);assert.match(text,/clearTimeout/);
 assert.match(text,/await restoreTrial\(row\.id\)/);
 const select=text.split('function select(index,manual=true)')[1].split('function tick()')[0];
 assert.doesNotMatch(select,/show\(row\)/,'Scrubbing must not rebuild the hidden full ledger on every frame');
});

function tileRecord(id,order,score){
 const row=structuredClone(control);row.id=id.repeat(32);row.dimensions=[666,498];
 row.request={case_id:source.id,kind:'tiles',bounds:null,order};
 for(const arm of ['A','B'])row.result.models[arm].prediction={class_id:0,probabilities:[score,1-score,...Array(100).fill(0)]};
 return row;
}
const intact=tileRecord('4',[0,1,2,3,4,5,6,7,8],.9),layout=tileRecord('5',[1,0,2,3,4,5,6,7,8],.5);
test('mixed Reel frames use intact-grid tile controls and whole-image controls by input',async()=>{
 const m=await view(),rows=[control,input,intact,layout];
 const tileHTML=m.reelMarkup({source,names,rows,control,selected:3,classId:0});
 assert.match(tileHTML,/INTACT-GRID CONTROL/);
 assert.match(tileHTML,/-40\.00 pp vs intact-grid control/);
 assert.doesNotMatch(tileHTML,/-20\.00 pp|pp vs whole-image PNG control/);
 const ordinary=m.reelMarkup({source,names,rows,control,selected:1,classId:0});
 assert.match(ordinary,/WHOLE-IMAGE PNG CONTROL/);assert.match(ordinary,/0\.00 pp vs whole-image PNG control/);
 assert.deepEqual(reelSeries(rows,control,0).points.map(p=>p.A),[.7,.7,.9,.5]);
});
test('tile Reel without a compatible intact grid has no substitute baseline or graph point',async()=>{
 const m=await view(),rows=[control,layout];
 const html=m.reelMarkup({source,names,rows,control,selected:1,classId:0});
 assert.match(html,/Control unavailable · no substitute/);
 assert.match(html,/No matched control comparison/);assert.doesNotMatch(html,/-20\.00 pp/);
 assert.equal(reelSeries(rows,control,0).points[1].A,null);
 const wrong=structuredClone(intact);wrong.result.models.B.model.checkpoint_sha256='f'.repeat(64);
 assert.equal(reelSeries([control,wrong,layout],control,0).points[2].A,null);
});
