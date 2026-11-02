// Source selection and browser decoding only. No model-request dependency.
const requireValue=(ok,message)=>{if(!ok)throw new Error(message);};
const maxBytes=8*1024*1024;
const validDimensions=(w,h)=>Number.isInteger(w)&&Number.isInteger(h)&&w>=32&&h>=32&&w*h<=20_000_000;

export function libraryItems(value,names){
 requireValue(value?.schema==='leaflab.workshop-library.v1'&&names?.length===102&&JSON.stringify(value.class_names)===JSON.stringify(names),'The photo library does not match these 102 classes.');
 requireValue(Array.isArray(value.items)&&value.items.length===204,'The complete 204-photo library is unavailable.');
 const counts=Array(102).fill(0),seen=new Set();
 return value.items.map(item=>{
  requireValue(/^flower-reference-\d+$/.test(item.id)&&!seen.has(item.id)&&Number.isInteger(item.class_id)&&item.class_id>=0&&item.class_id<102&&item.display_name===names[item.class_id]&&item.split==='train'&&item.image_url==='/api/demo/field-guide/images/'+item.id,'A library photograph failed its identity or training-split check.');
  seen.add(item.id);counts[item.class_id]++;
  requireValue(counts[item.class_id]<=2,'The library must contain two training photographs per class.');
  return {id:item.id,class_id:item.class_id,display_name:item.display_name,image_url:item.image_url,split:item.split,credit:item.credit};
 });
}
export function searchLibrary(items,query){
 const text=String(query??'').trim().toLowerCase();
 return items.filter(item=>!text||`${item.display_name} ${item.id}`.toLowerCase().includes(text));
}
export function surprisePhoto(items,random=Math.random){
 requireValue(items.length===204,'Surprise me requires the full 204-photo library.');
 const value=random();requireValue(Number.isFinite(value)&&value>=0&&value<1,'Random selection is unavailable.');
 return items[Math.floor(value*items.length)];
}
export function sourceURL(source){
 const url=source?.image?.url;
 if(source?.origin?.kind==='reviewed'&&typeof url==='string'&&/^assets\/[A-Za-z0-9_./-]+$/.test(url)&&!url.split('/').includes('..'))return '/presenter/'+url;
 requireValue(url==='/workshop/source-images/'+source?.id,'A safe same-source image route is required.');
 return url;
}
export function checkedSource(value,names){
 requireValue(value&&/^[A-Za-z0-9_-]{1,120}$/.test(value.id),'Source identity is unavailable.');
 const source={...value,title:value.title|| (value.imageId!==undefined?`Photograph ${value.imageId}`:value.id),origin:value.origin||{kind:'reviewed',split:null,scope:'Previously reviewed example'}};
 requireValue(['reviewed','training_reference','upload'].includes(source.origin.kind)&&typeof source.title==='string','Source origin and title are required.');
 const image=source.image;
 requireValue(image&&/^[a-f0-9]{64}$/.test(image.sha256)&&['image/jpeg','image/png'].includes(image.mime)&&validDimensions(image.width,image.height),'Source hash, MIME and oriented dimensions are required.');
 requireValue(image.bytes===undefined&&source.origin.kind==='reviewed'||Number.isInteger(image.bytes)&&image.bytes>0&&image.bytes<=maxBytes,'Declared source bytes exceed the 8 MiB limit.');
 sourceURL(source);
 if(source.reference!==null){
  const ref=source.reference;
  requireValue(ref&&Number.isInteger(ref.class_id)&&ref.class_id>=0&&ref.class_id<102&&ref.display_name===names?.[ref.class_id],'The whole-photo reference label does not match this vocabulary.');
 }
 requireValue(source.origin.kind!=='upload'||source.reference===null,'An uploaded photograph must keep its reference label unknown.');
 requireValue(source.origin.kind!=='training_reference'||source.origin.split==='train'&&source.reference!==null,'A library source must retain its training-reference provenance.');
 return source;
}
export function referenceText(source){
 if(!source?.reference)return 'Reference label unknown. Flowers model: forced choice among 102 flower classes, even for unrelated images; scores uncalibrated.';
 return `${source.origin?.kind==='training_reference'?'Training':'Whole-photo'} reference: ${source.reference.display_name} · not verified crop truth.`;
}
export function sourceLabel(source){
 const id=source.origin?.kind==='upload'?source.id.replace(/^upload-/,'').slice(0,12):source.id;
 return `${source.title} · ${id}`;
}
export function mergeSource(sources,incoming){
 const existing=sources.find(source=>source.id===incoming.id);
 if(!existing)return [...sources,incoming];
 const imageFields=['url','sha256','mime','bytes','width','height'];
 requireValue(imageFields.every(field=>existing.image[field]===incoming.image[field])&&existing.origin.kind===incoming.origin.kind&&existing.reference?.class_id===incoming.reference?.class_id,'This source identity or reference label changed. Previous results have not been reassigned.');
 return sources;
}
async function decodePhoto(bytes,mime){
 const url=URL.createObjectURL(new Blob([bytes],{type:mime}));
 try{const image=new Image();image.src=url;await image.decode();return {url,width:image.naturalWidth,height:image.naturalHeight,dispose:()=>URL.revokeObjectURL(url)};}
 catch{URL.revokeObjectURL(url);throw new Error('The source photograph could not be decoded.');}
}
export async function loadSourcePhoto(value,names,{fetcher=fetch,decode=decodePhoto}={}){
 const source=checkedSource(value,names),response=await fetcher(sourceURL(source),{credentials:'same-origin'});
 requireValue(response.ok,'The source photograph could not be read. No new result is available.');
 const bytes=new Uint8Array(await response.arrayBuffer());
 requireValue(bytes.length>0&&bytes.length<=maxBytes&&(source.image.bytes===undefined||bytes.length===source.image.bytes),'The source byte size does not match.');
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
 requireValue(hash===source.image.sha256,'The source photograph hash does not match.');
 const decoded=await decode(bytes,source.image.mime);
 if(decoded.width!==source.image.width||decoded.height!==source.image.height){decoded.dispose();throw new Error('The decoded source dimensions do not match.');}
 return {...decoded,sha256:hash,source:sourceURL(source)};
}
export async function uploadPayload(file,{decode=decodePhoto}={}){
 requireValue(file&&['image/jpeg','image/png'].includes(file.type),'Choose one JPEG or PNG photograph.');
 requireValue(file.size>0&&file.size<=maxBytes,'Your photo must be no larger than 8 MiB.');
 const bytes=new Uint8Array(await file.arrayBuffer());requireValue(bytes.length===file.size,'The local file byte size changed.');
 const image=await decode(bytes,file.type);
 try{requireValue(validDimensions(image.width,image.height),'Upload dimensions must be at least 32 × 32 and at most 20 million pixels.');}finally{image.dispose();}
 let binary='';for(let offset=0;offset<bytes.length;offset+=16384)binary+=String.fromCharCode(...bytes.subarray(offset,offset+16384));
 return {display_name:String(file.name||'Your photograph').slice(0,120),data_base64:btoa(binary)};
}
export function recordSource(row,sources){
 return sources.find(s=>s.id===row?.request?.case_id&&s.image.sha256===row.source_sha256)||null;
}
export function resultContext(row,caseId,bounds){
 if(!row)return {kind:'empty',text:'Draft source · no completed model response yet.'};
 if(row.request.case_id!==caseId)return {kind:'previous-source',text:'Previous-source result · not an answer for the image now selected.'};
 if(['queued','running','admission_uncertain'].includes(row.status))return {kind:'running',text:'This exact input is awaiting its model response.'};
 if(row.status!=='completed')return {kind:'failed',text:'This trial did not complete. No prediction is substituted.'};
 if(row.request.bounds&&JSON.stringify(row.request.bounds)!==JSON.stringify(bounds))return {kind:'previous-draft',text:'Completed input · not a response for the new draft bounds.'};
 return {kind:'completed',text:'Completed recorded input · drawing or viewing does not run it again.'};
}
