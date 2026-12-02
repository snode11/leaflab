import fs from 'node:fs';
import {alignedStory} from './leaflab_aligned_story_20261102.mjs';
import {demoMarkdown,pacing} from './leaflab_simple_scripts_20261102.mjs';

const story=alignedStory(), timing=pacing(story);
let text='# LeafLab: rehearsal and memory cues\n\nAligned team edition · 2 November 2026. Use this with the aligned 44-slide deck, not an older 50-slide edition.\n\n';
text+='## One sentence everyone remembers\n\nTomato motivates the practical problem. Flowers tests better teaching for the small model. The workbench lets us inspect actual inputs, answers and mistakes.\n\n';
text+='## One cue for every slide\n\n| Slide | Member | Visible title | Remember |\n| --- | --- | --- | --- |\n';
for (const s of story.slides) text+=`| ${String(s.n).padStart(2,'0')} | ${s.member} | ${s.title} | ${s.cue} |\n`;
text+='\n## Exact handovers\n\n';
for (const [n,words] of Object.entries(story.handovers)) text+=`After slide ${n}: **${words}**\n\n`;
text+='## Calculated pacing\n\n';
text+=`The non-demo speech totals ${timing.nonDemoWords} words (${timing.memberWords.join(' / ')} by member). Handovers add ${timing.handoverWords} words. At 110 words per minute, plus pointing and physical handovers, the full route is about 22:00–23:46 including the five-minute demo. This is a plan, not completed rehearsal.\n\n`;
text+=demoMarkdown(story,true).replace(/^# .+\n/u,'## Unchanged five-minute operated demo\n');
text+='\n## Practise in five passes\n\n1. Explain the whole project in one minute without slides.\n2. Swap topics: Member 1 explains B versus A; Member 2 explains the Tomato failure; Member 3 explains branch averaging.\n3. Speak the short Say text, point once, and move on. Do not read optional Q&A expansions.\n4. Rehearse the demo with the visible model names and actual Run/Load state. Use the labelled saved fallback if necessary; never invent an outcome.\n5. Time the full talk on the presentation laptop, then practise one question outside your own section.\n\nCheck the physical projector, agree actual individual contributions, retain attributions, and follow the institution’s AI-assistance requirements. Internal software checks do not replace these human steps.\n';
const dest='docs/presentation/LEAFLAB_REHEARSAL_AND_MEMORY_CUES_20261102.md';
fs.writeFileSync(dest,text,{flag:'wx'});
process.stdout.write(JSON.stringify({file:dest,slides:story.slides.length,words:timing.nonDemoWords})+'\n');
