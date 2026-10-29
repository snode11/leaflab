import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read=name=>readFileSync(new URL('../'+name,import.meta.url),'utf8');
test('authored design/data paths remain while startup only checks metadata and prepares inputs',()=>{
 const html=read('index.html'),source=read('app.js');assert.match(html,/window|data\/demo-data\.js/);assert.match(html,/type="module" src="app\.js"/);assert.match(source,/window\.LEAFLAB_DATA/);assert.match(source,/PresenterSession/);assert.match(source,/run-original/);assert.match(source,/run-crop/);assert.match(source,/Saved replay/);assert.match(source,/source label.*unknown|crop truth.*unknown/i);
});
test('free crop has pointer and numeric/keyboard alternatives, and projection respects reduced motion',()=>{
 const source=read('app.js'),css=read('styles.css');for(const key of ['pointerdown','pointermove','pointerup','setPointerCapture','ArrowLeft','ArrowRight','ArrowUp','ArrowDown'])assert.ok(source.includes(key),key);assert.match(source,/runOriginal\(/);assert.match(source,/runCrop\(/);assert.match(source,/compareFlowers\(/);assert.doesNotMatch(source,/key===' '\s*&&/);assert.match(css,/prefers-reduced-motion:reduce/);assert.match(css,/live-score-matrix/);
});

test('both asynchronous selection paths fence the view intent before changing crop or replay mode',()=>{
 const source=read('app.js'),choose=source.slice(source.indexOf('  async function choose('),source.indexOf('  function nativeStatus(')),upload=source.slice(source.indexOf('  async function prepareUpload('),source.indexOf('  function normalizeNative('));
 assert.match(choose,/const epoch=\+\+selectionEpoch/);assert.match(choose,/epoch!==selectionEpoch/);assert.match(upload,/epoch=\+\+selectionEpoch/);assert.match(upload,/epoch===selectionEpoch/);
});

test('task returns preserve candidates/drafts, and supplied source labels are captured before asynchronous decoding',()=>{
 const source=read('app.js'),choose=source.slice(source.indexOf('  async function choose('),source.indexOf('  function nativeStatus(')),prepare=source.slice(source.indexOf('  async function prepareSupplied('),source.indexOf('  async function choose('));
 assert.match(choose,/explicitView/);assert.match(choose,/explicitFlower/);assert.match(choose,/!current\.candidate/);assert.match(prepare,/const sourceCase=/);assert.equal(prepare.slice(prepare.indexOf('await')).includes('fcase().reference'),false);
});
