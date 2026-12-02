import fs from 'node:fs/promises';
import {constants} from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {FileBlob, PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
import {PNG} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/pngjs/lib/png.js';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {ROOT, SOURCE, SOURCE_SHA, BUILD, DECK_NAME, scriptName, VISIBLE_EDITS, alignedStory, memberScript, canonicalNarration, storyNotes} from './leaflab_aligned_story_20261102.mjs';
import {pacing} from './leaflab_simple_scripts_20261102.mjs';

const SKILL = '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const RUNTIME = '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies';
const PYTHON = RUNTIME + '/python/bin/python3';
const OUTPUT = ROOT + '/output/' + DECK_NAME;
const NARRATION = fileURLToPath(new URL('../docs/presentation/LEAFLAB_ALIGNED_STORY_NARRATION_20261102.md', import.meta.url));
const CONTRACT = fileURLToPath(new URL('../docs/presentation/LEAFLAB_STORY_CONTRACT_20261102.md', import.meta.url));
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const normalize = text => text.replace(/\s+/gu, ' ').trim();
const visible = [...new Set(VISIBLE_EDITS.map(edit => edit.slide))].sort((a,b) => a-b);
process.env.RUNTIME_NODE_MODULES ??= RUNTIME + '/node/node_modules';
process.env.RUNTIME_NODE ??= RUNTIME + '/node/bin/node';
process.env.RUNTIME_PYTHON ??= PYTHON;
process.env.RUNTIME_BIN_DIR ??= RUNTIME + '/bin/override';

async function writeJson(filename, value) {
  await fs.writeFile(filename, JSON.stringify(value, null, 2), {flag:'wx'});
}

async function render(presentation, directory) {
  for (const [index, slide] of presentation.slides.items.entries()) {
    const png = await presentation.export({slide, format:'png', scale:1.25});
    await fs.writeFile(path.join(directory, `slide-${String(index+1).padStart(2,'0')}.png`),
      new Uint8Array(await png.arrayBuffer()), {flag:'wx'});
    if ((index+1)%10===0 || index===43) console.log(`Rendered ${index+1}/44 into ${path.basename(directory)}`);
  }
}

async function prepare(story) {
  await fs.mkdir(BUILD);
  await fs.mkdir(BUILD + '/before');
  await fs.mkdir(BUILD + '/rendered');
  const presentation = await PresentationFile.importPptx(await FileBlob.load(SOURCE));
  assert.equal(presentation.slides.items.length, 44);
  const inspected = await presentation.inspect({select:'$.slides[*]', include:['id','index','title','elements.id','elements.kind','elements.text','elements.position']});
  await writeJson(BUILD + '/source-inspection.json', inspected.records);
  await render(presentation, BUILD + '/before');
  await fs.writeFile(NARRATION, canonicalNarration(story), {flag:'wx'});
  const proof = {source:SOURCE, sourceSha256:SOURCE_SHA, narration:NARRATION,
    narrationSha256:sha(await fs.readFile(NARRATION)), contractSha256:sha(await fs.readFile(CONTRACT)),
    visibleChangedSlides:visible, sourcePreviews:44, pacing:pacing(story)};
  await writeJson(BUILD + '/prepared.json', proof);
  console.log(JSON.stringify(proof));
}

function runPython(tool, args) {
  return JSON.parse(execFileSync(PYTHON, ['-B', fileURLToPath(new URL(tool, import.meta.url)), ...args],
    {encoding:'utf8', env:{...process.env, PYTHONDONTWRITEBYTECODE:'1'}}));
}

async function compareUnchangedPreviews() {
  const differences = [];
  for (let number=1; number<=44; number++) {
    if (visible.includes(number)) continue;
    const name = `/slide-${String(number).padStart(2,'0')}.png`;
    const before = await fs.readFile(BUILD + '/before' + name), after = await fs.readFile(BUILD + '/rendered' + name);
    if (before.equals(after)) continue;
    const a=PNG.sync.read(before), b=PNG.sync.read(after);
    assert.equal(a.width,b.width); assert.equal(a.height,b.height);
    let changedPixels=0, maxChannelDelta=0;
    for (let offset=0; offset<a.data.length; offset+=4) {
      let changed=false;
      for (let channel=0; channel<4; channel++) {
        const delta=Math.abs(a.data[offset+channel]-b.data[offset+channel]);
        changed ||= delta!==0; maxChannelDelta=Math.max(maxChannelDelta,delta);
      }
      if (changed) changedPixels++;
    }
    assert.ok(maxChannelDelta<=1, 'unintended visible change on slide '+number);
    differences.push({slide:number,changedPixels,maxChannelDelta});
  }
  return differences;
}

async function build(story) {
  const prepared=JSON.parse(await fs.readFile(BUILD + '/prepared.json','utf8'));
  assert.equal(sha(await fs.readFile(CONTRACT)),prepared.contractSha256);
  assert.equal(sha(await fs.readFile(NARRATION)),prepared.narrationSha256);
  assert.equal(await fs.readFile(NARRATION,'utf8'),canonicalNarration(story));
  const names=[DECK_NAME,...[1,2,3].map(scriptName)];
  for (const name of names) for (const directory of [ROOT+'/output','/Users/virayatta/Downloads']) {
    await assert.rejects(fs.access(path.join(directory,name)),'Preserve earlier output '+name);
  }
  const presentation=await PresentationFile.importPptx(await FileBlob.load(SOURCE));
  assert.equal(presentation.slides.items.length,44);
  const before=presentation.slides.items.map(slide=>slide.toSnapshot());
  assert.ok(before.every(slide=>!slide.hidden),'No hidden Q&A slides');
  const inspected=await presentation.inspect({select:'$.slides[*]',include:['id','index','elements.id','elements.kind','elements.text']});
  for (const edit of VISIBLE_EDITS) {
    const matches=inspected.records[edit.slide-1].elements.filter(element=>element.kind==='textbox' && element.text===edit.old);
    assert.equal(matches.length,1,'Exact editable text target on slide '+edit.slide);
    presentation.resolve(matches[0].id).text.replace(edit.old,edit.new);
  }
  const notes={}, expectedNotes=[];
  for (const page of story.slides) {
    const original=before[page.n-1].notes.text;
    const citations=original.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0];
    assert.ok(citations,'Original citation tail on slide '+page.n);
    const expected=storyNotes(story,page,citations);
    expectedNotes.push(expected);
    if (normalize(original)!==normalize(expected)) {
      assert.notEqual(page.n,41,'Demo text stays exact');
      notes[page.n]=expected;
      presentation.slides.items[page.n-1].speakerNotes.text=expected;
    }
  }
  const raw=BUILD+'/aligned.raw.pptx', adapted=BUILD+'/aligned.notes.pptx', packaged=BUILD+'/aligned.package.pptx';
  await (await PresentationFile.exportPptx(presentation)).save(raw);
  const notesGeometry=runPython('./repair_live_first_notes_20261101.py',[raw,adapted]);
  const manifest={edits:VISIBLE_EDITS,notes};
  await writeJson(BUILD+'/edit-manifest.json',manifest);
  const closure=runPython('./preserve_leaflab_story_parts_20261102.py',[SOURCE,adapted,packaged,BUILD+'/edit-manifest.json',SOURCE_SHA]);
  const tableOwners=before.flatMap((slide,index)=>slide.tables.length?[index+1]:[]);
  const finalized=await finalizePresentation({
    workspaceDir:ROOT,candidatePath:packaged,finalPath:OUTPUT,explicitTotalSlideCount:44,
    requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:[31],requiredEmbeddedWorkbookChartOwnerSlides:[31],
    materializeLiteralChartWorkbooks:false,nativeChartTargetApplication:'powerpoint',
    fontPolicy:{basis:'reference',families:['Instrument Serif','Instrument Sans'],referencePath:SOURCE,referenceSha256:SOURCE_SHA},
    pythonExecutable:PYTHON,integrityValidatorPath:SKILL+'/container_tools/inspect_presentation_package_integrity.py',
    layoutValidatorPath:SKILL+'/container_tools/inspect_presentation_layout_geometry.py',
    layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],
    verifyArtifactToolImport:true,receiptPath:BUILD+'/'+DECK_NAME+'.validation.json'
  });
  assert.ok((await fs.readFile(OUTPUT)).equals(await fs.readFile(packaged)),'Finalizer preserves verified package');
  const finalPresentation=await PresentationFile.importPptx(await FileBlob.load(OUTPUT));
  assert.equal(finalPresentation.slides.items.length,44);
  for (const [index,slide] of finalPresentation.slides.items.entries()) {
    assert.equal(normalize(slide.speakerNotes.text),normalize(expectedNotes[index]),'Synchronized notes '+(index+1));
  }
  const finalInspection=await finalPresentation.inspect({select:'$.slides[*]',include:['index','elements.text','elements.kind']});
  for (const edit of VISIBLE_EDITS) {
    assert.equal(finalInspection.records[edit.slide-1].elements.filter(e=>e.text===edit.new).length,1,'Final visible text '+edit.slide);
  }
  await render(finalPresentation,BUILD+'/rendered');
  const previewDifferences=await compareUnchangedPreviews();
  for (const member of [1,2,3]) await fs.writeFile(ROOT+'/output/'+scriptName(member),memberScript(story,member),{flag:'wx'});
  const delivered=[];
  for (const name of names) {
    const local=ROOT+'/output/'+name, delivery='/Users/virayatta/Downloads/'+name;
    await fs.copyFile(local,delivery,constants.COPYFILE_EXCL);
    const bytes=await fs.readFile(local);
    assert.ok(bytes.equals(await fs.readFile(delivery)),'Delivery copy identity');
    delivered.push({path:delivery,sha256:sha(bytes),bytes:bytes.length});
  }
  assert.equal(sha(await fs.readFile(SOURCE)),SOURCE_SHA,'Source remains unchanged');
  const proof={source:SOURCE,sourceSha256:SOURCE_SHA,finalSha256:finalized.finalSha256,delivered,
    narration:NARRATION,narrationSha256:prepared.narrationSha256,visibleChangedSlides:visible,
    noteChangedSlides:Object.keys(notes).map(Number),closure,notesGeometry,
    tables:before.reduce((sum,slide)=>sum+slide.tables.length,0),tableOwners,chartOwner:31,
    renderedSlides:44,unchangedPreviewSlides:44-visible.length,previewDifferences,
    packageFindings:finalized.packageIntegrity.findingCount,layoutFindings:finalized.presentationLayout.findingCount,
    all44NotesSynchronized:true,pacing:pacing(story),
    limits:['Timing is calculated, not rehearsed.','Main owns native PowerPoint review, guide, Q&A, package and distribution.',
      'No scientific changes, app/model/demo operation, browser, provider, GPU or Git action.']};
  await writeJson(BUILD+'/proof.json',proof);
  console.log(JSON.stringify(proof));
}

async function main() {
  assert.equal(sha(await fs.readFile(SOURCE)),SOURCE_SHA);
  const story=alignedStory();
  assert.equal(story.slides.length,44);
  if (process.argv[2]==='--prepare') await prepare(story);
  else if (process.argv[2]==='--build') await build(story);
  else throw new Error('Use --prepare for source inspection, then --build after the one edit marker.');
}
main().catch(error=>{console.error(error);process.exitCode=1;});
