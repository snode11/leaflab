import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React,{Children,isValidElement,type ReactElement,type ReactNode} from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {ApiError} from '../src/live';
import {FieldGuideSession} from '../src/field-guide/session';
import {catalogue,demo,pair,inputFile,picture,readiness,flowerReadiness} from './field-guide-fixtures';
const view=await import('../src/field-guide/FieldGuide');
const {focusGuideSurface}=await import('../src/field-guide/focus');
function nodes(node:ReactNode):ReactElement<any>[]{return Children.toArray(node).flatMap(child=>isValidElement(child)?[child as ReactElement<any>,...nodes((child as ReactElement<any>).props.children)]:[]);}
const id='a'.repeat(32);
async function context(task:'tomato'|'flowers',failed=false,rawCatalogue=catalogue()){
 const s=new FieldGuideSession(async(path,body)=>{
  if(body){if(failed)throw new ApiError('Refused',503);const hash=s.getSnapshot().tasks[task].image!.sha256;return {id,task_id:task,status:'completed',result:task==='flowers'?pair(id,hash):demo(task,id,hash)};}
  return path.endsWith('/catalog')?rawCatalogue:path.includes('flower-guides')?flowerReadiness():readiness();
 },{newCommand:()=>id});await s.loadCatalogue();await s.check(task);await s.select(task,inputFile());return s;
}
test('Tomato/Flowers are permanently native buttons with one actual-run control and same-app secondary links',async()=>{
 const s=await context('tomato'),paths:string[]=[],tree=view.FieldGuideBody({task:'tomato',navigate:path=>paths.push(path),session:s,snapshot:s.getSnapshot()}),markup=html(tree),all=nodes(tree);
 const tasks=all.filter(n=>n.type==='button'&&n.props['data-guide-task']);assert.equal(tasks.length,2);assert.equal(tasks[0].props['aria-pressed'],true);tasks[1].props.onClick();assert.deepEqual(paths,['/flowers/guide']);
 assert.equal(all.filter(n=>n.type==='button'&&n.props['data-guide-run']).length,1);assert.match(markup,/Read this leaf/);assert.match(markup,/Unchanged/);assert.match(markup,/Explore/);assert.match(markup,/JPEG, PNG or WebP/);assert.doesNotMatch(markup,/Saved research replay/);
});
test('native run and file/drop actions delegate once; no global Space handler or synthetic run exists',async()=>{
 const s=await context('tomato'),tree=view.FieldGuideBody({task:'tomato',navigate:()=>{},session:s,snapshot:s.getSnapshot()}),run=nodes(tree).find(n=>n.props['data-guide-run'])!;
 assert.equal(run.type,'button');assert.equal(run.props.onKeyDown,undefined);await run.props.onClick({currentTarget:{ownerDocument:{activeElement:null}}});assert.equal(s.getSnapshot().tasks.tomato.request?.phase,'completed');
 const source=readFileSync(new URL('../src/field-guide/FieldGuide.tsx',import.meta.url),'utf8');assert.doesNotMatch(source,/addEventListener\(['"]keydown|key\s*===?\s*['"] ['"]|setInterval|requestAnimationFrame/);
});
test('actual pair displays both labels and uncalibrated scores, all102 classes and fixed whole-study context separately',async()=>{
 const s=await context('flowers');await s.submit('flowers');const markup=html(view.FieldGuideBody({task:'flowers',navigate:()=>{},session:s,snapshot:s.getSnapshot()}));
 assert.match(markup,/Flower 2/);assert.match(markup,/Flower 76/);assert.match(markup,/A · Ordinary/);assert.match(markup,/B · Matching-view/);assert.match(markup,/uncalibrated/i);assert.match(markup,/0–1/);assert.match(markup,/All 102 class scores/);assert.match(markup,/86\.82/);assert.match(markup,/91\.21/);assert.match(markup,/4\.40/);assert.match(markup,/whole.study/i);assert.match(markup,/No reference label for this upload/);assert.doesNotMatch(markup,/confidence:|Your accuracy|nearest match/i);
});
test('reference photographs are exact training-class examples; unavailable class has no substitute',async()=>{
 const s=await context('tomato');await s.submit('tomato');const tree=view.FieldGuideBody({task:'tomato',navigate:()=>{},session:s,snapshot:s.getSnapshot()}),markup=html(tree);
 assert.match(markup,/Training catalogue/);assert.match(markup,/not similarity/i);assert.match(markup,/tomato-reference-image/);assert.match(markup,/class="fg-upload-note">No reference label/);assert.doesNotMatch(markup,/class="fg-reference-label"/);
 const flowers=await context('flowers');await flowers.submit('flowers');assert.match(html(view.FieldGuideBody({task:'flowers',navigate:()=>{},session:flowers,snapshot:flowers.getSnapshot()})),/No catalogue photograph is available for this class/);
});
test('saved replay is deliberate and live failure keeps an explicitly previous result beside its own photo identity',async()=>{
 const image=picture('example.jpg');let count=0;const s=new FieldGuideSession(async(path,body)=>{if(body){count++;throw new ApiError('Refused',503);}return path.endsWith('/catalog')?catalogue():readiness();},{newCommand:()=>id,fetcher:async()=>new Response(Buffer.from(image.encoded,'base64'),{headers:{'Content-Type':'image/jpeg'}})});
 await s.loadCatalogue();await s.check('tomato');await s.selectExample('tomato','tomato-example');s.showSaved('tomato');let markup=html(view.FieldGuideBody({task:'tomato',navigate:()=>{},session:s,snapshot:s.getSnapshot()}));assert.match(markup,/Saved research replay/);assert.match(markup,/No new inference/);assert.equal(count,0);
 await s.submit('tomato');markup=html(view.FieldGuideBody({task:'tomato',navigate:()=>{},session:s,snapshot:s.getSnapshot()}));assert.match(markup,/Previous completed result/);assert.match(markup,/refused/i);assert.equal(count,1);
});
test('retry focus transfers synchronously only when the disappearing control owns it',()=>{
 let focused=0;const surface={focus:(options:unknown)=>{assert.deepEqual(options,{preventScroll:true});focused++;}},doc={activeElement:null as unknown},button={ownerDocument:doc,closest:(selector:string)=>{assert.equal(selector,'[data-guide-workspace]');return surface;}};doc.activeElement=button;
 assert.equal(focusGuideSurface(button as unknown as HTMLElement),true);assert.equal(focused,1);doc.activeElement={};assert.equal(focusGuideSurface(button as unknown as HTMLElement),false);assert.equal(focused,1);
});
test('the lean styling preserves full photos, readable desktop sizes, finite reveal and reduced-motion endpoints',()=>{
 const css=readFileSync(new URL('../src/field-guide/field-guide.css',import.meta.url),'utf8');assert.match(css,/Instrument Sans/);assert.match(css,/object-fit:\s*contain/);assert.match(css,/prefers-reduced-motion:\s*reduce/);assert.match(css,/data-reduce-motion/);assert.match(css,/@media\s*\(max-width:\s*900px\)/);assert.doesNotMatch(css,/animation:[^;]*infinite|object-fit:\s*cover/);
});

test('failed thumbnails never nest an interactive retry inside an example button, and full images retry the exact source',()=>{
 const props={src:'/api/demo/field-guide/images/tomato-image',alt:'Exact supplied example',failed:true,onError:()=>{},onRetry:()=>{},retry:0};
 const thumbnail=html(<button type="button">{view.GuideImageBody({...props,retryable:false})}</button>);assert.equal((thumbnail.match(/<button/g)??[]).length,1);assert.match(thumbnail,/unavailable/);assert.doesNotMatch(thumbnail,/replacement photograph/);
 const full=view.GuideImageBody({...props,retryable:true}),retry=nodes(full).find(node=>node.type==='button');assert.ok(retry);assert.equal(retry.props.children,'Retry exact image');
 const image=view.GuideImageBody({...props,failed:false,retryable:true});assert.equal(image.type,'img');assert.equal(image.props.src,props.src);
});

test('differing Flowers answers can inspect either predicted class without substituting it for the input reference',async()=>{
 const raw=catalogue();raw.tasks[1].references.push({id:'flower-a-ref',image_id:'flower-a-ref',image_url:'/api/demo/field-guide/images/flower-a-ref',class_id:2,display_name:'Flower 2',split:'train',credit:'Synthetic class catalogue',rights:'No photograph'});const s=await context('flowers',false,raw);await s.submit('flowers');const snapshot=s.getSnapshot();
 const markup=html(view.FieldGuideBody({task:'flowers',navigate:()=>{},session:s,snapshot,referenceArm:'A'}));assert.match(markup,/For A’s class/);assert.match(markup,/flower-a-ref/);assert.match(markup,/No reference label for this upload/);assert.match(markup,/A predicted class/);assert.match(markup,/B predicted class/);
});

test('the public example strip names all10 and offers sideways browsing without implying favorable-only cases',async()=>{
 const raw=catalogue(),first=raw.tasks[0].examples[0];raw.tasks[0].examples=Array.from({length:10},(_,i)=>({...first,id:'example-'+i,image_id:'example-image-'+i,image_url:'/api/demo/field-guide/images/example-image-'+i}));
 const s=await context('tomato',false,raw),markup=html(view.FieldGuideBody({task:'tomato',navigate:()=>{},session:s,snapshot:s.getSnapshot()}));assert.match(markup,/All 10 public-photo examples/);assert.match(markup,/Scroll sideways/);assert.match(markup,/includes misses/i);
});
