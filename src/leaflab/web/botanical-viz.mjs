import {escape as e} from './view.mjs';

const finite=v=>typeof v==='number'&&Number.isFinite(v);
const units=new Set(['%','percentage_points','count','ms','seconds']);
const number=value=>new Intl.NumberFormat('en',{maximumFractionDigits:4}).format(value);
const display=(value,unit)=>number(value)+(unit==='%'?'%':unit==='percentage_points'?' pp':unit==='count'?'':' '+unit);
const exact=(value,unit)=>String(value)+(unit==='%'?'%':unit==='percentage_points'?' pp':unit==='count'?'':' '+unit);
const missing=title=>'<section class="chart-unavailable"><h3>'+e(title)+'</h3><p>Visualization unavailable. Missing or invalid values are not zero.</p></section>';
const palette=['#13b981','#3283f6','#8b5cf6','#0aa9c2','#db9d20','#d75683','#5266cf','#789644'];
const loss='#c96847';
let serial=0;
const color=(row,index)=>row.value<0?loss:palette[index%palette.length];
const colorClass=(row,index)=>row.value<0?'viz-loss viz-negative':'viz-color-'+index%palette.length;
const detail=(row,unit,scope)=>row.label+': '+exact(row.value,unit)+'. '+
 (row.low===undefined?'':'Reported bounds '+exact(row.low,unit)+' to '+exact(row.high,unit)+'. ')+scope;
const item=(row,unit,scope,tooltip)=>' data-viz-item="" data-viz-key="'+e(row.id)+'" data-viz-detail="'+e(detail(row,unit,scope))+'"'+
 ' aria-describedby="'+tooltip+'"';
const swatch=(fill)=>'<svg class="viz-swatch" width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" focusable="false"><circle cx="6" cy="6" r="5" fill="'+fill+'"/></svg>';
const feedback=(tooltip)=>'<div class="viz-feedback"><p class="viz-readout" data-viz-readout="" aria-live="polite">Hover or focus a series to inspect it. Select a series or table row to keep it highlighted; Escape clears.</p>'+
 '<div class="viz-tooltip" id="'+tooltip+'" data-viz-tooltip="" role="tooltip" hidden></div></div>';

export function botanicalArtwork(){
 return '<svg class="botanical-art" viewBox="0 0 400 260" aria-hidden="true" focusable="false"><g fill="none" stroke="currentColor" stroke-width="1.2">'+
  '<circle cx="230" cy="134" r="104" opacity=".12"/><circle cx="230" cy="134" r="78" opacity=".12"/><path d="M98 270Q180 162 277 24" stroke-width="2"/>'+
  '<path d="M178 165C117 161 106 117 111 75C166 83 195 113 178 165Z" fill="#167853" stroke="#77d9a4"/><path d="M178 165L116 82M165 146L125 139M153 126L145 94" stroke="#9cddb4"/>'+
  '<path d="M203 129C192 81 217 43 269 22C275 79 256 120 203 129Z" fill="#239761" stroke="#a5e8c2"/><path d="M203 129L266 27M220 101L255 88M234 78L232 47" stroke="#c3f0d4"/>'+
  '<path d="M153 205C186 145 237 152 287 171C254 215 213 236 153 205Z" fill="#0c5d44" stroke="#77c69e"/><path d="M153 205L280 173M199 194L214 172M230 186L251 201" stroke="#9cddb4"/>'+
  '<path d="M246 80C283 56 312 72 341 104C303 127 275 124 246 80Z" fill="#144c39" stroke="#5cb78a"/><path d="M248 81L337 102"/>'+
  '<path d="M309 177v18m-9-9h18M93 151v12m-6-6h12" opacity=".4"/><circle cx="313" cy="52" r="3" fill="currentColor" opacity=".6"/><circle cx="104" cy="208" r="2" fill="currentColor" opacity=".6"/></g></svg>';
}

// Pure presentation: values arrive from an authenticated response. Charts never
// combine populations, estimate missing data, or replace the exact table.
export function renderValueBars({title,rows,unit,scope,tableOpen=false}){
 if(!units.has(unit)||!Array.isArray(rows)||rows.length===0||rows.length>120||typeof scope!=='string'||!scope.trim()||typeof title!=='string'||
    rows.some(row=>!row||typeof row.id!=='string'||!row.id||typeof row.label!=='string'||!row.label||!finite(row.value)||
     unit==='%'&&(row.value<0||row.value>100)||
     (row.low!==undefined||row.high!==undefined)&&(!finite(row.low)||!finite(row.high)||row.low>row.high))||
    new Set(rows.map(row=>row.id)).size!==rows.length)return missing(title);
 const values=rows.flatMap(row=>[row.value,row.low??row.value,row.high??row.value]);
 const low=Math.min(0,...values),high=Math.max(unit==='%'?100:1,...values),span=high-low;
 if(!finite(span)||span<=0)return missing(title);
 const chartId='leaflab-viz-'+(++serial),tooltip=chartId+'-tooltip';
 const x=value=>238+(value-low)/span*390,zero=x(0),height=rows.length*52+52;
 const columns=unit==='%'&&rows.length<=8&&low===0&&high===100;
 let svg;
 if(columns){
  const band=680/rows.length,width=Math.min(86,band*.58),base=258,plotHeight=216;
  const y=value=>base-value/100*plotHeight;
  const grid=[0,25,50,75,100].map(value=>'<g class="viz-grid"><path d="M52 '+y(value)+'H736" fill="none" stroke="#dce5ef"/><text class="viz-tick" x="42" y="'+(y(value)+4)+'" text-anchor="end">'+value+'%</text></g>').join('');
  const marks=rows.map((row,i)=>{
   const left=56+i*band+(band-width)/2,center=left+width/2,top=y(row.value),fill=color(row,i);
   const label=row.label.length>23?row.label.slice(0,21)+'…':row.label;
   return '<g class="viz-series"'+item(row,unit,scope,tooltip)+'><title>'+e(detail(row,unit,scope))+'</title>'+
    '<rect class="viz-track" x="'+left+'" y="42" width="'+width+'" height="'+plotHeight+'" rx="8" fill="#eef3fb"/>'+
    '<rect class="viz-bar '+colorClass(row,i)+'" data-value="'+e(row.value)+'" data-orientation="vertical" data-series-color="'+fill+'" x="'+left+'" y="'+top+'" width="'+width+'" height="'+(base-top)+'" rx="7" fill="'+fill+'"/>'+
    (row.low===undefined?'':'<path class="viz-whisker" d="M'+center+' '+y(row.low)+'V'+y(row.high)+'M'+(center-6)+' '+y(row.low)+'h12M'+(center-6)+' '+y(row.high)+'h12"/>')+
    '<text class="viz-value" x="'+center+'" y="'+Math.max(20,top-11)+'" text-anchor="middle">'+e(display(row.value,unit))+'</text>'+
    '<text class="viz-label viz-column-label" x="'+center+'" y="281" text-anchor="middle">'+e(label)+'</text></g>';
  }).join('');
  svg='<svg class="viz-columns" viewBox="0 0 760 310" role="img" aria-label="'+e(title+'; zero to 100 percent. Explore the labeled series controls and exact table.')+'" data-scale-low="0" data-scale-high="100"><title>'+e(title)+'</title>'+grid+marks+'</svg>';
 }else{
  const ticks=[...new Set([low,low+span*.25,low+span*.5,low+span*.75,high,0])].sort((a,b)=>a-b);
  const grid=ticks.map(value=>'<g class="viz-grid"><path d="M'+x(value)+' 8V'+(height-30)+'" fill="none" stroke="#dce5ef"/><text class="viz-tick" x="'+x(value)+'" y="'+(height-8)+'" text-anchor="middle">'+e(display(value,unit))+'</text></g>').join('');
  const marks=rows.map((row,i)=>{
   const y=i*52+14,label=row.label.length>31?row.label.slice(0,29)+'…':row.label,end=x(row.value),fill=color(row,i);
   return '<g class="viz-series"'+item(row,unit,scope,tooltip)+'><title>'+e(detail(row,unit,scope))+'</title><text x="0" y="'+(y+19)+'" class="viz-label">'+e(label)+'</text>'+
    '<rect class="viz-track" x="238" y="'+y+'" width="390" height="28" rx="6"/>'+
    '<rect class="viz-bar '+colorClass(row,i)+'" data-value="'+e(row.value)+'" data-orientation="horizontal" data-series-color="'+fill+'" x="'+Math.min(zero,end)+'" y="'+y+'" width="'+Math.abs(end-zero)+'" height="28" rx="6" fill="'+fill+'"/>'+
    (row.low!==undefined?'<path class="viz-whisker" d="M'+x(row.low)+' '+(y+14)+'H'+x(row.high)+'M'+x(row.low)+' '+(y+8)+'v12M'+x(row.high)+' '+(y+8)+'v12"/>':'')+
    '<circle cx="'+end+'" cy="'+(y+14)+'" r="3" fill="'+fill+'"/>'+
    '<text x="642" y="'+(y+19)+'" class="viz-value">'+e(display(row.value,unit))+'</text></g>';
  }).join('');
  svg='<svg viewBox="0 0 780 '+height+'" role="img" aria-label="'+e(title+'; exact values in the following table')+'" data-scale-low="'+e(low)+'" data-scale-high="'+e(high)+'"><title>'+e(title)+'</title>'+grid+marks+
   '<path class="viz-axis" d="M'+zero+' 5V'+(height-30)+'"/></svg>';
 }
 const legend=rows.map((row,i)=>'<button type="button" class="viz-series-button"'+item(row,unit,scope,tooltip)+' aria-pressed="false">'+swatch(color(row,i))+'<span>'+e(row.label)+'</span><strong>'+e(display(row.value,unit))+'</strong></button>').join('');
 const compact=rows.map((row,i)=>{
  const end=x(row.value)-238,start=zero-238;
  return '<div class="viz-compact-row" data-viz-key="'+e(row.id)+'" data-compact-value="'+e(row.value)+'"><div class="viz-compact-label"><button type="button" class="viz-series-button"'+item(row,unit,scope,tooltip)+' aria-pressed="false">'+swatch(color(row,i))+'<span>'+e(row.label)+'</span></button><strong>'+e(display(row.value,unit))+'</strong></div>'+
   '<svg viewBox="0 0 390 24" aria-hidden="true" focusable="false"><rect class="viz-track" width="390" height="24" rx="5"/><rect class="viz-bar '+colorClass(row,i)+'" x="'+Math.min(start,end)+'" y="0" width="'+Math.abs(end-start)+'" height="24" rx="5" fill="'+color(row,i)+'"/>'+
   '<path class="viz-axis" d="M'+start+' 0v24"/>'+(row.low!==undefined?'<path class="viz-whisker" d="M'+(x(row.low)-238)+' 12H'+(x(row.high)-238)+'M'+(x(row.low)-238)+' 6v12M'+(x(row.high)-238)+' 6v12"/>':'')+'</svg>'+
   (row.low!==undefined?'<p class="viz-compact-bounds">Reported bounds: '+e(exact(row.low,unit)+' to '+exact(row.high,unit))+'</p>':'')+'</div>';
 }).join('');
 return '<figure class="botanical-chart viz-interactive" data-viz-chart="'+chartId+'"><figcaption><h3>'+e(title)+'</h3><p>'+e(scope)+'</p></figcaption>'+
  '<div class="viz-canvas">'+svg+'</div><div class="viz-legend" aria-label="Explore chart series">'+legend+'</div><div class="viz-compact">'+compact+'</div>'+feedback(tooltip)+
  '<details class="chart-table"'+(tableOpen===true?' open':'')+'><summary>Exact values &amp; accessible table</summary><div class="completed-scroll" role="region" tabindex="0" aria-label="'+e(title)+'"><table><caption>'+e(title+' · '+scope)+'</caption><thead><tr><th scope="col">Condition</th><th scope="col">Value ('+e(unit)+')</th><th scope="col">Reported bounds, if present</th></tr></thead><tbody>'+
  rows.map((row,i)=>'<tr data-chart-row="'+e(row.id)+'" data-viz-key="'+e(row.id)+'"><th scope="row"><button type="button" class="viz-series-button viz-table-button"'+item(row,unit,scope,tooltip)+' aria-pressed="false">'+swatch(color(row,i))+'<span>'+e(row.label)+'</span></button></th><td data-exact-value="'+e(row.value)+'">'+e(exact(row.value,unit))+'</td><td>'+e(row.low===undefined?'Not supplied':exact(row.low,unit)+' to '+exact(row.high,unit))+'</td></tr>').join('')+'</tbody></table></div></details></figure>';
}

export function renderPairedBalance({title,counts,scope}){
 if(!counts||!['corrections','regressions'].every(key=>Number.isSafeInteger(counts[key])&&counts[key]>=0)||
    typeof title!=='string'||typeof scope!=='string'||!scope.trim()||
    counts.net_correct!==undefined&&counts.net_correct!==counts.corrections-counts.regressions)return missing(title);
 const net=counts.corrections-counts.regressions,total=counts.corrections+counts.regressions;
 if(!Number.isSafeInteger(total))return missing(title);
 const chartId='leaflab-viz-'+(++serial),tooltip=chartId+'-tooltip';
 const rows=[{id:'corrected',label:'Corrections · gained correct',value:counts.corrections},{id:'regressed',label:'Regressions · lost correct',value:counts.regressions}];
 const arcs=total===0?'':rows.map((row,i)=>{
  const fraction=row.value/total*100,offset=i===0?0:-counts.corrections/total*100;
  return '<g class="viz-series"'+item(row,'count',scope,tooltip)+'><title>'+e(detail(row,'count',scope))+'</title><circle class="paired-ring-segment '+(i===0?'viz-color-0':'viz-loss')+'" data-ring-count="'+row.value+'" cx="110" cy="110" r="76" pathLength="100" fill="none" stroke="'+(i===0?palette[0]:loss)+'" stroke-width="25" stroke-dasharray="'+fraction+' '+(100-fraction)+'" stroke-dashoffset="'+offset+'" transform="rotate(-90 110 110)"/></g>';
 }).join('');
 const ring='<figure class="paired-ring-layout viz-interactive" data-viz-chart="'+chartId+'" data-paired-total="'+total+'"><svg class="paired-ring" viewBox="0 0 220 220" role="img" aria-label="'+e('Changed events only: '+counts.corrections+' corrections, '+counts.regressions+' regressions; net '+net)+'"><circle cx="110" cy="110" r="76" fill="none" stroke="#e7edf4" stroke-width="25"/>'+arcs+
  '<text class="paired-ring-net" x="110" y="103" text-anchor="middle" fill="'+(net<0?loss:palette[0])+'">'+(net>=0?'+':'')+number(net)+'</text><text class="paired-ring-caption" x="110" y="125" text-anchor="middle">net correct events</text></svg>'+
  '<figcaption class="paired-ring-legend"><p class="paired-ring-total">'+(total===0?'No paired changes':number(total)+' changed events')+'</p>'+rows.map((row,i)=>'<button type="button" class="viz-series-button"'+item(row,'count',scope,tooltip)+' aria-pressed="false">'+swatch(i===0?palette[0]:loss)+'<span>'+e(row.label)+'</span><strong>'+number(row.value)+'</strong></button>').join('')+
  '<p>'+e(scope)+'</p><p class="hint">Ring proportions describe changed events only, not accuracy or all photographs.</p></figcaption>'+feedback(tooltip)+'</figure>';
 return '<section class="paired-balance"><div class="paired-head"><div><span class="eyebrow">PAIRED OUTCOMES</span><h3>'+e(title)+'</h3></div><div class="paired-net"><strong>'+(net>=0?'+':'')+number(net)+'</strong><span>net correct events</span></div></div>'+
  ring+renderValueBars({title:'Corrections and regressions',unit:'count',scope:scope+' · positive = gained correct, negative = lost correct',rows:[{id:'corrected',label:'Corrections · gained correct',value:counts.corrections},{id:'regressed',label:'Regressions · lost correct',value:-counts.regressions}]})+
  '<p class="hint">Green marks corrections; rust marks regressions. Direction and counts are also labeled in text. These paired events do not establish a causal explanation.</p></section>';
}

// Native HTML buttons provide keyboard equivalents for the SVG marks. Delegate
// on a persistent page root so rerenders need no per-mark listener bookkeeping.
// No timers/animation/HTML injection; reduced-motion never changes functionality.
const bindings=new WeakMap();
export function bindVisualInteractions(root){
 if(!root||typeof root.addEventListener!=='function')return ()=>{};
 if(bindings.has(root))return bindings.get(root);
 const states=new WeakMap();
 const state=chart=>{if(!states.has(chart))states.set(chart,{selected:null});return states.get(chart);};
 const within=(node,selector)=>typeof node?.closest==='function'?node.closest(selector):null;
 const find=(chart,key)=>[...chart.querySelectorAll('[data-viz-item]')].find(node=>node.getAttribute('data-viz-key')===key);
 function paint(chart,current,reason){
  const selected=state(chart).selected,key=current?.getAttribute('data-viz-key')??null;
  for(const node of chart.querySelectorAll('[data-viz-key]')){
   const own=node.getAttribute('data-viz-key');
   node.classList.toggle('is-highlighted',key!==null&&own===key);
   node.classList.toggle('is-selected',selected!==null&&own===selected);
   if(node.tagName==='BUTTON')node.setAttribute('aria-pressed',String(selected!==null&&own===selected));
  }
  const tooltip=chart.querySelector('[data-viz-tooltip]'),readout=chart.querySelector('[data-viz-readout]');
  if(tooltip){tooltip.textContent=current?.getAttribute('data-viz-detail')??'';tooltip.hidden=!current;}
  if(readout&&reason!=='pointer')readout.textContent=current?
   (reason==='selected'?'Selected: ':'Exploring: ')+current.getAttribute('data-viz-detail'):
   'Hover or focus a series to inspect it. Select a series or table row to keep it highlighted; Escape clears.';
 }
 function target(event){
  const current=within(event.target,'[data-viz-item]'),chart=within(current,'[data-viz-chart]');
  return current&&chart&&root.contains(chart)?{current,chart}:null;
 }
 function show(event,reason){const found=target(event);if(found)paint(found.chart,found.current,reason);}
 function select(event){
  const found=target(event);if(!found)return;
  const {chart,current}=found,key=current.getAttribute('data-viz-key'),s=state(chart);
  s.selected=s.selected===key?null:key;
  paint(chart,current,s.selected===null?'focus':'selected');
 }
 function leave(event){
  const found=target(event);if(!found||found.current.contains(event.relatedTarget))return;
  const focused=within(found.chart.ownerDocument?.activeElement,'[data-viz-item]');
  const current=focused&&within(focused,'[data-viz-chart]')===found.chart?focused:find(found.chart,state(found.chart).selected);
  paint(found.chart,current,current?'selected':'clear');
 }
 function keydown(event){
  const found=target(event);if(!found)return;
  if(event.key==='Escape'){
   event.preventDefault();state(found.chart).selected=null;paint(found.chart,null,'clear');
  }else if(event.key==='Enter'||event.key===' '){event.preventDefault();select(event);}
 }
 const listeners={pointerover:event=>show(event,'pointer'),pointerout:leave,
  focusin:event=>show(event,'focus'),focusout:leave,click:select,keydown};
 for(const [name,handler]of Object.entries(listeners))root.addEventListener(name,handler);
 const cleanup=()=>{
  for(const [name,handler]of Object.entries(listeners))root.removeEventListener(name,handler);
  for(const chart of root.querySelectorAll('[data-viz-chart]')){state(chart).selected=null;paint(chart,null,'clear');}
  bindings.delete(root);
 };
 bindings.set(root,cleanup);return cleanup;
}
