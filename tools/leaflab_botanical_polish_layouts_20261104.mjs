import fs from 'node:fs/promises';
import {BUILD,FONTS,COLOR as C} from './leaflab_botanical_polish_contract_20261104.mjs';
import {applyPresentationChartFont} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';

export async function makePlan(){
 const plan=JSON.parse(await fs.readFile(BUILD+'/polish-v1-plan.json','utf8'));
 plan.bodyPages=[4,5,14,30];plan.tablePages=[24];plan.chartPages=[24];
 plan.images.find(e=>e.page===32).frame={left:796,top:259,width:436,height:436*500/667};
 plan.textEdits.find(e=>e.page===32).position={left:796,top:605,width:436,height:54};
 for(const page of [6,13])for(let i=0;i<10;i++)plan.images.push({page,mode:'replace',sourcePictureIndex:i,assetId:i?'detail-'+String(i).padStart(2,'0'):'overview',name:`Pink primrose ${i?'Detail '+i:'overview'} exact saved student input`,fit:'contain'});
 plan.images.push({page:15,mode:'replace',sourcePictureIndex:0,assetId:'detail-03',name:'Pink primrose Detail 3, exact saved 224x224 student input',fit:'contain'});
 plan.textEdits.push({page:15,name:'source-caption',text:'Detail 3 bounds: [375, 0, 750, 250]',position:{left:48,top:608,width:600,height:34},fontSize:23});
 plan.textEdits.push({page:15,name:'note',text:'Known training-reference capture. Teacher pixels are not shown.\nCorresponding source rectangle, different processed arrays.'});
 for(const page of [4,5,6,13,14,15])plan.noteAddenda[page]='Current input provenance (not spoken):\nThe photographs on this page are the bound pink-primrose source and exact saved student captures in teaching-inputs.json. Source photograph6736 is a known Oxford Flowers102 training reference (750×500), SHA25694d1df6046103a979c3527f102ffb9011830601163295ff65ffb623c32f568b3. Completed response c5a356765b1a4fcbaa9b150f12a86d35. All ten224×224 capture bytes and actual integer source bounds are retained, and A17/B17 capture RGB hashes match. This is a selected processing illustration, not official-test evidence, individual-view predictions, attention or actual448×448 teacher captures. No inference was performed for this refinement.';
 plan.noteAddenda[24]='Additional encoding (not spoken):\nThe native paired chart encodes only the unchanged native table: seed17 A86.35/B91.09, seed29 A87.01/B91.35, seed43 A87.09/B91.20 percent macro recall. All three seeds share the same85–93% axis. No intervals or additional estimates are shown. The original charts and workbooks elsewhere remain byte-identical.';
 plan.noteAddenda[30]='Current saved-input illustration (not spoken):\nThis page binds the original and centre-covered pink-primrose pixels to the exact retained responses in demo-input-pair.json. Original request c5a356765b1a4fcbaa9b150f12a86d35, input SHA25694d1df6046103a979c3527f102ffb9011830601163295ff65ffb623c32f568b3. Cover request47d32172083b4263a7c1802a8347ce85, input SHA256efce9b6916c24344e9eeab40d7f50709e763e5504d479203f19cabbcd142069f, exact integer bounds[188,125,563,375], gray128, outside pixels unchanged. Both saved labels are Pink primrose. Original class0 raw scores: A17=B17=0.9999997019767761. Covered raw scores: A17=0.5008832812309265, B17=0.9296271204948425. Displayed scores round independently. Selected previously examined training-reference experiment, uncalibrated scores, edited truth unknown. No fresh execution, runtime change or general robustness claim. The full original operator route above remains verbatim.';
 plan.noteRemovePatterns={'1':['Cover flower photograph: authentic retained Flowers 74'],'30':['Illustrative input photographs: historical overview']};
 return plan;
}

export async function authorBodies({p,before,plan,photo}){
 const connections=[];
 const slide=n=>p.resolve(before[n-1].id);
 const text=(s,name,value,x,y,w,h,size,{color=C.forest,serif=false,bold=false,align='left'}={})=>{
  const sh=s.shapes.add({geometry:'textbox',name:'polish-'+name,position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
  sh.text=value;sh.text.style={fontSize:size,typeface:FONTS[serif?0:1],color,bold,alignment:align,verticalAlignment:'middle',autoFit:'none',wrap:'none',insets:0};return sh;
 };
 const rect=(s,name,x,y,w,h,{color=C.forest,width=1.5,fill='none'}={})=>s.shapes.add({geometry:'rect',name:'polish-'+name,position:{left:x,top:y,width:w,height:h},fill,line:{fill:color,width}});
 const line=(s,name,x,y,w,color=C.lilac,width=1.5)=>s.shapes.add({geometry:'line',name:'polish-'+name,position:{left:x,top:y,width:w,height:0},fill:'none',line:{fill:color,width}});
 const arrow=(s,a,b,page,{color=C.forest,from='right',to='left',dashed=false}={})=>{
  const edge=s.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:{fill:color,width:2.2,style:dashed?'dashed':'solid'},tail:{type:'triangle',width:'med',length:'med'}});connections.push({page,from:a.name,to:b.name,fromSide:from,toSide:to,trainingOnly:dashed});return edge;
 };
 const view=i=>i?'detail-'+String(i).padStart(2,'0'):'overview';
 for(const n of plan.bodyPages)for(const e of before[n-1].elements)if(!['title','folio'].includes(e.name))p.delete(e.id);

 {
  const n=4,s=slide(n);
  text(s,'source-label','Original photograph',48,221,360,48,33,{serif:true});
  await photo(n,'pink-primrose','polish-source-primrose',48,300,360,240);
  const a=rect(s,'source-anchor',48,300,360,240,{width:0});
  text(s,'overview-label','1 overview',532,221,230,48,36,{serif:true});
  await photo(n,'overview','polish-overview',548,300,200,200);
  const b=rect(s,'overview-anchor',548,300,200,200,{width:0});arrow(s,a,b,n);
  text(s,'plus','+',765,360,68,90,72,{serif:true,color:C.lilac,align:'center'});
  text(s,'details-label','9 overlapping details',854,192,378,48,33,{serif:true});
  for(let i=1;i<=9;i++)await photo(n,view(i),'polish-detail-'+i,854+(i-1)%3*116,250+Math.floor((i-1)/3)*116,106,106);
  text(s,'source-size','750 × 500 source pixels',48,557,370,38,24,{color:C.muted});
  text(s,'capture-size','224 × 224 input',532,522,262,38,24,{color:C.muted});
  text(s,'scope','One source photograph. Ten exact saved student inputs.\nSelected training-reference example, not official-test evidence.',48,646,1130,60,23,{color:C.muted});
 }
 {
  const n=5,s=slide(n),teaching=JSON.parse(await fs.readFile(BUILD+'/teaching-inputs.json','utf8'));
  text(s,'source-label','3 × 3 overlapping window positions',48,165,700,44,30,{serif:true});
  await photo(n,'pink-primrose','polish-window-source',48,220,600,400);
  for(const v of teaching.views.slice(1)){const [x0,y0,x1,y1]=v.bounds;rect(s,'window-'+v.index,48+x0*.8,220+y0*.8,(x1-x0)*.8,(y1-y0)*.8,{color:'#C4B4CE',width:1.2});}
  const a=rect(s,'detail-1-source-window',48,220,300,200,{color:C.terra,width:3.5});
  text(s,'detail-label','Detail 1',922,165,310,44,34,{serif:true,color:C.terra});
  await photo(n,'detail-01','polish-detail-1-exact',922,250,250,250);
  const b=rect(s,'detail-1-input-anchor',922,250,250,250,{width:0});arrow(s,a,b,n,{color:C.terra});
  text(s,'bounds','Source bounds\n[0, 0, 375, 250]',736,526,496,72,27,{color:C.terra});
  text(s,'scope','Nine half-width, half-height windows at 3 × 3 fixed positions.\nSelected training-reference illustration, not an attention map.',48,646,1130,60,23,{color:C.muted});
 }
 {
  const n=14,s=slide(n);
  text(s,'retained-global','Retained from A: labels + one global teacher target',48,160,1184,52,29);
  line(s,'retained-rule',48,219,1184,'#C9CEC5');
  text(s,'pair-count','Two of ten matching-view correspondences shown',48,226,1184,38,24,{color:C.muted});
  for(const [id,label,x]of [['overview','Overview',48],['detail-03','Detail 3',688]]){
   text(s,id+'-label',label,x,300,170,42,29,{serif:true});
   await photo(n,id,'polish-'+id+'-large',x,349,144,144);
   const a=rect(s,id+'-photo-anchor',x,349,144,144,{width:0});
   const teacher=text(s,id+'-teacher',label+'\nteacher target',x+242,272,302,66,28,{color:C.lilac,bold:true});
   const student=text(s,id+'-logits',label+'\nstudent logits',x+242,400,302,66,28,{bold:true});
   arrow(s,a,student,n);arrow(s,teacher,student,n,{from:'bottom',to:'top',color:C.lilac,dashed:true});
   text(s,id+'-kl','Training-only\nKL',x+406,344,138,48,20,{color:C.lilac});
  }
  text(s,'strip-label','Ten exact saved inputs / selected training reference',48,512,1184,35,22,{color:C.muted});
  for(let i=0;i<10;i++)await photo(n,view(i),'polish-contact-'+view(i),48+i*110,556,84,84);
  text(s,'input-size-boundary','Corresponding regions: teacher 448×448, student 224×224. Photographs show student inputs.\nSame student architecture and input procedure. Separately trained weights. Teacher used in training only.',48,658,1130,48,19.5,{color:C.muted});
 }
 {
  const n=30,s=slide(n),dark={color:C.ivory};
  text(s,'original-label','Original saved input',48,184,408,46,31,{...dark,bold:true});
  text(s,'edited-label','Centre-covered saved input',824,184,408,46,28,{...dark,bold:true});
  await photo(n,'demo-original','polish-exact-original-input',48,244,408,272);
  await photo(n,'demo-cover','polish-exact-covered-input',824,244,408,272);
  text(s,'input-edit','Cover the centre',492,246,296,48,30,{color:C.pale,serif:true});
  text(s,'fixed-models','A17: Ordinary\nB17: View-matched\nFixed learned weights',492,307,296,106,25,dark);
  text(s,'same-pixels','Both models see\nthe same input',492,429,296,62,23,{color:C.pale});
  text(s,'label-retained','Both saved labels:\nPink primrose',492,500,296,64,25,dark);
  text(s,'route','5-minute saved route',492,574,296,32,22,{color:C.pale});
  text(s,'original-scores','A17  ≈1.0000\nB17  ≈1.0000',48,531,408,78,30,dark);
  text(s,'covered-scores','A17  0.5009\nB17  0.9296',824,531,408,78,30,dark);
  text(s,'score-scope','Selected training-reference experiment. Raw scores (0–1), uncalibrated. Edited-input truth unknown.',48,615,1184,31,21,{color:C.pale});
  text(s,'load-run','Load: replay the exact saved measured response\nRun: explicitly evaluate the edited image with A17/B17',48,653,1130,52,21,dark);
 }
 {
  const n=24,s=slide(n),old=before[n-1].elements.find(e=>e.kind==='table');p.delete(old.id);
  for(const e of before[n-1].elements.filter(e=>e.name?.startsWith('table-rule-')))p.delete(e.id);
  const vals=[['Fitted seed','Ordinary (A)','View-matched (B)'],['17','86.35%','91.09%'],['29','87.01%','91.35%'],['43','87.09%','91.20%']];
  const table=s.tables.add({rows:4,columns:3,left:48,top:242,width:558,height:300,columnWidths:[132,194,232],values:vals});
  table.borders.assign({fill:'none',width:0,style:'solid'});
  for(let r=0;r<4;r++)for(let c=0;c<3;c++){const cell=table.getCell(r,c);cell.fill=C.ivory;cell.text.style={fontSize:r===0?22:31,typeface:FONTS[1],color:c===2?C.forest:C.muted,bold:r===0||c===2,alignment:c?'center':'left',verticalAlignment:'middle',autoFit:'none',wrap:'word',insets:{left:0,right:0,top:0,bottom:0}};}
  for(let r=0;r<=4;r++)line(s,'seed-table-rule-'+r,48,242+r*75,558,r===0||r===1?C.forest:'#C9CEC5',r===0?2:1);
  text(s,'a-key','A  Ordinary',672,165,226,48,25,{color:C.lilac,bold:true});
  text(s,'b-key','B  View-matched',927,165,305,48,25,{color:C.forest,bold:true});
  const seeds=[['17',86.35,91.09,3],['29',87.01,91.35,2],['43',87.09,91.20,1]];
  console.log('Native table ready; adding paired chart');
  const labelsOff={showValue:false,showSeriesName:false,showCategoryName:false,showLegendKey:false,showPercent:false,showBubbleSize:false,showLeaderLines:false};
  const chart=s.charts.add('scatter',{position:{left:650,top:228,width:582,height:337},hasLegend:false,scatterOptions:{style:'lineWithMarkers'},series:seeds.map(([name,a,b,y])=>({name:'Seed '+name,xValues:[a,b],values:[y,y],line:{fill:'#B5BDB4',width:2},marker:{symbol:'circle',size:11,fill:C.forest},points:[{idx:0,fill:C.lilac,line:{style:'solid',fill:C.lilac,width:1}},{idx:1,fill:C.forest,line:{style:'solid',fill:C.forest,width:1}}],dataLabels:labelsOff,dataLabelOverrides:[{idx:0,text:name,position:'left',showValue:false,showSeriesName:false,showCategoryName:false,showPercent:false,textStyle:{fontSize:22,fill:C.muted}}]})),dataLabels:labelsOff,xAxis:{min:85,max:93,majorUnit:2,title:{text:'Macro recall (%)',textStyle:{fontSize:22,fill:C.muted}},numberFormatCode:'0',textStyle:{fontSize:22,fill:C.muted},line:{fill:'#829184',width:1},majorGridlines:{fill:'#DEE2D9',width:.8}},yAxis:{min:.5,max:3.5,majorUnit:1,visible:true,tickLabelPosition:'none',line:{fill:'none',width:0},majorGridlines:null},chartFill:C.ivory,chartLine:{fill:'none',width:0},plotAreaFill:C.ivory,plotAreaLine:{fill:'none',width:0}});
  console.log('Paired chart ready; applying source font');
  applyPresentationChartFont(chart,{fontFamily:FONTS[1]});
 }
 return {connections};
}
