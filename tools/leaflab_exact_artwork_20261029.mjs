import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

const BUILD='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const ROOT='/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification';
const collections=['shapes','images','charts','tables','artifacts'];
const digest=body=>createHash('sha256').update(body).digest('hex');
const sameFrame=(a,b)=>['left','top','width','height'].every(k=>Math.abs(a[k]-b[k])<=.0002);

export function planSlide({current,before,art,source,title,demoScript}){
 assert.equal(current.aid,before.aid,'Slide identity changed');
 assert.equal(current.index+1,art.number,'Original page mapping changed');
 assert.equal(current.hidden,before.hidden,'Slide visibility changed');
 assert.equal(art.pixel_identical,true,'Use only pixel-verified original artwork');
 assert.match(art.sha256,/^[a-f0-9]{64}$/);
 assert.match(source,/^[a-f0-9]{64}$/);
 assert.ok(Object.values(art.frame).every(Number.isFinite));
 assert.ok(art.frame.left>=0&&art.frame.top>=0&&art.frame.width>0&&art.frame.height>0);
 assert.ok(art.frame.left+art.frame.width<=1280.001&&art.frame.top+art.frame.height<=720.001);
 const alt=`Expert original slide ${String(art.number).padStart(2,'0')}: ${title}. Image-based generated concept artwork; source PDF SHA256 ${source}; artwork SHA256 ${art.sha256}. Narration and evidence references remain in speaker notes.`;
 let notes=before.notes.text;
 if(art.number===32){
   assert.ok(demoScript?.includes('Pull apart the answer'),'Current operated demo script is required');
   const at=notes.lastIndexOf('\n\nSource:');
   assert.ok(at>=0,'Keep the existing demo source attribution');
   notes='Member 3. Demo slot 300 seconds including commentary.\n\n'+demoScript+
     '\n\nOpen http://127.0.0.1:64834/presenter/ for the completed local workbench. The original slide artwork introduces the saved-example route; the operated live route above extends it with a chosen crop and the actual branch instrument. Use saved replay only when explicitly selected and say so.'+notes.slice(at);
 }
 notes+=`\n\nArtwork provenance (not narration): Original expert page ${art.number} from LeafLab_Image_Review-2.pdf, SHA256 ${source}. Full-page image-based artwork, not separately editable slide labels or charts. Generated concept photo inserts are not authentic research photographs. The demo retains the actual recorded or returned inputs. Extracted artwork SHA256 ${art.sha256}.`;
 if(art.number===6)notes+=' Presenter precision: fixed means the recognizer architecture and input procedure; separately fitted weights do change between teaching recipes.';
 if(art.number===11)notes+=' Presenter precision: detail attention is class-specific and input-dependent. This schematic does not show measured attention values.';
 const visuals=collections.flatMap(k=>current[k]||[]);
 const done=current.images.length===1&&visuals.length===1&&current.images[0].alt===alt;
 if(done){
   assert.equal(current.notes.text,notes,'Completed slide notes changed; inspect before continuing');
   assert.ok(sameFrame(current.images[0].frame,art.frame),'Completed artwork frame changed');
   assert.equal(current.images[0].fit,'contain');
   return {done:true,deleteIds:[],aid:current.aid,alt,notes,hidden:before.hidden};
 }
 assert.deepEqual(JSON.parse(JSON.stringify(current)),before,'Original slide content changed; preserve and inspect before continuing');
 const deleteIds=visuals.map(x=>x.aid);
 assert.ok(deleteIds.every(x=>/^(sh|im|ch|tb|ea)\//.test(x)),'Delete only owned visible elements');
 return {done:false,deleteIds,aid:current.aid,alt,notes,hidden:before.hidden};
}

async function inputs(presentation){
 const [manifest,before,outline,demoScript]=await Promise.all([
   fs.readFile(`${BUILD}/exact-expert-artwork/manifest.json`,'utf8').then(JSON.parse),
   fs.readFile(`${BUILD}/pre-fidelity-slides.json`,'utf8').then(JSON.parse),
   fs.readFile(`${BUILD}/outline.json`,'utf8').then(JSON.parse),
   fs.readFile(`${ROOT}/docs/presenter-live/PRESENTER_SCRIPT.md`,'utf8'),
 ]);
 assert.equal(presentation.slides.items.length,40);
 assert.equal(before.length,40);assert.equal(manifest.slides.length,40);
 assert.equal(manifest.all_pixels_identical,true);
 assert.equal(outline.main_slides,34);assert.equal(outline.backup_slides,6);
 const current=presentation.slides.items.map(s=>s.toSnapshot());
 const plans=current.map((s,i)=>planSlide({current:s,before:before[i],art:manifest.slides[i],
   source:manifest.source_sha256,title:outline.slides[i].title,demoScript}));
 assert.equal(new Set(current.map(s=>s.aid)).size,40);
 return {manifest,before,outline,current,plans};
}

export async function applyBatch({presentation,input}){
 const {start,end}=input;
 assert.ok(Number.isInteger(start)&&Number.isInteger(end)&&start>=1&&end<=40&&start<=end&&end-start<5);
 const data=await inputs(presentation);
 const selected=data.plans.slice(start-1,end);
 // Validate every selected file before the first saved-deck mutation.
 for(let i=start-1;i<end;i++){
   const row=data.manifest.slides[i];
   assert.equal(digest(await fs.readFile(row.path)),row.sha256,'Artwork bytes changed');
 }
 const changed=[];
 for(let i=start-1;i<end;i++){
   const p=data.plans[i];if(p.done)continue;
   const s=presentation.slides.getItem(i);
   presentation.delete(p.deleteIds);
   s.background.fill=data.manifest.background;
   const image=s.images.add({path:data.manifest.slides[i].path,alt:p.alt,fit:'contain',position:data.manifest.slides[i].frame});
   s.speakerNotes.text=p.notes;
   s.hidden=p.hidden;
   changed.push({number:i+1,slideId:p.aid,imageId:image.toSnapshot().aid,artworkSha256:data.manifest.slides[i].sha256});
 }
 return {range:[start,end],changed,alreadyComplete:selected.filter(x=>x.done).length,
   sourceSha256:data.manifest.source_sha256,total:40,visible:34,hiddenBackups:6};
}

export async function auditSaved({presentation}){
 const data=await inputs(presentation);
 assert.ok(data.plans.every(p=>p.done),'All forty original pages must be saved before completion');
 const record={source:data.manifest.source,sourceSha256:data.manifest.source_sha256,
   count:40,mainSlides:34,hiddenBackups:6,slideIds:data.current.map(s=>s.aid),
   notes:data.current.map(s=>({number:s.index+1,sha256:digest(s.notes.text),characters:s.notes.text.length})),
   pages:data.manifest.slides.map((row,i)=>({number:i+1,slideId:data.current[i].aid,
     imageId:data.current[i].images[0].aid,artworkSha256:row.sha256,frame:data.current[i].images[0].frame,
     hidden:data.current[i].hidden,title:data.outline.slides[i].title})),
   demoScriptSha256:digest(await fs.readFile(`${ROOT}/docs/presenter-live/PRESENTER_SCRIPT.md`)),
   allOriginalIdsPreserved:true,allNarrationPreservedExceptUpdatedDemo:true,
   originalArtPixelsIdentical:true,imageBasedArtwork:true,
   physicalProjectorAndHumanRehearsalVerified:false};
 await fs.writeFile(`${BUILD}/saved-fidelity-audit.json`,JSON.stringify(record,null,2)+'\n',{flag:'wx'});
 return {count:40,main:34,backups:6,idsPreserved:true,notes:40,allArtworkPresent:true,
   auditPath:`${BUILD}/saved-fidelity-audit.json`};
}
