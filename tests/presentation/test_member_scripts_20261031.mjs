import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {SPEECH,DEMO,HANDOVERS,ROOT,OUTPUT,wordCount,timing,memberMarkdown} from '../../tools/leaflab_member_scripts_20261031.mjs';

const baseline=JSON.parse(fs.readFileSync(ROOT+'/fifty-visual-20261031.json','utf8'));
const file=ROOT+'/fifty-member-scripts-20261031.json';
const after=fs.existsSync(file)?JSON.parse(fs.readFileSync(file,'utf8')):baseline;

test('three members cover all fifty pages with the approved main and backup structure',()=>{
 assert.deepEqual(SPEECH.map(p=>p.n),Array.from({length:50},(_,i)=>i+1));
 assert.deepEqual([1,2,3].map(m=>SPEECH.filter(p=>!p.backup&&p.member===m).map(p=>p.n)),[Array.from({length:18},(_,i)=>i+1),Array.from({length:18},(_,i)=>i+19),Array.from({length:8},(_,i)=>i+37)]);
 assert.deepEqual(SPEECH.filter(p=>p.backup).map(p=>p.n),[45,46,47,48,49,50]);
 assert.deepEqual(SPEECH.filter(p=>p.backup).map(p=>p.member),[2,2,3,3,1,1]);
});
test('simple scripts leave pointing room at the requested110-word planning pace',()=>{
 for(const p of SPEECH){
  assert.ok(wordCount(p.cue)<=6,`long memory cue:${p.n}`);
  for(const sentence of p.say.split(/[.!?]+/u).filter(s=>s.trim()))assert.ok(wordCount(sentence)<=24,`long spoken sentence:${p.n}`);
  if(!p.backup&&p.n!==41)assert.ok(wordCount(p.say)*60/110<=p.seconds-2,`no pointing room:${p.n}`);
 }
});
test('the plan is23 minutes, with17 narration,5 demo and1 buffer',()=>{
 assert.equal(timing().total,1380);
 assert.deepEqual([1,2,3].map(m=>SPEECH.filter(p=>!p.backup&&p.n!==41&&p.member===m).reduce((n,p)=>n+p.seconds,0)),[420,420,180]);
 assert.equal(SPEECH[40].seconds,300);assert.ok(HANDOVERS[18]&&HANDOVERS[36]);
 assert.equal(timing().slides[41][0],990);
});
test('the demo fits five minutes including its introduction and distinguishes all modes',()=>{
 let end=0;for(const [i,d] of DEMO.entries()){
  assert.equal(d.start,end);assert.ok(d.end>d.start);end=d.end;
  const words=wordCount(d.say)+(i===0?wordCount(SPEECH[40].say):0);
  assert.ok(words*60/110<=d.end-d.start-8,'no actual operation time:'+d.title);
 }
 assert.equal(end,300);
 const script=memberMarkdown(3);
 for(const s of ['completed measurements','a new Run uses fixed weights','what-if','regressions','photograph 4','does not press Run'])assert.ok(script.includes(s),s);
 assert.ok(!script.includes('55374'));
});
test('the main spoken claims keep the key teaching and evidence boundaries',()=>{
 assert.match(SPEECH[18].say,/already learns from labels and a global teacher target/u);
 assert.match(SPEECH[19].say,/keeps everything in A/u);
 assert.match(SPEECH[22].say,/breaks only the pairing/u);
 assert.match(SPEECH[14].say,/what-if calculation/u);
 assert.match(SPEECH[28].say,/eighty-six point eight two/u);
 assert.match(SPEECH[28].say,/ninety-one point two one/u);
 assert.match(SPEECH[28].say,/four point four percentage points/u);
 assert.match(SPEECH[30].say,/four hundred and seventeen regressions/u);
 assert.match(SPEECH[33].say,/crosses zero/u);
 assert.match(SPEECH[38].say,/five out of ten source labels/u);
 assert.match(SPEECH[39].say,/do not know the crop’s true disease label/u);
});
test('every updated PowerPoint note matches its easy script and retains original sources',()=>{
 for(const p of SPEECH){
  const notes=after[p.n-1].notes.text;
  assert.ok(notes.includes('Remember: '+p.cue),`new cue missing:${p.n}`);
  assert.ok(notes.includes(p.say),`new spoken paragraph missing:${p.n}`);
  assert.ok(notes.includes(p.point),`show cue missing:${p.n}`);
  const sources=baseline[p.n-1].notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)[0];
  assert.ok(notes.endsWith(sources),`source trail changed:${p.n}`);
 }
});
test('notes-only edits leave every native visual object and visibility unchanged',()=>{
 const visual=s=>{const v=structuredClone(s);delete v.notes;for(const c of v.charts)delete c.formatReadback;return v;};
 assert.deepEqual(after.map(visual),baseline.map(visual));
});
test('each member file has exactly its assigned scripts and handover or demo cues',()=>{
 for(const member of [1,2,3]){
  const file=`${OUTPUT}/LeafLab_Member_${member}_Easy_Speaking_Script_2026-10-31.md`;
  assert.ok(fs.existsSync(file),`missing member file:${member}`);
  const md=fs.readFileSync(file,'utf8');assert.equal(md,memberMarkdown(member));
  for(const p of SPEECH.filter(p=>p.member===member))assert.ok(md.includes(p.say),`member script missing:${p.n}`);
  assert.match(md,/rehearsal targets, not measured speaking times/u);
 }
});
