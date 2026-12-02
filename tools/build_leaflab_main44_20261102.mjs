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

const ROOT = '/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const BUILD = ROOT + '/.main44-20261102';
const SOURCE = '/Users/virayatta/Downloads/LeafLab_Simple_Scripts_50_Slides_2026-11-02.pptx';
const SOURCE_SHA = '96e41b875805eb602d68393eb1cb7288c235aa3fe8ff72b59672ac890a5ffcdc';
const NAME = 'LeafLab_Main_Presentation_44_Slides_2026-11-02.pptx';
const OUTPUT = ROOT + '/output/' + NAME;
const DELIVERY = '/Users/virayatta/Downloads/' + NAME;
const SKILL = '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const RUNTIME = '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies';
const PYTHON = RUNTIME + '/python/bin/python3';
process.env.RUNTIME_NODE_MODULES ??= RUNTIME + '/node/node_modules';
process.env.RUNTIME_NODE ??= RUNTIME + '/node/bin/node';
process.env.RUNTIME_PYTHON ??= PYTHON;
process.env.RUNTIME_BIN_DIR ??= RUNTIME + '/bin/override';
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');

async function main() {
  const resumeRawSha = process.argv[2] === '--resume-export' ? process.argv[3] : undefined;
  assert.equal(sha(await fs.readFile(SOURCE)), SOURCE_SHA);
  for (const file of [OUTPUT, DELIVERY]) await assert.rejects(fs.access(file), 'preserve existing path: ' + file);
  const reference = ROOT + '/.simple-scripts-20261102';
  assert.equal(JSON.parse(await fs.readFile(reference + '/proof.json', 'utf8')).sha256, SOURCE_SHA);
  if (!resumeRawSha) {
    await fs.mkdir(BUILD);
    await fs.mkdir(BUILD + '/rendered');
  }
  const presentation = await PresentationFile.importPptx(await FileBlob.load(SOURCE));
  assert.equal(presentation.slides.items.length, 50);
  const before = presentation.slides.items.map(slide => slide.toSnapshot());
  const inspected = await presentation.inspect({select: '$.slides[*]', include: ['id', 'index', 'title']});
  const keep = inspected.records.slice(0, 44).map(slide => slide.id);
  assert.equal(keep.length, 44);
  assert.deepEqual(before.slice(44).map(slide => slide.hidden), [true, true, true, true, true, true]);
  // Public Artifact Tool owns the deletion. The package adapter preserves the
  // source's unaffected bytes instead of accepting unrelated exporter rewrites.
  presentation.slides.keep(keep);
  assert.deepEqual(presentation.slides.items.map(slide => slide.toSnapshot()), before.slice(0, 44));
  const raw = BUILD + '/main44.raw.pptx', packaged = BUILD + '/main44.package.pptx';
  if (resumeRawSha) {
    assert.equal(sha(await fs.readFile(raw)), resumeRawSha, 'reuse only the verified public export');
    const exported = await PresentationFile.importPptx(await FileBlob.load(raw));
    assert.equal(exported.slides.items.length, 44);
    assert.deepEqual(exported.slides.items.map(slide => slide.speakerNotes.text), before.slice(0, 44).map(slide => slide.notes.text));
  } else {
    await (await PresentationFile.exportPptx(presentation)).save(raw);
  }
  const closure = JSON.parse(execFileSync(PYTHON, ['-B', fileURLToPath(new URL('./retain_leaflab_main_parts_20261102.py', import.meta.url)), SOURCE, raw, packaged, SOURCE_SHA], {
    encoding: 'utf8', env: {...process.env, PYTHONDONTWRITEBYTECODE: '1'}
  }));
  const tableOwners = before.slice(0, 44).flatMap((slide, i) => slide.tables.length ? [i + 1] : []);
  const finalized = await finalizePresentation({
    workspaceDir: ROOT, candidatePath: packaged, finalPath: OUTPUT, explicitTotalSlideCount: 44,
    requiredNativeTableOwnerSlides: tableOwners, requiredNativeChartOwnerSlides: [31], requiredEmbeddedWorkbookChartOwnerSlides: [31],
    materializeLiteralChartWorkbooks: false, nativeChartTargetApplication: 'powerpoint',
    fontPolicy: {basis: 'reference', families: ['Instrument Serif', 'Instrument Sans'], referencePath: SOURCE, referenceSha256: SOURCE_SHA},
    pythonExecutable: PYTHON,
    integrityValidatorPath: SKILL + '/container_tools/inspect_presentation_package_integrity.py',
    layoutValidatorPath: SKILL + '/container_tools/inspect_presentation_layout_geometry.py',
    layoutArgs: ['--expected-slide-size-emu', '12192000,6858000', '--validate-bullet-geometry', '--validate-heading-fit', ...tableOwners.flatMap(n => ['--require-native-table-slide', String(n)])],
    verifyArtifactToolImport: true, receiptPath: BUILD + '/' + NAME + '.validation.json'
  });
  assert.ok((await fs.readFile(OUTPUT)).equals(await fs.readFile(packaged)), 'finalizer retains the verified closure');
  const finalPresentation = await PresentationFile.importPptx(await FileBlob.load(OUTPUT));
  assert.equal(finalPresentation.slides.items.length, 44);
  assert.deepEqual(finalPresentation.slides.items.map(slide => slide.speakerNotes.text), before.slice(0, 44).map(slide => slide.notes.text));
  const previewDifferences = [];
  for (const [i, slide] of finalPresentation.slides.items.entries()) {
    const filename = `slide-${String(i + 1).padStart(2, '0')}.png`;
    const png = Buffer.from(await (await finalPresentation.export({slide, format: 'png', scale: 1.25})).arrayBuffer());
    await fs.writeFile(BUILD + '/rendered/' + filename, png, {flag: 'wx'});
    const prior = await fs.readFile(reference + '/rendered/' + filename);
    if (!png.equals(prior)) {
      const a = PNG.sync.read(prior), b = PNG.sync.read(png);
      assert.equal(b.width, a.width); assert.equal(b.height, a.height);
      let changedPixels = 0, maxChannelDelta = 0;
      for (let j = 0; j < a.data.length; j += 4) {
        let changed = false;
        for (let channel = 0; channel < 4; channel++) {
          const delta = Math.abs(a.data[j + channel] - b.data[j + channel]);
          changed ||= delta !== 0; maxChannelDelta = Math.max(maxChannelDelta, delta);
        }
        if (changed) changedPixels++;
      }
      assert.ok(maxChannelDelta <= 1, 'unintended visual difference on retained slide ' + (i + 1));
      previewDifferences.push({slide: i + 1, changedPixels, maxChannelDelta});
    }
    if ((i + 1) % 10 === 0 || i === 43) console.log(`Rendered and compared ${i + 1}/44`);
  }
  await fs.copyFile(OUTPUT, DELIVERY, constants.COPYFILE_EXCL);
  assert.equal(sha(await fs.readFile(DELIVERY)), finalized.finalSha256);
  assert.equal(sha(await fs.readFile(SOURCE)), SOURCE_SHA, 'source remains unchanged');
  const proof = {
    source: SOURCE, sourceSha256: SOURCE_SHA, final: DELIVERY, finalSha256: finalized.finalSha256, bytes: finalized.byteCount,
    operation: 'Public Artifact Tool import / slides.keep(first 44 inspected IDs) / export / source-preserving closure / finalizer',
    orderedRetainedSlides: inspected.records.slice(0, 44), removedSlides: inspected.records.slice(44),
    closure, packageFindings: finalized.packageIntegrity.findingCount, layoutFindings: finalized.presentationLayout.findingCount,
    tableOwners, tables: before.slice(0, 44).reduce((sum, slide) => sum + slide.tables.length, 0),
    renderedSlides: 44, all44NotesMatchSource: true, previewDifferences,
    limits: ['Main owns native PowerPoint and Q&A PDF.', 'No scientific/content/notes change; removal only.', 'No browser, app/model runtime, training, GPU, provider or Git action.']
  };
  await fs.writeFile(BUILD + '/proof.json', JSON.stringify(proof, null, 2), {flag: 'wx'});
  console.log(JSON.stringify({...proof, orderedRetainedSlides: '44 ordered IDs/titles in proof.json', removedSlides: 'six inspected IDs/titles in proof.json'}));
}
main().catch(error => { console.error(error); process.exitCode = 1; });
