import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {createDemoRecognition} from '../../../src/leaflab/web/demo-recognition.mjs';
const url=new URL('../../../src/leaflab/web/dashboard-tables.mjs',import.meta.url);
const m=existsSync(url)?await import(url):{};

test('table sorting is numeric, stable, missing-last, and does not mutate source rows',()=>{
 assert.equal(typeof m.sortDisplayRows,'function');
 const rows=[{id:'missing',values:['Not recorded']},{id:'a',values:['9.5%']},{id:'b',values:['87.12%']},{id:'c',values:['9.5%']},{id:'zero',values:['0%']}],before=JSON.stringify(rows);
 assert.deepEqual(m.sortDisplayRows(rows,0,'ascending').map(row=>row.id),['zero','a','c','b','missing']);
 assert.deepEqual(m.sortDisplayRows(rows,0,'descending').map(row=>row.id),['b','a','c','zero','missing']);
 assert.equal(JSON.stringify(rows),before);
 const signed=[{id:'negative',values:['−2.5 pp']},{id:'positive',values:['+1.25 pp']}];
 assert.deepEqual(m.sortDisplayRows(signed,0,'ascending').map(row=>row.id),['negative','positive']);
});
test('table header interaction toggles ascending/descending and preserves row contents',()=>{
 const header=()=>({attributes:{},getAttribute(name){return this.attributes[name];},setAttribute(name,value){this.attributes[name]=value;}});
 const rows=[['A','87.12%'],['B','99.61%'],['C','Not recorded']].map(values=>({cells:values.map(textContent=>({textContent,dataset:{}})),key:values[0]}));
 const table={tHead:{rows:[{cells:[header(),header()]}]},tBodies:[{rows,append(...next){this.rows=next;}}],querySelector(){return {textContent:''};}};
 m.sortDisplayedTable(table,1);assert.deepEqual(table.tBodies[0].rows.map(row=>row.key),['A','B','C']);assert.equal(table.tHead.rows[0].cells[1].getAttribute('aria-sort'),'ascending');
 m.sortDisplayedTable(table,1);assert.deepEqual(table.tBodies[0].rows.map(row=>row.key),['B','A','C']);assert.equal(table.tHead.rows[0].cells[1].getAttribute('aria-sort'),'descending');
 assert.equal(table.tBodies[0].rows[1].cells[1].textContent,'87.12%');
});
test('pointer and keyboard row highlighting only changes display selection',()=>{
 const classes=new Set(),row={dataset:{},classList:{toggle(name){if(classes.has(name)){classes.delete(name);return false;}classes.add(name);return true;}},setAttribute(name,value){this[name]=value;}};
 const events={},main={querySelectorAll(){return [];},addEventListener(name,fn){events[name]=fn;}};
 m.bindDashboardTables(main);
 const target={closest(selector){return selector==='tr[data-dashboard-row]'?row:null;}};
 events.click({target});assert.equal(row['aria-selected'],'true');assert.ok(classes.has('is-selected'));
 let prevented=false;events.keydown({key:'Enter',target,preventDefault(){prevented=true;}});assert.equal(row['aria-selected'],'false');assert.equal(prevented,true);
 assert.deepEqual(row.dataset,{});
});
test('correct/support columns sort by their displayed ratio with missing and zero-denominator values last',()=>{
 const rows=[{id:'low',values:['9 / 20']},{id:'high',values:['99 / 100']},{id:'none',values:['Not supplied']},{id:'invalid',values:['1 / 0']}];
 assert.deepEqual(m.sortDisplayRows(rows,0,'descending').map(row=>row.id),['high','low','none','invalid']);
});
test('live home saved evidence is explicitly separate and its upload CTA opens the file chooser without inference',async()=>{
 const events={},calls=[];let chosen=0;
 const main={innerHTML:'',addEventListener(name,fn){events[name]=fn;},querySelector(selector){return selector==='#demo-photo-file'?{click(){chosen++;}}:null;}};
 const ready={schema:'leaflab_demo_readiness_v1',default_task_id:'tomato',tasks:[['tomato',3],['flowers',102]].map(([task_id,class_count])=>({task_id,class_count,ready:true,status:'available_unverified',reason:'Generated readiness only',model_id:task_id,display_name:task_id}))};
 const ui=createDemoRecognition({main,api:async path=>{calls.push(path);return ready;},isActive:()=>true});await ui.enter();
 const register=JSON.parse(readFileSync(new URL('../../../docs/finishing/2026-10-20/evidence-register.json',import.meta.url),'utf8'));
 ui.setSavedPreview({schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,source:{path:'generated-envelope',bytes:1,sha256:'a'.repeat(64)},register});
 assert.match(main.innerHTML,/SAVED EVIDENCE.*NOT YOUR LIVE RESULT/);assert.match(main.innerHTML,/133 \/ 138/);assert.match(main.innerHTML,/121 \/ 138/);
 assert.equal(ui.state.result,null);assert.equal(ui.state.phase,'idle');assert.deepEqual(calls,['/api/demo/readiness']);
 events.click({target:{closest(selector){return selector==='[data-demo-action]'?{dataset:{demoAction:'choose'}}:null;}}});assert.equal(chosen,1);assert.equal(ui.state.result,null);
});
