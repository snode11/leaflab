import fs from 'node:fs/promises';
import {SPEECH as PRIOR,wordCount,clock} from './leaflab_member_scripts_20261031.mjs';
export const ROOT='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
export const FINAL=ROOT+'/output/LeafLab_Final_Editable_50_Slides_2026-11-01.pptx';
const revised={
 5:['Build, compare, operate','We built a compact recognizer and tested different ways to teach it. The image workbench makes that research visible. We can edit an input, compare the two students, and inspect the actual views behind their answers.','Point to the implemented recognizer, controlled study and image workbench.'],
 15:['Average each class, then choose','The final answer averages the two probabilities for each class equally. It does not average their winning scores. The branches can prefer different classes. Our optional slider is a labelled what-if calculation, outside the evaluated recipe.','Follow both probability vectors into Equal average, then the final vector.'],
 18:['Teacher guides, student runs','The frozen teacher guides learning. It does not answer deployment requests. Each trained student runs alone with the same compact architecture and ten-view recipe. Next, we compare separately trained students and the guidance they received.','Trace the training guidance, then the student-only deployment path.'],
 35:['Complexity needs evidence','The adaptive study used exposed validation data. It missed the measurement, selection and recognition requirements. We retained its results without promotion. Those failed checks do not mean zero recognition accuracy.','Point to the four distinct requirements and the no-promotion decision.'],
 37:['Tested, but not promoted','Feature transfer did not establish a gain over relative teaching. The mean gap was minus zero point four six percentage points, with uncertainty around it. We kept the findings without promotion. Now we return to Tomato’s practical limits.','Point to F and C definitions, the negative mean and the interval crossing zero.'],
 40:['A crop can mislead','This crop changes the predicted disease, but its true disease label is unknown. The model must choose among three diseases. It has no healthy or background answer. The demo will expose this limitation instead of presenting a changed label as a correction.','Point to the original and crop predictions, then the three-category limitation.'],
 41:['Edit pixels, compare both students','We will change one input, compare both students’ responses, then inspect how that answer was constructed. New CPU inference, saved replay and calculations are labelled separately.','Start the five-minute clock with this introduction. Open the prepared Tomato view.'],
 42:['Benefit, explanation, practical gap','The complete Flowers test supports added view guidance. The relative term’s pairing explanation remains unresolved. Our workbench lets us examine actual inputs and failures, while keeping those examples separate from the accuracy claim. Tomato still needs independent evaluation.','Connect the supported Flowers result to the operated demo, then the separate Tomato limitation.'],
 43:['Useful tools, clear next step','The delivered workbench lets us change pixels, compare students and inspect their actual inputs. The teacher stays out of deployment. The next practical step is independent Tomato testing, including a validated way to refuse unsuitable photographs.','Point to the compact deployment and the independent Tomato evaluation next step.'],
 44:['Better guidance, compact deployment','Better training guidance improved the compact Flowers student. The workbench makes its behavior inspectable. Thank you. We welcome your questions.','Point to the Flowers gain, then face the audience.']
};
export const SPEECH=PRIOR.map(p=>{const v=revised[p.n];return {...p,...(p.n===41?{title:'Demo: operate the image workbench'}:{}),...(v?{cue:v[0],say:v[1],point:v[2]}:{})};});
export const HANDOVERS={18:'Next, we compare separately trained students with the same architecture.',36:'The main result is promising. My teammate will connect the limits to our application and operate the image tools.'};
export const DEMO=[
 {start:0,end:45,title:'Tomato application, then Flowers research',action:'In Tomato, open the saved T013 whole/crop comparison. Show its three disease choices. Then switch to Flowers in the same header.',say:'Tomato gives us the application problem. A crop can change its answer, even when the crop label is unknown. We now use Flowers to explore the separately tested teaching methods.'},
 {start:45,end:110,title:'Image experiments: change the actual pixels',action:'Choose flowers-74. Open Pixel Reveal. Paint a small region, switch Keep and Hide to show opposite previews, then choose one. Read the new-input count and press Test once. Wait for actual A17 and B17 completion. If unavailable, reopen the labelled completed mask instead.',say:'These are two frozen students, A and B. I am changing their input pixels, not teaching them now. Neither model runs while I paint. This explicit test sends the same input to both. The grey fill is unusual, so a label change is not an accuracy gain.'},
 {start:110,end:150,title:'Compare changes: pixels and responses stay linked',action:'Open Compare changes on the same source. Choose the just-completed painted input against its whole-image control. Click a model answer to follow that named class. Briefly select another recorded input, then return.',say:'The two photographs are different input versions of the same source. Each has answers from both students. Here I follow the same class before and after the edit. These are recorded model outputs, not animated estimates.'},
 {start:150,end:205,title:'Inside the answer: inspect this exact experiment',action:'Open Inside the answer without changing the selected receipt. Select Whole view, Nine details and Final answer. Click one real capture to inspect its pixels. Keep the recorded equal mix.',say:'This exact input becomes one overview and nine detail views. These controls show actual stored branch outputs. The final answer averages class probabilities equally. A tile shows its pixels, not an invented separate prediction. No model runs during this inspection.'},
 {start:205,end:250,title:'Response Reel and an unfavorable example',action:'Open Response Reel. Scrub two inputs and show its chronological trail. Switch to flowers-4 and its whole-image PNG. Keep A’s Passion flower answer and B’s Great masterwort answer beside the source label.',say:'The full trail keeps every accepted attempt. We also keep an unfavorable example: A matches this whole-photo label and B does not. A stronger average cannot guarantee a better answer on every photograph.'},
 {start:250,end:300,title:'Complete study and conclusion',action:'More, Whole Flowers study. Point to 86.82%,91.21%,+4.40pp and both corrections and regressions. Return to the image, then resume slide42.',say:'The research claim comes from the complete Flowers test, not this selected demonstration. It covers all classes and three fitted seeds, including corrections and regressions. The image tools help us inspect behavior. The full comparison tells us whether the teaching recipe helped.'}
];
export function timing(){let t=0;const slides={};for(const p of SPEECH.filter(p=>!p.backup)){slides[p.n]=[t,t+p.seconds];t+=p.seconds;if([18,36,44].includes(p.n))t+=20;}return {slides,total:t};}
export const demoText=()=>DEMO.map(d=>`${clock(d.start)}–${clock(d.end)}  ${d.title}\nDo: ${d.action}\nSay: ${d.say}`).join('\n\n');
export function memberMarkdown(member){
 const pages=SPEECH.filter(p=>p.member===member&&!p.backup),backups=SPEECH.filter(p=>p.member===member&&p.backup),times=timing();
 let md=`# LeafLab — Member ${member} easy speaking script\n\n1 November 2026. Matched to the demo-aligned editable50-slide deck.\n\n## Your role\n\n${member===1?'Explain Tomato’s application problem, the compact recognizer and the training-only teacher.':member===2?'Explain the A/B/C/D recipes, fair evaluation and complete Flowers results.':'Explain separate follow-ups and Tomato limits, operate the image demo, then conclude.'}\n\nMain slides ${pages[0].n}–${pages.at(-1).n}. Planned stage allocation ${member===3?'8:20 including the five-minute demo':'7:20 including handover'}. The full plan is23minutes:17minutes narration,5minutes demo and1minute handovers/buffer. Planning pace110words/minute. These are rehearsal targets, not measured speaking times. Read Say aloud. Remember is your cue; Show is an instruction to you.\n\n## The story to remember\n\n${member===1?'Practical problem. Small recognizer. Richer teaching.':member===2?'A already has a teacher. B adds matching views. Compare fairly and retain harms.':'Extra complexity needs evidence. Operate the same image. Return to the complete study.'}\n\n## Slide-by-slide\n`;
 for(const p of pages){const [a,b]=times.slides[p.n];md+=`\n### ${String(p.n).padStart(2,'0')} — ${p.title}\n\n${clock(a)}–${clock(b)} in the full talk. ${p.seconds}seconds.\n\n**Remember:** ${p.cue}\n\n**Say:** ${p.say}\n\n**Show:** ${p.point}\n`;if(HANDOVERS[p.n])md+=`\n**Handover:** ${HANDOVERS[p.n]}\n`;
  if(p.n===41)md+='\n### Five-minute operator route\n\n'+demoText()+'\n\n'+operatorNotes()+'\n';
 }
 md+='\n## Q&A backups\n\nSlides45–50 remain hidden from normal playback, not disabled or removed. Open only the relevant question.\n';
 for(const p of backups)md+=`\n### ${p.n} — ${p.title}\n\n**Remember:** ${p.cue}\n\n**Say:** ${p.say}\n\n**Show:** ${p.point}\n`;
 md+='\n## Simple rehearsal\n\nLook at the visible slide and use its Remember cue. Explain it once without reading. Check the important qualification, then point once and advance. Rehearse the complete assigned part with the laptop and the actual demo. If you finish early, move on. Do not add idle waits to fill time.\n\nMember1/2/3 are presentation roles, not a record of research authorship. Replace them with your team’s names.\n';return md;
}
function operatorNotes(){return 'Entry: http://127.0.0.1:53800/demo. Prepared Flowers comparison: http://127.0.0.1:53800/workshop#compare. Current jobs: Image experiments, Compare changes, Inside the answer. Response Reel sits with the image tools. More retains the complete study and earlier saved tools.\n\nBefore presenting, check the actual local port, model status, chosen source, captured-input assets and remaining test allowance. The verified handback was68completed/60left/cap128; that count can change. It is an operating limit, not study evidence. A17 and B17 are separately trained Compact102 students with the same architecture. The DINOv2 teacher runs only during training. New Run uses fixed weights on the declared pixels. Load/Reel/inspection replay stored outputs. The optional branch slider only calculates from stored probabilities. None trains a model.\n\nIf a fresh request is slow or uncertain, retain its request and use Recover. Do not submit it twice. If the service is unavailable, use the explicitly labelled completed mask from the same source. Do not imply that saved pixels are today’s new drawing. Keep a failure visible and return to the complete study.\n\nFor an8–10minute optional lab route, spend extra time on one second hypothesis: Tile Lab (swap then Undo and explicitly test if allowance permits), or Keep / Remove (same rectangle, opposite inputs). Ask what changes in the same named class before opening Inside the answer. Do not tour every button or claim an extra experiment as a new accuracy evaluation.';}
export async function writeScripts(){for(const m of [1,2,3])await fs.writeFile(`${ROOT}/output/LeafLab_Member_${m}_Demo_Aligned_Script_2026-11-01.md`,memberMarkdown(m),{flag:'wx'});await fs.writeFile(ROOT+'/output/LeafLab_Demo_Operator_Route_2026-11-01.md','# LeafLab five-minute operator route\n\n'+demoText()+'\n\n'+operatorNotes(),{flag:'wx'});}
export function notesText(p,citations){
 const readiness='Entry: http://127.0.0.1:53800/demo. Check local models, source and remaining allowance before presenting. A17/B17 run on CPU; the teacher does not run here. Painting and inspection do not run a model. If a request is uncertain, use Recover, never submit twice. Saved fallback must match the source and remain labelled. Full readiness checklist and optional8–10minute route: separate operator script.';
 return `Member ${p.member}  ${p.backup?'Q&A only':p.n===41?'Five-minute demo':'Narration: '+p.seconds+' seconds'}\n\nRemember: ${p.cue}\n\nSay:\n${p.say}\n\nShow:\n${p.point}\n\n${HANDOVERS[p.n]?'Handover:\n'+HANDOVERS[p.n]+'\n\n':''}${p.n===41?'Operator route (starts with the introduction above):\n'+demoText()+'\n\n'+readiness+'\n\n':''}${citations}`;
}
const replacements={
 5:[['Actual inputs and outputs\nCorrections and regressions','Edit the input\nTrace both answers']],
 15:[['The same fixed fusion combines branch probabilities in every teaching arm.','Equal average for each class, then choose the winner. The two branch winners can differ.']],
 18:[['The large teacher provides guidance only while the student learns','Teacher guides learning. Each trained student runs without it.']],
 35:[['Added machinery did not earn promotion','The tested adaptive method was not promoted']],
 37:[['All three seed differences were negative','All three differences were negative. No promotion.']],
 40:[['Three disease categories; no healthy/background answer. Crop truth is unknown.','Three disease choices, no healthy/background answer. Crop truth remains unknown.']],
 41:[['Demonstration: inspect, compare, pull apart','Demo: operate the image workbench'],['Tomato: change the view','Tomato: the application'],['Flowers: compare and pull apart','Flowers: edit and compare'],['Original, crop, class scores','Whole image, crop, three classes'],['A/B, Whole, Details, Together','A17 / B17, actual inputs, response trail'],['5 minutes · saved evidence · correction + regression · complete study','5 minutes: change pixels, inspect both students, return to the study']],
 42:[['A useful result is a correctly scoped result','A measured gain, with inspectable inputs and failures']],
 43:[['A better trained compact recognizer, with inspectable evidence','Better Flowers teaching, with an operated image workbench'],['Delivered: inspectable research. Next: independent Tomato evaluation.','Delivered: edit, compare and inspect. Next: independent Tomato testing.']],
 44:[['Same compact\ninference architecture','Same compact\nstudent at deployment']]
};
export async function alignBatch({presentation,input}){
 const before=JSON.parse(await fs.readFile(ROOT+'/fifty-member-scripts-20261031.json','utf8')),changed=[];
 for(const n of input.slides){const slide=presentation.slides.items[n-1],p=SPEECH[n-1];if(slide.toSnapshot().aid!==before[n-1].aid)throw Error('Source slide identity mismatch '+n);
  for(const [old,value]of replacements[n]||[]){const shape=slide.shapes.items.find(s=>s.toSnapshot().text===old)||slide.shapes.items.find(s=>s.toSnapshot().text===value);if(!shape)throw Error('Missing visible copy '+n+':'+old);shape.text=value;}
  const citations=before[n-1].notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0];if(!citations)throw Error('Missing preserved sources '+n);
  slide.speakerNotes.text=notesText(p,citations);
  slide.hidden=p.backup;changed.push(n);
 }
 return {updatedNotes:changed,visibleChanges:changed.filter(n=>replacements[n]),total:presentation.slides.items.length};
}
export async function snapshot({presentation}){const out=presentation.slides.items.map(s=>{const v=s.toSnapshot();v.tables.forEach((t,i)=>t.cellsReadback=Array.from({length:t.rows},(_,r)=>Array.from({length:t.cols},(_,c)=>s.tables.items[i].getCell(r,c).value)));v.connectorReadback=s.shapes.items.filter(sh=>sh.connector).map(sh=>({...sh.connector,head:sh.connectorHead,tail:sh.connectorTail}));return v;});await fs.writeFile(ROOT+'/fifty-demo-aligned-20261101.json',JSON.stringify(out,null,2));return {slides:out.length,hidden:out.filter(s=>s.hidden).map(s=>s.index+1),tables:out.reduce((n,s)=>n+s.tables.length,0),charts:out.reduce((n,s)=>n+s.charts.length,0),connectors:out.reduce((n,s)=>n+s.connectorReadback.length,0)};}

// LIVE-FIRST-P reuses the accepted story and editable objects. Earlier exports
// remain reproducible through the unchanged exports above.
export const LIVE_SOURCE='/Users/virayatta/Downloads/LeafLab_Final_Editable_50_Slides_2026-11-01.pptx';
export const LIVE_SOURCE_SHA='25d3ad83477c75541591f209f6bb435fbe489f6d7f57f4fd62ae9fc4db41b8fd';
export const LIVE_BUILD=ROOT+'/.live-first-20261101';
export const LIVE_CANDIDATE=ROOT+'/output/LeafLab_Live_First_50_Slides_Candidate_2026-11-01_v2.pptx';
export const LIVE_SLIDE_ORDER=[1,2,3,6,4,5,...Array.from({length:44},(_,i)=>i+7)];

const liveRevised={
 4:['Same design, separate Flowers students','We now test teaching on Flowers. The small model design and ten-view procedure stay fixed. Different guidance produces separately learned weights. This is not a Tomato improvement claim.','Compare the two Flowers students, after the task boundary on the previous slide.'],
 17:['Teacher and comparator differ','DINOv2 with a Flowers classification head supplies training guidance. It stays out of deployment. Qwen is a separate historical Tomato comparator. Neither is a live model in our demo.','Name the Flowers teacher, then distinguish the saved Tomato comparator.'],
 27:['Name each fitted student','Each recipe has three fitted seeds, giving twelve students. A17 and B17 name the A and B models from seed seventeen. Our evidence includes all three fitted seeds.','Point to A17 and B17, then all three rows.'],
 35:['Does complexity earn its place?','We asked whether adaptive teaching justified extra complexity. This exposed-validation study missed its measurement, selection and recognition requirements. No promotion. Requirement failures do not mean zero recognition accuracy.','Introduce the exploratory follow-ups, then distinguish each failed requirement from image accuracy.'],
 36:['Compare with a named baseline','Bridge is a separate exposed-validation comparison. Nested is its baseline. View-guided recipes scored higher, but the extra relative gain was uncertain. This does not change the main official-test finding.','Name Nested as this follow-up baseline; keep its population separate.'],
 38:['Tomato models, historical evidence','The Tomato Compact specialist matched one hundred and thirty-three of one hundred and thirty-eight labels. Historical Qwen matched one hundred and twenty-one. Different pipelines and exposed development photographs limit this comparison. Qwen is not running in the demo.','Identify both Tomato comparators. Do not confuse retained Qwen A43 with the Flowers student A43.'],
 41:['Prepare, run, inspect actual answers','The trained models run locally on CPU. I will prepare pixels, choose Run, and inspect the returned answers.','Start the five-minute clock. Name Tomato Compact, then the separately trained Flowers students.']
};
const liveTitles={35:'Does adaptive teaching justify its complexity?',36:'View guidance versus a baseline',41:'Demo: run the trained models'};
export const LIVE_SPEECH=LIVE_SLIDE_ORDER.map((sourceN,index)=>{
 const p=SPEECH[sourceN-1],v=liveRevised[sourceN];
 return {...p,sourceN,n:index+1,title:liveTitles[sourceN]||p.title,...(v?{cue:v[0],say:v[1],point:v[2]}:{})};
});

export const LIVE_DEMO=[
 {start:0,end:65,title:'Tomato Compact: explicit CPU Run',action:'Open Tomato Compact. Choose the local photo, then Run. Prepare a close crop and Run once. Wait for the linked response. If the exact input is reused, name that receipt honestly. Qwen stays in saved evidence.',say:'Tomato Compact chooses among three diseases. Qwen is a historical saved comparator, not running here. Crop truth is unknown, so a changed answer is not a diagnosis correction.'},
 {start:65,end:145,title:'Flowers: identify models, prepare pixels, Run both',action:'Choose flowers-74 and its whole-image control. Explain the two input versions before editing. Paint a small Pixel Reveal region; choose Keep or Hide. Press Run for A17 and B17 once. Read new versus reused inputs; wait for actual responses.',say:'Flowers A17 uses ordinary teaching. B17 adds view-matched guidance. Both share the architecture and seed seventeen, but learned separate weights. One source has original and edited inputs; both students answer each. Selected examples illustrate behavior; the full test supports the gain. DINOv2 is only a training teacher.'},
 {start:145,end:185,title:'Compare input versions and both actual answers',action:'Open Compare changes on that source. Choose the completed edit and whole-image control. Keep both model identities visible. Follow the same named class across the two versions; read their actual linked outputs.',say:'The two photographs are two input versions, not two models. Each has both students’ actual answers. I follow the same named class across versions.'},
 {start:185,end:230,title:'Inspect the actual ten inputs and branches',action:'Open Inside the answer on the same receipt. Select Whole view, Nine details and Final answer. Inspect one actual capture. Keep the recorded equal mix; identify the student whose branch output is displayed.',say:'Each submitted input becomes one overview and nine details. We inspect actual captured pixels and stored branch outputs. Final probabilities use equal class-wise branch averaging. Inspection and slider calculations make no new model call.'},
 {start:230,end:260,title:'Retain an unfavorable completed example',action:'Load the labelled flowers-4 whole-image result. Show its source label, A17 Passion flower and B17 Great masterwort. Call this a completed example, not a new run. Keep the failure visible.',say:'We keep this unfavorable completed example: A matches its whole-photo label; B does not. Better average performance does not guarantee a better answer on every photograph.'},
 {start:260,end:300,title:'Return to the complete study',action:'Open More, Whole Flowers study. Show 86.82%,91.21%,+4.40pp, corrections and regressions. Return to the originating image, then slide42. Do not turn selected examples into another accuracy estimate.',say:'The result comes from the complete Flowers test, across all classes and three fitted seeds. It includes corrections and regressions. Our live image edits inspect behavior. They do not establish Tomato improvement or per-image superiority.'}
];

export function liveTiming(){let t=0;const slides={};for(const p of LIVE_SPEECH.filter(p=>!p.backup)){slides[p.n]=[t,t+p.seconds];t+=p.seconds;if([18,36,44].includes(p.n))t+=20;}return {slides,total:t};}
export const liveDemoText=()=>LIVE_DEMO.map(d=>`${clock(d.start)}–${clock(d.end)}  ${d.title}\nDo: ${d.action}\nSay: ${d.say}`).join('\n\n');

export function liveOperatorNotes(){return `## Model and action key

- Tomato Compact is the real frozen three-disease application recognizer, running locally on CPU after an explicit Run.
- Flowers A17 is the ordinary/global-teaching Compact102 student. B17 is the added view-matched-teaching Compact102 student. Both use seed17 and the same architecture, with separately learned weights. Each declared Flowers input goes to both students.
- DINOv2 is the Flowers training-only vision teacher. Qwen is a historical saved Tomato comparator; retained label Qwen A43 is not the Flowers student A43. Neither runs during this demonstration.
- One source can have an original and edited input. Each version has both students’ answers. Each submitted version becomes one overview and nine details internally. These are three different comparisons.
- Selection, drawing, replay, captured-input inspection and slider calculation make no new model call. An explicit Run submits declared pixels with fixed weights. Exact cached inputs load real prior receipts without another model call. Never describe reuse as a fresh run. No training occurs.

## Readiness, recovery and limits

Entry: http://127.0.0.1:53800/demo. Main verifies final UI names, local CPU readiness, request linkage, captured assets, current allowance and the prepared source. Historical counts are not a current allowance certificate.

Verified task tabs: Tomato / Flowers. Flowers jobs: Image experiments / Compare changes / Inside the answer. The seven tools remain Image bench, Pixel Reveal, Keep / Remove, Region Scanner, Zoom Ladder, Tile Lab and Response Reel. The common receipt names “A17 ordinary + B17 view-matched · real trained students · local CPU”. Actual states distinguish Preparing, Accepted queued, actual Running, Last Run completed and Loaded completed results. Response Reel is saved playback. Inside the answer inspects recorded branch math. Neither submits fresh inference.

Prepare one short Tomato photo/crop operation and one Flowers edit. On new input, choose Run once and wait for its actual response. An unchanged or cached input may reuse a receipt; keep that identity visible. If uncertain, retain the request and use Recover, not another submission. Do not restart services during the talk.

If execution is unavailable, explicitly announce the saved fallback. Load a labelled completed result from the same source and exact submitted pixels. A saved result is not an answer to an unfinished new drawing. Keep failure visible and return to the complete study; do not invent labels or latency.

The route is a five-minute plan, not a measured rehearsal. The full talk is planned for 23 minutes. New input latency and human timing remain Main/human integration checks. Grey masks can create unusual inputs. Crop labels are unknown. No healthy/background rejection, live Qwen, new training gain, Tomato improvement or per-image superiority is claimed.

Optional eight-to-ten-minute lab route: inspect Response Reel history or a second hypothesis using Tile Lab / Keep and Remove. Explicitly Run only if authorized allowance remains. No mandatory tour of all seven tools and no new accuracy evaluation. Main supplies final UI naming/screenshots before distribution.`;}

export function liveNotesText(p,citations){
 if(p.n!==41)return notesText(p,citations);
 const ready='Entry: http://127.0.0.1:53800/demo. Check CPU readiness, source and remaining allowance. Cached inputs reuse real receipts. Uncertain request: Recover, never submit twice. Label any saved fallback. Full checklist: separate operator script. Timing is planned, not measured.';
 return `Member 3  Five-minute live-first demo\n\nRemember: ${p.cue}\n\nSay:\n${p.say}\n\nShow:\n${p.point}\n\nOperator route (introduction included):\n${liveDemoText()}\n\n${ready}\n\n${citations}`;
}

export function liveMemberMarkdown(member){
 const pages=LIVE_SPEECH.filter(p=>p.member===member&&!p.backup),backups=LIVE_SPEECH.filter(p=>p.member===member&&p.backup),times=liveTiming();
 let md=`# LeafLab — Member ${member} live-first speaking script\n\n1 November 2026. Companion to the new private editable candidate.\n\n## Your part\n\n${member===1?'Explain Tomato, cross the task boundary, then explain the Flowers student and training-only teacher.':member===2?'Explain the controlled teaching comparisons, complete Flowers evidence, harms and separate follow-ups.':'Explain feature-transfer and Tomato limits, operate the real-model demo, and conclude.'}\n\nMain slides ${pages[0].n}–${pages.at(-1).n}. Planned allocation: ${member===3?'8:20 including the five-minute demo':'7:20 including handover'}. The full route is 23 minutes: 17 minutes narration, five minutes demo, one minute handovers/buffer. These are targets, not measured speaking times. Planning pace: 110 words/minute. Read Say aloud; Remember and Show are private cues.\n\n## Slide-by-slide\n`;
 for(const p of pages){const [a,b]=times.slides[p.n];md+=`\n### ${String(p.n).padStart(2,'0')} — ${p.title}\n\n${clock(a)}–${clock(b)} in the full talk. ${p.seconds} seconds.\n\n**Remember:** ${p.cue}\n\n**Say:** ${p.say}\n\n**Show:** ${p.point}\n`;if(HANDOVERS[p.n])md+=`\n**Handover:** ${HANDOVERS[p.n]}\n`;if(p.n===41)md+='\n### Five-minute operator route\n\n'+liveDemoText()+'\n\n'+liveOperatorNotes()+'\n';}
 md+='\n## Hidden Q&A backups\n\nSlides45–50 remain hidden from normal playback. Use only the relevant question.\n';
 for(const p of backups)md+=`\n### ${p.n} — ${p.title}\n\n**Remember:** ${p.cue}\n\n**Say:** ${p.say}\n\n**Show:** ${p.point}\n`;
 return md+'\n## Rehearse honestly\n\nExplain each visible slide using its cue. Point once, preserve the qualification, and move on. Time your whole part with the actual local demo. If execution is slow, use the labelled fallback rather than inventing a response. Member1/2/3 are speaking roles, not research-authorship records; replace them with your team’s names.\n';
}

// Source page numbers are deliberate: reordering must not detach a photograph,
// native table/chart, connector or citation from the page that owns it.
export const LIVE_VISIBLE_REPLACEMENTS={
 4:[['Same compact deployment. Change the guidance used during training.','Flowers experiment: same compact deployment, different training guidance.']],
 17:[['This Flowers vision teacher is distinct from Qwen A43 in the historical Tomato comparison.','DINOv2 teaches Flowers during training. Qwen is a separate historical Tomato comparator, not a live demo model.']],
 35:[['Adaptive teaching did not earn promotion',liveTitles[35]]],
 36:[['Bridge favors view-guided recipes',liveTitles[36]],['View-guided recipes beat Nested','View-guided recipes beat the Nested baseline']],
 38:[['Compact','Tomato Compact'],['Qwen A43','Qwen (Tomato)']],
 41:[['Demo: operate the image workbench',liveTitles[41]],['Tomato: the application','Tomato Compact'],['Flowers: edit and compare','Flowers: A17 and B17'],['Whole image, crop, three classes','3 classes; Run a photo or crop'],['A17 / B17, actual inputs, response trail','A17 ordinary; B17 view-matched'],['5 minutes: change pixels, inspect both students, return to the study','Flowers: original and edited inputs; A17 and B17 answer both.']]
};

export async function applyLiveFirst({presentation}){
 if(presentation.slides.items.length!==50)throw Error('Expected the accepted 50-slide deck');
 const original=presentation.slides.items.slice(),before=original.map(s=>s.toSnapshot());
 presentation.slides.reorder(LIVE_SLIDE_ORDER.map(n=>before[n-1].aid));
 const changes=[];
 for(const p of LIVE_SPEECH){
  const slide=presentation.slides.items[p.n-1],source=before[p.sourceN-1];
  if(slide.toSnapshot().aid!==source.aid)throw Error('Slide identity mismatch '+p.n);
  for(const [old,value]of LIVE_VISIBLE_REPLACEMENTS[p.sourceN]||[]){const hits=slide.shapes.items.filter(s=>s.toSnapshot().text===old);if(hits.length!==1)throw Error('Expected one copy anchor '+p.sourceN+': '+old);hits[0].text=value;}
  const folio=slide.shapes.items.find(s=>s.toSnapshot().name==='folio');if(!folio)throw Error('Missing folio '+p.n);folio.text=String(p.n).padStart(2,'0');
  const citations=source.notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0];if(!citations)throw Error('Missing sources '+p.sourceN);
  slide.speakerNotes.text=liveNotesText(p,citations);slide.hidden=p.backup;
  changes.push({slide:p.n,sourceSlide:p.sourceN,aid:source.aid,visibleCopyChanges:(LIVE_VISIBLE_REPLACEMENTS[p.sourceN]||[]).length,folioChanged:p.n!==p.sourceN,notesChanged:source.notes.text!==slide.speakerNotes.text});
 }
 return {before,changes};
}
