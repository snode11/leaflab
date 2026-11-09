import {fileURLToPath} from 'node:url';

export const ROOT = '/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
export const SOURCE = '/Users/virayatta/Downloads/LeafLab_Aligned_Story_44_Slides_2026-11-02.pptx';
export const SOURCE_SHA = '5805aeb7e73e1a3eaac2a185f1806976a0bfda45e5525bb178f7cf5fd6f249c4';
export const BUILD = ROOT + '/.flowers-focus-checked-20261102';
export const OUTPUT_DIR = ROOT + '/output/flowers-focus-checked-20261102';
export const DECK_NAME = 'LeafLab_Flowers_Focus_32_Slides_2026-11-02.pptx';
export const NARRATION = fileURLToPath(new URL('../docs/presentation/LEAFLAB_FLOWERS_FOCUS_NARRATION_20261102.md', import.meta.url));
export const scriptName = member => `LeafLab_Member_${member}_Flowers_Focus_Script_2026-11-02.md`;
export const SOURCE_SLIDES = [1,5,6,8,10,11,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,41,42,44];

export function containedFrame(frame,source) {
  if(!(source.width>0&&source.height>0&&frame.width>0&&frame.height>0))throw new Error('Positive photo and frame dimensions required');
  const scale=Math.min(frame.width/source.width,frame.height/source.height);
  const width=source.width*scale,height=source.height*scale;
  return {left:frame.left+(frame.width-width)/2,top:frame.top+(frame.height-height)/2,width,height};
}

// Source slide positions are deliberate. Result text, equations, diagram
// geometry, chart data and workbook lineage remain outside these edits.
export const VISIBLE_EDITS = [
  {slide:1, old:'Compact image recognition', new:'Compact flower recognition'},
  {slide:1, old:'Research presentation', new:'Oxford Flowers102 study'},
  {slide:1, old:'Authentic retained photographs', new:'Authentic flower photographs'},
  {slide:10, old:'3×3 overlapping regions, each resized to 224×224. Not a lesion detector or attention map.', new:'3×3 overlapping regions, each resized to 224×224. Fixed windows, not detected flower parts.'},
  {slide:17, old:'DINOv2 teaches Flowers during training. Qwen is a separate historical Tomato comparator, not a live demo model.', new:'DINOv2 supplies training guidance. The frozen compact students run locally without this teacher.'},
  {slide:35, old:'Follow-up: adaptive teaching', new:'Follow-ups on exposed validation'},
  {slide:35, old:'The tested adaptive method was not promoted', new:'These follow-ups stay separate from the official test'},
  {slide:35, old:'Separate 60-epoch study on exposed validation. Measurement qualification is not recognition accuracy.', new:'Separate protocols and previously examined validation photos. No follow-up replaces the official-test comparison.'},
  {slide:41, old:'Demo: run or load exact answers', new:'Demo: run or load exact Flowers answers'},
  {slide:41, old:'Tomato Compact', new:'Original flower input'},
  {slide:41, old:'Flowers: A17 and B17', new:'Changed view'},
  {slide:41, old:'3 classes; whole photograph or crop', new:'A17 and B17 compare the same pixels'},
  {slide:41, old:'A17 ordinary; B17 view-matched', new:'Same frozen weights, changed input'},
  {slide:41, old:'Flowers: original and edited inputs; A17 and B17 answer both.', new:'Load an exact saved result or explicitly Run. Editing alone does not run a model.'},
  {slide:42, old:'Official-test Flowers benefit, unresolved mechanism and separate Tomato limitations remain distinct.', new:'Demo library images are training references. Edited-input truth may be unknown. High scores are uncalibrated.'},
  {slide:44, old:'Next: independent Tomato\nevaluation and rejection', new:'Pairing explanation\nremains unresolved'},
];

export const TABLE_EDITS = [
  {slide:35,row:0,column:0,old:'Requirement',new:'Follow-up question'},
  {slide:35,row:1,column:0,old:'Repeatable interaction measurement',new:'Adaptive: four benefit requirements'},
  {slide:35,row:2,column:0,old:'Selection benefit',new:'Bridge: view guidance versus Nested'},
  {slide:35,row:2,column:1,old:'Not met',new:'Higher score'},
  {slide:35,row:3,column:0,old:'Fixed-endpoint recognition benefit',new:'Feature transfer: F versus C'},
  {slide:35,row:3,column:1,old:'Not met',new:'No clear gain'},
  {slide:35,row:4,column:0,old:'Matched-cost recognition benefit',new:'All follow-ups: exposed validation'},
  {slide:35,row:4,column:1,old:'Not met',new:'Separate scope'},
  {slide:42,row:3,column:0,old:'Tomato application reliability',new:'Demo interpretation'},
  {slide:42,row:3,column:1,old:'Still needs independent evaluation',new:'Input sensitivity, not test accuracy'},
];

export const IMAGE_EDITS = [
  {slide:1,image:0,sourceSlide:4,sourceImage:1,alt:'Authentic retained Flowers 74 photograph',fit:'contain'},
  {slide:41,image:0,sourceSlide:8,sourceImage:0,alt:'Historical Flowers overview input, illustrative photograph',fit:'contain'},
  {slide:41,image:1,sourceSlide:21,sourceImage:0,alt:'Historical detail from the same Flowers photograph, illustrative changed view',fit:'contain'},
];

const PAGES = [
  ['LeafLab','Better teaching, small recognizer','LeafLab asks how to improve a small flower recognizer without making it larger during use. We study one hundred and two flower classes. A large teacher helps during training, then leaves. We connect the recognizer, a controlled teaching experiment, and a workbench.','Point to the flower photographs, then the teacher-guidance label.'],
  ['Can better teaching help the same student?','Change teaching, keep design','We compare teaching methods while keeping the small student design fixed. Each student receives the same ten views of a photograph. The training methods produce different learned weights. Our question is whether more specific guidance improves recognition, without deploying the large teacher.','Trace the matching student diagrams on both sides.'],
  ['One project, three connected outputs','Build, compare, inspect','The recognizer turns a flower photograph into class scores. The controlled study tests how to teach that recognizer. The workbench lets us change its input and inspect its actual answers. We combine established components and evaluate the complete system, rather than claiming every component as a new invention.','Point across the three connected outputs.'],
  ['One photograph becomes ten views','One source, ten inputs','We make ten views from one photograph. One overview keeps the whole scene, while nine closer views retain detail that shrinking can hide. These are actual saved inputs from a historical example. They illustrate the processing steps, rather than providing another official-test result for the teaching comparison.','Point from the overview to the nine details.'],
  ['Nine overlapping regions retain detail','Fixed overlapping windows','The nine windows follow fixed positions in a three-by-three arrangement. Each covers half the photograph’s width and half its height. They overlap, so a detail may appear in several views. Every region becomes a standard-size input. The system does not first detect or locate individual flower parts.','Trace the highlighted source window to its matching detail.'],
  ['One shared encoder reads every view','One reader, reused ten times','The same image reader processes all ten views. We call this reader an encoder, and use MobileNetV3 Small. Each view becomes a list of five hundred and seventy-six feature numbers. Reusing one encoder keeps the design compact. The model then turns those features into class scores and view weights.','Trace the ten views through the shared encoder.'],
  ['Attention gives each view a weight','Features determine view weights','A separate attention head gives each detail a weight for each flower class. Larger weights give that view more influence on that class. This head reads projected image features, rather than the class scores themselves. For each class, the nine weights add up to one before pooling.','Follow the attention path from features to weights.'],
  ['Weighted scores form one detail branch','Weight scores before probabilities','Each detail also has a raw score for every class. We multiply these scores by the matching attention weights and add across the nine views. Only then does Softmax turn the pooled scores into probabilities. This order matters because averaging probabilities would describe a different model from ours.','Trace both inputs into the weighted sum and then Softmax.'],
  ['Two branches form the final answer','Equal branch average','The overview and pooled details each produce class probabilities. We take an equal average for every class, then select the largest value as the answer. The branches may prefer different classes. Later, the demo can explore other mixtures, but those slider settings are outside the tested training recipe.','Trace both branch arrows into the equal average.'],
  ['Labels and guidance teach different things','Two learning signals','Correct labels tell the student which flower class should win. The larger teacher adds its preferences across all classes as extra guidance. These two learning signals act during training. The teacher’s scores supply a richer target, but they remain model outputs and should not be confused with perfect truth.','Point to the correct-label signal and the teacher target.'],
  ['The Flowers teacher is a vision model','Frozen teacher, flower scores','Our teacher is DINOv2, pronounced Dino vee two, with a Flowers classification head. It turns an image into scores across the same one hundred and two classes. We keep this teacher frozen while the student learns. DINOv2 serves training only and does not run in the student demonstration.','Trace the frozen vision encoder through the classification head.'],
  ['The teacher stays out of deployment','Student runs on its own','During training, the teacher supplies guidance and the small student updates its weights. During use, only the trained student processes the ten views. There is no teacher forward pass or training step. Different teaching methods therefore change what the student has learned, while retaining the same compact deployment design.','Trace the training guidance, then the student-only deployment path.'],
  ['A: ordinary global teaching','A already has a teacher','A is our baseline and already learns from a teacher. It combines correct labels with whole-photo guidance for the final student answer. The student still receives all ten views. A does not receive separate teacher targets for each view, which gives us a clear starting point for comparison.','Point to the single global teacher target above the ten inputs.'],
  ['B: guidance matched to every view','Add matched-view teaching','B keeps A and adds a teacher target for each corresponding view. Teacher and student look at the same source region. The student design and ten inputs stay unchanged. We can therefore ask whether more specific guidance helps, rather than giving B a different recognition architecture to begin with.','Point to an overview pair and one matching detail pair.'],
  ['Match the source region, not the pixels','Same region, different sizes','Matching means the same rectangle in the original photograph. The teacher uses a larger input size than the student, so we resize the region separately. Their processed pixels are not identical. What matches is the source content, allowing us to teach corresponding views without pretending that the preprocessing is identical.','Point to the source region and the two input sizes.'],
  ['C: teaching changes between views','Learn changes between views','C keeps B and adds a relative term. For each detail, we compare its scores with the overview scores. We ask the student to match that change in the teacher. This tests whether relationships between views add useful guidance beyond matching each individual view on its own.','Trace the two detail-minus-overview comparisons.'],
  ['D: disrupt only the relative pairing','Change only relative pairing','D keeps all of B, including correctly matched view guidance. It disrupts only the pairings inside the extra relative term. Comparing C with D tests whether the intended pairing matters. The diagram shows three example links, but training permutes all nine detail changes within this control.','Point to the disrupted relative links, then the retained-B statement.'],
  ['Three comparisons, three questions','Keep the questions separate','B against A asks whether matching-view guidance helps. C against B asks whether the extra relative term adds value. C against D asks whether the intended relative pairing explains that value. These are different questions. A positive answer to the first does not automatically answer the third.','Point down the three comparison labels under the table.'],
  ['What stays fixed','Same conditions, different guidance','We keep the student architecture and ten-view input procedure fixed. Every fit receives the same training budget and checkpoint-selection rule. Within a seed, methods share initialization and training order. These controls focus the comparison on teaching guidance. They do not turn three fitted seeds into certainty about every future run.','Point down the fixed-condition table.'],
  ['Three splits, three different jobs','Learn, select, then test','Oxford Flowers102 has one thousand and twenty training images and one thousand and twenty validation images. The official test has six thousand one hundred and forty-nine images. Training fits the weights, and validation selects the checkpoint. We freeze that choice before evaluation, so test scores do not select our model.','Trace the training, validation, and official-test rows.'],
  ['Four recipes across three fitted seeds','Twelve separate trained students','Four recipes across three seeds give twelve separate trained students, each using twenty epochs. The seeds are seventeen, twenty-nine, and forty-three. We evaluate the selected checkpoint from every fit. The later demo uses only A seventeen and B seventeen, so it cannot reproduce the full three-seed study by itself.','Point across one seed row and then all twelve fitted students.'],
  ['Macro recall gives each class equal weight','Every class counts equally','Within each flower class, recall is the share of images recognized correctly. Macro recall averages those one hundred and two class results with equal weight. A class with more test photographs cannot dominate the score. We then report the mean across the three fitted seeds for each teaching recipe.','Trace the class recalls into the equal average.'],
  ['View-matched teaching improves macro recall','B improves the main score','A scores eighty-six point eight two percent, and B scores ninety-one point two one percent mean macro recall. The gain is four point four percentage points. We round the means and difference independently. The displayed conditional interval stays above zero, supporting view-matched teaching within this completed official-test comparison.','Point to A, B, and the independently rounded gain.'],
  ['All three fitted seeds improve','Each fitted seed improves','All three fitted seeds improve with B, although the gain differs between runs. That consistency is useful evidence within this study. The uncertainty calculations hold the fitted models and flower classes fixed. They do not describe general training-seed uncertainty, and three runs cannot establish the outcome of every future fit.','Point down all three paired results, including the smallest gain.'],
  ['Gains come with regressions','Count corrections and new mistakes','B makes one thousand one hundred and eighty-two corrections and four hundred and seventeen regressions relative to A. These are seed-photo pairs, because the same photographs appear across three fitted seeds. They are not counts of unique photographs. The net improvement matters, but the newly introduced mistakes matter too.','Point to both bars and the seed-photo-outcome label.'],
  ['Improvement is not uniform across classes','Most classes improve, some worsen','Eighty-six flower classes improve, eleven tie, and five get worse when we average class recall across the three fitted seeds. This is a description of direction, not a separate significance test for each class. It shows why the overall gain should not become a claim that every class benefits.','Point across all three class groups, ending with the five declines.'],
  ['The relative term adds a smaller gain','A smaller gain beyond B','C adds about half a percentage point beyond B, with its displayed conditional interval above zero. B already supplies most of the improvement over A. A useful extra term still leaves a mechanism question. We need the disrupted-pairing control before attributing that smaller gain to the intended relative pairing.','Point to C minus B and its conditional interval.'],
  ['The pairing explanation stays unresolved','The interval includes zero','C is only slightly ahead of D, and the conditional interval includes zero. We cannot confirm the pairing explanation or claim the two methods are identical. Remember that D keeps matching-view guidance. The evidence supports a better recipe, while leaving the intended relative-pairing mechanism unresolved for further investigation.','Point to the interval crossing zero.'],
  ['Follow-ups on exposed validation','Keep follow-ups separate','These follow-ups use validation photos we had already examined. Adaptive teaching did not meet all four benefit requirements. Bridge found higher scores with view guidance than Nested. Adding feature guidance did not establish a gain over C. Their separate protocols and exposed validation do not replace the official-test findings.','Point to each follow-up, then the exposed-validation row.'],
  ['Demo: run or load exact Flowers answers','Same models, changed input','I will compare the frozen Flowers students A seventeen and B seventeen on the laptop. We can run a new input or load its exact saved result. Editing the picture alone does not run either model. We will inspect what changed, then return to the whole-study evidence.','Point to original input and changed view, then open the Flowers workshop.'],
  ['What the evidence supports','Keep each conclusion bounded','Our strongest result is the official-test benefit of view-matched teaching. The relative-pairing explanation remains unresolved. The demo shows input sensitivity, not fresh test accuracy. Its library images are training references, edited-input truth may be unknown, and high scores are uncalibrated. Those limits remain even when an answer looks convincing.','Point across the evidence table, then the demo limits at the bottom.'],
  ['Better teaching, compact deployment','Better teaching, same deployment','More specific teaching improved the compact flower recognizer in this controlled study. The student still runs without the large teacher, and the workbench makes its actual inputs and outputs easier to inspect. We keep both the measured gain and the unresolved mechanism in our conclusion. Thank you for listening.','Point to the gain, student-only deployment, and unresolved-pairing reminder.'],
];

export function flowersStory() {
  return {
    slides:PAGES.map(([title,cue,say,point],index)=>({n:index+1,source:SOURCE_SLIDES[index],member:index<14?1:index<28?2:3,backup:false,title,cue,say,point})),
    handovers:{14:'My teammate will explain the controls and show what the complete test found.',28:'My teammate will separate the follow-ups and demonstrate what the trained students actually do.'},
    demoPreface:'Open http://127.0.0.1:53800/demo. Flowers is the main presentation entry. The introduction on slide 30 is included in the five-minute budget. Keep the same source and selection as you move through supported tools.',
    demo:[
      {n:1,title:'Identify the students and choose a source',seconds:45,action:'Open the Flowers image workshop. Show A17 ordinary global teaching and B17 view-matched teaching. Choose one flower from the library or an existing saved trial. Confirm the source identity and input preview.',say:'These are the same frozen checkpoints throughout the demo. A17 has ordinary global teaching, and B17 adds matched-view teaching. Both are compact students. The large teacher is absent.'},
      {n:2,title:'Compare one completed original input',seconds:45,action:'Load an exact completed result for this original input, or explicitly Run if the operator has allowance. Read the execution status and verify both models answered the same submitted pixels.',say:'Both students answer the same input. The label here tells us whether this is a new run or a loaded result. I will compare their class scores without treating a high score as proof.'},
      {n:3,title:'Change the visible input',seconds:65,action:'Use an existing crop, edited view, or keep/remove painting. Show the draft preview. Explicitly load its exact completed result or Run within the current allowance. If no matching result exists and no run is allowed, show the draft honestly and continue with a completed trial.',say:'I have changed what the students can see. Editing alone does not run a model. After an explicit run or exact load, we can compare the completed response with the original.'},
      {n:4,title:'Inspect the ten inputs and branches',seconds:55,action:'Open the ten actual inputs belonging to the completed result. Inspect the overview and detail branch outputs. Keep the completed input identity visible. Use branch reweighting only if time allows.',say:'These are the ten actual inputs for this completed answer. The overview and detail branches can disagree. Changing their mixture is arithmetic exploration, not a newly trained model or a causal explanation.'},
      {n:5,title:'Compare completed trials in Response Reel',seconds:55,action:'Open Response Reel and compare the completed original and changed-input trials. Check input identity, model, completion state, predicted class, and score changes. Do not substitute a stale result for the current draft.',say:'Response Reel keeps the completed trials together. We can see whether the preferred class or its score changed. That shows sensitivity to this input, rather than proving that the edited answer became correct.'},
      {n:6,title:'Return to the full-study evidence',seconds:35,action:'Return to whole-study evidence and then slide 31. Do not start another run. Keep both successful and unsuccessful observations in the comparison.',say:'This demonstration uses two fitted students and selected images. It does not reproduce the full official test. Our overall result still comes from all test images and all three fitted seeds.'},
    ],
    conditions:{
      new:'This response came from the run we just requested.',
      saved:'This is an exact completed result loaded from an earlier run, not a fresh execution.',
      pending:'This input is queued or running. We do not have its completed answer yet.',
      failed:'This run failed, so it has no valid completed answer to compare.',
      changed:'The answer changed for this input. We have not established that it became correct.',
      unchanged:'The preferred class stayed the same. We can still inspect changes in the scores.',
      'wrong input':'This completed result belongs to another input. I will restore that input before discussing it.'
    },
    operatorSafety:'No automatic inference. Opening tools, replaying saved results, or editing a draft does not run the models. Respect the current allowance and never restart the server or clear saved state. A17 and B17 are actual frozen compact students. DINOv2 is used for training only. Branch reweighting is arithmetic, not a trained model. Library images are training references and high scores are uncalibrated. Never call a loaded result a fresh run.',
  };
}

const words = text => text.trim().split(/\s+/u).filter(Boolean).length;
const time = seconds => `${Math.floor(Math.round(seconds)/60)}:${String(Math.round(seconds)%60).padStart(2,'0')}`;

export function pacing(story) {
  const pages=story.slides.filter(s=>s.n!==30);
  const nonDemoWords=pages.reduce((sum,s)=>sum+words(s.say),0);
  const handoverWords=Object.values(story.handovers).reduce((sum,s)=>sum+words(s),0);
  const demoSeconds=story.demo.reduce((sum,d)=>sum+d.seconds,0);
  const pointingSeconds=[pages.length*4,pages.length*7],physicalHandoverSeconds=[20,35];
  const speechSeconds=(nonDemoWords+handoverWords)*60/110;
  return {wordsPerMinute:110,nonDemoWords,handoverWords,nonDemoSpeakingSeconds:nonDemoWords*60/110,handoverSpeakingSeconds:handoverWords*60/110,demoSeconds,demoBaseWords:words(story.slides[29].say)+story.demo.reduce((sum,d)=>sum+words(d.say),0),memberWords:[1,2,3].map(member=>pages.filter(s=>s.member===member).reduce((sum,s)=>sum+words(s.say),0)),pointingSeconds,physicalHandoverSeconds,totalSecondsRange:pointingSeconds.map((s,i)=>speechSeconds+demoSeconds+s+physicalHandoverSeconds[i])};
}

const slideMarkdown = slide => `\n### ${String(slide.n).padStart(2,'0')} — ${slide.title}\n\n**Remember:** ${slide.cue}\n\n**Say:** ${slide.say}\n\n**Point:** ${slide.point}\n`;

export function demoMarkdown(story) {
  const p=pacing(story);
  let text=`## Five-minute Flowers demo\n\n${story.demoPreface}\n\nBase speech, including the slide introduction: ${p.demoBaseWords} words, about ${time(p.demoBaseWords*60/110)} at 110 words per minute. The remaining time covers real operation and conditional lines.\n`;
  for(const step of story.demo) text+=`\n### Demo ${step.n} — ${step.title}\n\n**Budget:** ${step.seconds} seconds\n\n**Do:** ${step.action}\n\n**Say:** ${step.say}\n`;
  text+='\n### Words for the actual state\n\nChoose only the line that is true.\n';
  for(const [condition,say] of Object.entries(story.conditions)) text+=`\n**If ${condition}:** ${say}\n`;
  return text+'\n**Operator safety:** '+story.operatorSafety+'\n';
}

function timingMarkdown(story) {
  const p=pacing(story);
  return `Whole talk: **${time(p.totalSecondsRange[0])}–${time(p.totalSecondsRange[1])}**, including the five-minute demo, at 110 words per minute. Allow **4–7 seconds of pointing on each of the 31 non-demo slides** (${time(p.pointingSeconds[0])}–${time(p.pointingSeconds[1])} total), plus 20–35 seconds for physical speaker changes. Spoken handovers are counted separately from those physical changes. This is a calculated plan, not measured rehearsal. Do not add filler or ask the audience to enter text to fill time.`;
}

export function memberScript(story,member) {
  const slides=story.slides.filter(s=>s.member===member),p=pacing(story),w=p.memberWords[member-1];
  let text=`# LeafLab Flowers Focus — Member ${member}\n\n2 November 2026. Slides ${slides[0].n}–${slides.at(-1).n}. Read **Say** aloud, use **Remember** as a short cue, and make the **Point** action once. Member numbers describe speaking roles, not research authorship.\n\nShared story: more specific teaching can improve a compact flower recognizer without needing the large teacher during use. Keep the supported gain, mistakes, and unresolved pairing explanation together.\n\n## Your pacing\n\nYour non-demo Say text has **${w} words**, about **${time(w*60/110)}** at 110 words per minute, before pointing and handovers.${member===3?' You also operate the five-minute Flowers demo.':''}\n\n${timingMarkdown(story)}\n\n## Your slides\n`;
  for(const slide of slides){text+=slideMarkdown(slide);if(story.handovers[slide.n])text+='\n**Handover:** '+story.handovers[slide.n]+'\n';if(slide.n===30)text+='\n'+demoMarkdown(story);}
  return text+'\n## Rehearse together\n\nLearn the whole shared story, practise the handovers, and time the real tool operation. If a sentence is difficult, simplify its delivery without removing the scientific limit. Rehearsal must confirm the calculated pacing.\n';
}

export function canonicalNarration(story) {
  let text='# LeafLab Flowers Focus narration\n\n2 November 2026. Numbered source for the 32 editable slides, synchronized speaker notes, and three short scripts. Scope follows `docs/superpowers/specs/2026-11-02-flowers-presentation-focus.md`. Normal speech is the Say field. Point is an action.\n\n'+timingMarkdown(story)+'\n';
  for(const member of [1,2,3]){const slides=story.slides.filter(s=>s.member===member);text+=`\n## Member ${member}: slides ${slides[0].n}–${slides.at(-1).n}\n`;for(const slide of slides){text+=slideMarkdown(slide);if(story.handovers[slide.n])text+='\n**Handover:** '+story.handovers[slide.n]+'\n';}}
  return text+'\n'+demoMarkdown(story);
}

export function storyNotes(story,slide,citations) {
  let text=`Member ${slide.member}  ${slide.n===30?'Five-minute Flowers demo':'Flowers narration'}\n\nRemember: ${slide.cue}\n\nSay:\n${slide.say}\n\nPoint:\n${slide.point}\n\n`;
  if(story.handovers[slide.n])text+='Handover:\n'+story.handovers[slide.n]+'\n\n';
  if(slide.n===30){text+='Operator route (introduction included in five minutes):\n';for(const step of story.demo)text+=`${step.n}. ${step.title} (${step.seconds}s planned)\nDo: ${step.action}\nSay: ${step.say}\n`;for(const [condition,say]of Object.entries(story.conditions))text+=`If ${condition}: ${say}\n`;text+='\n'+story.operatorSafety+'\n\n';}
  return text+citations;
}
