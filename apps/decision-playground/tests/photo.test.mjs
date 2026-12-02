import test from 'node:test';
import assert from 'node:assert/strict';
import * as photo from '../photo.mjs';
const bytes=new Uint8Array([1,2,3,4]);
const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
const meta={url:'assets/flowers-74.jpg',sha256:hash,mime:'image/jpeg',width:667,height:500};
const response=()=>Promise.resolve(new Response(bytes,{status:200}));
test('a source photograph is not admitted until its bytes and decoded dimensions agree',async()=>{
 assert.equal(typeof photo.loadBoundPhoto,'function');
 let finish,decoded=false;
 const pending=photo.loadBoundPhoto(meta,{fetcher:response,decode:()=>new Promise(resolve=>{finish=()=>{decoded=true;resolve({url:'blob:fixture',width:667,height:500,dispose(){}});};})});
 let ready=false;pending.then(()=>ready=true);
 while(!finish)await new Promise(resolve=>setImmediate(resolve));
 assert.equal(ready,false);assert.equal(decoded,false);finish();
 const image=await pending;assert.equal(ready,true);assert.equal(image.source,'/presenter/assets/flowers-74.jpg');
});
test('wrong image bytes and unreadable network never reach the decoder',async()=>{
 assert.equal(typeof photo.loadBoundPhoto,'function');let calls=0;
 await assert.rejects(()=>photo.loadBoundPhoto({...meta,sha256:'a'.repeat(64)},{fetcher:response,decode:()=>{calls++;}}),/hash/i);
 await assert.rejects(()=>photo.loadBoundPhoto(meta,{fetcher:()=>Promise.resolve(new Response('',{status:503})),decode:()=>{calls++;}}),/photograph/i);
 assert.equal(calls,0);
});
test('a decode failure or wrong dimensions cannot yield a usable source image',async()=>{
 let disposed=false;
 await assert.rejects(()=>photo.loadBoundPhoto(meta,{fetcher:response,decode:()=>Promise.reject(new Error('decode fixture'))}),/decode/);
 await assert.rejects(()=>photo.loadBoundPhoto(meta,{fetcher:response,decode:async()=>({url:'blob:fixture',width:1,height:1,dispose(){disposed=true;}})}),/dimensions/i);
 assert.equal(disposed,true);
});
test('source paths outside the declared photo assets refuse before fetch',async()=>{
 let called=false;
 for(const url of ['https://elsewhere.test/a.jpg','assets/../private.jpg','/etc/private.jpg']){
  await assert.rejects(()=>photo.loadBoundPhoto({...meta,url},{fetcher:()=>{called=true;}}));
 }
 assert.equal(called,false);
});
