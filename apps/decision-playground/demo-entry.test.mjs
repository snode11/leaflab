import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';

function entryDestinations(hashes){
 const entry=new URL('./demo.mjs',import.meta.url).href;
 const script=`
  globalThis.document={documentElement:{dataset:{leaflabEntry:'true'}}};
  const forbidden=()=>{throw new Error('Entry may not touch transport or saved state');};
  globalThis.fetch=forbidden;globalThis.XMLHttpRequest=forbidden;globalThis.WebSocket=forbidden;
  globalThis.sessionStorage=new Proxy({},{get:forbidden});globalThis.localStorage=globalThis.sessionStorage;
  const destinations=[];
  for(const [index,hash]of ${JSON.stringify(hashes)}.entries()){
   globalThis.location={hash,replace:url=>destinations.push(url)};
   await import(${JSON.stringify(entry)}+'?entry-case='+index);
  }
  console.log(JSON.stringify(destinations));
 `;
 const result=spawnSync(process.execPath,['--input-type=module','-e',script],{encoding:'utf8',timeout:10000});
 assert.equal(result.status,0,result.stderr);
 return JSON.parse(result.stdout);
}

test('a clean or unknown demo entry opens Flower Lab without transport or saved-state access',()=>{
 const hashes=['','#','#unknown','#https://elsewhere.example/run'];
 assert.deepEqual(entryDestinations(hashes),hashes.map(()=>'/flower-lab'));
});
test('explicit legacy Tomato demo hashes keep their own native and evidence destinations',()=>{
 assert.deepEqual(entryDestinations(['#tomato','#tomato-evidence']),['/demo-presenter/#tomato','/demo-presenter/#tomato-evidence']);
});
test('explicit Flowers scene and tool links retain their original local destinations',()=>{
 assert.deepEqual(entryDestinations(['#lab','#anatomy','#flowers','#branches','#study','#mixer','#paint','#reel','#compare']),[
  '/workshop#bench','/workshop#anatomy','/demo-presenter/#flowers','/demo-presenter/#branches','/demo-presenter/#study','/demo-mixer.html#mixer','/workshop#paint','/workshop#reel','/workshop#compare'
 ]);
});
test('the no-script entry identifies Flower Lab and links directly to the full-page lab',()=>{
 const html=readFileSync(new URL('./demo.html',import.meta.url),'utf8');
 assert.match(html,/<title>LeafLab · Flower Lab<\/title>/);
 assert.match(html,/<h1>Opening Flowers\.<\/h1>/);
 assert.match(html,/<a href="\/flower-lab">Open Flower Lab/);
 assert.doesNotMatch(html,/Tomato|<iframe\b/);
});
