import {loadNarration, pacing, demoMarkdown, notesText} from './leaflab_simple_scripts_20261102.mjs';

export const ROOT = '/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
export const SOURCE = '/Users/virayatta/Downloads/LeafLab_Main_Presentation_44_Slides_2026-11-02.pptx';
export const SOURCE_SHA = 'a8f76dd8242b9cb7a11be72ed41621179f7c1aa5547c7810256cbcae03cb76d2';
export const BUILD = ROOT + '/.aligned-story-20261102';
export const DECK_NAME = 'LeafLab_Aligned_Story_44_Slides_2026-11-02.pptx';
export const scriptName = member => `LeafLab_Member_${member}_Aligned_Story_Script_2026-11-02.md`;

// Only these individual plain-text nodes change visibly. Diagram labels,
// numerical evidence, tables, chart/workbook and all geometry remain untouched.
export const VISIBLE_EDITS = [
  {slide:4, old:'Tomato application, Flowers experiment', new:'Tomato motivates, Flowers tests teaching'},
  {slide:4, old:'Application and input sensitivity', new:'Practical recognition problem'},
  {slide:4, old:'Controlled teaching experiment', new:'Controlled test of better teaching'},
  {slide:5, old:'Flowers experiment: same compact deployment, different training guidance.', new:'Flowers tests better teaching with the small model design fixed.'},
  {slide:6, old:'What this project contributes', new:'One project, three connected outputs'},
  {slide:6, old:'Implemented system + controlled evidence + inspectable behavior', new:'One compact recognizer, tested teaching, and a workbench'},
  {slide:16, old:'Two kinds of training supervision', new:'How we teach the recognizer'},
  {slide:18, old:'The same compact inference architecture is retained across the trained recipes.', new:'Next, compare four teaching methods using this same compact student.'},
  {slide:19, old:'A already includes labels plus global distillation', new:'Start with a baseline that already has teacher guidance'},
  {slide:35, old:'Does adaptive teaching justify its complexity?', new:'Follow-up: adaptive teaching'},
  {slide:36, old:'View guidance versus a baseline', new:'Bridge: view guidance versus Nested'},
  {slide:38, old:'Tomato: the historical comparison', new:'Back to Tomato: historical comparison'},
  {slide:43, old:'Useful now, and what still needs work', new:'What we built and what comes next'},
  {slide:43, old:'Better Flowers teaching, with an operated image workbench', new:'Compact recognizer, tested teaching, image workbench'},
];

const NARRATION = {
  1: {cue:'One connected project', say:'LeafLab connects a small recognizer, a teaching study, and an image workbench. We started with Tomato, then used Flowers to test better teaching. Can a large teacher improve the small model, without joining it during use?'},
  2: {say:'Tomato gives us a practical starting point. Our small model chooses early blight, late blight or leaf mold. It has no healthy or background choice. That makes reliability a question we still need to test.'},
  4: {cue:'Problem, then controlled test', say:'Tomato raised the practical problem. We needed a controlled test of how teaching changes the same small model. Flowers provides fixed splits and many classes for that test. A Flowers gain does not prove better Tomato recognition.'},
  5: {say:'That leads to our main question: can better teaching help the same small design? We train separate students using different guidance. Each student still uses the same ten image views. We compare their answers after training.'},
  6: {cue:'Three connected outputs', say:'We built three connected outputs. The compact recognizer turns a photo into an answer. The teaching study tests how to improve that recognizer. The workbench lets us inspect its inputs, answers and mistakes.'},
  16: {cue:'Teach the same recognizer', say:'We have explained how the student makes an answer. Now we need to teach it. Correct labels tell it which flower class is right. The larger teacher adds scores across all classes as extra guidance.'},
  18: {cue:'Student works without teacher', say:'The teacher gives guidance but does not change during student training. After training, the small student works on its own. We can now test which kind of teaching helps most.'},
  19: {cue:'A is our baseline', say:'First, we need a baseline that already learns from a teacher. A uses correct labels and whole-photo guidance. Its student still uses all ten views. The next step asks whether more specific guidance helps.'},
  20: {cue:'Add view-specific guidance', say:'B keeps A and adds guidance for each matching view. Teacher and student see the same source region. This lets us test more specific teaching without changing the student. The ten inputs also stay the same.'},
  22: {cue:'Teach change between views', say:'B matches individual views. C also asks how scores change from the overview to a detail. It keeps B and compares that change in the student with the teacher. This is the relative term.'},
  27: {cue:'Twelve fits, one comparison', say:'Four methods across three seeds give twelve trained students. Each fit runs for twenty epochs. We select one trained version from each fit before the official test. The demo later shows A seventeen and B seventeen, not all twelve.', ifAsked:'A seed controls random choices during training. We evaluate each trained student separately, rather than combining all twelve.'},
  29: {cue:'Gain within this test', say:'On the official Flowers test, B gains four point four percentage points over A. Its uncertainty range stays above zero. This range keeps the trained models and flower classes fixed. It does not cover new training runs.'},
  33: {cue:'Small gain after B', say:'C adds about half a percentage point beyond B. Its uncertainty range stays above zero. B already gives most of the gain over ordinary teaching. We next ask whether the relative pairing explains C’s smaller gain.'},
  34: {cue:'Keep the explanation open', say:'C is only slightly ahead of D. The uncertainty range includes zero. We cannot confirm the pairing explanation or claim the methods are identical. This is why later ideas need their own tests.'},
  35: {cue:'Test adaptive teaching separately', say:'Could teaching adjust during training instead of following fixed settings? We evaluated it on validation photos already examined. It did not meet all four benefit requirements, so we did not adopt it. The qualification counts are not recognition accuracy.', ifAsked:'These requirements were fixed before the study. Qualification counts measure teaching checks, not correctly recognized photographs.'},
  36: {cue:'Check another baseline', say:'Bridge checks whether view guidance still helps against the Nested baseline. It uses a separate, already-examined validation comparison. Matching views score higher, while the extra relative gain stays uncertain. This does not replace the official Flowers test.', ifAsked:'This separate study uses a sixty-epoch endpoint. The main fixed-teaching study uses twenty epochs.'},
  37: {cue:'Test feature guidance separately', say:'Could matching numbers from inside the teacher help? F adds that feature guidance to B, while C adds the relative term. We evaluated F on validation photos we had already examined. It scored lower than C, giving no clear reason to replace C.', ifAsked:'The mean difference was negative, and its interval included zero. All three seed differences were negative.'},
  38: {cue:'Return to Tomato', say:'Now we return to Tomato, where the practical problem began. Our small model matched one hundred and thirty-three of one hundred and thirty-eight labels. Qwen matched one hundred and twenty-one. They used different processing steps, and we had already used these photographs during development.'},
  42: {cue:'Keep each claim bounded', say:'Our strongest result is view-matched teaching on the official Flowers test. The pairing explanation remains unresolved. The workbench helps us inspect model behavior, not measure overall accuracy. Tomato still needs independent testing.'},
  43: {cue:'Built now, test next', say:'We can now run the small models and inspect their actual inputs and answers. The large teacher is not needed during use. Next, we need an independent Tomato test and a tested way to reject unsuitable photographs.'},
  44: {cue:'One story, three outputs', say:'Tomato gave us the practical problem. Flowers showed that matching-view teaching can improve the same small model. Our workbench makes its inputs, answers and mistakes easier to inspect. Thank you, and we welcome your questions.'},
};

export function alignedStory() {
  const base = loadNarration();
  const slides = base.slides.slice(0,44).map(slide => {
    const titleEdit = VISIBLE_EDITS.find(edit => edit.slide === slide.n && edit.old === slide.title);
    return {...slide, ...NARRATION[slide.n], title:titleEdit?.new || slide.title};
  });
  return {...base, slides, handovers:{
    18:'My teammate will compare four teaching methods while keeping this same student design.',
    36:'We kept the supported view-guidance result. My teammate will connect the remaining limits to the workbench.'
  }};
}

const time = seconds => `${Math.floor(Math.round(seconds)/60)}:${String(Math.round(seconds)%60).padStart(2,'0')}`;
const slideMarkdown = slide => `\n### ${String(slide.n).padStart(2,'0')} — ${slide.title}\n\n**Remember:** ${slide.cue}\n\n**Say:** ${slide.say}\n\n**Point:** ${slide.point}\n${slide.ifAsked ? '\n**If asked:** ' + slide.ifAsked + '\n' : ''}`;

export function memberScript(story, member) {
  const slides = story.slides.filter(slide => slide.member === member), timing = pacing(story);
  const words = timing.memberWords[member-1];
  let text = `# LeafLab — Member ${member} aligned story script\n\n2 November 2026. Slides ${slides[0].n}–${slides.at(-1).n}. Read **Say** aloud, use **Remember** as a cue, and **Point** once. **If asked** is optional and outside the planned talk.\n\nBefore rehearsal, remember the shared story: Tomato motivates the problem. Flowers tests better teaching for the small model. The workbench lets us inspect inputs, answers and mistakes.\n\n## Your pacing\n\nYour non-demo speech has **${words} words**, about **${time(words*60/110)}** at 110 words per minute, before pointing and speaker changes.${member===3 ? ' You also operate the unchanged five-minute demo.' : ''}\n\nWhole talk: about **${time(timing.totalSecondsRange[0])}–${time(timing.totalSecondsRange[1])}**, including the five-minute demo. This is a calculated plan, not measured rehearsal. Do not add filler.\n\n## Your slides\n`;
  for (const slide of slides) {
    text += slideMarkdown(slide);
    if (story.handovers[slide.n]) text += '\n**Handover:** ' + story.handovers[slide.n] + '\n';
    if (slide.n===41) text += '\n' + demoMarkdown(story,false);
  }
  return text + '\n## Rehearse together\n\nExplain the cue in your own clear voice, keep the stated limits, and practise the handover. Learn the whole shared story, not only your pages. Member numbers describe speaking roles, not research authorship.\n';
}

export function canonicalNarration(story) {
  let text = '# LeafLab aligned story narration\n\n2 November 2026. Complete 44-slide source for the synchronized notes and three scripts. Authority: `docs/presentation/LEAFLAB_STORY_CONTRACT_20261102.md`. Results and the five-minute demo remain unchanged. Only Say is normal timed speech; Point is an action and If asked is optional.\n';
  for (const member of [1,2,3]) {
    const slides = story.slides.filter(slide => slide.member===member);
    text += `\n## Member ${member}: slides ${slides[0].n}–${slides.at(-1).n}\n`;
    for (const slide of slides) {
      text += slideMarkdown(slide);
      if (story.handovers[slide.n]) text += '\n**Handover:** ' + story.handovers[slide.n] + '\n';
    }
  }
  return text + '\n' + demoMarkdown(story,true).replace(/^# .+\n/u,'## Unchanged five-minute operated demo\n');
}

export function storyNotes(story, slide, citations) {
  return notesText(story,slide,citations);
}
