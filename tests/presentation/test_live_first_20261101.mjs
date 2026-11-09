import test from 'node:test';
import assert from 'node:assert/strict';
import * as live from '../../tools/leaflab_demo_aligned_20261101.mjs';
import {wordCount} from '../../tools/leaflab_member_scripts_20261031.mjs';

test('task boundary precedes the Flowers question without changing the fifty-page population',()=>{
  assert.deepEqual(live.LIVE_SLIDE_ORDER?.slice(0,7),[1,2,3,6,4,5,7]);
  assert.equal(new Set(live.LIVE_SLIDE_ORDER).size,50);
  assert.deepEqual(live.LIVE_SPEECH.filter(p=>p.backup).map(p=>p.n),[45,46,47,48,49,50]);
  assert.equal(live.liveTiming().total,1380);
});

test('all easy scripts retain operation and pointing time',()=>{
  assert.ok(live.LIVE_SPEECH,'live-first narration is missing');
  for(const p of live.LIVE_SPEECH){
    assert.ok(wordCount(p.cue)<=6,'cue '+p.n);
    if(!p.backup&&p.n!==41)assert.ok(wordCount(p.say)*60/110<=p.seconds-2,'timing '+p.n);
    for(const sentence of p.say.split(/[.!?]+/u).filter(x=>x.trim()))assert.ok(wordCount(sentence)<=24,'sentence '+p.n);
  }
});

test('five-minute route names the real models before input comparison',()=>{
  assert.ok(live.LIVE_DEMO,'live-first route is missing');
  const first=live.LIVE_DEMO.slice(0,2).map(d=>d.say).join(' ');
  for(const name of ['Tomato Compact','Qwen','A17','B17','DINOv2','seventeen','separate weights','both students answer each','full test'])assert.ok(first.includes(name),name);
  let end=0;
  for(const [i,d] of live.LIVE_DEMO.entries()){
    assert.equal(d.start,end);end=d.end;
    assert.ok((wordCount(d.say)+(i===0?wordCount(live.LIVE_SPEECH[40].say):0))*60/110<d.end-d.start-8,d.title);
  }
  assert.equal(end,300);
});

test('new inference is explicit and exact-input reuse is never called fresh',()=>{
  assert.ok(live.LIVE_DEMO,'live-first route is missing');
  const actions=live.LIVE_DEMO.slice(0,2).map(d=>d.action).join(' ');
  assert.match(actions,/Tomato Compact/);
  assert.match(actions,/Run/);
  assert.match(actions,/A17.*B17/);
  assert.match(actions,/exact.*(?:reused|reuse)/);
  const operator=live.liveOperatorNotes();
  for(const term of ['Recover','no new model call','cached','saved fallback','not a measured rehearsal'])assert.ok(operator.includes(term),term);
});

test('demo footer scopes the two input versions to Flowers, not its two task photos',()=>{
  const footer=live.LIVE_VISIBLE_REPLACEMENTS[41].find(([old])=>old.startsWith('5 minutes:'))[1];
  assert.match(footer,/^Flowers: original and edited inputs/);
});

test('follow-up purpose and scientific boundaries remain explicit',()=>{
  assert.ok(live.LIVE_SPEECH,'live-first narration is missing');
  assert.match(live.LIVE_SPEECH[34].say,/extra complexity/);
  assert.match(live.LIVE_SPEECH[35].say,/Nested is its baseline/);
  assert.match(live.LIVE_SPEECH[35].say,/exposed.validation/);
  assert.match(live.LIVE_SPEECH[41].say,/The relative term’s pairing explanation remains unresolved/);
  assert.match(live.LIVE_SPEECH[38].say,/five out of ten source labels/);
  assert.match(live.LIVE_SPEECH[39].say,/no healthy or background answer/);
});

test('native demo note stays bounded while complete guidance remains in three scripts',()=>{
  assert.ok(live.liveNotesText,'live-first notes are missing');
  const note=live.liveNotesText(live.LIVE_SPEECH[40],'Sources (not spoken):\n'+'s'.repeat(500));
  assert.ok(note.length<4350,'long note: '+note.length);
  for(const d of live.LIVE_DEMO){assert.ok(note.includes(d.action));assert.ok(note.includes(d.say));}
  for(const member of [1,2,3]){
    const md=live.liveMemberMarkdown(member);
    assert.match(md,/23.minutes/);assert.match(md,/not measured/);
    for(const p of live.LIVE_SPEECH.filter(p=>p.member===member))assert.ok(md.includes(p.say),'member '+member+', slide '+p.n);
  }
});
