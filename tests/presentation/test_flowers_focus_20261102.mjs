import test from 'node:test';
import assert from 'node:assert/strict';

const focus = await import('../../tools/leaflab_flowers_focus_20261102.mjs').catch(() => null);
const wanted = [1,5,6,8,10,11,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,41,42,44];
const count = text => text.trim().split(/\s+/u).filter(Boolean).length;

test('Flowers manifest exists as a separate edition', () => {
  assert.ok(focus, 'The Flowers-only narration manifest must exist');
  assert.equal(focus.DECK_NAME, 'LeafLab_Flowers_Focus_32_Slides_2026-11-02.pptx');
});

test('replacement photos keep authentic aspect ratios within retained frames', () => {
  assert.equal(typeof focus?.containedFrame,'function','Explicit image fitting must preserve source proportions');
  const frame=focus.containedFrame({left:89,top:274.55,width:442,height:266.91},{width:224,height:224});
  assert.equal(frame.width,frame.height);
  assert.equal(frame.height,266.91);
  assert.equal(frame.left,176.545);
  assert.equal(frame.top,274.55);
  assert.throws(()=>focus.containedFrame(frame,{width:0,height:10}));
});

test('32 visible slides preserve the agreed source order and role split', () => {
  assert.ok(focus);
  const story = focus.flowersStory();
  assert.deepEqual(focus.SOURCE_SLIDES, wanted);
  assert.deepEqual(story.slides.map(s => s.source), wanted);
  assert.deepEqual(story.slides.map(s => s.n), Array.from({length:32}, (_,i) => i+1));
  for (const s of story.slides) {
    assert.equal(s.member, s.n <= 14 ? 1 : s.n <= 28 ? 2 : 3);
    assert.equal(s.backup, false);
    assert.ok(s.title && s.say && s.cue && s.point);
  }
});

test('no off-scope task appears in the visible or spoken Flowers material', () => {
  assert.ok(focus);
  const story = focus.flowersStory();
  const text = [focus.canonicalNarration(story), ...focus.VISIBLE_EDITS.map(e => e.new), ...focus.TABLE_EDITS.map(e => e.new)].join('\n');
  assert.doesNotMatch(text, /Tomato|Qwen|disease|blight|leaf mold/iu);
  assert.doesNotMatch(text, /hidden Q&A|Q&A slide/iu);
  for (const s of story.slides) {
    assert.ok(count(s.cue) >= 2 && count(s.cue) <= 6, 'brief cue '+s.n);
    assert.ok(count(s.say) <= 70, 'short Say '+s.n);
  }
});

test('controls, main numbers, harms, and unresolved mechanism remain explicit', () => {
  assert.ok(focus);
  const s = focus.flowersStory().slides, say = n => s[n-1].say;
  assert.match(say(13), /already.*teacher/u);
  assert.match(say(14), /keeps A/u);
  assert.match(say(17), /keeps all of B/u);
  assert.match(say(17), /only.*relative term/u);
  assert.match(say(20), /one thousand and twenty/u);
  assert.match(say(20), /six thousand one hundred and forty-nine/u);
  assert.match(say(21), /twelve.*twenty epochs/u);
  assert.match(say(23), /eighty-six point eight two.*ninety-one point two one/u);
  assert.match(say(23), /four point four percentage points/u);
  assert.match(say(24), /fitted models and.*classes fixed/u);
  assert.match(say(25), /one thousand one hundred and eighty-two.*four hundred and seventeen/u);
  assert.match(say(25), /seed-photo pairs/u);
  assert.match(say(26), /Eighty-six.*eleven.*five/u);
  assert.match(say(28), /includes zero/u);
  assert.match(say(28), /cannot confirm.*identical/u);
  assert.match(say(29), /validation photos.*already examined/u);
  assert.match(say(29), /Adaptive.*Bridge.*feature/u);
});

test('demo uses frozen A17/B17 with explicit run/load and a five-minute ceiling', () => {
  assert.ok(focus);
  const story = focus.flowersStory(), text = focus.canonicalNarration(story);
  assert.equal(story.demo.reduce((sum,d) => sum+d.seconds,0),300);
  assert.match(text, /A17.*B17/u);
  assert.match(text, /DINOv2.*training only/u);
  assert.match(text, /same frozen checkpoints/u);
  assert.match(text, /ten actual inputs/u);
  assert.match(text, /Response Reel/u);
  assert.match(text, /training references/u);
  assert.match(text, /uncalibrated/u);
  assert.match(text, /arithmetic.*not.*trained model/u);
  assert.match(text, /No automatic inference/u);
  assert.match(text, /exact completed result/u);
});

test('calculated pacing fits 20–23 minutes with explicit pointing allowance', () => {
  assert.ok(focus);
  const p = focus.pacing(focus.flowersStory());
  assert.equal(p.wordsPerMinute,110);
  assert.equal(p.demoSeconds,300);
  assert.deepEqual(p.pointingSeconds,[124,217]);
  assert.ok(p.totalSecondsRange[0] >= 1200, JSON.stringify(p));
  assert.ok(p.totalSecondsRange[1] <= 1380, JSON.stringify(p));
});

test('one narration source synchronizes 32 notes and all three short scripts', () => {
  assert.ok(focus);
  const story = focus.flowersStory(), canonical = focus.canonicalNarration(story);
  assert.equal((canonical.match(/^### \d{2} — /gmu)||[]).length,32);
  for (const member of [1,2,3]) {
    const script=focus.memberScript(story,member);
    assert.match(script,/calculated plan, not measured rehearsal/u);
    for (const s of story.slides.filter(s=>s.member===member)) {
      assert.ok(script.includes(s.say));
      const note=focus.storyNotes(story,s,'Sources (not spoken): exact retained source');
      assert.ok(note.includes(s.say));
      assert.ok(note.endsWith('Sources (not spoken): exact retained source'));
    }
  }
});
