import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';

const css=readFileSync(new URL('../src/result-effects/effects.css',import.meta.url),'utf8');

test('settled connectors are solid so responsive SVG scaling cannot shorten the painted change',()=>{
 const base=css.match(/\[data-score-connector\]\s*\{([^}]+)\}/)?.[1]||'';
 assert.match(base,/stroke-dasharray\s*:\s*none(?:;|$)/);
 assert.match(base,/stroke-dashoffset\s*:\s*0(?:;|$)/);
});

test('normalized reveal dashes scale with their actual SVG paths only while the score reveal runs',()=>{
 assert.match(css,/\[data-result-effect-kind="score"\]\[data-result-effect-phase="revealing"\]\s+\[data-score-connector\]\s*\{\s*vector-effect\s*:\s*none\s*;?\s*\}/);
 assert.match(css,/\[data-result-effect-kind="score"\]\[data-result-effect-phase="revealing"\]\[data-score-connector\]\s*\{\s*vector-effect\s*:\s*none\s*;?\s*\}/);
});
