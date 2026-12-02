import test from 'node:test';
import assert from 'node:assert/strict';
import * as navigation from '../workshop-navigation.mjs';
import {emptyMask,stroke,paintSnapshot} from '../workshop-paint-model.mjs';
import {tileSnapshot,SCATTER} from '../workshop-tiles-model.mjs';
import {reelSnapshot,comparisonSnapshot} from '../workshop-reel-model.mjs';
import {sessionSnapshot} from '../workshop-model.mjs';

const source=(id,hash='a')=>({id,image:{sha256:hash.repeat(64),width:500,height:400}});
const a=source('source-a'),b=source('source-b','b');
const fields={paint:'paintDraft',tiles:'tileDraft',reel:'reelSession',compare:'comparisonSession'};
function snapshots(s){return {
 paint:paintSnapshot(s,stroke(emptyMask(),[20,30],[110,80],12),'paint_hide',48),
 tiles:tileSnapshot(s,SCATTER),
 reel:reelSnapshot(s,'1'.repeat(32),7),
 compare:comparisonSnapshot(s,{selected:'1'.repeat(32),classId:7,bounds:[10,20,200,240],mode:'branches',alpha:.3,rack:['1'.repeat(32)],editing:true,referenceId:'2'.repeat(32),layout:'overlay'})
};}
test('all four tool sessions survive A to B to A with every display control intact',()=>{
 assert.equal(typeof navigation.rememberToolSession,'function');
 let cache=[];for(const s of [a,b])for(const [tool,value]of Object.entries(snapshots(s)))cache=navigation.rememberToolSession(cache,tool,s,value);
 assert.equal(cache.length,8);
 for(const [tool,value]of Object.entries(snapshots(a)))assert.deepEqual(navigation.recallToolSession(cache,tool,a),value);
 const copy=navigation.recallToolSession(cache,'compare',a);copy.bounds[0]=99;assert.equal(navigation.recallToolSession(cache,'compare',a).bounds[0],10);
});
test('tool caches refuse another hash, dimensions or tool instead of borrowing the old draft',()=>{
 assert.equal(typeof navigation.rememberToolSession,'function');const cache=navigation.rememberToolSession([], 'paint',a,snapshots(a).paint);
 assert.equal(navigation.recallToolSession(cache,'paint',source(a.id,'c')),null);
 assert.equal(navigation.recallToolSession(cache,'paint',{...a,image:{...a.image,width:600}}),null);
 assert.equal(navigation.recallToolSession(cache,'tiles',a),null);
 assert.throws(()=>navigation.rememberToolSession(cache,'paint',b,snapshots(a).paint),/source|photograph|session/i);
});
test('legacy single fields migrate before a different source can overwrite them',()=>{
 assert.equal(typeof navigation.restoreToolSessions,'function');const legacy=Object.fromEntries(Object.entries(snapshots(a)).map(([tool,value])=>[fields[tool],value]));
 const cache=navigation.restoreToolSessions([], [a,b],legacy);assert.equal(cache.length,4);
 for(const [tool,value]of Object.entries(snapshots(a)))assert.deepEqual(navigation.recallToolSession(cache,tool,a),value);
 assert.deepEqual(navigation.restoreToolSessions(cache,[source(a.id,'c')]),[]);
});
test('128 deterministic slots never evict an existing draft and still permit an existing slot update',()=>{
 assert.equal(navigation.TOOL_SESSION_LIMIT,128);let cache=[];
 for(let i=0;i<128;i++){const s=source('source-'+i);cache=navigation.rememberToolSession(cache,'tiles',s,tileSnapshot(s,SCATTER));}
 const before=JSON.stringify(cache),extra=source('one-more');assert.throws(()=>navigation.rememberToolSession(cache,'tiles',extra,tileSnapshot(extra,SCATTER)),/full|128|capacity/i);assert.equal(JSON.stringify(cache),before);
 const first=source('source-0');cache=navigation.rememberToolSession(cache,'tiles',first,tileSnapshot(first,[0,1,2,3,4,5,6,7,8]));assert.equal(cache.length,128);assert.equal(cache[0].source.id,first.id);
});
test('a refused stash reports failure without replacing old cache or legacy state',()=>{
 assert.equal(typeof navigation.stashToolSession,'function');const invalid={tool:'tiles',source:a,session:{...snapshots(a).tiles,result:{models:{}}}},state={toolSessions:[],server:{cases:[a,b]},tileDraft:snapshots(a).tiles};
 assert.deepEqual(navigation.restoreToolSessions([invalid],[a]),[]);
 let cache=[];for(let i=0;i<128;i++){const s=source('full-'+i);cache=navigation.rememberToolSession(cache,'tiles',s,tileSnapshot(s,SCATTER));}
 state.toolSessions=cache;state.server.cases.push(...cache.map(e=>e.source));const before=sessionSnapshot(state),status=navigation.stashToolSession(state,'tiles',b,snapshots(b).tiles);
 assert.equal(status.ok,false);assert.match(status.reason,/full|128|capacity/i);assert.deepEqual(state.toolSessions,before.toolSessions);assert.deepEqual(state.tileDraft,before.tileDraft);
});
test('the serialized cache is bounded, display-only and deep-copied with the session',()=>{
 assert.equal(typeof navigation.rememberToolSession,'function');let cache=[];for(const [tool,value]of Object.entries(snapshots(a)))cache=navigation.rememberToolSession(cache,tool,a,value);
 const state={hydrating:false,toolSessions:cache},snapshot=sessionSnapshot(state);assert.deepEqual(snapshot.toolSessions,cache);snapshot.toolSessions[0].source.id='changed';assert.equal(state.toolSessions[0].source.id,a.id);
 assert.ok(JSON.stringify(cache).length<navigation.TOOL_SESSION_BYTES);assert.doesNotMatch(JSON.stringify(cache),/probabilities|data_base64|models|checkpoint|result/);
 assert.throws(()=>navigation.rememberToolSession(cache,'paint',a,{...snapshots(a).paint,result:{models:{}}}),/session|snapshot|display/i);
});

async function withController(tool,run){
 const savedGlobals=new Map(),nodes=new Map(),events=new Map(),modes=['paint_keep','paint_hide'],tileNodes=[];
 const get=id=>{id=id.replace(/^#/,'');if(!nodes.has(id))nodes.set(id,{id,hidden:false,disabled:false,value:'',dataset:{},style:{setProperty(){}},classList:{toggle(){},add(){},remove(){}},setAttribute(){},removeAttribute(){},focus(){},scrollIntoView(){},animate(){},decode:async()=>{},getContext:()=>({drawImage(){}}),querySelector:s=>s==='canvas'?get(id+'-canvas'):get(s),querySelectorAll:s=>s==='[data-origin]'?tileNodes:[],closest:()=>get('run-row')});return nodes.get(id);};
 const paintModes=modes.map(kind=>{const n=get(kind);n.dataset.paintKind=kind;return n;});
 for(let i=0;i<9;i++){const n=get('tile-'+i);n.dataset={origin:String(i),tileSlot:String(i)};tileNodes.push(n);}
 const root={open:false,dataset:{},style:{setProperty(){}},setAttribute(){},querySelector:s=>s.startsWith('.reel-filmstrip')?null:get(s),querySelectorAll:s=>s==='[data-paint-kind]'?paintModes:s==='[data-origin]'?tileNodes:[],addEventListener(type,fn){if(!events.has(type))events.set(type,[]);events.get(type).push(fn);},showModal(){this.open=true;},close(){this.open=false;for(const fn of events.get('close')||[])fn();}};
 const globals={document:{querySelector:s=>['#paint-lab','#tile-lab','#response-reel','#model-duel'].includes(s)?root:get(s),addEventListener(){}},requestAnimationFrame:()=>1,cancelAnimationFrame(){},matchMedia:()=>({matches:true})};for(const [key,value]of Object.entries(globals)){savedGlobals.set(key,Object.getOwnPropertyDescriptor(globalThis,key));globalThis[key]=value;}
 const records=new Map(),vec=[.8,.2,...Array(100).fill(0)];for(const [j,s]of [a,b].entries())for(let i=0;i<2;i++){const id=String(j*2+i+1).repeat(32);records.set(id,{id,status:'completed',request:{case_id:s.id,kind:i?'cover':'control',bounds:i?[10,20,200,240]:null},source_sha256:s.image.sha256,dimensions:[500,400],result:{models:Object.fromEntries(['A','B'].map((arm,k)=>[arm,{model:{checkpoint_sha256:(k?'d':'c').repeat(64)},prediction:{class_id:0,probabilities:vec},branches:{overview_probabilities:vec,detail_probabilities:vec}}]))}});}
 const rowA=[...records.values()][1],controlA=[...records.values()][0],initial=snapshots(a);initial.reel=reelSnapshot(a,rowA.id,7);initial.compare=comparisonSnapshot(a,{...initial.compare,selected:rowA.id,referenceId:controlA.id,rack:[rowA.id]});
 const state={server:{cases:[a,b],rows:[...records.values()],remaining:0,ready:{ready:false}},records,photo:{sha256:a.image.sha256},bounds:[10,20,200,240],selected:rowA.id,...Object.fromEntries(Object.entries(initial).map(([t,value])=>[fields[t],value]))};let current=a;const errors=[],options={state,current:()=>current,names:()=>Array.from({length:102},(_,i)=>'Class '+i),photo:()=>({src:'unit:photo'}),remember(){},say:message=>errors.push(message),show:r=>state.selected=r.id,inspect(){},execute:async()=>{throw Error('Unexpected native call');},recover:async()=>{},run:async()=>{throw Error('Unexpected native call');},openTool(){},restoreTrial(){}};
 try{const module=await import(tool==='paint'?'../workshop-paint.mjs':tool==='tiles'?'../workshop-tiles.mjs':'../workshop-reel.mjs'),factory=module[{paint:'connectPaint',tiles:'connectTiles',reel:'connectReel',compare:'connectComparison'}[tool]],app=factory(options);await run({app,state,get,root,initial,errors,setSource(s){current=s;state.photo={sha256:s.image.sha256};state.selected=[...records.values()].find(r=>r.request.case_id===s.id&&r.request.kind==='cover')?.id;}});app.close();for(let i=0;i<4;i++)await Promise.resolve();}
 finally{for(const [key,descriptor]of savedGlobals){if(descriptor)Object.defineProperty(globalThis,key,descriptor);else delete globalThis[key];}}
}
for(const tool of Object.keys(fields))test(`${tool} controller preserves its exact A session through opening B and returning to A`,async()=>withController(tool,async f=>{
 f.app.open();const original=structuredClone(f.state[fields[tool]]);assert.equal(JSON.stringify(original)===JSON.stringify(f.initial[tool]),true,'Initial exact legacy session restores');f.app.close();f.setSource(b);f.app.open();assert.equal(f.state[fields[tool]].case_id,b.id);f.app.close();f.setSource(a);f.app.open();assert.equal(JSON.stringify(f.state[fields[tool]])===JSON.stringify(original),true,'Source A display session is unchanged');assert.equal(typeof f.app.stash,'function');assert.deepEqual(f.app.stash(),{ok:true});
}));
for(const tool of Object.keys(fields))test(`${tool} refuses a new full-cache slot without opening or discarding the previous draft`,async()=>withController(tool,async f=>{
 f.app.open();f.app.close();let cache=f.state.toolSessions;
 for(let i=cache.length;i<128;i++){const s=source('capacity-'+i);cache=navigation.rememberToolSession(cache,'tiles',s,tileSnapshot(s,SCATTER));}
 f.state.toolSessions=cache;const original=JSON.stringify(f.state[fields[tool]]),before=JSON.stringify(cache);f.setSource(b);const status=f.app.open();assert.equal(status.ok,false);assert.match(status.reason,/128|full/i);assert.equal(f.root.open,false);assert.equal(JSON.stringify(f.state[fields[tool]]),original);assert.equal(JSON.stringify(f.state.toolSessions),before);assert.ok(f.errors.some(text=>/full/.test(text))||/full/.test(f.get('status').textContent));
}));
