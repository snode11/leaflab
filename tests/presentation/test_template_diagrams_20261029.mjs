import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const slides=JSON.parse(fs.readFileSync(root+'/template-full-final.json'));
const s=n=>slides[n-1];
const names=n=>s(n).shapes.map(v=>v.name||'');
const text=n=>s(n).shapes.map(v=>v.text||'').join('\n');
const pairs=n=>(s(n).connectorReadback||[]).map(e=>[e.fromName,e.toName]);

test('decorative neural fragments cannot masquerade as model topology',()=>{
  for(const n of [6,14,19,33]){
    assert.equal(names(n).filter(v=>/arm-[ABCD]-(?:edge|node|out|input-link|input-arrow)/u.test(v)).length,0,'legacy fragments on '+n);
    assert.ok(names(n).some(v=>v.includes('verified diagram /')&&v.includes('student')),'labelled real module on '+n);
  }
});

test('all ten encoded feature vectors are connected, with known feature dimension',()=>{
  const out=pairs(10).filter(([a])=>a==='LeafLab verified diagram / s10 / encoder');
  assert.equal(out.length,10);
  assert.equal(new Set(out.map(([,b])=>b)).size,10);
  assert.match(text(10),/576/u);
});

test('attention depends on detail features, and pooling combines logits with view-normalized weights',()=>{
  const edges=pairs(11).map(([a,b])=>[a.split(' / ').at(-1),b.split(' / ').at(-1)].join('>'));
  for(const edge of ['features>projection','projection>classifier','projection>attention','classifier>logits','attention>weights','logits>pool','weights>pool','pool>pooled_logits'])assert.ok(edges.includes(edge),edge);
  assert.ok(!edges.includes('logits>attention'),'attention is not computed from classifier logits');
  assert.match(text(11),/Softmax over 9 views/u);
  assert.match(text(11),/pooled detail logits/iu);
});

test('each real arrow binds both endpoints to shapes on its own slide',()=>{
  const checked=slides.reduce((n,s)=>n+(s.connectorReadback?.length||0),0);
  assert.ok(checked>35,'must inspect actual connector facades');
  for(const slide of slides){
    const ids=new Set(slide.shapes.map(sh=>sh.id));
    for(const edge of slide.connectorReadback||[]){
      assert.ok(ids.has(edge.fromElementId),'missing source on '+(slide.index+1));
      assert.ok(ids.has(edge.toElementId),'missing target on '+(slide.index+1));
      assert.notEqual(edge.fromElementId,edge.toElementId);
      assert.ok(Number.isInteger(edge.fromIdx)&&Number.isInteger(edge.toIdx));
      assert.ok(edge.tail?.type>0,'directional target arrowhead on '+(slide.index+1));
    }
  }
});

test('supervision and permutation drawings state their training-only meaning',()=>{
  assert.match(text(14),/Training-only/u);
  assert.match(text(15),/Training-only KL/u);
  assert.match(text(16),/per-view logits/u);
  assert.match(text(17),/logits/u);
  assert.match(text(18),/actual training permutes all 9 teacher detail/u);
});
