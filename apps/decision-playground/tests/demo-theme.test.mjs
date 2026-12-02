import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const css=readFileSync(new URL('../demo.css',import.meta.url),'utf8');
const theme=css.split('/* LeafLab instrument theme — 1 November 2026. */')[1]||'';
const token=name=>theme.match(new RegExp(`--lab-${name}:\\s*(#[\\da-f]{6})`,'i'))?.[1];
const luminance=hex=>{
 const rgb=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255)
  .map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);
 return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722;
};
const contrast=(a,b)=>{
 const values=[luminance(a),luminance(b)].sort((x,y)=>y-x);
 return (values[0]+.05)/(values[1]+.05);
};

test('native instrument theme has one explicit, complete surface palette',()=>{
 assert.ok(theme,'The native instrument theme is not implemented yet.');
 for(const name of ['paper','sheet','ink','muted','line','forest','selection','accent'])
  assert.ok(token(name),`Missing --lab-${name}`);
 assert.match(theme,/html\.leaflab-native\s*\{/);
});
test('the previous task caption stays readable inside More using the existing theme',()=>{
 assert.match(theme,/\.leaflab-native #demo-more button\[data-workspace\] span\s*\{[^}]*display:\s*block[^}]*font-size:\s*var\(--lab-meta\)/);
});
test('ordinary and muted text retain readable contrast on both paper surfaces',()=>{
 assert.ok(token('muted'),'Missing readable instrument tokens.');
 for(const foreground of ['ink','muted'])for(const background of ['paper','sheet'])
  assert.ok(contrast(token(foreground),token(background))>=4.5,`${foreground} on ${background}`);
 assert.ok(contrast(token('sheet'),token('forest'))>=4.5);
});
test('native controls and result values have a shared readable rhythm',()=>{
 assert.match(theme,/--lab-body:\s*18px/);
 assert.match(theme,/--lab-meta:\s*14px/);
 assert.match(theme,/--lab-radius:\s*12px/);
 assert.match(theme,/min-height:\s*44px/);
 assert.match(theme,/font-variant-numeric:\s*tabular-nums/);
});
test('Tomato frame restores photo above its source note without altering pixels',()=>{
 assert.match(theme,/\.native-story[^{}]*\.image-surface\s*\{[^}]*display:\s*flex/);
 assert.match(theme,/\.native-story[^{}]*\.surface-top\s*\{[^}]*order:\s*0/);
 assert.match(theme,/\.native-story[^{}]*\.photo-stage\s*\{[^}]*order:\s*1/);
 assert.match(theme,/\.native-story[^{}]*\.view-note\s*\{[^}]*order:\s*2/);
 assert.doesNotMatch(theme,/(?:#photo\b|\.photo-main|canvas)[^{}]*\{[^}]*filter:/);
});
test('Tomato height rule overrides the active presentation sizing contract',()=>{
 assert.match(theme,/body\.leaflab-native\.native-story\.presentation-active:not\(\.presentation-exploring\) #app \.image-surface\s*\{[^}]*height:\s*clamp\(440px,calc\(100dvh - 290px\),600px\)/);
});
test('real Tomato controls cannot squeeze the photograph or reorder notes above it',()=>{
 const native=theme.split('/* Native Tomato: actual controls, readable results, source-first order. */')[1]?.split('/* The seven tools')[0]||'';
 assert.ok(native,'Native Tomato needs its own dynamic-control layout.');
 assert.match(native,/\.image-surface:has\(\.experiment-toolbar\)\s*\{[^}]*height:\s*auto/);
 assert.match(native,/#photo-stage\s*\{[^}]*order:\s*3[^}]*flex:\s*none[^}]*height:\s*clamp\(340px,50dvh,500px\)/);
 for(const [name,order]of [['surface-top',0],['experiment-toolbar',1],['coordinate-controls',2],['view-note',4],['native-availability',5],['crop-truth',6]])
  assert.match(native,new RegExp(`\\.${name}\\s*\\{[^}]*order:\\s*${order}`));
 assert.doesNotMatch(native,/overflow:\s*(?:auto|scroll)|transform:\s*scale|filter:/);
});
test('native Tomato actual controls and score details have readable text floors',()=>{
 const native=theme.split('/* Native Tomato: actual controls, readable results, source-first order. */')[1]?.split('/* The seven tools')[0]||'';
 assert.match(native,/\.experiment-toolbar button\s*\{[^}]*font-size:\s*16px[^}]*min-height:\s*44px/);
 assert.match(native,/\.native-availability[^{}]*\.crop-truth[^{}]*\{[^}]*font-size:\s*14px/);
 assert.match(native,/\.live-score-matrix :is\(caption,th\)\s*\{[^}]*font-size:\s*14px/);
 assert.match(native,/\.live-score-matrix td\s*\{[^}]*font-size:\s*16px/);
 assert.match(native,/\.completed-input :is\(p,small,\.eyebrow\)\s*\{[^}]*font-size:\s*14px/);
});
test('theme gives disabled, focused and reduced-motion states explicit parity',()=>{
 assert.match(theme,/:focus-visible/);
 assert.match(theme,/:disabled/);
 assert.match(theme,/prefers-reduced-motion:\s*reduce/);
 assert.match(theme,/demo-reduced/);
 assert.doesNotMatch(theme,/transition:\s*all\b|animation:[^;{}]*infinite/);
});
test('the legacy Image bench ID cannot look selected when another tool is active',()=>{
 assert.ok(theme.includes('.experiment-launcher.connected :is(#open-freeform,#open-paint,#open-duel,#open-scan,#open-zoom,#open-tiles,#open-reel):not([aria-current=page])'));
});
test('Response Reel uses its real arm elements for readable measured results',()=>{
 assert.match(theme,/\.reel-arm strong\s*\{[^}]*font-size:\s*44px/);
 assert.match(theme,/\.reel-tracked p\s*\{[^}]*font-size:\s*14px/);
});
test('Reel number sizing defeats the retained ID-bearing embedded selector',()=>{
 assert.ok(theme.includes('body.leaflab-native.native-lab:has(#photo-stage) .reel-arm strong'));
});
test('photo chooser remains behind its explicit toggle without depending on an instruction panel',()=>{
 assert.ok(theme.includes('body.leaflab-native.native-lab:not(.native-source-picker-open) main>:is(.source-picker,.specimen-rail)'));
 assert.doesNotMatch(theme,/#demo-action-guide|#demo-guide-action|data-guide-secondary/);
 assert.match(theme,/\[data-demo-primary=true\]/);
 assert.doesNotMatch(theme,/\[data-action-phase[^{}]*#workshop-execution-receipt\s*\{[^}]*display:\s*none/);
});
