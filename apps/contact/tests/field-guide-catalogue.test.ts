import test from 'node:test';
import assert from 'node:assert/strict';
import {catalogue,picture,readiness,flowerReadiness,inputFile} from './field-guide-fixtures';
const {requireCatalogue}=await import('../src/field-guide/catalogue');
const {FieldGuideSession}=await import('../src/field-guide/session');

test('catalogue rejects wrong-class references, foreign/traversal image URLs and malformed example/hash identities',()=>{
 const good=catalogue();assert.equal(requireCatalogue(good).tasks[0].task_id,'tomato');
 for(const mutate of [(v:any)=>v.tasks[0].references[0].class_id=2,(v:any)=>v.tasks[0].examples[0].image_url='https://example.test/a.jpg',(v:any)=>v.tasks[0].examples[0].image_url='/api/demo/field-guide/images/../private',(v:any)=>v.tasks[1].class_names.pop(),(v:any)=>v.tasks[0].examples[0].sha256='x',(v:any)=>v.tasks[0].examples[0].reference.label='early_blight']){const bad=structuredClone(good);mutate(bad);assert.throws(()=>requireCatalogue(bad));}
});
test('exact example bytes are verified before selection and no saved response becomes an automatic native answer',async()=>{
 let posts=0;const image=picture('example.jpg'),s=new FieldGuideSession(async(path,body)=>{if(body)posts++;return path.endsWith('/catalog')?catalogue():path.includes('flower-guides')?flowerReadiness():readiness();},{fetcher:async()=>new Response(Buffer.from(image.encoded,'base64'),{headers:{'Content-Type':'image/jpeg'}})});
 await s.loadCatalogue();await s.selectExample('tomato','tomato-example');assert.equal(s.getSnapshot().tasks.tomato.image?.sha256,image.sha256);assert.equal(s.getSnapshot().tasks.tomato.exampleId,'tomato-example');assert.equal(s.getSnapshot().tasks.tomato.completed,undefined);assert.equal(posts,0);
 s.showSaved('tomato');assert.equal(s.getSnapshot().tasks.tomato.completed?.presentationOrigin,'saved_replay');assert.equal(s.export('tomato').result.origin,'saved_replay');assert.equal(posts,0);
 await s.select('tomato',inputFile());assert.equal(s.getSnapshot().tasks.tomato.exampleId,undefined);assert.equal(s.isCurrent('tomato'),false);
});
test('mismatched example bytes retain the previous input and never assign the example label',async()=>{
 const s=new FieldGuideSession(async()=>catalogue(),{fetcher:async()=>new Response('changed bytes',{headers:{'Content-Type':'image/jpeg'}})});
 await s.select('tomato',inputFile());const old=s.getSnapshot().tasks.tomato.image;await s.loadCatalogue();await s.selectExample('tomato','tomato-example');assert.equal(s.getSnapshot().tasks.tomato.image,old);assert.equal(s.getSnapshot().tasks.tomato.exampleId,undefined);assert.ok(s.getSnapshot().tasks.tomato.inputError);
});
