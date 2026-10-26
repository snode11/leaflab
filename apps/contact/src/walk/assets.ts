import {isHash,LiveSession,sha256,type Task} from '../live';
import pins from './data/pins.json';

const urls={tomato:new URL('./data/retained-tomato.txt',import.meta.url),flowers:new URL('./data/retained-flowers.txt',import.meta.url),reports:new URL('./data/reports.txt',import.meta.url)};
async function pinnedText(url:URL,pin:{bytes:number;sha256:string},fetcher:typeof fetch) {
 const response=await fetcher(url,{credentials:'same-origin'});
 if(!response.ok)throw Error('This retained source could not be reached. No other source was substituted.');
 const declared=response.headers.get('content-length');
 if(declared&&Number(declared)>pin.bytes)throw Error('Retained source size changed; its identity was not admitted.');
 const bytes=new Uint8Array(await response.arrayBuffer());
 if(bytes.length!==pin.bytes||await sha256(bytes)!==pin.sha256)throw Error('Retained source pin changed; its identity was not admitted.');
 return new TextDecoder('utf-8',{fatal:true}).decode(bytes);
}
async function retainedPayload(task:Task,fetcher:typeof fetch){
 const pin=pins.examples[task],text=await pinnedText(urls[task],pin,fetcher),raw=JSON.parse(text);
 if(pin.task!==task)throw Error('Retained task pin changed.');
 return {raw:raw.result??raw,source:{...pin,task}};
}
export async function openRetainedExample(task:Task,session:LiveSession,fetcher:typeof fetch=fetch):Promise<string>{
 const payload=await retainedPayload(task,fetcher);return session.admitRetained(payload.raw,payload.source);
}
export async function openRetainedView(task:Task,session:LiveSession,navigate:(path:string)=>void,isCurrent:()=>boolean,fetcher:typeof fetch=fetch):Promise<boolean>{
 const revision=session.inputRevision(),current=()=>isCurrent()&&session.inputRevision()===revision;
 try{
  const payload=await retainedPayload(task,fetcher);if(!current())return false;
  const id=session.admitRetained(payload.raw,payload.source);navigate('/'+task+'/live/jobs/'+id);return true;
 }catch(error){if(current())throw error;return false;}
}
/** Only the two explicitly packaged IDs are eligible; other jobs use native recovery. */
export async function recoverPresentedResult(id:string,session:LiveSession,fetcher:typeof fetch=fetch) {
 const known=session.snapshot.attempts.find(a=>a.command===id);
 if(known?.result)return;
 const example=(['tomato','flowers'] as const).find(task=>pins.examples[task].requestId===id);
 if(example&&(!known||known.presentationOrigin==='retained')){await openRetainedExample(example,session,fetcher);return;}
 await session.recover(id);
}
export interface SourceReport {
 source_path:string;pack_member:string;bytes:number;supplied_copy_sha256:string;
 archived_source_sha256:string|null;archived_hash_matches_supplied_copy:boolean;
 inherited_transformations:string[];handoff_transformations:string[];text:string;
}
export interface SourceLibrary {schema:'leaflab_walk_sources_v1';reports:SourceReport[]}
export async function loadSourceLibrary(fetcher:typeof fetch=fetch):Promise<SourceLibrary>{
 const raw=JSON.parse(await pinnedText(urls.reports,pins.reports,fetcher));
 if(raw.schema!=='leaflab_walk_sources_v1'||!Array.isArray(raw.reports)||raw.reports.length!==pins.reports.count)throw Error('Source library identity is invalid.');
 const seen=new Set<string>();
 for(const r of raw.reports){
  if(!pins.reports.paths.includes(r.source_path)||seen.has(r.source_path)||typeof r.text!=='string'||!isHash(r.supplied_copy_sha256)||!Array.isArray(r.inherited_transformations)||!Array.isArray(r.handoff_transformations))throw Error('Source entry identity is invalid.');
  const bytes=new TextEncoder().encode(r.text);
  if(bytes.length!==r.bytes||await sha256(bytes)!==r.supplied_copy_sha256)throw Error('Delivered source text pin changed.');
  seen.add(r.source_path);
 }
 return raw;
}
export function sourceCandidates(source:unknown):string[]{
 const found=new Set<string>(),queue=[source];let count=0;
 while(queue.length&&count++<400){
  const value=queue.shift();
  if(typeof value==='string'&&pins.reports.paths.includes(value))found.add(value);
  else if(value&&typeof value==='object')queue.push(...Object.values(value).slice(0,100));
 }
 return [...found];
}
export const reportPaths=pins.reports.paths;
