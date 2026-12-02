import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const source=name=>readFileSync(new URL('../'+name,import.meta.url),'utf8');

test('native navigation distinguishes task workspaces from optional views without a numbered tour',()=>{
 const main=source('demo.mjs'),html=source('demo.html'),model=source('demo-model.mjs');
 assert.match(main,/data-workspace="tomato"/);assert.match(main,/data-workspace="flowers"/);
 assert.doesNotMatch(main,/<small>0[1-4]<\/small>|id="demo-next"|aria-current="step"/);
 assert.match(main,/WORKSPACES\.tomato\.scenes/);assert.match(main,/WORKSPACES\.flowers\.scenes/);
 for(const scene of ['tomato','tomato-evidence','lab','flowers','branches','study','mixer'])assert.ok(model.includes(scene));
 assert.match(main,/aria-label="Presentation workspace"/);assert.match(main,/id="demo-views"/);assert.doesNotMatch(html,/<iframe/);
});
test('task navigation uses explicit buttons and preserves engine ownership instead of calling native transport',()=>{
 const main=source('demo.mjs');
 assert.match(main,/closest\('button\[data-workspace\]'\)/);assert.match(main,/go\(memory\.last\[workspace\.dataset\.workspace\]\)/);
 assert.match(main,/closest\('button\[data-scene\]'\)/);assert.match(main,/aria-current/);
 assert.doesNotMatch(main,/demo-next|01 \/ TOMATO|04 \/ FLOWERS|method\s*:\s*['"]POST|\/workshop\/jobs|execute\(/);
});
test('native pages use normal document flow rather than a scrollable application frame',()=>{
 const main=source('demo.mjs'),css=source('demo.css');
 assert.doesNotMatch(main,/contentWindow|FRAMES|createElement\(['"]iframe/);
 assert.match(css,/body\.leaflab-native[^{}]*\{[^}]*overflow:\s*visible/);
 assert.match(css,/\.leaflab-native[^{}]*\[data-lab-panel\][^{}]*\{[^}]*overflow:\s*visible/);
});
