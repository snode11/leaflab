import test from 'node:test';
import assert from 'node:assert/strict';
import {wordCount} from '../../tools/leaflab_member_scripts_20261031.mjs';

// The dated baseline option reproduces the wording regressions without changing
// or executing any app, model, result or historical presentation generator.
const modulePath = process.env.LEAFLAB_CONTENT_MODULE || '../../tools/leaflab_presentation_20261102.mjs';
const content = await import(modulePath);
const speech = content.SPEECH_20261102 || content.LIVE_SPEECH;
const demo = content.DEMO_20261102 || content.LIVE_DEMO;
const notes = content.notes20261102 || content.liveNotesText;
const operator = content.operator20261102 || content.liveOperatorNotes;
const script = content.member20261102 || content.liveMemberMarkdown;
const timing = content.timing20261102 || content.liveTiming;

test('Tomato directions name its two real execution controls', () => {
  assert.match(demo[0].action, /Run whole photograph/u);
  assert.match(demo[0].action, /Run this crop/u);
});

test('Flowers distinguishes missing-input Run from exact completed loading', () => {
  assert.match(demo[1].action, /Run/u);
  assert.match(demo[1].action, /Load completed/u);
  assert.match(operator(), /no new model call/u);
  assert.match(operator(), /never describe reuse as a fresh run/iu);
  assert.match(operator(), /Recover/u);
});

test('the chooser separates reviewed examples, training references and unknown-label uploads', () => {
  const guide = operator();
  assert.match(guide, /reviewed examples/iu);
  assert.match(guide, /204.*training.reference/iu);
  assert.match(guide, /uploads.*unknown labels/iu);
  assert.match(guide, /not unseen test/u);
  assert.doesNotMatch(guide, /(?:\d+\s*used|\d+\s*left|\d+\s*completed\/)/u);
});

test('the main-result narration explains its fixed-model uncertainty', () => {
  assert.match(speech[28].say, /fitted models fixed/u);
  assert.match(speech[28].say, /not cover future training runs/u);
});

test('the demo return separates selected-pair sensitivity from three-seed study accuracy', () => {
  assert.match(demo.at(-1).say, /selected A17 and B17/u);
  assert.match(demo.at(-1).say, /input sensitivity, not full-study accuracy/u);
  assert.match(demo.at(-1).say, /three fitted seeds/u);
  assert.match(demo.at(-1).action, /More.*Whole Flowers study/u);
  assert.match(operator(), /aggregate study.*not a benchmark of the current image/iu);
});

test('all fifty pages, three speakers, short narration and the twenty-three-minute plan remain', () => {
  assert.equal(speech.length, 50);
  assert.deepEqual(speech.map(p => p.n), Array.from({length: 50}, (_, i) => i + 1));
  assert.deepEqual(speech.filter(p => p.backup).map(p => p.n), [45, 46, 47, 48, 49, 50]);
  assert.deepEqual([...new Set(speech.map(p => p.member))], [1, 2, 3]);
  assert.equal(timing().total, 1380);
  for (const p of speech) {
    assert.ok(wordCount(p.cue) <= 6, 'cue ' + p.n);
    if (!p.backup && p.n !== 41) assert.ok(wordCount(p.say) * 60 / 110 <= p.seconds - 2, 'timing ' + p.n);
    for (const sentence of p.say.split(/[.!?]+/u).filter(x => x.trim())) {
      assert.ok(wordCount(sentence) <= 24, 'sentence ' + p.n);
    }
  }
  let end = 0;
  for (const [i, block] of demo.entries()) {
    assert.equal(block.start, end);
    end = block.end;
    const words = wordCount(block.say) + (i === 0 ? wordCount(speech[40].say) : 0);
    assert.ok(words * 60 / 110 < block.end - block.start - 8, block.title);
  }
  assert.equal(end, 300);
});

test('notes and all three scripts contain the actual route and unchanged scientific boundaries', () => {
  const note = notes(speech[40], 'Sources (not spoken):\n' + 's'.repeat(500));
  assert.ok(note.length < 4350, 'bounded note ' + note.length);
  for (const block of demo) {
    assert.ok(note.includes(block.action));
    assert.ok(note.includes(block.say));
  }
  for (const member of [1, 2, 3]) {
    const md = script(member);
    assert.match(md, /23 minutes/u);
    assert.match(md, /not measured/u);
    for (const p of speech.filter(p => p.member === member)) assert.ok(md.includes(p.say), 'speaker/slide ' + member + '/' + p.n);
  }
  assert.match(speech[35].say, /separate exposed.validation/u);
  assert.match(speech[39].say, /true disease label is unknown/u);
  assert.match(speech[41].say, /pairing explanation remains unresolved/u);
});

test('all seven real tools and same-app reading order remain in the guide', () => {
  const guide = operator();
  for (const name of ['Image bench', 'Pixel Reveal', 'Keep / Remove', 'Region Scanner', 'Zoom Ladder', 'Tile Lab', 'Response Reel']) {
    assert.ok(guide.includes(name), name);
  }
  assert.match(guide, /Image experiments.*Compare changes.*Inside the answer/u);
  assert.match(guide, /same app/u);
  assert.match(guide, /DINOv2.*training-only/u);
  assert.match(guide, /Qwen.*historical saved/u);
});
