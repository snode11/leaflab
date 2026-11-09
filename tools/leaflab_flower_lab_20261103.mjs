import {fileURLToPath} from 'node:url';
import * as previous from './leaflab_flowers_focus_20261102.mjs';

export const ROOT=previous.ROOT;
export const SOURCE=previous.SOURCE;
export const SOURCE_SHA=previous.SOURCE_SHA;
export const PREVIOUS='/Users/virayatta/Downloads/LeafLab_Flowers_Focus_32_Slides_2026-11-02.pptx';
export const PREVIOUS_SHA='8f10e3a7287328726a1e9673851ac18fcbe189770ce517ff56853e9fef2cce3b';
export const BUILD=ROOT+'/.flower-lab-coherent-checked-20261103';
export const OUTPUT_DIR=ROOT+'/output/flower-lab-coherent-checked-20261103';
export const DECK_NAME='LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx';
export const NARRATION=fileURLToPath(new URL('../docs/presentation/LEAFLAB_FLOWER_LAB_NARRATION_20261103.md',import.meta.url));
export const scriptName=member=>`LeafLab_Member_${member}_Flower_Lab_Script_2026-11-03.md`;
export const memberPath=member=>fileURLToPath(new URL('../docs/presentation/'+scriptName(member),import.meta.url));
export const SOURCE_SLIDES=[...previous.SOURCE_SLIDES];
export const IMAGE_EDITS=previous.IMAGE_EDITS.map(edit=>({...edit}));
export const containedFrame=previous.containedFrame;

export const cleanCitationTail=text=>text.split('\n\nTomato scope:')[0];

const revisedText=new Map([
  ['1:Compact image recognition','Flower Lab: compact recognition'],
  ['41:Demo: run or load exact answers','Flower Lab: same models, changed input'],
  ['41:A17 ordinary; B17 view-matched','Each model keeps its learned weights'],
  ['41:Flowers: original and edited inputs; A17 and B17 answer both.','Load the exact saved input. Editing and replay do not run the models.'],
]);
export const VISIBLE_EDITS=[
  ...previous.VISIBLE_EDITS.map(edit=>({...edit,new:revisedText.get(`${edit.slide}:${edit.old}`)??edit.new})),
  {slide:6,old:'Image workbench',new:'Flower Lab'},
  {slide:19,old:'One global teacher target',new:'One retained global teacher target'},
  {slide:19,old:'Ordinary teaching is not a labels-only baseline. It has no individual-view teacher targets.',new:'A retains the historical centre-crop target. It has no individual-view teacher targets.'},
];
export const TABLE_EDITS=previous.TABLE_EDITS.map(edit=>({
  ...edit,
  new:edit.slide===35&&edit.row===2&&edit.column===0?'Bridge: view guidance versus its baseline':
    edit.slide===35&&edit.row===3&&edit.column===0?'Extra feature guidance versus C':edit.new,
}));

export function flowersStory(){
  const story=previous.flowersStory();
  const changes={
    1:{say:'LeafLab Flower Lab asks how to improve a small flower recognizer without making it larger during use. We study one hundred and two flower classes. A large teacher helps during training, then leaves. We connect the recognizer, a controlled teaching experiment, and an image workshop.'},
    3:{say:'The recognizer turns a flower photograph into class scores. The controlled study tests how to teach that recognizer. Flower Lab lets us change its input and inspect its actual answers. We combine established components and evaluate the complete system, rather than claiming every component as a new invention.'},
    9:{say:'The overview and pooled details each produce class probabilities. We take an equal average for every class, then select the largest value. The branches may prefer different classes. Flower Lab can recombine stored branch scores. Fifty-fifty reproduces the deployed answer. Other balances are what-if arithmetic.'},
    13:{say:'A already learns from a teacher. It combines correct labels with one retained global teacher target for the final student answer. That target uses the historical centre crop. The student still receives all ten views. A has no separate teacher targets for individual views. B will add those without replacing the retained target.'},
    14:{say:'B keeps A’s retained global target and adds a teacher target for each corresponding view. Teacher and student look at the same source region. The student design and ten inputs stay unchanged. We can therefore ask whether more specific guidance helps, without giving B a different recognition architecture.'},
    16:{say:'C keeps B and adds a relative term. For each detail, we compare its raw class scores with the overview scores. We ask the student to match that change in the teacher. This tests whether relationships between views add guidance beyond matching each individual view.'},
    29:{say:'These follow-ups use validation photos we had already examined. Adaptive teaching missed the full benefit standard. Bridge scored higher than its separate baseline. The feature variant adds feature guidance to B, but did not establish a gain over C. These separate protocols do not replace the official-test findings.'},
    30:{title:'Flower Lab: same models, changed input',say:'Flower Lab compares A seventeen and B seventeen on the same image. We will load saved responses, inspect their inputs, and return to the complete study.',point:'Point to original input and changed view, then open http://127.0.0.1:53800/flower-lab.'},
    31:{say:'Our strongest result is the official-test benefit of view-matched teaching. The relative-pairing explanation remains unresolved. The demo shows input sensitivity, not fresh test accuracy. Library images are training references, edited-input truth is unknown, and scores are uncalibrated. Neither student has an unknown class.'},
    32:{say:'More specific teaching improved the compact flower recognizer in this controlled study. The student still runs without the large teacher, and Flower Lab makes its actual inputs and outputs easier to inspect. We keep the measured gain and unresolved mechanism together in our conclusion. Thank you for listening.'},
  };
  story.slides=story.slides.map(slide=>({...slide,...changes[slide.n]}));
  story.demoPreface='Open http://127.0.0.1:53800/flower-lab. This is the current LeafLab Flower Lab presenter entry. The slide 30 introduction is included in the first 40-second slot. Use exact saved original and edited responses for this route. Fresh Run remains available explicitly, but is not required. Keep the same source and completed input identity visible.';
  story.demo=[
    {n:1,title:'Show the photograph and name A17/B17',seconds:40,
      action:'Show the whole photograph and both named cards. Confirm A17 Ordinary teaching and B17 View-matched teaching. Read the completed input identity before discussing its answers.',
      say:'These students share one compact architecture. They learned different weights through different teaching. The teacher does not run here.'},
    {n:2,title:'Keep / Remove and exact saved responses',seconds:60,
      action:'Open Keep / Remove. Recall a selected window with saved outcomes. Use Load for the exact saved original and edited responses. Show the draft separately. If a changed draft has no matching saved result, restore a recorded input rather than claiming its scores belong to the draft.',
      say:'This control changes what the students can see. Editing creates a draft. Load opens the exact saved response. Each model keeps its learned weights. Neither editing nor replay runs a model.'},
    {n:3,title:'Follow one common class and compare pixels',seconds:45,
      action:'Choose the same class for both score tracks. Compare the corresponding completed answers. Use the pixel divider only for aligned, compatible full canvases. Crops keep their own dimensions.',
      say:'Both tracks now follow the same flower class. We compare its scores and the aligned pixels. Scores are uncalibrated. This selected example does not measure test accuracy.'},
    {n:4,title:'Pull apart the actual ten inputs',seconds:65,
      action:'Open Pull apart. Choose two of the ten actual captures, including the overview and a detail. Point to each capture’s source geometry and identify the completed record. Do not describe a capture as an individual prediction or a causal attention map.',
      say:'These are actual inputs for the selected answer: one overview and nine overlapping details. The outline shows where a capture came from. It does not tell us that this region caused the prediction.'},
    {n:5,title:'Explore branch balance and restore 50/50',seconds:50,
      action:'Show the overview and pooled-detail branch scores. Move branch balance once as labelled what-if arithmetic. Restore 50/50 and verify that it reproduces the recorded deployed answer. Main recorded answers remain unchanged.',
      say:'This slider recombines stored branch scores. It does not train or run another model. Other balances are what-if arithmetic. I will reset to fifty-fifty, which reproduces the deployed answer.'},
    {n:6,title:'Response Reel and Whole study',seconds:40,
      action:'Open Response Reel and retain every outcome, including unfavorable or failed attempts. Follow the selected record’s own pixels and answers. Open Whole study, then return to slide 31. Do not request another run.',
      say:'The Reel retains our completed attempts, including unfavorable answers. The selected demonstration shows input sensitivity. Whole study supplies the evidence for the average gain across all test images and three fitted seeds.'},
  ];
  story.operatorSafety='No automatic inference. This five-minute route uses exact saved results and needs no new model calls. Opening, editing, inspection, branch arithmetic and replay do not execute the models. Run is explicit execution of the existing students, never training. Never restart the service, reset the journal or call a loaded result fresh. A17 and B17 keep their own learned weights. DINOv2 is used for training only. Library images are training references. Edited-input truth is unknown, scores are uncalibrated, and neither student has an unknown class. All seven image tools remain available: Crop, Keep / Remove and Pixel Reveal ask what information is available; Region Scanner and Zoom Ladder ask about position and scale; Tile Lab and Stress ask about arrangement and degradation. These are optional extensions. Region Scanner is a bounded input-removal experiment, not an attention map. Never promise a label flip or improvement.';
  return story;
}

export const pacing=previous.pacing;
const dated=text=>text
  .replaceAll('LeafLab Flowers Focus','LeafLab Flower Lab')
  .replaceAll('2 November 2026','3 November 2026')
  .replaceAll('2026-11-02-flowers-presentation-focus.md','2026-11-03-flowers-coherent-release.md')
  .replaceAll('Five-minute Flowers demo','Five-minute Flower Lab demo')
  .replaceAll('five-minute Flowers demo','five-minute Flower Lab demo')
  .replaceAll('Flowers narration','Flower Lab narration');
export const memberScript=(story,member)=>dated(previous.memberScript(story,member));
export const canonicalNarration=story=>dated(previous.canonicalNarration(story));
export function storyNotes(story,slide,citations){
  let notes=dated(previous.storyNotes(story,slide,citations));
  if(slide.n===30)notes=notes.replace('Operator route (introduction included in five minutes):\n','Operator route (introduction included in five minutes):\n'+story.demoPreface+'\n\n');
  return notes;
}
