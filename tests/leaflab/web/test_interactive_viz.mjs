import test from 'node:test';
import assert from 'node:assert/strict';
import {renderValueBars,renderPairedBalance} from '../../../src/leaflab/web/botanical-viz.mjs';
import * as viz from '../../../src/leaflab/web/botanical-viz.mjs';

const options={title:'Generated comparison',unit:'%',scope:'Generated only; same population',rows:[
 {id:'a',label:'Reference',value:50},{id:'b',label:'Candidate',value:75,low:60,high:85}]};

function attributes(tag){return Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(x=>[x[1],x[2]]));}
function rectangles(html){return [...html.matchAll(/<rect\b[^>]*data-value="[^"]*"[^>]*>/g)].map(x=>attributes(x[0]));}

test('small percentage series use vivid zero-to-100 columns with proportional geometry',()=>{
 const html=renderValueBars(options),bars=rectangles(html).filter(x=>x['data-orientation']==='vertical');
 assert.equal(bars.length,2,'small percentage comparisons should have actual columns');
 assert.equal(Number(bars[0].height)/Number(bars[1].height),50/75);
 assert.equal(Number(bars[0].y)+Number(bars[0].height),Number(bars[1].y)+Number(bars[1].height));
 assert.notEqual(bars[0]['data-series-color'],bars[1]['data-series-color']);
 const zero=rectangles(renderValueBars({...options,rows:[{id:'zero',label:'Zero',value:0}]})).find(x=>x['data-orientation']==='vertical');
 assert.equal(Number(zero.height),0,'zero is not a fabricated minimum-height result');
 assert.match(html,/data-scale-low="0"/);assert.match(html,/data-scale-high="100"/);
});

test('large rowsets retain horizontal plots and signed intervals keep a genuine zero',()=>{
 const many=Array.from({length:9},(_,i)=>({id:'m'+i,label:'Method '+i,value:50+i}));
 assert.equal(rectangles(renderValueBars({...options,rows:many})).filter(x=>x['data-orientation']==='horizontal').length,9);
 const html=renderValueBars({...options,unit:'percentage_points',rows:[
  {id:'loss',label:'Loss',value:-2,low:-3,high:-1},{id:'gain',label:'Gain',value:4,low:1,high:5}]});
 const bars=rectangles(html).filter(x=>x['data-orientation']==='horizontal');
 assert.equal(Number(bars[0].width)/Number(bars[1].width),2/4);
 assert.ok(Number(bars[0].x)<Number(bars[1].x));
 assert.match(html,/data-scale-low="-3"/);assert.match(html,/data-scale-high="5"/);
});

test('exact table and tooltip payloads retain source precision, bounds and qualified scope',()=>{
 const raw=91.21433454469376,low=90.1234567890123,high=92.9876543210123;
 const html=renderValueBars({...options,rows:[{id:'full',label:'Original <label>',value:raw,low,high}]});
 assert.match(html,new RegExp('>'+String(raw).replaceAll('.','\\.')+'%<'));
 assert.ok(html.includes(String(low))&&html.includes(String(high)));
 assert.ok(html.includes('data-viz-detail='),'interaction must have source values, not only SVG title hover');
 assert.ok(html.includes('Generated only; same population'));
 assert.ok(html.includes('&lt;label&gt;')&&!html.includes('Original <label>'));
});

test('invalid or incomplete bounds and ambiguous row identities fail closed',()=>{
 for(const rows of [
  [{id:'a',label:'Incomplete',value:1,high:2}],
  [{id:'a',label:'Incomplete',value:1,low:0}],
  [{id:'a',label:'Bad',value:1,high:Infinity}],
  [{id:'a',label:'Bad',value:NaN}],
  [{id:'a',label:'One',value:1},{id:'a',label:'Duplicate',value:2}],
 ])assert.match(renderValueBars({...options,rows}),/Visualization unavailable/);
 const overflow=renderValueBars({...options,unit:'percentage_points',rows:[{id:'a',label:'A',value:-1e308},{id:'b',label:'B',value:1e308}]});
 assert.match(overflow,/Visualization unavailable/);
});

test('paired ring uses only changed-event counts; losses remain signed in the separate plot',()=>{
 const html=renderPairedBalance({title:'Candidate − reference',scope:'Repeated seed-photo events, not independent photos',counts:{corrections:14,regressions:2,net_correct:12}});
 assert.match(html,/data-paired-total="16"/);assert.match(html,/data-ring-count="14"/);assert.match(html,/data-ring-count="2"/);
 assert.match(html,/\+12/);assert.match(html,/changed events/);assert.match(html,/not independent photos/);
 assert.match(html,/data-value="-2"/);
 assert.match(renderPairedBalance({title:'None',scope:'Generated',counts:{corrections:0,regressions:0}}),/No paired changes/);
 assert.match(renderPairedBalance({title:'Invalid',scope:'Generated',counts:{corrections:2,regressions:1,net_correct:0}}),/Visualization unavailable/);
 assert.match(renderPairedBalance({title:'Overflow',scope:'Generated',counts:{corrections:Number.MAX_SAFE_INTEGER,regressions:2}}),/Visualization unavailable/);
});

// A small DOM double models only the public native APIs used by the delegated
// controller. No test-only production hook or browser/dependency is necessary.
class Element {
 constructor(tag='div',attrs={}){this.tagName=tag.toUpperCase();this.attrs={...attrs};this.children=[];this.parentElement=null;this.textContent='';this.hidden=false;this.classes=new Set();
  this.classList={toggle:(name,on)=>{if(on)this.classes.add(name);else this.classes.delete(name);},contains:name=>this.classes.has(name)};
 }
 append(...children){for(const child of children){child.parentElement=this;this.children.push(child);}return this;}
 getAttribute(name){return this.attrs[name]??null;}
 setAttribute(name,value){this.attrs[name]=String(value);}
 matches(selector){return selector==='button'?this.tagName==='BUTTON':selector.startsWith('[')&&Object.hasOwn(this.attrs,selector.slice(1,-1));}
 closest(selector){for(let node=this;node;node=node.parentElement)if(node.matches(selector))return node;return null;}
 contains(other){for(let node=other;node;node=node.parentElement)if(node===this)return true;return false;}
 querySelectorAll(selector){return this.children.flatMap(child=>[...(child.matches(selector)?[child]:[]),...child.querySelectorAll(selector)]);}
 querySelector(selector){return this.querySelectorAll(selector)[0]??null;}
 set innerHTML(_){assert.fail('tooltip updates must not inject HTML');}
}
class Root extends Element {
 constructor(){super();this.listeners=new Map();}
 addEventListener(name,callback){if(!this.listeners.has(name))this.listeners.set(name,new Set());this.listeners.get(name).add(callback);}
 removeEventListener(name,callback){this.listeners.get(name)?.delete(callback);}
 emit(name,event){for(const handler of this.listeners.get(name)??[])handler({preventDefault(){},...event});}
}
function fixture(){
 const root=new Root(),chart=new Element('figure',{'data-viz-chart':'chart'});
 const detail='Candidate: 91.21433454469376%; reported bounds 90.1234567890123% to 92.9876543210123%. Generated only.';
 const attrs={'data-viz-item':'','data-viz-key':'b','data-viz-detail':detail};
 const mark=new Element('g',attrs),button=new Element('button',{...attrs,'aria-pressed':'false'}),row=new Element('tr',{'data-viz-key':'b'});
 const other=new Element('button',{'data-viz-item':'','data-viz-key':'a','data-viz-detail':'Reference: 50%; Generated only.','aria-pressed':'false'});
 const tooltip=new Element('div',{'data-viz-tooltip':''}),readout=new Element('p',{'data-viz-readout':''});tooltip.hidden=true;
 chart.append(mark,button,row,other,tooltip,readout);root.append(chart);
 return {root,chart,mark,button,row,other,tooltip,readout,detail};
}

test('pointer hover and keyboard focus expose exact source detail and synchronize the table row',()=>{
 assert.equal(typeof viz.bindVisualInteractions,'function');
 const x=fixture();viz.bindVisualInteractions(x.root);
 x.root.emit('pointerover',{target:x.mark});
 assert.equal(x.tooltip.hidden,false);assert.equal(x.tooltip.textContent,x.detail);
 assert.equal(x.row.classList.contains('is-highlighted'),true);
 x.root.emit('pointerout',{target:x.mark,relatedTarget:null});assert.equal(x.tooltip.hidden,true);
 x.root.emit('focusin',{target:x.button});
 assert.equal(x.tooltip.textContent,x.detail);assert.equal(x.tooltip.hidden,false);
});

test('click/Enter/Space pin and toggle meaningful selections, Escape clears without mutating values',()=>{
 assert.equal(typeof viz.bindVisualInteractions,'function');
 const x=fixture();viz.bindVisualInteractions(x.root);
 x.root.emit('click',{target:x.button});
 assert.equal(x.button.getAttribute('aria-pressed'),'true');assert.equal(x.row.classList.contains('is-selected'),true);
 x.root.emit('pointerout',{target:x.mark,relatedTarget:null});assert.equal(x.tooltip.textContent,x.detail);
 x.root.emit('keydown',{target:x.button,key:'Enter'});assert.equal(x.button.getAttribute('aria-pressed'),'false');
 x.root.emit('keydown',{target:x.button,key:' '});assert.equal(x.button.getAttribute('aria-pressed'),'true');
 x.root.emit('keydown',{target:x.button,key:'Escape'});
 assert.equal(x.tooltip.hidden,true);assert.equal(x.button.getAttribute('aria-pressed'),'false');assert.equal(x.row.classList.contains('is-selected'),false);
 assert.equal(x.button.getAttribute('data-viz-detail'),x.detail);
});

test('delegation survives new charts, binding is idempotent, cleanup removes listeners',()=>{
 assert.equal(typeof viz.bindVisualInteractions,'function');
 const x=fixture(),cleanup=viz.bindVisualInteractions(x.root);
 assert.equal(viz.bindVisualInteractions(x.root),cleanup);
 const later=fixture();x.root.append(later.chart);
 x.root.emit('focusin',{target:later.button});assert.equal(later.tooltip.textContent,later.detail);
 x.root.emit('click',{target:x.button});assert.equal(x.button.getAttribute('aria-pressed'),'true','one click must not double-toggle');
 cleanup();x.root.emit('click',{target:x.other});assert.equal(x.other.getAttribute('aria-pressed'),'false');
});

test('tooltip labels remain literal text and chart interaction has no animation dependency',()=>{
 assert.equal(typeof viz.bindVisualInteractions,'function');
 const x=fixture();x.button.setAttribute('data-viz-detail','<img src=x onerror=evil> 50%');
 viz.bindVisualInteractions(x.root);x.root.emit('focusin',{target:x.button});
 assert.equal(x.tooltip.textContent,'<img src=x onerror=evil> 50%');
 // No window/matchMedia/RAF is installed in this Node process: keyboard/pointer
 // semantics remain functional with reduced-motion or animation disabled.
 assert.equal(x.tooltip.hidden,false);
});
