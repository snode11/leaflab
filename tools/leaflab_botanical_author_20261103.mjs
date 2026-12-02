import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import {FileBlob,PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
import {BUILD,PACK,SOURCE,SOURCE_SHA,PROOF,PROOF_SHA,TEMPLATE,TEMPLATE_SHA,LAYOUTS,PROOF_PAGES,COLOR as C,FONT,REFINEMENTS,VISIBLE_WINDOWS,preserveNote} from './leaflab_botanical_contract_20261103.mjs';

const first10=process.argv.includes('--first10');
const stage=first10?'first10':process.argv.includes('--r2-final')?'full32-r2-final':process.argv.includes('--r2')?'full32-r2':'full32';
const output=BUILD+'/'+stage+'.artifact.pptx';
const digest=x=>crypto.createHash('sha256').update(x).digest('hex');
for(const [p,h]of [[SOURCE,SOURCE_SHA],[PROOF,PROOF_SHA],[TEMPLATE,TEMPLATE_SHA]])assert.equal(digest(await fs.readFile(p)),h);
await assert.rejects(fs.access(output));
const source=JSON.parse(await fs.readFile(BUILD+'/source-inspection.json','utf8'));
const proofInspection=JSON.parse(await fs.readFile(BUILD+'/proof-inspection.json','utf8'));
const presentation=await PresentationFile.importPptx(await FileBlob.load(PROOF));
const pages=new Map(PROOF_PAGES.map((n,i)=>[n,presentation.slides.items[i]]));
const layouts=new Map(presentation.layouts.items.filter(l=>/^L\d/.test(l.name)).map(l=>[Number(l.name.slice(1,3)),l]));
const stext=(n,name)=>source[n-1].elements.find(e=>e.name===name)?.text;
const sourceTable=n=>source[n-1].elements.find(e=>e.kind==='table').text.split('\n').map(row=>row.split('\t'));

function text(slide,name,value,x,y,w,h,size=30,{color=C.forest,bold=false,serif=false,align='left',fill='none',stroke='none',ph}={}){
 const s=slide.shapes.add({geometry:'textbox',name,position:{left:x,top:y,width:w,height:h},fill,line:{fill:stroke,width:stroke==='none'?0:1.4},...(ph?{placeholderType:ph.type,placeholderIndex:ph.index}: {})});
 s.text=value;s.text.style={fontSize:size,typeface:serif?FONT.serif:FONT.sans,color,bold,alignment:align,verticalAlignment:'middle',autoFit:'none',wrap:'none',insets:0};return s;
}
function box(slide,name,value,x,y,w,h,{fill=C.ivory,color=C.forest,size=29,stroke=C.forest,bold=true}={}){
 const s=text(slide,name,value,x,y,w,h,size,{fill,stroke,color,bold,align:'center'});s.text.insets=10;return s;
}
function rule(slide,name,x,y,w,color=C.rule,thickness=1.5){return slide.shapes.add({geometry:'line',name,position:{left:x,top:y,width:w,height:0},fill:'none',line:{fill:color,width:thickness}});}
function arrow(slide,a,b,{color=C.forest,from='right',to='left',dashed=false}={}){return slide.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:{fill:color,width:2.2,style:dashed?'dashed':'solid'},tail:{type:'triangle',width:'med',length:'med'}});}
function placeholder(slide,name,value,{size=30,serif=false,color=C.forest,bold=false}={}){
 const s=slide.placeholders.getItem(name);s.text=value;s.text.style={fontSize:size,typeface:serif?FONT.serif:FONT.sans,color,bold,autoFit:'none',wrap:'none',insets:0,verticalAlignment:'middle'};return s;
}
function base(n,title,{dark=false,note='',condition=''}={}){
 const slide=presentation.slides.add();slide.setLayout(layouts.get(LAYOUTS[n-1]));slide.background.fill=dark?C.forest:C.ivory;
 const t=placeholder(slide,'title',title,{size:54,serif:true,color:dark?C.ivory:C.forest});
 if(!title.includes('\n'))t.position={left:48,top:32,width:1184,height:75};
 text(slide,'folio',String(n).padStart(2,'0'),1185,677,47,25,20,{color:dark?C.pale:C.muted,serif:true,align:'right'});
 if(note){let p;try{p=placeholder(slide,'note',note,{size:23,color:dark?C.pale:C.muted});}catch{p=text(slide,'note',note,48,646,1130,60,23,{color:dark?C.pale:C.muted});}p.position={left:48,top:646,width:1130,height:60};}
 if(condition)text(slide,'condition',condition,48,161,1184,58,30);
 slide.speakerNotes.text=preserveNote(source[n-1].notes.text);pages.set(n,slide);return slide;
}
async function photo(slide,name,file,x,y,w,h){return slide.images.add({name,blob:await fs.readFile(PACK+'/Assets/Authentic/'+file),contentType:file.endsWith('.jpg')?'image/jpeg':'image/png',alt:name,position:{left:x,top:y,width:w,height:h},fit:'contain'});}
const detail=i=>'Historical_Detail_'+String(i).padStart(2,'0')+'.png';
async function captures(slide,x,y,size,gap,{overview=false,columns=3}={}){
 const files=overview?['Historical_Flower_Overview.png',...Array.from({length:9},(_,i)=>detail(i+1))]:Array.from({length:9},(_,i)=>detail(i+1));
 for(const [i,file]of files.entries())await photo(slide,'Actual '+(overview&&i===0?'overview':'detail '+(overview?i:i+1)),file,x+(i%columns)*(size+gap),y+Math.floor(i/columns)*(size+gap),size,size);
}
function table(slide,values,{x=48,y=231,w=1184,h=334,widths,bodySize=28,headerSize=27,colors={},highlightColumn}={}){
 const t=slide.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:w,height:h,columnWidths:widths,values});
 t.styleOptions={headerRow:false,bandedRows:false};
 const rh=h/values.length;
 for(let r=0;r<values.length;r++)for(let c=0;c<values[0].length;c++){
  const cell=t.getCell(r,c);cell.fill=c===highlightColumn?C.sage:C.ivory;
  cell.text.style={fontSize:r?bodySize:headerSize,typeface:FONT.sans,color:colors[c]??C.forest,bold:r===0||c===highlightColumn,alignment:c===0?'left':'center',verticalAlignment:'middle',autoFit:'none',wrap:'none',insets:10};
 }
 for(let r=0;r<values.length;r++)t.rows[r].height=rh;
 t.borders.assign({fill:'none',width:0});
 for(let r=0;r<=values.length;r++)rule(slide,'table-rule-'+r,x,y+r*rh,w,C.rule,1.4);
 return t;
}
function miniPipeline(s,x,y,w=555){
 const a=box(s,'10 views','10\nviews',x,y,110,94,{size:27});
 const b=box(s,'Compact student','Compact\nstudent',x+155,y-9,205,112,{fill:C.forest,color:C.ivory,size:30});
 const c=box(s,'102 scores','102\nscores',x+405,y,150,94,{fill:C.pale,size:27,stroke:C.lilac});arrow(s,a,b);arrow(s,b,c);
}

async function authored(n){
 let s;
 switch(n){
 case 2:
  s=base(n,'Can better teaching help\nthe same student?',{condition:'Same compact architecture and ten-view input recipe',note:'Learned weights differ. The teacher is used only during training.'});
  text(s,'A title','Ordinary teaching',48,259,555,56,39,{serif:true,color:C.lilac});text(s,'B title','View-matched teaching',677,259,555,56,39,{serif:true});
  miniPipeline(s,48,355);miniPipeline(s,677,355);rule(s,'separation',48,514,1184);
  placeholder(s,'Takeaway','Train separate students. Compare the complete test results.',{size:36,serif:true});break;
 case 3:
  s=base(n,'One project,\nthree connected outputs',{note:'Built on established encoders, distillation and multi-view aggregation.\nNo claim that each component is a novel method.'});
  for(const [i,[verb,sub,lines]]of [['Build','Compact recognizer','Ten-view input pipeline\nStudent-only deployment'],['Compare','Controlled teaching study','Matched recipes and seeds\nComplete gains and harms'],['Inspect','Flower Lab','Edit the input\nTrace both answers']].entries()){
   const x=[48,460,872][i];text(s,'number '+i,String(i+1).padStart(2,'0'),x,232,350,52,40,{serif:true,color:C.terra});rule(s,'output rule '+i,x,293,360,i===1?C.lilac:C.forest,3);
   text(s,'output '+i,verb,x,321,360,72,50,{serif:true});text(s,'role '+i,sub,x,412,360,74,28,{bold:true});text(s,'detail '+i,lines,x,515,360,72,26);
  }break;
 case 4:
  s=base(n,'One photograph\nbecomes ten views',{note:'One source photograph. Ten actual saved historical inputs.\nThese are not official-test examples.'});
  text(s,'overview label','1 overview',48,190,410,52,40,{serif:true});text(s,'detail label','9 overlapping details',790,190,442,52,40,{serif:true});
  await photo(s,'Overview','Historical_Flower_Overview.png',48,255,360,360);text(s,'plus','+',514,365,160,110,92,{serif:true,color:C.lilac,align:'center'});await captures(s,804,255,112,10);break;
 case 6:
  s=base(n,'One shared encoder\nreads every view',{condition:'The same MobileNetV3-Small processes every view',note:'Ten input views produce ten feature vectors, each with 576 features.'});
  await captures(s,48,272,80,9,{overview:true,columns:5});
  const enc=box(s,'shared-encoder','One shared\nencoder',565,308,288,149,{fill:C.forest,color:C.ivory,size:36});
  const inputAnchor=box(s,'input-anchor','',48,272,436,169,{fill:'none',stroke:'none'});arrow(s,inputAnchor,enc);text(s,'input-caption','10 actual inputs',48,499,436,63,30,{bold:true,align:'center'});
  const out=box(s,'feature-vectors','10 × 576\nfeatures',935,308,297,149,{fill:C.pale,stroke:C.lilac,size:36});arrow(s,enc,out);text(s,'feature mapping','One vector per view',895,493,337,55,29,{align:'center'});break;
 case 7:
  s=base(n,'Attention gives\neach view a weight',{condition:'A separate head reads the projected features',note:'Attention is input-dependent and reads features, not classifier logits.\nFor each class, the nine view weights sum to one.'});
  const nodes=[box(s,'projected-features','9 × 128\nprojected\nfeatures',48,308,250,160,{size:30}),box(s,'attention-head','Attention head\n128 → 102',360,308,250,160,{fill:C.forest,color:C.ivory,size:30}),box(s,'view-softmax','Softmax\nacross 9 views',672,308,250,160,{fill:C.pale,stroke:C.lilac,size:30}),box(s,'class-weights','9 × 102\nweights',984,308,248,160,{size:30})];nodes.slice(1).forEach((b,i)=>arrow(s,nodes[i],b));text(s,'weights-summary','One set of view weights for each class',48,534,1184,60,39,{serif:true,align:'center'});break;
 case 9:
  s=base(n,'Two branches form\nthe final answer',{note:'Average the two probabilities for each class, then choose the winner.\nThe two branch winners can differ.'});
  const ov=box(s,'overview-probabilities','Overview\nprobabilities',48,257,334,108,{stroke:C.lilac,size:31});const dt=box(s,'detail-probabilities','Pooled-detail\nprobabilities',48,447,334,108,{size:31});
  const fusion=box(s,'fusion','Equal average\n50 / 50',495,340,302,150,{fill:C.forest,color:C.ivory,size:37});const answer=box(s,'final-probabilities','Final\nprobabilities',906,340,326,150,{fill:C.pale,stroke:C.lilac,size:35});arrow(s,ov,fusion,{color:C.lilac});arrow(s,dt,fusion);arrow(s,fusion,answer);text(s,'formula','Final = ½ overview + ½ detail',418,567,814,58,39,{serif:true,align:'right'});break;
 case 10:
  s=base(n,'Labels and guidance\nteach different things',{condition:'How we teach the recognizer',note:'Class-score illustration only. No invented scores or new teacher prediction.'});
  text(s,'label-heading','True label',48,267,450,55,42,{serif:true,color:C.lilac});text(s,'teacher-heading','Teacher guidance',767,267,465,55,42,{serif:true});
  box(s,'true-label','Which class\nis correct?',48,354,450,152,{fill:C.sage,size:38});text(s,'plus','+',564,363,120,121,94,{serif:true,color:C.lilac,align:'center'});box(s,'teacher-scores','Preferences across\n102 classes',767,354,465,152,{fill:C.pale,stroke:C.lilac,size:36});
  rule(s,'teaching-rule',48,548,1184);text(s,'learning-summary','The student learns from labels and a richer target',48,580,1184,60,37,{serif:true});break;
 case 11:
  s=base(n,'The Flowers teacher\nis a vision model',{condition:'Frozen teacher targets support student learning',note:'DINOv2 supplies training guidance.\nThe frozen compact students run locally without this teacher.'});
  const te=box(s,'frozen-encoder','DINOv2 ViT-B/14\nFrozen vision encoder',48,305,364,163,{fill:C.pale,stroke:C.lilac,size:30});const head=box(s,'retained-head','Retained Flowers\nclassification head',460,305,364,163,{fill:C.forest,color:C.ivory,size:30});const targets=box(s,'training-targets','102-class\ntraining targets',872,305,360,163,{size:33});arrow(s,te,head);arrow(s,head,targets);text(s,'teacher-role','A training role, not a deployment dependency',48,535,1184,60,39,{serif:true});break;
 case 12:
  s=base(n,'The teacher stays\nout of deployment',{condition:'Teacher guides learning. Each trained student runs without it.',note:'Four teaching methods share this compact student architecture.'});
  text(s,'training-label','Training',48,236,300,49,40,{serif:true});const ft=box(s,'frozen-teacher','Frozen teacher',48,309,365,103,{fill:C.pale,stroke:C.lilac,size:33});const st=box(s,'trained-student','Compact student',872,309,360,103,{fill:C.forest,color:C.ivory,size:33});arrow(s,ft,st,{color:C.lilac,dashed:true});text(s,'kd','Training-only KD',450,280,385,45,28,{align:'center'});rule(s,'stage-rule',48,453,1184);
  text(s,'deployment-label','Deployment',48,500,300,60,40,{serif:true});miniPipeline(s,380,505);text(s,'no-teacher','Student only\nNo teacher forward\nNo training step',996,484,236,132,26);break;
 case 13:
  s=base(n,'A: ordinary global teaching',{condition:'A already learns from labels and teacher guidance',note:'A retains the historical centre-crop target.\nIt has no individual-view teacher targets.'});
  const global=box(s,'retained-global-target','One retained global\nteacher target',48,272,412,137,{fill:C.pale,stroke:C.lilac,size:32});const final=box(s,'fused-student','Final fused\nstudent answer',820,272,412,137,{fill:C.forest,color:C.ivory,size:35});arrow(s,global,final,{color:C.lilac,dashed:true});text(s,'global-kl','Training-only KL',480,235,320,47,28,{align:'center'});rule(s,'input-rule',48,448,1184);
  await captures(s,48,488,104,16,{overview:true,columns:10});text(s,'same-inputs','Same ten student inputs',48,604,1184,36,29,{align:'center'});break;
 case 14:
  s=base(n,'B: guidance matched\nto every view',{condition:'B keeps global teaching and adds 10 matching-view targets',note:'Training only: KL matches per-view logits to teacher targets.\nPhotographs show student inputs, not scores.'});
  for(let i=0;i<10;i++){
   const x=48+(i%5)*240,y=i<5?233:446;
   const t=box(s,'teacher-target-'+i,'Teacher target',x,y,208,48,{fill:C.pale,stroke:C.lilac,size:24});
   const a=box(s,'student-input-anchor-'+i,'',x+57,y+77,94,94,{fill:'none',stroke:'none'});arrow(s,t,a,{color:C.lilac,from:'bottom',to:'top'});
   await photo(s,'Matching '+(i?'detail '+i:'overview'),i?detail(i):'Historical_Flower_Overview.png',x+57,y+77,94,94);
   text(s,'pair-label-'+i,i?'Detail '+i:'Overview',x,y+172,208,28,23,{align:'center'});
  }break;
 case 15:
  s=base(n,'Match the source region,\nnot the pixels',{condition:'Corresponding rectangle, different preprocessing resolution',note:'Geometry uses a historical student capture, not recovered teacher pixels\nor an official-test example.'});
  await photo(s,'One source region',detail(3),48,236,370,370);const src=box(s,'source-rectangle-anchor','',48,236,370,370,{fill:'none',stroke:'none'});const ti=box(s,'teacher-input','Teacher input\n448 × 448',692,249,540,133,{fill:C.pale,stroke:C.lilac,size:37});const si=box(s,'student-input','Student input\n224 × 224',692,467,540,133,{fill:C.forest,color:C.ivory,size:37});arrow(s,src,ti,{color:C.lilac});arrow(s,src,si);text(s,'source-caption','One source region',48,608,370,34,28,{align:'center'});break;
 case 16:
  s=base(n,'C: teaching changes\nbetween views',{condition:'C retains B and adds a relative-view term',note:'Relative changes use detail-minus-overview logits,\nfollowed by temperature scaling and KL.'});
  text(s,'teacher-change','Teacher change',48,264,415,55,42,{serif:true,color:C.lilac});text(s,'student-change','Student change',817,264,415,55,42,{serif:true});const tc=box(s,'teacher-delta','Detail − overview\nlogits',48,354,415,140,{fill:C.pale,stroke:C.lilac,size:33});const sc=box(s,'student-delta','Detail − overview\nlogits',817,354,415,140,{fill:C.forest,color:C.ivory,size:33});arrow(s,tc,sc);text(s,'relative-kl','KL, temperature 4',480,353,320,53,27,{align:'center'});text(s,'relative-question','Does relative guidance add more than B?',48,559,1184,60,40,{serif:true});break;
 case 17:
  s=base(n,'D: disrupt only\nthe relative pairing',{condition:'D keeps all 10 correctly matched view targets from B',note:'A control for the relative-pairing explanation.\nD does not remove matched-view guidance.'});
  const teachers=[],students=[];for(let i=0;i<3;i++){teachers.push(box(s,'Teacher delta '+i,'Teacher Δ'+(i+1),48+i*412,282,360,82,{fill:C.pale,stroke:C.lilac,size:32}));students.push(box(s,'Student delta '+i,'Student Δ'+(i+1),48+i*412,505,360,82,{fill:C.forest,color:C.ivory,size:32}));}teachers.forEach((t,i)=>arrow(s,t,students[(i+1)%3],{color:C.terra,from:'bottom',to:'top'}));text(s,'pair-scope','Three-pair illustration. Actual training permutes all 9 teacher detail deltas.',48,604,1184,38,25,{color:C.terra});break;
 case 19:
  s=base(n,'What stays fixed',{condition:'Only the training guidance changes',note:'Official-test teaching study, not the separate 60-epoch adaptive protocol.\nOnly the training guidance differs here.'});
  table(s,sourceTable(n),{y:231,h:346,widths:[410,774],bodySize:26,headerSize:27});break;
 case 20:
  s=base(n,'Three splits,\nthree different jobs',{note:'Training, selection and testing have distinct roles.\nAll test comparisons use frozen fitted students.'});
  table(s,sourceTable(n),{y:237,h:300,widths:[300,210,674],bodySize:30,headerSize:28,highlightColumn:1});text(s,'classes','102 classes',48,571,1184,62,43,{serif:true,align:'center'});break;
 case 21:
  s=base(n,'Four recipes across\nthree fitted seeds',{note:'Matched initialization and training order within each seed.\nThree fitted seeds, not population-wide certainty.'});
  table(s,sourceTable(n),{y:232,h:300,widths:[200,246,246,246,246],bodySize:38,headerSize:25,colors:{1:C.lilac,4:C.terra},highlightColumn:2});text(s,'fit-count','4 recipes × 3 seeds = 12 fitted students',48,570,1184,62,42,{serif:true});break;
 case 22:
  s=base(n,'Macro recall gives\neach class equal weight',{condition:'Recall within each class',note:'Each class contributes equally, unlike photograph-weighted accuracy.\nNo synthetic recall values are shown.'});
  for(const [i,label]of ['Class 1','Class 2','…','Class 102'].entries()){box(s,'class '+i,label,48+i*312,300,248,118,{fill:i%2?C.pale:C.sage,stroke:i%2?C.lilac:C.forest,size:32});text(s,'recall '+i,['Recall 1','Recall 2','…','Recall 102'][i],48+i*312,459,248,56,36,{serif:true,align:'center'});}text(s,'macro-formula','Macro recall = average of 102 class recalls',48,568,1184,62,42,{serif:true,align:'center'});break;
 case 24:
  s=base(n,'All three fitted seeds improve',{condition:'Macro recall (%)',note:'6,149 official-test photos. Conditional on these fitted models.'});
  table(s,sourceTable(n),{y:242,h:300,widths:[300,390,494],bodySize:40,headerSize:28,colors:{1:C.lilac}});text(s,'each-seed','Improvement in each of the 3 fitted seeds',48,580,1184,62,39,{serif:true,color:C.terra});break;
 case 26:
  s=base(n,'Improvement is not uniform\nacross classes',{condition:'B versus A: mean per-class recall across the three seeds',note:'Directions of mean class recall, not improvement in every fit\nor a class-significance test.'});
  const classTable=table(s,sourceTable(n),{y:279,h:240,widths:[395,394,395],bodySize:88,headerSize:33,colors:{2:C.terra}});for(let c=0;c<3;c++)classTable.getCell(1,c).text.style={typeface:FONT.serif,fontSize:88};text(s,'class-summary','102 classes, including the five that declined',48,565,1184,62,40,{serif:true});break;
 case 27:
  s=base(n,'The relative term\nadds a smaller gain',{condition:'C minus B: mean macro recall',note:'6,149 official-test photographs. Three fitted seeds.\nMeans and differences are rounded independently.'});
  text(s,'relative-gain','+0.48',48,278,365,137,114,{serif:true});text(s,'gain-unit','percentage points',48,437,365,48,28);rule(s,'gain-divider',440,245,0,C.rule,1.5).position={left:440,top:245,width:0,height:254};
  text(s,'label-b','View-matched (B)',495,260,340,52,28,{bold:true});text(s,'label-c','With relative term (C)',882,260,350,52,28,{bold:true});text(s,'mean-b','91.21%',495,331,340,100,80,{serif:true});text(s,'mean-c','91.69%',882,331,350,100,80,{serif:true});rule(s,'interval-rule',48,523,1184);text(s,'conditional-interval','98.75% conditional interval: +0.1001 to +0.8439 pp',48,557,1184,68,32);break;
 case 29:
  s=base(n,'Follow-ups on\nexposed validation',{note:'Separate protocols use previously examined validation photos.\nNo follow-up replaces the official-test comparison.'});
  table(s,sourceTable(n),{y:226,h:327,widths:[820,364],bodySize:26,headerSize:28});text(s,'follow-up-boundary','These follow-ups stay separate from the official test',48,581,1184,58,36,{serif:true,color:C.terra});break;
 case 31:
  s=base(n,'What the evidence supports',{note:'Training references are not unseen tests. Edited-input truth may be unknown.\nScores are uncalibrated. Neither student has an unknown class.'});
  table(s,sourceTable(n),{y:220,h:311,widths:[480,704],bodySize:26,headerSize:28});text(s,'bounded-conclusion','A measured gain, with inspectable inputs and failures',48,575,1184,60,38,{serif:true});break;
 case 32:
  s=base(n,'Better teaching,\ncompact deployment',{dark:true});
  const title=s.placeholders.getItem('title');title.position={left:48,top:55,width:620,height:145};title.text.style={fontSize:54,typeface:FONT.serif,color:C.ivory,wrap:'none',autoFit:'none'};
  placeholder(s,'Headline result','+4.40',{size:122,serif:true,color:C.ivory});text(s,'closing-unit','percentage points',48,390,570,52,32,{color:C.ivory,bold:true});text(s,'closing-metric','Mean Flowers macro recall',48,453,570,48,29,{color:C.pale});text(s,'closing-scope','B versus A\n6,149 official-test photos · 3 fitted seeds',48,512,630,72,26,{color:C.ivory});
  const boundary=placeholder(s,'Boundary',REFINEMENTS.closing,{size:26,color:C.pale});boundary.position={left:48,top:606,width:700,height:88};
  await photo(s,'Historical student overview','Historical_Flower_Overview.png',796,205,436,436);text(s,'photo-caption','Historical student overview\nIllustrative input',796,651,436,48,20,{color:C.pale});break;
 default:throw new Error('Not authored yet: '+n);
 }
}

function proofRefinements(){
 const find=(i,name)=>{const e=proofInspection[i].elements.find(e=>e.name===name);assert.ok(e,name);return presentation.resolve(e.id);};
 for(let w=1;w<=9;w++){const s=find(1,'Window '+w);s.fill='none';s.line={width:VISIBLE_WINDOWS.includes(w)?2.7:0,fill:VISIBLE_WINDOWS.includes(w)?(w===1?C.terra:w===5?C.pale:C.ivory):'none'};}
 find(1,'Detail 1 source window').line={fill:C.terra,width:3};
 text(presentation.slides.items[1],'window-example-caption',REFINEMENTS.windowsCaption,48,616,400,26,18,{color:C.muted});
 find(3,'conditions').text=REFINEMENTS.page18;find(3,'conditions').position={left:48,top:116,width:1184,height:73};find(3,'conditions').text.style={fontSize:27,typeface:FONT.sans,wrap:'none',autoFit:'none'};
 const n=find(7,'note');n.text=REFINEMENTS.load+'\n'+REFINEMENTS.run;n.position={left:48,top:642,width:1126,height:66};n.text.style={fontSize:23,typeface:FONT.sans,color:C.ivory,wrap:'none',autoFit:'none'};
 find(7,'models').position={left:376,top:432,width:355,height:86};find(7,'weights').position={left:376,top:536,width:355,height:80};
 find(7,'changed-label').position={left:782,top:608,width:438,height:40};find(7,'Changed view').position={left:783,top:191,width:404,height:404};find(7,'Changed-view-frame').position={left:782,top:190,width:406,height:406};
 const gains=presentation.slides.items[5].charts.items[0];gains.xAxis={textStyle:{fontSize:30}};gains.yAxis={textStyle:{fontSize:26}};gains.dataLabels={textStyle:{fontSize:34,bold:true}};
 const interval=presentation.slides.items[6].charts.items[0];interval.xAxis={textStyle:{fontSize:28}};interval.series.getItemAt(0).line={fill:C.terra,width:2.7};
}
proofRefinements();
for(let n=1;n<=(first10?10:32);n++)if(!pages.has(n))await authored(n);
const ordered=[...pages.entries()].filter(([n])=>!first10||n<=10).sort((a,b)=>a[0]-b[0]);
for(const [i,[n,slide]]of ordered.entries()){slide.moveTo(i);slide.speakerNotes.text=preserveNote(source[n-1].notes.text);}
if(first10){const current=await presentation.inspect({select:'$.slides[*]',include:['id']});presentation.slides.keep(current.records.slice(0,10).map(s=>s.id));}
assert.equal(presentation.slides.items.length,first10?10:32);
await(await PresentationFile.exportPptx(presentation)).save(output);
await fs.writeFile(BUILD+'/'+stage+'.authored.json',JSON.stringify({stage,output,pages:ordered.map(([n])=>n),notes:ordered.map(([n])=>({page:n,text:source[n-1].notes.text,sha256:digest(source[n-1].notes.text)})),layouts:ordered.map(([n])=>LAYOUTS[n-1])},null,2),{flag:'wx'});
console.log(JSON.stringify({output,slides:presentation.slides.items.length}));
