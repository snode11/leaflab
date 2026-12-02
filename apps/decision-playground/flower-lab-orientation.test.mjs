import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

test('the opening explains the flower comparison before presenting tools', () => {
  const html=readFileSync(new URL('./flower-lab.html',import.meta.url),'utf8');
  const heading=html.slice(html.indexOf('<section class="workspace-heading">'),html.indexOf('<div class="tool-bar'));
  assert.match(heading,/Operate the recognizers, then trace how their answers are built/);
  assert.match(heading,/Labels \+ global teacher guidance/);
  assert.match(heading,/Same \+ guidance for each matching view/);
  assert.match(heading,/1 overview \+ 9 details/);
  assert.equal((html.match(/id="experiment-purpose"/g)||[]).length,1);
  assert.equal((heading.match(/<button\b/g)||[]).length,0,'Orientation is explanatory copy, not another action.');
});

test('the orientation uses readable existing-theme text without a new panel', () => {
  const css=readFileSync(new URL('./flower-lab.css',import.meta.url),'utf8');
  assert.match(css,/\.experiment-purpose\{[^}]*font-size:16px[^}]*color:var\(--muted\)[^}]*\}/);
});

test('a pale selected experiment card keeps its dark heading', () => {
  const css=readFileSync(new URL('./flower-lab.css',import.meta.url),'utf8');
  const selected=[...css.matchAll(/\.batch-step\[aria-pressed=true\]\{([^}]+)\}/g)].at(-1)?.[1] ?? '';
  assert.match(selected,/(?:^|;)background:var\(--b-wash\)(?:;|$)/);
  assert.match(selected,/(?:^|;)color:var\(--ink\)(?:;|$)/,'Do not inherit the white text of a dark pressed button.');
});

test('experiment outcomes sit immediately below the active image in its column', () => {
  const html=readFileSync(new URL('./flower-lab.html',import.meta.url),'utf8');
  const imageColumn=html.slice(html.indexOf('<div class="image-column">'),html.indexOf('<aside class="answers"'));
  assert.match(imageColumn,/<div class="editor-stage"[\s\S]*?\n\s*<\/div>\s*<section id="experiment-results"/);
  assert.equal((html.match(/id="experiment-results"/g)||[]).length,1);
});

test('the outcome list overflows within the image column rather than growing vertically', () => {
  const css=readFileSync(new URL('./flower-lab.css',import.meta.url),'utf8');
  assert.match(css,/\.batch-grid\{[^}]*overflow-x:auto/);
});

test('the shared draft and saved batch height covers the 1000px breakpoint', () => {
  const css=readFileSync(new URL('./flower-lab.css',import.meta.url),'utf8');
  const batchMinWidth=css.match(/@media\(min-width:(\d+)px\)\{\.image-column:has\(\.experiment-results:not\(\[hidden\]\)\) \.editor-stage\{height:/)?.[1];
  assert.ok(batchMinWidth&&Number(batchMinWidth)<=1000,'The same batch height must win over both draft/saved rules at 1000px.');
});
