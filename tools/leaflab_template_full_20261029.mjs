import fs from 'node:fs/promises';
import {ROOT,C,text,rule,block,putElement} from './leaflab_template_apply_20261029.mjs';

const MARK='LeafLab full template / ';
const SOURCE=ROOT+'/expert-template-native-v2.json';
const BEFORE=ROOT+'/template-before-47.json';
const ASSETS='/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029-final/demo/assets/';
const PROOFS=[1,5,11,19,23,24,30,34];
const LAYOUT={2:3,3:2,4:2,6:9,7:3,8:3,9:3,10:3,12:3,13:9,14:9,15:9,16:9,17:9,18:9,20:6,21:3,22:6,25:11,26:5,27:11,28:6,29:5,31:6,32:2,33:9,35:10,36:10,37:10,38:10,39:10,40:10};
const TITLES={2:'What an image recognizer does',3:'Whole context and small details',4:'A changed answer is not a diagnosis',6:'Better teaching for the same small model',7:'One overview, nine overlapping details',8:'The overview keeps the wider scene',9:'Nine fixed regions add detail',10:'One shared encoder for all ten views',12:'Two branches, one final answer',13:'Labels and teacher guidance',14:'The teacher stays out of deployment',15:'A: one global teacher target',16:'B: guidance matched to every view',17:'C: learning the change between views',18:'D: testing the pairing explanation',20:'Separate learning, selection and testing',21:'Macro recall gives each class equal weight',22:'Three fitted seeds for every recipe',25:'Corrections and regressions',26:'The relative term adds a smaller gain',27:'The pairing explanation remains unresolved',28:'Which part of the recipe helps?',29:'Tomato: the historical comparison',31:'Follow-ups informed the next step',32:'The five-minute image workbench',33:'What the project makes possible',35:'Exact test results and conditional intervals',36:'Training objectives and definitions',37:'Adaptive and Bridge follow-ups',38:'Feature transfer did not establish a gain',39:'Tomato evidence stays within each cohort',40:'Methods and research contribution'};
const normal=x=>JSON.parse(JSON.stringify(x));

function marker(s,n){text(s,'',0,0,0,0,1,{name:MARK+n});}
function purgeUnusedPlaceholders(p,s){
  // Imported generic content placeholders omit their type in the public snapshot.
  // Retain their layout definitions, but not empty per-slide prompts over diagrams.
  const generic=new Set(['method-content','training-content','deployment-content']);
  const blank=s.toSnapshot().shapes.filter(v=>(v.placeholderType||generic.has(v.name))&&typeof v.text==='string'&&!v.text.trim()).map(v=>v.aid);
  if(blank.length)p.delete(blank);
  return blank.length;
}
function has(s,n){return s.toSnapshot().shapes.some(x=>x.name==='LeafLab expert template / '+MARK+n);}
function findSlide(p,n){return p.slides.items.find(s=>has(s,n));}
function title(s,n,value){
  const sh=s.placeholders.getItem('title');sh.text=value;sh.text.style={typeface:'Instrument Serif',fontSize:value.length>43?68:76,color:C.green,bold:false,verticalAlignment:'middle',insets:0,autoFit:'none',wrap:'none'};
  // Folio is a real inherited placeholder, not a second decorative number.
  const f=s.shapes.items.find(a=>a.toSnapshot().name==='folio');if(f)f.text=String(n).padStart(2,'0');
}
function foot(s,value){text(s,value,43,657,1173,38,18,{color:C.muted,name:'scope and source'});}
function banner(s,value,{y=145,fill=C.sage,color=C.green}={}){block(s,43,y,1194,51,fill);text(s,value,59,y+3,1162,44,25,{bold:true,align:'center',color});}
function photo(s,file,x,y,w,h,alt,fit='contain'){return s.images.add({path:ASSETS+file,alt,fit,position:{left:x,top:y,width:w,height:h}});}
function label(s,value,x,y,w,size=27,color=C.green){return text(s,value,x,y,w,46,size,{color});}
function node(s,value,x,y,w,h,{fill=C.pale,color=C.green,size=29}={}){const b=block(s,x,y,w,h,fill,C.green,8);b.text=value;b.text.style={typeface:'Instrument Sans',fontSize:size,color,bold:true,alignment:'center',verticalAlignment:'middle',insets:12,autoFit:'none',wrap:'square'};return b;}
function connect(s,a,b,color=C.green,from='right',to='left'){return s.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:{fill:color,width:2},tail:{type:'triangle',width:'sm',length:'sm'}});}
function vector(s,x,y,w=175,h=60,{color=C.pale,label:caption}={}){const r=block(s,x,y,w,h,C.paper,C.green,5);for(let i=0;i<5;i++)s.shapes.add({geometry:'ellipse',name:MARK+'schematic score component',position:{left:x+12+i*(w-48)/5,top:y+h/2-5,width:10,height:10},fill:color,line:{fill:'none',width:0}});text(s,'…',x+w-28,y+7,25,h-10,20);if(caption)text(s,caption,x,y+h+9,w,42,19,{align:'center'});return r;}
function tiles(s,x,y,size=100,gap=10,{overview=false,columns=3}={}){const arr=[];for(let i=overview?0:1;i<10;i++){const j=overview?i:i-1;arr.push(photo(s,`flowers-separate-retained-view-${i}.png`,x+(j%columns)*(size+gap),y+Math.floor(j/columns)*(size+gap),size,size,`Authentic historical B17 student capture${i}; not official-test evidence`));}return arr;}
function table(s,values,x,y,w,h,{widths,fontSize=28,headerSize=25,numeric=[],colors={},emphasisCol}={}){
  const tb=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:w,height:h,values,columnWidths:widths});
  tb.styleOptions={headerRow:false,bandedRows:false};tb.borders.assign({fill:'none',width:0});
  for(let r=0;r<values.length;r++)for(let c=0;c<values[0].length;c++){const cell=tb.getCell(r,c);cell.fill=c===emphasisCol?C.pale:C.paper;cell.text.style={typeface:r&&numeric.includes(c)?'Instrument Serif':'Instrument Sans',fontSize:r?fontSize:headerSize,color:colors[c]||C.green,bold:r===0,alignment:numeric.includes(c)?'center':'left',verticalAlignment:'middle',insets:10,autoFit:'none',wrap:'square'};}
  for(let r=1;r<=values.length;r++)rule(s,x,y+r*h/values.length,w,C.rule,r===1||r===values.length?1.2:.6);
  return tb;
}
function sample(s,spec,group,x,y,w,h){
  const arr=spec.elements.filter(e=>e.name.startsWith(group));
  const bounds={left:Math.min(...arr.map(e=>e.position.left)),top:Math.min(...arr.map(e=>e.position.top))};
  bounds.width=Math.max(...arr.map(e=>e.position.left+e.position.width))-bounds.left;bounds.height=Math.max(...arr.map(e=>e.position.top+e.position.height))-bounds.top;
  for(const source of arr){const e=normal(source);e.position={left:x+(e.position.left-bounds.left)*w/bounds.width,top:y+(e.position.top-bounds.top)*h/bounds.height,width:e.position.width*w/bounds.width,height:e.position.height*h/bounds.height};if(e.style)e.style.fontSize*=Math.min(w/bounds.width,h/bounds.height);putElement(s,e);}
}
function paired(s,a,b,{difference,metric,scope,interval}={}){
  text(s,a[0],65,174,535,48,28,{bold:true,align:'center'});text(s,b[0],672,174,535,48,28,{bold:true,align:'center'});
  text(s,a[1],65,216,535,214,164,{serif:true,color:C.lilac,align:'center'});text(s,b[1],672,216,535,214,164,{serif:true,align:'center'});
  if(difference)text(s,difference,43,428,1194,102,80,{serif:true,align:'center'});
  if(metric)text(s,metric,43,532,1194,40,25,{align:'center'});
  if(interval)text(s,interval,43,584,1194,44,27,{align:'center'});
  if(scope)text(s,scope,43,632,1194,40,22,{align:'center'});
}

function populate(s,n,source,before){
  const arm=source.slides.find(s=>s.folio===19);
  switch(n){
    case 2:{
      photo(s,'flowers-separate-retained-view-0.png',67,232,329,329,'Authentic historical flower overview');
      label(s,'Photograph',67,170,329,30);const a=node(s,'Compact\nrecognizer',495,316,265,132),v=vector(s,942,342,276,78);
      const pixels=block(s,67,232,329,329,'none','none',0);connect(s,pixels,a);
      connect(s,a,v);text(s,'102 class scores',942,247,276,58,31,{serif:true,align:'center'});text(s,'Highest score = predicted class',493,507,727,78,42,{serif:true,align:'center'});
      foot(s,'Schematic. A high class score does not establish input validity or diagnostic certainty.');break;
    }
    case 3:case 4:{
      const tomato=n===4;title(s,n,TITLES[n]);
      const labels=tomato?['Original photograph','Submitted close crop']:['Whole-image context','Small visual cues'];
      text(s,labels[0],65,157,486,67,44,{serif:true,color:C.red});text(s,labels[1],729,157,486,67,44,{serif:true,color:C.red});
      const picA=tomato?'tomato-t013-original.jpg':'flowers-separate-retained-view-0.png',picB=tomato?'tomato-t013-crop.png':'flowers-separate-retained-view-5.png';
      photo(s,picA,91,260,438,294,tomato?'Saved T013 original; whole-photo reference Leaf mold':'Actual overview capture');photo(s,picB,755,260,438,294,tomato?'Saved crop bounds180,180,440,400; crop truth unknown':'Actual historical detail capture5');
      text(s,tomato?'Model: Early blight':'The wider scene',65,558,486,48,26,{bold:tomato,align:'center'});text(s,tomato?'Model: Late blight':'A closer region',729,558,486,48,26,{bold:tomato,align:'center'});
      text(s,tomato?'Whole-photo reference: Leaf mold. Crop truth is unknown.':'Limited input resolution makes the choice of view matter',74,633,1132,48,tomato?29:32,{bold:true,align:'center'});break;
    }
    case 6:{
      banner(s,'Same compact deployment. Change the guidance used during training.');
      sample(s,arm,'arm-A-',110,245,322,131);sample(s,arm,'arm-B-',850,245,322,131);
      text(s,'Ordinary teaching',65,385,486,61,45,{serif:true,align:'center',color:C.lilac});text(s,'View-matched teaching',729,385,486,61,45,{serif:true,align:'center'});
      text(s,'Same architecture\nand ten-view input recipe',433,265,414,118,34,{serif:true,align:'center'});
      text(s,'Train separate students. Compare the complete test results.',77,558,1124,67,37,{serif:true,align:'center'});foot(s,'Learned weights differ across fitted students. The teacher is used only during training.');break;
    }
    case 7:{
      text(s,'1 overview',55,157,443,70,54,{serif:true});text(s,'9 overlapping details',716,157,519,70,54,{serif:true});
      block(s,45,242,366,366,C.sage);photo(s,'flowers-separate-retained-view-0.png',56,253,344,344,'Actual historical student overview');
      text(s,'+',480,337,143,122,112,{serif:true,color:C.lilac,align:'center'});tiles(s,751,245,112,10);
      foot(s,'One source photograph. Ten actual saved historical inputs; not official-test examples.');break;
    }
    case 8:{
      photo(s,'flowers-separate-retained-view-0.png',52,225,374,374,'Authentic historical student overview');
      const a=node(s,'Resize the\nwhole image',503,322,273,119,{fill:C.sage}),b=node(s,'224 × 224\nstudent overview',950,322,273,119,{size:27});connect(s,a,b);
      text(s,'Keep the wider scene',520,501,688,91,55,{serif:true,align:'center'});foot(s,'Fixed preprocessing. The picture illustrates the actual saved overview, not a detected feature.');break;
    }
    case 9:{
      photo(s,'flowers-separate-retained-view-0.png',49,211,388,388,'Actual historical overview; region grid is schematic');
      for(let r=0;r<3;r++)for(let c=0;c<3;c++)block(s,49+c*97,211+r*97,194,194,'none',C.lilac,0);
      tiles(s,824,229,111,10);text(s,'Fixed positions',492,278,289,64,42,{serif:true,align:'center'});text(s,'Half width\nHalf height',493,362,286,112,34,{align:'center'});
      foot(s,'3×3 overlapping regions, each resized to224×224. Not a lesion detector or attention map.');break;
    }
    case 10:{
      tiles(s,48,222,92,10,{overview:true,columns:3});
      const enc=node(s,'One shared\nencoder',475,328,280,134,{fill:C.sage,size:38});
      const inputs=block(s,48,222,296,398,'none','none',0);connect(s,inputs,enc);
      for(let i=0;i<10;i++){const v=vector(s,969,219+i*36,237,28);if(i===0||i===4||i===9)connect(s,enc,v);}
      text(s,'10 input views',49,627,380,42,30,{serif:true});text(s,'10 feature vectors',939,610,298,57,31,{serif:true,align:'center'});
      text(s,'The same MobileNetV3 Small processes every view',310,153,907,54,29,{align:'center'});break;
    }
    case 12:{
      const a=vector(s,52,250,283,77,{label:'Overview probabilities'}),b=vector(s,52,456,283,77,{label:'Pooled-detail probabilities'}),mix=node(s,'Equal\naverage',499,335,278,129,{fill:C.sage,size:39}),out=vector(s,965,359,267,78,{label:'Final probabilities'});
      connect(s,a,mix,C.lilac);connect(s,b,mix);connect(s,mix,out);
      text(s,'Final = ½ overview + ½ detail',144,574,992,72,58,{serif:true,align:'center'});foot(s,'The same fixed fusion combines branch probabilities in every teaching arm.');break;
    }
    case 13:{
      banner(s,'Two kinds of training supervision');
      text(s,'True label',47,232,490,71,51,{serif:true,color:C.lilac});text(s,'Teacher guidance',735,232,490,71,51,{serif:true});
      const l=node(s,'Which class\nis correct?',69,321,405,104,{fill:C.sage,size:36}),r=vector(s,771,334,405,66,{label:'Teacher preferences across 102 classes'});text(s,'+',546,321,179,104,95,{serif:true,color:C.lilac,align:'center'});
      text(s,'The student learns from labels and a richer target',71,549,1136,79,45,{serif:true,align:'center'});foot(s,'Class-score illustration only. No invented scores or new teacher prediction is shown.');break;
    }
    case 14:{
      banner(s,'The large teacher provides guidance only while the student learns');
      text(s,'Training',43,220,284,55,42,{serif:true});const a=node(s,'Frozen teacher',77,308,311,104),b=node(s,'Compact student',688,308,337,104,{fill:C.sage});connect(s,a,b);text(s,'Guidance',433,272,208,48,27,{align:'center'});
      text(s,'Deployment',43,471,324,55,42,{serif:true});sample(s,arm,'arm-B-',116,549,270,99);text(s,'Student only',493,548,330,77,49,{serif:true});text(s,'No teacher forward\nNo training step',920,536,308,90,28);
      foot(s,'The same compact inference architecture is retained across the trained recipes.');break;
    }
    case 15:{
      banner(s,'A already includes labels plus global distillation');
      text(s,'One global teacher target',43,218,1193,61,44,{serif:true,align:'center'});
      const g=vector(s,97,316,324,78),f=node(s,'Final fused\nstudent answer',789,299,400,111,{fill:C.sage,size:35});connect(s,g,f,C.lilac);text(s,'Global guidance',449,272,300,48,28,{align:'center'});
      tiles(s,53,482,96,21,{overview:true,columns:10});text(s,'Same ten student inputs',43,594,1194,48,31,{serif:true,align:'center'});
      foot(s,'Ordinary teaching is not a labels-only baseline. It has no individual-view teacher targets.');break;
    }
    case 16:{
      banner(s,'B keeps global teaching and adds10 matching-view targets');
      text(s,'Teacher targets',43,219,517,57,42,{serif:true,align:'center',color:C.lilac});text(s,'Student inputs',714,219,517,57,42,{serif:true,align:'center'});
      for(let i=0;i<10;i++){const row=Math.floor(i/5),col=i%5,y=row?538:319,py=row?515:296;vector(s,52+col*102,y,87,44);photo(s,`flowers-separate-retained-view-${i}.png`,725+col*101,py,91,91,`Actual student capture${i}; teacher target shown schematically`);const tag=i===0?'Overview':'Detail '+i;text(s,tag,52+col*102,y+46,87,31,15,{align:'center'});text(s,tag,725+col*101,py+94,91,27,15,{align:'center'});}
      text(s,'Same region',553,363,162,66,33,{serif:true,align:'center'});text(s,'10',561,454,146,99,86,{serif:true,color:C.lilac,align:'center'});
      foot(s,'Teacher vectors are schematic, not actual teacher pixel captures. All10 correspondences guide training.');break;
    }
    case 17:{
      banner(s,'C retains B and adds a relative-view term');
      text(s,'Teacher change',61,222,507,63,47,{serif:true,color:C.lilac});text(s,'Student change',720,222,507,63,47,{serif:true});
      text(s,'Detail − overview',62,291,500,60,43,{serif:true});text(s,'Detail − overview',720,291,500,60,43,{serif:true});
      const a=vector(s,93,367,390,70),b=vector(s,755,367,390,70);connect(s,a,b);text(s,'Align the change',511,357,216,31,24,{align:'center'});
      text(s,'Does relative guidance add more than B?',48,552,1184,73,43,{serif:true,align:'center'});foot(s,'Training objective schematic. A change vector is not an observed mechanism explanation.');break;
    }
    case 18:{
      banner(s,'D keeps all10 correctly matched view targets from B');
      text(s,'Only the relative pairs are disrupted',52,217,1177,65,48,{serif:true});
      const top=[],bottom=[];for(let i=0;i<3;i++){top.push(node(s,'Teacher Δ'+(i+1),95+i*389,332,295,69,{fill:C.pale,size:28}));bottom.push(node(s,'Student Δ'+(i+1),95+i*389,520,295,69,{fill:C.sage,size:28}));}
      [1,2,0].forEach((to,i)=>connect(s,top[i],bottom[to],C.red,'bottom','top'));
      text(s,'One schematic permutation',52,611,1177,43,25,{color:C.red});foot(s,'A control for the relative-pairing explanation. D is not a removal of matched-view guidance.');break;
    }
    case 20:{
      const rows=[['Split','Images','Role'],['Training','1,020','Learn model weights'],['Validation','1,020','Select the frozen checkpoint'],['Official test','6,149','Evaluate the completed recipes']];
      table(s,rows,43,216,1194,354,{widths:[342,250,602],fontSize:32,headerSize:27,numeric:[1],emphasisCol:1});
      text(s,'102 classes',43,584,1194,59,44,{serif:true,align:'center'});foot(s,'Training, selection and testing have distinct roles. All test comparisons use frozen fitted students.');break;
    }
    case 21:{
      text(s,'Recall within each class',57,183,1166,66,43,{serif:true,align:'center'});
      const names=['Class1','Class2','…','Class102'];names.forEach((v,i)=>{const x=59+i*303;node(s,v,x,304,246,92,{fill:i%2?C.pale:C.sage,size:31});text(s,i===2?'…':'Recall '+(i===3?'102':i+1),x,420,246,54,33,{serif:true,align:'center'});});
      text(s,'Macro recall = average of102 class recalls',70,551,1140,82,50,{serif:true,align:'center'});foot(s,'Each class contributes equally, unlike photograph-weighted accuracy. No synthetic recall values shown.');break;
    }
    case 22:{
      table(s,[['Fitted seed','A Ordinary','B View-matched','C + relative','D Control'],['17','A17','B17','C17','D17'],['29','A29','B29','C29','D29'],['43','A43','B43','C43','D43']],43,222,1194,335,{widths:[234,240,240,240,240],fontSize:39,headerSize:23,numeric:[0,1,2,3,4],colors:{1:C.lilac,4:C.red},emphasisCol:2});
      text(s,'4 recipes × 3 seeds = 12 fitted students',43,586,1194,63,49,{serif:true,align:'center'});foot(s,'Matched initialization and training order within each seed. Three fitted seeds, not population-wide certainty.');break;
    }
    case 25:{
      const data=before[24].charts[0];text(s,'B versus A across all three fitted seeds',43,143,1194,48,28);
      const ch=s.charts.add('bar',{position:{left:43,top:228,width:736,height:332},categories:data.categoriesReadback,series:data.seriesReadback.map(v=>({name:v.name,values:v.values,fill:C.green,points:[{idx:0,fill:C.green},{idx:1,fill:C.red}]})),hasLegend:false,dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'#,##0',textStyle:{fontSize:37,fill:C.green}},xAxis:{visible:true,textStyle:{fontSize:24,fill:C.green},line:{fill:'none',width:0}},yAxis:{visible:true,min:0,max:1400,majorUnit:500,numberFormatCode:'#,##0',textStyle:{fontSize:19,fill:C.muted},line:{fill:'none',width:0},majorGridlines:{fill:C.rule,width:.5}}});
      ch.dataLabels.textStyle.typeface='Instrument Serif';ch.xAxis.textStyle.typeface='Instrument Sans';ch.yAxis.textStyle.typeface='Instrument Sans';
      table(s,before[24].tables[0].cellsReadback,832,230,405,307,{widths:[258,147],fontSize:37,headerSize:25,numeric:[1],colors:{1:C.lilac}});
      text(s,'The gain did not remove every failure',43,584,1194,61,46,{serif:true});foot(s,'1,182 corrections and417 regressions among18,447 seed–photo outcomes; these are not18,447 independent photos.');break;
    }
    case 26:{paired(s,['View-matched (B)','91.21%'],['With relative term (C)','91.69%'],{difference:'+0.48 percentage points',metric:'C minus B · Mean macro recall',interval:'98.75% conditional interval: +0.1001 to +0.8439 pp',scope:'6,149 official-test photographs · 3 fitted seeds'});break;}
    case 27:{
      text(s,'C minus D · Mean macro recall difference',43,143,1194,48,28);text(s,'+0.18 pp',43,220,474,151,116,{serif:true});text(s,'The interval crosses zero',43,392,495,78,43,{serif:true,color:C.red});
      const x=v=>632+(v+.1)/.6*561;rule(s,632,355,561,C.rule,1.5);const zero=x(0);block(s,zero,267,0,177,'none',C.muted,0);
      rule(s,x(-.0692),355,x(.4194)-x(-.0692),C.lilac,5);for(const v of [-.0692,.4194])block(s,x(v),338,0,34,'none',C.lilac,0);s.shapes.add({geometry:'ellipse',name:MARK+'C-D estimate',position:{left:x(.1764)-8,top:347,width:16,height:16},fill:C.green,line:{fill:'none',width:0}});
      [-.1,0,.2,.4,.5].forEach(v=>text(s,(v===0?'0':v.toFixed(1))+' pp',x(v)-43,449,86,43,21,{align:'center'}));
      text(s,'[−0.0692, +0.4194] pp',590,523,639,72,46,{serif:true,align:'center'});foot(s,'98.75% conditional interval. D retains B and disrupts only relative pairing. Unresolved does not mean equivalent.');break;
    }
    case 28:{
      table(s,[['Question','Comparison','Mean macro change'],['Added view guidance','B − A','+4.40 pp'],['Extra relative term','C − B','+0.48 pp'],['Pairing explanation','C − D','Unresolved']],43,225,1194,350,{widths:[531,255,408],fontSize:34,headerSize:28,numeric:[1,2],emphasisCol:2});text(s,'Performance gain and mechanism are separate claims',43,597,1194,52,39,{serif:true});foot(s,'Established methods underpin the design. Exact contrasts and controls remain visible.');break;
    }
    case 29:{
      paired(s,['Compact','133 / 138'],['Qwen A43','121 / 138']);
      table(s,before[28].tables[0].cellsReadback,43,461,1194,129,{widths:[398,398,398],fontSize:43,headerSize:26,numeric:[0,1,2]});
      text(s,'Photographs per reference class',43,601,1194,43,25,{align:'center'});foot(s,'138 exposed development photographs. Different retained pipelines and skewed class support; not field accuracy.');break;
    }
    case 31:{
      table(s,[['Follow-up','What we observed','Decision'],['Adaptive policy','Overall benefit criteria not met','Do not promote'],['Bridge relative term','Extra gain remained uncertain','Keep separate'],['Feature transfer','No established gain over C','Do not promote']],43,223,1194,366,{widths:[311,569,314],fontSize:28,headerSize:28,colors:{2:C.red}});
      text(s,'Additional machinery must earn its place',43,602,1194,48,39,{serif:true});foot(s,'Separate exposed-validation follow-ups. These do not change the official-test A/B/C/D result.');break;
    }
    case 32:{
      text(s,'Tomato: change the view',65,157,486,67,42,{serif:true,color:C.red});text(s,'Flowers: compare and pull apart',729,157,486,67,38,{serif:true,color:C.red});
      photo(s,'tomato-t013-original.jpg',89,273,442,270,'Actual Tomato workbench photograph');photo(s,'flowers-74.jpg',767,273,408,270,'Actual Flowers74 demonstration photograph');
      text(s,'Original, crop, class scores',65,559,486,49,25,{align:'center'});text(s,'A/B, Whole, Details, Together',729,559,486,49,25,{align:'center'});text(s,'5 minutes: operate images, inspect a failure, return to the full study',76,632,1128,48,27,{bold:true,align:'center'});break;
    }
    case 33:{
      banner(s,'A better trained compact recognizer, with inspectable evidence');
      text(s,'+4.40 pp',60,236,525,178,137,{serif:true});text(s,'Flowers macro recall',60,405,525,42,30,{serif:true});sample(s,arm,'arm-B-',787,263,368,156);
      text(s,'Teacher during training. Student at deployment.',44,543,1192,67,42,{serif:true,align:'center'});foot(s,'The workbench traces actual inputs and outputs. Tomato reliability and independent evaluation remain open.');break;
    }
    case 35:{
      const tabs=before[34].tables.map(t=>t.cellsReadback);
      table(s,tabs[0],43,212,553,368,{widths:[271,142,140],fontSize:25,headerSize:22,numeric:[1,2]});table(s,tabs[1],618,212,619,368,{widths:[124,156,339],fontSize:23,headerSize:22,numeric:[1,2]});foot(s,'6,149 test photographs /102 classes /3 fitted seeds. Means and contrasts rounded independently.');break;
    }
    case 36:{
      text(s,'A = G\nB = G + 0.25 V\nC = B + 0.10 R\nD = B + 0.10 Rπ',43,203,586,376,43,{serif:true});
      text(s,'G = 0.75 H + 0.25 K',694,190,537,72,38,{serif:true});text(s,'H  True-label learning\nK  Global teacher guidance\nV  Mean over10 matching views\nR  Detail-minus-overview changes',694,304,537,230,27);
      foot(s,'Temperature4. Fixed teacher targets. D disrupts only R; correctly matched V is retained.');break;
    }
    case 37:{
      table(s,[['Adaptive stage','Qualified'],['Epochs6–20','1 / 756'],['Epochs21–40','0 / 1,020'],['Epochs41–60','0 / 1,020']],43,208,542,303,{widths:[335,207],fontSize:29,headerSize:26,numeric:[1]});
      text(s,'Required:20% in every stage\n1 distinct anchor /30 required',43,538,545,98,27,{color:C.red});text(s,'Bridge mean recall',677,191,554,63,43,{serif:true});
      text(s,'Nested                 90.654%\nView-matched     92.647%\nRelative                92.712%',677,280,554,168,28);text(s,'REL−VM +0.065 pp\n95% interval [−0.458, +0.588] pp',677,515,554,105,26,{color:C.red});foot(s,'Separate exposed validation. Qualified feedback is not recognition accuracy. Bridge does not repair adaptive gates.');break;
    }
    case 38:{
      text(s,'F = B + feature alignment',43,172,1194,64,42,{serif:true});text(s,'C = B + relative term',43,245,1194,49,28);text(s,'−0.457516 pp',43,321,1194,155,113,{serif:true,color:C.red,align:'center'});
      text(s,'F minus C · [−1.111111, +0.196078] pp',43,493,1194,83,49,{serif:true,align:'center'});text(s,'All three seed differences were negative',43,592,1194,49,29,{align:'center'});foot(s,'95% interval.1,020 exposed-validation photographs /102 classes /3 seeds. No promotion.');break;
    }
    case 39:{table(s,before[38].tables[0].cellsReadback,43,210,1194,389,{widths:[307,453,434],fontSize:25,headerSize:26});foot(s,'Separate populations and questions. No pooled accuracy or verified crop diagnosis.');break;}
    case 40:{table(s,before[39].tables[0].cellsReadback,43,195,1194,389,{widths:[597,597],fontSize:28,headerSize:26});text(s,'38 historical stages and a feature-transfer addendum',43,604,1194,48,35,{serif:true});foot(s,'Established ideas, attributed methods and traceable experiments. Different protocols retain their own results.');break;}
    default:throw Error('No explicit full-template composition: '+n);
  }
}

export async function initializeLocal({presentation}){
  if(presentation.slides.items.length!==8)throw Error('Expected the actual eight-slide imported proof');
  const before=JSON.parse(await fs.readFile(BEFORE,'utf8'));
  for(let i=0;i<8;i++){const n=PROOFS[i],s=presentation.slides.getItem(i);if(has(s,n))continue;s.speakerNotes.text=before[n-1].notes.text;s.hidden=false;marker(s,n);if(n===30){s.placeholders.getItem('title').text='Tomato reliability remains unresolved';s.placeholders.getItem('title').text.fontSize=76;s.speakerNotes.text=s.speakerNotes.text.replace('The practical repair is to validate input rejection and external recognition before claiming disease detection.','Supported-disease recognition errors and unvalidated healthy/background rejection are separate problems. Rejection alone is not a proven repair for late-blight errors. Both need independent evaluation.');}if(n===34){const next=s.shapes.items.find(sh=>sh.toSnapshot().name==='tomato-next');if(next)next.text='Next: independent Tomato\nevaluation and rejection';}}
  await closeNarrationTiming({presentation});
  return {anchors:PROOFS,masters:presentation.masters.items.map(m=>m.name),layouts:presentation.layouts.items.map(l=>l.name)};
}

export async function addBatch({presentation,input}){
  const before=JSON.parse(await fs.readFile(BEFORE,'utf8')),source=JSON.parse(await fs.readFile(SOURCE,'utf8'));
  const added=[],existing=[];
  for(const n of input.slides){if(findSlide(presentation,n)){existing.push(n);continue;}if(PROOFS.includes(n)||!LAYOUT[n])throw Error('Invalid new folio');
    const layout=presentation.layouts.items.find(l=>l.name.startsWith('LeafLab '+String(LAYOUT[n]).padStart(2,'0')+' '));if(!layout)throw Error('Missing exact native template layout');
    const s=presentation.slides.add({layoutId:layout.id});s.placeholders.addFromLayout();for(const sh of s.placeholders.items){sh.text='';}
    title(s,n,TITLES[n]);populate(s,n,source,before);s.speakerNotes.text=before[n-1].notes.text;s.hidden=n>34;marker(s,n);purgeUnusedPlaceholders(presentation,s);added.push(n);
  }
  return {added,existing,total:presentation.slides.items.length};
}

export async function orderAndAudit({presentation,input}){
  const slides=Array.from({length:40},(_,i)=>{const s=findSlide(presentation,i+1);if(!s)throw Error('Missing full-template folio'+(i+1));return s;});
  presentation.slides.reorder(slides.map(s=>s.toSnapshot().aid));
  const output=[];
  for(const s of presentation.slides.items){const v=s.toSnapshot();v.tables.forEach((t,i)=>{const tb=s.tables.items[i];t.cellsReadback=Array.from({length:t.rows},(_,r)=>Array.from({length:t.cols},(_,c)=>tb.getCell(r,c).value));});v.charts.forEach((c,i)=>{const chart=s.charts.items[i];c.categoriesReadback=chart.categories;c.seriesReadback=chart.series.items.map(a=>({name:a.name,values:a.values,categories:a.categories}));});const names=new Map(v.shapes.map(sh=>[sh.id,sh.name]));v.connectorReadback=s.shapes.items.filter(sh=>sh.connector).map(sh=>{const c=sh.connector;return {...c,fromName:names.get(c.fromElementId),toName:names.get(c.toElementId),tail:sh.connectorTail,head:sh.connectorHead};});output.push(v);}
  const path=ROOT+'/'+input.file;await fs.writeFile(path,JSON.stringify(output,null,2));
  return {path,count:output.length,hidden:output.filter(s=>s.hidden).map(s=>s.index+1),notes:output.filter(s=>s.notes?.text).length,nativeTables:output.reduce((a,s)=>a+s.tables.length,0),nativeCharts:output.reduce((a,s)=>a+s.charts.length,0),masters:presentation.masters.items.map(m=>m.name),layouts:presentation.layouts.items.length};
}

export async function closeVisualIssues({presentation,input}){
  const before=JSON.parse(await fs.readFile(BEFORE,'utf8')),source=JSON.parse(await fs.readFile(SOURCE,'utf8'));
  for(const n of input.slides){
    const s=findSlide(presentation,n);if(!s||PROOFS.includes(n))throw Error('Repair requires an existing authored, non-proof folio');
    const snapshot=s.toSnapshot();presentation.delete(['shapes','images','tables','charts','artifacts'].flatMap(k=>snapshot[k].map(v=>v.aid)));
    s.placeholders.addFromLayout();for(const sh of s.placeholders.items)sh.text='';title(s,n,TITLES[n]);populate(s,n,source,before);s.speakerNotes.text=before[n-1].notes.text;s.hidden=n>34;marker(s,n);purgeUnusedPlaceholders(presentation,s);
  }
  const pairs=[['adds10','adds 10'],['all10','all 10'],['All10','All 10'],['over10','over 10'],['to224','to 224'],['of102','of 102'],['across102','across 102'],['and417','and 417'],['among18,447','among 18,447'],['not18,447','not 18,447'],['/102','/ 102'],['/3','/ 3'],['Epochs6','Epochs 6'],['Epochs21','Epochs 21'],['Epochs41','Epochs 41'],['Required:20','Required: 20'],['Temperature4','Temperature 4'],['interval.1,020','interval. 1,020'],['Class102','Class 102'],['Class1','Class 1'],['Class2','Class 2']];
  const spacing=v=>pairs.reduce((text,[a,b])=>text.split(a).join(b),v);
  let changes=0;
  for(const s of presentation.slides.items){for(const sh of s.shapes.items){const v=sh.toSnapshot().text;if(typeof v==='string'&&v!==spacing(v)){sh.text=spacing(v);changes++;}}for(const t of s.tables.items){const snap=t.toSnapshot();for(let r=0;r<snap.rows;r++)for(let c=0;c<snap.cols;c++){const cell=t.getCell(r,c),v=cell.value;if(typeof v==='string'&&v!==spacing(v)){cell.value=spacing(v);changes++;}}}}
  const chart=findSlide(presentation,25).charts.items[0];chart.dataLabels.numberFormatCode='#,##0';
  return {repaired:input.slides,spacingChanges:changes,chartDataUnchanged:true};
}

export async function removeUnusedPlaceholders({presentation}){
  const removed=[];
  for(let i=0;i<presentation.slides.items.length;i++){
    const s=presentation.slides.items[i];
    const count=purgeUnusedPlaceholders(presentation,s);
    if(count)removed.push({slide:i+1,count});
  }
  return {removed,mastersUnchanged:presentation.masters.items.length===2,slideCount:presentation.slides.items.length};
}

export async function closeNarrationTiming({presentation}){
  const s=findSlide(presentation,30);
  const script='The public-photo screen matches five of ten source labels across seven groups. This classifier has no healthy or background answer. A high score can accompany an unsupported crop. Supported-disease recognition errors and unvalidated input rejection are separate problems. Rejection alone is not a proven repair for late-blight errors. Both need independent evaluation.';
  s.speakerNotes.text=s.speakerNotes.text.replace(/Spoken script:\n[\s\S]*?\n\nPresenter action:/u,'Spoken script:\n'+script+'\n\nPresenter action:');
  return {slide:30,spokenWords:script.split(/\s+/u).length,visualContentUnchanged:true};
}
