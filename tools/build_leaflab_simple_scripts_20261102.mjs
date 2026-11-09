import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {FileBlob, PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {ROOT, SOURCE, SOURCE_SHA, NARRATION, BUILD, OUTPUT, loadNarration, pacing, notesText, memberMarkdown, memberPath, memoryMarkdown, memoryPath, demoMarkdown, demoPath} from './leaflab_simple_scripts_20261102.mjs';

// Main approved the full reading plus the two exact final C corrections.
const APPROVED_NARRATION_SHA = 'faaaab98b4cc39e586a0b5b7b93ce8ac69f7756467a6b55c79bc826cf937ed0c';
const SKILL = '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const PYTHON = '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3';
process.env.RUNTIME_NODE_MODULES ??= '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules';
process.env.RUNTIME_NODE ??= '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node';
process.env.RUNTIME_PYTHON ??= PYTHON;
process.env.RUNTIME_BIN_DIR ??= '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override';
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const withoutNotes = ({notes, ...rest}) => rest;

async function main() {
  const narration = loadNarration();
  assert.equal(narration.narrationSha256, APPROVED_NARRATION_SHA, 'export only the reviewed narration');
  assert.equal(sha(await fs.readFile(SOURCE)), SOURCE_SHA, 'accepted source identity');
  const companions = [1, 2, 3].map(memberPath).concat(memoryPath, demoPath);
  for (const file of [OUTPUT, ...companions]) await assert.rejects(fs.access(file), 'preserve existing output: ' + file);
  await fs.mkdir(BUILD);
  await fs.mkdir(path.join(BUILD, 'rendered'));
  const presentation = await PresentationFile.importPptx(await FileBlob.load(SOURCE));
  assert.equal(presentation.slides.items.length, 50);
  const before = presentation.slides.items.map(slide => slide.toSnapshot());
  for (const page of narration.slides) {
    const slide = presentation.slides.items[page.n - 1];
    const citations = before[page.n - 1].notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0];
    assert.ok(citations, 'preserved citation block ' + page.n);
    assert.equal(before[page.n - 1].hidden, page.backup);
    slide.speakerNotes.text = notesText(narration, page, citations);
    assert.deepEqual(withoutNotes(slide.toSnapshot()), withoutNotes(before[page.n - 1]), 'notes-only public API edit ' + page.n);
  }
  const raw = path.join(BUILD, 'simple.raw.pptx'), adapted = path.join(BUILD, 'simple.notes.pptx'), packaged = path.join(BUILD, 'simple.package.pptx');
  await (await PresentationFile.exportPptx(presentation)).save(raw);
  const runPython = (tool, args) => JSON.parse(execFileSync(PYTHON, ['-B', fileURLToPath(new URL(tool, import.meta.url)), ...args], {encoding: 'utf8', env: {...process.env, PYTHONDONTWRITEBYTECODE: '1'}}));
  const notesGeometry = runPython('./repair_live_first_notes_20261101.py', [raw, adapted]);
  const custody = runPython('./preserve_leaflab_visual_parts_20261102.py', [SOURCE, adapted, packaged, SOURCE_SHA]);
  const tableOwners = before.flatMap((slide, i) => slide.tables.length ? [i + 1] : []);
  const finalized = await finalizePresentation({
    workspaceDir: ROOT, candidatePath: packaged, finalPath: OUTPUT, explicitTotalSlideCount: 50,
    requiredNativeTableOwnerSlides: tableOwners, requiredNativeChartOwnerSlides: [31], requiredEmbeddedWorkbookChartOwnerSlides: [31],
    materializeLiteralChartWorkbooks: false, nativeChartTargetApplication: 'portable',
    fontPolicy: {basis: 'reference', families: ['Instrument Serif', 'Instrument Sans'], referencePath: SOURCE, referenceSha256: SOURCE_SHA},
    pythonExecutable: PYTHON,
    integrityValidatorPath: path.join(SKILL, 'container_tools/inspect_presentation_package_integrity.py'),
    layoutValidatorPath: path.join(SKILL, 'container_tools/inspect_presentation_layout_geometry.py'),
    layoutArgs: ['--expected-slide-size-emu', '12192000,6858000', '--validate-bullet-geometry', '--validate-heading-fit', ...tableOwners.flatMap(n => ['--require-native-table-slide', String(n)])],
    verifyArtifactToolImport: true, receiptPath: path.join(BUILD, path.basename(OUTPUT) + '.validation.json')
  });
  console.log('Notes-only package finalized; rendering the unchanged visible slides from the final file.');
  const finalPresentation = await PresentationFile.importPptx(await FileBlob.load(OUTPUT));
  for (const [i, slide] of finalPresentation.slides.items.entries()) {
    const stem = path.join(BUILD, 'rendered', `slide-${String(i + 1).padStart(2, '0')}`);
    const png = await finalPresentation.export({slide, format: 'png', scale: 1.25});
    await fs.writeFile(stem + '.png', new Uint8Array(await png.arrayBuffer()), {flag: 'wx'});
    await fs.writeFile(stem + '.layout.json', await (await slide.export({format: 'layout'})).text(), {flag: 'wx'});
    if ((i + 1) % 10 === 0) console.log(`Rendered ${i + 1}/50`);
  }
  for (const member of [1, 2, 3]) await fs.writeFile(memberPath(member), memberMarkdown(narration, member), {flag: 'wx'});
  await fs.writeFile(memoryPath, memoryMarkdown(narration), {flag: 'wx'});
  await fs.writeFile(demoPath, demoMarkdown(narration), {flag: 'wx'});
  const proof = {source: SOURCE, sourceSha256: SOURCE_SHA, narration: NARRATION, narrationSha256: narration.narrationSha256,
    candidate: OUTPUT, sha256: finalized.finalSha256, bytes: finalized.byteCount, companions, notesGeometry, custody, pacing: pacing(narration),
    packageFindings: finalized.packageIntegrity.findingCount, layoutFindings: finalized.presentationLayout.findingCount,
    limits: ['Main owns native PowerPoint/distribution.', 'Pacing is calculated, not measured.', 'No app/model/browser/provider/Git action or new scientific result.']};
  await fs.writeFile(path.join(BUILD, 'proof.json'), JSON.stringify(proof, null, 2), {flag: 'wx'});
  console.log(JSON.stringify(proof));
}
main().catch(error => { console.error(error); process.exitCode = 1; });
