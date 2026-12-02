import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {PNG} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/pngjs/lib/png.js';
import {SOURCE, SOURCE_SHA, BUILD, OUTPUT, loadNarration, pacing, notesText, memberMarkdown, memberPath, memoryMarkdown, memoryPath, demoMarkdown, demoPath} from './leaflab_simple_scripts_20261102.mjs';

const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const cache = new Map();
function part(file, name) {
  const key = file + '::' + name;
  // unzip treats its member argument as a pattern even without a shell.
  const memberPattern = name.replace(/[\[\]*?]/gu, '\\$&');
  if (!cache.has(key)) cache.set(key, execFileSync('unzip', ['-p', file, memberPattern]));
  return cache.get(key);
}
const names = file => execFileSync('unzip', ['-Z1', file], {encoding: 'utf8'}).trim().split('\n');
const decode = value => value.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');
function text(xml) {
  return [...xml.matchAll(/<a:p(?:\s[^>]*)?>([\s\S]*?)<\/a:p>/gu)].map(p => [...p[1].matchAll(/<a:t(?:\s[^>]*)?>([\s\S]*?)<\/a:t>|<a:br\s*\/?\s*>/gu)].map(m => m[1] === undefined ? '\n' : decode(m[1])).join('')).filter(Boolean).join('\n');
}
const normalize = value => value.replace(/\s+/gu, ' ').trim();
const source = loadNarration(), proof = JSON.parse(await fs.readFile(BUILD + '/proof.json', 'utf8'));
assert.equal(sha(await fs.readFile(SOURCE)), SOURCE_SHA);
assert.equal(source.narrationSha256, proof.narrationSha256, 'exact reviewed wording');
assert.equal(sha(await fs.readFile(OUTPUT)), proof.sha256, 'durable final copy');
const sourceNames = names(SOURCE), outputNames = names(OUTPUT);
assert.deepEqual(outputNames, sourceNames, 'no added or removed package parts');
const changedParts = [], noteLengths = [], hidden = [], previewDifferences = [];
let unchangedParts = 0, tables = 0, connectors = 0;
for (const name of sourceNames) {
  if (/^ppt\/notesSlides\/notesSlide\d+\.xml$/u.test(name)) {
    if (!part(SOURCE, name).equals(part(OUTPUT, name))) changedParts.push(name);
  } else {
    assert.ok(part(SOURCE, name).equals(part(OUTPUT, name)), 'verbatim non-note part ' + name);
    unchangedParts++;
  }
}
assert.equal(changedParts.length, 50);
for (const page of source.slides) {
  const name = `ppt/notesSlides/notesSlide${page.n}.xml`;
  const before = text(part(SOURCE, name).toString('utf8')), after = text(part(OUTPUT, name).toString('utf8'));
  const citations = before.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0];
  assert.ok(citations, 'source citation ' + page.n);
  assert.equal(after.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0], citations, 'verbatim citation text ' + page.n);
  assert.equal(normalize(after), normalize(notesText(source, page, citations)), 'complete approved note ' + page.n);
  noteLengths.push({slide: page.n, characters: after.length});
  const slideXml = part(OUTPUT, `ppt/slides/slide${page.n}.xml`).toString('utf8');
  if (/<p:sld\b[^>]*\bshow="(?:0|false)"/u.test(slideXml)) hidden.push(page.n);
  tables += (slideXml.match(/<a:tbl>/gu) || []).length;
  connectors += (slideXml.match(/<p:cxnSp>/gu) || []).length;
  const pngName = `slide-${String(page.n).padStart(2, '0')}.png`;
  const preview = await fs.readFile(BUILD + '/rendered/' + pngName);
  assert.equal(preview.readUInt32BE(16), 1600); assert.equal(preview.readUInt32BE(20), 900);
  const reference = await fs.readFile('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.whole-presentation-20261102/rendered/' + pngName);
  if (!preview.equals(reference)) {
    const a = PNG.sync.read(reference), b = PNG.sync.read(preview);
    let changedPixels = 0, maxChannelDelta = 0;
    for (let i = 0; i < a.data.length; i += 4) {
      let changed = false;
      for (let c = 0; c < 4; c++) { const delta = Math.abs(a.data[i + c] - b.data[i + c]); changed ||= delta !== 0; maxChannelDelta = Math.max(maxChannelDelta, delta); }
      if (changed) changedPixels++;
    }
    assert.ok(maxChannelDelta <= 1, 'unintended visible change on slide ' + page.n);
    previewDifferences.push({slide: page.n, changedPixels, maxChannelDelta});
  }
}
assert.deepEqual(hidden, [45, 46, 47, 48, 49, 50]);
assert.equal(tables, 17); assert.equal(connectors, 50);
const counts = {
  slides: outputNames.filter(n => /^ppt\/slides\/slide\d+\.xml$/u.test(n)).length,
  masters: outputNames.filter(n => /^ppt\/slideMasters\/slideMaster\d+\.xml$/u.test(n)).length,
  layouts: outputNames.filter(n => /^ppt\/slideLayouts\/slideLayout\d+\.xml$/u.test(n)).length,
  charts: outputNames.filter(n => /^ppt\/(?:slides\/)?charts\/chart\d+\.xml$/u.test(n)).length,
  workbooks: outputNames.filter(n => n.endsWith('.xlsx')).length
};
assert.deepEqual(counts, {slides: 50, masters: 2, layouts: 11, charts: 1, workbooks: 1});
assert.ok(noteLengths[40].characters < 4350);
for (const member of [1, 2, 3]) assert.equal(await fs.readFile(memberPath(member), 'utf8'), memberMarkdown(source, member));
assert.equal(await fs.readFile(memoryPath, 'utf8'), memoryMarkdown(source));
assert.equal(await fs.readFile(demoPath, 'utf8'), demoMarkdown(source));
assert.deepEqual(proof.pacing, pacing(source));
assert.equal(proof.packageFindings, 0); assert.equal(proof.layoutFindings, 0);
const referenceProof = JSON.parse(await fs.readFile('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.whole-presentation-20261102/proof.json', 'utf8'));
assert.equal(referenceProof.sha256, SOURCE_SHA, 'accepted source-preview custody');
const report = {candidate: OUTPUT, sha256: proof.sha256, narrationSha256: source.narrationSha256,
  changedNoteParts: changedParts.length, allOtherPartsByteIdentical: true, unchangedParts,
  all50NotesMatchApprovedSource: true, all50CitationsVerbatim: true, allFiveHandoutsMatchSource: true,
  counts, main: 44, hidden, tables, boundConnectors: connectors, noteLengths,
  renderedSlides: 50, previewDifferences, pacing: pacing(source),
  limits: ['Native PowerPoint is Main’s check.', 'Speech pacing is a calculation until rehearsed.', 'No app/model/provider/Git or new scientific work.']};
const serialized = JSON.stringify(report, null, 2), reportPath = BUILD + '/verification.json';
try { assert.equal(await fs.readFile(reportPath, 'utf8'), serialized, 'existing frozen proof'); }
catch (error) { if (error.code !== 'ENOENT') throw error; await fs.writeFile(reportPath, serialized, {flag: 'wx'}); }
console.log(JSON.stringify({...report, noteLengths: '50 note lengths in verification.json'}));
