import fs from 'node:fs';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {SPEECH_20261102 as ACCEPTED_PAGES} from './leaflab_presentation_20261102.mjs';
import {wordCount} from './leaflab_member_scripts_20261031.mjs';

export const ROOT = '/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
export const SOURCE = '/Users/virayatta/Downloads/LeafLab_Updated_Editable_50_Slides_2026-11-02.pptx';
export const SOURCE_SHA = '5e1fa7026216d251b13e5fb532c070cd5f7e502838dbbf5ee196daebe6d1e043';
export const NARRATION = fileURLToPath(new URL('../docs/presentation/LEAFLAB_SIMPLE_NARRATION_20261102.md', import.meta.url));
export const BUILD = ROOT + '/.simple-scripts-20261102';
export const OUTPUT = ROOT + '/output/LeafLab_Simple_Scripts_50_Slides_2026-11-02.pptx';
export const memberPath = member => `${ROOT}/output/LeafLab_Member_${member}_Simple_Script_2026-11-02.md`;
export const memoryPath = ROOT + '/output/LeafLab_MEMORY_CUES_2026-11-02.md';
export const demoPath = ROOT + '/output/LeafLab_Demo_Cues_2026-11-02.md';
const field = (text, label) => {
  const prefix = '**' + label + ':** ';
  return text.split('\n').find(line => line.startsWith(prefix))?.slice(prefix.length) || '';
};
const time = seconds => `${Math.floor(Math.round(seconds) / 60)}:${String(Math.round(seconds) % 60).padStart(2, '0')}`;

export function loadNarration() {
  const text = fs.readFileSync(NARRATION, 'utf8');
  const slides = [], demo = [];
  for (const block of text.split(/\n(?=##)/u)) {
    const slideHeading = block.match(/^### (\d{2}) — (.+)/u);
    const demoHeading = block.match(/^### Demo (\d) — (.+)/u);
    if (slideHeading) {
      const n = Number(slideHeading[1]), accepted = ACCEPTED_PAGES[n - 1];
      assert.equal(slideHeading[2], accepted?.title, 'unchanged visible title ' + n);
      const page = {n, title: accepted.title, member: accepted.member, backup: accepted.backup,
        cue: field(block, 'Remember'), say: field(block, 'Say'), point: field(block, 'Point'), ifAsked: field(block, 'If asked')};
      for (const key of ['cue', 'say', 'point']) assert.ok(page[key], 'missing ' + key + ' on slide ' + n);
      slides.push(page);
    }
    if (demoHeading) demo.push({n: Number(demoHeading[1]), title: demoHeading[2], seconds: Number.parseInt(field(block, 'Budget'), 10), action: field(block, 'Do'), say: field(block, 'Say'), ifShown: field(block, 'If shown')});
  }
  assert.deepEqual(slides.map(p => p.n), Array.from({length: 50}, (_, i) => i + 1));
  assert.deepEqual(demo.map(d => d.n), [1, 2, 3, 4, 5, 6]);
  const conditions = Object.fromEntries(['new', 'saved', 'pending', 'failed', 'changed', 'unchanged', 'wrong input'].map(key => [key, field(text, 'If ' + key)]));
  return {slides, demo, conditions, handovers: {18: field(text, 'After 18'), 36: field(text, 'After 36')}, operatorSafety: field(text, 'Operator safety'),
    demoPreface: text.match(/## Five-minute operated demo\n\n([^\n]+)/u)[1],
    narrationSha256: crypto.createHash('sha256').update(text).digest('hex')};
}

export function pacing(source) {
  const pages = source.slides.filter(p => !p.backup && p.n !== 41);
  const nonDemoWords = pages.reduce((sum, p) => sum + wordCount(p.say), 0);
  const handoverWords = Object.values(source.handovers).reduce((sum, say) => sum + wordCount(say), 0);
  const nonDemoSpeakingSeconds = nonDemoWords * 60 / 110, handoverSpeakingSeconds = handoverWords * 60 / 110;
  const demoSeconds = source.demo.reduce((sum, d) => sum + d.seconds, 0);
  const pointingSeconds = [pages.length * 3, pages.length * 5], physicalHandoverSeconds = [20, 40];
  return {wordsPerMinute: 110, nonDemoWords, nonDemoSpeakingSeconds, handoverWords, handoverSpeakingSeconds, demoSeconds,
    demoBaseWords: wordCount(source.slides[40].say) + source.demo.reduce((sum, d) => sum + wordCount(d.say), 0),
    backupWords: source.slides.filter(p => p.backup).reduce((sum, p) => sum + wordCount(p.say), 0),
    memberWords: [1, 2, 3].map(member => pages.filter(p => p.member === member).reduce((sum, p) => sum + wordCount(p.say), 0)),
    pointingSeconds, physicalHandoverSeconds,
    totalSecondsRange: pointingSeconds.map((seconds, i) => nonDemoSpeakingSeconds + handoverSpeakingSeconds + demoSeconds + seconds + physicalHandoverSeconds[i])};
}

function pacingText(source) {
  return 'Whole talk: roughly **22–24 minutes**, including a five-minute demo. This is a calculated plan, not measured rehearsal. Do not add filler.';
}

export function memberMarkdown(source, member) {
  const pages = source.slides.filter(p => p.member === member && !p.backup);
  const backups = source.slides.filter(p => p.member === member && p.backup), p = pacing(source);
  const normalWords = p.memberWords[member - 1];
  let md = `# LeafLab — Member ${member} simple speaking script\n\n2 November 2026. Main slides ${pages[0].n}–${pages.at(-1).n}. Companion to the Simple Scripts deck; the visible slides are unchanged.\n\nRead **Say** aloud. Use **Remember** to recover the idea without memorizing every word. **Point** is one action. Use **If asked** only for a relevant question. “Dino vee two” is DINOv2 on the slide; “A seventeen” and “B seventeen” are A17 and B17.\n\n## Your pacing\n\nYour non-demo Say text has **${normalWords} words**, about **${time(normalWords * 60 / 110)}** at 110 words per minute, before pointing and speaker changes.${member === 3 ? ' You also operate the five-minute demo.' : ''}\n\n${pacingText(source)}\n\n## Your slides\n`;
  for (const page of pages) {
    md += slideMarkdown(page);
    if (source.handovers[page.n]) md += `\n**Handover:** ${source.handovers[page.n]}\n`;
    if (page.n === 41) md += '\n' + demoMarkdown(source, false);
  }
  md += '\n## Your hidden Q&A slides\n\nOpen these only for a relevant question. Their words are not in the main-talk estimate.\n';
  for (const page of backups) md += slideMarkdown(page);
  return md + '\n## One simple rehearsal\n\nLook at the cue, explain the idea, and point once. Keep the important limit in Say. If a sentence feels difficult, practise it slowly rather than adding more words. Time your part with the other speakers. Member numbers describe speaking roles, not research authorship.\n';
}

function slideMarkdown(page) {
  return `\n### ${String(page.n).padStart(2, '0')} — ${page.title}\n\n**Remember:** ${page.cue}\n\n**Say:** ${page.say}\n\n**Point:** ${page.point}\n${page.ifAsked ? '\n**If asked:** ' + page.ifAsked + '\n' : ''}`;
}

export function memoryMarkdown(source) {
  let md = '# LeafLab — MEMORY CUES\n\n2 November 2026. Use the cue to recover the idea; the member scripts contain the exact Say lines. Member1: slides1–18. Member2:19–36. Member3:37–44 and the demo.\n\n| Slide | Member | Use | Remember |\n|---:|---:|---|---|\n';
  for (const page of source.slides) md += `| ${String(page.n).padStart(2, '0')} | ${page.member} | ${page.backup ? 'Q&A' : page.n === 41 ? 'Demo' : 'Main'} | ${page.cue} |\n`;
  return md + '\nThe main talk is planned for roughly 22–24 minutes, including five minutes of demo operation. Rehearse it; do not fill time with extra words.\n';
}

export function demoMarkdown(source, includeIntroduction = true) {
  const p = pacing(source);
  let md = `${includeIntroduction ? '# LeafLab — short demo cue sheet' : '## Five-minute demo cues'}\n\n${source.demoPreface}\n\nBase speech, including the introduction: **${p.demoBaseWords} words**, about **${time(p.demoBaseWords * 60 / 110)}** at 110 words per minute. The remaining time is for actual operation and conditional lines, not extra narration.\n`;
  if (includeIntroduction) md += '\n**Opening from slide41:** ' + source.slides[40].say + '\n';
  for (const step of source.demo) md += `\n### ${step.n}. ${step.title}\n\nPlan: ${step.seconds} seconds.\n\n**Do:** ${step.action}\n\n**Say:** ${step.say}\n${step.ifShown ? '\n**If shown:** ' + step.ifShown + '\n' : ''}`;
  md += '\n### Words for the actual result\n\nChoose only a line that is true.\n';
  for (const [condition, say] of Object.entries(source.conditions)) md += `\n**If ${condition}:** ${say}\n`;
  return md + '\n**Operator safety:** ' + source.operatorSafety + '\n';
}

export function notesText(source, page, citations) {
  let note = `Member ${page.member}  ${page.backup ? 'Q&A only' : page.n === 41 ? 'Five-minute demo' : 'Simple narration'}\n\nRemember: ${page.cue}\n\nSay:\n${page.say}\n\nPoint:\n${page.point}\n\n`;
  if (page.ifAsked) note += 'If asked:\n' + page.ifAsked + '\n\n';
  if (source.handovers[page.n]) note += 'Handover:\n' + source.handovers[page.n] + '\n\n';
  if (page.n === 41) {
    note += 'Operator route (introduction above is included in five minutes):\n';
    for (const step of source.demo) note += `${step.n}. ${step.title} (${step.seconds}s planned)\nDo: ${step.action}\nSay: ${step.say}\n${step.ifShown ? 'If shown: ' + step.ifShown + '\n' : ''}\n`;
    for (const [condition, say] of Object.entries(source.conditions)) note += `If ${condition}: ${say}\n`;
    note += '\n' + source.operatorSafety + '\n\n';
  }
  return note + citations;
}
