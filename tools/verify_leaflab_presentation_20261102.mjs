import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {PNG} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/pngjs/lib/png.js';
import {SOURCE, SOURCE_SHA, BUILD, OUTPUT, SPEECH_20261102, VISIBLE_REPLACEMENTS, notes20261102, member20261102, memberPath, operatorPath, demoText20261102, operator20261102, timing20261102} from './leaflab_presentation_20261102.mjs';

const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const cache = new Map();
function part(file, name) {
  const key = file + '::' + name;
  if (!cache.has(key)) cache.set(key, execFileSync('unzip', ['-p', file, name]));
  return cache.get(key);
}
const xml = (file, name) => part(file, name).toString('utf8');
const names = file => execFileSync('unzip', ['-Z1', file], {encoding: 'utf8'}).trim().split('\n');
// Export regenerates relationship IDs and image creation UUIDs. Resolve every
// relationship to its entire record and normalize only those nonvisual UUIDs;
// native shape IDs, endpoints, targets, styling and geometry remain exact.
function resolvedPart(file, name) {
  const value = xml(file, name).replace(/(<a16:creationId\b[^>]*\bid=)"\{[0-9A-F-]+\}"/gu, '$1"creation-uuid"');
  if (name.endsWith('.rels')) return value.replace(/\bId="[^"]*"/gu, 'Id="resolved"');
  if (!/\br:(?:id|embed|link)="/u.test(value)) return value;
  const relName = path.posix.join(path.posix.dirname(name), '_rels', path.posix.basename(name) + '.rels');
  const records = new Map([...xml(file, relName).matchAll(/<Relationship\b[^>]*\/>/gu)].map(match => {
    const id = match[0].match(/\bId="([^"]+)"/u)?.[1];
    assert.ok(id, 'relationship has an ID');
    return [id, match[0].replace(/\bId="[^"]*"/u, 'Id="resolved"')];
  }));
  return value.replace(/\br:(id|embed|link)="([^"]*)"/gu, (_, attr, id) => {
    assert.ok(records.has(id), 'unresolved relationship ' + name + '/' + id);
    return 'r:' + attr + '=' + JSON.stringify(records.get(id));
  });
}
const decode = value => value.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');
function text(value) {
  return [...value.matchAll(/<a:p(?:\s[^>]*)?>([\s\S]*?)<\/a:p>/gu)].map(p => [...p[1].matchAll(/<a:t(?:\s[^>]*)?>([\s\S]*?)<\/a:t>|<a:br\s*\/?\s*>/gu)].map(m => m[1] === undefined ? '\n' : decode(m[1])).join('')).filter(Boolean).join('\n');
}
function shapes(value) {
  return [...value.matchAll(/<p:sp(?:\s[^>]*)?>([\s\S]*?)<\/p:sp>/gu)].map(m => ({name: decode(m[1].match(/<p:cNvPr\b[^>]*\bname="([^"]*)"/u)?.[1] || ''), text: text(m[1])}));
}
const normalize = value => value.replace(/\s+/gu, ' ').trim();
const tableText = value => [...value.matchAll(/<a:tbl>([\s\S]*?)<\/a:tbl>/gu)].map(m => text(m[1]));
const endpointTuples = value => [...value.matchAll(/<p:cxnSp>([\s\S]*?)<\/p:cxnSp>/gu)].map(m => ['stCxn', 'endCxn'].map(tag => m[1].match(new RegExp('<a:' + tag + '\\b[^>]*'))?.[0].match(/(?:id|idx)="[^"]*"/gu)));
const sourceNames = names(SOURCE), outputNames = names(OUTPUT);
assert.equal(sha(await fs.readFile(SOURCE)), SOURCE_SHA);
const counts = {
  slides: outputNames.filter(n => /^ppt\/slides\/slide\d+\.xml$/u.test(n)).length,
  masters: outputNames.filter(n => /^ppt\/slideMasters\/slideMaster\d+\.xml$/u.test(n)).length,
  layouts: outputNames.filter(n => /^ppt\/slideLayouts\/slideLayout\d+\.xml$/u.test(n)).length,
  workbooks: outputNames.filter(n => n.endsWith('.xlsx')).length
};
assert.deepEqual(counts, {slides: 50, masters: 2, layouts: 11, workbooks: 1});

const nativeMap = [], hidden = [], changedVisible = [], changedNotes = [], changedRenders = [], previewDifferences = [];
let tables = 0, connectors = 0;
for (const page of SPEECH_20261102) {
  const before = xml(SOURCE, `ppt/slides/slide${page.n}.xml`), after = xml(OUTPUT, `ppt/slides/slide${page.n}.xml`);
  const expected = shapes(before);
  for (const shape of expected) {
    for (const [old, value] of VISIBLE_REPLACEMENTS[page.n] || []) if (shape.text === old) shape.text = value;
  }
  assert.deepEqual(shapes(after), expected, 'all visible words ' + page.n);
  let expectedNative = resolvedPart(SOURCE, `ppt/slides/slide${page.n}.xml`);
  for (const [old, value] of VISIBLE_REPLACEMENTS[page.n] || []) expectedNative = expectedNative.replace(old, value);
  assert.ok(resolvedPart(OUTPUT, `ppt/slides/slide${page.n}.xml`) === expectedNative, 'all native content/style/geometry ' + page.n);
  if (JSON.stringify(shapes(after)) !== JSON.stringify(shapes(before))) changedVisible.push(page.n);
  assert.deepEqual(tableText(after), tableText(before), 'exact tables ' + page.n);
  const beforeNotes = text(xml(SOURCE, `ppt/notesSlides/notesSlide${page.n}.xml`));
  const afterNotes = text(xml(OUTPUT, `ppt/notesSlides/notesSlide${page.n}.xml`));
  const citations = beforeNotes.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0];
  assert.ok(citations, 'citations ' + page.n);
  assert.equal(normalize(afterNotes), normalize(notes20261102(page, citations)), 'complete notes ' + page.n);
  if (normalize(afterNotes) !== normalize(beforeNotes)) changedNotes.push(page.n);
  assert.deepEqual(endpointTuples(after), endpointTuples(before), 'native connector endpoints ' + page.n);
  const pageConnectors = [...after.matchAll(/<p:cxnSp>([\s\S]*?)<\/p:cxnSp>/gu)];
  for (const connector of pageConnectors) {
    assert.match(connector[1], /<a:stCxn\b/u);
    assert.match(connector[1], /<a:endCxn\b/u);
  }
  const pageTables = tableText(after).length;
  tables += pageTables;
  connectors += pageConnectors.length;
  if (/<p:sld\b[^>]*\bshow="(?:0|false)"/u.test(after)) hidden.push(page.n);
  const previewName = `slide-${String(page.n).padStart(2, '0')}.png`;
  const preview = await fs.readFile(`${BUILD}/rendered/${previewName}`);
  assert.equal(preview.readUInt32BE(16), 1600);
  assert.equal(preview.readUInt32BE(20), 900);
  const sourcePreview = await fs.readFile('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.live-first-20261101/rendered/' + previewName);
  if (!preview.equals(sourcePreview)) {
    changedRenders.push(page.n);
    const a = PNG.sync.read(sourcePreview), b = PNG.sync.read(preview);
    let pixels = 0, maxChannelDelta = 0;
    for (let offset = 0; offset < a.data.length; offset += 4) {
      let changed = false;
      for (let channel = 0; channel < 4; channel++) {
        const delta = Math.abs(a.data[offset + channel] - b.data[offset + channel]);
        changed ||= delta !== 0;
        maxChannelDelta = Math.max(maxChannelDelta, delta);
      }
      if (changed) pixels++;
    }
    if (page.n !== 41) assert.ok(maxChannelDelta <= 1, 'unapproved visible rendering change ' + page.n);
    previewDifferences.push({slide: page.n, pixels, maxChannelDelta});
  }
  nativeMap.push({slide: page.n, tables: pageTables, connectors: pageConnectors.length, photos: (after.match(/<p:pic>/gu) || []).length, renderSha256: sha(preview)});
}
assert.deepEqual(changedVisible, [41]);
assert.deepEqual(changedNotes, [29, 41]);
assert.deepEqual(hidden, [45, 46, 47, 48, 49, 50]);
assert.equal(tables, 17);
assert.equal(connectors, 50);
const chartParts = sourceNames.filter(n => /^ppt\/(?:slides\/)?charts\/chart\d+\.xml$/u.test(n));
assert.equal(chartParts.length, 1);
const preservedParts = sourceNames.filter(n => n.endsWith('.xlsx') || /charts\/_rels\/.*\.rels$/u.test(n) || n.includes('/media/'));
for (const name of chartParts.concat(preservedParts)) assert.ok(part(SOURCE, name).equals(part(OUTPUT, name)), 'verbatim chart/workbook/media ' + name);
for (const name of sourceNames.filter(n => /^ppt\/(?:slideMasters|slideLayouts)\//u.test(n))) {
  assert.equal(resolvedPart(OUTPUT, name), resolvedPart(SOURCE, name), 'template and relationship targets ' + name);
}
for (const member of [1, 2, 3]) assert.equal(await fs.readFile(memberPath(member), 'utf8'), member20261102(member));
assert.equal(await fs.readFile(operatorPath, 'utf8'), '# LeafLab five-minute operator route\n\n2 November 2026. Companion to the updated editable deck.\n\n' + demoText20261102() + '\n\n' + operator20261102());
assert.equal(timing20261102().total, 1380);
const note41 = text(xml(OUTPUT, 'ppt/notesSlides/notesSlide41.xml'));
assert.ok(note41.length < 4350, 'native demo note ' + note41.length);
const proof = JSON.parse(await fs.readFile(BUILD + '/proof.json', 'utf8'));
assert.equal(proof.sha256, sha(await fs.readFile(OUTPUT)));
assert.equal(proof.packageFindings, 0);
assert.equal(proof.layoutFindings, 0);
const sourceProof = JSON.parse(await fs.readFile('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.live-first-20261101/proof.json', 'utf8'));
assert.equal(sourceProof.sha256, SOURCE_SHA, 'source preview custody');
const report = {
  candidate: OUTPUT, sha256: proof.sha256, counts, main: 44, hidden, tables, connectors,
  all50VisibleTextsExact: true, all50NotesAndSourcesExact: true, allTablesExact: true,
  originalChartWorkbookAndMediaByteIdentical: true, nativeSlideStylingAndGeometryPreserved: true,
  mastersLayoutsAndRelationshipTargetsPreserved: true,
  changedVisible, changedNotes, changedRenders, unchangedRenderCount: 50 - changedRenders.length,
  previewDifferences,
  notes41Characters: note41.length, plannedSeconds: 1380, demoSeconds: 300, nativeMap,
  limits: ['Artifact previews, not native PowerPoint/projector acceptance.', 'No new scientific review or inference.']
};
const reportPath = BUILD + '/verification.json', serializedReport = JSON.stringify(report, null, 2);
try {
  // A repeat verification remains read-only when the frozen proof already exists.
  assert.equal(await fs.readFile(reportPath, 'utf8'), serializedReport, 'existing proof matches fresh verification');
} catch (error) {
  if (error.code !== 'ENOENT') throw error;
  await fs.writeFile(reportPath, serializedReport, {flag: 'wx'});
}
console.log(JSON.stringify({...report, nativeMap: '50 page records in verification.json'}));
