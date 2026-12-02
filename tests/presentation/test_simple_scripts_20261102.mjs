import test from 'node:test';
import assert from 'node:assert/strict';
import {wordCount} from '../../tools/leaflab_member_scripts_20261031.mjs';
import * as simple from '../../tools/leaflab_simple_scripts_20261102.mjs';

const source = simple.loadNarration();

test('one canonical source supplies every slide and preserves speaker/backup ownership', () => {
  assert.equal(source.slides.length, 50);
  assert.deepEqual(source.slides.map(p => p.n), Array.from({length: 50}, (_, i) => i + 1));
  for (const [member, start, end] of [[1, 1, 18], [2, 19, 36], [3, 37, 44]]) {
    assert.deepEqual(source.slides.filter(p => p.member === member && !p.backup).map(p => p.n), Array.from({length: end - start + 1}, (_, i) => start + i));
  }
  assert.deepEqual(source.slides.filter(p => p.backup).map(p => p.n), [45, 46, 47, 48, 49, 50]);
});

test('all spoken slides use short cues, two to four short sentences and one Point', () => {
  assert.equal(source.slides.length, 50);
  for (const page of source.slides) {
    assert.ok(wordCount(page.cue) >= 2 && wordCount(page.cue) <= 5, 'cue ' + page.n);
    const sentences = page.say.split(/[.!?]+/u).filter(s => s.trim());
    assert.ok(sentences.length >= 2 && sentences.length <= 4, 'sentences ' + page.n);
    for (const sentence of sentences) assert.ok(wordCount(sentence) <= 18, 'short sentence ' + page.n);
    assert.doesNotMatch(page.say, /\b(?:fitted|exposed|receipt|checkpoint|custody|predeclared|denominator)\b/iu);
    assert.equal(page.point.split(/[.!?]+/u).filter(s => s.trim()).length, 1);
  }
});

test('the simplified speech preserves the teaching and evidence boundaries', () => {
  assert.equal(source.slides.length, 50);
  const say = n => source.slides[n - 1].say;
  assert.match(say(19), /already learns.*labels and the teacher/u);
  assert.match(say(20), /keeps everything in A/u);
  assert.match(say(22), /keeps B.*relative term/u);
  assert.match(say(23), /keeps all of B.*only the pairing/u);
  assert.match(say(28), /Every class counts equally/u);
  assert.match(say(29), /trained models fixed.*not cover new training runs/u);
  assert.match(say(31), /same photographs across three runs/u);
  assert.match(say(34), /includes zero.*does not prove.*identical/u);
  assert.match(say(35), /validation photos we had already examined/u);
  assert.match(say(37), /feature guidance to B.*We evaluated it on validation photos we had already examined.*lower than C.*relative term to B/u);
  assert.doesNotMatch(say(37), /using validation photos/u);
  assert.doesNotMatch(say(37) + say(48), /copying/u);
  assert.match(say(40), /true disease label.*no healthy or background/u);
});

test('pacing separates measured words, meaningful actions and a single five-minute demo slot', () => {
  const p = simple.pacing(source);
  assert.ok(p && p.nonDemoWords > 0, 'pacing is calculated');
  const nonDemo = source.slides.filter(s => !s.backup && s.n !== 41);
  assert.equal(p.nonDemoWords, nonDemo.reduce((sum, s) => sum + wordCount(s.say), 0));
  assert.equal(p.nonDemoSpeakingSeconds, p.nonDemoWords * 60 / 110);
  assert.equal(p.demoSeconds, 300);
  assert.equal(p.demoBaseWords, wordCount(source.slides[40].say) + source.demo.reduce((sum, d) => sum + wordCount(d.say), 0));
  assert.deepEqual(p.pointingSeconds, [129, 215]);
  assert.ok(Math.abs(p.totalSecondsRange[0] - (p.nonDemoSpeakingSeconds + 300 + p.handoverSpeakingSeconds + 129 + 20)) < 1e-9);
});

test('three scripts reproduce all assigned Say lines without old fixed timestamps', () => {
  for (const member of [1, 2, 3]) {
    const md = simple.memberMarkdown(source, member);
    assert.match(md, /simple speaking script/u);
    assert.match(md, /not measured/u);
    assert.doesNotMatch(md, /17 minutes narration|7:20|8:20/u);
    assert.doesNotMatch(md, /The main slide narration has|Allow about 3–5 seconds/u);
    for (const page of source.slides.filter(p => p.member === member)) assert.ok(md.includes(page.say), 'member/slide ' + member + '/' + page.n);
  }
});

test('the compact memory sheet includes all fifty cues and marks the six backups', () => {
  const md = simple.memoryMarkdown(source);
  assert.match(md, /MEMORY CUES/u);
  for (const page of source.slides) assert.ok(md.includes(page.cue), 'cue ' + page.n);
  assert.equal((md.match(/\| Q&A \|/gu) || []).length, 6);
});

test('demo cue sheet separates conditional outcomes and keeps exact controls', () => {
  const md = simple.demoMarkdown(source);
  for (const term of ['Run whole photograph', 'Run this crop', 'Load completed', 'Recover', 'If new', 'If saved', 'If pending', 'If failed', 'If wrong input']) assert.ok(md.includes(term), term);
  assert.match(md, /calculates from saved numbers and runs no model/u);
  assert.match(md, /three training runs/u);
  assert.equal(source.conditions.pending, 'This request has not finished. I will keep it and check its status.');
});

test('speaker notes keep citations exact and do not introduce new visible instructions', () => {
  const citations = 'Sources (not spoken):\nOriginal exact citation and private rights statement.';
  const page = {n: 1, member: 1, cue: 'Small model', say: 'We study teaching. The student works alone.', point: 'Point to the model.', ifAsked: 'The teacher helps during training.'};
  const note = simple.notesText(source, page, citations);
  assert.ok(note.endsWith(citations));
  for (const term of [page.cue, page.say, page.point, page.ifAsked]) assert.ok(note.includes(term));
  if (source.slides.length === 50) assert.ok(simple.notesText(source, source.slides[40], citations + 's'.repeat(500)).length < 4350);
});
