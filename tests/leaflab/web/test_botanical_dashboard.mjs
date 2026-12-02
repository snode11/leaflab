import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
const path=new URL('../../../src/leaflab/web/botanical-viz.mjs',import.meta.url);
const v=existsSync(path)?await import(path):{};
test('metric visualizations use the exact finite values, qualified scope and an accessible table',()=>{
 assert.equal(typeof v.renderValueBars,'function');
 const html=v.renderValueBars({title:'Generated paired panel',unit:'%',scope:'Generated exposed validation only · same 1020 photographs',rows:[
  {id:'a',label:'Original Compact · three-seed mean',value:87.12},{id:'b',label:'Compact · seed 29',value:88.43} ]});
 assert.match(html,/<svg[^>]*role="img"/);assert.match(html,/<caption>/);assert.match(html,/data-value="87.12"/);
 assert.match(html,/87.12%/);assert.match(html,/88.43%/);assert.match(html,/three-seed mean/);assert.match(html,/same 1020 photographs/);
 assert.doesNotMatch(html,/99.61|field accuracy|confidence/);
});
test('missing, nonfinite or incompatible chart data is unavailable rather than a zero bar',()=>{
 for(const rows of [[],[{id:'a',label:'Missing',value:null}],[{id:'a',label:'Bad',value:Infinity}]]){
  const html=v.renderValueBars({title:'Missing',unit:'%',scope:'generated',rows});assert.match(html,/unavailable/i);assert.doesNotMatch(html,/<rect[^>]*data-value=/);
 }
});
test('paired visualization reconciles corrections/regressions and preserves the seed-photo unit',()=>{
 const html=v.renderPairedBalance({title:'B − A',counts:{corrections:114,regressions:23,net_correct:91},scope:'All three seeds · seed-photo events, not independent photographs'});
 assert.match(html,/114/);assert.match(html,/23/);assert.match(html,/\+91/);assert.match(html,/seed-photo/);assert.match(html,/not independent/);
 assert.match(html,/data-value="-23"/);assert.match(html,/Corrections/);assert.match(html,/Regressions/);assert.match(html,/<table/);
 assert.match(v.renderPairedBalance({title:'Bad',counts:{corrections:2,regressions:1,net_correct:5},scope:'generated'}),/unavailable/i);
});
test('SVG labels are escaped and botanical decoration has no data or remote asset claim',()=>{
 const html=v.renderValueBars({title:'<script>x</script>',unit:'percentage_points',scope:'<img onerror=x>',rows:[{id:'x',label:'<script>bad</script>',value:-.25}]});
 assert.match(html,/&lt;script&gt;/);assert.doesNotMatch(html,/<script|onerror="|NaN/);
 const art=v.botanicalArtwork();assert.match(art,/aria-hidden="true"/);assert.match(art,/<path/);assert.doesNotMatch(art,/<image|https?:|attention|heatmap/);
});
test('the botanical shell is live-first with three primary destinations and legacy tools retained',()=>{
 const html=readFileSync(new URL('../../../src/leaflab/web/index.html',import.meta.url),'utf8');
 const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
 assert.match(html,/class="botanical-app"/);assert.match(html,/Live demo/);assert.match(html,/Methods &amp; evidence/);assert.match(html,/More tools/);
 assert.match(html,/botanical.css/);assert.match(html,/data-page="completed-studies"/);assert.match(html,/data-page="methods"/);
 assert.match(app,/page:'recognize'/);assert.match(app,/createResearchCatalog/);assert.match(app,/recognition.leave\(\)/);
 for(const page of ['research','testbench','describe','storage','audit'])assert.ok(html.includes('data-page="'+page+'"'));
 assert.doesNotMatch(html,/(?:src|href)="https?:/);
});
test('new visual system responds at narrow/tablet widths with contrast and reduced motion',()=>{
 const url=new URL('../../../src/leaflab/web/botanical.css',import.meta.url);assert.ok(existsSync(url));const css=readFileSync(url,'utf8');
 assert.match(css,/--forest:/);assert.match(css,/--emerald:/);assert.match(css,/prefers-reduced-motion/);assert.match(css,/focus-visible/);
 assert.match(css,/max-width: ?768px/);assert.match(css,/max-width: ?480px/);assert.match(css,/minmax\(0/);assert.match(css,/250ms|200ms/);
 assert.doesNotMatch(css,/@import|url\(["']?https?:/);
});
test('compact charts retain unscaled HTML labels, exact values and signed bounds without sideways scrolling',()=>{
 const html=v.renderValueBars({title:'Bounded difference',unit:'percentage_points',scope:'Same population; retained interval',rows:[{id:'delta',label:'Relative minus view-matched',value:-.25,low:-.4,high:.1}]});
 assert.match(html,/class="viz-compact"/);assert.match(html,/data-compact-value="-0.25"/);assert.match(html,/Relative minus view-matched/);assert.match(html,/-0.4 pp to 0.1 pp/);
 const css=readFileSync(new URL('../../../src/leaflab/web/botanical.css',import.meta.url),'utf8');assert.match(css,/@container/);assert.match(css,/viz-compact-label/);assert.match(css,/font-size:14px/);
});
