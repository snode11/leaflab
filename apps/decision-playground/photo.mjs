// Browser-only decoding of one hash-bound source photograph, never model work.
const check=(ok,message)=>{if(!ok)throw new Error(message);};
async function decodePhoto(bytes,mime){
 const url=URL.createObjectURL(new Blob([bytes],{type:mime}));
 try{
  const image=new Image();image.src=url;await image.decode();
  return {url,width:image.naturalWidth,height:image.naturalHeight,dispose:()=>URL.revokeObjectURL(url)};
 }catch(error){URL.revokeObjectURL(url);throw new Error('The source photograph could not be decoded.');}
}
export async function loadBoundPhoto(meta,{fetcher=fetch,decode=decodePhoto}={}){
 check(meta&&/^assets\/[A-Za-z0-9_./-]+$/.test(meta.url)&&!meta.url.split('/').includes('..'),'A declared photograph asset is required');
 check(/^[a-f0-9]{64}$/.test(meta.sha256)&&['image/jpeg','image/png'].includes(meta.mime),'Photograph hash and MIME are required');
 check(Number.isInteger(meta.width)&&Number.isInteger(meta.height)&&meta.width>0&&meta.height>0,'Declared photograph dimensions are required');
 const source='/presenter/'+meta.url,response=await fetcher(source,{credentials:'same-origin'});
 check(response.ok,'The source photograph could not be read. No result is shown.');
 const bytes=new Uint8Array(await response.arrayBuffer());
 check(bytes.length>0&&bytes.length<=8*1024*1024,'The source photograph is empty or oversized.');
 const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
 check(actual===meta.sha256,'The source photograph hash does not match.');
 const image=await decode(bytes,meta.mime);
 if(image.width!==meta.width||image.height!==meta.height){image.dispose();throw new Error('The decoded photograph dimensions do not match.');}
 return {...image,source,sha256:actual};
}
