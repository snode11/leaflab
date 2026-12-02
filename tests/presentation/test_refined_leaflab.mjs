import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';

const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const before=JSON.parse(await fs.readFile(root+'/presentation-polish-before.json','utf8'));
const saved=JSON.parse(await fs.readFile(process.env.LEAFLAB_REFINED_SNAPSHOT||root+'/presentation-polish-before.json','utf8'));
const words=s=>s.trim().split(/\s+/u).filter(Boolean).length;
const text=n=>saved[n-1].shapes.map(x=>x.text||'').join('\n');

test('refinement preserves the forty identities and hidden backup structure',()=>{
  assert.equal(saved.length,40);
  assert.deepEqual(saved.map(s=>s.aid),before.map(s=>s.aid));
  assert.deepEqual(saved.filter(s=>s.hidden).map(s=>s.index+1),[35,36,37,38,39,40]);
  for(let i=0;i<40;i++){
    assert.deepEqual(saved[i].images,before[i].images,'original image changed on slide '+(i+1));
    assert.ok(saved[i].shapes.filter(x=>x.text?.trim()).length>=3);
  }
});

test('all reported numeric tables and the gains/harms chart remain unchanged',()=>{
  for(const n of [22,24,25,28,29,35,37,39,40]){
    assert.deepEqual(saved[n-1].tables.map(t=>t.cellsReadback),before[n-1].tables.map(t=>t.cellsReadback),'data table '+n);
  }
  assert.deepEqual(saved[24].charts,before[24].charts);
  for(const n of [23,26,27,38]){
    const original=before[n-1].shapes.map(s=>s.text||'').join(' ').match(/[+−-]?\d+(?:\.\d+)?%?/gu)||[];
    const current=text(n).match(/[+−-]?\d+(?:\.\d+)?%?/gu)||[];
    for(const value of original)assert.ok(current.includes(value),`slide ${n}: value ${value} missing`);
  }
});

test('main Tomato limitations explicitly explain unsupported healthy/background input',()=>{
  assert.match(text(30),/healthy[\s\S]*background/iu);
  assert.match(text(30),/reject|rejection/iu);
  assert.match(saved[3].notes.text,/three disease categories/iu);
  assert.match(saved[29].notes.text,/high score/iu);
});

test('main recipe comparison is an editable plain-language matrix',()=>{
  assert.equal(saved[18].tables.length,1);
  const cells=saved[18].tables[0].cellsReadback;
  const all=cells.flat().join(' ');
  for(const term of ['Labels + global','Matched views','Relative term','Disrupted'])assert.ok(all.includes(term),term);
  assert.equal(cells.length,5);
  assert.equal(cells[0].length,4);
});

test('practical contribution is visible without claiming Tomato transfer',()=>{
  assert.match(text(33),/student/iu);
  assert.match(text(33),/teacher/iu);
  assert.match(text(33),/Tomato/iu);
  assert.match(text(5),/Tomato/iu);
  assert.match(text(5),/Flowers/iu);
  assert.match(text(34),/4\.40/u);
});

test('every main slide has a cue and a bounded separate spoken script',()=>{
  let spoken=0,seconds=0;
  for(let i=0;i<34;i++){
    const n=saved[i].notes.text;
    assert.match(n,/Presenter cue:/u,'cue on '+(i+1));
    if(i===31)continue;
    const match=n.match(/Narration budget: (\d+) seconds[\s\S]*?Spoken script:\n([\s\S]*?)\n\nPresenter action:/u);
    assert.ok(match,'separate narration on '+(i+1));
    const budget=Number(match[1]),count=words(match[2]);
    assert.ok(count<=Math.ceil(budget*110/60),`slide ${i+1}: ${count} words > ${budget}s at 110 wpm`);
    spoken+=count;seconds+=budget;
    assert.match(n,/Source:/u);
  }
  assert.equal(seconds,1020);
  assert.ok(spoken<=1870);
});

test('demo notes map actual saved interaction to a five-minute slot, without padding',()=>{
  const n=saved[31].notes.text;
  assert.match(n,/300 seconds/u);
  assert.match(n,/connected-v4\.html/u);
  for(const term of ['Tomato','Flowers','Pull apart','regression','healthy','background','saved replay'])assert.ok(n.includes(term),term);
  const chunks=[...n.matchAll(/Say:\n([\s\S]*?)\n\n/g)].map(x=>x[1]);
  assert.equal(chunks.length,6);
  assert.ok(chunks.reduce((n,t)=>n+words(t),0)<=400,'leave at least 80 seconds for actions/pauses');
});

test('short final titles retain a comfortable fixed header frame',()=>{
  for(const n of [5,6,13,15,16,17,18,19,20,22,23,28,29,30,31,33,34,37,40]){
    const title=saved[n-1].shapes.find(s=>s.name==='LeafLab editable v1 / title');
    assert.ok(title.text.length<=48,`slide ${n}: shorten title for projector`);
    assert.ok(title.frame.top>=32,`slide ${n}: title margin`);
    assert.ok(title.frame.height<=116,`slide ${n}: header crowds body`);
  }
});
