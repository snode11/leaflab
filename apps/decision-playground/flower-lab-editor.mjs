import {clamp,rectangle,move,sweep} from './workshop-model.mjs';
import {stroke,emptyMask,GRID} from './workshop-paint-model.mjs';
import {createProtocol} from './workshop-protocols.mjs';
import {tileGeometry,swapTiles} from './workshop-tiles-model.mjs';
import {experimentSteps} from './flower-lab-model.mjs';
export const modelDraft=draft=>Object.fromEntries(['mode','bounds','mask','paintMode','stress','focus','order'].filter(k=>draft[k]!==undefined).map(k=>[k,draft[k]]));
export const tileAt=(p,source)=>{const ratios=source?[source.image.width/Math.floor(source.image.width/3),source.image.height/Math.floor(source.image.height/3)]:[3,3];return Math.min(2,Math.floor(clamp(p[1],0,1)*ratios[1]))*3+Math.min(2,Math.floor(clamp(p[0],0,1)*ratios[0]));};
export const scanAt=(p,source)=>{const axis=(value,size)=>value*size>=Math.floor(2*size/3)?2:value*size>=Math.floor(size/3)?1:0;return axis(p[1],source.image.height)*3+axis(p[0],source.image.width);};
export const canvasPoint=(event,rect)=>[clamp((event.clientX-rect.left)/rect.width,0,1),clamp((event.clientY-rect.top)/rect.height,0,1)];
export function fitPhoto(width,height,availableWidth,availableHeight){
 const scale=Math.max(0,Math.min(availableWidth/width,availableHeight/height));
 return {width:width*scale,height:height*scale};
}
export function editBounds(bounds,key,resize,w,h){
 const dx=key==='ArrowLeft'?-8:key==='ArrowRight'?8:0,dy=key==='ArrowUp'?-8:key==='ArrowDown'?8:0;
 return resize?[bounds[0],bounds[1],clamp(bounds[2]+dx,bounds[0]+32,w),clamp(bounds[3]+dy,bounds[1]+32,h)]:move(bounds,dx,dy,w,h);
}
export function maskPixels(pixels,w,h,mask,kind){
 const result=new Uint8ClampedArray(pixels);
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const selected=mask[Math.min(255,Math.floor((y+.5)*256/h))*256+Math.min(255,Math.floor((x+.5)*256/w))];
  if(kind==='keep'?!selected:selected){const i=(y*w+x)*4;result[i]=result[i+1]=result[i+2]=128;result[i+3]=255;}
 }
 return result;
}

export function createEditor({canvas,image,cropBox,preview,stageLabel,getDraft,getSource,locked,onChange,onGesture}){
 const context=canvas.getContext('2d'),small=preview.getContext('2d'),scratch=document.createElement('canvas'),ctx=scratch.getContext('2d',{willReadFrequently:true});
 let gesture=null,last=null,brush=[128,128],undo=[],redo=[];
 const frame=canvas.parentElement,stage=frame.parentElement;
 function fit(){if(!image.naturalWidth)return;const size=fitPhoto(image.naturalWidth,image.naturalHeight,stage.clientWidth,stage.clientHeight);frame.style.width=size.width+'px';frame.style.height=size.height+'px';}
 const observer=new ResizeObserver(fit);observer.observe(stage);
 const saveUndo=()=>{undo.push(structuredClone(getDraft()));if(undo.length>16)undo.shift();redo=[];};
 function drawTiles(target,draft){
  const {tileSize:[tw,th]}=tileGeometry(getSource());
  draft.order.forEach((from,to)=>target.drawImage(image,(from%3)*tw,Math.floor(from/3)*th,tw,th,(to%3)*tw,Math.floor(to/3)*th,tw,th));
 }
 function coverWindow(target,b,kind,w,h){
  target.fillStyle='rgb(128,128,128)';
  if(kind==='keep'){target.fillRect(0,0,w,h);target.drawImage(image,b[0],b[1],b[2]-b[0],b[3]-b[1],b[0],b[1],b[2]-b[0],b[3]-b[1]);}
  else target.fillRect(b[0],b[1],b[2]-b[0],b[3]-b[1]);
 }
 function previewInput(draft){
  if(!image.naturalWidth)return;
  const w=image.naturalWidth,h=image.naturalHeight,b=draft.mode==='zoom'?createProtocol('zoom',getSource(),{focus:draft.focus}).steps.at(-1).bounds:draft.bounds,isCrop=['crop','zoom'].includes(draft.mode)||draft.mode==='stress'&&draft.stress==='sweep';
  scratch.width=isCrop?b[2]-b[0]:w;scratch.height=isCrop?b[3]-b[1]:h;
  if(draft.mode==='tiles'){const size=tileGeometry(getSource()).size;scratch.width=size[0];scratch.height=size[1];}
  ctx.filter=draft.mode==='stress'&&draft.stress==='blur'?'blur(4px)':'none';
  if(draft.mode==='tiles')drawTiles(ctx,draft);
  else if(isCrop)ctx.drawImage(image,...b.slice(0,2),b[2]-b[0],b[3]-b[1],0,0,scratch.width,scratch.height);else ctx.drawImage(image,0,0);
  ctx.filter='none';
  if(draft.mode==='duel')coverWindow(ctx,b,draft.windowView||'keep',w,h);
  if(draft.mode==='scan'){const slot=createProtocol('scan',getSource()).steps[draft.scanIndex||0];coverWindow(ctx,slot.bounds,'cover',w,h);}
  if(draft.mode==='paint'){const data=ctx.getImageData(0,0,w,h);data.data.set(maskPixels(data.data,w,h,draft.mask,draft.paintMode));ctx.putImageData(data,0,0);}
  if(draft.mode==='stress'&&draft.stress==='grayscale'){const data=ctx.getImageData(0,0,w,h);for(let i=0;i<data.data.length;i+=4){const v=Math.round(.299*data.data[i]+.587*data.data[i+1]+.114*data.data[i+2]);data.data[i]=data.data[i+1]=data.data[i+2]=v;}ctx.putImageData(data,0,0);}
  small.clearRect(0,0,preview.width,preview.height);small.fillStyle='#e6ebee';small.fillRect(0,0,preview.width,preview.height);
  const ratio=Math.min(preview.width/scratch.width,preview.height/scratch.height),pw=scratch.width*ratio,ph=scratch.height*ratio;
  small.drawImage(scratch,(preview.width-pw)/2,(preview.height-ph)/2,pw,ph);
 }
 function render(){
  const source=getSource(),draft=getDraft();if(!source||!image.naturalWidth)return;fit();
  const {width:w,height:h}=source.image;if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}context.clearRect(0,0,w,h);cropBox.style.display='none';
  if(['crop','duel'].includes(draft.mode)||draft.mode==='stress'&&draft.stress==='sweep'){
   if(draft.mode==='duel'){previewInput(draft);context.drawImage(scratch,0,0);}
   const [x,y,x2,y2]=draft.bounds;Object.assign(cropBox.style,{display:'block',left:x/w*100+'%',top:y/h*100+'%',width:(x2-x)/w*100+'%',height:(y2-y)/h*100+'%'});
   const isSweep=draft.mode==='stress';
   cropBox.querySelector('span').textContent=isSweep?'1 · Middle window':'Draft crop';
   if(isSweep){context.save();context.lineWidth=Math.max(2,w/220);context.setLineDash([8,5]);context.strokeStyle='#a8d8ff';context.font=`600 ${Math.max(17,w/32)}px sans-serif`;
    sweep(draft.bounds,w,h).forEach((bounds,i)=>{if(!i)return;const [left,top,right,bottom]=bounds;context.strokeRect(left,top,right-left,bottom-top);context.fillStyle='#132635';context.fillRect(left+2,top+2,w/21,w/21);context.fillStyle='white';context.fillText(String(i+1),left+5,top+w/25);});context.restore();}
   stageLabel.textContent=draft.mode==='duel'?`DRAFT · ${draft.windowView==='cover'?'REMOVE':'KEEP'} THIS WINDOW`:isSweep?'DRAFT · NUMBERED CROP POSITIONS':'DRAFT · DRAG TO CROP';
  }else if(['scan','zoom','tiles'].includes(draft.mode)){
   context.save();context.lineWidth=Math.max(2,w/250);context.font=`600 ${Math.max(16,w/35)}px sans-serif`;
   if(draft.mode==='tiles'){
    context.fillStyle='rgb(128,128,128)';context.fillRect(0,0,w,h);drawTiles(context,draft);
    const {tileSize:[tw,th]}=tileGeometry(source);
    draft.order.forEach((tile,i)=>{const x=i%3*tw,y=Math.floor(i/3)*th;context.strokeStyle=draft.tileSelected===i?'#a6d7ff':'#ffffffcc';context.lineWidth=draft.tileSelected===i?6:2;context.strokeRect(x+2,y+2,tw-4,th-4);context.fillStyle='#132635dd';context.fillRect(x+8,y+th-35,30,26);context.fillStyle='white';context.fillText(String(tile+1),x+14,y+th-15);});
    stageLabel.textContent=draft.tileSelected==null?'DRAFT · DRAG TWO TILES TO SWAP':`TILE ${draft.order[draft.tileSelected]+1} PICKED · CHOOSE A DESTINATION`;
   }else{
    const steps=experimentSteps(source,{mode:draft.mode,focus:draft.focus});
    steps.forEach((step,i)=>{const [x,y,x2,y2]=step.bounds;context.strokeStyle='#ffffffdd';context.strokeRect(x+1,y+1,x2-x-2,y2-y-2);if(draft.mode==='scan'&&i===(draft.scanIndex||0)){context.fillStyle='#b5a1c655';context.fillRect(x,y,x2-x,y2-y);}context.fillStyle='#214c3ddf';const label=draft.mode==='scan'?String(i+1):step.shortLabel;context.fillRect(x+4,y2-32,draft.mode==='scan'?30:label.length>4?125:60,25);context.fillStyle='white';context.fillText(label,x+9,y2-13);});
    if(draft.mode==='zoom'){const [x,y]=draft.focus;context.strokeStyle='#b7ddff';context.beginPath();context.moveTo(x*w-15,y*h);context.lineTo(x*w+15,y*h);context.moveTo(x*w,y*h-15);context.lineTo(x*w,y*h+15);context.stroke();}
    stageLabel.textContent=draft.mode==='scan'?`NINE REGION TEST · PREVIEW ${1+(draft.scanIndex||0)} · NOT A HEATMAP`:`DRAFT · ${steps.length} SCALES AROUND YOUR FOCUS`;
   }context.restore();
  }else if(draft.mode==='paint'){
   // A visible manual drawing guide, never described as submitted pixels.
   const maskCanvas=document.createElement('canvas');maskCanvas.width=maskCanvas.height=GRID;const m=maskCanvas.getContext('2d'),data=m.createImageData(GRID,GRID);
   for(let i=0;i<draft.mask.length;i++)if(draft.mask[i]){data.data.set([80,165,255,105],i*4);}m.putImageData(data,0,0);context.imageSmoothingEnabled=false;context.drawImage(maskCanvas,0,0,w,h);context.imageSmoothingEnabled=true;
   stageLabel.textContent='MANUAL PAINT GUIDE · INPUT PREVIEW BELOW';
  }else if(draft.mode==='stress'){
   previewInput(draft);context.drawImage(scratch,0,0,w,h);stageLabel.textContent=draft.stress==='blur'?'BLUR PREVIEW · NATIVE RADIUS 4 PX':'BLACK-AND-WHITE DRAFT';
  }else stageLabel.textContent='WHOLE PHOTOGRAPH · ORIGINAL PIXELS';
  previewInput(draft);
 }
 function paint(point){const d=getDraft(),source=getSource(),to=point.map(p=>p*GRID);d.mask=stroke(d.mask,last||to,to,d.brush||16,!d.erase,source.image.width/source.image.height);last=to;brush=to;}
 canvas.addEventListener('pointerdown',event=>{
  if(locked()||!getSource()||getDraft().mode==='original')return;event.preventDefault();canvas.focus();const draft=getDraft(),source=getSource(),p=canvasPoint(event,canvas.getBoundingClientRect());
  if(draft.mode==='stress'&&draft.stress!=='sweep')return;saveUndo();canvas.setPointerCapture(event.pointerId);onGesture(true);
  if(draft.mode==='tiles'){gesture={type:'tiles',from:tileAt(p,source)};}
  else if(draft.mode==='scan'){gesture={type:'scan'};draft.scanIndex=scanAt(p,source);}
  else if(draft.mode==='zoom'){gesture={type:'zoom'};draft.focus=p;}
  else if(draft.mode==='paint'){gesture={type:'paint'};paint(p);}
  else{const b=draft.bounds,x=p[0]*source.image.width,y=p[1]*source.image.height,edge=12*source.image.width/canvas.clientWidth;const type=Math.abs(x-b[2])<edge&&Math.abs(y-b[3])<edge?'resize':x>b[0]&&x<b[2]&&y>b[1]&&y<b[3]?'move':'draw';gesture={type,start:p,bounds:[...b]};if(type==='draw')draft.bounds=rectangle(p,p,source.image.width,source.image.height);}
  render();onChange(false);
 });
 canvas.addEventListener('pointermove',event=>{
  if(!gesture||locked())return;const p=canvasPoint(event,canvas.getBoundingClientRect()),draft=getDraft(),{width:w,height:h}=getSource().image;
  if(gesture.type==='tiles')draft.tileHover=tileAt(p,getSource());
  else if(gesture.type==='scan')draft.scanIndex=scanAt(p,getSource());
  else if(gesture.type==='zoom')draft.focus=p;
  else if(gesture.type==='paint')paint(p);
  else if(gesture.type==='draw')draft.bounds=rectangle(gesture.start,p,w,h);
  else if(gesture.type==='move')draft.bounds=move(gesture.bounds,Math.round((p[0]-gesture.start[0])*w),Math.round((p[1]-gesture.start[1])*h),w,h);
  else draft.bounds=[gesture.bounds[0],gesture.bounds[1],clamp(Math.round(p[0]*w),gesture.bounds[0]+32,w),clamp(Math.round(p[1]*h),gesture.bounds[1]+32,h)];
  render();onChange(false);
 });
 function finish(event){if(!gesture)return;
  if(gesture.type==='tiles'&&event?.type!=='pointercancel'&&Number.isFinite(event?.clientX)&&!locked()){
   const d=getDraft(),to=tileAt(canvasPoint(event,canvas.getBoundingClientRect()),getSource()),from=gesture.from;
   if(from!==to){d.order=swapTiles(d.order,from,to);d.tileSelected=null;}
   else if(d.tileSelected!=null&&d.tileSelected!==to){d.order=swapTiles(d.order,d.tileSelected,to);d.tileSelected=null;}
   else d.tileSelected=d.tileSelected===to?null:to;
  }gesture=null;last=null;render();onGesture(false);onChange(true);}
 canvas.addEventListener('pointerup',finish);canvas.addEventListener('pointercancel',finish);canvas.addEventListener('lostpointercapture',finish);
 canvas.addEventListener('keydown',event=>{
  if(locked()||!getSource())return;const d=getDraft(),source=getSource();
  if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='z'){event.preventDefault();undoEdit();return;}
  if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown',' '].includes(event.key))return;
  if(d.mode==='paint'){event.preventDefault();if(event.key===' '){saveUndo();last=null;paint(brush.map(n=>n/GRID));last=null;}else{brush=[clamp(brush[0]+(event.key==='ArrowLeft'?-8:event.key==='ArrowRight'?8:0),0,255),clamp(brush[1]+(event.key==='ArrowUp'?-8:event.key==='ArrowDown'?8:0),0,255)];}render();context.strokeStyle='#fff';context.lineWidth=2;context.beginPath();context.ellipse(brush[0]/GRID*source.image.width,brush[1]/GRID*source.image.height,(d.brush||16)/GRID*source.image.width,(d.brush||16)/GRID*source.image.width,0,0,2*Math.PI);context.stroke();onChange(true);}
  else if(d.mode==='zoom'){event.preventDefault();saveUndo();d.focus=[clamp(d.focus[0]+(event.key==='ArrowLeft'?-8:event.key==='ArrowRight'?8:0)/source.image.width,0,1),clamp(d.focus[1]+(event.key==='ArrowUp'?-8:event.key==='ArrowDown'?8:0)/source.image.height,0,1)];render();onChange(true);}
  else if(['tiles','scan'].includes(d.mode)){event.preventDefault();const name=d.mode==='scan'?'scanIndex':'tileHover',index=d[name]||0;
   if(event.key===' '&&d.mode==='tiles'){saveUndo();if(d.tileSelected!=null){d.order=swapTiles(d.order,d.tileSelected,index);d.tileSelected=null;}else d.tileSelected=index;}
   else d[name]=clamp(index+(event.key==='ArrowLeft'?-1:event.key==='ArrowRight'?1:event.key==='ArrowUp'?-3:event.key==='ArrowDown'?3:0),0,8);
   render();if(d.mode==='tiles'){const {tileSize:[tw,th]}=tileGeometry(source),i=d.tileHover||0;context.strokeStyle='#a6d7ff';context.lineWidth=5;context.strokeRect((i%3)*tw+5,Math.floor(i/3)*th+5,tw-10,th-10);}onChange(true);
  }else if(['crop','duel'].includes(d.mode)||d.mode==='stress'&&d.stress==='sweep'){if(event.key===' ')return;event.preventDefault();saveUndo();d.bounds=editBounds(d.bounds,event.key,event.shiftKey,source.image.width,source.image.height);render();onChange(true);}
 });
 function undoEdit(){if(!undo.length||locked())return;const previous=undo.pop();redo.push(structuredClone(getDraft()));Object.assign(getDraft(),previous);render();onChange(true);}
 return {render,undo:undoEdit,edit(change){if(locked())return;saveUndo();change(getDraft());render();onChange(true);},resetHistory:()=>{undo=[];redo=[];},clearPaint(){if(locked())return;saveUndo();getDraft().mask=emptyMask();render();onChange(true);},canUndo:()=>undo.length>0};
}
