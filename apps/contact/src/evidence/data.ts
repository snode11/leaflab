/** Retained-envelope adapters. No model calls, new intervals or source mutation. */
export type SourcePin={path:string;bytes:number;sha256:string};
export type MetricName='macro_recall'|'accuracy';
export type Seed=17|29|43;
export type Arm='A'|'B'|'C'|'D';
export type Contrast='B-A'|'C-A'|'C-B'|'C-D';
export type Population='canonical'|'exact_sensitivity'|'candidate_sensitivity';
export type Metrics={images:number;correct:number;accuracy:number;macro_recall:number;nll?:number};
export type SeedMetrics=Metrics&{seed:Seed};
export type Interval={bounds:[number,number];confidence:number;point:number;method:string;quantiles:string};
export type FixedContrast={mean_macro_difference:number;mean_accuracy_difference:number;
 macro_interval:Interval;accuracy_interval:Interval;seed_photo_totals:{corrections:number;regressions:number;net_correct:number}};
export type FixedPopulation={images:number;exposure:string;source:string;arms:Record<Arm,{
 macro_recall:{mean:number;sample_sd:number;range:[number,number]};accuracy:{mean:number;sample_sd:number;range:[number,number]};seeds:SeedMetrics[]}>;
 contrasts:Record<Contrast,FixedContrast>};
export type TomatoStudy={id:'tomato_case';title:string;task:string;population:{images:number;classes:number;split:string;source_support:Record<string,number>};
 runs:Array<{id:string;arm:string;seed:number|null;metrics:Metrics;checkpoint:unknown}>;
 paired_compact_vs_qwen43:{both_correct:number;both_wrong:number;compact_only_correct:number;qwen43_only_correct:number};
 limitations:string[];claim_status:string};
export type FixedStudy={id:'flowers_fixed';title:string;task:string;populations:Record<Population,FixedPopulation>;
 decisions:Record<Contrast,{directionally_supported:boolean;scope:string}>;limitations:string[];checkpoints:unknown[];training_budget:unknown;endpoint_rule:string};
export type GateEffect={passed:boolean;mean_macro_pp:number;mean_accuracy_pp:number;ci95_pp:[number,number];adjusted_lower_pp:number;conditional_on_trained_seeds:boolean};
export type AdaptiveStudy={id:'flowers_adaptive';title:string;task:string;population:{images:number;classes:number;split:string};
 runs:Array<{id:string;arm:string;seed:Seed;metrics:Metrics;condition:string;cost:unknown}>;
 gates:{measurement:{passed:boolean;distinct_anchors:number;epsilon:number;stages:Array<{stage:number;episodes:number;qualifying:number;fraction:number;zero_ranges:number}>};
 selection:{passed:boolean;contrasts:Record<'additive'|'cubic',{passed:boolean;mean_gain:number;mean_range:number;seed_gains:number[]}>};
 fixed_recognition:Record<'additive'|'cubic'|'random',GateEffect>;cost_recognition:Record<'additive'|'cubic'|'nested',GateEffect>;all_hurdles_passed:boolean};
 continuations:Array<{seed:Seed;complete:boolean;matched:Record<string,{budget:number;random_cost:number;next_cost:number;step:number;residual:number;checkpoint:unknown}>}>;
 limitations:string[];claim_status:string;training_budget:unknown;endpoint_rule:string};
export type StudiesEnvelope={schema:string;status:string;evidence_kind:string;live_inference:false;pooled_leaderboard:false;source:SourcePin;
 register:{schema:string;studies:[TomatoStudy,FixedStudy,AdaptiveStudy];sources:Record<string,SourcePin>};
 supplements?:{flowers_adaptive_bridge?:unknown};presentation?:unknown;[key:string]:unknown};
export type BridgeInterval={point:number;nominal95:[number,number];primary975?:[number,number];coverage:string};
export type Bridge={schema:string;status:string;source:SourcePin;sample_count:number;prediction_count:number;new_fits:number;reused_endpoints:number;
 method_metrics:Array<{method:string;accuracy:BridgeInterval;macro_recall:BridgeInterval;nll:BridgeInterval}>;
 per_seed_metrics:Array<{method:string;seed:Seed;support:number;correct:number;accuracy:number;macro_recall:number;nll:number}>;
 contrasts:Array<{left:string;right:string;role:'primary'|'exploratory';macro_recall_delta_pp:BridgeInterval;accuracy_delta_pp:BridgeInterval;nll_delta:BridgeInterval}>;
 costs:{new_measured_execution_seconds:number|null;new_shared_seconds:number|null;new_physical_seconds:number|null;actual_billed_wall_seconds:number|null;actual_billed_currency:unknown;interpretation:string};
 bootstrap_unit:string;claim_boundary:string};
export type CatalogMetric={id:string;label:string;value:number;unit:string;arm:string;split:string;population:string;source_id:string;locator:string};
export type CatalogStudy={id:string;title:string;task:string;date:string;stage:string;status:string;population:string;claim:string;limitations:string[];
 sources:Array<SourcePin&{id:string}>;metrics:CatalogMetric[];linked_study_id:string|null};
export type CatalogEnvelope={schema:string;status:string;evidence_kind:string;source:SourcePin;studies:CatalogStudy[];scope:string;live_inference:false;pooled_leaderboard:false};
export type EffectRow={id:string;label:string;point:number;low:number;high:number;confidence:number;role:string;unit:'pp'|'NLL';adjusted?:number};
export const SEEDS:Seed[]=[17,29,43];
export const CONTRASTS:Contrast[]=['B-A','C-A','C-B','C-D'];
export const ARM_LABELS:Record<Arm,string>={A:'Global',B:'View matched',C:'Relative',D:'Disrupted relative'};
export const POLICY_LABELS:Record<string,string>={R:'Random',A:'Additive',N:'Nested',C:'Cubic-additive'};
const expectedPop:Record<Population,number>={canonical:6149,exact_sensitivity:6145,candidate_sensitivity:6111};
const statuses=['completed_descriptive','completed_negative','completed_mixed','completed_positive','failed_attempt','resolved'];
const isObject=(v:unknown):v is Record<string,unknown>=>v!==null&&typeof v==='object'&&!Array.isArray(v);
function check(ok:unknown):asserts ok{if(!ok)throw new Error('Saved evidence could not be validated. No substitute data is displayed.');}
const finite=(v:unknown):v is number=>typeof v==='number'&&Number.isFinite(v);
const integer=(v:unknown):v is number=>Number.isSafeInteger(v)&&Number(v)>=0;
const text=(v:unknown):v is string=>typeof v==='string'&&v.trim().length>0;
const close=(a:number,b:number)=>Math.abs(a-b)<=1e-9*Math.max(1,Math.abs(a),Math.abs(b));
function source(v:unknown):asserts v is SourcePin{check(isObject(v)&&text(v.path)&&integer(v.bytes)&&v.bytes>0&&typeof v.sha256==='string'&&/^[a-f0-9]{64}$/.test(v.sha256));}
function finiteTree(value:unknown,depth=0,budget={left:30000}){
 check(depth<=50&&--budget.left>=0);
 if(typeof value==='number')check(finite(value));
 else if(Array.isArray(value))for(const item of value)finiteTree(item,depth+1,budget);
 else if(isObject(value))for(const item of Object.values(value))finiteTree(item,depth+1,budget);
}
function metric(v:Metrics,n:number){check(isObject(v)&&v.images===n&&integer(v.correct)&&v.correct<=n&&finite(v.accuracy)&&close(v.accuracy,v.correct/n)&&finite(v.macro_recall)&&v.macro_recall>=0&&v.macro_recall<=1);}
function bounds(v:unknown):asserts v is [number,number]{check(Array.isArray(v)&&v.length===2&&v.every(finite)&&v[0]<=v[1]);}
function fixedInterval(v:Interval,point:number,confidence:number){check(isObject(v));bounds(v.bounds);check(v.confidence===confidence&&close(v.point,point)&&v.method==='basic'&&v.quantiles==='linear');}
function gateEffect(v:GateEffect){check(isObject(v)&&typeof v.passed==='boolean'&&finite(v.mean_macro_pp)&&finite(v.mean_accuracy_pp)&&finite(v.adjusted_lower_pp)&&v.conditional_on_trained_seeds===true);bounds(v.ci95_pp);check(v.adjusted_lower_pp<=v.ci95_pp[0]);}

export function validateStudies(raw:unknown):StudiesEnvelope{
 finiteTree(raw);check(isObject(raw)&&raw.schema==='leaflab_completed_studies_v1'&&raw.status==='complete'&&raw.live_inference===false&&raw.pooled_leaderboard===false);
 source(raw.source);check(isObject(raw.register)&&raw.register.schema==='leaflab_completion_register_v1'&&Array.isArray(raw.register.studies)&&raw.register.studies.length===3);
 const value=raw as unknown as StudiesEnvelope;const [tomato,fixed,adaptive]=value.register.studies;
 check(tomato.id==='tomato_case'&&fixed.id==='flowers_fixed'&&adaptive.id==='flowers_adaptive');
 check(tomato.task==='tomato_three_disease'&&tomato.population.images===138&&tomato.population.classes===3&&tomato.population.split==='exposed_development');
 check(tomato.population.source_support.PlantVillage===119&&tomato.population.source_support.PlantSeg===19);
 check(Array.isArray(tomato.runs)&&tomato.runs.length===4);
 const runKeys=new Set<string>();for(const run of tomato.runs){metric(run.metrics,138);check(run.arm==='compact'?run.seed===null:run.arm==='qwen_continuation'&&SEEDS.includes(run.seed as Seed));runKeys.add(run.arm+':'+run.seed);}
 check(runKeys.size===4);const p=tomato.paired_compact_vs_qwen43;check(isObject(p)&&Object.values(p).every(integer)&&Object.values(p).reduce((a,b)=>a+b,0)===138);
 check(tomato.runs.find(r=>r.arm==='compact')?.metrics.correct===p.both_correct+p.compact_only_correct&&tomato.runs.find(r=>r.seed===43)?.metrics.correct===p.both_correct+p.qwen43_only_correct);
 for(const key of Object.keys(expectedPop) as Population[]){
  const pop=fixed.populations[key],n=expectedPop[key];check(isObject(pop)&&pop.images===n);
  for(const arm of ['A','B','C','D'] as Arm[]){const row=pop.arms[arm];check(isObject(row)&&Array.isArray(row.seeds)&&row.seeds.length===3&&row.seeds.map(s=>s.seed).join(',')===SEEDS.join(','));for(const seed of row.seeds)metric(seed,n);
   for(const m of ['accuracy','macro_recall'] as MetricName[])check(isObject(row[m])&&finite(row[m].mean)&&row[m].mean>=0&&row[m].mean<=1&&close(row[m].mean,row.seeds.reduce((sum,r)=>sum+r[m],0)/3));}
  for(const id of CONTRASTS){const c=pop.contrasts[id];check(isObject(c));fixedInterval(c.macro_interval,c.mean_macro_difference,key==='canonical'?.9875:.95);fixedInterval(c.accuracy_interval,c.mean_accuracy_difference,.95);check(isObject(c.seed_photo_totals)&&integer(c.seed_photo_totals.corrections)&&integer(c.seed_photo_totals.regressions)&&c.seed_photo_totals.net_correct===c.seed_photo_totals.corrections-c.seed_photo_totals.regressions);}
 }
 check(adaptive.task==='flowers102'&&adaptive.population.images===1020&&adaptive.population.classes===102);
 check(Array.isArray(adaptive.runs)&&adaptive.runs.length===12);const unique=new Set<string>();
 for(const run of adaptive.runs){metric(run.metrics,1020);check(run.arm in POLICY_LABELS&&SEEDS.includes(run.seed));unique.add(run.arm+run.seed);}check(unique.size===12);
 const g=adaptive.gates;check(isObject(g)&&g.all_hurdles_passed===false&&typeof g.measurement.passed==='boolean'&&Array.isArray(g.measurement.stages)&&g.measurement.stages.length===3);
 for(const stage of g.measurement.stages)check(integer(stage.episodes)&&stage.episodes>0&&integer(stage.qualifying)&&stage.qualifying<=stage.episodes&&finite(stage.fraction)&&close(stage.fraction,stage.qualifying/stage.episodes));
 for(const key of ['additive','cubic'] as const){const c=g.selection.contrasts[key];check(isObject(c)&&typeof c.passed==='boolean'&&finite(c.mean_gain)&&finite(c.mean_range)&&c.mean_range>0&&Array.isArray(c.seed_gains)&&c.seed_gains.length===3&&c.seed_gains.every(finite));}
 for(const effect of Object.values(g.fixed_recognition))gateEffect(effect);for(const effect of Object.values(g.cost_recognition))gateEffect(effect);
 check(Object.keys(g.fixed_recognition).length===3&&Object.keys(g.cost_recognition).length===3);
 check(Array.isArray(adaptive.continuations)&&adaptive.continuations.length===3);
 const seen=new Set<number>();for(const continuation of adaptive.continuations){check(continuation.complete===true&&SEEDS.includes(continuation.seed)&&!seen.has(continuation.seed));seen.add(continuation.seed);
  for(const key of ['additive','nested','cubic']){const b=continuation.matched[key];check(isObject(b)&&[b.budget,b.random_cost,b.next_cost,b.residual].every(finite)&&integer(b.step)&&b.random_cost<=b.budget&&b.budget<b.next_cost&&close(b.residual,b.budget-b.random_cost));}}
 return value;
}

export function validateCatalog(raw:unknown):CatalogEnvelope{
 finiteTree(raw);check(isObject(raw)&&raw.schema==='leaflab_research_catalog_v1'&&raw.status==='complete'&&raw.live_inference===false&&raw.pooled_leaderboard===false);source(raw.source);
 const value=raw as unknown as CatalogEnvelope;check(Array.isArray(value.studies)&&value.studies.length===38);const ids=new Set<string>();
 for(const row of value.studies){check(isObject(row)&&typeof row.id==='string'&&/^[a-z][a-z0-9_]+$/.test(row.id)&&!ids.has(row.id)&&text(row.title)&&text(row.claim)&&text(row.population)&&['tomato','flowers','historical'].includes(row.task)&&statuses.includes(row.status));ids.add(row.id);
  check(Array.isArray(row.limitations)&&row.limitations.every(text)&&Array.isArray(row.sources)&&row.sources.length>0&&Array.isArray(row.metrics));for(const s of row.sources)source(s);
  for(const m of row.metrics)check(text(m.id)&&text(m.label)&&finite(m.value)&&text(m.unit)&&text(m.population)&&row.sources.some(s=>s.id===m.source_id)&&text(m.locator));}
 return value;
}

type QueryResult={notice?:string};
function pick<T extends string>(p:URLSearchParams,key:string,allowed:readonly T[],fallback:T,notes:string[]):T{
 const values=p.getAll(key);if(!values.length)return fallback;
 if(values.length===1&&allowed.includes(values[0] as T))return values[0] as T;
 notes.push(key);return fallback;
}
const note=(values:string[])=>values.length?'Unsupported selectors were reset: '+[...new Set(values)].join(', ')+'.':undefined;
const unknown=(p:URLSearchParams,keys:string[],notes:string[])=>{if([...p.keys()].some(k=>!keys.includes(k)))notes.push('unknown fields');};
export type FixedSelectors=QueryResult&{population:'canonical'|'exact'|'candidate';contrast:'b-a'|'c-a'|'c-b'|'c-d';mode:'effects'|'control'|'scores';score:MetricName;seed:'mean'|'17'|'29'|'43';scale:'overview'|'detail'};
export function fixedSelectors(p:URLSearchParams):FixedSelectors{
 const n:string[]=[];unknown(p,['population','contrast','mode','score','seed','scale'],n);
 const population=pick(p,'population',['canonical','exact','candidate'],'canonical',n),mode=pick(p,'mode',['effects','control','scores'],'effects',n);
 let contrast=pick(p,'contrast',['b-a','c-a','c-b','c-d'],mode==='control'?'c-d':'b-a',n);
 if(mode==='control'&&!['c-b','c-d'].includes(contrast)){contrast='c-d';n.push('control contrast');}
 let score=pick(p,'score',['macro_recall','accuracy'],'macro_recall',n),scale=pick(p,'scale',['overview','detail'],'overview',n);
 if(mode==='control'&&score!=='macro_recall'){score='macro_recall';n.push('control metric');}
 if(scale==='detail'&&!['c-b','c-d'].includes(contrast)){scale='overview';n.push('detail scale');}
 return {population,contrast,mode,score,seed:pick(p,'seed',['mean','17','29','43'],'mean',n),scale,notice:note(n)};
}
export function fixedPath(current:FixedSelectors,patch:Partial<FixedSelectors>){const p=new URLSearchParams();for(const k of ['population','contrast','mode','score','seed','scale'] as const)p.set(k,String(patch[k]??current[k]));const s=fixedSelectors(p);return '/evidence/fixed?'+new URLSearchParams(Object.fromEntries(['population','contrast','mode','score','seed','scale'].map(k=>[k,String(s[k as keyof FixedSelectors])])));}
export function tomatoModel(v:StudiesEnvelope){const t=v.register.studies[0],p=t.paired_compact_vs_qwen43;return {study:t,population:t.population.images,net:p.compact_only_correct-p.qwen43_only_correct,
 outcomes:[{id:'both_correct',label:'Shared success',count:p.both_correct},{id:'compact_only',label:'Correction',count:p.compact_only_correct},{id:'qwen_only',label:'Regression',count:p.qwen43_only_correct},{id:'both_wrong',label:'Shared failure',count:p.both_wrong}],
 models:t.runs.map(r=>({id:r.id,arm:r.arm,seed:r.seed,label:r.arm==='compact'?'Retained Compact':'Qwen continuation '+r.seed,correct:r.metrics.correct,accuracy:r.metrics.accuracy*100,macro_recall:r.metrics.macro_recall*100}))};}
export function fixedModel(v:StudiesEnvelope,s:FixedSelectors){
 const study=v.register.studies[1],key=({canonical:'canonical',exact:'exact_sensitivity',candidate:'candidate_sensitivity'} as const)[s.population],p=study.populations[key];
 const rows:EffectRow[]=CONTRASTS.map(id=>{const c=p.contrasts[id],interval=s.score==='macro_recall'?c.macro_interval:c.accuracy_interval;return {id:id.toLowerCase(),label:id.replace('-',' − '),point:interval.point*100,low:interval.bounds[0]*100,high:interval.bounds[1]*100,confidence:interval.confidence,role:key==='canonical'&&s.score==='macro_recall'?'Primary 98.75% two-sided basic bootstrap':'Descriptive 95% two-sided basic bootstrap',unit:'pp'};});
 const allSeedRows=(['A','B','C','D'] as Arm[]).flatMap(arm=>p.arms[arm].seeds.map(r=>({...r,id:arm+':'+r.seed,arm,macro_recall:r.macro_recall*100,accuracy:r.accuracy*100})));
 const scoreRows=s.seed==='mean'?(['A','B','C','D'] as Arm[]).map(arm=>({id:arm+':mean',arm,seed:'mean' as const,images:p.images,correct:null,macro_recall:p.arms[arm].macro_recall.mean*100,accuracy:p.arms[arm].accuracy.mean*100})):allSeedRows.filter(r=>r.seed===Number(s.seed));
 return {study,population:key,images:p.images,rows,selected:s.contrast,paired:key==='canonical'?p.contrasts[s.contrast.toUpperCase() as Contrast].seed_photo_totals:null,scoreRows,allSeedRows,pairingResolved:false,
 scope:p.images+' official-test photographs · 102 classes · three fitted seeds · '+(key==='canonical'?'canonical':'same-prediction sensitivity')};
}

export function adaptiveSelectors(p:URLSearchParams){const n:string[]=[];unknown(p,['gate','cost_view','seed','method','bench_mode','bench_metric','bench_seed','bench_arm'],n);const gate=pick(p,'gate',['measurement','selection','recognition','cost'],'measurement',n),cost_view=pick(p,'cost_view',['benefit','brackets'],'benefit',n);
 let seed=pick(p,'seed',['all','17','29','43'],'all',n),method=pick(p,'method',['all','a','n','c'],'all',n);if((gate!=='cost'||cost_view!=='brackets')&&(seed!=='all'||method!=='all')){seed='all';method='all';n.push('bracket filters');}
 return {gate,cost_view,seed,method,notice:note(n)};}
export type AdaptiveSelectors=ReturnType<typeof adaptiveSelectors>;
export function adaptiveModel(v:StudiesEnvelope){const a=v.register.studies[2],g=a.gates;return {study:a,measurement:g.measurement,selection:g.selection,recognition:Object.entries(g.fixed_recognition).map(([id,row])=>({id,...row})),cost:Object.entries(g.cost_recognition).map(([id,row])=>({id,...row})),allPassed:g.all_hurdles_passed};}
export function adaptiveBrackets(v:StudiesEnvelope,filter:{seed?:string;method?:string}={}){return v.register.studies[2].continuations.flatMap(r=>['additive','nested','cubic'].map((method,i)=>{const b=r.matched[method];return {id:r.seed+'-'+['a','n','c'][i],seed:r.seed,method:['a','n','c'][i],label:method,budget:b.budget,previous:b.random_cost,next:b.next_cost,step:b.step,residual:b.residual};})).filter(r=>(!filter.seed||filter.seed==='all'||r.seed===Number(filter.seed))&&(!filter.method||filter.method==='all'||r.method===filter.method));}

const methods=['adaptive:R','adaptive:A','adaptive:N','adaptive:C_cubic','bridge:VM','bridge:REL'];
const methodShort:Record<string,string>={'adaptive:R':'R','adaptive:A':'A','adaptive:N':'N','adaptive:C_cubic':'C','bridge:VM':'VM','bridge:REL':'REL'};
export function bridgeSelectors(p:URLSearchParams){const n:string[]=[];unknown(p,['view','contrast','metric','seed'],n);let view=pick(p,'view',['primary','exploratory','endpoints','execution'],'primary',n),metric=pick(p,'metric',['accuracy','nll'],'accuracy',n);
 let contrast=pick(p,'contrast',['n-vm','n-rel','vm-r','vm-a','vm-c','rel-r','rel-a','rel-c','rel-vm'],view==='exploratory'?'rel-vm':'n-vm',n);
 if(metric==='nll'&&!(view==='endpoints'||view==='exploratory'&&contrast==='rel-vm')){view='primary';metric='accuracy';contrast='n-vm';n.push('NLL view');}
 if(view==='primary'&&!['n-vm','n-rel'].includes(contrast)){contrast='n-vm';n.push('primary contrast');}
 if(view==='exploratory'&&['n-vm','n-rel'].includes(contrast)){contrast='rel-vm';n.push('exploratory contrast');}
 return {view,metric,contrast,seed:pick(p,'seed',['mean','17','29','43'],'mean',n),notice:note(n)};
}
export type BridgeSelectors=ReturnType<typeof bridgeSelectors>;
export function bridgeModel(v:StudiesEnvelope,s:BridgeSelectors){
 const raw=v.supplements?.flowers_adaptive_bridge;if(!isObject(raw)||raw.status==='unavailable')return null;
 finiteTree(raw);const b=raw as unknown as Bridge;check(b.schema==='leaflab_bridge_projection_v1'&&b.status==='complete'&&b.sample_count===1020&&b.prediction_count===18360&&b.new_fits===6&&b.reused_endpoints===12);source(b.source);
 check(Array.isArray(b.method_metrics)&&b.method_metrics.length===6&&b.method_metrics.map(r=>r.method).join('|')===methods.join('|')&&Array.isArray(b.per_seed_metrics)&&b.per_seed_metrics.length===18&&Array.isArray(b.contrasts)&&b.contrasts.length===9);
 for(const row of b.contrasts){check(methods.includes(row.left)&&methods.includes(row.right));for(const i of [row.macro_recall_delta_pp,row.nll_delta]){check(finite(i.point));bounds(i.nominal95);}if(row.role==='primary')bounds(row.macro_recall_delta_pp.primary975);}
 const role=s.view==='exploratory'?'exploratory':'primary';
 const rows:EffectRow[]=b.contrasts.filter(r=>r.role===role&&(s.metric!=='nll'||r.left==='bridge:REL'&&r.right==='bridge:VM')).map(r=>{const i=s.metric==='nll'?r.nll_delta:r.macro_recall_delta_pp,interval=role==='primary'?i.primary975!:i.nominal95;return {id:(methodShort[r.left]+'-'+methodShort[r.right]).toLowerCase(),label:methodShort[r.left]+' − '+methodShort[r.right],point:i.point,low:interval[0],high:interval[1],confidence:role==='primary'?.975:.95,role:role==='primary'?'Primary 97.5% percentile':'Exploratory 95% percentile',unit:s.metric==='nll'?'NLL':'pp'};});
 const endpoints=b.method_metrics.map(r=>({id:r.method,label:methodShort[r.method],origin:r.method.startsWith('bridge:')?'New fit':'Reused endpoint',accuracy:r.accuracy.point*100,nll:r.nll.point,seeds:b.per_seed_metrics.filter(x=>x.method===r.method)}));
 return {raw:b,rows,selected:s.contrast,domain:s.metric==='nll'?[-.025,.005] as [number,number]:role==='primary'?[-3.5,.5] as [number,number]:[-1,3] as [number,number],unit:s.metric==='nll'?'NLL':'pp',endpoints,
 execution:{fits:b.costs.new_measured_execution_seconds,shared:b.costs.new_shared_seconds,total:b.costs.new_physical_seconds,billed:b.costs.actual_billed_wall_seconds},scope:'1,020 exposed validation photographs · three trained seeds · separate 60-epoch supplement'};
}

export type AtlasFilter={q:string;task:string;statuses:string[];order:string};
export function atlasSelectors(p:URLSearchParams):AtlasFilter&QueryResult{const n:string[]=[];unknown(p,['q','task','status','order'],n);const task=pick(p,'task',['all','tomato','flowers','historical'],'all',n),order=pick(p,'order',['catalog','date_asc','date_desc','title_asc','title_desc'],'catalog',n);
 const q=p.getAll('q').length<=1?(p.get('q')??'').slice(0,200):'';let selected=(p.get('status')??'').split(',').filter(Boolean);if(p.getAll('status').length>1||selected.some(x=>!statuses.includes(x))){selected=[];n.push('status');}return {q,task,statuses:selected,order,notice:note(n)};}
export function filterAtlas(v:CatalogEnvelope,f:AtlasFilter){const q=f.q.toLocaleLowerCase().trim();const rows=v.studies.filter(r=>(f.task==='all'||r.task===f.task)&&(!f.statuses.length||f.statuses.includes(r.status))&&(!q||[r.id,r.title,r.claim,r.population,...r.limitations,...r.sources.map(x=>x.path),...r.metrics.map(x=>x.locator)].join(' ').toLocaleLowerCase().includes(q)));
 if(f.order!=='catalog'){const key=f.order.startsWith('date')?'date':'title',direction=f.order.endsWith('desc')?-1:1;rows.sort((a,b)=>direction*a[key].localeCompare(b[key]));}return rows;}
export function fullExport(study:'catalog'|'all'|'tomato_case'|'flowers_fixed'|'flowers_adaptive',format:'json'|'csv'){return study==='catalog'?'/api/research-catalog/export?format='+format:'/api/completed-studies/export?format='+format+'&study='+study;}
export function methodDefinition(context:string,arm:string,layer:string){const fixed=context==='fixed',tomato=context==='tomato',selected=['a','b','c','d'].includes(arm)?arm:'b';return {
 version:'contact-methods-v1',context:tomato?'tomato':fixed?'fixed':'adaptive',arm:selected.toUpperCase(),layer:layer==='deployment'?'deployment':'training',origin:'schematic',
 view:fixed&&selected==='a'?'absent':'matched',relative:fixed&&selected==='d'?'disrupted':fixed&&selected==='c'?'matched':'absent',
 totalParameters:tomato?1223465:1114194,trainableParameters:tomato?null:fixed?953474:1114194,capturedInputs:!tomato,
 studentCalls:1,teacherCalls:layer==='deployment'?0:null,controllerCalls:layer==='deployment'?0:null,
 mixture:'0.5 × overview probabilities + 0.5 × pooled-detail probabilities',
 note:tomato?'Separate Tomato checkpoint. Captured branch inputs are not exposed.':fixed?'D disrupts detail pairing only inside R. V stays matched.':'Fixed epoch 60, 5,100 updates. All student parameters train; BatchNorm statistics remain frozen. Teacher/controller are training-only.'};}
