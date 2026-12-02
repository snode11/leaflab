import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {FileBlob, PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {SOURCE, SOURCE_SHA, BUILD, OUTPUT, SPEECH_20261102, VISIBLE_REPLACEMENTS, apply20261102, member20261102, memberPath, operatorPath, demoText20261102, operator20261102, timing20261102} from './leaflab_presentation_20261102.mjs';

const SKILL = '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const PYTHON = '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3';
const WORKSPACE = '/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
process.env.RUNTIME_NODE_MODULES ??= '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules';
process.env.RUNTIME_NODE ??= '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node';
process.env.RUNTIME_PYTHON ??= PYTHON;
process.env.RUNTIME_BIN_DIR ??= '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override';
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const saveBlob = async (file, blob) => fs.writeFile(file, new Uint8Array(await blob.arrayBuffer()), {flag: 'wx'});

function readback(presentation) {
  return presentation.slides.items.map(slide => {
    const snapshot = slide.toSnapshot();
    snapshot.tableData = snapshot.tables.map((table, i) => Array.from({length: table.rows}, (_, row) => Array.from({length: table.cols}, (_, col) => slide.tables.items[i].getCell(row, col).value)));
    snapshot.chartData = slide.charts.items.map(chart => ({categories: chart.categories, series: chart.series.items.map(series => ({name: series.name, values: series.values}))}));
    snapshot.boundConnectors = slide.shapes.items.filter(shape => shape.connector).map(shape => ({...shape.connector, head: shape.connectorHead, tail: shape.connectorTail}));
    return snapshot;
  });
}

function checkPreservedObjects(before, after) {
  for (const page of SPEECH_20261102) {
    const a = before[page.n - 1], b = after[page.n - 1];
    assert.equal(b.aid, a.aid, 'same slide and order ' + page.n);
    assert.deepEqual(b.tableData, a.tableData, 'exact tables ' + page.n);
    assert.deepEqual(b.chartData, a.chartData, 'exact chart values ' + page.n);
    assert.deepEqual(b.boundConnectors, a.boundConnectors, 'connector endpoints ' + page.n);
    assert.deepEqual(b.images, a.images, 'photos ' + page.n);
    assert.deepEqual(b.shapes.map(s => [s.aid, s.frame, s.geometry]), a.shapes.map(s => [s.aid, s.frame, s.geometry]), 'shape geometry ' + page.n);
    assert.deepEqual(b.tables.map(t => [t.aid, t.frame]), a.tables.map(t => [t.aid, t.frame]), 'table geometry ' + page.n);
    const expectedText = a.shapes.map(shape => (VISIBLE_REPLACEMENTS[page.n] || []).find(([old]) => old === shape.text)?.[1] ?? shape.text);
    assert.deepEqual(b.shapes.map(shape => shape.text), expectedText, 'only approved visible wording ' + page.n);
    assert.equal(b.notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0], a.notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0], 'citations ' + page.n);
    if (![29, 41].includes(page.n)) assert.equal(b.notes.text, a.notes.text, 'unchanged narration ' + page.n);
    assert.equal(b.hidden, page.backup, 'hidden ' + page.n);
  }
  assert.equal(after.reduce((sum, slide) => sum + slide.tables.length, 0), 17);
  assert.equal(after.reduce((sum, slide) => sum + slide.charts.length, 0), 1);
  assert.equal(after.reduce((sum, slide) => sum + slide.boundConnectors.length, 0), 50);
}

async function main() {
  assert.equal(sha(await fs.readFile(SOURCE)), SOURCE_SHA, 'accepted Ready source changed');
  for (const file of [OUTPUT, operatorPath, ...[1, 2, 3].map(memberPath)]) {
    await assert.rejects(fs.access(file), 'preserve any existing output: ' + file);
  }
  await fs.mkdir(BUILD);
  const rendered = path.join(BUILD, 'rendered');
  await fs.mkdir(rendered);
  const presentation = await PresentationFile.importPptx(await FileBlob.load(SOURCE));
  assert.equal(presentation.slides.items.length, 50);
  assert.equal(presentation.masters.items.length, 2);
  const template = {masters: presentation.masters.items.map(x => ({id: x.id, name: x.name})), layouts: presentation.layouts.items.map(x => ({id: x.id, name: x.name, slots: x.placeholders.summary()}))};
  const before = readback(presentation);
  const changes = apply20261102(presentation);
  const after = readback(presentation);
  checkPreservedObjects(before, after);
  assert.deepEqual(changes.filter(p => p.notesChanged).map(p => p.slide), [29, 41]);
  console.log('Fifty-page content, native objects and citation checks passed; exporting bounded edits.');

  const raw = path.join(BUILD, 'presentation.raw.pptx');
  const adapted = path.join(BUILD, 'presentation.notes.pptx');
  const packaged = path.join(BUILD, 'presentation.package.pptx');
  await (await PresentationFile.exportPptx(presentation)).save(raw);
  const notesTool = fileURLToPath(new URL('./repair_live_first_notes_20261101.py', import.meta.url));
  const notesAdapter = JSON.parse(execFileSync(PYTHON, ['-B', notesTool, raw, adapted], {encoding: 'utf8', env: {...process.env, PYTHONDONTWRITEBYTECODE: '1'}}));
  const chartTool = fileURLToPath(new URL('./restore_leaflab_chart_workbook_20261101.py', import.meta.url));
  const chartPreservation = JSON.parse(execFileSync(PYTHON, ['-B', chartTool, SOURCE, adapted, packaged, SOURCE_SHA], {encoding: 'utf8', env: {...process.env, PYTHONDONTWRITEBYTECODE: '1'}}));
  const tableOwners = after.flatMap((slide, i) => slide.tables.length ? [i + 1] : []);
  const finalized = await finalizePresentation({
    workspaceDir: WORKSPACE, candidatePath: packaged, finalPath: OUTPUT, explicitTotalSlideCount: 50,
    requiredNativeTableOwnerSlides: tableOwners, requiredNativeChartOwnerSlides: [31],
    materializeLiteralChartWorkbooks: false, nativeChartTargetApplication: 'portable',
    requiredEmbeddedWorkbookChartOwnerSlides: [31],
    fontPolicy: {basis: 'reference', families: ['Instrument Serif', 'Instrument Sans'], referencePath: SOURCE, referenceSha256: SOURCE_SHA},
    pythonExecutable: PYTHON,
    integrityValidatorPath: path.join(SKILL, 'container_tools/inspect_presentation_package_integrity.py'),
    layoutValidatorPath: path.join(SKILL, 'container_tools/inspect_presentation_layout_geometry.py'),
    layoutArgs: ['--expected-slide-size-emu', '12192000,6858000', '--validate-bullet-geometry', '--validate-heading-fit', ...tableOwners.flatMap(n => ['--require-native-table-slide', String(n)])],
    verifyArtifactToolImport: true,
    receiptPath: path.join(BUILD, path.basename(OUTPUT) + '.validation.json')
  });

  console.log('Editable deck finalized; rendering a fresh import of all fifty slides.');
  const finalPresentation = await PresentationFile.importPptx(await FileBlob.load(OUTPUT));
  for (const [i, slide] of finalPresentation.slides.items.entries()) {
    const stem = `slide-${String(i + 1).padStart(2, '0')}`;
    await saveBlob(path.join(rendered, stem + '.png'), await finalPresentation.export({slide, format: 'png', scale: 1.25}));
    await fs.writeFile(path.join(rendered, stem + '.layout.json'), await (await slide.export({format: 'layout'})).text(), {flag: 'wx'});
    if ((i + 1) % 10 === 0) console.log(`Rendered ${i + 1}/50`);
  }
  const scripts = [1, 2, 3].map(memberPath);
  for (const member of [1, 2, 3]) await fs.writeFile(memberPath(member), member20261102(member), {flag: 'wx'});
  await fs.writeFile(operatorPath, '# LeafLab five-minute operator route\n\n2 November 2026. Companion to the updated editable deck.\n\n' + demoText20261102() + '\n\n' + operator20261102(), {flag: 'wx'});
  const proof = {
    assignment: 'Whole demo and presentation audit / presentation owner / 2026-11-02',
    source: SOURCE, sourceSha256: SOURCE_SHA, candidate: OUTPUT, sha256: finalized.finalSha256, bytes: finalized.byteCount,
    slides: 50, main: 44, hidden: [45, 46, 47, 48, 49, 50], nativeTables: 17, nativeCharts: 1, boundConnectors: 50,
    template, changes, notesAdapter, chartPreservation, plannedSeconds: timing20261102().total, demoSeconds: 300, tableOwners,
    packageFindings: finalized.packageIntegrity.findingCount, layoutFindings: finalized.presentationLayout.findingCount,
    scripts, operator: operatorPath,
    limits: ['Main retains final browser and native PowerPoint checks and distribution.', 'No runtime/model/browser or new scientific validation was performed by Presentation.', 'Timing is planned, not a measured rehearsal.']
  };
  for (const [name, data] of Object.entries({proof, before, after})) {
    await fs.writeFile(path.join(BUILD, name + '.json'), JSON.stringify(data, null, 2), {flag: 'wx'});
  }
  console.log(JSON.stringify({candidate: OUTPUT, sha256: proof.sha256, bytes: proof.bytes, packageFindings: proof.packageFindings, layoutFindings: proof.layoutFindings, rendered: 50, scripts, operator: operatorPath}));
}

main().catch(error => { console.error(error); process.exitCode = 1; });
