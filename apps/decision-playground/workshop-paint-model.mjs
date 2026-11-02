import {clamp} from './workshop-model.mjs';

export const GRID=256;
export const paintKinds=['paint_keep','paint_hide'];
function checked(mask){if(!(mask instanceof Uint8Array)||mask.length!==GRID*GRID||mask.some(v=>v!==0&&v!==1))throw new Error('A binary256×256 manual selection is required.');return mask;}
export const emptyMask=()=>new Uint8Array(GRID*GRID);
export function encodeMask(mask){
 checked(mask);const packed=new Uint8Array(GRID*GRID/8);
 for(let i=0;i<mask.length;i++)if(mask[i])packed[i>>3]|=1<<(7-i%8);
 return btoa(String.fromCharCode(...packed));
}
export function decodeMask(value){
 if(typeof value!=='string'||value.length!==10924||!/^[A-Za-z0-9+/]+=$/.test(value))throw new Error('The saved manual selection is invalid.');
 let bytes;try{bytes=atob(value);}catch{throw new Error('The saved manual selection is invalid.');}
 if(bytes.length!==8192||btoa(bytes)!==value)throw new Error('The saved manual selection is not canonical.');
 const mask=emptyMask();for(let i=0;i<mask.length;i++)mask[i]=(bytes.charCodeAt(i>>3)>>(7-i%8))&1;return mask;
}
export function stroke(mask,from,to,radius,value=true,aspect=1){
 checked(mask);
 if(!Array.isArray(from)||!Array.isArray(to)||from.length!==2||to.length!==2||![...from,...to,radius,aspect].every(Number.isFinite)||radius<=0||radius>128||aspect<=0||typeof value!=='boolean')throw new Error('A finite brush position and size are required.');
 const a=from.map(v=>clamp(v,0,256)),b=to.map(v=>clamp(v,0,256)),next=mask.slice();
 const dx=b[0]-a[0],dy=(b[1]-a[1])/aspect,length=dx*dx+dy*dy;
 const left=clamp(Math.floor(Math.min(a[0],b[0])-radius),0,255),right=clamp(Math.ceil(Math.max(a[0],b[0])+radius),0,255);
 const top=clamp(Math.floor(Math.min(a[1],b[1])-radius*aspect),0,255),bottom=clamp(Math.ceil(Math.max(a[1],b[1])+radius*aspect),0,255);
 for(let y=top;y<=bottom;y++)for(let x=left;x<=right;x++){
  const px=x+.5-a[0],py=(y+.5-a[1])/aspect,t=length?clamp((px*dx+py*dy)/length,0,1):0;
  if((px-t*dx)**2+(py-t*dy)**2<=radius*radius)next[y*GRID+x]=Number(value);
 }
 return next;
}
export function coverage(mask,width,height){
 checked(mask);if(![width,height].every(v=>Number.isInteger(v)&&v>0)||width*height>20_000_000)throw new Error('Bounded source dimensions are required.');
 const xs=new Uint32Array(GRID),ys=new Uint32Array(GRID);
 for(let x=0;x<width;x++)xs[Math.min(255,Math.floor((x+.5)*GRID/width))]++;
 for(let y=0;y<height;y++)ys[Math.min(255,Math.floor((y+.5)*GRID/height))]++;
 let selected=0;for(let y=0;y<GRID;y++)for(let x=0;x<GRID;x++)if(mask[y*GRID+x])selected+=xs[x]*ys[y];
 return {selected,total:width*height};
}
function sourceCheck(source){
 if(typeof source?.id!=='string'||!/^[a-zA-Z0-9_-]+$/.test(source.id)||!/^\w{64}$/.test(source?.image?.sha256||'')||!/^[a-f0-9]{64}$/.test(source.image.sha256))throw new Error('An exact registered photograph is required.');
 if(![source.image.width,source.image.height].every(v=>Number.isInteger(v)&&v>0)||source.image.width*source.image.height>20_000_000)throw new Error('Source dimensions are unavailable.');
}
export function paintPlan(source,mask,kind){
 sourceCheck(source);if(!paintKinds.includes(kind))throw new Error('Choose Keep painted or Hide painted.');
 const {selected,total}=coverage(mask,source.image.width,source.image.height);
 if(!(selected>0&&selected<total))throw new Error('Paint a part of the photograph before testing.');
 return [{case_id:source.id,kind:'original',bounds:null},{case_id:source.id,kind:'control',bounds:null},
  {case_id:source.id,kind,bounds:null,mask:encodeMask(mask)}];
}
export function paintSnapshot(source,mask,kind,brush){
 sourceCheck(source);if(!paintKinds.includes(kind)||!Number.isFinite(brush)||brush<8||brush>96)throw new Error('Invalid paint controls.');
 return {schema:'leaflab.paint-draft.v1',case_id:source.id,source_sha256:source.image.sha256,mask:encodeMask(mask),kind,brush};
}
export function restorePaint(saved,source){
 try{
  if(!saved||Object.keys(saved).sort().join(',')!=='brush,case_id,kind,mask,schema,source_sha256'||saved.schema!=='leaflab.paint-draft.v1'||saved.case_id!==source.id||saved.source_sha256!==source.image.sha256)return null;
  const mask=decodeMask(saved.mask);paintSnapshot(source,mask,saved.kind,saved.brush);return {mask,kind:saved.kind,brush:saved.brush};
 }catch{return null;}
}
