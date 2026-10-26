import {useId, type ReactNode} from 'react';
import type {PageProps} from '../types';
import {fullExport, type EffectRow, type SourcePin} from './data';
import {formatEffect,formatEffectInterval} from './presentation';

export const number=(v:number,digits=4)=>v.toLocaleString('en-US',{maximumFractionDigits:digits});
export const signed=(v:number,digits=4)=>(v>0?'+':'')+number(v,digits);
export const percent=(v:number,digits=4)=>number(v,digits)+'%';

export function PageHead({kicker,title,children}:{kicker:string;title:string;children?:ReactNode}){
 return <header className="ev-head"><p className="ev-kicker">{kicker}</p><h1 tabIndex={-1}>{title}</h1>{children&&<p className="ev-deck">{children}</p>}</header>;
}
export function Notice({children}:{children?:ReactNode}){return children?<p className="ev-notice" role="status">{children}</p>:null;}
export function Tabs({label,items,value,onChange}:{label:string;items:Array<[string,string]>;value:string;onChange:(value:string)=>void}){
 return <div className="ev-tabs" role="group" aria-label={label}>{items.map(([id,text])=><button key={id} type="button" aria-pressed={value===id} onClick={()=>onChange(id)}>{text}</button>)}</div>;
}
export function Select({label,value,items,onChange}:{label:string;value:string;items:Array<[string,string]>;onChange:(value:string)=>void}){
 return <label className="ev-select">{label}<select value={value} onChange={e=>onChange(e.target.value)}>{items.map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label>;
}
export function FullExports({study,label='Full study'}:{study:Parameters<typeof fullExport>[0];label?:string}){
 return <div className="ev-exports"><span>{label} — unfiltered</span><a href={fullExport(study,'json')} download>JSON ↗</a><a href={fullExport(study,'csv')} download>CSV ↗</a></div>;
}
export function SourceBlock({source,label='Pinned source'}:{source:SourcePin;label?:string}){
 return <details className="ev-source"><summary>{label}</summary><dl><dt>Path</dt><dd>{source.path}</dd><dt>Bytes</dt><dd>{source.bytes}</dd><dt>SHA-256</dt><dd>{source.sha256}</dd></dl></details>;
}
export function Margin({eyebrow='Evidence margin',title,children}:{eyebrow?:string;title:string;children:ReactNode}){
 return <aside className="ev-margin"><p className="ev-kicker">{eyebrow}</p><h2>{title}</h2>{children}</aside>;
}
export function ReceiptButton({props,id,title,task,population,summary,data,source,study,origin='saved'}:{props:PageProps;id:string;title:string;task:string;population:string;summary:string;data:unknown;source:unknown;study:Parameters<typeof fullExport>[0];origin?:'saved'|'schematic'}){
 return <button type="button" className="ev-pull" data-receipt-id={id} onClick={()=>props.onReceipt({id,title,origin,task,population,summary,
  data:{record:data,selection:Object.fromEntries(props.query),returnTo:props.route+(props.query.size?'?'+props.query.toString():'')},source,
  exportLinks:[{label:'Complete JSON',href:fullExport(study,'json')},{label:'Complete CSV',href:fullExport(study,'csv')}]})}>Pull receipt ↗</button>;
}
export function Exact({value,unit=''}:{value:number|null|undefined;unit?:string}){return value===null||value===undefined?<span>Not supplied</span>:<span className="ev-exact" title={String(value)}>{number(value,8)}{unit}</span>;}

/** Every plotted number has an adjacent exact HTML representation. */
export function EffectPlot({rows,domain,axisTicks,axisTickUnit=true,sharedAxis=false,selected,onSelect,title='Paired differences',unit='pp',requirement,presentation='exact',context='',showExactTable=true}:{rows:EffectRow[];domain:[number,number];axisTicks?:number[];axisTickUnit?:boolean;sharedAxis?:boolean;selected?:string;onSelect?:(id:string)=>void;title?:string;unit?:string;requirement?:number;presentation?:'exact'|'teaching'|'compact';context?:string;showExactTable?:boolean}){
 const id=useId(),[low,high]=domain,x=(v:number)=>44+((v-low)/(high-low))*520,aligned=presentation==='teaching'||sharedAxis;
 const ticks=[...new Set(axisTicks??[low,(low+high)/2,high])].filter(t=>Number.isFinite(t)&&t>=low&&t<=high);if(aligned&&low<0&&high>0&&!ticks.includes(0))ticks.push(0);ticks.sort((a,b)=>a-b);
 const beyond=rows.some(r=>r.low<low||r.high>high||r.adjusted!==undefined&&(r.adjusted<low||r.adjusted>high));
 return <section className={'ev-effects'+(presentation==='teaching'?' ev-effects-pilot':'')} data-shared-axis={sharedAxis||undefined} aria-label={title}><div className="ev-axis-title"><h3>{title}</h3><span>{unit==='NLL'?'NLL · lower is better':'Percentage points · zero = no difference'}</span></div>
  {!axisTickUnit&&<p className="ev-axis-caption">Difference in {unit==='pp'?'percentage points (pp)':unit}</p>}
  <div className="ev-axis-grid"><span/><div><svg className="ev-axis" preserveAspectRatio={aligned?'none':undefined} viewBox="0 0 610 22" role="img" aria-labelledby={id}><title id={id}>{`${title}, shared axis ${low} to ${high} ${unit}. Exact values follow.`}</title><line x1="44" x2="564" y1="13" y2="13"/>{ticks.map(t=><line key={t} x1={x(t)} x2={x(t)} y1="9" y2="18"/>)}</svg><div className="ev-axis-labels" data-tick-units={axisTickUnit?undefined:false}>{ticks.map(t=><span key={t} data-axis-role={t===low?'low':t===high?'high':t===0?'zero':'middle'} style={aligned?{position:'absolute',left:x(t)/610*100+'%',transform:'translateX(-50%)'}:undefined}>{t===0?'0':signed(t)}{axisTickUnit?' '+unit:''}</span>)}</div></div><span/></div>
  {requirement!==undefined&&<p className="ev-requirement-label">Vermilion rule: frozen requirement {signed(requirement)} {unit}</p>}
  {rows.map(row=><div className={'ev-effect-row '+(selected===row.id?'is-selected':'')} data-effect-id={row.id} key={row.id}>
   {onSelect?<button type="button" className="ev-effect-label" aria-pressed={selected===row.id} aria-label={presentation==='teaching'?`${row.label}: ${row.point} ${row.unit}, interval ${row.low} to ${row.high}; ${row.role}. ${context}`:undefined} onClick={()=>onSelect(row.id)}>{row.label}<small>{presentation==='teaching'?({'b-a':'View matched / global','c-a':'Relative / global','c-b':'Relative / view matched','c-d':'Relative / disrupted'}[row.id]):row.role}</small></button>:<div className="ev-effect-label">{row.label}<small>{presentation==='teaching'?({'b-a':'View matched / global','c-a':'Relative / global','c-b':'Relative / view matched','c-d':'Relative / disrupted'}[row.id]):row.role}</small></div>}
   <svg preserveAspectRatio={aligned?'none':undefined} viewBox="0 0 610 50" aria-hidden="true"><line className="ev-zero" x1={x(0)} x2={x(0)} y1="0" y2="50"/>{requirement!==undefined&&<line data-requirement={requirement} className="ev-requirement-rule" x1={x(requirement)} x2={x(requirement)} y1="0" y2="50"/>}<line className="ev-ci" x1={x(Math.max(low,row.low))} x2={x(Math.min(high,row.high))} y1="25" y2="25"/>{[row.low,row.high].map((n,i)=><line className="ev-cap" key={i} x1={x(Math.min(high,Math.max(low,n)))} x2={x(Math.min(high,Math.max(low,n)))} y1="17" y2="33"/>)}<circle cx={x(Math.min(high,Math.max(low,row.point)))} cy="25" r="5"/>{row.adjusted!==undefined&&<path className="ev-adjusted" d={`M${x(Math.max(low,Math.min(high,row.adjusted)))} 36 l-5 8 h10 z`}/>}</svg>
   <div className="ev-effect-numbers"><strong title={String(row.point)}>{presentation!=='exact'?formatEffect(row.point):signed(row.point,6)} {row.unit}</strong><span title={String(row.low)+' / '+String(row.high)}>{presentation!=='exact'?formatEffectInterval(row.low,row.high):'['+signed(row.low,6)+', '+signed(row.high,6)+']'}</span>{row.adjusted!==undefined&&<small>▲ adjusted lower {signed(row.adjusted,6)} pp</small>}</div>
  </div>)}{beyond&&<p className="ev-notice">An interval extends beyond this display ruler; full unclipped values remain in the table.</p>}
  {showExactTable&&<details className="ev-exact-table"><summary>Exact difference and interval table</summary><div className="ev-table-scroll"><table><caption>{title} — no recomputed intervals</caption><thead><tr><th>Contrast</th><th>Point</th><th>Lower</th><th>Upper</th><th>Confidence / role</th><th>Unit</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><th>{r.label}</th><td>{String(r.point)}</td><td>{String(r.low)}</td><td>{String(r.high)}</td><td>{percent(r.confidence*100)} · {r.role}</td><td>{r.unit}</td></tr>)}</tbody></table></div></details>}
 </section>;
}
export function ScoreRail({value,label}:{value:number;label:string}){return <span className="ev-score-rail" aria-label={label+' '+String(value)+' percent'}><span style={{width:Math.max(0,Math.min(100,value))+'%'}}/></span>;}
