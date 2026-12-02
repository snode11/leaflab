import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import {FileBlob,PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
import {SOURCE,SOURCE_SHA,BUILD,PACK,SOURCE_PAGES,LAYOUTS,FONTS,RESULT as R,COLOR as C,STUDENT_VIEWS,preserveNote} from './leaflab_character_proof_contract_20261104.mjs';

const revision=process.argv[2]??'v2';
assert.ok(['v1','v2'].includes(revision));
const prefix=BUILD+'/character-'+revision;
const draft=prefix+'.artifact.pptx';
const digest=x=>crypto.createHash('sha256').update(x).digest('hex');
assert.equal(digest(await fs.readFile(SOURCE)),SOURCE_SHA);
await assert.rejects(fs.access(draft));
const presentation=await PresentationFile.importPptx(await FileBlob.load(SOURCE));
const before=await presentation.inspect({select:'$.slides[*]',include:['id','index','title','layout','elements.id','elements.name','elements.kind','elements.text','notes.text']});
const sourcePages=SOURCE_PAGES.map(n=>before.records[n-1]);
await fs.writeFile(prefix+'-source-four-inspection.json',JSON.stringify(sourcePages,null,2),{flag:'wx'});
await fs.writeFile(prefix+'-source-template-structure.json',JSON.stringify({masters:presentation.masters.items.map(m=>({id:m.id,name:m.name})),layouts:presentation.layouts.items.map(l=>({id:l.id,name:l.name,placeholders:l.placeholders.summary()}))},null,2),{flag:'wx'});
const layouts=new Map(presentation.layouts.items.filter(l=>/^L\d/.test(l.name)).map(l=>[Number(l.name.slice(1,3)),l]));
const connected=[];
const photos=[];
let proofPage=0;
function text(s,name,value,x,y,w,h,size,{color=C.forest,serif=false,bold=false,align='left',fill='none'}={}){
 const shape=s.shapes.add({geometry:'textbox',name,position:{left:x,top:y,width:w,height:h},fill,line:{fill:'none',width:0}});
 shape.text=value;shape.text.style={fontSize:size,typeface:FONTS[serif?0:1],color,bold,alignment:align,verticalAlignment:'middle',autoFit:'none',wrap:'none',insets:0};return shape;
}
function rule(s,name,x,y,w,color=C.rule,width=1.5){return s.shapes.add({geometry:'line',name,position:{left:x,top:y,width:w,height:0},fill:'none',line:{fill:color,width}});}
function region(s,name,x,y,w,h,fill){return s.shapes.add({geometry:'rect',name,position:{left:x,top:y,width:w,height:h},fill,line:{fill:'none',width:0}});}
function arrow(s,a,b,{from='right',to='left',color=C.forest,dashed=false}={}){
 const edge=s.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:{fill:color,width:2.3,style:dashed?'dashed':'solid'},tail:{type:'triangle',width:'med',length:'med'}});
 connected.push({from:a.name,to:b.name,fromSide:from,toSide:to});return edge;
}
async function photo(s,name,file,x,y,w,h){
 const blob=await fs.readFile(PACK+'/Assets/Authentic/'+file);
 photos.push({proofPage,name,file,sha256:digest(blob),x,y,w,h});
 return s.images.add({blob,contentType:file.endsWith('.jpg')?'image/jpeg':'image/png',alt:name,position:{left:x,top:y,width:w,height:h},fit:'contain'});
}
function make(i,title,x,y,w,h,size,{dark=false}={}){
 proofPage=i+1;
 const s=presentation.slides.add();s.setLayout(layouts.get(LAYOUTS[i]));s.background.fill=dark?C.forest:C.ivory;
 const t=s.placeholders.getItem('title');t.text=title;t.position={left:x,top:y,width:w,height:h};t.text.style={fontSize:size,typeface:FONTS[0],color:dark?C.ivory:C.forest,autoFit:'none',wrap:'none',insets:0,verticalAlignment:'middle'};
 s.speakerNotes.text=preserveNote(sourcePages[i].notes.text);return s;
}

// 01: a single full, uncropped botanical photograph and a stacked wordmark.
{
 const s=make(0,'Leaf\nLab',36,68,274,336,154);
 await photo(s,'Passionflower, photograph credited in image to Peggy Swientek','Flowers_74_Passionflower.jpg',320,0,960,720);
 rule(s,'cover-rule',40,437,222,C.lilac,3);
 text(s,'cover-subtitle',revision==='v1'?'Compact flower\nrecognition':'Teaching a compact\nflower recognizer',40,469,revision==='v1'?244:268,100,revision==='v1'?29:28,{bold:true});
 text(s,'cover-scope',revision==='v1'?'Oxford Flowers102\nTeaching a small recognizer':'Oxford Flowers102\nControlled teaching study',40,621,252,65,19);
}

// 14: retained global teaching stays explicit, with two enlarged true pairs.
{
 const s=make(1,'B: guidance matched to the view',48,27,1184,86,63);
 text(s,'retained-global','Retained from A: labels + one global teacher target',48,127,1184,48,29);
 rule(s,'global-divider',48,190,1184,C.rule,1.5);
 text(s,'ten-targets','Add one teacher target for each of ten views',48,209,1184,55,37,{serif:true});
 for(const [prefix,label,file,x]of [['overview','Overview',STUDENT_VIEWS[0],48],['detail','Detail 3',STUDENT_VIEWS[3],688]]){
  text(s,prefix+'-view-label',label,x,292,166,41,29,{serif:true});
  await photo(s,prefix+'-student-photo',file,x,348,144,144);
  const anchor=region(s,prefix+'-photo-anchor',x,348,144,144,'none');
  const teacher=text(s,prefix+'-teacher',label+'\nteacher target',x+220,268,300,66,29,{color:C.lilac,bold:true});
  const student=text(s,prefix+'-student',label+'\nstudent logits',x+220,388,300,66,29,{bold:true});
  arrow(s,anchor,student);arrow(s,teacher,student,{from:'bottom',to:'top',color:C.lilac,dashed:true});
  text(s,prefix+'-kl','KL match',x+383,342,150,34,22,{color:C.lilac});
 }
 text(s,'contact-label','Actual historical student views',48,514,970,35,22,{color:C.muted});
 for(const [i,file]of STUDENT_VIEWS.entries())await photo(s,'Contact '+(i?'detail '+i:'overview'),file,48+i*103,556,76,76);
 text(s,'contact-count','1 overview\n9 details',1094,563,138,58,23);
 text(s,'training-boundary','Training only: DINOv2 teacher 448×448 and student 224×224 use corresponding source regions.\nSame student architecture and input procedure. Separately trained weights.',48,658,1184,48,20,{color:C.muted});
 text(s,'source-folio','14',1201,24,31,28,20,{serif:true,color:C.muted,align:'right'});
}

// 23: the effect owns the page, with its exact comparison and interval nearby.
{
 const s=make(2,'View-matched teaching\nimproves macro recall',48,28,1140,142,58,{dark:true});
 text(s,'headline-gain',R.gain,35,182,835,286,232,{serif:true,color:C.ivory});
 text(s,'gain-unit','percentage points',52,477,800,65,43,{color:C.ivory});
 text(s,'gain-comparison','Mean macro recall, B minus A',54,550,800,36,26,{color:C.pale});
 text(s,'a-label','Ordinary teaching (A)',922,232,310,43,25,{color:C.pale});
 text(s,'a-mean',R.a,916,278,316,88,65,{color:C.pale,bold:true});
 text(s,'b-label','View-matched (B)',922,400,310,43,25,{color:C.ivory});
 text(s,'b-mean',R.b,916,446,316,88,65,{color:C.ivory,bold:true});
 region(s,'evidence-band',0,613,1280,107,C.ivory);
 text(s,'conditional-interval',R.level+' conditional interval: '+R.interval+' pp',48,622,1184,43,29);
 text(s,'result-population',R.photos+' official-test photographs   '+R.classes+' classes   '+R.seeds+' fitted seeds',48,672,1184,31,23);
 text(s,'rounding','Means and difference rounded independently',54,589,800,22,18,{color:C.pale});
 text(s,'source-folio','23',1201,25,31,28,20,{serif:true,color:C.pale,align:'right'});
}

// 32: a full-pixel historical inset, compact deployment and one bounded takeaway.
{
 if(revision==='v1'){
  const s=make(3,'Better teaching,\ncompact\ndeployment',690,48,542,246,66);
  await photo(s,'Historical student overview, illustrative input','Historical_Flower_Overview.png',0,0,640,640);
  text(s,'photo-caption','Historical student overview\nIllustrative input',40,656,560,50,21,{color:C.muted});
  text(s,'student-only','Only the compact student\nruns at inference',690,338,542,86,32,{bold:true});
  text(s,'teacher-training','DINOv2 stays in training',690,432,542,45,26,{color:C.lilac});
  text(s,'closing-gain',R.gain+' pp',690,492,360,84,65,{serif:true});
  text(s,'closing-metric','Mean macro recall, B minus A',690,578,542,39,24);
  text(s,'unresolved','Pairing explanation remains unresolved',690,634,542,37,30,{serif:true,color:C.terra});
  text(s,'closing-scope',R.photos+' official-test photographs, '+R.seeds+' fitted seeds',690,682,542,25,20,{color:C.muted});
 }else{
  const s=make(3,'Better teaching,\ncompact deployment',550,45,682,174,68);
  region(s,'closing-forest-field',0,0,500,720,C.forest);
  text(s,'photo-section','THE STUDENT’S VIEW',60,76,380,37,22,{color:C.pale});
  await photo(s,'Historical student input, 224×224; illustrative, not an official-test result','Historical_Flower_Overview.png',60,147,380,380);
  text(s,'photo-caption','Historical student input / 224×224',60,550,380,31,21,{color:C.ivory});
  text(s,'photo-limit','Illustrative input, not a test result',60,588,380,29,20,{color:C.pale});
  text(s,'student-only','Only the compact student\nruns at inference',550,278,682,86,32,{bold:true});
  text(s,'teacher-training','DINOv2 stays in training',550,373,682,45,26,{color:C.lilac});
  text(s,'closing-gain',R.gain+' pp',550,456,420,89,76,{serif:true});
  text(s,'closing-metric','Mean macro recall, B minus A',550,548,682,39,25);
  text(s,'unresolved','Pairing explanation remains unresolved',550,619,682,42,32,{serif:true,color:C.terra});
  text(s,'closing-scope',R.photos+' official-test photographs, '+R.seeds+' fitted seeds',550,677,682,27,20,{color:C.muted});
 }
}

const all=await presentation.inspect({select:'$.slides[*]',include:['id']});
presentation.slides.keep(all.records.slice(-4).map(s=>s.id));
assert.equal(presentation.slides.items.length,4);
await(await PresentationFile.exportPptx(presentation)).save(draft);
const final=await presentation.inspect({select:'$.slides[*]',include:['id','index','title','layout','elements.id','elements.kind','elements.name','elements.text','elements.position','notes.text']});
await fs.writeFile(prefix+'-inspection.json',JSON.stringify(final.records,null,2),{flag:'wx'});
await fs.writeFile(prefix+'-authored.json',JSON.stringify({revision,draft,source:SOURCE,sourceSha256:SOURCE_SHA,sourcePages:SOURCE_PAGES,layouts:LAYOUTS,connections:connected,photos,notes:sourcePages.map((p,i)=>({page:i+1,sourcePage:SOURCE_PAGES[i],bodySha256:digest(p.notes.text)}))},null,2),{flag:'wx'});
console.log(JSON.stringify({draft,slides:4,connections:connected}));
