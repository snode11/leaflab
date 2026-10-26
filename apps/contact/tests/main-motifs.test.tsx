import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {existsSync} from 'node:fs';
test('reference motifs are non-quantitative vector ornament, never simulated evidence',async()=>{
 assert.ok(existsSync(new URL('../src/evidence/Motifs.tsx',import.meta.url)),'reference motifs absent');
 const {QuestionMotif,GateMotif}=await import('../src/evidence/Motifs.tsx');
 for(const kind of ['fixed','adaptive','bridge','tomato'] as const){
  const html=renderToStaticMarkup(<QuestionMotif kind={kind}/>);
  assert.match(html,/aria-hidden="true"/);assert.ok(html.includes('<svg'));assert.ok(!html.includes('<text'));assert.ok(!html.includes('<image'));
 }
 for(const kind of ['measurement','selection','recognition','cost'] as const){
  const html=renderToStaticMarkup(<GateMotif kind={kind}/>);
  assert.match(html,/aria-hidden="true"/);assert.ok(html.includes('stroke-dasharray'));
 }
});
