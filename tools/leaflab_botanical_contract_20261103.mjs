export const ROOT='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
export const BUILD=ROOT+'/.botanical-editorial-20261103.aVKg0c';
export const PACK='/tmp/leaflab-botanical-review.SORR41/LeafLab_Botanical_Editorial_Proof_Pack';
export const SOURCE='/Users/virayatta/Downloads/LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx';
export const SOURCE_SHA='d8aa4370e4c105c09d2140952b0f020cfe4933d6fffefec51b428f1ba67d44d2';
export const PROOF=PACK+'/LeafLab_8_Editable_Proof_Slides.pptx';
export const PROOF_SHA='4c3002064d0003b6f412108515920c0b0ec7c2f15ecda9e935a68d8ba37a6268';
export const TEMPLATE=PACK+'/LeafLab_Botanical_Editorial_Template.potx';
export const TEMPLATE_SHA='b8867f96f96e8a2a471b2fd1ef9995e80dcd292f68e754f0d806f91f6ee821ed';
export const CANDIDATE=BUILD+'/output/LeafLab_Botanical_Editorial_32_Private_Candidate_2026-11-03.pptx';
export const CANVAS=[12192000,6858000];
export const LAYOUTS=[1,2,3,4,4,5,5,5,6,6,5,6,6,6,4,6,6,7,8,8,8,5,9,8,10,10,11,11,8,12,8,13];
export const PROOF_PAGES=[1,5,8,18,23,25,28,30];
export const TABLE_PAGES=[18,19,20,21,24,26,29,31];
export const ORIGINAL_CHART_PAGES=[25,28];
export const CHART_PAGES=[25,28];
export const WINDOWS=[0,.25,.5].flatMap(y=>[0,.25,.5].map(x=>({x,y,w:.5,h:.5})));
export const VISIBLE_WINDOWS=[1,5,9];
export const REFINEMENTS={
  page18:'Same architecture, separately trained students\n10 views    20 epochs    Seeds 17 / 29 / 43',
  load:'Load: replay the exact saved measured response',
  run:'Run: explicitly evaluate the edited image with A17/B17',
  closing:'Same compact architecture at deployment\nTeacher used during training only\nPairing explanation remains unresolved',
  windowsCaption:'3 of 9 windows shown',
};
export const COLOR={ivory:'#F7F5EF',forest:'#173C31',lilac:'#9475AA',terra:'#AE4C35',sage:'#DCE4D9',pale:'#E3D9ED',muted:'#53665A',rule:'#8EA18E'};
export const FONT={serif:'Instrument Serif',sans:'Instrument Sans'};
export const CLASS_OUTCOME_ALIGN='center';
export const preserveNote=text=>text;
