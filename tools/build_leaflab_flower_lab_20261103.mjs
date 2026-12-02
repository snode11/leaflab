import fs from 'node:fs/promises';
import {constants} from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
import {FileBlob,PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
import {PNG} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/pngjs/lib/png.js';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {ROOT,SOURCE,SOURCE_SHA,PREVIOUS,PREVIOUS_SHA,memberPath,BUILD,OUTPUT_DIR,DECK_NAME,NARRATION,scriptName,SOURCE_SLIDES,VISIBLE_EDITS,TABLE_EDITS,IMAGE_EDITS,containedFrame,cleanCitationTail,flowersStory,pacing,canonicalNarration,memberScript,storyNotes} from './leaflab_flower_lab_20261103.mjs';

const SKILL='/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const RUNTIME='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies';
const PYTHON=RUNTIME+'/python/bin/python3';
const OUTPUT=OUTPUT_DIR+'/'+DECK_NAME;
const sharp=createRequire(import.meta.url)(RUNTIME+'/node/node_modules/sharp');
const PDF_NAME=DECK_NAME.replace('.pptx','_Preview.pdf');
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const normalize=text=>text.replace(/\s+/gu,' ').trim();
process.env.RUNTIME_NODE_MODULES??=RUNTIME+'/node/node_modules';
process.env.RUNTIME_NODE??=RUNTIME+'/node/bin/node';
process.env.RUNTIME_PYTHON??=PYTHON;
process.env.RUNTIME_BIN_DIR??=RUNTIME+'/bin/override';
const writeJson=(name,value)=>fs.writeFile(name,JSON.stringify(value,null,2),{flag:'wx'});
const runPython=(name,args)=>JSON.parse(execFileSync(PYTHON,['-B',fileURLToPath(new URL(name,import.meta.url)),...args],{encoding:'utf8',env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}}));

function citationTail(sourceInspection,sourceNumber) {
  const original=sourceInspection[sourceNumber-1].notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0];
  assert.ok(original,'Source citation tail '+sourceNumber);
  let tail=cleanCitationTail(original);
  if(sourceNumber===1) tail+='\nCover flower photograph: authentic retained Flowers 74 asset from original slide 4. Its original source attribution remains in the photograph.';
  if(sourceNumber===35) tail+='\nBridge: docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md. Feature transfer: docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md. All are separate exposed-validation follow-ups.';
  if(sourceNumber===41) tail+='\nIllustrative input photographs: historical overview from original slide 8 and corresponding saved detail from original slide 21. These are input illustrations, not claimed outputs of the operated demo. Demo protocol: docs/superpowers/specs/2026-11-03-flowers-coherent-release.md.';
  if(sourceNumber===44) tail=tail.split('\n\nTomato scope:')[0]+'\nFlowers conclusion: view-matched teaching improved official-test macro recall. The C-D conditional interval spans zero, leaving the intended relative-pairing mechanism unresolved.';
  if(sourceNumber===19) tail+='\nA retains its historical centre-crop global teacher target. B adds matched-source-rectangle targets without replacing that retained target. See docs/superpowers/specs/2026-11-03-flowers-coherent-release.md.';
  if(sourceNumber===35) tail+='\nFeature variant F equals B plus feature guidance, compared against C; it does not mean C plus features.';
  if(sourceNumber===41) tail+='\nCurrent presenter route: http://127.0.0.1:53800/flower-lab. Exact saved Keep / Remove, same-class lens, Pull apart, 50/50 reset, Response Reel and Whole study. No fresh inference required. See docs/FLOWER_LAB_IMAGE_STAGE_HANDOFF_20261103.md.';
  return tail;
}

async function prepare(){
  const previousBuild=ROOT+'/.flowers-focus-checked-20261102';
  const previousProof=JSON.parse(await fs.readFile(previousBuild+'/proof.json','utf8'));
  assert.equal(previousProof.sourceSha256,SOURCE_SHA);
  assert.equal(previousProof.finalSha256,PREVIOUS_SHA);
  await fs.mkdir(BUILD,{recursive:false});
  for(const name of ['source-inspection.json','template-inspection.json'])await fs.copyFile(previousBuild+'/'+name,BUILD+'/'+name,constants.COPYFILE_EXCL);
  await fs.cp(previousBuild+'/before',BUILD+'/before',{recursive:true,errorOnExist:true,force:false});
  await fs.cp(previousBuild+'/rendered',BUILD+'/previous-rendered',{recursive:true,errorOnExist:true,force:false});
  await fs.mkdir(BUILD+'/rendered');
  console.log(JSON.stringify({prepared:BUILD,originalSourceSha256:SOURCE_SHA,previousEditionSha256:PREVIOUS_SHA}));
}

async function author(story) {
  assert.equal(await fs.readFile(NARRATION,'utf8'),canonicalNarration(story),'Single reviewed narration source');
  const sourceInspection=JSON.parse(await fs.readFile(BUILD+'/source-inspection.json','utf8'));
  assert.equal(sourceInspection.length,44);
  assert.equal((await fs.readdir(BUILD+'/before')).filter(name=>/^slide-\d+\.png$/u.test(name)).length,44,'All source slides rendered before adapting');
  for(const name of ['flowers.authored44.raw.pptx','flowers.authored44.notes.pptx','flowers.selected32.raw.pptx','edit-manifest.json']) await assert.rejects(fs.access(BUILD+'/'+name));
  const assetManifest=BUILD+'/asset-manifest.json';
  try { await writeJson(assetManifest,{imageEdits:IMAGE_EDITS}); }
  catch(error) { if(error.code!=='EEXIST')throw error;assert.deepEqual(JSON.parse(await fs.readFile(assetManifest,'utf8')),{imageEdits:IMAGE_EDITS}); }
  const assets=runPython('./preserve_leaflab_flowers_parts_20261102.py',['--assets',SOURCE,BUILD+'/source-assets',assetManifest,SOURCE_SHA]);
  await writeJson(BUILD+'/source-assets.json',assets);
  const presentation=await PresentationFile.importPptx(await FileBlob.load(SOURCE));
  const inspected=await presentation.inspect({select:'$.slides[*]',include:['id','index','elements.id','elements.kind','elements.name','elements.text']});
  assert.equal(presentation.slides.items.length,44);
  const before=presentation.slides.items.map(slide=>slide.toSnapshot());
  assert.ok(before.every(slide=>!slide.hidden),'No hidden source Q&A');
  for(const edit of VISIBLE_EDITS){
    const hits=inspected.records[edit.slide-1].elements.filter(e=>e.kind==='textbox'&&e.text===edit.old);
    assert.equal(hits.length,1,'Exact text target on source '+edit.slide+': '+edit.old);
    presentation.resolve(hits[0].id).text.replace(edit.old,edit.new);
  }
  for(const edit of TABLE_EDITS){
    const hits=inspected.records[edit.slide-1].elements.filter(e=>e.kind==='table');
    assert.equal(hits.length,1,'One retained native table on '+edit.slide);
    presentation.resolve(hits[0].id).cells.set(edit.row,edit.column,edit.new);
  }
  for(const edit of assets){
    const hits=inspected.records[edit.slide-1].elements.filter(e=>e.kind==='image');
    const image=presentation.resolve(hits[edit.image].id);
    const originalFrame={...image.frame},geometry=image.geometry,borderRadius=image.borderRadius,rotation=image.rotation;
    const metadata=await sharp(edit.path).metadata();
    const frame=containedFrame(originalFrame,metadata);
    image.replace({blob:await fs.readFile(edit.path),contentType:edit.path.endsWith('.png')?'image/png':'image/jpeg',alt:edit.alt,fit:edit.fit});
    image.frame=frame;image.crop={left:0,top:0,right:0,bottom:0};image.geometry=geometry;image.borderRadius=borderRadius;image.rotation=rotation;image.lockAspectRatio=true;
  }
  const notes={};
  for(const page of story.slides){
    const folios=inspected.records[page.source-1].elements.filter(e=>e.name==='folio');
    assert.equal(folios.length,1);
    presentation.resolve(folios[0].id).text.replace(String(page.source).padStart(2,'0'),String(page.n).padStart(2,'0'));
    notes[page.source]=storyNotes(story,page,citationTail(sourceInspection,page.source));
    presentation.slides.items[page.source-1].speakerNotes.text=notes[page.source];
  }
  const raw=BUILD+'/flowers.authored44.raw.pptx',adapted=BUILD+'/flowers.authored44.notes.pptx';
  await(await PresentationFile.exportPptx(presentation)).save(raw);
  const notesGeometry=runPython('./repair_live_first_notes_20261101.py',[raw,adapted]);
  const keep=story.slides.map(page=>inspected.records[page.source-1].id);
  presentation.slides.keep(keep);
  assert.equal(presentation.slides.items.length,32);
  await(await PresentationFile.exportPptx(presentation)).save(BUILD+'/flowers.selected32.raw.pptx');
  const manifest={mapping:SOURCE_SLIDES,titles:story.slides.map(s=>s.title),edits:VISIBLE_EDITS,tableEdits:TABLE_EDITS,imageEdits:IMAGE_EDITS,notes,narrationSha256:sha(await fs.readFile(NARRATION)),sourceSha256:SOURCE_SHA};
  await writeJson(BUILD+'/edit-manifest.json',manifest);
  const tableOwners=story.slides.flatMap(page=>before[page.source-1].tables.length?[page.n]:[]);
  await writeJson(BUILD+'/authored-proof.json',{source:SOURCE,sourceSha256:SOURCE_SHA,notesGeometry,tableOwners,chartOwner:25,tableCount:story.slides.reduce((sum,page)=>sum+before[page.source-1].tables.length,0),authored44Sha256:sha(await fs.readFile(adapted)),selected32Sha256:sha(await fs.readFile(BUILD+'/flowers.selected32.raw.pptx')),pacing:pacing(story)});
  console.log(JSON.stringify({phase:'public authoring complete',slides:32,tableOwners,pacing:pacing(story)}));
}

async function renderAndCompare(presentation) {
  const changed=new Set([...VISIBLE_EDITS.map(e=>e.slide),...TABLE_EDITS.map(e=>e.slide),...IMAGE_EDITS.map(e=>e.slide)]);
  const compared=[];
  for(const [index,slide] of presentation.slides.items.entries()){
    const name=`slide-${String(index+1).padStart(2,'0')}.png`;
    const png=Buffer.from(await(await presentation.export({slide,format:'png',scale:1.25})).arrayBuffer());
    await fs.writeFile(BUILD+'/rendered/'+name,png,{flag:'wx'});
    const layout=await slide.export({format:'layout',detail:'full'});
    await fs.writeFile(BUILD+'/rendered/'+name.replace('.png','.layout.json'),await layout.text(),{flag:'wx'});
    const old=SOURCE_SLIDES[index];
    if(!changed.has(old)){
      const a=PNG.sync.read(await fs.readFile(BUILD+`/before/slide-${String(old).padStart(2,'0')}.png`));
      const b=PNG.sync.read(png);assert.equal(a.width,b.width);assert.equal(a.height,b.height);
      let changedPixels=0,maxChannelDelta=0;
      for(let y=0;y<a.height;y++)for(let x=0;x<a.width;x++){
        if(x>=1525&&y>=850)continue; // Deliberate native page-number change only.
        const i=(y*a.width+x)*4;let differs=false;
        for(let c=0;c<4;c++){const delta=Math.abs(a.data[i+c]-b.data[i+c]);differs||=delta!==0;maxChannelDelta=Math.max(maxChannelDelta,delta);}
        if(differs)changedPixels++;
      }
      assert.ok(maxChannelDelta<=1,'Unintended rendering change on source '+old+' / final '+(index+1));
      compared.push({slide:index+1,sourceSlide:old,changedPixels,maxChannelDelta,excluded:'Only the native folio area'});
    }
    if((index+1)%8===0)console.log(`Rendered and checked ${index+1}/32`);
  }
  return compared;
}

async function finalize(story) {
  const authored=JSON.parse(await fs.readFile(BUILD+'/authored-proof.json','utf8'));
  const manifest=JSON.parse(await fs.readFile(BUILD+'/edit-manifest.json','utf8'));
  assert.equal(manifest.narrationSha256,sha(await fs.readFile(NARRATION)));
  assert.equal(await fs.readFile(NARRATION,'utf8'),canonicalNarration(story));
  assert.equal(sha(await fs.readFile(BUILD+'/flowers.authored44.notes.pptx')),authored.authored44Sha256);
  assert.equal(sha(await fs.readFile(BUILD+'/flowers.selected32.raw.pptx')),authored.selected32Sha256);
  const names=[DECK_NAME,PDF_NAME,...[1,2,3].map(scriptName)];
  await fs.mkdir(OUTPUT_DIR,{recursive:true});
  for(const name of names)for(const dir of [OUTPUT_DIR,'/Users/virayatta/Downloads'])await assert.rejects(fs.access(path.join(dir,name)),'Preserve earlier output '+name);
  const packaged=BUILD+'/flowers.package.pptx';
  const closure=runPython('./preserve_leaflab_flowers_parts_20261102.py',['--preserve',SOURCE,BUILD+'/flowers.authored44.notes.pptx',BUILD+'/flowers.selected32.raw.pptx',packaged,BUILD+'/edit-manifest.json',SOURCE_SHA]);
  await writeJson(BUILD+'/custody-proof.json',closure);
  const finalized=await finalizePresentation({workspaceDir:ROOT,candidatePath:packaged,finalPath:OUTPUT,explicitTotalSlideCount:32,requiredNativeTableOwnerSlides:authored.tableOwners,requiredNativeChartOwnerSlides:[25],requiredEmbeddedWorkbookChartOwnerSlides:[25],materializeLiteralChartWorkbooks:false,nativeChartTargetApplication:'powerpoint',fontPolicy:{basis:'reference',families:['Instrument Serif','Instrument Sans'],referencePath:SOURCE,referenceSha256:SOURCE_SHA},pythonExecutable:PYTHON,integrityValidatorPath:SKILL+'/container_tools/inspect_presentation_package_integrity.py',layoutValidatorPath:SKILL+'/container_tools/inspect_presentation_layout_geometry.py',layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...authored.tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],verifyArtifactToolImport:true,receiptPath:BUILD+'/'+DECK_NAME+'.validation.json'});
  assert.ok((await fs.readFile(OUTPUT)).equals(await fs.readFile(packaged)),'Finalizer retains the verified original package closure');
  const presentation=await PresentationFile.importPptx(await FileBlob.load(OUTPUT));
  assert.equal(presentation.slides.items.length,32);
  for(const [index,slide]of presentation.slides.items.entries()){
    assert.equal(normalize(slide.speakerNotes.text),normalize(manifest.notes[SOURCE_SLIDES[index]]),'Notes synchronized on final '+(index+1));
    assert.doesNotMatch(slide.speakerNotes.text,/53800\/demo|Tomato|Qwen/iu,'Current Flowers-only notes');
    assert.equal(slide.toSnapshot().hidden,false);
  }
  const inspection=await presentation.inspect({select:'$.slides[*]',include:['id','index','title','layout','elements.id','elements.kind','elements.name','elements.text','elements.position','notes.text']});
  await writeJson(BUILD+'/final-inspection.json',inspection.records);
  for(const [index,record]of inspection.records.entries()){
    assert.ok(record.elements.some(e=>e.text===story.slides[index].title),'Visible title '+(index+1));
    assert.doesNotMatch(record.elements.map(e=>e.text||'').join(' '),/Tomato|Qwen|blight|disease/iu);
    assert.equal(record.elements.find(e=>e.name==='folio')?.text,String(index+1).padStart(2,'0'));
  }
  const assetProof=JSON.parse(await fs.readFile(BUILD+'/source-assets.json','utf8'));
  for(const asset of assetProof){
    const finalNumber=SOURCE_SLIDES.indexOf(asset.slide);
    const position=inspection.records[finalNumber].elements.filter(e=>e.kind==='image')[asset.image].position;
    const metadata=await sharp(asset.path).metadata();
    assert.ok(Math.abs(position.width/position.height-metadata.width/metadata.height)<0.0001,'Authentic photograph aspect ratio');
  }
  const previewComparisons=await renderAndCompare(presentation);
  const pdfProof=runPython('./export_leaflab_flower_lab_preview_20261103.py',[BUILD+'/rendered',OUTPUT_DIR+'/'+PDF_NAME]);
  for(const member of [1,2,3]){
    assert.equal(await fs.readFile(memberPath(member),'utf8'),memberScript(story,member),'Canonical member Markdown');
    await fs.writeFile(OUTPUT_DIR+'/'+scriptName(member),memberScript(story,member),{flag:'wx'});
  }
  const delivered=[];
  for(const name of names){const local=OUTPUT_DIR+'/'+name,dest='/Users/virayatta/Downloads/'+name;await fs.copyFile(local,dest,constants.COPYFILE_EXCL);const bytes=await fs.readFile(local);assert.ok(bytes.equals(await fs.readFile(dest)));delivered.push({path:dest,sha256:sha(bytes),bytes:bytes.length});}
  assert.equal(sha(await fs.readFile(SOURCE)),SOURCE_SHA,'Unchanged 44-slide source');
  assert.equal(sha(await fs.readFile(PREVIOUS)),PREVIOUS_SHA,'Unchanged November 2 edition');
  const proof={previousEdition:PREVIOUS,previousEditionSha256:PREVIOUS_SHA,memberMarkdown:[1,2,3].map(memberPath),source:SOURCE,sourceSha256:SOURCE_SHA,finalSha256:finalized.finalSha256,delivered,narration:NARRATION,narrationSha256:manifest.narrationSha256,orderedSourceSlides:SOURCE_SLIDES,closure,tableOwners:authored.tableOwners,nativeTables:authored.tableCount,nativeChartOwner:25,embeddedWorkbookRetained:true,renderedSlides:32,all32NotesSynchronized:true,authenticImageProportionsVerified:true,previewComparisons,pdfProof,pacing:pacing(story),packageFindings:finalized.packageIntegrity.findingCount,layoutFindings:finalized.presentationLayout.findingCount,limits:['Timing is calculated, not rehearsed.','PDF is an image-rendered reference. The editable PPTX is authoritative.','Preview is deliberately generated from the reviewed page images; no native PDF editability is claimed.','No native PowerPoint application review by this worker.','No browser, app, model, server, GPU, git commit or push activity by this deck worker.']};
  await writeJson(BUILD+'/proof.json',proof);
  console.log(JSON.stringify(proof));
}

async function main(){assert.equal(sha(await fs.readFile(SOURCE)),SOURCE_SHA);assert.equal(sha(await fs.readFile(PREVIOUS)),PREVIOUS_SHA);const story=flowersStory();if(process.argv[2]==='--prepare')await prepare();else if(process.argv[2]==='--author')await author(story);else if(process.argv[2]==='--finalize')await finalize(story);else throw new Error('Use --prepare, --author after the one edit marker, then --finalize.');}
main().catch(error=>{console.error(error);process.exitCode=1;});
