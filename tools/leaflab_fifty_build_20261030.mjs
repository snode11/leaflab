import fs from 'node:fs/promises';
import {ROOT,C,text,rule,block} from './leaflab_template_apply_20261029.mjs';
import {PAGES,DEMO_ROUTE} from './leaflab_fifty_manifest_20261030.mjs';
const ASSETS='/Users/virayatta/Library/Application Support/LeafLab-Presenter-Live-20261029-final/demo/assets/';
const MARK='LeafLab fifty / ';
const built=n=>MARK+'built/'+n;
function get(p,n){return p.slides.items.find(s=>s.toSnapshot().shapes.some(x=>x.name===MARK+n));}
function label(s,name){return s.shapes.items.find(x=>x.toSnapshot().name===name);}
function erase(p,s,{keepChart=false}={}){const a=s.toSnapshot();p.delete(a.shapes.filter(x=>!['headline','folio',MARK+(a.index+1)].includes(x.name)).map(x=>x.aid).concat(a.images.map(x=>x.aid),a.tables.map(x=>x.aid),keepChart?[]:a.charts.map(x=>x.aid)));}
function marker(s,name){const x=text(s,'',0,0,0,0,1,{name});x.name=name;}
function heading(s,n,t){const h=label(s,'headline');h.text=t;if(n!==1)h.text.style={typeface:'Instrument Serif',fontSize:t.length>51?64:72,color:C.green,wrap:'none',autoFit:'none'};label(s,'folio').text=String(n).padStart(2,'0');}
function foot(s,value){text(s,value,43,657,1173,38,18,{color:C.muted,name:'scope and source'});}
function banner(s,value,{fill=C.sage}={}){block(s,43,145,1194,51,fill);text(s,value,57,149,1164,43,27,{bold:true,align:'center'});}
function photo(s,file,x,y,w,h){return s.images.add({path:ASSETS+file,alt:'Authentic retained '+file,position:{left:x,top:y,width:w,height:h},fit:'contain'});}
function node(s,id,value,x,y,w,h,{fill=C.sage,size=26}={}){const v=block(s,x,y,w,h,fill,C.green,5);v.name=MARK+'node/'+id;v.text=value;v.text.style={typeface:'Instrument Sans',fontSize:size,color:C.green,bold:true,alignment:'center',verticalAlignment:'middle',insets:7,wrap:'square',autoFit:'none'};return v;}
function link(s,a,b,{from='right',to='left',training=false}={}){return s.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:{fill:training?C.lilac:C.green,width:1.6,style:training?'dashed':'solid'},tail:{type:'triangle',width:'sm',length:'sm'}});}
function table(s,values,x,y,w,h,{widths=null,font=27,largeRow=false}={}){
 const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:w,height:h,values,...(widths?{columnWidths:widths}:{})});
 t.styleOptions={headerRow:false,bandedRows:false};t.borders.assign({fill:'none',width:0});
 for(let r=0;r<values.length;r++)for(let c=0;c<values[r].length;c++){const v=t.getCell(r,c);v.fill=r===0?C.sage:C.paper;v.text.style={typeface:largeRow&&r===1?'Instrument Serif':'Instrument Sans',fontSize:largeRow&&r===1?112:font,color:largeRow&&c===2?C.red:C.green,bold:r===0,alignment:largeRow?'center':'left',verticalAlignment:'middle',insets:10};}
 for(let r=1;r<=values.length;r++)rule(s,x,y+h*r/values.length,w);
 return t;
}
function keepTitleClear(p,s,n){erase(p,s);marker(s,MARK+n);}

export async function initialize({presentation}){
 if(presentation.slides.items.length===50){if(PAGES.every(v=>get(presentation,v.n)))return {alreadyInitialized:true};throw Error('Unrecognized 50-slide state');}
 if(presentation.slides.items.length!==40)throw Error('Unexpected deck length; inspect before recovery');
 const source=JSON.parse(await fs.readFile(ROOT+'/template-full-final.json','utf8'));
 const original=new Map(source.map((s,i)=>[i+1,presentation.resolve(s.aid)]));
 const order=[];
 for(const p of PAGES){const s=p.add?original.get(p.source).duplicate():original.get(p.source);order.push(s);}
 presentation.slides.reorder(order.map(s=>s.toSnapshot().aid));
 for(const [i,s] of order.entries()){const p=PAGES[i];marker(s,MARK+p.n);s.hidden=p.backup;label(s,'folio').text=String(p.n).padStart(2,'0');}
 return {count:50,added:PAGES.filter(p=>p.add).map(p=>p.n),hidden:[45,46,47,48,49,50]};
}

function populate(p,s,n){
 if(n===2){keepTitleClear(p,s,n);photo(s,'tomato-t013-original.jpg',86,267,444,280);text(s,'One leaf photograph',65,158,486,67,37,{serif:true});text(s,'Three supported categories',740,158,489,60,36,{serif:true});['Early blight','Late blight','Leaf mold'].forEach((v,i)=>{text(s,String(i+1).padStart(2,'0'),741,270+i*105,74,60,42,{serif:true,color:C.red});text(s,v,834,270+i*105,380,60,38,{serif:true});rule(s,741,338+i*105,488);});foot(s,'Compact Tomato specialist · three-category recognition, not a complete diagnosis. Authentic retained photograph.');}
 if(n===3){keepTitleClear(p,s,n);banner(s,'Highest score = preferred supported class');photo(s,'tomato-t013-original.jpg',43,267,300,245);const input=node(s,'input','',43,267,300,245,{fill:'none'});text(s,'Photograph',43,534,300,64,27,{align:'center'});const model=node(s,'classifier','Compact\nrecognizer',464,332,280,120);const classes=node(s,'classes','Early blight\nLate blight\nLeaf mold',884,272,350,240,{fill:C.pale,size:30});link(s,input,model);link(s,model,classes);text(s,'Preference is not proof of input validity',393,558,843,61,39,{serif:true});foot(s,'Schematic category flow: no fabricated score values. No healthy, background or unknown answer in this model.');}
 if(n===5){keepTitleClear(p,s,n);banner(s,'Implemented system + controlled evidence + inspectable behavior');const cols=[['01','Build','Compact recognizer','Ten-view input pipeline\nStudent-only deployment'],['02','Compare','Controlled teaching study','Matched recipes and seeds\nComplete gains and harms'],['03','Inspect','Image workbench','Actual inputs and outputs\nCorrections and regressions']];cols.forEach((a,i)=>{const x=43+i*410;block(s,x,237,374,361,i===1?C.pale:C.sage);text(s,a[0],x+24,254,100,65,50,{serif:true,color:C.red});text(s,a[1],x+24,335,326,72,60,{serif:true});text(s,a[2],x+24,415,326,63,27,{bold:true});text(s,a[3],x+24,500,326,74,24);});foot(s,'Built on established encoders, distillation and multi-view aggregation; no claim that each component is a novel method.');}
 if([12,13,14].includes(n)){keepTitleClear(p,s,n);
  if(n===12){banner(s,'One 102-class score vector for each of the nine details');const a=node(s,'features','9 × 576\nfeatures',43,327,220,125,{fill:C.paper});const b=node(s,'projection','Shared projection\n576 → 128\nSiLU',347,327,232,125,{size:24});const c=node(s,'class-head','Class-score head\n128 → 102',663,327,232,125,{size:24});const d=node(s,'logits','9 × 102 raw logits',979,327,255,125,{fill:C.pale,size:26});link(s,a,b);link(s,b,c);link(s,c,d);text(s,'Intermediate scores, not nine final answers',43,539,1194,68,42,{serif:true,align:'center'});foot(s,'Shared weights across detail views. The attention head is separate and is introduced next.');}
  if(n===13){banner(s,'A separate head reads the projected features');const a=node(s,'projected','9 × 128\nprojected features',43,307,245,140,{fill:C.paper});const b=node(s,'attention','Attention head\n128 → 102',369,307,245,140,{fill:C.pale});const c=node(s,'normalize','Softmax\nacross 9 views',695,307,245,140,{fill:C.pale});const d=node(s,'weights','9 × 102\nweights',1021,307,213,140,{fill:C.paper});link(s,a,b);link(s,b,c);link(s,c,d);text(s,'One set of view weights for each class',43,532,1194,66,42,{serif:true,align:'center'});foot(s,'Attention is input-dependent. It reads features, not the classifier’s logits. Weights sum to one across views per class.');}
  if(n===14){banner(s,'Pool raw logits first; probabilities come afterwards');const a=node(s,'raw','9 × 102\nraw detail logits',43,251,270,112,{fill:C.paper});const b=node(s,'weights','9 × 102\nattention weights',43,458,270,112,{fill:C.pale});const c=node(s,'pool','Weighted sum\nover 9 views',420,354,245,117);const d=node(s,'pooled','102 pooled\ndetail logits',753,354,220,117,{fill:C.paper});const e=node(s,'softmax','Softmax',1061,354,174,117,{fill:C.pale,size:28});link(s,a,c);link(s,b,c);link(s,c,d);link(s,d,e);text(s,'Detail branch probabilities',929,529,306,74,34,{serif:true,align:'center'});foot(s,'For each class: sum the view weight × raw class logit. This is not an average of per-view probabilities.');}
 }
 if(n===17){keepTitleClear(p,s,n);banner(s,'Frozen teacher targets support student learning');const a=node(s,'teacher-encoder','DINOv2 ViT-B/14\nFrozen vision encoder',43,291,357,147,{fill:C.pale,size:29});const b=node(s,'teacher-head','Retained Flowers\nclassification head',479,291,305,147,{size:29});const c=node(s,'teacher-target','102-class\ntraining targets',863,291,370,147,{fill:C.paper,size:32});link(s,a,b);link(s,b,c);text(s,'A training role, not a deployment dependency',43,526,1194,65,42,{serif:true,align:'center'});foot(s,'This Flowers vision teacher is distinct from Qwen A43 in the historical Tomato comparison.');}
 if(n===21){keepTitleClear(p,s,n);banner(s,'Corresponding rectangle; different preprocessing resolution');photo(s,'flowers-separate-retained-view-3.png',43,255,330,330);const a=node(s,'region','',43,255,330,330,{fill:'none'});text(s,'One source region',43,587,330,48,25,{align:'center'});const b=node(s,'teacher-size','Teacher input\n448 × 448',653,245,485,140,{fill:C.pale,size:37});const c=node(s,'student-size','Student input\n224 × 224',653,462,485,140,{fill:C.sage,size:37});link(s,a,b);link(s,a,c);foot(s,'Geometry illustration using a historical student capture, not recovered teacher pixels or an official-test example.');}
 if(n===24){label(s,'matrix-takeaway').text='B−A: view guidance   ·   C−B: extra term   ·   C−D: pairing';label(s,'matrix-footnote').text='D keeps matching-view guidance. Only its relative pairing is disrupted.';}
 if(n===25){keepTitleClear(p,s,n);banner(s,'Only the training guidance changes',{fill:C.pale});table(s,[['Fixed condition','Same in A / B / C / D'],['Architecture','Compact student; shared encoder'],['Input procedure','One overview + nine detail regions'],['Training budget','20 epochs; same optimizer protocol'],['Within-seed setup','Matched initialization and training order'],['Checkpoint rule','Frozen validation-based selection']],43,216,1194,371,{widths:[420,774],font:27});foot(s,'Official-test teaching study. Not the separate 60-epoch adaptive protocol. Only the training guidance differs here.');}
 if(n===31){erase(p,s,{keepChart:true});marker(s,MARK+n);text(s,'B versus A · all three fitted seeds',43,147,1194,49,30,{bold:true});text(s,'18,447',829,257,402,122,92,{serif:true});text(s,'seed–photo outcomes',829,385,402,48,29,{bold:true});text(s,'The same photos repeat\nacross three fitted seeds',829,463,402,90,27);text(s,'The gain did not remove every failure',43,584,1194,61,42,{serif:true});foot(s,'1,182 corrections and 417 regressions. These are not 18,447 independent photographs.');}
 if(n===32){keepTitleClear(p,s,n);banner(s,'B versus A · mean per-class recall across the three seeds');table(s,[['Improved','Unchanged','Declined'],['86','11','5']],43,259,1194,262,{largeRow:true,font:31});text(s,'102 classes, including the five that declined',43,561,1194,59,41,{serif:true,align:'center'});foot(s,'Directions of mean class recall, not improvement in every fit or a class-significance test.');}
 if(n===35){keepTitleClear(p,s,n);table(s,[['Requirement','Outcome'],['Repeatable interaction measurement','Not met'],['Selection benefit','Not met'],['Fixed-endpoint recognition benefit','Not met'],['Matched-cost recognition benefit','Not met']],43,218,1194,338,{widths:[900,294],font:29});text(s,'Added machinery did not earn promotion',43,584,1194,61,45,{serif:true,color:C.red});foot(s,'Separate 60-epoch study on exposed validation. Measurement qualification is not recognition accuracy.');}
 if(n===36){keepTitleClear(p,s,n);banner(s,'Separate comparison · 1,020 exposed-validation photographs');text(s,'Mean macro recall across three fitted seeds',43,203,1194,37,25);const t=table(s,[['Nested','View-matched','Relative'],['90.654%','92.647%','92.712%']],43,249,1194,215,{font:30});for(let c=0;c<3;c++)t.getCell(1,c).text.style={typeface:'Instrument Serif',fontSize:64,color:C.green,verticalAlignment:'middle',insets:10};text(s,'View-guided recipes beat Nested',43,490,1194,66,46,{serif:true});text(s,'REL−VM: +0.065 pp · 95% interval [−0.458, +0.588] pp',43,575,1194,57,28);foot(s,'Separate protocol and population. The uncertain extra relative gain does not repair the adaptive gates.');}
 if(n===37){const v=s.shapes.items.find(x=>x.toSnapshot().text==='−0.457516 pp');v.text='−0.46 pp';}
 if(n===40){const v=s.shapes.items.find(x=>x.toSnapshot().text==='Whole-photo reference: Leaf mold. Crop truth is unknown.');v.text='Three disease categories; no healthy/background answer. Crop truth is unknown.';v.text.fontSize=26;}
 if(n===41){const v=s.shapes.items.find(x=>x.toSnapshot().text.startsWith('5 minutes:'));v.text='5 minutes · saved evidence · correction + regression · complete study';v.text.fontSize=28;}
 if(n===42){keepTitleClear(p,s,n);table(s,[['Claim','What the evidence supports'],['Flowers recipe benefit','Added view guidance: +4.40 pp'],['Relative pairing explanation','Unresolved; interval crosses zero'],['Tomato application reliability','Still needs independent evaluation']],43,222,1194,338,{widths:[510,684],font:28});text(s,'A useful result is a correctly scoped result',43,588,1194,60,43,{serif:true});foot(s,'Official-test Flowers benefit, unresolved mechanism and separate Tomato limitations remain distinct.');}
 if(n===43){const v=s.shapes.items.find(x=>x.toSnapshot().text==='Teacher during training. Student at deployment.');v.text='Delivered: inspectable research. Next: independent Tomato evaluation.';v.text.fontSize=31;}
}

export async function buildBatch({presentation,input}){
 const source=JSON.parse(await fs.readFile(ROOT+'/template-full-final.json','utf8'));const changed=[];
 for(const n of input.slides){const s=get(presentation,n),v=PAGES[n-1];if(!s)throw Error('Missing page '+n);if(label(s,built(n)))continue;
  populate(presentation,s,n);heading(s,n,v.title);s.hidden=v.backup;
  const oldSource=source[v.source-1].notes.text.match(/Source:[\s\S]*$/u)?.[0]||'Source: canonical research records.';
  s.speakerNotes.text=`${v.backup?'Q&A appendix · not in the timed talk':`Member ${v.member} · ${v.n===41?'Demo':'Narration'} budget: ${v.seconds} seconds`}\n\nCue: ${v.cue}\n\nSay:\n${v.script}\n\nPoint:\n${v.point}\n\n${n===18?'Handover: The recognizer stays the same. Member 2 will explain what changes in training.\n\n':n===36?'Handover: Member 3 will connect the findings to the application and demonstrate the system.\n\n':''}${n===41?DEMO_ROUTE+'\n\n':''}Evidence and verification (not spoken):\n${oldSource}\nRevised storyline: docs/presentation/LEAFLAB_FINAL_STORYLINE_20261030.md, page ${n}. Source template page ${v.source}; user-approved 50-page rebuild, 30 October 2026. Timing is an allocation, not measured rehearsal. Demo remains unchanged.`;
  const empties=s.toSnapshot().shapes.filter(x=>!x.text&&x.placeholderType).map(x=>x.aid);if(empties.length)presentation.delete(empties);
  marker(s,built(n));changed.push(n);
 }
 return {changed,count:presentation.slides.items.length};
}

export async function audit({presentation,input}){
 const out=presentation.slides.items.map(s=>{const v=s.toSnapshot();v.tables.forEach((t,i)=>{const tb=s.tables.items[i];t.cellsReadback=Array.from({length:t.rows},(_,r)=>Array.from({length:t.cols},(_,c)=>tb.getCell(r,c).value));});v.charts.forEach((c,i)=>{const chart=s.charts.items[i];c.categoriesReadback=chart.categories;c.seriesReadback=chart.series.items.map(a=>({name:a.name,values:a.values,categories:a.categories}));});const names=new Map(v.shapes.map(sh=>[sh.id,sh.name]));v.connectorReadback=s.shapes.items.filter(sh=>sh.connector).map(sh=>({...sh.connector,fromName:names.get(sh.connector.fromElementId),toName:names.get(sh.connector.toElementId),tail:sh.connectorTail,head:sh.connectorHead}));return v;});
 const path=ROOT+'/'+input.file;await fs.writeFile(path,JSON.stringify(out,null,2));return {path,count:out.length,hidden:out.filter(s=>s.hidden).map(s=>s.index+1),tables:out.reduce((a,s)=>a+s.tables.length,0),charts:out.reduce((a,s)=>a+s.charts.length,0),connectors:out.reduce((a,s)=>a+s.connectorReadback.length,0),masters:presentation.masters.items.map(x=>x.name),layouts:presentation.layouts.items.length};
}

// One bounded visual repair pass. Public session APIs preserve the expert masters.
export async function refineVisuals({presentation}){
 const pages=[2,3,5,17,20,21,25,32,36];
 for(const n of [5,17,21])get(presentation,n).setLayout(presentation.layouts.getItem('LeafLab 03 Method Process'));
 for(const n of pages){const s=get(presentation,n),b=label(s,built(n));if(b)presentation.delete([b.toSnapshot().aid]);}
 const result=await buildBatch({presentation,input:{slides:pages}});
 for(const n of [37,48]){const s=get(presentation,n);const f=s.shapes.items.find(x=>x.toSnapshot().text.startsWith('95% interval. 1,020'));if(f)f.text='Mean macro recall · 95% interval · 1,020 exposed-validation photos · 102 classes · 3 seeds. No promotion.';}
 const s38=get(presentation,38);if(!label(s38,'reference match label'))text(s38,'Matched source labels in the historical cohort',43,424,1194,42,26,{align:'center',name:'reference match label'});
 const s44=get(presentation,44);const scope=s44.shapes.items.find(x=>x.toSnapshot().text==='6,149 official-test photos / 3 fitted seeds');if(scope)scope.text='B versus A · 6,149 official-test photos · 3 fitted seeds';
 return result;
}

export async function finalizeCopy({presentation}){
 const s2=get(presentation,2),oldFoot=s2.shapes.items.find(x=>x.toSnapshot().text.startsWith('Compact Tomato specialist'));presentation.delete([oldFoot.toSnapshot().aid]);
 text(s2,'Compact Tomato specialist. Three-category recognition, not a complete diagnosis.',65,640,1150,42,21,{align:'center',color:C.muted,name:'scope and source'});
 const s36=get(presentation,36);s36.shapes.items.find(x=>x.toSnapshot().text==='Mean macro recall across three fitted seeds').text='Accuracy = macro recall here · balanced classes · three fitted seeds';
 const s47=get(presentation,47),bridge=s47.shapes.items.find(x=>x.toSnapshot().text==='Bridge mean recall');bridge.text='Bridge accuracy / macro recall';bridge.text.fontSize=34;
 const s49=get(presentation,49);s49.tables.items[0].getCell(4,0).value='12 sensitivity photos';s49.tables.items[0].getCell(4,2).value='Background interventions; exposed';
 const source=JSON.parse(await fs.readFile(ROOT+'/template-full-final.json','utf8'));
 for(const v of PAGES){
  const s=get(presentation,v.n),oldSource=source[v.source-1].notes.text.match(/Source:[\s\S]*$/u)?.[0]||'';
  let extra='';
  if([11,12,13,14,15].includes(v.n))extra='Computation: retained experiments/flowers102/model.py, lines 59–65 and 80–99. Detail attention reads projected features; raw logits pool before softmax.';
  if([17,18,19,20,21,22,23,24,46].includes(v.n))extra='Teacher and objectives: docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md; retained experiments/flowers102_view_transfer/core.py and views.py. D retains B and disrupts only relative pairing.';
  if(v.n===32)extra='Complete class directions: docs/research/FLOWERS102_FINAL_TEST_CLASSES.md. Mean per-class recall across seeds, not a per-class significance test.';
  if([35,47].includes(v.n))extra+=' Adaptive: docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md. Qualification counts are not image-recognition accuracy.';
  if([36,47].includes(v.n))extra+=' Bridge: docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md. Accuracy and macro recall coincide because each of the 102 classes has 10 validation photos. REL−VM is exploratory, with a nominal 95% conditional interval.';
  if([37,48].includes(v.n))extra='Feature transfer: docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md. Primary selected-endpoint mean macro recall F−C on exposed validation; no promotion.';
  s.speakerNotes.text=`${v.backup?'Q&A appendix · not in the timed talk':`Member ${v.member} · ${v.n===41?'Demo':'Narration'} budget: ${v.seconds} seconds`}\n\nCue: ${v.cue}\n\nSay:\n${v.script}\n\nPoint:\n${v.point}\n\n${v.n===18?'Handover: The recognizer stays the same. Member 2 will explain what changes in training.\n\n':v.n===36?'Handover: Member 3 will connect the findings to the application and demonstrate the system.\n\n':''}${v.n===41?DEMO_ROUTE+'\n\n':''}Sources (not spoken):\n${extra.trim()}\n${oldSource}`;
 }
 return {notesUpdated:50,metricLabels:[36,37,47,48],cueCorrections:[20,40,41,50],backgroundScope:49};
}
