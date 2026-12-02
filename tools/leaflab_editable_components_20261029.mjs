import fs from 'node:fs/promises';
import {isDeepStrictEqual} from 'node:util';

export const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const assets='/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029-final/demo/assets/';
const C={paper:'#F5F2E9',green:'#163E32',ink:'#193D34',lilac:'#9980AF',pale:'#E5DCEE',sage:'#E4E8DC',red:'#B44E35',muted:'#5A6A60',rule:'#BFC9BA'};
const marker='LeafLab editable v1 / ';
const normalize=x=>JSON.parse(JSON.stringify(x));

export function replacementPlan(current,before){
  if(current.aid!==before.aid||current.index!==before.index)throw Error('Slide identity/order changed');
  if(current.shapes.some(x=>x.name===marker+'title'))return {done:true,deleteIds:[]};
  if(!isDeepStrictEqual(normalize(current),normalize(before)))throw Error('Saved slide changed since the preservation snapshot');
  const deleteIds=['shapes','images','tables','charts','artifacts'].flatMap(k=>(current[k]||[]).map(x=>x.aid));
  if(deleteIds.some(x=>!/^sh\/|^im\/|^tb\/|^ch\/|^ea\//.test(x)))throw Error('Refusing an unexpected visual anchor');
  return {done:false,deleteIds};
}

function t(s,value,x,y,w,h,size=28,{color=C.ink,serif=false,align='left',bold=serif,name}={}){
  const a=s.shapes.add({geometry:'textbox',name:marker+(name||value.slice(0,72)),position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
  a.text=value;
  a.text.style={typeface:serif?'Didot':'Arial',fontSize:size,color,bold,alignment:align,verticalAlignment:'middle',insets:0,wrap:'square',autoFit:'shrinkText'};
  return a;
}
function rect(s,x,y,w,h,fill='none',stroke=C.rule,rounded=0){
  return s.shapes.add({geometry:'rect',name:marker+'diagram frame',position:{left:x,top:y,width:w,height:h},fill,line:{fill:stroke,width:1.5},...(rounded?{borderRadius:rounded}:{})});
}
function line(s,x,y,w,color=C.rule,width=1){return s.shapes.add({geometry:'line',name:marker+'rule',position:{left:x,top:y,width:w,height:0},fill:'none',line:{fill:color,width}});}
function photo(s,file,x,y,w,h,alt,fit='contain'){
  return s.images.add({path:assets+file,alt,fit,position:{left:x,top:y,width:w,height:h}});
}
function caption(s,value,x,y,w,size=18,color=C.muted){return t(s,value,x,y,w,44,size,{color});}
function foot(s,value){t(s,value,42,656,1150,42,18,{color:C.muted});}
function init(s,n,title){
  s.background.fill=C.paper;
  const size=n===6?50:title.length>51?53:title.length>40?58:64;
  t(s,title,42,n===6?36:24,1196,n===6?108:119,size,{serif:true,color:C.green,name:'title'});
  t(s,String(n).padStart(2,'0'),1203,675,35,24,18,{serif:true,color:C.green,align:'right'});
}
function node(s,label,x,y,w,h,{fill=C.paper,color=C.green,size=27,stroke=C.green}={}){
  const a=rect(s,x,y,w,h,fill,stroke,12);
  a.text=label;a.name=marker+'diagram '+label;
  a.text.style={typeface:'Arial',fontSize:size,color,alignment:'center',verticalAlignment:'middle',insets:14,wrap:'square',autoFit:'shrinkText'};
  return a;
}
function edge(s,a,b,color=C.green,from='right',to='left'){
  return s.shapes.connect(a,b,{kind:'elbow',fromSide:from,toSide:to,line:{fill:color,width:2.2},tail:{type:'triangle',width:'med',length:'med'}});
}
function vector(s,x,y,w=175,h=65,{fill=C.paper,dots=C.lilac,label}={}){
  const a=rect(s,x,y,w,h,fill,C.green,5);
  for(let i=0;i<4;i++)s.shapes.add({geometry:'ellipse',name:marker+'schematic vector component',position:{left:x+12+i*(w-55)/4,top:y+h/2-9,width:18,height:18},fill:dots,line:{fill:'none',width:0}});
  t(s,'···',x+w-40,y+7,35,h-14,24,{color:C.green,align:'center'});
  if(label)caption(s,label,x,y+h+6,w,17);
  return a;
}
function tiles(s,x,y,size=92,gap=10,{overview=false}={}){
  const all=[];
  for(let i=overview?0:1;i<10;i++){
    const j=overview?i:i-1;
    all.push(photo(s,`flowers-separate-retained-view-${i}.png`,x+j%3*(size+gap),y+Math.floor(j/3)*(size+gap),size,size,`Actual historical B/17 student capture ${i}; not an official-test prediction`));
  }return all;
}
function table(s,values,x,y,w,h,{widths,fontSize=28,colors={},numericCols=[],headerSize=25}={}){
  const a=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:w,height:h,values,...(widths?{columnWidths:widths}:{})});
  a.styleOptions={headerRow:true,bandedRows:false};
  a.borders.assign({fill:C.rule,width:.7,style:'solid'});
  for(let r=0;r<values.length;r++)for(let c=0;c<values[0].length;c++){
    const cell=a.getCell(r,c);cell.fill=C.paper;
    cell.text.style={typeface:r&&numericCols.includes(c)?'Didot':'Arial',fontSize:r?fontSize:headerSize,color:colors[c]||C.green,bold:r===0||numericCols.includes(c),alignment:numericCols.includes(c)?'center':'left',verticalAlignment:'middle',insets:12,wrap:'square',autoFit:'shrinkText'};
  }
  return a;
}
function three(s,items){
  items.forEach(([h,b],i)=>{
    const x=42+i*408;line(s,x,198,365,C.lilac,3);
    t(s,h,x,224,365,104,37,{serif:true,color:C.green});
    t(s,b,x,359,352,159,28);
  });
}
function pair(s,l,r,{left=C.lilac,right=C.green,y=177,size=128}={}){
  t(s,l[0],58,y,548,60,31,{color:C.ink,align:'center'});
  t(s,r[0],673,y,548,60,31,{color:C.ink,align:'center'});
  t(s,l[1],42,y+66,574,156,size,{serif:true,color:left,align:'center'});
  t(s,r[1],664,y+66,574,156,size,{serif:true,color:right,align:'center'});
}
function notes(before){
  const value=before.notes?.text||'';
  const at=value.indexOf('\n\nArtwork provenance (not narration):');
  if(at<0)return value;
  const after=value.slice(at);
  const precision=after.match(/(?:\n\n)(Presenter precision:[\s\S]*)$/);
  return value.slice(0,at)+(precision?'\n\n'+precision[1]:'');
}

function encoderDiagram(s){
  const a=node(s,'Shared MobileNetV3\nSmall encoder',479,299,349,148,{fill:C.pale,stroke:C.lilac,size:30});
  const input=rect(s,42,204,264,356,'none','none');
  const output=rect(s,943,251,287,297,'none','none');
  for(let j=0;j<10;j++){
    const v=vector(s,946+j%2*145,254+Math.floor(j/2)*60,128,47);
    v.name=marker+'feature vector '+j;
  }
  edge(s,input,a);edge(s,a,output);
  t(s,'10 feature vectors',933,177,300,71,31,{serif:true,align:'center'});
  t(s,'Same learned weights for every view',410,582,817,48,31,{serif:true,align:'center'});
  foot(s,'1,114,194 student parameters · One vector per input view · Schematic, not measured feature values.');
}

function controlDiagram(s){
  t(s,'D keeps matched-view targets',42,177,1177,55,35,{serif:true});
  const a=node(s,'Teacher view j',42,258,345,86,{fill:C.pale,stroke:C.lilac,size:29});
  const b=node(s,'Student view j',867,258,345,86,{size:29});edge(s,a,b,C.lilac);
  caption(s,'Matched-view guidance (V)',422,241,409,23,C.lilac);
  t(s,'Only relative pairs are disrupted',42,391,1176,53,35,{serif:true,color:C.red});
  const c=node(s,'Teacher: tπ(j) − t₀',42,501,430,107,{fill:C.pale,stroke:C.lilac,size:29});
  const d=node(s,'Student: sⱼ − s₀',799,501,413,107,{size:29});edge(s,c,d,C.red);
  caption(s,'Relative term only (R)',490,466,290,22,C.red);
  foot(s,'D retains G and correctly matched V · Only R uses a deterministic nine-cycle without fixed points.');
}

function populate(s,n,spec){
  init(s,n,spec.title);
  switch(n){
    case 1:{
      const title=s.shapes.items.find(x=>x.name===marker+'title');title.text='LeafLab';title.position={left:42,top:194,width:560,height:184};title.text.style={typeface:'Didot',fontSize:162,bold:true,color:C.green,alignment:'left',verticalAlignment:'middle',insets:0,wrap:'none',autoFit:'shrinkText'};
      line(s,43,47,814,C.green);rect(s,930,43,302,460,C.pale,'none');
      rect(s,621,66,591,328,'#FFFFFF','none');photo(s,'tomato-t013-original.jpg',625,70,583,320,'Actual retained T013 original; source-reference Leaf mold');
      t(s,'Compact image recognition',44,387,760,64,38,{bold:true,color:C.green});
      t(s,'Visual inputs',44,475,298,57,30,{color:C.green});t(s,'Teacher guidance',359,475,352,57,30,{color:C.green});
      rect(s,923,345,316,302,'#FFFFFF','none');photo(s,'flowers-separate-retained-view-0.png',927,349,308,294,'Actual historical B/17 student overview; illustrative, not a test-case result');
      t(s,'Research presentation',44,563,690,45,29,{color:C.green});
      t(s,'Member 1  ·  Member 2  ·  Member 3',44,612,660,36,23,{color:C.green});
      line(s,43,673,740,C.green);caption(s,'Authentic retained photographs',835,653,350,17);
      break;
    }
    case 2:{
      t(s,'Photograph',42,180,310,45,28,{bold:true});photo(s,'flowers-separate-retained-view-0.png',42,242,315,315,'Actual historical student overview');
      const a=node(s,'Compact\nrecognizer',475,313,285,142,{fill:C.green,color:C.paper,size:32});
      const b=node(s,'Class scores\np₁ … p₁₀₂',914,312,291,144,{fill:C.pale,size:31,stroke:C.lilac});
      const p=rect(s,42,242,315,315,'none','none');edge(s,p,a);edge(s,a,b);
      t(s,'Highest score → predicted class',831,494,380,85,29,{serif:true});
      foot(s,'Schematic · Actual historical input photograph; no invented score values.');break;
    }
    case 3:
      photo(s,'flowers-separate-retained-view-0.png',43,205,449,350,'Actual whole-image historical student input');
      photo(s,'flowers-separate-retained-view-5.png',790,205,448,350,'Actual saved center-detail capture');
      t(s,'Whole-image context',43,567,449,55,32,{serif:true});t(s,'Small visual cues',790,567,448,55,32,{serif:true});
      t(s,'Limited input\nresolution',520,314,246,115,30,{serif:true,color:C.lilac,align:'center'});
      foot(s,'Design reason, not a measured mechanism · Historical B/17 captures, not official-test case results.');break;
    case 4:
      photo(s,'tomato-t013-original.jpg',42,186,564,332,'Actual T013 original; whole-photo reference Leaf mold');
      photo(s,'tomato-t013-crop.png',674,186,564,332,'Actual saved crop [180,180,440,400]');
      t(s,'Original: Early blight',42,531,564,50,32,{serif:true});t(s,'Close crop: Late blight',674,531,564,50,32,{serif:true});
      caption(s,'Whole-photo reference: Leaf mold',42,587,590,24,C.red);caption(s,'Crop truth unavailable',674,587,564,24,C.red);
      foot(s,'Saved E02 / T013 · Crop scores: Early 0.4998 / Late 0.5001 · Raw 0–1 scores, uncalibrated.');break;
    case 5:
      t(s,'Tomato',42,177,555,60,45,{serif:true,color:C.red});t(s,'Flowers',684,177,554,60,45,{serif:true});
      photo(s,'tomato-t007-original.jpg',42,260,555,264,'Actual retained Tomato photograph');photo(s,'flowers-74.jpg',684,260,554,264,'Actual retained Flowers74 photograph');
      t(s,'Input sensitivity',42,545,555,57,32,{serif:true});t(s,'Controlled teaching comparison',684,545,554,57,32,{serif:true});
      foot(s,'Separate application checks and controlled training study. Results stay within each study.');break;
    case 6:
      three(s,[['Keep the recognizer fixed','Same compact architecture and the same ten-view input recipe'],['Change training guidance','Alter the training objectives that guide the student'],['Measure gains and losses','Check corrected and regressed predictions on frozen models']]);
      foot(s,'Fixed architecture and inputs, not identical learned weights across teaching recipes.');break;
    case 7:
      t(s,'1 overview',42,168,470,55,39,{serif:true});photo(s,'flowers-separate-retained-view-0.png',42,245,350,350,'Actual overview capture');
      t(s,'+',459,359,100,100,75,{serif:true,color:C.lilac,align:'center'});t(s,'9 overlapping details',663,168,560,55,39,{serif:true});tiles(s,679,242,111,12);
      foot(s,'Same input recipe in every arm · Actual historical B/17 captures; not official-test photographs.');break;
    case 8:{
      photo(s,'flowers-separate-retained-view-0.png',42,215,390,390,'Actual whole-image student capture');
      const a=node(s,'Resize the\nwhole image',494,325,308,120,{fill:C.pale,stroke:C.lilac,size:31});const b=node(s,'224 × 224\nstudent overview',939,325,281,120,{size:29});edge(s,a,b);
      t(s,'Keep the wider scene',526,503,676,80,40,{serif:true});foot(s,'Historical B/17 illustration · Schematic preprocessing, not a detected feature or lesion.');break;
    }
    case 9:{
      photo(s,'flowers-separate-retained-view-0.png',42,223,367,367,'Actual historical overview');
      for(let j=0;j<3;j++)for(let i=0;i<3;i++)rect(s,42+i*91.75,223+j*91.75,183.5,183.5,'none',C.lilac);
      tiles(s,710,211,117,10);t(s,'Half-width, half-height regions',42,600,1160,43,31,{serif:true});
      foot(s,'3 × 3 overlapping positions · Each becomes 224 × 224 · Fixed regions, not detected features.');break;
    }
    case 10:{
      tiles(s,42,204,82,9,{overview:true});
      encoderDiagram(s);break;
    }
    case 11:{
      t(s,'Detail class scores',58,176,440,53,31,{bold:true});
      const vectors=[];for(let r=0;r<3;r++)for(let c=0;c<3;c++)vectors.push(vector(s,48+c*157,251+r*105,142,66));
      const a=node(s,'Weights learned\nfor each class',634,328,281,128,{fill:C.pale,stroke:C.lilac,size:29});
      for(const k of [2,5,8])edge(s,vectors[k],a);
      const b=vector(s,1005,355,218,71);edge(s,a,b);
      t(s,'One pooled detail\nscore vector',962,234,270,97,31,{align:'center',bold:true});
      caption(s,'102 class scores',1005,451,218,26,C.green);caption(s,'9 views × 102 classes',60,571,490,29,C.green);
      foot(s,'Schematic · Class-specific, input-dependent attention; no measured attention weights shown.');break;
    }
    case 12:{
      const a=node(s,'Overview\nprobabilities',42,229,321,107,{fill:C.pale,stroke:C.lilac,size:30});
      const b=node(s,'Pooled-detail\nprobabilities',42,425,321,107,{size:30});
      const c=node(s,'Equal\naverage',526,326,264,118,{fill:C.sage,size:33});const d=node(s,'Final\nprobabilities',952,326,273,118,{fill:C.pale,stroke:C.lilac,size:30});
      edge(s,a,c,C.lilac);edge(s,b,c);edge(s,c,d);t(s,'Final = ½ overview + ½ detail',42,570,1187,63,47,{serif:true,align:'center'});
      foot(s,'Same fusion in every training arm · The average combines branch probabilities.');break;
    }
    case 13:{
      t(s,'Which class the image belongs to',42,183,500,67,28);t(s,'Relative class preferences',717,183,504,67,28);
      const a=node(s,'True class label',42,281,498,110,{fill:C.sage,size:34});const b=node(s,'Teacher class scores',717,281,504,110,{fill:C.pale,stroke:C.lilac,size:34});
      const d=node(s,'Student learns from both',401,523,480,82,{fill:C.paper,size:30});edge(s,a,d,C.green,'bottom','top');edge(s,b,d,C.lilac,'bottom','top');
      foot(s,'Both labels and a teacher are already used in ordinary teaching (A).');break;
    }
    case 14:{
      t(s,'TRAINING',42,170,450,48,24,{color:C.lilac,bold:true});
      const a=node(s,'Frozen DINOv2\n+ Flowers head',42,242,385,127,{fill:C.pale,stroke:C.lilac,size:32});const b=node(s,'Compact student',774,242,446,127,{fill:C.sage,size:34});edge(s,a,b,C.lilac);
      caption(s,'Guide student learning',458,251,290,27,C.lilac);line(s,42,411,1178);
      t(s,'DEPLOYMENT',42,437,450,48,24,{color:C.green,bold:true});const i=node(s,'Image',42,515,248,89,{size:31});const m=node(s,'Student alone',491,515,337,89,{fill:C.sage,size:31});const o=node(s,'Prediction',1002,515,219,89,{size:30});edge(s,i,m);edge(s,m,o);
      foot(s,'Vision teacher used during training only · No teacher inference in deployment.');break;
    }
    case 15:{
      const a=node(s,'A: true labels',42,217,418,93,{fill:C.sage,size:31});const b=node(s,'A: global teacher target',42,404,418,103,{fill:C.pale,stroke:C.lilac,size:29});const c=node(s,'Compact student\nOverview + 9 details',777,310,435,149,{size:32});edge(s,a,c);edge(s,b,c,C.lilac);
      t(s,'Same ten student views',42,559,1174,59,41,{serif:true});foot(s,'Global target uses retained center-crop preprocessing. A already includes distillation.');break;
    }
    case 16:{
      t(s,'B retains all A guidance',42,167,1142,50,32,{serif:true});t(s,'10 corresponding view targets',42,232,1165,54,39,{serif:true});
      caption(s,'Teacher targets',42,297,450,23,C.lilac);
      for(let i=0;i<10;i++){
        const x=45+i*119;const a=node(s,String(i),x,351,91,65,{fill:C.pale,stroke:C.lilac,size:29});const b=node(s,String(i),x,499,91,65,{size:29});edge(s,a,b,C.lilac,'bottom','top');
      }
      caption(s,'Student view scores',42,583,600,23,C.green);
      foot(s,'0 overview, 1–9 details · Same source rectangles · Student 224 × 224 / teacher 448 × 448.');break;
    }
    case 17:{
      t(s,'Teacher: detail minus overview',42,184,1169,48,31,{color:C.lilac,bold:true});
      const a=vector(s,42,263,219,72,{fill:C.pale});const b=vector(s,362,263,219,72,{fill:C.pale});t(s,'−',281,265,58,66,51,{serif:true,align:'center'});
      caption(s,'tⱼ',42,344,215,31,C.lilac);caption(s,'t₀',362,344,215,31,C.lilac);
      t(s,'Student: detail minus overview',42,429,1169,48,31,{bold:true});
      vector(s,42,505,219,72,{dots:C.green});vector(s,362,505,219,72,{dots:C.green});t(s,'−',281,505,58,66,51,{serif:true,align:'center'});
      caption(s,'sⱼ',42,587,219,31,C.green);caption(s,'s₀',362,587,219,31,C.green);
      t(s,'Match these\nrelative changes',778,313,441,155,48,{serif:true,color:C.red,align:'center'});
      foot(s,'C retains all B guidance · Nine detail-minus-overview class-score differences · Schematic.');break;
    }
    case 18:{
      controlDiagram(s);break;
    }
    case 19:{
      t(s,'Same architecture and ten views',42,168,1169,57,34,{serif:true});
      const objectiveTable=table(s,[['A','B','C','D'],['G','G + 0.25 V','G + 0.25 V\n+ 0.10 R','G + 0.25 V\n+ 0.10 Rπ']],42,279,1196,210,{widths:[299,299,299,299],fontSize:29,headerSize:33,colors:{1:C.lilac},numericCols:[0,1,2,3]});
      for(let c=0;c<4;c++)objectiveTable.getCell(1,c).text.style={typeface:'Arial',fontSize:29,bold:false};
      t(s,'20 epochs per fit',42,544,557,66,36,{serif:true});t(s,'3 fitted seeds: 17, 29, 43',672,544,566,66,36,{serif:true});
      foot(s,'Same training protocol · Matched initialization and training order within each seed.');break;
    }
    case 20:{
      const vals=[['1,020','Training photos','Learn model weights'],['1,020','Validation photos','Select checkpoints'],['6,149','Official-test photos','Evaluate frozen selections']];
      vals.forEach((a,i)=>{const x=42+i*409;line(s,x,202,366,i===1?C.lilac:C.green,3);t(s,a[0],x,253,366,119,83,{serif:true,color:i===1?C.lilac:C.green});t(s,a[1],x,399,365,74,29,{bold:true});t(s,a[2],x,495,365,80,27);});
      foot(s,'102 flower classes · Training, selection and testing have separate roles · No test-based reselection.');break;
    }
    case 21:
      t(s,'Recall: correct within one class',42,183,1187,61,36,{serif:true});
      t(s,'Correct test photos in the class',84,294,1110,61,41,{serif:true,align:'center'});line(s,180,371,920,C.green,2);
      t(s,'All test photos in that class',84,390,1110,61,41,{serif:true,align:'center'});
      t(s,'Macro recall = mean of 102 class recalls',42,535,1187,74,41,{serif:true,align:'center'});
      foot(s,'Macro recall: equal weight per class · Accuracy: equal weight per photograph.');break;
    case 22:
      table(s,[['Recipe','Seed 17','Seed 29','Seed 43'],['A  Ordinary','Student','Student','Student'],['B  View-matched','Student','Student','Student'],['C  Relative term','Student','Student','Student'],['D  Disrupted pairs','Student','Student','Student']],42,189,1196,374,{widths:[422,258,258,258],fontSize:27,headerSize:28});
      t(s,'4 recipes × 3 seeds = 12 fitted models',42,589,1196,51,36,{serif:true,align:'center'});foot(s,'Each model evaluated separately; average metrics across three fitted seeds. No seed ensemble.');break;
    case 23:
      pair(s,['Ordinary teaching (A)','86.82%'],['View-matched teaching (B)','91.21%'],{size:126});
      t(s,'+4.40 percentage points',42,434,1196,104,77,{serif:true,align:'center'});t(s,'Mean macro recall',42,549,1196,49,31,{align:'center'});
      t(s,'98.75% conditional interval: +3.6805 to +5.1030 pp',42,609,1196,43,29,{serif:true,align:'center'});foot(s,'6,149 official-test photos / 102 classes / 3 seeds · Means and difference rounded independently.');break;
    case 24:
      t(s,'Macro recall (%)',42,157,1175,56,32);
      table(s,[['Fitted seed','Ordinary (A)','View-matched (B)'],['17','86.35%','91.09%'],['29','87.01%','91.35%'],['43','87.09%','91.20%']],42,235,1196,351,{widths:[398,399,399],fontSize:48,headerSize:31,colors:{1:C.lilac,2:C.green},numericCols:[0,1,2]});
      t(s,'Improvement in each of the 3 fitted seeds',42,600,1196,47,34,{serif:true,color:C.red});foot(s,'6,149 official-test photos · Conditional on these fitted models.');break;
    case 25:
      t(s,'B versus A',42,161,1196,46,30,{serif:true});
      s.charts.add('bar',{position:{left:42,top:231,width:694,height:327},categories:['Corrections','Regressions'],series:[{name:'Seed–photo records',values:[1182,417],fill:C.green,points:[{idx:1,fill:C.red}]}],hasLegend:false,barOptions:{direction:'bar',grouping:'clustered',gapWidth:115},chartFill:'none',chartLine:{fill:'none',width:0},plotAreaFill:'none',plotAreaLine:{fill:'none',width:0},xAxis:{visible:true,majorGridlines:null,textStyle:{fontSize:22,fill:C.ink},line:{fill:'none',width:0}},yAxis:{visible:true,min:0,max:1400,majorUnit:500,numberFormatCode:'#,##0',textStyle:{fontSize:19,fill:C.green},line:{fill:'none',width:0},majorGridlines:null},dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'#,##0',textStyle:{fontSize:36,fill:C.green,bold:true}}});
      t(s,'Class outcomes',826,220,385,55,33,{serif:true});table(s,[['Outcome','Classes'],['Gain','86'],['Unchanged','11'],['Lose','5']],816,295,413,246,{widths:[265,148],fontSize:30,numericCols:[1],headerSize:24});
      t(s,'The gain did not remove every failure.',42,586,1188,54,37,{serif:true});foot(s,'1,182 corrections / 417 regressions are seed–photo records: the same 6,149 photos evaluated three times.');break;
    case 26:
      t(s,'C = B + relative term',42,172,1196,57,36,{serif:true,align:'center'});t(s,'+0.48 pp',42,251,1196,135,112,{serif:true,align:'center'});
      t(s,'C minus B · Mean macro recall difference',42,404,1196,55,30,{align:'center'});t(s,'[+0.1001, +0.8439] pp',42,486,1196,86,60,{serif:true,align:'center'});
      t(s,'98.75% conditional interval above zero',42,591,1196,47,30,{serif:true,align:'center'});foot(s,'6,149 official-test photos · 3 fitted seeds');break;
    case 27:
      t(s,'D keeps matched-view guidance',42,170,1196,52,32,{serif:true});t(s,'Only relative pairs are disrupted',42,231,1196,45,27);
      t(s,'+0.18 pp',42,294,1196,129,108,{serif:true,align:'center'});t(s,'C minus D · Mean macro recall difference',42,443,1196,45,29,{align:'center'});
      t(s,'[−0.0692, +0.4194] pp',42,506,1196,73,54,{serif:true,align:'center'});t(s,'98.75% conditional interval includes zero',42,596,1196,43,28,{color:C.red,align:'center'});
      foot(s,'6,149 official-test photos · 3 fitted seeds · Unresolved mechanism, not evidence of equivalence.');break;
    case 28:
      table(s,[['Question','Comparison','Mean macro change'],['Added view guidance','B − A','+4.40 pp'],['Extra relative term','C − B','+0.48 pp'],['Pairing explanation','C − D','Unresolved']],42,205,1196,369,{widths:[524,262,410],fontSize:32,headerSize:28,numericCols:[1,2]});
      t(s,'Established methods underpin the design',42,597,1196,47,33,{serif:true});foot(s,'Fixed recipes, paired comparisons and saved evidence separate performance from explanation.');break;
    case 29:
      pair(s,['Compact','133 / 138'],['Qwen A43','121 / 138'],{left:C.green,right:C.lilac,size:111});
      t(s,'Class support: photographs per reference class',42,422,1196,40,24,{color:C.muted});
      table(s,[['Early blight','Late blight','Leaf mold'],['14','101','23']],42,478,1196,129,{widths:[398,399,399],fontSize:38,headerSize:27,numericCols:[0,1,2]});
      foot(s,'138 exposed development photos · Different retained pipelines · Scope is this historical cohort.');break;
    case 30:
      t(s,'5 / 10',42,174,614,129,109,{serif:true,color:C.red});t(s,'Source labels matched',42,310,614,61,36,{serif:true});
      t(s,'Late blight  4 / 7\nEarly blight  1 / 1\nCommunity-labelled Leaf mold  0 / 2',42,395,613,162,27);
      photo(s,'tomato-public-eppo-3022.jpg',745,178,490,355,'Actual EPPO3022 source photograph; reference Late blight, model Early blight');
      t(s,'Source: Late blight\nModel: Early blight · EPPO 3022',745,545,490,85,25,{color:C.red});foot(s,'Small purposive public-photo screen, 7 source groups · Stronger independent evaluation is needed.');break;
    case 31:
      [['Adaptive policy','Benefit requirements were not met'],['Bridge supplement','Extra relative benefit remains uncertain'],['Feature transfer','No promotion: feature alignment did not establish a gain']].forEach((a,i)=>{t(s,a[0],42,167+i*150,1196,56,42,{serif:true});t(s,a[1],42,224+i*150,1196,57,29);if(i<2)line(s,42,297+i*150,1196);});
      foot(s,'Separate exposed-validation studies · Not the official-test A/B/C/D comparison.');break;
    case 32:
      t(s,'5 minutes',42,174,614,128,104,{serif:true,color:C.red});
      t(s,'Change the input.\nPull apart the answer.\nReturn to the whole study.',42,338,700,194,42,{serif:true});
      photo(s,'tomato-t013-original.jpg',838,187,395,237,'Actual Tomato input for the operated image workbench');photo(s,'flowers-74.jpg',1004,416,229,194,'Actual selected Flowers74 demonstration case');
      caption(s,'Original → crop → branches → complete evidence',42,571,824,25,C.green);foot(s,'Presenter operates actual local inference or explicitly selected saved replay · No training in the demo.');break;
    case 33:
      three(s,[['Measured result','Added view guidance improved Flowers recognition'],['Bounded explanation','Regressions and the unresolved pairing explanation remain'],['Next evaluation','Tomato reliability needs stronger independent testing']]);
      foot(s,'Separate what the experiment establishes from what still needs evaluation.');break;
    case 34:
      t(s,'+4.40',42,169,786,180,153,{serif:true});t(s,'percentage points',42,365,792,72,55,{serif:true});t(s,'Mean macro recall',42,454,792,48,31);
      photo(s,'flowers-separate-retained-view-0.png',935,202,298,298,'Historical student overview; illustrative photograph, not an official-test example');
      t(s,'Next: independent Tomato evaluation',42,565,1190,62,39,{serif:true});foot(s,'6,149 official-test photos / 3 fitted seeds · Same compact inference architecture · Training-only teacher.');break;
    case 35:
      table(s,[['Recipe','Macro recall','Accuracy'],['A Ordinary','86.82%','84.83%'],['B View-matched','91.21%','88.98%'],['C + relative','91.69%','89.43%'],['D Disrupted relative','91.51%','89.38%']],42,215,558,356,{widths:[274,148,136],fontSize:25,headerSize:22,numericCols:[1,2]});
      table(s,[['Contrast','Δ macro pp','98.75% interval pp'],['B−A','+4.40','[+3.6805, +5.1030]'],['C−A','+4.87','[+4.1566, +5.5825]'],['C−B','+0.48','[+0.1001, +0.8439]'],['C−D','+0.18','[−0.0692, +0.4194]']],623,215,615,356,{widths:[125,158,332],fontSize:24,headerSize:22,numericCols:[1,2]});
      foot(s,'6,149 official-test photos · 102 classes · 3 fitted seeds · Means and contrasts rounded independently.');break;
    case 36:
      t(s,'A = G\nB = G + 0.25 V\nC = B + 0.10 R\nD = B + 0.10 Rπ',42,192,583,392,39);
      t(s,'G = 0.75 H + 0.25 K',696,183,537,72,36);t(s,'H: true-label learning\nK: global teacher guidance\nV: mean over 10 matching views\nR: detail-minus-overview changes',696,293,537,229,27);
      foot(s,'T = 4 · Fixed teacher targets · D disrupts only R; correctly matched V is retained.');break;
    case 37:
      table(s,[['Adaptive stage','Qualified'],['Epochs 6–20','1 / 756'],['Epochs 21–40','0 / 1,020'],['Epochs 41–60','0 / 1,020']],42,211,536,297,{widths:[330,206],fontSize:29,headerSize:26,numericCols:[1]});
      t(s,'Required: 20% in every stage\nQualifying anchors: 1 of 30 required',42,528,547,102,27,{color:C.red});
      t(s,'Bridge mean recall',679,179,548,58,36,{serif:true});t(s,'Nested                 90.654%\nView-matched     92.647%\nRelative                92.712%',679,271,548,166,29);
      t(s,'REL−VM +0.065 pp\n95% interval [−0.458, +0.588] pp',679,498,548,113,27,{color:C.red});foot(s,'Separate exposed validation · Episodes are not accuracy · Bridge does not repair failed adaptive gates.');break;
    case 38:
      t(s,'F = B + feature alignment',42,172,1196,58,37,{serif:true});t(s,'C = B + relative term',42,237,1196,45,28);
      t(s,'F minus C: −0.457516 pp',42,314,1196,116,78,{serif:true,color:C.red});t(s,'[−1.111111, +0.196078] pp',42,456,1196,70,51,{serif:true});
      t(s,'95% interval includes zero · All 3 seed differences negative',42,551,1196,66,30);foot(s,'No promotion · 1,020 exposed validation photos / 102 classes / 3 seeds · Separate study.');break;
    case 39:
      table(s,[['Population','Observed result','Scope'],['138 historical photos','Compact 133/138 · Qwen 121/138','Exposed; different pipelines'],['10 public photos','7 groups · 5/10 source matches','Purposive public-photo screen'],['2 selected crop cases','6 saved responses','Crop truth unavailable'],['12 background photos','36 inputs · 0 top-label flips','Exposed; descriptive only']],42,205,1196,386,{widths:[305,455,436],fontSize:25,headerSize:27});
      foot(s,'Separate questions and populations · No pooled accuracy.');break;
    case 40:
      table(s,[['Method','Reference'],['Oxford Flowers 102','Nilsback & Zisserman, 2008'],['Knowledge distillation','Hinton et al., 2015'],['DINOv2','Oquab et al., 2023'],['MobileNetV3','Howard et al., 2019'],['Consistent teacher / student views','Beyer et al., 2022']],42,191,1196,386,{widths:[598,598],fontSize:28,headerSize:28});
      t(s,'38 historical stages + feature-transfer addendum',42,598,1196,47,32,{serif:true});foot(s,'Established ideas, traceable experiments · Different protocols retain their own results.');break;
    default:throw Error('No explicit layout for slide '+n);
  }
}

export async function applyBatch({presentation,input}){
  const original=JSON.parse(await fs.readFile(root+'/pre-native-components-20261029.json','utf8'));
  const outline=JSON.parse(await fs.readFile(root+'/outline.json','utf8'));
  if(presentation.slides.items.length!==40)throw Error('Expected the same forty-slide saved presentation');
  const work=input.slides.map(n=>{
    if(!Number.isInteger(n)||n<1||n>40)throw Error('Invalid slide');
    const s=presentation.slides.getItem(n-1);const current=s.toSnapshot();
    return {n,s,plan:replacementPlan(current,original[n-1])};
  });
  const changed=[],alreadyNative=[];
  for(const {n,s,plan} of work){
    if(plan.done){alreadyNative.push(n);continue;}
    if(plan.deleteIds.length)presentation.delete(plan.deleteIds);
    populate(s,n,outline.slides[n-1]);
    s.hidden=original[n-1].hidden||false;s.speakerNotes.text=notes(original[n-1]);
    changed.push(n);
  }
  return {slideCount:40,changed,alreadyNative,components:work.map(({n,s})=>{const a=s.toSnapshot();return {n,aid:a.aid,shapes:a.shapes.length,images:a.images.length,tables:a.tables.length,charts:a.charts.length};})};
}

export async function audit({presentation,input}){
  const saved=presentation.slides.items.map(s=>{
    const snap=s.toSnapshot();
    snap.tables.forEach((meta,i)=>{
      const tb=s.tables.items[i];
      meta.cellsReadback=Array.from({length:meta.rows},(_,r)=>Array.from({length:meta.cols},(_,c)=>tb.getCell(r,c).value));
    });
    snap.charts.forEach((meta,i)=>{
      const ch=s.charts.items[i];
      meta.categoriesReadback=ch.categories;
      meta.seriesReadback=ch.series.items.map(series=>({name:series.name,values:series.values,categories:series.categories}));
    });
    return snap;
  });
  const path=root+'/'+(input?.file||'native-components-saved.json');
  await fs.writeFile(path,JSON.stringify(saved,null,2));
  return {path,count:saved.length,hidden:saved.filter(s=>s.hidden).map(s=>s.index+1),nativePages:saved.filter(s=>s.shapes.some(x=>x.name===marker+'title')).length,shapes:saved.reduce((a,s)=>a+s.shapes.length,0),tables:saved.reduce((a,s)=>a+s.tables.length,0),charts:saved.reduce((a,s)=>a+s.charts.length,0),images:saved.reduce((a,s)=>a+s.images.length,0)};
}

export async function polishPilot({presentation}){
  const saved=JSON.parse(await fs.readFile(root+'/native-components-pilot.json','utf8'));
  const chosen=[1,11,23,24,25];
  for(const n of chosen){
    const current=presentation.slides.getItem(n-1).toSnapshot();
    if(!isDeepStrictEqual(normalize(current),normalize(saved[n-1])))throw Error('Pilot changed since inspection: '+n);
  }
  const emphasize={1:['LeafLab'],11:[],23:['86.82%','91.21%','+4.40 percentage points','98.75% conditional interval: +3.6805 to +5.1030 pp'],24:['Improvement in each of the 3 fitted seeds'],25:['B versus A','Class outcomes','The gain did not remove every failure.']};
  for(const n of chosen){
    const s=presentation.slides.getItem(n-1);
    for(const sh of s.shapes.items){const a=sh.toSnapshot();if(a.name===marker+'title'||emphasize[n].includes(a.text))sh.text.bold=true;}
  }
  const first=presentation.slides.getItem(0);
  for(const sh of first.shapes.items){const a=sh.toSnapshot();if(a.name===marker+'rule'&&a.frame?.top===673)sh.position={...a.frame,width:740};}
  const table24=presentation.slides.getItem(23).tables.items[0];
  for(let r=1;r<4;r++)for(let c=0;c<3;c++)table24.getCell(r,c).text.bold=true;
  const chart=presentation.slides.getItem(24).charts.items[0];
  chart.xAxis={visible:true,majorGridlines:null,textStyle:{fontSize:22,fill:C.ink},line:{fill:'none',width:0}};
  chart.yAxis={visible:true,min:0,max:1400,majorUnit:500,numberFormatCode:'#,##0',textStyle:{fontSize:19,fill:C.green},line:{fill:'none',width:0},majorGridlines:null};
  return {polished:chosen};
}

export async function clarifyReviewedSlides({presentation}){
  const checked=JSON.parse(await fs.readFile(root+'/native-components-saved.json','utf8'));
  const outline=JSON.parse(await fs.readFile(root+'/outline.json','utf8'));
  const selected=[10,17,18,19,23,29,36];
  for(const n of selected){
    const expected=normalize(checked[n-1]);
    expected.tables.forEach(t=>delete t.cellsReadback);
    expected.charts.forEach(c=>{delete c.categoriesReadback;delete c.seriesReadback;});
    if(!isDeepStrictEqual(normalize(presentation.slides.getItem(n-1).toSnapshot()),expected))throw Error('Reviewed slide changed: '+n);
  }
  for(const n of [10,18]){
    const s=presentation.slides.getItem(n-1);presentation.delete(s.toSnapshot().shapes.map(a=>a.aid));
    init(s,n,outline.slides[n-1].title);
    if(n===10)encoderDiagram(s);else controlDiagram(s);
  }
  const relative=presentation.slides.getItem(16);
  caption(relative,'sⱼ',42,587,219,31,C.green);caption(relative,'s₀',362,587,219,31,C.green);
  const objectiveTable=presentation.slides.getItem(18).tables.items[0];
  for(let c=0;c<4;c++)objectiveTable.getCell(1,c).text.style={typeface:'Arial',fontSize:29,bold:false};
  for(const sh of presentation.slides.getItem(22).shapes.items){
    if(sh.toSnapshot().frame?.top===656)sh.text='6,149 official-test photos / 102 classes / 3 seeds · Means and difference rounded independently.';
  }
  t(presentation.slides.getItem(28),'Class support: photographs per reference class',42,422,1196,40,24,{color:C.muted});
  for(const sh of presentation.slides.getItem(35).shapes.items){
    const value=sh.toSnapshot().text||'';
    if(value.startsWith('A = G\n'))sh.text.style={typeface:'Arial',fontSize:39,bold:false};
    if(value.startsWith('G = 0.75 H'))sh.text.style={typeface:'Arial',fontSize:36,bold:false};
  }
  return {clarified:selected,photosPreserved:true,scientificValuesChanged:false};
}

export async function finishReviewedPolish({presentation}){
  const checked=JSON.parse(await fs.readFile(root+'/native-components-saved.json','utf8'));
  for(const n of [6,35]){
    const expected=normalize(checked[n-1]);
    expected.tables.forEach(t=>delete t.cellsReadback);
    expected.charts.forEach(c=>{delete c.categoriesReadback;delete c.seriesReadback;});
    if(!isDeepStrictEqual(normalize(presentation.slides.getItem(n-1).toSnapshot()),expected))throw Error('Reviewed slide changed: '+n);
  }
  const six=presentation.slides.getItem(5).shapes.items.find(s=>s.name===marker+'title');
  six.position={left:42,top:36,width:1196,height:108};six.text.fontSize=50;
  const thirtyFive=presentation.slides.getItem(34);
  const values=checked[34].tables[1].cellsReadback;
  presentation.delete(thirtyFive.toSnapshot().tables[1].aid);
  table(thirtyFive,values,623,215,615,356,{widths:[125,158,332],fontSize:24,headerSize:22,numericCols:[1,2]});
  return {polished:[6,35],scientificValuesChanged:false};
}
