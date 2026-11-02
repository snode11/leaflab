import {candidateClasses,key} from './workshop-model.mjs';
export const IDENTITY=Object.freeze([0,1,2,3,4,5,6,7,8]);
export const SCATTER=Object.freeze([8,3,6,1,4,7,2,5,0]);
export function tileOrder(order){
 if(!Array.isArray(order)||order.length!==9||!order.every(Number.isInteger)||[...order].sort((a,b)=>a-b).some((n,i)=>n!==i))throw new Error('Use each of the nine source tiles exactly once.');
 return [...order];
}
export function swapTiles(order,a,b){
 const next=tileOrder(order);if(![a,b].every(i=>Number.isInteger(i)&&i>=0&&i<9))throw new Error('Choose two actual tile positions.');
 [next[a],next[b]]=[next[b],next[a]];return next;
}
export function tileGeometry(source){
 const {width:w,height:h,sha256}=source?.image||{};
 if(typeof source?.id!=='string'||!/^[a-f0-9]{64}$/.test(sha256||'')||![w,h].every(Number.isSafeInteger)||Math.min(w,h)<96||w*h>20_000_000)throw new Error('Tile Lab needs a verified photograph at least96 ×96 pixels.');
 const tw=Math.floor(w/3),th=Math.floor(h/3);return {tileSize:[tw,th],size:[tw*3,th*3],bounds:[0,0,tw*3,th*3],omitted:[w-tw*3,h-th*3]};
}
export function tilePlan(source,order){
 tileGeometry(source);const positions=tileOrder(order),id=source.id;
 const requests=[{case_id:id,kind:'original',bounds:null},{case_id:id,kind:'control',bounds:null},...[[...IDENTITY],positions].map(order=>({case_id:id,kind:'tiles',bounds:null,order}))];
 return requests.filter((r,i)=>requests.findIndex(v=>key(v)===key(r))===i);
}
export function tileSnapshot(source,order){tileGeometry(source);return {schema:'leaflab.tile-draft.v1',case_id:source.id,source_sha256:source.image.sha256,order:tileOrder(order)};}
export function restoreTiles(saved,source){try{
 if(!saved||Object.keys(saved).sort().join(',')!=='case_id,order,schema,source_sha256'||saved.schema!=='leaflab.tile-draft.v1'||saved.case_id!==source.id||saved.source_sha256!==source.image.sha256)return null;
 tileGeometry(source);return tileOrder(saved.order);
}catch{return null;}}
export async function loadTileControl(source,row,io){
 const geometry=tileGeometry(source);
 if(row?.status!=='completed'||row.request?.kind!=='tiles'||row.request.case_id!==source.id||row.source_sha256!==source.image.sha256||tileOrder(row.request.order).some((n,i)=>n!==i)||!/^[a-f0-9]{32}$/.test(row.id||'')||!/^[a-f0-9]{64}$/.test(row.rgb_sha256||'')||JSON.stringify(row.dimensions)!==JSON.stringify(geometry.size))throw new Error('The exact intact-grid PNG is unavailable.');
 const image=await io.decode('/workshop/inputs/'+row.id);
 if(image.naturalWidth!==geometry.size[0]||image.naturalHeight!==geometry.size[1])throw new Error('The recorded grid dimensions do not match.');
 const rgb=io.rgb(image);
 if(!(rgb instanceof Uint8Array)||rgb.length!==geometry.size[0]*geometry.size[1]*3||await io.hash(rgb)!==row.rgb_sha256)throw new Error('The displayed grid pixels do not match the native RGB hash. No substitute was used.');
 return image;
}
export function tileComparison(row,control,tracked){
 if(!Number.isInteger(tracked)||tracked<0||tracked>101)throw new Error('Choose one named flower class.');
 if(row?.status!=='completed'||control?.status!=='completed'||row.request?.kind!=='tiles'||control.request?.kind!=='tiles'||tileOrder(control.request.order).some((n,i)=>n!==i)||row.request.case_id!==control.request.case_id||!/^[a-f0-9]{64}$/.test(row.source_sha256||'')||row.source_sha256!==control.source_sha256||JSON.stringify(row.dimensions)!==JSON.stringify(control.dimensions))throw new Error('An exact intact-grid control for this source is required.');
 tileOrder(row.request.order);candidateClasses(row,null);candidateClasses(control,null);
 return Object.fromEntries(['A','B'].map(arm=>{
  const model=row.result.models[arm],base=control.result.models[arm],p=model.prediction,b=base.prediction;
  if(!/^[a-f0-9]{64}$/.test(model.model?.checkpoint_sha256||'')||model.model.checkpoint_sha256!==base.model?.checkpoint_sha256||!Number.isInteger(p.class_id)||p.class_id<0||p.class_id>101||p.probabilities[p.class_id]!==Math.max(...p.probabilities))throw new Error('Matching complete native outputs are required.');
  return [arm,{winner:p.class_id,score:p.probabilities[p.class_id],tracked:p.probabilities[tracked],baseline:b.probabilities[tracked],delta:100*(p.probabilities[tracked]-b.probabilities[tracked])}];
 }));
}
