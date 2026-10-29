/** Presentation state only. Scientific admission stays with each instrument. */
export const LIGHT_TABLE_KEY='leaflab.lighttable.v1';
export const LAB_TOOLS=['microscope','teaching','flowers','surroundings'] as const;
export const MAIN_LAB_STEPS=['microscope','teaching','flowers'] as const;
export type LabTool=typeof LAB_TOOLS[number];
export type LabSelection=Readonly<Record<string,string|number|boolean>>;
export interface ObservationInput {title:string;detail:string;source:string}
export interface Observation extends ObservationInput {id:string;tool:LabTool;selection:LabSelection}
export interface LightTableState {version:1;tool:LabTool;selections:Partial<Record<LabTool,LabSelection>>;observations:readonly Observation[];presenter:boolean;reducedMotion:boolean;revision:number}
const tool=(v:unknown):v is LabTool=>LAB_TOOLS.includes(v as LabTool);
const plain=(v:unknown):v is Record<string,unknown>=>Boolean(v&&typeof v==='object'&&!Array.isArray(v));
const text=(v:unknown,max=1000):v is string=>typeof v==='string'&&v.length>0&&v.length<=max&&!/[\x00-\x1f]/.test(v);
function selection(v:unknown):v is LabSelection{
 return plain(v)&&Object.keys(v).length<=24&&Object.entries(v).every(([k,x])=>/^[a-zA-Z][a-zA-Z0-9_]{0,40}$/.test(k)&&!['constructor','prototype','__proto__'].includes(k)&&(typeof x==='boolean'||typeof x==='number'&&Number.isFinite(x)&&Math.abs(x)<1e9||typeof x==='string'&&x.length<=300&&!/[\x00-\x1f]/.test(x)));
}
const empty=():LightTableState=>({version:1,tool:'microscope',selections:{},observations:[],presenter:false,reducedMotion:false,revision:0});
function freeze(state:LightTableState):LightTableState{
 return Object.freeze({...state,selections:Object.freeze(Object.fromEntries(Object.entries(state.selections).map(([k,v])=>[k,Object.freeze({...v})]))),observations:Object.freeze(state.observations.map(o=>Object.freeze({...o,selection:Object.freeze({...o.selection})})))});
}
export function lightTableTool(query:URLSearchParams):LabTool{return tool(query.get('tool'))?query.get('tool') as LabTool:'microscope';}
export function lightTablePath(value:LabTool){return '/tomato/light-table?tool='+value;}
export function freshLightTableEntry(hash:string){return ['', '#', '#/'].includes(hash)||hash.startsWith('#token=')?'#'+lightTablePath('microscope'):hash;}
/** The complete-study comparison follows the illustration; the optional check is not a gate. */
export function nextLightTableTool(value:LabTool):LabTool|undefined{return value==='flowers'?undefined:value==='microscope'?'teaching':'flowers';}
export function readLightTable(raw:string|null):LightTableState|undefined{
 if(!raw||raw.length>65536)return;
 try{
  const v=JSON.parse(raw);
  if(!plain(v)||v.version!==1||!tool(v.tool)||typeof v.presenter!=='boolean'||typeof v.reducedMotion!=='boolean'||!Number.isSafeInteger(v.revision)||Number(v.revision)<0||!plain(v.selections)||Object.entries(v.selections).some(([k,s])=>!tool(k)||!selection(s))||!Array.isArray(v.observations)||v.observations.length>24)return;
  const ids=new Set();
  for(const o of v.observations){if(!plain(o)||!text(o.id,40)||!/^slip-\d+$/.test(o.id)||ids.has(o.id)||!tool(o.tool)||!selection(o.selection)||!text(o.title,160)||!text(o.detail,1000)||!text(o.source,1000))return;ids.add(o.id);}
  return freeze(v as unknown as LightTableState);
 }catch{return;}
}
export function lightTableExport(state:LightTableState){return {schema:'leaflab_light_table_observations_v1',origin:'presentation',new_inference:false,scientific_record:false,scope:'Presentation observations and exact saved-source references. Microscope weighting is hypothetical, not a new model prediction or an improvement. The underlying studies retain their separate populations and limitations.',state};}
export class LightTableStore {
 private state:LightTableState;
 private listeners=new Set<()=>void>();
 constructor(initial?:LightTableState){this.state=freeze(initial||empty());}
 getSnapshot=()=>this.state;
 subscribe=(f:()=>void)=>{this.listeners.add(f);return()=>{this.listeners.delete(f);};};
 private publish(patch:Partial<LightTableState>){this.state=freeze({...this.state,...patch,revision:this.state.revision+1});this.listeners.forEach(f=>f());}
 select(t:LabTool,s:LabSelection){if(!tool(t)||!selection(s))throw Error('Invalid presentation selection.');this.publish({tool:t,selections:{...this.state.selections,[t]:s}});}
 activate(t:LabTool){if(!tool(t))throw Error('Unknown instrument.');if(t!==this.state.tool)this.publish({tool:t});}
 setPresenter(presenter:boolean){this.publish({presenter});}
 setReducedMotion(reducedMotion:boolean){this.publish({reducedMotion});}
 observe(value:ObservationInput):Observation{
  const s=this.state.selections[this.state.tool];
  if(!s||!text(value.title,160)||!text(value.detail,1000)||!text(value.source,1000))throw Error('This observation has no admitted selection.');
  const prior=this.state.observations.find(o=>o.tool===this.state.tool&&o.source===value.source&&JSON.stringify(o.selection)===JSON.stringify(s));if(prior)return prior;
  if(this.state.observations.length>=24)throw Error('Your tray holds 24 observations. The current notes are preserved; export them from the notebook.');
  const next={...value,id:'slip-'+(this.state.observations.length+1),tool:this.state.tool,selection:{...s}};
  this.publish({observations:[...this.state.observations,next]});return this.state.observations.at(-1)!;
 }
 restore(id:string){const o=this.state.observations.find(s=>s.id===id);if(!o)throw Error('This observation is unavailable.');this.select(o.tool,o.selection);}
}
