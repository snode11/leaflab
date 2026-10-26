// Presentation admission only. The Python service authenticates scientific pins
// and validates the worker payload before this second, request-bound check.
export type Task = 'flowers' | 'tomato';
export type Api = (path: string, body?: Record<string, string>) => Promise<unknown>;
export interface TaskInfo { task_id: Task; display_name: string; ready: boolean; status: string; reason: string; model_id: string; class_count: number }
export interface Readiness { schema: string; default_task_id: string; tasks: TaskInfo[] }
export interface PreparedImage { name: string; mime: string; encoded: string; sha256: string; preview: string; bytes: number }
export interface CapturedView { id: string; index: number; kind: string; bounds: number[]; width: number; height: number; mime: string; data_base64: string; origin: string; rgb_sha256: string }
export interface DemoResult {
  schema: string; origin: string; request_id: string; task_id: Task;
  input: {sha256: string; width: number; height: number};
  prediction: {class_id: number; label: string; display_name: string | null; probabilities: number[]};
  branches: {overview_probabilities: number[] | null; detail_probabilities: number[] | null; overview_logits?: number[] | null; detail_logits?: number[] | null; unavailable_reason: string | null};
  views: CapturedView[]; model: {id: string; checkpoint_sha256: string; [key: string]: unknown};
  runtime: {device: string; dtype: string; threads: number; python: string; torch: string};
  timing: {total_seconds: number; scope: string; [key: string]: unknown};
  execution: {student_forward_calls: number; teacher_forward_calls: number; controller_calls: number};
  uncertainty: {status: string; score_semantics: string}; limitations: string[];
}
type Binding = {taskId: Task; commandId: string; inputSha256: string; modelId?: string};
export type Phase = 'submitting' | 'uncertain' | 'queued' | 'running' | 'interrupted' | 'completed' | 'failed' | 'rejected' | 'unavailable';
export interface InspectionDisplay {fit:boolean;zoom:number;bounds:boolean;branches:boolean;scores:boolean}
export interface RetainedSource {id:string;path:string;sha256:string;task:Task;requestId:string;modelId:string;inputSha256:string}
export interface Attempt { command: string; task: Task; sha256: string; modelId?: string; phase: Phase; jobId?: string; result?: DemoResult; error?: string; submitted: number; wallSeconds?: number; image?: PreparedImage; viewIndex?:number; classIndex?:number; display?:InspectionDisplay; recovered?:boolean; presentationOrigin?:'retained'; retainedSource?:RetainedSource }
export interface ObservedEvent { time: string; command: string; status: string }
export interface SessionState { task: Task; image?: PreparedImage; pending?:Partial<Record<Task,PreparedImage>>; attempts: Attempt[]; readiness?: Readiness; checking: boolean; readinessError?: string; checkedAt?: string; events: ObservedEvent[]; inputError?: string; reading: boolean }
const record = (v: unknown): v is Record<string, any> => v !== null && typeof v === 'object' && !Array.isArray(v);
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const positive = (v: unknown): v is number => Number.isSafeInteger(v) && Number(v) > 0;
export const isTask = (v: unknown): v is Task => v === 'flowers' || v === 'tomato';
export const safeId = (v: unknown): v is string => typeof v === 'string' && /^[a-zA-Z0-9_-]{1,128}$/.test(v);
export const isHash = (v: unknown): v is string => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v);
const commandId = (v: unknown): v is string => typeof v === 'string' && /^[a-f0-9]{32}$/.test(v);
export function canonicalBase64(v: unknown): v is string {
  if (typeof v !== 'string' || !v || v.length > 12 * 1024 ** 2 || !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(v)) return false;
  try { return btoa(atob(v)) === v; } catch { return false; }
}
const vector = (v: unknown, n: number): v is number[] => Array.isArray(v) && v.length === n && v.every(x => finite(x) && x >= 0 && x <= 1) && Math.abs(v.reduce((s, x) => s + x, 0) - 1) < 1e-5;
const logits = (v: unknown, n: number): v is number[] => Array.isArray(v) && v.length === n && v.every(finite);
const close = (a: number[], b: number[]) => a.every((v, i) => Math.abs(v - b[i]) <= 1e-5 + 1e-5 * Math.abs(b[i]));
function softmax(v: number[]) { const max = Math.max(...v), ex = v.map(x => Math.exp(x - max)), sum = ex.reduce((s, x) => s + x, 0); return ex.map(x => x / sum); }
function requireThat(ok: unknown, message: string): asserts ok { if (!ok) throw new Error(message); }

export function requireReadiness(v: unknown): Readiness {
  requireThat(record(v) && v.schema === 'leaflab_demo_readiness_v1' && v.default_task_id === 'tomato' && Array.isArray(v.tasks) && v.tasks.length === 2, 'Readiness does not match the two-task contract.');
  for (const id of ['tomato', 'flowers']) {
    const rows = v.tasks.filter((t: any) => t.task_id === id), t = rows[0];
    requireThat(rows.length === 1 && typeof t.ready === 'boolean' && ['available_unverified','unavailable'].includes(t.status) && t.ready === (t.status === 'available_unverified') && typeof t.reason === 'string' && typeof t.model_id === 'string' && t.model_id && typeof t.display_name === 'string' && t.class_count === (id === 'flowers' ? 102 : 3), 'Readiness task identity is incomplete.');
  }
  return v as Readiness;
}
export function requireResult(v: unknown, b: Binding): DemoResult {
  const message = 'This result does not match the selected request or admitted result contract.';
  requireThat(record(v) && isTask(b.taskId) && commandId(b.commandId) && isHash(b.inputSha256), message);
  const p=v.prediction, input=v.input, branch=v.branches, n=b.taskId === 'flowers' ? 102 : 3;
  requireThat(v.schema === 'leaflab_demo_prediction_v1' && v.origin === 'live_inference' && v.task_id === b.taskId && v.request_id === b.commandId && input?.sha256 === b.inputSha256 && positive(input.width) && positive(input.height) && input.width * input.height <= 20_000_000, message);
  requireThat(vector(p?.probabilities,n) && Number.isSafeInteger(p.class_id) && p.class_id === p.probabilities.indexOf(Math.max(...p.probabilities)) && p.label === (b.taskId === 'flowers' ? 'class_' + p.class_id : ['early_blight','late_blight','leaf_mold'][p.class_id]) && (p.display_name === null || typeof p.display_name === 'string'), message);
  requireThat(typeof v.model?.id === 'string' && v.model.id && (b.modelId === undefined || v.model.id === b.modelId) && isHash(v.model.checkpoint_sha256) && v.runtime?.device === 'cpu' && v.runtime.dtype === 'float32' && v.runtime.threads === 2 && typeof v.runtime.python === 'string' && typeof v.runtime.torch === 'string', message);
  requireThat(finite(v.timing?.total_seconds) && v.timing.total_seconds >= 0 && typeof v.timing.scope === 'string' && v.execution?.student_forward_calls === 1 && v.execution.teacher_forward_calls === 0 && v.execution.controller_calls === 0 && v.uncertainty?.status === 'not_calibrated' && v.uncertainty.score_semantics === 'uncalibrated_closed_set' && Array.isArray(v.limitations) && v.limitations.every((x: unknown) => typeof x === 'string') && Array.isArray(v.views) && record(branch), message);
  if (b.taskId === 'tomato') {
    requireThat(v.views.length === 0 && typeof branch.unavailable_reason === 'string' && branch.unavailable_reason && Object.entries(branch).every(([k,x]) => k === 'unavailable_reason' || x === null), message);
  } else {
    requireThat(v.views.length === 10 && vector(branch.overview_probabilities,n) && vector(branch.detail_probabilities,n) && logits(branch.overview_logits,n) && logits(branch.detail_logits,n) && branch.unavailable_reason === null && close(branch.overview_probabilities,softmax(branch.overview_logits)) && close(branch.detail_probabilities,softmax(branch.detail_logits)) && close(p.probabilities,branch.overview_probabilities.map((x:number,i:number) => (x + branch.detail_probabilities[i]) / 2)), message);
    v.views.forEach((view: any, i: number) => {
      const row=Math.floor((i-1)/3), col=(i-1)%3, w=input.width, h=input.height;
      const bounds=i===0?[0,0,w,h]:[Math.floor(col*w/4),Math.floor(row*h/4),Math.ceil((col+2)*w/4),Math.ceil((row+2)*h/4)];
      requireThat(view.id === b.commandId+':'+i && view.index === i && view.kind === (i===0?'overview':'detail') && view.origin === 'live_preprocessing' && view.width === 224 && view.height === 224 && view.mime === 'image/png' && isHash(view.rgb_sha256) && Array.isArray(view.bounds) && view.bounds.length === 4 && view.bounds.every((x:unknown,j:number) => x === bounds[j]) && canonicalBase64(view.data_base64), message);
      const raw=Uint8Array.from(atob(view.data_base64),x=>x.charCodeAt(0));
      requireThat(raw.length >= 24 && raw.length <= 256*1024 && [137,80,78,71,13,10,26,10].every((x,j)=>raw[j]===x) && String.fromCharCode(...raw.slice(12,16)) === 'IHDR' && new DataView(raw.buffer).getUint32(16)===224 && new DataView(raw.buffer).getUint32(20)===224, message);
    });
  }
  return v as DemoResult;
}
export class ApiError extends Error {
  status?: number; uncertain: boolean;
  constructor(message: string, status?: number, uncertain=false) { super(message); this.status=status; this.uncertain=uncertain; }
}
export function createApi(fetcher: typeof fetch = fetch): Api {
  return async (path, body) => {
    if (!path.startsWith('/api/') || /[\\#]|\.\.|:\/\//.test(path)) throw new ApiError('Only local application API routes are allowed.');
    let response: Response;
    try { response=await fetcher(path,{method:body?'POST':'GET',credentials:'same-origin',headers:{'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{})}); }
    catch { throw new ApiError('The local connection was interrupted. This page cannot confirm acceptance.',undefined,true); }
    let value: any;
    try { value=await response.json(); } catch { throw new ApiError('The local response could not be read.',response.status,true); }
    if (!response.ok) throw new ApiError(typeof value?.error === 'string' ? value.error : typeof value?.error?.message === 'string' ? value.error.message : 'The local request could not be completed ('+response.status+').',response.status);
    return value;
  };
}
export async function sha256(bytes: Uint8Array): Promise<string> {
  const digest=await crypto.subtle.digest('SHA-256',new Uint8Array(bytes)); return Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('');
}
export async function prepareImage(file: File): Promise<PreparedImage> {
  requireThat(['image/jpeg','image/png','image/webp'].includes(file.type) && file.size > 0 && file.size <= 8*1024**2,'Choose one nonempty JPEG, PNG or WebP up to 8 MiB.');
  const bytes=new Uint8Array(await file.arrayBuffer()); requireThat(bytes.length === file.size,'Image bytes changed while reading.');
  // No canvas, crop or re-encoding: these are precisely the uploaded bytes.
  let binary=''; for (let i=0;i<bytes.length;i+=8192) binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
  const encoded=btoa(binary); return {name:file.name,mime:file.type,bytes:bytes.length,encoded,sha256:await sha256(bytes),preview:'data:'+file.type+';base64,'+encoded};
}
export class LiveSession {
  snapshot: SessionState = {task:'tomato',pending:{},attempts:[],checking:false,events:[],reading:false};
  private listeners=new Set<()=>void>(); private readingEpoch=0; private polling=false;
  private focusedCommand?:string; private reattachmentEpoch=0;
  api: Api; private newCommand: ()=>string;
  constructor(api: Api=createApi(), newCommand=()=>crypto.randomUUID().replaceAll('-','')) { this.api=api; this.newCommand=newCommand; }
  subscribe=(listener:()=>void)=>{this.listeners.add(listener);return ()=>{this.listeners.delete(listener);};};
  getSnapshot=()=>this.snapshot;
  /** Local input-intent generation, not an execution step or a scientific ID. */
  inputRevision=()=>this.readingEpoch;
  private patch(patch: Partial<SessionState>) { this.snapshot={...this.snapshot,...patch}; this.listeners.forEach(fn=>fn()); }
  private bounded(attempts:Attempt[]) {
    // Two heavy contexts: active/latest operation, and the inspected job (or
    // preceding completed job). Each task has at most one pending upload.
    // Older retained IDs are lightweight; route changes do not revoke images.
    const primary=attempts.find(a=>['submitting','queued','running','uncertain','interrupted'].includes(a.phase))||attempts.at(-1);
    const focused=attempts.find(a=>a.command===this.focusedCommand&&a.command!==primary?.command);
    const secondary=focused||[...attempts].reverse().find(a=>a.phase==='completed'&&a.command!==primary?.command);
    return attempts.map(a=>a.command===primary?.command||a.command===secondary?.command?a:{...a,image:undefined,result:undefined});
  }
  focusAttempt(command?:string) {
    requireThat(command===undefined||commandId(command),'Invalid inspected request identity.');
    if(command===this.focusedCommand)return;this.focusedCommand=command;this.reattachmentEpoch++;
    this.patch({attempts:this.bounded(this.snapshot.attempts)});
  }
  setInspection(command:string,selection:{viewIndex?:number;classIndex?:number}) {
    const attempt=this.snapshot.attempts.find(a=>a.command===command),result=attempt?.result;
    requireThat(result,'The retained result is not available for inspection.');
    requireThat(selection.viewIndex===undefined||Number.isSafeInteger(selection.viewIndex)&&selection.viewIndex>=0&&selection.viewIndex<result.views.length,'Invalid captured input selection.');
    requireThat(selection.classIndex===undefined||Number.isSafeInteger(selection.classIndex)&&selection.classIndex>=0&&selection.classIndex<result.prediction.probabilities.length,'Invalid canonical class selection.');
    this.patch({attempts:this.snapshot.attempts.map(a=>a.command===command?{...a,...selection}:a)});
  }
  setDisplay(command:string,selection:Partial<InspectionDisplay>) {
    const attempt=this.snapshot.attempts.find(a=>a.command===command);
    requireThat(attempt?.result,'The retained result is not available for inspection.');
    requireThat(Object.entries(selection).every(([k,v])=>k==='zoom'?finite(v)&&v>=.5&&v<=4:['fit','bounds','branches','scores'].includes(k)&&typeof v==='boolean'),'Invalid inspection display state.');
    const display={fit:true,zoom:1,bounds:true,branches:false,scores:false,...attempt.display,...selection};
    this.patch({attempts:this.snapshot.attempts.map(a=>a.command===command?{...a,display}:a)});
  }
  private update(a: Attempt, patch: Partial<Attempt>) {
    const next={...(this.snapshot.attempts.find(x=>x.command===a.command)||a),...patch};this.patch({attempts:this.bounded(this.snapshot.attempts.map(x=>x.command===a.command?next:x)),events:[...this.snapshot.events,{time:new Date().toISOString(),command:a.command,status:next.phase}].slice(-48)});return next;
  }
  async check() { this.patch({checking:true,readinessError:undefined});try {this.patch({readiness:requireReadiness(await this.api('/api/demo/readiness')),checkedAt:new Date().toLocaleTimeString()});} catch {this.patch({readiness:undefined,readinessError:'Service not reachable or readiness could not be validated.',checkedAt:new Date().toLocaleTimeString()});} finally {this.patch({checking:false});} }
  setTask(task: Task) {
    requireThat(isTask(task),'Unknown pending task.');
    if(task!==this.snapshot.task){
      this.readingEpoch++;this.reattachmentEpoch++;
      const pending={...this.snapshot.pending,[this.snapshot.task]:this.snapshot.image};
      this.patch({task,pending,image:pending[task],inputError:undefined,reading:false});
    }
  }
  reportInputError(message: string) {this.patch({inputError:message});}
  restoreAttempt(command:string) {const a=this.snapshot.attempts.find(x=>x.command===command);if(a){this.setTask(a.task);this.readingEpoch++;this.reattachmentEpoch++;this.patch({image:a.image,pending:{...this.snapshot.pending,[a.task]:a.image},reading:false,inputError:undefined});}}
  selectPrepared(image: PreparedImage) {
    this.readingEpoch++;this.reattachmentEpoch++;
    const shared=Object.values(this.snapshot.pending||{}).find(p=>p&&p.sha256===image.sha256&&p.encoded===image.encoded&&p.mime===image.mime&&p.name===image.name)||image;
    this.patch({image:shared,pending:{...this.snapshot.pending,[this.snapshot.task]:shared},inputError:undefined,reading:false});
  }
  async select(file?: File) { if(!file)return;const epoch=++this.readingEpoch;this.patch({reading:true,inputError:undefined});try { const image=await prepareImage(file);if(epoch===this.readingEpoch)this.selectPrepared(image); }catch(e){if(epoch===this.readingEpoch)this.patch({inputError:e instanceof Error?e.message:'Image could not be read.'});}finally{if(epoch===this.readingEpoch)this.patch({reading:false});} }
  current() { return [...this.snapshot.attempts].reverse().find(a=>a.presentationOrigin!=='retained'&&a.task===this.snapshot.task && a.sha256===this.snapshot.image?.sha256); }
  busy() { return this.snapshot.attempts.some(a=>['submitting','queued','running','uncertain','interrupted'].includes(a.phase)); }
  private admit(raw: unknown, a: Attempt) {
    requireThat(record(raw) && raw.id===a.command && raw.task_id===a.task && ['queued','running','completed','failed'].includes(raw.status),'Response did not match its captured request.');
    const result=raw.status==='completed'?requireResult(raw.result,{taskId:a.task,commandId:a.command,inputSha256:a.sha256,modelId:a.modelId}):undefined;
    this.update(a,{jobId:raw.id,phase:raw.status,result,error:typeof raw.error==='string'?raw.error:undefined,wallSeconds:finite(raw.wall_seconds)?raw.wall_seconds:undefined});
  }
  private async send(a: Attempt) {
    try { this.admit(await this.api('/api/demo/jobs',{command_id:a.command,task_id:a.task,data_base64:a.image!.encoded}),a); }
    catch(e) {this.update(a,{phase:e instanceof ApiError?(e.uncertain?'uncertain':'failed'):'rejected',error:e instanceof Error?e.message:'The request could not be validated.'});}
  }
  async submit() {
    const s=this.snapshot,info=s.readiness?.tasks.find(t=>t.task_id===s.task);
    if(!s.image || !info?.ready || this.busy() || s.reading)return;
    const a:Attempt={command:this.newCommand(),task:s.task,sha256:s.image.sha256,modelId:info.model_id,phase:'submitting',submitted:Date.now(),image:s.image};
    requireThat(commandId(a.command),'Invalid command identity.');
    this.patch({attempts:this.bounded([...s.attempts.slice(-15),a])});await this.send(a);
  }
  async retry() { const a=this.snapshot.attempts.find(x=>['uncertain','interrupted'].includes(x.phase));if(!a)return;if(a.jobId){await this.poll(a.command);return;}this.update(a,{phase:'submitting',error:undefined});await this.send(a); }
  async poll(command?: string) {
    const a=this.snapshot.attempts.find(x=>x.jobId && (command?x.command===command:['queued','running'].includes(x.phase)));
    if(!a || this.polling)return;this.polling=true;try {this.admit(await this.api('/api/demo/jobs/'+a.jobId),a);}catch(e){this.update(a,{phase:e instanceof ApiError?(e.status===404?'unavailable':'interrupted'):'rejected',error:e instanceof Error?e.message:'Job unavailable.'});}finally{this.polling=false;}
  }
  async recover(id: string) {
    requireThat(commandId(id),'Invalid known job ID.');if(this.snapshot.attempts.some(a=>a.command===id&&a.result))return;
    const raw=await this.api('/api/demo/jobs/'+id);requireThat(record(raw)&&raw.id===id&&isTask(raw.task_id)&&['completed','failed','queued','running'].includes(raw.status),'This job is not available.');
    if(raw.status !== 'completed')throw new Error('This job is '+raw.status+'. Original bytes are unavailable in this page; return to Bench.');
    // A direct GET recovers the service's retained identity, never an original image.
    const known=this.snapshot.attempts.find(a=>a.command===id);
    requireThat(!known||known.task===raw.task_id,'Recovered task differs from the known request.');
    const modelId=known?.modelId||this.snapshot.readiness?.tasks.find(t=>t.task_id===raw.task_id)?.model_id;
    const result=requireResult(raw.result,{taskId:raw.task_id,commandId:id,inputSha256:known?.sha256||raw.result?.input?.sha256,modelId});
    const pending=this.snapshot.task===raw.task_id?this.snapshot.image:this.snapshot.pending?.[raw.task_id];
    const image=known?.image||(pending?.sha256===result.input.sha256?pending:undefined);
    const a:Attempt={...known,command:id,task:raw.task_id,sha256:result.input.sha256,phase:'completed',result,submitted:known?.submitted??Date.now(),jobId:id,modelId,image,recovered:known?.recovered??!known};
    this.patch({attempts:this.bounded(known?this.snapshot.attempts.map(x=>x.command===id?a:x):[...this.snapshot.attempts.slice(-15),a])});
  }
  /** Deliberate pinned-example display, never a native job or an input answer. */
  admitRetained(raw:unknown,source:RetainedSource) {
    requireThat(record(source)&&safeId(source.id)&&typeof source.path==='string'&&source.path.length<240&&isHash(source.sha256)&&isTask(source.task)&&commandId(source.requestId)&&isHash(source.inputSha256)&&typeof source.modelId==='string'&&source.modelId,'Retained example source identity is invalid.');
    const result=requireResult(raw,{taskId:source.task,commandId:source.requestId,inputSha256:source.inputSha256,modelId:source.modelId});
    const known=this.snapshot.attempts.find(a=>a.command===source.requestId);
    requireThat(!known||known.presentationOrigin==='retained'&&known.retainedSource?.sha256===source.sha256&&known.task===source.task&&known.sha256===source.inputSha256,'This retained example conflicts with a known request. Existing work is unchanged.');
    const a:Attempt={...known,command:result.request_id,jobId:result.request_id,task:result.task_id,sha256:result.input.sha256,modelId:result.model.id,phase:'completed',result,recovered:true,presentationOrigin:'retained',retainedSource:{...source},submitted:known?.submitted??Date.now()};
    this.patch({attempts:this.bounded(known?this.snapshot.attempts.map(x=>x.command===a.command?a:x):[...this.snapshot.attempts.slice(-15),a])});
    return a.command;
  }
  async reattachOriginal(command:string,file:File) {
    const target=this.snapshot.attempts.find(a=>a.command===command);
    requireThat(target?.result&&target.phase==='completed'&&this.focusedCommand===command,'This inspected request is no longer available for reattachment.');
    const epoch=++this.reattachmentEpoch,identity={task:target.task,sha256:target.sha256,result:target.result};
    const image=await prepareImage(file);
    requireThat(epoch===this.reattachmentEpoch&&this.focusedCommand===command,'The inspected task or context changed before reattachment completed.');
    requireThat(image.sha256===identity.sha256,'The selected original bytes do not match this request. No inference was made.');
    const current=this.snapshot.attempts.find(a=>a.command===command);
    requireThat(current?.task===identity.task&&current.sha256===identity.sha256&&current.result===identity.result,'The retained result identity changed before reattachment completed.');
    // No POST, GET, event implying inference, or change to the pending Bench input.
    this.patch({attempts:this.bounded(this.snapshot.attempts.map(a=>a.command===command?{...a,image}:a))});
  }
}
