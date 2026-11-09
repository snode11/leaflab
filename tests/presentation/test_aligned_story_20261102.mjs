import test from 'node:test';
import assert from 'node:assert/strict';
import {alignedStory, VISIBLE_EDITS, memberScript, canonicalNarration, storyNotes} from '../../tools/leaflab_aligned_story_20261102.mjs';
import {loadNarration, pacing} from '../../tools/leaflab_simple_scripts_20261102.mjs';
import {wordCount} from '../../tools/leaflab_member_scripts_20261031.mjs';

test('exactly 44 ordered main slides keep the three speaking owners', () => {
  const story = alignedStory();
  assert.deepEqual(story.slides.map(s => s.n), Array.from({length:44}, (_, i) => i+1));
  for (const slide of story.slides) {
    assert.equal(slide.member, slide.n <= 18 ? 1 : slide.n <= 36 ? 2 : 3);
    assert.equal(slide.backup, false);
  }
});

test('visible text changes are limited to ten narrative bridge slides', () => {
  assert.deepEqual([...new Set(VISIBLE_EDITS.map(e => e.slide))], [4,5,6,16,18,19,35,36,38,43]);
  for (const edit of VISIBLE_EDITS) {
    assert.ok(edit.old && edit.new && edit.old !== edit.new);
    assert.ok(!/\d/u.test(edit.old + edit.new), 'no numeric result, equation or unit edits');
  }
});

test('short narration explains the connected story and preserves key boundaries', () => {
  const slides = alignedStory().slides, say = n => slides[n-1].say;
  assert.match(say(1), /Tomato.*Flowers/u);
  assert.match(say(4), /does not prove better Tomato/u);
  assert.match(say(6), /three connected outputs/u);
  assert.match(say(19), /baseline.*already.*teacher/u);
  assert.match(say(23), /keeps all of B/u);
  assert.match(say(29), /trained models and flower classes fixed/u);
  assert.match(say(35), /evaluated.*validation/u);
  assert.match(say(37), /F adds.*B, while C adds the relative term/u);
  assert.match(say(37), /evaluated F on validation/u);
  assert.match(say(40), /no healthy or background choice/u);
  assert.match(say(44), /Tomato.*Flowers.*workbench/u);
});

test('each cue is short and normal speech uses two to four short sentences', () => {
  for (const slide of alignedStory().slides) {
    assert.ok(wordCount(slide.cue) >= 2 && wordCount(slide.cue) <= 5, 'cue ' + slide.n);
    const sentences = slide.say.match(/[^.!?]+[.!?](?:\s|$)/gu) || [];
    assert.ok(sentences.length >= 2 && sentences.length <= 4, 'sentence count ' + slide.n);
    for (const sentence of sentences) assert.ok(wordCount(sentence) <= 18, 'long sentence on ' + slide.n + ': ' + sentence);
    assert.ok(slide.point, 'point action ' + slide.n);
  }
});

test('the entire five-minute demo and slide 41 stay unchanged', () => {
  const before = loadNarration(), after = alignedStory();
  for (const key of ['demo','conditions','operatorSafety','demoPreface']) assert.deepEqual(after[key], before[key]);
  assert.deepEqual(after.slides[40], before.slides[40]);
  assert.equal(after.demo.reduce((sum, s) => sum + s.seconds, 0), 300);
});

test('actual words fit a 20–25 minute plan including demo and distinct handovers', () => {
  const timing = pacing(alignedStory());
  assert.equal(timing.backupWords, 0);
  assert.equal(timing.demoSeconds, 300);
  assert.ok(timing.totalSecondsRange[0] >= 1200);
  assert.ok(timing.totalSecondsRange[1] <= 1500);
  assert.deepEqual(timing.pointingSeconds, [129,215]);
});

test('one narration source produces all three scripts and the same note speech', () => {
  const story = alignedStory(), canonical = canonicalNarration(story);
  assert.equal((canonical.match(/^### \d{2} — /gmu) || []).length, 44);
  for (const member of [1,2,3]) {
    const script = memberScript(story, member);
    assert.doesNotMatch(script, /hidden Q&A|backups|### (?:4[5-9]|50) —/u);
    assert.match(script, /calculated plan, not measured rehearsal/u);
    for (const slide of story.slides.filter(s => s.member === member)) {
      assert.ok(script.includes(slide.say), 'script contains Say ' + slide.n);
      const note = storyNotes(story, slide, 'Sources (not spoken): exact unchanged citation');
      assert.ok(note.includes(slide.say));
      assert.ok(note.endsWith('Sources (not spoken): exact unchanged citation'));
    }
  }
});
