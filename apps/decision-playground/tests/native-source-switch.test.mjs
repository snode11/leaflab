import test from 'node:test';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8');
test('changing a visible page source closes the stale tool first and reopens only verified pixels',async()=>{
 const code=source.slice(source.indexOf('async function choose('),source.indexOf('\nasync function loadLibrary'));
 for(const failure of [false,true])for(const picking of [false,true]){
  const calls=[],nodes=new Map(),node=id=>{if(!nodes.has(id))nodes.set(id,{style:{setProperty(){}},removeAttribute(){},async decode(){},textContent:''});return nodes.get(id);};
  const image={id:'flowers-4',title:'Second photograph',image:{width:600,height:400},origin:{kind:'reviewed'}},state={server:{cases:[image]},generation:0,sourceGeneration:0,photo:{dispose(){}},picking,busy:false,pending:null};
  const load=async()=>{calls.push('load');if(failure)throw Error('Generated unreadable image');return {url:'/verified',dispose(){}};};
  const choose=new Function('state','$','activeTool','closePageTools','loadSourcePhoto','names','renderSources','renderResultContext','updateActions','referenceText','originText','rectangle','renderBounds','say','switchLab','comparison',code+';return choose;')(state,node,()=> 'paint',()=>{calls.push('close');return true;},load,()=>[],()=>{},()=>{},()=>{},()=>'',()=>'',()=>[1,1,80,80],()=>{},()=>{},async tool=>calls.push('open:'+tool),{getMode:()=>null});
  await choose('flowers-4');assert.deepEqual(calls,failure||picking?['close','load']:['close','load','open:paint']);assert.equal(state.sourceLoading,false);if(failure)assert.equal(state.photo,null);
 }
});
test('registering a photo returns to the same tool only after the new exact source is verified',async()=>{
 const code=source.slice(source.indexOf('async function registerSource('),source.indexOf('\nasync function browseLibrary'));
 for(const verified of [false,true]){
  const calls=[],photo={id:'library-4',image:{sha256:'b'.repeat(64)}},state={server:{cases:[]},sourceGeneration:0,photo:null},inspection={open:false,classList:{contains:()=>false}};
  const register=new Function('state','$','activeTool','updateActions','checkedSource','api','names','mergeSource','choose','say','switchLab','comparison','stashPageTools',code+';return registerSource;')(state,s=>s==='#inspection'?inspection:{textContent:''},()=> 'tiles',()=>{},value=>value,async()=>photo,()=>[],(rows,value)=>[...rows,value],async id=>{calls.push('choose:'+id);state.caseId=id;if(verified)state.photo={sha256:photo.image.sha256};},()=>{},async tool=>calls.push('open:'+tool),{getMode:()=>null},()=>true);
  await register({library_id:'library-4'});assert.deepEqual(calls,verified?['choose:library-4','open:tiles']:['choose:library-4']);assert.equal(state.picking,false);
 }
});
test('a refused draft save stops departure before closing or replacing its source',()=>{
 const start=source.indexOf('function stashPageTools('),end=source.indexOf('\nconst labels=',start);
 assert.ok(start>=0,'the source owner must guard every tool departure');
 const code=source.slice(start,end),calls=[];
 const controller=name=>({stash(){calls.push('stash:'+name);return name==='tiles'?{ok:false,reason:'Full cache; keep this source.'}:{ok:true};},close(){calls.push('close:'+name);}});
 const close=new Function('painting','experiments','reel','tiling','comparison','say','remember',code+';return closePageTools;')(controller('paint'),controller('experiments'),controller('reel'),controller('tiles'),controller('compare'),message=>calls.push(message),()=>calls.push('remember'));
 assert.equal(close(),false);assert.equal(calls.some(c=>c.startsWith('close:')),false);assert.ok(calls.includes('Full cache; keep this source.'));
});
test('bootstrap, source and page departures and exports include source-bound display sessions',()=>{
 assert.match(source,/toolSessions: \[\]|toolSessions:\[\]/);
 assert.match(source,/restoreToolSessions\(saved\?\.toolSessions,state\.server\.cases,saved\|\|\{\}\)/);
 assert.match(source,/if\(!closePageTools\(\)\)/);
 assert.match(source,/payload\.tool_sessions=state\.toolSessions/);
 const registration=source.slice(source.indexOf('async function registerSource('),source.indexOf('\nasync function browseLibrary'));
 assert.ok(registration.indexOf('stashPageTools()')<registration.indexOf("api('/workshop/sources'"));
 const leaving=source.slice(source.indexOf('async beforeLeave()'));
 assert.match(leaving,/if\(!stashPageTools\(\)\)throw/);
});
