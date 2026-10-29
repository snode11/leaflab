/* Oriented source-pixel coordinates only. No bitmap edit or prediction. */
const requireThat=(ok,message='Use finite oriented image bounds at least32 by32 pixels.')=>{if(!ok)throw new Error(message);};
function dimensions(width,height){requireThat(Number.isSafeInteger(width)&&width>0&&Number.isSafeInteger(height)&&height>0&&width*height<=20_000_000);}
const clamp=(value,min,max)=>Math.max(min,Math.min(max,value));
export function containedImageRect(box,width,height){
 dimensions(width,height);requireThat(box&&[box.left,box.top,box.width,box.height].every(Number.isFinite)&&box.width>0&&box.height>0);
 const scale=Math.min(box.width/width,box.height/height),w=width*scale,h=height*scale;
 return {left:box.left+(box.width-w)/2,top:box.top+(box.height-h)/2,width:w,height:h};
}
export function pixelPoint(clientX,clientY,box,width,height){
 requireThat(Number.isFinite(clientX)&&Number.isFinite(clientY));const rect=containedImageRect(box,width,height);
 return {x:clamp((clientX-rect.left)/rect.width*width,0,width),y:clamp((clientY-rect.top)/rect.height*height,0,height)};
}
export function requireCrop(region,width,height){
 dimensions(width,height);requireThat(Array.isArray(region)&&region.length===4&&region.every(Number.isSafeInteger));
 const [left,top,right,bottom]=region;requireThat(left>=0&&top>=0&&right<=width&&bottom<=height&&right-left>=32&&bottom-top>=32);
 return [...region];
}
export function regionFromDrag(start,end,width,height){
 dimensions(width,height);requireThat(start&&end&&[start.x,start.y,end.x,end.y].every(Number.isFinite));
 const region=[Math.floor(clamp(Math.min(start.x,end.x),0,width)),Math.floor(clamp(Math.min(start.y,end.y),0,height)),Math.ceil(clamp(Math.max(start.x,end.x),0,width)),Math.ceil(clamp(Math.max(start.y,end.y),0,height))];
 return region[2]-region[0]>=32&&region[3]-region[1]>=32?region:null;
}
export function moveRegion(region,dx,dy,width,height){
 const [left,top,right,bottom]=requireCrop(region,width,height);requireThat(Number.isFinite(dx)&&Number.isFinite(dy));
 const w=right-left,h=bottom-top,x=clamp(left+Math.round(dx),0,width-w),y=clamp(top+Math.round(dy),0,height-h);
 return [x,y,x+w,y+h];
}
export function resizeRegion(region,dx,dy,width,height){
 const [left,top,right,bottom]=requireCrop(region,width,height);requireThat(Number.isFinite(dx)&&Number.isFinite(dy));
 return [left,top,clamp(right+Math.round(dx),left+32,width),clamp(bottom+Math.round(dy),top+32,height)];
}
