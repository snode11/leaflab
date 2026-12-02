import {C,text} from './leaflab_template_apply_20261029.mjs';

const PREFIX='LeafLab verified diagram / ';
const VIEW_SCOPE='Training only: KL matches per-view logits to teacher targets. Photographs show inputs, not scores.';
const marker=n=>'LeafLab expert template / LeafLab full template / '+n;
function slide(p,n){return p.slides.items.find(s=>s.toSnapshot().shapes.some(v=>v.name===marker(n)));}
function remove(p,s,predicate){const ids=s.toSnapshot().shapes.filter(predicate).map(v=>v.aid);if(ids.length)p.delete(ids);}
function namedNode(s,id,value,x,y,w,h,{size=26,fill=C.sage}={}){
  const sh=s.shapes.add({geometry:'rect',name:PREFIX+id,position:{left:x,top:y,width:w,height:h},fill,line:{fill:C.green,width:1.4},borderRadius:5});
  sh.text=value;sh.text.style={typeface:'Instrument Sans',fontSize:size,color:C.green,bold:true,alignment:'center',verticalAlignment:'middle',insets:5,autoFit:'none',wrap:'square'};
  return sh;
}
function link(s,a,b,{from='right',to='left',training=false,color=C.green}={}){
  return s.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:{fill:color,width:1.5,style:training?'dashed':'solid'},tail:{type:'triangle',width:'sm',length:'sm'}});
}
function scope(s,message){
  const sh=s.shapes.items.find(v=>v.toSnapshot().name==='LeafLab expert template / scope and source');
  if(sh)sh.text=message;
  else text(s,message,43,657,1173,38,18,{color:C.muted,name:'scope and source'});
}
function moduleGlyph(s,id,x,y,w,h,{short=false}={}){
  const size=Math.min(20,Math.max(16,18*Math.min(w/322,h/131)));
  const a=namedNode(s,id+'/views','10\nviews',x,y+h*(short?.15:.26),w*(short?.34:.23),h*(short?.72:.53),{size:short?14:size,fill:C.paper});
  const b=namedNode(s,id+'/student',short?'Compact':'Compact\nstudent',x+w*(short?.51:.32),y+h*(short?.15:.20),w*(short?.49:.36),h*(short?.72:.65),{size:short?15:size,fill:C.sage});
  link(s,a,b);
  if(!short){const c=namedNode(s,id+'/scores','102\nscores',x+w*.77,y+h*.26,w*.23,h*.53,{size,fill:C.pale});link(s,b,c);}
}
function byText(s,value){return s.shapes.items.find(v=>v.toSnapshot().text===value);}

export async function repairDiagrams({presentation}){
  const proofBefore=presentation.slides.items.map(s=>({notes:s.speakerNotes.text,tables:s.toSnapshot().tables.length,charts:s.toSnapshot().charts.length}));
  if(slide(presentation,6).toSnapshot().shapes.some(v=>v.name===PREFIX+'s6/A/student'))return refineGlyphReadability({presentation});
  for(const n of [6,14,19,33])remove(presentation,slide(presentation,n),v=>/arm-[ABCD]-/u.test(v.name||''));
  moduleGlyph(slide(presentation,6),'s6/A',94,245,338,131);
  moduleGlyph(slide(presentation,6),'s6/B',850,245,338,131);
  scope(slide(presentation,6),'Same model modules and input recipe. Learned weights differ; the teacher is used only during training.');
  moduleGlyph(slide(presentation,14),'s14',86,546,313,102);
  for(const [i,arm] of ['A','B','C','D'].entries())moduleGlyph(slide(presentation,19),'s19/'+arm,366+i*223,228,166,67,{short:true});
  moduleGlyph(slide(presentation,33),'s33',787,259,389,156);

  // The source image on8 feeds preprocessing, rather than floating beside it.
  const s8=slide(presentation,8),resize=byText(s8,'Resize the\nwhole image');
  const imagePort=s8.shapes.add({geometry:'rect',name:PREFIX+'s8/source_pixels',position:{left:52,top:225,width:374,height:374},fill:'none',line:{fill:'none',width:0}});
  link(s8,imagePort,resize);

  // All ten actual encoder outputs have explicit attached paths.
  const s10=slide(presentation,10);
  remove(presentation,s10,v=>!['headline','folio',marker(10)].includes(v.name));
  const inputs=s10.shapes.add({geometry:'rect',name:PREFIX+'s10/inputs',position:{left:48,top:222,width:296,height:398},fill:'none',line:{fill:'none',width:0}});
  const encoder=namedNode(s10,'s10 / encoder','One shared\nencoder',475,328,280,134,{size:38});
  link(s10,inputs,encoder);
  for(let i=0;i<10;i++){
    const v=namedNode(s10,'s10 / feature_'+i,(i?'Detail '+i:'Overview')+' · 576',969,219+i*36,237,28,{size:16,fill:C.paper});
    link(s10,encoder,v);
  }
  text(s10,'10 input views',49,627,380,42,30,{serif:true});
  text(s10,'10 feature vectors, 576-D each',920,610,317,57,26,{serif:true,align:'center'});
  text(s10,'The same MobileNetV3 Small processes every view',310,153,907,54,29,{align:'center'});

  // Actual Compact102 detail path: shared projection splits into two heads.
  // The attention head reads features, not the classifier's score vector.
  const s11=slide(presentation,11);
  remove(presentation,s11,v=>!['headline','folio',marker(11)].includes(v.name));
  text(s11,'Separate class scores and attention weights produce pooled detail logits',43,147,1194,49,27);
  const f=namedNode(s11,'s11 / features','9 × 576\nfeatures',43,320,176,112,{size:25,fill:C.paper});
  const p=namedNode(s11,'s11 / projection','Shared detail\nprojection\n576 → 128',300,320,190,112,{size:22});
  const cl=namedNode(s11,'s11 / classifier','Class-score\nhead',570,220,190,78,{size:24});
  const at=namedNode(s11,'s11 / attention','Attention\nhead',570,461,190,78,{size:24,fill:C.pale});
  const lo=namedNode(s11,'s11 / logits','9 × 102\nraw logits',824,220,170,78,{size:23,fill:C.paper});
  const we=namedNode(s11,'s11 / weights','9 × 102\nweights',824,461,170,78,{size:23,fill:C.pale});
  const po=namedNode(s11,'s11 / pool','Weighted\nsum',1051,323,182,100,{size:27});
  const out=namedNode(s11,'s11 / pooled_logits','102 detail\nlogits',1051,553,182,72,{size:24,fill:C.paper});
  for(const [a,b] of [[f,p],[p,cl],[p,at],[cl,lo],[at,we],[lo,po],[we,po]])link(s11,a,b);
  link(s11,po,out,{from:'bottom',to:'top'});
  text(s11,'Softmax over 9 views,\nseparately for each class',790,545,238,63,18,{align:'center',color:C.muted});
  scope(s11,'Input-dependent attention. Weighted logits are pooled first; branch probabilities come after softmax.');

  // Dashed arrows here mean a training loss, not deployment input injection.
  const s14=slide(presentation,14),s15=slide(presentation,15);
  for(const [s,label] of [[s14,'Training-only KD'],[s15,'Training-only KL']]){
    const connectors=s.shapes.items.filter(v=>v.connector);
    for(const c of connectors){
      const q=c.connector;
      if(s===s14&&s.toSnapshot().shapes.find(v=>v.id===q.fromElementId)?.text!=='Frozen teacher')continue;
      c.line={fill:C.lilac,width:1.5,style:'dashed'};
    }
    const old=byText(s,s===s14?'Guidance':'Global guidance');if(old)old.text=label;
  }
  scope(slide(presentation,16),VIEW_SCOPE);
  scope(slide(presentation,17),'Relative changes use detail-minus-overview logits, followed by temperature scaling and KL.');
  const align=byText(slide(presentation,17),'Align the change');if(align)align.text='KL, temperature 4';
  const permutation=byText(slide(presentation,18),'One schematic permutation');
  if(permutation)permutation.text='Three-pair illustration; actual training permutes all 9 teacher detail deltas';

  const proofAfter=presentation.slides.items.map(s=>({notes:s.speakerNotes.text,tables:s.toSnapshot().tables.length,charts:s.toSnapshot().charts.length}));
  if(JSON.stringify(proofBefore)!==JSON.stringify(proofAfter))throw Error('A diagram repair changed notes or evidence objects');
  return {changed:[6,8,10,11,14,15,16,17,18,19,33],notesAndEvidenceUnchanged:true};
}

export async function refineGlyphReadability({presentation}){
  for(const n of [6,14,19,33]){
    const s=slide(presentation,n),items=s.toSnapshot().shapes.filter(v=>v.name.startsWith(PREFIX+'s'+n+'/'));
    const ids=new Set(items.map(v=>v.id));
    const links=s.shapes.items.filter(v=>v.connector&&(ids.has(v.connector.fromElementId)||ids.has(v.connector.toElementId))).map(v=>v.toSnapshot().aid);
    presentation.delete([...items.map(v=>v.aid),...links]);
  }
  moduleGlyph(slide(presentation,6),'s6/A',94,245,338,131);moduleGlyph(slide(presentation,6),'s6/B',850,245,338,131);
  moduleGlyph(slide(presentation,14),'s14',86,546,313,102);
  for(const [i,arm] of ['A','B','C','D'].entries())moduleGlyph(slide(presentation,19),'s19/'+arm,366+i*223,228,166,67,{short:true});
  moduleGlyph(slide(presentation,33),'s33',787,259,389,156);
  scope(slide(presentation,16),VIEW_SCOPE);
  return {refined:[6,14,16,19,33],noTopologyOrResultChanges:true};
}
