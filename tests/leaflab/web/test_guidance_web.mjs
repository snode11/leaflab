import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {createEvidenceWorkspace} from '../../../src/leaflab/web/evidence.mjs';
const vu=new URL('../../../src/leaflab/web/guidance-view.mjs',import.meta.url);
const cu=new URL('../../../src/leaflab/web/guidance.mjs',import.meta.url);
const v=existsSync(vu)?await import(vu):{};
const c=existsSync(cu)?await import(cu):{};
const item={id:'a'.repeat(32),title:'Leaf <unsafe>',source:'generated',split:'train',
 predictions:[{model_id:'compact',predicted_label:'early_blight',probabilities:[.8,.1,.1]},
 {model_id:'dino',predicted_label:'late_blight',probabilities:[.1,.8,.1]}],runs:[],notes:[]};
test('guided review is useful without inventing a trained result',()=>{
 assert.equal(typeof v.guidanceView,'function');
 const html=v.guidanceView({items:[item],total:1,offset:0,item,references:[],loading:false,error:''});
 assert.match(html,/Guided Review/);assert.match(html,/Not trained\/validated yet/);
 assert.match(html,/Models disagree/);assert.match(html,/Save note/);assert.match(html,/Export/);
 assert.match(html,/Early blight/);assert.match(html,/Late blight/);
 assert.match(html,/&lt;unsafe&gt;/);assert.doesNotMatch(html,/<unsafe>|[0-9]+% reliable/);
});
test('previews are derived from opaque IDs not supplied URLs',()=>{
 assert.equal(typeof v.guidanceView,'function');
 const html=v.guidanceView({items:[],item:{...item,preview_url:'https://evil.test/a'},references:[
 {image_id:'../evil',label:'leaf_mold',preview_url:'https://evil.test/r'}]});
 assert.doesNotMatch(html,/https:\/\/evil|src="\.\./);
 assert.match(html,/\.\.%2Fevil\/preview/);
});
test('navigation ignores late evidence and browsing never submits models',async()=>{
 assert.equal(typeof c.createGuidance,'function');
 let resolve,calls=[];const main={innerHTML:'',addEventListener(){},querySelector(){return null;}};
 const api=async(path,opts)=>{calls.push([path,opts]);return new Promise(r=>resolve=r);};
 const g=c.createGuidance({api,main,notice:()=>{},navigate:()=>{}});
 const p=g.enter();g.leave();resolve({items:[item],total:1});await p;
 assert.equal(g.state.items.length,0);assert.equal(calls.length,1);
 assert.equal(calls[0][1],undefined);
});
test('notes use existing storage only on explicit save and reject empty text',async()=>{
 assert.equal(typeof c.createGuidance,'function');let calls=[];
 const main={innerHTML:'',addEventListener(){},querySelector(){return null;}};
 const api=async(path,opts)=>{calls.push([path,opts]);if(path.endsWith('/references'))return{cards:[]};
 if(path.includes('/items/'))return item;return {items:[item],total:1};};
 const g=c.createGuidance({api,main,notice:()=>{},navigate:()=>{}});await g.enter();await g.open(item.id);
 assert(!calls.some(([,o])=>o?.method==='POST'));
 await assert.rejects(()=>g.saveNote('   '));await g.saveNote('Review the visible spots');
 const writes=calls.filter(([,o])=>o?.method==='POST');assert.equal(writes.length,1);
 assert.equal(writes[0][0],'/api/evidence/notes');assert.equal(writes[0][1].body.note,'Review the visible spots');
});
test('existing library stays available beside default tomato recognition',()=>{
 const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 assert.match(app,/createGuidance/);assert.match(html,/data-page="guidance"/);
 assert.match(app,/page:'recognize'/);assert.match(html,/guidance.css/);
});
test('Guided Review can open the existing crop investigation without running a model',async()=>{
 const calls=[];
 const main={innerHTML:'',addEventListener(){},classList:{add(){}},focus(){},
  querySelector(selector){if(selector==='#evidence-review')return {elements:{note:{value:''},status:{value:'pending'}}};
   if(selector==='#lens-original')return {addEventListener(){}};return null;}};
 const api=async(path,options)=>{calls.push([path,options]);return path.endsWith('/references')?{cards:[]}:item;};
 let page='investigate';
 const workspace=createEvidenceWorkspace({api,main,notice(){},isActive:()=>true,navigate:p=>page=p});
 assert.equal(typeof workspace.open,'function');await workspace.open(item.id);
 assert.equal(page,'investigate');assert.equal(workspace.state.item.id,item.id);
 assert.equal(calls.length,2);assert(calls.every(([,options])=>options===undefined));
});
test('filtered-out details clear when the review queue changes',async()=>{
 let empty=false;
 const main={innerHTML:'',addEventListener(){},querySelector(){return null;}};
 const api=async path=>path.endsWith('/references')?{cards:[]}:path.includes('/items/')?item:{items:empty?[]:[item],total:empty?0:1};
 const g=c.createGuidance({api,main,notice(){}});await g.enter();await g.open(item.id);
 empty=true;await g.enter();assert.equal(g.state.item,null);assert.deepEqual(g.state.references,[]);
});

test('saved student evidence is displayed separately, never called validated',async()=>{
 const report={kind:'generated',primary_condition:'qwen',notice:'Development only',items:[{
  sample_id:'generated1',image_sha256:'a'.repeat(64),role:'calibration',source:'generated',
  label:1,predicted_label:0,correct:false,probabilities:[.8,.1,.1],
  primary:{error_score:.7,decision:'review',attention:Array(12).fill(1/12),reference_regions:[[0,1,2,3],[0,1,2,3],[0,1,2,3]]},
  conditions:{qwen:{error_score:.7,decision:'review'}},references:[]}]};
 const main={innerHTML:'',addEventListener(){}};const calls=[];
 const g=c.createGuidance({api:async path=>{calls.push(path);return {status:'available',report};},main,notice(){}});
 assert.equal(typeof g.loadDemo,'function');await g.loadDemo();
 assert.match(main.innerHTML,/Generated engineering example/);assert.match(main.innerHTML,/review/);
 assert.match(main.innerHTML,/Original answer/);assert.match(main.innerHTML,/not lesion/i);
 assert.equal(calls.length,1);assert.doesNotMatch(main.innerHTML,/Not trained\/validated yet/);
});

test('saved demo filters are transparent and never rerun or discard inference',async()=>{
 const report={kind:'generated',primary_condition:'qwen',notice:'Development only',items:[
  {sample_id:'a',source:'source-a',role:'tune',correct:false,primary:{decision:'review'}},
  {sample_id:'b',source:'source-b',role:'calibration',correct:false,primary:{decision:'accept'}},
  {sample_id:'c',source:'source-a',role:'calibration',correct:true,primary:{decision:'accept'}}]};
 assert.equal(typeof v.demoRows,'function');
 assert.deepEqual(v.demoRows({report,demoFilter:'missed'}).map(x=>x.sample_id),['b']);
 assert.deepEqual(v.demoRows({report,demoFilter:'errors',demoSource:'source-a'}).map(x=>x.sample_id),['a']);
 assert.equal(v.demoRows({report}).length,3);assert.equal(report.items.length,3);
 const html=v.guidanceView({report:{...report,items:[]}});
 assert.match(html,/Filter saved examples/);assert.match(html,/not independent test/);
 assert.match(html,/Primary guidance condition/);assert.doesNotMatch(html,/Run model/);
});
