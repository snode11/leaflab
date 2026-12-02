import fs from 'node:fs/promises';

export const buildRoot='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const palette={paper:'#F4F1E8',forest:'#204B3D',ink:'#192D26',lilac:'#A58CB9',pale:'#E7DFF0',red:'#B84E35',muted:'#596B60',rule:'#CFD4C7'};
const sourceRoot='/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029-final/demo/assets/';
export async function inputs(){
  const plan=JSON.parse(await fs.readFile(buildRoot+'/outline.json','utf8'));
  plan.slides[31].script=await fs.readFile('/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/presenter-live/PRESENTER_SCRIPT.md','utf8');
  return {plan,photos:JSON.parse(await fs.readFile(buildRoot+'/photos.json','utf8'))};
}

function text(s,value,x,y,w,h,size=28,color=palette.ink,serif=false,align='left'){
  const sh=s.shapes.add({geometry:'textbox',name:value.slice(0,54),position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
  sh.text=value;sh.text.style={typeface:serif?'Georgia':'Arial',fontSize:size,color,alignment:align,verticalAlignment:'middle',wrap:'square',autoFit:'none',insets:0};return sh;
}
function rule(s,x,y,w,color=palette.rule){return s.shapes.add({geometry:'line',position:{left:x,top:y,width:w,height:0},fill:'none',line:{fill:color,width:1.2}});}
function photo(s,file,x,y,w,h,alt,fit='contain'){
  return s.images.add({path:sourceRoot+file,alt,fit,position:{left:x,top:y,width:w,height:h}});
}
function foot(s,value=''){if(value)text(s,value,56,660,1100,36,17,palette.muted);}
function base(p,n,title){const s=p.slides.add({width:1280,height:720});s.background.fill=palette.paper;text(s,title,56,30,1168,128,47,palette.forest,true);text(s,String(n).padStart(2,'0'),1190,666,40,25,17,palette.muted);return s;}
function notes(s,spec,extra=''){
  const timing=spec.number===32?'Demo slot 300 seconds including commentary.':`Proposed narration ${spec.seconds||0} seconds at 110 words/minute.`;
  s.speakerNotes.text=`${spec.speaker}. ${timing}\n\n${spec.script}\n\n${extra}\n\nSource: supplied 40-page concept specification ${spec.source_member}, SHA256 ${spec.source_sha256}. Research numbers: included DATA_BINDINGS.json and canonical project docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md; methods in FLOWERS102_FINAL_TEST_METHODS.md. Authentic photo rights: retained asset/source attribution, private educational presentation; no public redistribution permission inferred.`;
}

export function cover(p,spec){
  if(p.slides.items.length>1)throw Error('Inspect existing deck before replacing the new blank cover');
  p.slides.keep([]);
  const s=p.slides.add({width:1280,height:720});s.background.fill=palette.paper;
  text(s,'LeafLab',62,128,620,150,126,palette.forest,true);
  text(s,'Compact image recognition',66,309,590,53,34,palette.ink);
  text(s,'Visual inputs',66,408,400,43,28,palette.muted);
  text(s,'Teacher guidance',66,460,400,43,28,palette.muted);
  photo(s,'tomato-t013-original.jpg',720,94,490,280,'Actual T013 photograph; source-reference Leaf mold');
  photo(s,'flowers-separate-retained-view-0.png',865,356,305,270,'Actual historical B17 student overview, not an official-test case');
  rule(s,66,603,560);text(s,'Research presentation',66,625,500,30,20,palette.muted);
  text(s,'Member 1   Member 2   Member 3',66,661,680,25,18,palette.muted);
  text(s,'01',1190,666,40,25,17,palette.muted);
  notes(s,spec,'Original supplied leaf/flower pixels replace generated concept photo inserts. Member labels identify presenter slots; add the actual names before submission.');
  return s.toSnapshot().aid;
}

export {palette,text,rule,photo,foot,base,notes};

function block(s,label,x,y,w=250,h=100,fill=palette.forest,color=palette.paper,size=28){
  const r=s.shapes.add({geometry:'rect',name:label,position:{left:x,top:y,width:w,height:h},fill,line:{fill:palette.rule,width:1}});
  r.text=label;r.text.style={typeface:'Arial',fontSize:size,color,alignment:'center',verticalAlignment:'middle',insets:12,autoFit:'none',wrap:'square'};return r;
}
function connect(s,a,b,color=palette.forest,from='right',to='left'){
  return s.shapes.connect(a,b,{kind:'elbow',fromSide:from,toSide:to,line:{fill:color,width:2.4},tail:{type:'triangle',width:'med',length:'med'}});
}
function table(s,values,x=56,y=200,w=1168,h=360,widths){
  const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:w,height:h,values,...(widths?{columnWidths:widths}:{})});
  t.styleOptions={headerRow:true,bandedRows:false};t.borders.assign({fill:palette.rule,width:0.7,style:'solid'});
  for(let r=0;r<values.length;r++)for(let c=0;c<values[0].length;c++){
    const cell=t.getCell(r,c);cell.fill=r===0?palette.forest:palette.paper;
    cell.text.style={typeface:'Arial',fontSize:24,color:r===0?palette.paper:palette.ink,insets:10,verticalAlignment:'middle',autoFit:'none',wrap:'square'};
  }return t;
}
function tiles(s,x,y,size=98,gap=12,all=false){
  const out=[];for(let i=all?0:1;i<10;i++){
    const j=all?i:i-1;const col=j%3,row=Math.floor(j/3);
    out.push(photo(s,`flowers-separate-retained-view-${i}.png`,x+col*(size+gap),y+row*(size+gap),size,size,`Actual historical B17 student view ${i}`));
  }return out;
}
function threeColumns(s,items){
  items.forEach((a,i)=>{const x=56+i*398;text(s,a[0],x,210,364,76,39,palette.forest,true);rule(s,x,313,350);text(s,a[1],x,351,350,142,28,palette.ink);});
}
function bigPair(s,left,right,lower,colors=[palette.lilac,palette.forest]){
  text(s,left[0],56,185,550,55,29,palette.ink);text(s,right[0],678,185,550,55,29,palette.ink);
  text(s,left[1],56,250,550,142,114,colors[0],true);text(s,right[1],678,250,550,142,114,colors[1],true);
  if(lower)text(s,lower,56,459,1168,100,62,palette.forest,true,'center');
}

export function addSlide(p,spec){
  const n=spec.number;if(n===1)throw Error('Use the separate cover gate');
  const s=base(p,n,spec.title);let extra='';
  switch(n){
    case 2:{
      photo(s,'flowers-separate-retained-view-0.png',58,218,310,310,'Actual historical student overview');
      text(s,'Photograph',58,166,310,38,28);
      const a=block(s,'Compact\nrecognizer',462,293,290,130);
      const b=block(s,'Class scores\np₁ … p₁₀₂',895,293,300,130,palette.pale,palette.forest);
      const input=block(s,'Input pixels',90,563,250,48,palette.paper,palette.muted,20);connect(s,input,a);
      connect(s,a,b);text(s,'Highest score selects the predicted class',814,488,388,100,28,palette.forest,true);
      foot(s,'Schematic. No invented score values.');break;
    }
    case 3:
      photo(s,'flowers-separate-retained-view-0.png',56,202,450,360,'Actual whole-image student overview');
      photo(s,'flowers-separate-retained-view-5.png',746,202,450,360,'Actual center-detail capture from the same historical input');
      text(s,'Whole-image context',56,572,470,43,31,palette.forest,true);
      text(s,'Small visual cues',746,572,450,43,31,palette.forest,true);
      text(s,'Limited input\nresolution',535,313,180,120,28,palette.muted,true,'center');
      foot(s,'Design motivation. These images do not establish the cause of a measured gain.');break;
    case 4:
      photo(s,'tomato-t013-original.jpg',56,195,545,300,'Actual retained T013 original');
      photo(s,'tomato-t013-crop.png',706,195,490,300,'Actual retained close crop [180,180,440,400]');
      text(s,'Original: Early blight',56,513,550,45,31,palette.forest,true);
      text(s,'Close crop: Late blight',706,513,500,45,31,palette.forest,true);
      text(s,'Whole-photo reference: Leaf mold',56,580,630,46,27,palette.red);
      text(s,'Crop truth unavailable',706,580,490,46,27,palette.red);
      foot(s,'Saved E02 / T013. Crop raw scores: Early 0.4998, Late 0.5001. Uncalibrated 0–1 scores.');break;
    case 5:
      text(s,'Tomato',56,182,520,62,49,palette.red,true);
      photo(s,'tomato-t007-original.jpg',56,265,520,250,'Actual second retained Tomato photograph');
      text(s,'Application and input sensitivity',56,538,550,83,30,palette.ink);
      text(s,'Flowers',706,182,510,62,49,palette.forest,true);
      photo(s,'flowers-74.jpg',706,265,490,250,'Actual retained Flowers74 photograph');
      text(s,'Controlled teaching comparison',706,538,490,83,30,palette.ink);
      foot(s,'Different classes and populations. Results remain within each study.');break;
    case 6:
      threeColumns(s,[['Keep the recognizer','Same compact architecture and the same ten-view input recipe'],['Change the lesson','Alter the training objectives that guide the student'],['Measure the outcome','Evaluate corrected and regressed predictions on frozen models']]);
      foot(s,'The experiment changes earlier training guidance, not the deployed input architecture.');break;
    case 7:
      text(s,'1 overview',56,169,410,50,34,palette.forest,true);
      photo(s,'flowers-separate-retained-view-0.png',56,235,350,350,'Actual retained overview');
      text(s,'+',456,340,80,90,72,palette.lilac,true,'center');
      text(s,'9 overlapping details',610,169,570,50,34,palette.forest,true);tiles(s,648,230,112,12);
      foot(s,'Actual historical B17 input captures, not official-test case illustrations. Same input recipe in every arm.');break;
    case 8:{
      photo(s,'flowers-separate-retained-view-0.png',56,208,400,390,'Actual whole-image overview capture');
      const a=block(s,'Resize the whole image',500,319,300,110);
      const b=block(s,'224 × 224\nstudent overview',932,305,270,140,palette.pale,palette.forest);
      connect(s,a,b);text(s,'Keep the wider scene',500,490,650,65,41,palette.forest,true);
      foot(s,'Schematic preprocessing. Historical input; no detected lesion or feature claim.');break;
    }
    case 9:
      photo(s,'flowers-separate-retained-view-0.png',56,209,360,360,'Actual historical overview');
      tiles(s,684,204,115,12);text(s,'Half-width, half-height regions',56,586,650,49,30,palette.forest,true);
      foot(s,'3 × 3 overlapping positions. Each becomes 224 × 224. Fixed regions, not detected features.');break;
    case 10:{
      tiles(s,56,200,85,10,true);
      const a=block(s,'Shared\nMobileNetV3 Small',506,309,335,135);
      const b=block(s,'10 feature vectors',962,316,255,120,palette.pale,palette.forest,27);
      const input=s.shapes.add({geometry:'rect',position:{left:56,top:200,width:275,height:370},fill:'none',line:{fill:'none',width:0}});
      connect(s,input,a);connect(s,a,b);
      text(s,'1 overview + 9 details',56,588,340,42,25,palette.muted);
      text(s,'Same learned encoder weights for every view',425,548,780,65,31,palette.forest,true);
      foot(s,'1,114,194 student parameters. Schematic feature vectors, not semantic labels.');break;
    }
    case 11:{
      const a=block(s,'Detail class scores\n9 views × 102 classes',56,276,335,170,palette.pale,palette.forest);
      const b=block(s,'Class-specific\nattention pooling',488,276,320,170);
      const c=block(s,'One pooled detail\nscore vector',910,276,304,170,palette.pale,palette.forest);
      connect(s,a,b);connect(s,b,c);text(s,'Learned weights depend on the input and class',56,532,1168,75,34,palette.forest,true);
      foot(s,'Schematic. 102 output class scores. No invented attention values or heatmap.');break;
    }
    case 12:{
      const a=block(s,'Overview\nprobabilities',56,212,375,113,palette.pale,palette.forest);
      const b=block(s,'Pooled-detail\nprobabilities',56,395,375,113,palette.paper,palette.red);
      const c=block(s,'Equal average',555,302,290,120);
      const d=block(s,'Final\nprobabilities',956,302,260,120,palette.pale,palette.forest);
      connect(s,a,c);connect(s,b,c,palette.red);connect(s,c,d);
      text(s,'Final = ½ overview + ½ detail',56,560,1155,65,43,palette.forest,true,'center');
      foot(s,'The average combines branch probabilities. The same fusion applies to every training arm.');break;
    }
    case 13:{
      const a=block(s,'True class label',56,236,450,100,palette.paper,palette.forest,36);
      const b=block(s,'Teacher class scores',716,236,500,100,palette.pale,palette.forest,36);
      text(s,'Which class the image belongs to',56,173,450,57,28);
      text(s,'Relative preferences among classes',716,173,500,57,28);
      const c=block(s,'The student learns from both',399,518,490,90);connect(s,a,c,palette.forest,'bottom','top');connect(s,b,c,palette.lilac,'bottom','top');
      foot(s,'Ordinary teaching A already uses labels and a teacher.');break;
    }
    case 14:{
      text(s,'During training',56,181,500,50,37,palette.forest,true);
      const a=block(s,'Frozen DINOv2\n+ Flowers head',56,250,365,126,palette.pale,palette.forest);
      const b=block(s,'Compact student',630,250,490,126);connect(s,a,b,palette.lilac);
      rule(s,56,420,1168);text(s,'At deployment',56,447,490,50,37,palette.forest,true);
      const c=block(s,'Image',56,522,250,86,palette.paper,palette.forest);
      const d=block(s,'Student alone',486,522,340,86);const e=block(s,'Prediction',975,522,240,86,palette.pale,palette.forest);
      connect(s,c,d);connect(s,d,e);foot(s,'Vision teacher, used for training guidance. No teacher inference in deployment.');break;
    }
    case 15:{
      const a=block(s,'A: true labels',56,209,405,87,palette.paper,palette.forest);
      const b=block(s,'A: global teacher target',56,366,405,100,palette.pale,palette.forest);
      const c=block(s,'Compact student\nOverview + 9 details',738,282,450,163);connect(s,a,c);connect(s,b,c,palette.lilac);
      text(s,'Same ten student views',56,538,1130,70,41,palette.forest,true);
      foot(s,'The global target uses retained center-crop preprocessing.');break;
    }
    case 16:{
      text(s,'B retains all A guidance',56,170,1000,45,31,palette.forest,true);
      text(s,'10 corresponding view targets',56,237,1100,52,41,palette.forest,true);
      text(s,'0 = overview, 1–9 = details',855,244,355,45,21,palette.muted);
      for(let i=0;i<10;i++){
        const x=62+i*116;const a=block(s,String(i),x,331,90,65,palette.pale,palette.forest,26);
        const b=block(s,String(i),x,482,90,65,palette.paper,palette.forest,26);connect(s,a,b,palette.lilac,'bottom','top');
      }
      text(s,'Teacher targets',56,294,650,29,23,palette.muted);
      text(s,'Student view scores',56,556,650,36,23,palette.muted);
      foot(s,'Same source rectangles. Student 224 × 224, teacher 448 × 448. Teacher pixels shown schematically.');break;
    }
    case 17:
      text(s,'Teacher: detail minus overview',56,206,1160,53,34,palette.lilac,true);
      text(s,'tⱼ − t₀',56,280,470,108,70,palette.forest,true);
      text(s,'Student: detail minus overview',56,426,1160,53,34,palette.forest,true);
      text(s,'sⱼ − s₀',56,497,470,108,70,palette.forest,true);
      text(s,'Match these\nrelative changes',720,310,470,174,49,palette.red,true);
      foot(s,'C retains B guidance. Nine detail-minus-overview class-score differences. Schematic, no score values.');break;
    case 18:{
      text(s,'Matched-view guidance stays aligned',56,185,1168,65,34,palette.forest,true);
      const a=block(s,'Teacher view j',56,286,320,98,palette.pale,palette.forest);
      const b=block(s,'Student view j',785,286,380,98);connect(s,a,b,palette.lilac);
      text(s,'Only the relative term changes its pairing',56,445,1140,60,35,palette.red,true);
      text(s,'Teacher detail π(j)   →   Student detail j',56,526,1155,70,37,palette.forest,true);
      foot(s,'Compare C with D. D preserves matched-view V. Actual control cycles nine details without fixed points.');break;
    }
    case 19:
      text(s,'Same architecture and ten views',56,181,1168,56,37,palette.forest,true);
      table(s,[['A','B','C','D'],['G','G + 0.25 V','G + 0.25 V\n+ 0.10 R','G + 0.25 V\n+ 0.10 Rπ']],56,281,1168,210,[292,292,292,292]);
      text(s,'20 epochs per fit',56,537,520,62,37,palette.forest,true);
      text(s,'3 fitted seeds: 17, 29, 43',670,537,554,62,37,palette.forest,true);
      foot(s,'Matched initialization and training order within each seed. Different teaching objectives.');break;
    case 20:
      bigPair(s,['Training photos','1,020'],['Validation photos','1,020'],null,[palette.forest,palette.lilac]);
      text(s,'Learn weights',56,411,550,45,31,palette.forest,true);text(s,'Select checkpoints',678,411,550,45,31,palette.lilac,true);
      rule(s,56,495,1168);text(s,'6,149',56,517,390,108,82,palette.forest,true);
      text(s,'Official-test photographs\nEvaluate frozen selections',500,520,700,100,32,palette.ink);
      foot(s,'102 flower classes. No test-based checkpoint reselection.');break;
    case 21:
      text(s,'Recall within one class',56,191,1168,62,40,palette.forest,true);
      text(s,'Correct test photos in the class\n÷ All test photos in the class',56,284,1168,136,41,palette.ink,true);
      rule(s,56,462,1168);text(s,'Macro recall',56,503,400,65,43,palette.forest,true);
      text(s,'Average of the 102 class recalls',505,503,710,65,37,palette.forest,true);
      foot(s,'Macro recall gives equal weight to each class. Accuracy gives equal weight to each photograph.');break;
    case 22:
      table(s,[['Recipe','Seed 17','Seed 29','Seed 43'],['A Ordinary','Student','Student','Student'],['B View-matched','Student','Student','Student'],['C Relative term','Student','Student','Student'],['D Disrupted pairs','Student','Student','Student']],56,198,1168,360,[380,263,263,262]);
      text(s,'4 recipes × 3 seeds = 12 fitted models',56,582,1168,57,38,palette.forest,true,'center');
      foot(s,'Evaluate each model separately, then average its metric across three seeds. No seed ensemble.');break;
    case 23:
      bigPair(s,['Ordinary teaching (A)','86.82%'],['View-matched teaching (B)','91.21%'],'+4.40 percentage points');
      text(s,'Mean macro recall',56,564,1168,45,31,palette.ink,false,'center');
      foot(s,'98.75% conditional interval: +3.6805 to +5.1030 pp. 6,149 official-test photos, 102 classes, 3 fitted seeds.');break;
    case 24:{
      const t=table(s,[['Fitted seed','Ordinary A','View-matched B'],['17','86.35%','91.09%'],['29','87.01%','91.35%'],['43','87.09%','91.20%']],56,197,1168,365,[390,389,389]);
      for(let r=0;r<4;r++)for(let c=0;c<3;c++){t.getCell(r,c).text.fontSize=30;if(r>0&&c>0)t.getCell(r,c).text.color=c===1?palette.lilac:palette.forest;}
      text(s,'Macro recall improves in each fitted seed',56,589,1168,55,37,palette.forest,true,'center');
      foot(s,'Same 6,149 official-test photos. Conditional on these three fitted models.');break;}
    case 25:
      bigPair(s,['Corrections','1,182'],['Regressions','417'],null,[palette.forest,palette.red]);
      text(s,'B versus A',56,440,1168,55,42,palette.forest,true,'center');
      rule(s,56,519,1168);text(s,'Class outcomes',56,543,365,45,28,palette.muted);
      text(s,'86 gain      11 unchanged      5 lose',440,540,770,60,34,palette.forest,true);
      foot(s,'Seed-photo records, not unique independent photos. The same 6,149 photographs appear under three seeds.');break;
    case 26:
      text(s,'C = B + relative term',56,181,1168,61,40,palette.forest,true,'center');
      text(s,'+0.48 pp',56,265,1168,138,111,palette.forest,true,'center');
      text(s,'C minus B, mean macro recall',56,419,1168,50,29,palette.ink,false,'center');
      text(s,'[+0.1001, +0.8439] pp',56,505,1168,83,55,palette.forest,true,'center');
      foot(s,'98.75% conditional interval above zero. 6,149 official-test photographs and three fitted seeds.');break;
    case 27:
      text(s,'D keeps matched-view guidance',56,189,1168,56,36,palette.forest,true);
      text(s,'Only relative pairs are disrupted',56,256,1168,55,32,palette.ink);
      text(s,'+0.18 pp',56,344,1168,130,108,palette.forest,true,'center');
      text(s,'C minus D   [−0.0692, +0.4194] pp',56,506,1168,74,49,palette.forest,true,'center');
      foot(s,'98.75% conditional interval includes zero. Directional/all-seed rule fails. This does not establish equivalence.');break;
    case 28:
      table(s,[['Question','Comparison','Mean macro change'],['Added view guidance','B − A','+4.40 pp'],['Extra relative term','C − B','+0.48 pp'],['Pairing explanation','C − D','Unresolved']],56,199,1168,370,[518,250,400]);
      foot(s,'Established methods underpin the design. Fixed recipes and paired comparisons separate these claims.');break;
    case 29:
      bigPair(s,['Compact','133 / 138'],['Qwen A43','121 / 138'],null,[palette.forest,palette.lilac]);
      text(s,'Photographs per class',56,431,1100,35,23,palette.muted);
      table(s,[['Early blight','Late blight','Leaf mold'],['14','101','23']],56,479,1168,117,[389,390,389]);
      foot(s,'138 exposed development photos, different retained pipelines. This is not independent field-diagnosis accuracy.');break;
    case 30:
      text(s,'5 / 10',56,184,600,118,101,palette.red,true);text(s,'Source labels matched',56,308,600,48,31,palette.ink);
      text(s,'Small purposive screen',56,360,600,40,26,palette.muted);
      text(s,'Late blight 4 / 7\nEarly blight 1 / 1\nLeaf mold 0 / 2',56,418,600,139,28,palette.ink);
      photo(s,'tomato-public-eppo-3022.jpg',720,184,475,300,'Actual EPPO3022 source-labelled Late blight photograph');
      text(s,'Source: Late blight\nModel: Early blight (EPPO 3022)',720,500,480,82,25,palette.red);
      text(s,'Stronger independent evaluation is needed',56,595,1168,48,34,palette.forest,true);
      foot(s,'Small, source-labelled screen. Community-labelled Leaf mold and possible source overlap limit inference.');break;
    case 31:
      [['Adaptive policy','Benefit requirements were not all met'],['Bridge supplement','Additional relative benefit remains uncertain'],['Feature transfer','A feature-transfer candidate did not establish a gain']].forEach((a,i)=>{text(s,a[0],56,180+i*151,1168,60,41,palette.forest,true);text(s,a[1],56,244+i*151,1168,48,28,palette.ink);if(i<2)rule(s,56,310+i*151,1168);});
      foot(s,'Separate exposed-validation studies. They are not the official-test A/B/C/D comparison.');break;
    case 32:
      text(s,'Live image experiments',56,202,570,79,49,palette.forest,true);
      text(s,'5 minutes',56,305,570,110,85,palette.red,true);
      text(s,'Run an original and draw a crop\nCompare two frozen Flowers students\nConnect both examples to the study',56,455,615,147,29,palette.ink);
      s.images.add({path:'/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029/qa/free-crop-result-1440.png',alt:'Actual CPU crop experiment in the accepted workbench; screenshot1294×853',fit:'contain',position:{left:716,top:204,width:508,height:392}});
      foot(s,'Presenter operates actual CPU inference. Explicit saved replay remains available. No new training.');
      extra='This replaces the old saved-only demo cue. Open http://127.0.0.1:60896/presenter/ in the existing local workspace. Follow docs/presenter-live/PRESENTER_SCRIPT.md. Original, free crop, moved crop, Flowers correction, regression, whole-study return. Five minutes includes commentary and is a rehearsal budget, not a forced delay.';break;
    case 33:
      threeColumns(s,[['Measured result','Added view guidance improved Flowers recognition'],['Remaining limits','Regressions and the unresolved pairing explanation remain'],['Next evaluation','Tomato reliability needs stronger independent testing']]);break;
    case 34:
      text(s,'+4.40',56,186,775,180,150,palette.forest,true);
      text(s,'percentage points',56,380,790,75,55,palette.forest,true);
      text(s,'Mean macro recall',56,464,790,45,31,palette.ink);
      photo(s,'flowers-separate-retained-view-0.png',914,212,290,290,'Historical student overview, not a test-case result');
      text(s,'Next: independent Tomato evaluation',56,568,1168,58,37,palette.forest,true);
      foot(s,'6,149 official-test photos and 3 fitted seeds. Same compact architecture, teacher used during training.');break;
    case 35:
      table(s,[['Arm','Macro recall','Accuracy'],['A','86.82%','84.83%'],['B','91.21%','88.98%'],['C','91.69%','89.43%'],['D','91.51%','89.38%']],56,205,500,350,[150,185,165]);
      table(s,[['Contrast','Δ macro pp','98.75% interval'],['B−A','+4.40','[+3.6805,+5.1030]'],['C−A','+4.87','[+4.1566,+5.5825]'],['C−B','+0.48','[+0.1001,+0.8439]'],['C−D','+0.18','[−0.0692,+0.4194]']],602,205,622,350,[143,160,319]);
      foot(s,'6,149 photos, 102 classes, 3 fitted seeds. Conditional intervals. Means and differences rounded independently.');break;
    case 36:
      text(s,'A = G\nB = G + 0.25 V\nC = B + 0.10 R\nD = B + 0.10 Rπ',56,203,570,360,43,palette.forest,true);
      text(s,'G = 0.75 H + 0.25 K',678,189,540,69,39,palette.forest,true);
      text(s,'H: true-label learning\nK: global teacher guidance\nV: ten matching-view targets\nR: detail-minus-overview differences',678,297,540,225,27,palette.ink);
      foot(s,'Temperature 4. Detached teacher targets. D disrupts only R and retains correctly matched V.');break;
    case 37:
      table(s,[['Adaptive stage','Qualified'],['Epochs 6–20','1 / 756'],['Epochs 21–40','0 / 1,020'],['Epochs 41–60','0 / 1,020']],56,204,540,315,[340,200]);
      text(s,'Bridge mean recall',664,193,560,56,37,palette.forest,true);
      text(s,'Nested 90.654%\nView-matched 92.647%\nRelative 92.712%',664,280,555,178,32,palette.ink);
      text(s,'REL−VM +0.065 pp\n95% interval [−0.458, +0.588]',664,503,555,100,29,palette.red);
      foot(s,'Adaptive requirement: 20% in every stage, 30 anchors; observed 1. Episodes are not accuracy. Separate validation.');break;
    case 38:
      text(s,'F = B + feature alignment',56,192,1168,58,38,palette.forest,true);
      text(s,'F minus C: −0.457516 pp',56,283,1168,115,74,palette.red,true);
      text(s,'95% interval [−1.111111, +0.196078] pp',56,430,1168,75,43,palette.forest,true);
      text(s,'All three seed differences were negative. No promotion.',56,558,1168,65,32,palette.ink);
      foot(s,'1,020 exposed-validation photos, 102 classes and 3 fitted seeds. Conditional uncertainty, separate protocol.');break;
    case 39:
      table(s,[['Population','Observed result','Scope'],['138 historical photos','Compact 133/138; Qwen 121/138','Exposed, different pipelines'],['10 public photos','5/10 source-label matches','Purposive, 7 source groups'],['2 crop examples','6 saved responses','Crop truth unavailable'],['12 background photos','36 inputs, 0 top-label flips','Exposed, descriptive only']],56,199,1168,390,[310,420,438]);
      foot(s,'Separate questions and populations. Do not calculate a pooled accuracy.');break;
    case 40:
      text(s,'Established methods',56,195,1168,64,43,palette.forest,true);
      table(s,[['Method','Reference'],['Oxford Flowers 102','Nilsback and Zisserman, 2008'],['Knowledge distillation','Hinton et al., 2015'],['DINOv2','Oquab et al., 2023'],['MobileNetV3','Howard et al., 2019'],['Consistent teacher/student views','Beyer et al., 2022']],56,293,1168,307,[585,583]);
      foot(s,'38 historical stages plus the feature-transfer addendum. Different protocols retain their own results.');break;
    default:throw Error('Missing explicit layout '+n);
  }
  if(n>=35)s.hidden=true;
  notes(s,spec,extra);return s.toSnapshot().aid;
}

export async function batch({presentation,input}){
  const {plan}=await inputs();
  if(presentation.slides.items.length!==input.from-1)throw Error('Inspect the saved slide count before retrying this batch');
  const ids=[];for(let n=input.from;n<=input.to;n++)ids.push(addSlide(presentation,plan.slides[n-1]));
  return {slideCount:presentation.slides.items.length,added:ids};
}

export async function repair({presentation,input}){
  const {plan}=await inputs();
  if(presentation.slides.items.length!==40)throw Error('Inspect the deck before repairs');
  const before=await presentation.inspect({select:'$.slides[*]',include:['id']});
  const order=before.records.map(r=>r.id);if(order.length!==40)throw Error('Missing stable slide identities');
  for(const n of input.slides){const replacement=addSlide(presentation,plan.slides[n-1]);presentation.delete(order[n-1]);order[n-1]=replacement;}
  presentation.slides.reorder(order);return {count:presentation.slides.items.length,repaired:input.slides};
}
