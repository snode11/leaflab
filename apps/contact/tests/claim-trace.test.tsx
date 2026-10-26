import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import type {ExperimentResult} from '../src/experiment-studio/session';
import {ResultPresentationStore} from '../src/result-effects/presentation';
import {VisualEffectCoordinator} from '../src/result-effects/motion';
import * as capture from '../src/claim-test/input-inspector-motion';
import * as crop from '../src/claim-test/crop-correspondence';

const retained=JSON.parse(readFileSync(new URL('../../../outputs/experiment_studio/20261024/native-session.raw.json',import.meta.url),'utf8'));
const result:ExperimentResult=retained.attempts.find((a:any)=>a.result.request_id==='f97ee48bd89d43b99207f4c224ce5fa8').result;
const uri=(image:{mime:string;data_base64:string})=>'data:'+image.mime+';base64,'+image.data_base64;
class Events{
 listeners=new Map<string,Map<(event:any)=>void,any>>();
 addEventListener(type:string,listener:(event:any)=>void,options?:any){if(!this.listeners.has(type))this.listeners.set(type,new Map());this.listeners.get(type)!.set(listener,options);}
 removeEventListener(type:string,listener:(event:any)=>void){this.listeners.get(type)?.delete(listener);}
 fire(type:string,event:any={isTrusted:true}){for(const [listener] of [...this.listeners.get(type)||[]])listener(event);}
 count(){return [...this.listeners.values()].reduce((sum,listeners)=>sum+listeners.size,0);}
}
/** Small DOM/WAAPI doubles, not a browser or a replacement scientific source. */
function scene(){
 const doc=Object.assign(new Events(),{hidden:false,defaultView:null as any}),win=new Events() as any;
 const media=Object.assign(new Events(),{matches:false}),shell={getAttribute(){return reduced?'true':'false';}};
 let reduced=false,observer:(()=>void)|undefined;const ghosts=new Set<any>(),plays:any[]=[],attributes=new Map<string,string>();
 win.matchMedia=()=>media;win.MutationObserver=class{constructor(callback:()=>void){observer=callback;}observe(){}disconnect(){observer=undefined;}};doc.defaultView=win;
 const image=(src:string,width:number,height:number,left=10,top=20)=>Object.assign(new Events(),{
  src,complete:true,naturalWidth:width,naturalHeight:height,style:{opacity:'1',transform:'none'},
  animate(){assert.fail('the real destination pixels must never animate');},
  getAttribute(name:string){return name==='src'?this.src:null;},getBoundingClientRect(){return {left,top,width,height};},
  cloneNode(){
   let finish!:()=>void,reject!:(error:Error)=>void;const finished=new Promise<void>((resolve,no)=>{finish=resolve;reject=no;});
   const ghost=Object.assign(new Events(),{src:this.src,alt:'',className:'',style:{} as any,attributes:new Map<string,string>(),
    setAttribute(name:string,value:string){this.attributes.set(name,value);},remove(){ghosts.delete(this);},
    animate(frames:any,options:any){const record={ghost:this,frames,options,finish,cancelled:false};plays.push(record);return {finished,cancel(){record.cancelled=true;reject(new Error('decorative cancellation'));}};}});
   return ghost;
  }
 });
 const source=image(uri(result.input),260,220),target=image(uri(result.demo_result.views[8]),224,224,450,60),original=image('/saved-original.jpg',828,500);
 const thumbnails=result.demo_result.views.map(view=>image(uri(view),224,224));
 const root={ownerDocument:doc,closest(){return shell;},getBoundingClientRect(){return {left:0,top:0,width:800,height:500};},
  setAttribute(name:string,value:string){attributes.set(name,value);},append(ghost:any){ghosts.add(ghost);},
  querySelector(selector:string){if(selector==='.saved-returned-plane>img')return source;if(selector==='.mii-tile-mount>img')return target;
   if(selector==='.saved-original-plane>img')return original;if(selector==='.saved-crop-mount>img')return source;
   const index=selector.match(/data-view-index="(\d+)"/);return index?thumbnails[Number(index[1])]:null;}};
 return {root:root as unknown as HTMLElement,doc,win,media,source,target,original,thumbnails,ghosts,plays,attributes,
  reduce(){reduced=true;observer?.();},store:new ResultPresentationStore(),engine:new VisualEffectCoordinator()};
}
const begin=(s:ReturnType<typeof scene>,index=8,replay=1)=>(capture as any).beginCaptureTrace(s.root,result,index,replay,s.store,s.engine) as ()=>void;

/** Browser DOMRect metrics are readable accessors, not enumerable own fields. */
function browserRect(left:number,top:number,width:number,height:number):DOMRect{
 const values={x:left,y:top,left,top,width,height,right:left+width,bottom:top+height};
 const descriptors=Object.fromEntries(Object.entries(values).map(([key,value])=>[key,{get:()=>value}]));
 return Object.create(Object.defineProperties({},descriptors));
}

test('the real selected capture has no generic panel slide or destination clip entrance',()=>{
 const component=readFileSync(new URL('../src/claim-test/ModelInputInspector.tsx',import.meta.url),'utf8');
 const css=readFileSync(new URL('../src/claim-test/model-input-inspector.css',import.meta.url),'utf8');
 assert.doesNotMatch(component,/tileRef|useBoundVisual[^;]*'panel'/);
 assert.doesNotMatch(css,/mii-tile-reveal|clip-path/);
 assert.doesNotMatch(component,/key=\{view\.id\+':\'\+replay\}/,'replay must not remount or reveal the destination');
});

test('capture intent requires exact, already-ready source and desired captured bytes at action time',()=>{
 const s=scene(),ready=(capture as any).captureTraceReady;
 assert.equal(typeof ready,'function');assert.equal(ready(s.root,result,8,'select'),true);
 s.thumbnails[8].complete=false;assert.equal(ready(s.root,result,8,'select'),false);
 s.thumbnails[8].complete=true;s.thumbnails[8].naturalHeight=0;assert.equal(ready(s.root,result,8,'select'),false);
 s.thumbnails[8].naturalHeight=224;s.thumbnails[8].src=uri(result.demo_result.views[9]);assert.equal(ready(s.root,result,8,'select'),false);
 s.thumbnails[8].src=uri(result.demo_result.views[8]);s.source.src='wrong-source';assert.equal(ready(s.root,result,8,'select'),false);
 s.source.src=uri(result.input);s.thumbnails[8].complete=false;
 assert.equal(ready(s.root,result,8,'replay'),true,'explicit Trace may use the ready exact selected image, not a failed thumbnail');
});

test('one authentic capture copy travels <=280ms, never animates the destination, and is removed at completion',async()=>{
 const s=scene(),before=JSON.stringify(result),style={...s.target.style};const cancel=begin(s);
 assert.equal(s.ghosts.size,1);assert.equal(s.plays.length,1);
 const play=s.plays[0];assert.equal(play.ghost.src,uri(result.demo_result.views[8]));
 assert.equal(play.ghost.attributes.get('aria-hidden'),'true');assert.equal(play.ghost.style.pointerEvents,'none');
 assert.ok(play.options.duration>0&&play.options.duration<=280);assert.deepEqual(s.target.style,style);
 play.finish();await new Promise(resolve=>setImmediate(resolve));assert.equal(s.ghosts.size,0);assert.equal(s.doc.count()+s.win.count()+s.media.count(),0);
 assert.equal(JSON.stringify(result),before);cancel();
});

test('capture trace materializes prototype-backed DOMRect metrics into the clone geometry',()=>{
 const s=scene(),before=JSON.stringify(result),style={...s.target.style};
 const root=browserRect(100,160,1200,600),source=browserRect(606,209,130,110),target=browserRect(995,210,120,120);
 for(const rect of [root,source,target])assert.deepEqual(Object.keys(rect),[]);
 s.root.getBoundingClientRect=()=>root;s.source.getBoundingClientRect=()=>source;s.target.getBoundingClientRect=()=>target;
 const cancel=begin(s);
 try{
  assert.equal(s.ghosts.size,1);const play=s.plays[0],css=play.ghost.style;
  assert.deepEqual({left:css.left,top:css.top,width:css.width,height:css.height},{left:'895px',top:'50px',width:'120px',height:'120px'});
  assert.equal(play.frames[0].transform,`translate(-356.5px, 54px) scale(${65/120}, ${55/120})`);
  assert.equal(play.frames[1].transform,'translate(0,0) scale(1,1)');assert.equal(play.options.duration,240);
  assert.equal(play.ghost.src,uri(result.demo_result.views[8]));assert.deepEqual(s.target.style,style);assert.equal(JSON.stringify(result),before);
 }finally{cancel();}
});

test('crop trace already materializes prototype-backed DOMRect metrics without a crop-path change',()=>{
 const s=scene();s.root.getBoundingClientRect=()=>browserRect(100,160,1200,600);
 s.original.getBoundingClientRect=()=>browserRect(106,209,414,250);s.source.getBoundingClientRect=()=>browserRect(606,209,130,110);
 const cancel=crop.beginRecordedCropTrace(s.root,result,result.original.sha256,1,s.store,s.engine);
 try{
  assert.equal(s.ghosts.size,1);const play=s.plays[0],css=play.ghost.style;
  assert.deepEqual({left:css.left,top:css.top,width:css.width,height:css.height},{left:'506px',top:'49px',width:'130px',height:'110px'});
  assert.equal(play.frames[0].transform,'translate(-410px, 90px) scale(1, 1)');assert.equal(play.options.duration,240);
 }finally{cancel();}
});

test('not-ready and failed images settle statically without image-load listeners or delayed playback',()=>{
 const s=scene();s.target.complete=false;const cancel=begin(s);assert.equal(s.plays.length,0);
 s.target.complete=true;s.target.fire('load');s.source.fire('load');assert.equal(s.plays.length,0);
 assert.equal(s.target.count()+s.source.count(),0);cancel();
});

test('trace identity binds request, input, checkpoint, selected view and RGB, with idempotent replay',()=>{
 const binding=(capture as any).captureTraceBinding;assert.equal(typeof binding,'function');
 const base=binding(result,8);assert.equal(base,binding(result,8));assert.notEqual(base,binding(result,9));
 for(const changed of [{...result,request_id:'f'.repeat(32)},{...result,input:{...result.input,sha256:'f'.repeat(64)}},
  {...result,demo_result:{...result.demo_result,model:{...result.demo_result.model,checkpoint_sha256:'f'.repeat(64)}}},
  {...result,demo_result:{...result.demo_result,views:result.demo_result.views.map(view=>view.index===8?{...view,rgb_sha256:'f'.repeat(64)}:view)}}])assert.notEqual(base,binding(changed,8));
 const s=scene(),cancel=begin(s);cancel();begin(s);assert.equal(s.plays.length,1,'same consumed replay is not replayed on return');
 begin(s,8,2)();assert.equal(s.plays.length,2,'an explicit new replay remains available');
});

for(const intent of ['wheel','touchmove','pointerdown','click','keydown'])test('subsequent trusted '+intent+' cancels, with capture-phase listeners that do not catch the initiating action on bubble',()=>{
 const s=scene(),cancel=begin(s);assert.equal(s.ghosts.size,1);
 const registrations=s.doc.listeners.get(intent);assert.ok(registrations?.size);
 for(const options of registrations!.values())assert.equal(options===true||options.capture===true,true);
 s.doc.fire(intent,{isTrusted:false});assert.equal(s.ghosts.size,1,'synthetic events do not replace user intent');
 s.doc.fire(intent,{isTrusted:true});assert.equal(s.ghosts.size,0);assert.equal(s.plays[0].cancelled,true);cancel();
});

for(const state of ['hidden','resize','system-reduced','local-reduced'])test('trace cancels cleanly on '+state,()=>{
 const s=scene(),cancel=begin(s);
 if(state==='hidden'){s.doc.hidden=true;s.doc.fire('visibilitychange');}
 else if(state==='resize')s.win.fire('resize');
 else if(state==='system-reduced'){s.media.matches=true;s.media.fire('change');}
 else s.reduce();
 assert.equal(s.ghosts.size,0);assert.equal(s.plays[0].cancelled,true);assert.equal(s.doc.count()+s.win.count()+s.media.count(),0);cancel();
});

test('rapid 8→9→2 leaves one current copy; obsolete cleanup/completion cannot erase the latest trace',async()=>{
 const s=scene(),first=begin(s);s.target.src=uri(result.demo_result.views[9]);const second=begin(s,9,2);
 assert.equal(s.ghosts.size,1);assert.equal(s.plays[0].cancelled,true);
 s.target.src=uri(result.demo_result.views[2]);const last=begin(s,2,3);assert.equal(s.ghosts.size,1);
 first();second();s.plays[0].finish();s.plays[1].finish();await new Promise(resolve=>setImmediate(resolve));
 assert.equal(s.ghosts.size,1);assert.equal(s.plays[2].cancelled,false);assert.equal(s.attributes.get('data-capture-flight'),'moving');
 last();assert.equal(s.ghosts.size,0);
});

test('crop trace keeps letterboxed real pixels and never queues a load-triggered crop/capture double journey',async()=>{
 const s=scene(),start=(crop as any).beginRecordedCropTrace;assert.equal(typeof start,'function');
 const cancel=start(s.root,result,result.original.sha256,1,s.store,s.engine);
 assert.equal(s.plays.length,1);assert.equal(s.plays[0].ghost.src,uri(result.input));assert.ok(s.plays[0].options.duration<=280);cancel();
 const late=scene();late.source.complete=false;const stop=start(late.root,result,result.original.sha256,1,late.store,late.engine);
 late.source.complete=true;late.source.fire('load');assert.equal(late.plays.length,0);stop();
 const code=readFileSync(new URL('../src/claim-test/crop-correspondence.ts',import.meta.url),'utf8');
 assert.doesNotMatch(code,/addEventListener\(['"]load|setTimeout|requestAnimationFrame/);
});

test('both local hooks consume only a prepared action; initial mount and exact return have no trace intent',()=>{
 for(const file of ['input-inspector-motion.ts','crop-correspondence.ts']){
  const code=readFileSync(new URL('../src/claim-test/'+file,import.meta.url),'utf8');
  assert.match(code,/pending=useRef<[^;]*\(undefined\)/);assert.match(code,/pending\.current=undefined/);
  assert.match(code,/intent\.binding!==/);assert.doesNotMatch(code,/addEventListener\(['"]load/);
 }
});

test('existing Trace frames opt in without extra chrome, with distinct committed/hover/focus finish',()=>{
 for(const file of ['ModelInputInspector.tsx','CropComparisonBench.tsx'])assert.match(readFileSync(new URL('../src/claim-test/'+file,import.meta.url),'utf8'),/data-polish-instrument="trace"/);
 const css=readFileSync(new URL('../src/claim-test/model-input-inspector.css',import.meta.url),'utf8');
 assert.match(css,/\.model-input-instrument\[data-polish-instrument=trace\]\{position:relative\}/,'the instrument now owns the ghost and must be its measured containing block');
 assert.match(css,/var\(--polish-selection-surface/);assert.match(css,/var\(--polish-selection-edge/);assert.match(css,/var\(--polish-preview-edge/);
 assert.match(css,/button:focus-visible\{outline:3px solid var\(--oxide\)/);
 assert.match(css,/\.mii-location:focus-visible\{[^}]*#faf9f4[^}]*#142c29/);
});

for(const failed of ['source','target','ghost'] as const)test('midflight exact '+failed+' image error cancels its copy immediately and removes failure listeners',async()=>{
 const s=scene(),cancel=begin(s),ghost=s.plays[0].ghost;
 const image=failed==='ghost'?ghost:s[failed];assert.equal(s.ghosts.size,1);
 image.fire('error',{isTrusted:false}); // Controlled fault injection must also settle safely.
 assert.equal(s.ghosts.size,0);assert.equal(s.attributes.get('data-capture-flight'),'settled');assert.equal(s.plays[0].cancelled,true);
 assert.equal(s.source.count()+s.target.count()+ghost.count()+s.doc.count()+s.win.count()+s.media.count(),0);
 image.fire('load');await Promise.resolve();assert.equal(s.plays.length,1,'a late load never replays the cancelled trace');cancel();
});

test('unrelated thumbnail error does not cancel a trace; obsolete exact-image failure callback cannot cancel a newer ticket',()=>{
 const s=scene(),cancel=begin(s);s.thumbnails[5].fire('error');assert.equal(s.ghosts.size,1);
 const stale=[...s.target.listeners.get('error')?.keys()||[]][0];assert.equal(typeof stale,'function');
 s.target.src=uri(result.demo_result.views[9]);const next=begin(s,9,2);
 stale({isTrusted:false});assert.equal(s.ghosts.size,1);assert.equal(s.attributes.get('data-capture-flight'),'moving');assert.equal(s.plays[1].cancelled,false);
 cancel();next();assert.equal(s.ghosts.size,0);
});

test('returned-input identity rail is outset of caption glyphs without changing the figure box or image',()=>{
 const css=readFileSync(new URL('../src/claim-test/saved-trial.css',import.meta.url),'utf8');
 const rule=css.match(/\.saved-crop-instrument\[data-polish-instrument=trace\] \.saved-crop-returned\{([^}]*)\}/)?.[1];assert.ok(rule);
 assert.match(rule,/box-shadow:-3px 0 var\(--polish-selection-edge/);
 assert.doesNotMatch(rule,/inset 3px|padding|margin|width|height|transform|opacity|background/);
});
