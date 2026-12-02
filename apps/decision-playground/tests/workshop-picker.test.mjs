import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';

async function picker(){
 assert.ok(existsSync(new URL('../workshop-picker.mjs',import.meta.url)),'Open-image picker is not implemented');
 return import('../workshop-picker.mjs');
}
const names=Array.from({length:102},(_,i)=>`class ${i}`);
const items=names.flatMap((name,id)=>[0,1].map(n=>({id:`flower-reference-${id*2+n}`,class_id:id,display_name:name,image_url:`/api/demo/field-guide/images/flower-reference-${id*2+n}`,split:'train',credit:'Original photographer'})));
const library=()=>({schema:'leaflab.workshop-library.v1',class_names:[...names],items:structuredClone(items)});
const bytes=new Uint8Array([1,2,3,4]);
const hash=createHash('sha256').update(bytes).digest('hex');
const source=(overrides={})=>({id:'upload-example',title:'My photograph',image:{url:'/workshop/source-images/upload-example',sha256:hash,mime:'image/png',bytes:4,width:80,height:64},reference:null,origin:{kind:'upload',split:null,credit:null,scope:'Local upload; label unknown'},...overrides});

test('library exposes all 204 existing training photos in source order, never score order',async()=>{
 const m=await picker(),input=library();input.items[0].score=999;
 const result=m.libraryItems(input,names);
 assert.equal(result.length,204);assert.deepEqual(result.map(x=>x.id),items.map(x=>x.id));
 assert.equal(result.filter(x=>x.class_id===101).length,2);
 assert.deepEqual(input.items[0].score,999);
});
test('library refuses incomplete, mislabelled, duplicate or unsafe thumbnail sources',async()=>{
 const m=await picker();
 for(const change of [v=>v.items.pop(),v=>v.class_names.reverse(),v=>v.items[0].split='test',v=>v.items[0].image_url='https://outside/image',v=>v.items[0].image_url='//outside/image',v=>v.items[0].image_url+='#secret',v=>v.items[0].display_name='invented',v=>v.items[1]=v.items[0]]){
  const value=library();change(value);assert.throws(()=>m.libraryItems(value,names));
 }
});
test('search only matches names and IDs and leaves the full library unchanged',async()=>{
 const m=await picker(),all=m.libraryItems(library(),names);
 assert.equal(m.searchLibrary(all,' CLASS 101 ').length,2);
 assert.equal(m.searchLibrary(all,'flower-reference-203')[0].id,'flower-reference-203');
 assert.equal(m.searchLibrary(all,'no such flower').length,0);
 assert.equal(m.searchLibrary(all,'').length,204);assert.equal(all.length,204);
});
test('Surprise me can reach every item uniformly using the full library, not search matches',async()=>{
 const m=await picker(),all=m.libraryItems(library(),names);
 assert.deepEqual(all.map((_,i)=>m.surprisePhoto(all,()=>((i+.5)/204)).id),all.map(x=>x.id));
 assert.throws(()=>m.surprisePhoto(all,()=>1));assert.throws(()=>m.surprisePhoto([],()=>0));
});
test('upload identity stays unknown and safe source URLs cannot be replaced with paths',async()=>{
 const m=await picker(),s=m.checkedSource(source(),names);
 assert.equal(s.reference,null);assert.match(m.referenceText(s),/unknown/i);
 assert.equal(m.sourceURL(s),'/workshop/source-images/upload-example');
 assert.throws(()=>m.checkedSource(source({reference:{class_id:0,display_name:names[0]}}),names));
 for(const url of ['https://outside/photo','//outside/photo','/workshop/source-images/other','/workshop/source-images/upload-example?x=1','assets/../private']){
  assert.throws(()=>m.checkedSource(source({image:{...s.image,url}}),names));
 }
 const reviewed=m.checkedSource({id:'legacy-id',imageId:74,image:{url:'assets/flower.jpg',sha256:hash,mime:'image/jpeg',width:80,height:64},reference:{class_id:0,display_name:names[0]}},names);
 assert.equal(m.sourceURL(reviewed),'/presenter/assets/flower.jpg');assert.match(m.referenceText(reviewed),/whole/i);
});
test('registration preserves existing source identities independent of JSON property order',async()=>{
 const m=await picker(),first=source(),incoming=source();
 assert.equal(typeof m.mergeSource,'function','Source identity merge is not implemented');
 incoming.image=Object.fromEntries(Object.entries(incoming.image).reverse());
 const sources=[first];assert.equal(m.mergeSource(sources,incoming)[0],first);assert.equal(sources.length,1);
 assert.throws(()=>m.mergeSource(sources,source({image:{...first.image,sha256:'b'.repeat(64)}})),/identity/i);
 assert.throws(()=>m.mergeSource(sources,source({reference:{class_id:0}})),/label|identity/i);
 assert.equal(m.mergeSource(sources,source({id:'another-source'})).length,2);assert.equal(sources.length,1);
});
test('source loading checks exact bytes/hash/dimensions before declaring a photograph ready',async()=>{
 const m=await picker();let decoded=0,disposed=0;
 const fetcher=async(url,options)=>{assert.equal(url,'/workshop/source-images/upload-example');assert.equal(options.credentials,'same-origin');return {ok:true,arrayBuffer:async()=>bytes.buffer};};
 const decode=async()=>{decoded++;return {url:'blob:generated-test',width:80,height:64,dispose:()=>disposed++};};
 const loaded=await m.loadSourcePhoto(source(),names,{fetcher,decode});assert.equal(loaded.sha256,hash);assert.equal(decoded,1);
 await assert.rejects(m.loadSourcePhoto(source({image:{...source().image,sha256:'a'.repeat(64)}}),names,{fetcher,decode}),/hash/i);
 assert.equal(decoded,1);
 await assert.rejects(m.loadSourcePhoto(source({image:{...source().image,width:81}}),names,{fetcher,decode}),/dimensions/i);
 assert.equal(disposed,1);
 await assert.rejects(m.loadSourcePhoto(source({image:{...source().image,bytes:5}}),names,{fetcher,decode}),/bytes|size/i);
});
test('local upload payload validates file type, byte count and decoded geometry without any model call',async()=>{
 const m=await picker(),file={name:'my flower.png',type:'image/png',size:4,arrayBuffer:async()=>bytes.buffer};let disposed=0;
 const decode=async()=>({width:80,height:64,dispose:()=>disposed++});
 assert.deepEqual(await m.uploadPayload(file,{decode}),{display_name:'my flower.png',data_base64:'AQIDBA=='});assert.equal(disposed,1);
 for(const bad of [{...file,type:'image/gif'},{...file,size:9*1024*1024},{...file,size:0}])await assert.rejects(m.uploadPayload(bad,{decode}));
 await assert.rejects(m.uploadPayload(file,{decode:async()=>({width:31,height:80,dispose(){}})}),/dimensions/i);
 await assert.rejects(m.uploadPayload(file,{decode:async()=>{throw new Error('Corrupt image');}}),/Corrupt/);
});
test('retained results name their source and never acquire an uploaded label or draft identity',async()=>{
 const m=await picker(),s=source(),row={status:'completed',source_sha256:hash,request:{case_id:s.id,kind:'crop',bounds:[0,0,40,40]}};
 assert.equal(m.recordSource(row,[s])?.id,s.id);
 assert.equal(m.recordSource({...row,source_sha256:'b'.repeat(64)},[s]),null);
 assert.equal(m.resultContext(row,'other',[0,0,40,40]).kind,'previous-source');
 assert.equal(m.resultContext(row,s.id,[1,1,41,41]).kind,'previous-draft');
 assert.equal(m.resultContext(row,s.id,[0,0,40,40]).kind,'completed');
 assert.equal(m.resultContext({...row,status:'running'},s.id,null).kind,'running');
});
test('uploads visibly retain the Flowers closed-set warning, not generic recognition or rejection',async()=>{
 const m=await picker(),html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8');
 assert.match(m.referenceText(source()),/102 flower classes/);assert.match(m.referenceText(source()),/uncalibrated/i);
 assert.match(html,/unrelated images/);assert.match(html,/Flowers model/);
});
test('uploaded source display labels are compact without changing their immutable identity',async()=>{
 const m=await picker(),s=source({id:'upload-'+'a'.repeat(64)}),before=structuredClone(s);
 assert.equal(typeof m.sourceLabel,'function');
 assert.equal(m.sourceLabel(s),'My photograph · aaaaaaaaaaaa');
 assert.equal(m.sourceLabel({...s,id:'reference-6736',title:'pink primrose',origin:{kind:'training_reference'}}),'pink primrose · reference-6736');
 assert.deepEqual(s,before);
});
test('source canvas fits portrait as well as landscape photos without stretching the crop geometry',()=>{
 const js=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8'),css=readFileSync(new URL('../workshop.css',import.meta.url),'utf8');
 assert.match(js,/setProperty\('--source-ratio',String\(source\.image\.width\/source\.image\.height\)\)/);
 assert.match(css,/#photo-wrap\{[^}]*width:min\(100%,667px,calc\(clamp\(260px,42vh,500px\) \* var\(--source-ratio,1\.334\)\)\)/);
});
test('workshop has explicit source/whole/stress controls without the old two-photo assumptions',()=>{
 const html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8'),js=readFileSync(new URL('../workshop.mjs',import.meta.url),'utf8'),css=readFileSync(new URL('../workshop.css',import.meta.url),'utf8');
 for(const id of ['browse-library','surprise-photo','upload-photo','upload-file','whole','stress','source-select','source-capability','result-context'])assert.ok(html.includes(`id="${id}"`),`Missing ${id}`);
 assert.doesNotMatch(js,/\.split\('-'\)\[1\]|c\.id==='flowers-74'|\.reference\.class_id|\.reference\.display_name/);
 assert.doesNotMatch(html,/These two photographs are demonstrations/);
 assert.match(css,/\.instrument-dock\{[^}]*position:fixed/);assert.match(css,/main\{[^}]*overflow:auto/);
 assert.match(js,/execute\('whole'\)/);assert.match(js,/execute\('stress'\)/);
 const selection=js.slice(js.indexOf('async function registerSource'),js.indexOf('function animateResult'));
 assert.ok(selection.includes('/workshop/sources'));assert.doesNotMatch(selection,/\/workshop\/jobs|execute\(/);
});
