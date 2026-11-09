import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';

const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const source=process.env.LEAFLAB_NATIVE_SNAPSHOT || root+'/pre-native-components-20261029.json';
const saved=JSON.parse(await fs.readFile(source,'utf8'));
const before=JSON.parse(await fs.readFile(root+'/pre-native-components-20261029.json','utf8'));

function strings(value){
  if(typeof value==='string')return value;
  if(Array.isArray(value))return value.map(strings).join(' ');
  if(value&&typeof value==='object')return Object.values(value).map(strings).join(' ');
  return '';
}

test('all forty pages have genuinely editable visible text, not one flattened image',()=>{
  assert.equal(saved.length,40);
  for(const s of saved){
    assert.ok(s.shapes.filter(x=>x.text?.trim()).length>=3,`slide ${s.index+1}: native text missing`);
    for(const im of s.images)assert.ok(im.frame.width*im.frame.height<1280*720*.7,`slide ${s.index+1}: full-slide image`);
  }
});
test('slide identities, ordering and backup visibility survive reconstruction',()=>{
  assert.deepEqual(saved.map(s=>s.aid),before.map(s=>s.aid));
  assert.deepEqual(saved.filter(s=>s.hidden).map(s=>s.index+1),[35,36,37,38,39,40]);
  for(const s of saved){
    const narration=before[s.index].notes.text.split('\n\nSource:')[0].trim();
    assert.ok(s.notes.text.includes(narration),`slide ${s.index+1}: narration changed`);
  }
});
test('exact results are editable text and exact seed results are a native table',()=>{
  const result=saved[22].shapes.map(s=>s.text||'').join(' ');
  for(const required of ['86.82%','91.21%','+4.40','3.6805','5.1030'])assert.ok(result.includes(required),required);
  assert.equal(saved[23].tables.length,1);
  const table=strings(saved[23].tables[0]);
  for(const required of ['86.35%','91.09%','87.01%','91.35%','87.09%','91.20%'])assert.ok(table.includes(required),required);
});
test('architecture pages contain native diagrams and backup evidence remains native',()=>{
  for(const n of [10,11,12,14,16,18])assert.ok(saved[n-1].shapes.length>=10,`slide ${n}: editable diagram missing`);
  for(const n of [19,22,24,28,35,37,39,40])assert.ok(saved[n-1].tables.length>0,`slide ${n}: native table missing`);
  assert.ok(saved[24].charts.length>0,'native gains/harms chart missing');
  assert.deepEqual(saved[24].charts[0].categoriesReadback,['Corrections','Regressions']);
  assert.deepEqual(saved[24].charts[0].seriesReadback[0].values,[1182,417]);
  assert.ok(saved[31].notes.text.includes('64834'));
  assert.ok(saved[31].notes.text.includes('Pull apart'));
});

test('method diagrams make ten outputs and the relative-only control explicit',()=>{
  assert.equal(saved[9].shapes.filter(s=>/^LeafLab editable v1 \/ feature vector \d$/.test(s.name)).length,10);
  const control=saved[17].shapes.map(s=>s.text||'').join(' ');
  assert.ok(control.includes('Relative term only (R)'));
  assert.ok(control.includes('tπ(j)'));
  assert.ok(control.includes('sⱼ'));
  const relative=saved[16].shapes.map(s=>s.text||'').join(' ');
  assert.ok(relative.includes('sⱼ'));assert.ok(relative.includes('s₀'));
});
test('display rounding and Tomato reference-class supports are clearly labelled',()=>{
  assert.ok(saved[22].shapes.some(s=>s.text?.includes('rounded independently')));
  assert.ok(saved[28].shapes.some(s=>s.text?.includes('Class support')));
});
test('reviewed title and interval table have comfortable editing room',()=>{
  assert.ok(saved[5].shapes.find(s=>s.name==='LeafLab editable v1 / title').frame.top>=32);
  assert.ok(saved[34].tables[1].frame.width>=615);
});
