/** Bounded, reference-only display choices. No result, input bytes or job owner. */
export type ResultPresentationState=Readonly<{
 version:number;reveals:Readonly<Record<string,boolean>>;inputs:Readonly<Record<string,number>>;
 classes:Readonly<Record<string,number>>;panels:Readonly<Record<string,boolean>>;
 references:Readonly<Record<string,string>>;replays:Readonly<Record<string,number>>;
}>;
type Field=Exclude<keyof ResultPresentationState,'version'>;
const LIMIT=64;
function key(value:unknown):value is string{return typeof value==='string'&&value.length>0&&value.length<=512&&!/[\u0000-\u001f\u007f]/.test(value)&&!['__proto__','constructor','prototype'].includes(value);}
function empty(version=0):ResultPresentationState{return Object.freeze({version,reveals:Object.freeze({}),inputs:Object.freeze({}),classes:Object.freeze({}),panels:Object.freeze({}),references:Object.freeze({}),replays:Object.freeze({})});}

export class ResultPresentationStore{
 private value=empty();private listeners=new Set<()=>void>();private motions=new Map<string,number>();
 getSnapshot=()=>this.value;
 subscribe=(listener:()=>void)=>{this.listeners.add(listener);return()=>{this.listeners.delete(listener);};};
 private write(field:Field,id:string,value:boolean|number|string){
  if(!key(id))return false;
  const previous=this.value[field];
  if(Object.keys(previous).at(-1)===id&&previous[id]===value)return true;
  const entries:Array<[string,boolean|number|string]>=Object.entries(previous).filter(([k])=>k!==id);entries.push([id,value]);
  const next=Object.freeze(Object.fromEntries(entries.slice(-LIMIT)));
  this.value=Object.freeze({...this.value,[field]:next,version:this.value.version+1});
  for(const listener of this.listeners)listener();return true;
 }
 setReveal(id:string,revealed:boolean){return typeof revealed==='boolean'&&this.write('reveals',id,revealed);}
 selectInput(command:string,index:number){return /^[a-f0-9]{32}$/.test(command)&&Number.isInteger(index)&&index>=0&&index<10&&this.write('inputs',command,index);}
 selectClass(binding:string,index:number){return Number.isInteger(index)&&index>=0&&index<3&&this.write('classes',binding,index);}
 setPanel(binding:string,panel:string,open:boolean){return key(binding)&&typeof panel==='string'&&/^[a-z0-9-]{1,64}$/.test(panel)&&typeof open==='boolean'&&this.write('panels',binding+'::'+panel,open);}
 isPanelOpen(binding:string,panel:string){return this.value.panels[binding+'::'+panel]===true;}
 selectReference(binding:string,id:string){return key(id)&&this.write('references',binding,id);}
 replay(binding:string){const next=(this.value.replays[binding]||0)+1;return Number.isSafeInteger(next)&&this.write('replays',binding,next);}
 claimMotion(binding:string,replay=0){
  if(!key(binding)||!Number.isSafeInteger(replay)||replay<0||this.motions.get(binding)===replay)return false;
  this.motions.delete(binding);this.motions.set(binding,replay);
  if(this.motions.size>LIMIT)this.motions.delete(this.motions.keys().next().value!);return true;
 }
 clear(){this.motions.clear();this.value=empty(this.value.version+1);for(const listener of this.listeners)listener();}
}
