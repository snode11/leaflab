import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import type {ExperimentResult} from '../src/experiment-studio/session';
import {VisualEffectCoordinator} from '../src/result-effects/motion';
const motion=await import('../src/light-table/microscope-motion');
const raw=JSON.parse(readFileSync(new URL('../../../outputs/experiment_studio/20261024/native-session.raw.json',import.meta.url),'utf8'));
const result:ExperimentResult=raw.attempts.find((row:any)=>row.command==='f97ee48bd89d43b99207f4c224ce5fa8').result;
const baseline:ExperimentResult=raw.attempts.find((row:any)=>row.command==='06e525c774234262be06f360d4ca3fbb').result;
const uri=(image:{mime:string;data_base64:string})=>'data:'+image.mime+';base64,'+image.data_base64;
class Events{
 listeners=new Map<string,Set<(event:any)=>void>>();
 addEventListener(type:string,listener:(event:any)=>void){if(!this.listeners.has(type))this.listeners.set(type,new Set());this.listeners.get(type)!.add(listener);}
 removeEventListener(type:string,listener:(event:any)=>void){this.listeners.get(type)?.delete(listener);}
 fire(type:string,event:any={isTrusted:true}){for(const listener of [...this.listeners.get(type)||[]])listener(event);}
 count(){return [...this.listeners.values()].reduce((count,listeners)=>count+listeners.size,0);}
}
function scene(){
 const media=Object.assign(new Events(),{matches:false}),win=new Events() as any,doc=Object.assign(new Events(),{hidden:false,defaultView:win}),ghosts=new Set<any>(),plays:any[]=[],attrs=new Map<string,string>();
 let observer:(()=>void)|undefined;
 win.matchMedia=()=>media;win.MutationObserver=class{constructor(callback:()=>void){observer=callback;}observe(){}disconnect(){observer=undefined;}};
 function rect(left:number,top:number,width:number,height:number){return Object.create(Object.defineProperties({},Object.fromEntries(Object.entries({left,top,width,height}).map(([name,value])=>[name,{get:()=>value}]))));}
 const image=(src:string,left:number,top:number,width:number,height:number)=>Object.assign(new Events(),{src,complete:true,naturalWidth:224,naturalHeight:224,style:{transform:'none',opacity:'1'},
  getAttribute(name:string){return name==='src'?this.src:null;},getBoundingClientRect(){return rect(left,top,width,height);},
  cloneNode(){let finish!:()=>void,reject!:(error:Error)=>void;const finished=new Promise<void>((resolve,no)=>{finish=resolve;reject=no;});
   const ghost=Object.assign(new Events(),{src:this.src,style:{} as any,alt:'',attrs:new Map<string,string>(),setAttribute(name:string,value:string){this.attrs.set(name,value);},remove(){ghosts.delete(this);},animate(frames:any,options:any){const play={frames,options,finish,cancelled:false,ghost};plays.push(play);return {finished,cancel(){play.cancelled=true;reject(Error('decorative cancellation'));}};}});return ghost;}});
 const original=image(uri(baseline.input),120,130,414,250),dock=image(uri(result.input),580,170,260,220),selected=image(uri(result.demo_result.views[8]),880,420,180,180);
 const captures=result.demo_result.views.map((view,index)=>image(uri(view),130+(index%5)*100,450+Math.floor(index/5)*100,80,80));
 const root={ownerDocument:doc,getAttribute(name:string){return attrs.get(name)??null;},setAttribute(name:string,value:string){attrs.set(name,value);},getBoundingClientRect(){return rect(100,100,1000,700);},append(ghost:any){ghosts.add(ghost);},querySelector(selector:string){if(selector.includes('"original"'))return original;if(selector.includes('"dock"'))return dock;if(selector.includes('"selected"'))return selected;const index=selector.match(/capture-(\d+)/);return index?captures[Number(index[1])]:null;}};
 return {root:root as unknown as HTMLElement,doc,win,media,original,dock,selected,captures,ghosts,plays,attrs,engine:new VisualEffectCoordinator(),reduce(){attrs.set('data-reduce-motion','true');observer?.();}};
}
const start=(s:ReturnType<typeof scene>,kind:'dock'|'unfold'|'capture'|'replay'='replay',reducedMotion=false)=>motion.beginMicroscopeMotion(s.root,baseline,result,{kind,viewIndex:8,capturesOpen:true,reducedMotion},s.engine);

test('crop and ten real capture copies dock/unfold finitely using actual geometry, without animating destination pixels',async()=>{
 const s=scene(),before=JSON.stringify(result),styles=[s.original,s.dock,s.selected,...s.captures].map(image=>({...image.style})),cancel=start(s);
 assert.equal(s.ghosts.size,11);assert.equal(s.plays.length,11);
 const crop=s.plays[0];assert.equal(crop.ghost.src===uri(result.input),true);assert.equal(crop.ghost.attrs.get('aria-hidden'),'true');
 assert.equal(crop.ghost.style.pointerEvents,'none');assert.equal(crop.ghost.style.left,'480px');assert.equal(crop.ghost.style.top,'70px');
 assert.match(crop.frames[0].transform,/translate\(-370px, 50px\) scale\(0\.5, 0\.5\)/);
 assert.equal(crop.frames.at(-1).transform,'translate(0,0) scale(1,1)');
 for(const play of s.plays){assert.ok(play.options.duration>=350);assert.ok(play.options.duration+(play.options.delay??0)<=650);play.finish();}
 await new Promise(resolve=>setImmediate(resolve));assert.equal(s.ghosts.size,0);assert.equal(s.doc.count()+s.win.count()+s.media.count(),0);
 assert.deepEqual([s.original,s.dock,s.selected,...s.captures].map(image=>image.style),styles);assert.equal(JSON.stringify(result),before);cancel();
});

test('exact selected-capture correspondence uses its saved bounds and the admitted input, not a per-tile score',()=>{
 const s=scene(),cancel=start(s,'capture');assert.equal(s.ghosts.size,1);assert.equal(s.plays[0].ghost.src===uri(result.demo_result.views[8]),true);cancel();assert.equal(s.ghosts.size,0);
});

for(const reason of ['explicit-reduced','os-reduced','hidden','unready','substituted'])test('motion settles directly for '+reason+' without deferred image-load playback',()=>{
 const s=scene();if(reason==='os-reduced')s.media.matches=true;if(reason==='hidden')s.doc.hidden=true;if(reason==='unready')s.dock.complete=false;if(reason==='substituted')s.dock.src='not-the-selected-input';
 start(s,'replay',reason==='explicit-reduced');assert.equal(s.plays.length,0);s.dock.complete=true;s.dock.fire('load');assert.equal(s.plays.length,0);
});

for(const reason of ['pointerdown','keydown','wheel','touchmove','click','resize','image-error','preference','os-preference','hidden'])test('active spatial copies cancel cleanly on '+reason,()=>{
 const s=scene(),cancel=start(s);assert.equal(s.ghosts.size,11);
 if(reason==='resize')s.win.fire('resize');else if(reason==='image-error')s.dock.fire('error');else if(reason==='preference')s.reduce();else if(reason==='os-preference'){s.media.matches=true;s.media.fire('change');}else if(reason==='hidden'){s.doc.hidden=true;s.doc.fire('visibilitychange');}else s.doc.fire(reason);
 assert.equal(s.ghosts.size,0);assert.ok(s.plays.every(play=>play.cancelled));assert.equal(s.doc.count()+s.win.count()+s.media.count(),0);cancel();
});

test('replacement and unmount cleanup cannot let an obsolete completion erase a newer source-bound trace',async()=>{
 const s=scene(),first=start(s),old=s.plays[0];const second=start(s,'capture');assert.equal(s.ghosts.size,1);first();old.finish();await new Promise(resolve=>setImmediate(resolve));assert.equal(s.ghosts.size,1);second();assert.equal(s.ghosts.size,0);
});
