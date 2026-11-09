import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import * as previous from '../../tools/leaflab_flowers_focus_20261102.mjs';

const release=await import('../../tools/leaflab_flower_lab_20261103.mjs').catch(()=>null);
const snapshot=JSON.stringify(previous.flowersStory());

test('new dated release preserves both earlier editions',()=>{
  assert.ok(release,'New Flower Lab release manifest is required');
  assert.equal(release.DECK_NAME,'LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx');
  assert.notEqual(release.BUILD,previous.BUILD);
  assert.notEqual(release.OUTPUT_DIR,previous.OUTPUT_DIR);
  assert.equal(release.SOURCE_SHA,previous.SOURCE_SHA);
  assert.equal(release.PREVIOUS_SHA,'8f10e3a7287328726a1e9673851ac18fcbe189770ce517ff56853e9fef2cce3b');
});

test('same 32 source slides, member split, and unchanged science slides',()=>{
  assert.ok(release);
  const story=release.flowersStory();
  assert.equal(story.slides.length,32);
  assert.deepEqual(release.SOURCE_SLIDES,previous.SOURCE_SLIDES);
  story.slides.forEach((slide,i)=>{
    assert.equal(slide.n,i+1);
    assert.equal(slide.source,previous.SOURCE_SLIDES[i]);
    assert.equal(slide.member,i<14?1:i<28?2:3);
    assert.equal(slide.backup,false);
  });
  for(const number of [2,4,5,6,7,8,10,11,12,15,17,18,19,20,21,22,23,24,25,26,27,28])
    assert.deepEqual(story.slides[number-1],previous.flowersStory().slides[number-1]);
});

test('A retains its historical centre crop and B only adds matched targets',()=>{
  assert.ok(release);
  const slides=release.flowersStory().slides;
  assert.match(slides[12].say,/one retained global teacher target/u);
  assert.match(slides[12].say,/historical centre crop/u);
  assert.doesNotMatch(slides[12].say,/whole-photo guidance/u);
  assert.match(slides[13].say,/keeps A.*retained global target.*adds/u);
  assert.ok(release.VISIBLE_EDITS.some(e=>e.new==='One retained global teacher target'));
});

test('feature follow-up is F equals B plus features, compared with C',()=>{
  assert.ok(release);
  const slide=release.flowersStory().slides[28];
  assert.match(slide.say,/adds feature guidance to B.*gain over C/u);
  assert.match(slide.say,/validation photos.*already examined/u);
  assert.doesNotMatch(slide.say,/F equals C|adds.*features to C/u);
  assert.ok(release.TABLE_EDITS.some(e=>e.new==='Extra feature guidance versus C'));
});

test('exact saved presenter route has all six stages in 300 seconds',()=>{
  assert.ok(release);
  const story=release.flowersStory();
  assert.match(story.demoPreface,/http:\/\/127\.0\.0\.1:53800\/flower-lab/u);
  assert.deepEqual(story.demo.map(s=>s.seconds),[40,60,45,65,50,40]);
  assert.equal(story.demo.reduce((sum,s)=>sum+s.seconds,0),300);
  assert.match(story.demo[1].action,/Keep \/ Remove.*Load.*exact saved/u);
  assert.match(story.demo[2].action,/same class.*divider.*compatible/u);
  assert.match(story.demo[3].action,/Pull apart.*two.*ten actual/u);
  assert.match(story.demo[4].action,/50\/50/u);
  assert.match(story.demo[5].action,/Response Reel.*Whole study/u);
  assert.doesNotMatch(story.demo.map(s=>s.action).join(' '),/explicitly Run|click Run|press Run/u);
});

test('scripts preserve score, input, and execution caveats without stale routing',()=>{
  assert.ok(release);
  const text=release.canonicalNarration(release.flowersStory());
  assert.doesNotMatch(text,/53800\/demo|Flowers workshop|Tomato|Qwen/u);
  assert.match(text,/Neither student has an unknown class/u);
  assert.match(text,/uncalibrated/u);
  assert.match(text,/what-if arithmetic/u);
  assert.match(text,/training references/u);
  assert.match(text,/historical centre crop/u);
  assert.match(text,/Region Scanner/u);
  assert.match(text,/seven.*tools/u);
});

test('all notes and three short scripts share one dated canonical source',()=>{
  assert.ok(release);
  const story=release.flowersStory();
  assert.match(release.NARRATION,/LEAFLAB_FLOWER_LAB_NARRATION_20261103\.md$/u);
  for(const member of [1,2,3]){
    const script=release.memberScript(story,member);
    assert.match(release.memberPath(member),/docs\/presentation\/LeafLab_Member_[123]_Flower_Lab_Script_2026-11-03\.md$/u);
    assert.match(script,/3 November 2026/u);
    for(const marker of ['## Your slides','## Rehearse together'])assert.equal(script.split(marker).length,2);
    for(const slide of story.slides.filter(s=>s.member===member)){
      assert.ok(script.includes(slide.say));
      assert.ok(release.storyNotes(story,slide,'Sources (not spoken): approved contract').includes(slide.say));
    }
  }
  const demoNotes=release.storyNotes(story,story.slides[29],'Sources (not spoken): approved contract');
  for(const token of ['/flower-lab','Keep / Remove','same class','Pull apart','50/50','Response Reel','Whole study'])assert.ok(demoNotes.includes(token),token);
});

test('short speech and explicit pointing retain a 20–23 minute calculated plan',()=>{
  assert.ok(release);
  const story=release.flowersStory(),timing=release.pacing(story);
  assert.equal(timing.wordsPerMinute,110);
  assert.equal(timing.demoSeconds,300);
  assert.deepEqual(timing.pointingSeconds,[124,217]);
  assert.ok(timing.totalSecondsRange[0]>=1200,JSON.stringify(timing));
  assert.ok(timing.totalSecondsRange[1]<=1380,JSON.stringify(timing));
  story.slides.forEach(slide=>assert.ok(slide.say.split(/\s+/u).length<=70,'short Say '+slide.n));
});

test('producing the new edition does not mutate the previous story',()=>{
  assert.ok(release);
  release.flowersStory();
  assert.equal(JSON.stringify(previous.flowersStory()),snapshot);
});

test('saved narration and member Markdown match their canonical text exactly',async()=>{
  assert.ok(release);
  const story=release.flowersStory();
  assert.equal(await fs.readFile(release.NARRATION,'utf8'),release.canonicalNarration(story));
  for(const member of [1,2,3])assert.equal(await fs.readFile(release.memberPath(member),'utf8'),release.memberScript(story,member));
});

test('inherited citation tails remove the earlier unrelated scope paragraph',()=>{
  assert.ok(release);
  assert.equal(typeof release.cleanCitationTail,'function');
  const core='Sources (not spoken):\n\nFlowers methods and authentic image attribution.';
  assert.equal(release.cleanCitationTail(core+'\n\nTomato scope: earlier unrelated task.\n'),core);
  assert.equal(release.cleanCitationTail(core),core);
});
