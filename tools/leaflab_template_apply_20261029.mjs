import fs from 'node:fs/promises';
import {isDeepStrictEqual} from 'node:util';

export const ROOT='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const INPUT=ROOT+'/expert-template-native-v2.json';
const BEFORE=ROOT+'/template-before-47.json';
const PREFIX='LeafLab expert template / ';
const TYPES={subTitle:'subtitle',pic:'picture',tbl:'table',obj:'content',chart:'chart',body:'body',title:'title'};
export const C={paper:'#F7F5EF',green:'#173C31',lilac:'#9475AA',pale:'#E3D9ED',sage:'#DCE4D9',red:'#AE4C35',rose:'#ECD2C7',muted:'#53665A',rule:'#A6B3A4'};

function plain(v){return JSON.parse(JSON.stringify(v));}
function withoutReads(s){const v=plain(s);for(const t of v.tables||[])delete t.cellsReadback;for(const c of v.charts||[]){delete c.categoriesReadback;delete c.seriesReadback;}return v;}

export function text(s,value,x,y,w,h,size=28,{serif=false,color=C.green,bold=false,align='left',name=value.slice(0,50),wrap='square'}={}){
  const sh=s.shapes.add({geometry:'textbox',name:PREFIX+name,position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
  sh.text=value;sh.text.style={typeface:serif?'Instrument Serif':'Instrument Sans',fontSize:size,color,bold,alignment:align,verticalAlignment:'middle',insets:0,wrap,autoFit:'none'};return sh;
}
export function rule(s,x,y,w,color=C.rule,width=1){return s.shapes.add({geometry:'line',name:PREFIX+'rule',position:{left:x,top:y,width:w,height:0},fill:'none',line:{fill:color,width}});}
export function block(s,x,y,w,h,fill=C.pale,stroke='none',radius=6){return s.shapes.add({geometry:'rect',name:PREFIX+'diagram surface',position:{left:x,top:y,width:w,height:h},fill,line:{fill:stroke,width:stroke==='none'?0:1.3},borderRadius:radius});}

export function putElement(surface,e,{layoutPlaceholder=false}={}){
  const pos=e.position;
  if(e.kind==='image')return surface.images.add({path:e.path,alt:e.name+'; authentic source photograph',fit:e.fit,position:pos,...(e.crop?{crop:e.crop}:{})});
  if(e.kind==='table'){
    const t=surface.tables.add({rows:e.values.length,columns:e.values[0].length,left:pos.left,top:pos.top,width:pos.width,height:pos.height,values:e.values,columnWidths:e.widths});
    t.styleOptions={headerRow:false,bandedRows:false};t.borders.assign({fill:'none',width:0});
    for(let r=0;r<e.values.length;r++){
      if(e.heights)t.rows[r].height=e.heights[r];
      for(let c=0;c<e.values[0].length;c++){const meta=e.cells[r][c],cell=t.getCell(r,c);cell.fill=meta.fill;cell.text.style=meta.style;}
    }
    let y=pos.top;
    for(let r=0;r<e.values.length;r++){
      y+=(e.heights?.[r]??pos.height/e.values.length);
      const ln=e.cells[r][0].bottom;
      if(ln.fill!=='none'&&ln.width>0)rule(surface,pos.left,y,pos.width,ln.fill,ln.width);
    }
    return t;
  }
  let sh;
  if(layoutPlaceholder&&e.placeholder){
    sh=surface.shapes.add({geometry:e.geometry,name:e.name,position:pos,fill:e.fill,line:e.line,
      placeholderType:TYPES[e.placeholder.type]||'content',placeholderIndex:e.placeholder.index,
      ...(e.customPaths?{customPaths:e.customPaths}:{}),...(e.borderRadius?{borderRadius:e.borderRadius}:{})});
    sh.text='';sh.text.style=e.style;
  }else{
    sh=surface.shapes.add({geometry:e.geometry,name:PREFIX+e.name,position:pos,fill:e.fill,line:e.line,
      ...(e.customPaths?{customPaths:e.customPaths}:{}),...(e.borderRadius?{borderRadius:e.borderRadius}:{}),
      ...(e.placeholder?{placeholderType:TYPES[e.placeholder.type]||'content',placeholderIndex:e.placeholder.index}:{})});
    if(e.text){sh.text=e.text;sh.text.style=e.style;}
  }
  return sh;
}

export async function installTemplate({presentation}){
  const data=JSON.parse(await fs.readFile(INPUT,'utf8'));
  const existed=presentation.layouts.items.find(l=>l.name==='LeafLab 01 Cover');
  if(existed)return {alreadyInstalled:true};
  presentation.theme.colorScheme={name:'LeafLab Flowers Editorial',themeColors:data.colors};
  presentation.theme.defaultFont='Instrument Sans';
  const masters={};
  for(const [path,spec] of Object.entries(data.masters)){
    const master=presentation.masters.add(spec.name);master.background.fill=C.paper;master.setColorMap({bg1:'bg1',tx1:'tx1',accent1:'accent1',accent2:'accent2',accent3:'accent3',accent4:'accent4',accent5:'accent5',accent6:'accent6'});
    for(const e of spec.elements)putElement(master,e,{layoutPlaceholder:!!e.placeholder});
    masters[path]=master;
  }
  const layouts=[];
  for(const spec of Object.values(data.layouts)){
    const l=presentation.layouts.add(spec.name);l.setParentLayoutId(masters[spec.parent].id);
    for(const e of spec.elements)putElement(l,e,{layoutPlaceholder:!!e.placeholder});
    layouts.push({id:l.id,name:l.name});
  }
  return {installed:true,masters:Object.values(masters).map(m=>({id:m.id,name:m.name})),layouts};
}

function prepareSlide(presentation,before,n){
  const slide=presentation.slides.getItem(n-1),now=slide.toSnapshot();
  if(now.aid!==before[n-1].aid||now.index!==n-1)throw Error('Slide identity/order drift: '+n);
  if(now.shapes.some(s=>s.name===PREFIX+'completed '+n))return null;
  if(!isDeepStrictEqual(plain(now),withoutReads(before[n-1])))throw Error('Unexpected edited slide: '+n);
  return slide;
}
function clear(p,s){const snap=s.toSnapshot();p.delete(['shapes','images','tables','charts','artifacts'].flatMap(k=>snap[k].map(e=>e.aid)));}
function finish(s,n,before){
  text(s,'',0,0,0,0,1,{name:'completed '+n});s.hidden=n>34;s.speakerNotes.text=before[n-1].notes.text;
}

export async function anchors({presentation,input}){
  const data=JSON.parse(await fs.readFile(INPUT,'utf8')),before=JSON.parse(await fs.readFile(BEFORE,'utf8'));
  if(presentation.slides.items.length!==40)throw Error('Expected the original40 slides');
  const prepared=input.slides.map(n=>({n,s:prepareSlide(presentation,before,n),spec:data.slides.find(s=>s.folio===n)}));
  if(prepared.some(x=>!x.spec))throw Error('Not an expert proof folio');
  const changed=[];
  for(const {n,s,spec} of prepared){
    if(!s)continue;clear(presentation,s);
    const layout=presentation.layouts.items.find(l=>l.name===data.layouts[spec.layout].name);s.setLayout(layout);s.background.fill=C.paper;
    for(const original of spec.elements){
      const e=plain(original);
      if(n===30&&e.name==='headline'){e.text='Tomato reliability remains unresolved';e.style.fontSize=76;}
      if(n===34&&e.name==='tomato-next')e.text='Next: independent Tomato\nevaluation and rejection';
      putElement(s,e);
    }
    finish(s,n,before);
    if(n===30)s.speakerNotes.text=before[n-1].notes.text.replace('The practical repair is to validate input rejection and external recognition before claiming disease detection.','The model makes supported-disease recognition errors as well as lacking healthy or background rejection. Rejection alone is not a proven repair for late-blight errors. Independent recognition evaluation and validation of any rejection mechanism are separate next steps.');
    changed.push(n);
  }
  return {changed,slideCount:presentation.slides.items.length};
}

export async function audit({presentation,input}){
  const values=presentation.slides.items.map(s=>{const v=s.toSnapshot();
    v.tables.forEach((t,i)=>{const tab=s.tables.items[i];t.cellsReadback=Array.from({length:t.rows},(_,r)=>Array.from({length:t.cols},(_,c)=>tab.getCell(r,c).value));});
    v.charts.forEach((v,i)=>{const c=s.charts.items[i];v.categoriesReadback=c.categories;v.seriesReadback=c.series.items.map(z=>({name:z.name,values:z.values,categories:z.categories}));});
    return v;
  });
  const path=ROOT+'/'+input.file;await fs.writeFile(path,JSON.stringify(values,null,2));
  return {path,slides:values.length,completed:values.filter(s=>s.shapes.some(x=>x.name===PREFIX+'completed '+(s.index+1))).map(s=>s.index+1),hidden:values.filter(s=>s.hidden).map(s=>s.index+1),notes:values.filter(s=>s.notes?.text).length};
}
