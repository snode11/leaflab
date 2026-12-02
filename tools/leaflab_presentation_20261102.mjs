import {ROOT, LIVE_SPEECH, HANDOVERS, liveNotesText, liveTiming} from './leaflab_demo_aligned_20261101.mjs';
import {clock} from './leaflab_member_scripts_20261031.mjs';

// Edit the accepted Ready deck in its existing order, never its older ancestor.
export const SOURCE = '/Users/virayatta/Downloads/LeafLab_Ready_Editable_50_Slides_2026-11-01.pptx';
export const SOURCE_SHA = '5318644dae461d30099a45437648748c84dfd58eda99b7383fd91191aaff9dbb';
export const BUILD = ROOT + '/.whole-presentation-20261102';
export const OUTPUT = ROOT + '/output/LeafLab_Updated_Editable_50_Slides_2026-11-02.pptx';
export const memberPath = member => `${ROOT}/output/LeafLab_Member_${member}_Speaking_Script_2026-11-02.md`;
export const operatorPath = ROOT + '/output/LeafLab_Demo_Operator_Route_2026-11-02.md';

export const VISIBLE_REPLACEMENTS = {
  41: [
    ['Demo: run the trained models', 'Demo: run or load exact answers'],
    ['3 classes; Run a photo or crop', '3 classes; whole photograph or crop']
  ]
};

export const SPEECH_20261102 = LIVE_SPEECH.map(p => ({
  ...p,
  sourceN: p.n,
  ...(p.n === 29 ? {
    say: 'Ordinary teaching reaches eighty-six point eight two percent. View-matched teaching reaches ninety-one point two one percent. The gain is four point four percentage points. The interval holds these fitted models fixed; it does not cover future training runs. This supports the recipe on this Flowers test.'
  } : {}),
  ...(p.n === 41 ? {
    title: 'Demo: run or load exact answers',
    cue: 'Prepare, run or load, inspect',
    say: 'I will run the trained CPU models or load an exact completed answer. Editing alone runs no model.',
    point: 'Start the five-minute clock. Name Tomato Compact, then Flowers A17 and B17.'
  } : {})
}));

export const DEMO_20261102 = [
  {start: 0, end: 65, title: 'Tomato: whole photograph, then crop',
    action: 'In Tomato, Image experiment, choose Run whole photograph. Draw a close crop, then Run this crop once. Wait for the linked response; name any reused receipt. Qwen remains saved evidence.',
    say: 'Tomato Compact chooses among three diseases. Qwen is a historical saved comparator, not running here. Crop truth is unknown, so a changed answer is not a diagnosis correction.'},
  {start: 65, end: 145, title: 'Flowers: identify students, edit, Run or Load',
    action: 'Choose reviewed flowers-74 and its whole-photo control. In Pixel Reveal, paint a small region; choose Keep or Hide. Use Run for missing inputs or Load completed for exact saved inputs. Wait for both actual answers.',
    say: 'Flowers A17 uses ordinary teaching. B17 adds view-matched guidance. Both share the architecture and seed seventeen, but learned separate weights. One source has original and edited inputs; both students answer each. DINOv2 is only a training teacher.'},
  {start: 145, end: 185, title: 'Compare the completed input versions',
    action: 'Open Compare changes on that source. Select the completed edit and whole-photo control. Follow the same named class across versions, keeping both model identities visible.',
    say: 'The two photographs are two input versions, not two models. Each has both students’ actual answers. I follow the same named class across versions.'},
  {start: 185, end: 230, title: 'Inspect the actual ten inputs and branches',
    action: 'Open Inside the answer on the same receipt. Select Whole view, Nine details and Final answer. Inspect one capture. Keep the recorded equal mix and name the selected student.',
    say: 'Each submitted input becomes one overview and nine details. We inspect captured pixels and stored branch outputs. Final probabilities use equal class-wise branch averaging. Inspection and slider calculations make no new model call.'},
  {start: 230, end: 260, title: 'Retain an unfavorable completed example',
    action: 'Load the labelled flowers-4 whole-photo result: A17 Passion flower, B17 Great masterwort. Keep its source label visible. Name it as completed, not a new run.',
    say: 'We keep this unfavorable completed example: A matches its whole-photo label; B does not. Better average performance does not guarantee a better answer on every photograph.'},
  {start: 260, end: 300, title: 'Separate the demo from the complete study',
    action: 'Open More, Whole Flowers study. Show 86.82%, 91.21%, +4.40pp, corrections and regressions. Return to the originating image, then slide42.',
    say: 'This selected A17 and B17 demo tests input sensitivity, not full-study accuracy. The study covers all classes and three fitted seeds, including corrections and regressions. Neither a live edit nor a training-reference photo is a new test-set estimate.'}
];

export const timing20261102 = liveTiming;
export const demoText20261102 = () => DEMO_20261102.map(d => `${clock(d.start)}–${clock(d.end)}  ${d.title}\nDo: ${d.action}\nSay: ${d.say}`).join('\n\n');

export function operator20261102() {
  return `## Models, inputs and actions

- Tomato Compact is the frozen three-disease application recognizer. In Tomato → Image experiment, use **Run whole photograph**, then draw and use **Run this crop**. These original controls submit declared pixels to local CPU inference; there is no extra Next or proxy Run button.
- Flowers A17 is the ordinary/global-teaching Compact102 student. B17 adds view-matched teaching. Both use seed17 and the same architecture, with separately learned weights. Each declared Flowers input goes to both students.
- DINOv2 is the Flowers training-only teacher. Qwen is a historical saved Tomato comparator, not a live demo model. Retained Qwen A43 is not the Flowers student A43.
- One source has original and edited inputs. Each version has both students’ answers. Internally each submitted version becomes one overview and nine details. Do not confuse these input, model and internal-view comparisons.
- Selection and editing make no new model call. **Run** means missing input needs inference; **Load completed** means an exact compatible input has stored results. Never describe reuse as a fresh run. A saved result does not answer a newly changed draft. No training occurs.

## Sources and limits

The chooser separates reviewed examples, **204 Flowers training-reference photos**, and local uploads with unknown labels. Training references are not unseen test examples. A source label belongs to the whole photograph; do not assign it as verified truth for a crop, grey mask or tile edit. Reviewed examples are selected illustrations, not a new random accuracy sample.

Flowers still chooses among 102 classes. Tomato still chooses among three diseases, with no validated healthy/background rejection. Scores are not calibrated diagnosis probabilities. Grey masks and rearrangements can be unusual inputs. Selected A17/B17 CPU responses show input sensitivity, not the three-seed full-study accuracy estimate, biological causation, Tomato improvement or guaranteed per-image superiority.

## Reading order in the same app

Top tabs: **Tomato / Flowers**. Flowers pages: **Image experiments / Compare changes / Inside the answer**. These are sibling pages in the same app, not separate applications. The seven image tools are **Image bench, Pixel Reveal, Keep / Remove, Region Scanner, Zoom Ladder, Tile Lab, Response Reel**.

Operate the original control beside the image. On completion, preserve the source, submitted pixels, model names and receipt while moving to Compare changes and Inside the answer. A captured tile shows actual pixels, not an independent tile prediction or an attention explanation. Keep the recorded 50/50 branch mix; the optional slider only calculates from recorded class probabilities. Response Reel is saved playback. Neither inspection nor playback submits fresh inference.

**More → Whole Flowers study** shows aggregate study evidence, not a benchmark of the current image. It reports the complete official-test comparison, including corrections and regressions. Return to the originating image and then slide42. The 98.75% conditional intervals hold the selected fitted models and class population fixed. They do not cover future training runs, unknown physical subjects or unknown pretraining exposure.

## Before presenting and recovery

Entry: http://127.0.0.1:53800/demo. Main checks the actual port, local CPU readiness, source/receipt linkage, captured assets, remaining allowance, study detour and exact return. The allowance is live operating state; this script intentionally embeds no transient count. Do not infer app acceptance from these presentation checks.

Prepare one Tomato whole-photo/crop operation and one Flowers edit. Read the displayed missing/reused input count before acting. Press an enabled Run once and wait for actual running/completion feedback. If the exact input already exists, Load completed and say so. Selecting, drawing, a spinner or navigation alone is not evidence that a new model call happened.

If a request is uncertain, retain it and use the app’s Recover action instead of submitting twice. Keep failures visible. Do not restart services during the talk. If execution is unavailable, announce the **saved fallback** and load a completed result with the same source and exact pixels. Never present that result as the answer to an unfinished drawing. Do not invent labels or latency.

The five-minute route is not a measured rehearsal. The whole talk is planned for 23 minutes, including handovers. Main and the human speakers still check final browser behavior, native PowerPoint fit and actual timing. Private educational use does not authorize public redistribution of the photographs.

Optional eight-to-ten-minute lab route: inspect Response Reel or test one second hypothesis in Tile Lab / Keep / Remove, only within the authorized remaining allowance. A tour of all seven tools is not required, and selected interactions are not another accuracy evaluation.`;
}

export function notes20261102(p, citations) {
  if (p.n !== 41) return liveNotesText(p, citations);
  const readiness = 'Entry: http://127.0.0.1:53800/demo. Check CPU, source, receipt and allowance. Sources: reviewed examples, 204 training-reference photos, uploads with unknown labels. Training references are not unseen tests. Uncertain request: Recover, never submit twice. Label saved fallback. Full checklist: operator script. Timing is planned, not measured.';
  return `Member 3  Five-minute demo\n\nRemember: ${p.cue}\n\nSay:\n${p.say}\n\nShow:\n${p.point}\n\nOperator route (introduction included):\n${demoText20261102()}\n\n${readiness}\n\n${citations}`;
}

export function member20261102(member) {
  const pages = SPEECH_20261102.filter(p => p.member === member && !p.backup);
  const backups = SPEECH_20261102.filter(p => p.member === member && p.backup);
  const times = timing20261102();
  const role = member === 1 ? 'Explain Tomato, cross the task boundary, then explain the Flowers student and training-only teacher.' : member === 2 ? 'Explain the controlled teaching comparisons, complete Flowers evidence, harms and separate follow-ups.' : 'Explain feature-transfer and Tomato limits, operate the real-model demo, and conclude.';
  let md = `# LeafLab — Member ${member} speaking script\n\n2 November 2026. Companion to LeafLab_Updated_Editable_50_Slides_2026-11-02.pptx.\n\n## Your part\n\n${role}\n\nMain slides ${pages[0].n}–${pages.at(-1).n}. Planned allocation: ${member === 3 ? '8:20 including the five-minute demo' : '7:20 including handover'}. The full route is 23 minutes: 17 minutes narration, five minutes demo, one minute handovers/buffer. These are targets, not measured speaking times. Planning pace: 110 words/minute. Read Say aloud; Remember and Show are private cues.\n\n## Slide-by-slide\n`;
  for (const p of pages) {
    const [start, end] = times.slides[p.n];
    md += `\n### ${String(p.n).padStart(2, '0')} — ${p.title}\n\n${clock(start)}–${clock(end)} in the full talk. ${p.seconds} seconds.\n\n**Remember:** ${p.cue}\n\n**Say:** ${p.say}\n\n**Show:** ${p.point}\n`;
    if (HANDOVERS[p.n]) md += `\n**Handover:** ${HANDOVERS[p.n]}\n`;
    if (p.n === 41) md += '\n### Five-minute operator route\n\n' + demoText20261102() + '\n\n' + operator20261102() + '\n';
  }
  md += '\n## Hidden Q&A backups\n\nSlides45–50 remain hidden from normal playback. Use only the relevant question.\n';
  for (const p of backups) md += `\n### ${p.n} — ${p.title}\n\n**Remember:** ${p.cue}\n\n**Say:** ${p.say}\n\n**Show:** ${p.point}\n`;
  return md + '\n## Rehearse honestly\n\nExplain each visible slide using its cue. Point once, preserve the qualification, and move on. Time your whole part with the actual local demo. If execution is slow, use the labelled fallback rather than inventing a response. Member1/2/3 are speaking roles, not research-authorship records; replace them with your team’s names.\n';
}

export function apply20261102(presentation) {
  if (presentation.slides.items.length !== 50) throw Error('Expected the accepted fifty-slide Ready deck');
  const changes = [];
  for (const p of SPEECH_20261102) {
    const slide = presentation.slides.items[p.n - 1];
    const before = slide.toSnapshot();
    for (const [old, value] of VISIBLE_REPLACEMENTS[p.n] || []) {
      const hits = slide.shapes.items.filter(s => s.toSnapshot().text === old);
      if (hits.length !== 1) throw Error('Expected one visible anchor on slide ' + p.n + ': ' + old);
      hits[0].text = value;
    }
    const citations = before.notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0];
    if (!citations) throw Error('Missing sources on slide ' + p.n);
    const nextNotes = notes20261102(p, citations);
    if (nextNotes !== before.notes.text) slide.speakerNotes.text = nextNotes;
    if (before.hidden !== p.backup) throw Error('Unexpected hidden-slide state on slide ' + p.n);
    changes.push({slide: p.n, aid: before.aid, visibleCopyChanges: (VISIBLE_REPLACEMENTS[p.n] || []).length, notesChanged: nextNotes !== before.notes.text});
  }
  return changes;
}
