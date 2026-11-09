import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {FileBlob,PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
import {SOURCE,SOURCE_SHA,BUILD,ASSETS,PAGE_COUNT,CHANGED_PAGES,PHOTO_PAGES,FONTS,COLOR} from './leaflab_botanical_polish_contract_20261104.mjs';
import {makePlan,authorBodies} from './leaflab_botanical_polish_layouts_20261104.mjs';

const revision=process.argv[2]??'v1';assert.match(revision,/^v\d+$/);
const prefix=BUILD+'/polish-'+revision;
const plan=revision==='v1'?JSON.parse(await fs.readFile(BUILD+'/polish-'+revision+'-plan.json','utf8')):await makePlan();
if(revision!=='v1')try{await fs.writeFile(BUILD+'/polish-'+revision+'-plan.json',JSON.stringify(plan,null,2),{flag:'wx'});}catch(e){if(e.code!=='EEXIST')throw e;}
const assetBytes=await fs.readFile(ASSETS);const assetManifest=JSON.parse(assetBytes);
const assets=new Map(assetManifest.photos.map(a=>[a.id,a]));
// User explicitly excluded the obsolete generated decoration entry.
for(const file of ['cover-photo.json','selected-test-example.json']){
 const a=JSON.parse(await fs.readFile(BUILD+'/'+file,'utf8'));assets.set(a.id,{...a,exposure:a.id==='flowers-254'?'selected_previously_examined_official_test':'illustrative_untested_photo'});
}
const teaching=JSON.parse(await fs.readFile(BUILD+'/teaching-inputs.json','utf8'));
for(const v of teaching.views)assets.set(v.name,{...v,id:v.name,exposure:'training_reference_capture',role:teaching.scope,source:{requestId:teaching.requestId,bounds:v.bounds,sourceSha256:teaching.source.sha256}});
const demo=JSON.parse(await fs.readFile(BUILD+'/demo-input-pair.json','utf8'));
for(const r of demo.records)assets.set('demo-'+r.kind,{id:'demo-'+r.kind,path:r.path,sha256:r.inputSha256,width:750,height:500,exposure:'selected_training_reference_experiment',role:demo.scope,source:{requestId:r.requestId,bounds:r.bounds,receiptSha256:r.receiptSha256},savedResponse:r});
const digest=b=>crypto.createHash('sha256').update(b).digest('hex');
assert.equal(digest(await fs.readFile(SOURCE)),SOURCE_SHA);
await assert.rejects(fs.access(prefix+'.artifact.pptx'));
const p=await PresentationFile.importPptx(await FileBlob.load(SOURCE));
const before=(await p.inspect({select:'$.slides[*]',include:['id','index','layout','elements.id','elements.name','elements.kind','elements.text','elements.position','notes.text']})).records;
assert.equal(before.length,PAGE_COUNT);
const imageChanges=[];
for(const edit of plan.deleteObjects??[]){
 const page=before[edit.page-1];const old=edit.kind==='image'?page.elements.filter(e=>e.kind==='image')[edit.sourcePictureIndex]:page.elements.find(e=>e.name===edit.name);assert.ok(old);p.delete(old.id);
}
for(const edit of plan.images){
 assert.ok(CHANGED_PAGES.includes(edit.page));
 const asset=assets.get(edit.assetId);assert.ok(asset,edit.assetId);
 if(edit.mode==='replace')assert.ok(PHOTO_PAGES.includes(edit.page));
 const blob=await fs.readFile(asset.path);assert.equal(digest(blob),asset.sha256);
 const page=before[edit.page-1],slide=p.resolve(page.id);
 const contentType=asset.path.toLowerCase().endsWith('.png')?'image/png':'image/jpeg';
 if(edit.mode==='replace'){
  const old=page.elements.filter(e=>e.kind==='image')[edit.sourcePictureIndex];assert.ok(old);
  const image=p.resolve(old.id);image.replace({blob,contentType,alt:edit.name,fit:edit.fit??'cover'});
  image.frame=edit.frame??old.position;image.fit=edit.fit??'cover';image.crop={left:0,top:0,right:0,bottom:0};edit.frame??=old.position;
 }else{
  assert.equal(edit.mode,'add');slide.images.add({blob,contentType,alt:edit.name,position:edit.frame,fit:edit.fit??'contain'});
 }
 if(revision!=='v1')assert.ok(Math.abs(edit.frame.width/edit.frame.height-asset.width/asset.height)<0.002,`Aspect ratio mismatch: ${edit.name}`);
 imageChanges.push({...edit,assetSha256:asset.sha256,assetWidth:asset.width,assetHeight:asset.height,assetRole:asset.role,assetExposure:asset.exposure,assetPath:asset.path,assetCredit:asset.credit??'Oxford Flowers102 retained student input',source:asset.source??asset.original,savedResponse:asset.savedResponse??null});
}
for(const edit of plan.textEdits??[]){
 assert.ok(CHANGED_PAGES.includes(edit.page));
 const hits=before[edit.page-1].elements.filter(e=>e.name===edit.name);assert.equal(hits.length,1);
 const shape=p.resolve(hits[0].id);shape.text=edit.text;if(edit.position)shape.position=edit.position;if(edit.fontSize)shape.text.style={fontSize:edit.fontSize,typeface:FONTS[1],color:COLOR.forest,alignment:'left',verticalAlignment:'middle',autoFit:'none',wrap:'none',insets:0};
}
async function photo(page,assetId,name,x,y,w,h){
 const asset=assets.get(assetId);assert.ok(asset,assetId);const blob=await fs.readFile(asset.path);assert.equal(digest(blob),asset.sha256);assert.ok(Math.abs(w/h-asset.width/asset.height)<.002,`Aspect ratio mismatch: ${name}`);
 const result=p.resolve(before[page-1].id).images.add({blob,contentType:asset.path.endsWith('.png')?'image/png':'image/jpeg',alt:name,position:{left:x,top:y,width:w,height:h},fit:'contain'});
 imageChanges.push({page,mode:'body',assetId,name,frame:{left:x,top:y,width:w,height:h},assetSha256:asset.sha256,assetWidth:asset.width,assetHeight:asset.height,assetRole:asset.role,assetExposure:asset.exposure,assetPath:asset.path,assetCredit:asset.credit??'Oxford Flowers102 retained student input',source:asset.source??asset.original,savedResponse:asset.savedResponse??null});return result;
}
const bodyResult=revision==='v1'?{}:await authorBodies({p,before,plan,photo});
for(const add of plan.addShapes??[]){
 const slide=p.resolve(before[add.page-1].id);
 const shape=slide.shapes.add({geometry:'textbox',name:add.name,position:add.position,fill:'none',line:{fill:'none',width:0}});
 shape.text=add.text;shape.text.style={fontSize:add.fontSize??24,typeface:FONTS[1],color:add.color??COLOR.forest,bold:add.bold??false,verticalAlignment:'middle',autoFit:'none',wrap:'none',insets:0};
}
for(const [page,addition]of Object.entries(plan.noteAddenda??{})){
 assert.ok(CHANGED_PAGES.includes(Number(page)));
 let original=before[Number(page)-1].notes.text;
 for(const pattern of plan.noteRemovePatterns?.[page]??[])original=original.split('\n').filter(line=>!line.includes(pattern)).join('\n');
 p.resolve(before[Number(page)-1].id).speakerNotes.text=original+'\n\n'+addition;
}
await(await PresentationFile.exportPptx(p)).save(prefix+'.artifact.pptx');
const after=(await p.inspect({select:'$.slides[*]',include:['id','index','layout','elements.id','elements.kind','elements.name','elements.text','elements.position','notes.text']})).records;
await fs.writeFile(prefix+'-inspection.json',JSON.stringify(after,null,2),{flag:'wx'});
await fs.writeFile(prefix+'-authored.json',JSON.stringify({schemaVersion:'leaflab.botanical-polish-authoring.v2',revision,source:SOURCE,sourceSha256:SOURCE_SHA,sourceManifestSha256:digest(assetBytes),imageChanges,textEdits:plan.textEdits??[],addShapes:plan.addShapes??[],deleteObjects:plan.deleteObjects??[],bodyPages:plan.bodyPages??[],tablePages:plan.tablePages??[],chartPages:plan.chartPages??[],noteAddenda:plan.noteAddenda??{},noteRemovePatterns:plan.noteRemovePatterns??{},connections:bodyResult.connections??[],slides:after.length},null,2),{flag:'wx'});
await fs.writeFile(prefix+'-assets-snapshot.json',assetBytes,{flag:'wx'});
console.log(JSON.stringify({draft:prefix+'.artifact.pptx',slides:after.length,imageChanges:imageChanges.map(x=>({page:x.page,assetId:x.assetId,mode:x.mode}))}));
