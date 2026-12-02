import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const before=JSON.parse(fs.readFileSync(root+'/fifty-final.json','utf8'));
const path=process.env.LEAFLAB_VISUAL_SNAPSHOT||root+'/fifty-visual-20261031.json';
const after=fs.existsSync(path)?JSON.parse(fs.readFileSync(path,'utf8')):before;
const shape=(n,id)=>after[n-1].shapes.find(x=>x.aid===id);
const cy=x=>x.frame.top+x.frame.height/2;

test('overview resize sequence shares one horizontal centreline',()=>{
  const source=shape(9,'sh/9sfuton2');
  for(const id of ['sh/cr6hg3ep','sh/dsfy9ofa'])assert.ok(Math.abs(cy(source)-cy(shape(9,id)))<0.01,'resize nodes are above the photograph centre');
});
test('overlapping crop illustration identifies a real half-size window and matching capture',()=>{
  const s=after[9],window=shape(10,'sh/ojy98ji5'),photo=s.images[0].frame;
  assert.equal(window.frame.width,photo.width/2);assert.equal(window.frame.height,photo.height/2);
  assert.equal(window.line.width,3,'the first actual crop window must be visually distinct');
  assert.ok(s.shapes.some(x=>x.name==='LeafLab visual QA / detail-one capture outline'));
  assert.ok(s.shapes.some(x=>x.text==='Detail 1 highlighted'));
});
test('the ten on the matched-view slide has an adjacent descriptive caption',()=>{
  const s=after[19],caption=s.shapes.find(x=>x.name==='LeafLab visual QA / matched-pairs caption');
  assert.ok(caption,'unlabelled ten');assert.equal(caption.text,'matched\nview pairs');
  assert.ok(caption.frame.top>=shape(20,'sh/epkru5gn').frame.top+shape(20,'sh/epkru5gn').frame.height);
});
test('the count chart uses locale-independent integer formats without changing counts',()=>{
  const chart=after[30].charts[0];
  assert.equal(chart.formatReadback?.dataLabels,'0','locale-sensitive grouped chart labels');
  assert.equal(chart.formatReadback?.valueAxis,'0');
  assert.deepEqual(chart.seriesReadback[0].values,[1182,417]);
});
test('Bridge percentages occupy a separate aligned numeric column',()=>{
  const s=after[46],labels=s.shapes.find(x=>x.name==='LeafLab visual QA / bridge labels');
  const values=s.shapes.find(x=>x.name==='LeafLab visual QA / bridge values');
  assert.ok(labels&&values,'space-aligned Bridge metrics');
  assert.equal(labels.text,'Nested\nView-matched\nRelative');
  assert.equal(values.text,'90.654%\n92.647%\n92.712%');
  assert.equal(labels.frame.top,values.frame.top);assert.equal(labels.frame.height,values.frame.height);
  assert.ok(labels.frame.left+labels.frame.width<=values.frame.left);
});
test('fifty slides retain notes, visibility, evidence, photographs and other slide contents',()=>{
  assert.equal(after.length,50);
  const changed=new Set([9,10,20,31,47]);
  for(let i=0;i<50;i++){
    assert.equal(after[i].notes.text,before[i].notes.text);assert.equal(after[i].hidden,before[i].hidden);
    assert.deepEqual(after[i].images,before[i].images);
    assert.deepEqual(after[i].tables,before[i].tables);
    if(!changed.has(i+1))assert.deepEqual(after[i],before[i],`unexpected change on slide ${i+1}`);
  }
  assert.equal(after.reduce((sum,s)=>sum+s.connectorReadback.length,0),50);
  assert.equal(after.reduce((sum,s)=>sum+s.tables.length,0),17);
});
