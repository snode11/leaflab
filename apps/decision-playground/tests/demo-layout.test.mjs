import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const css=()=>readFileSync(new URL('../demo-embedded.css',import.meta.url),'utf8');

test('embedded lab has a bounded shared size system rather than scaling the interface',()=>{
 const source=css();
 for(const token of ['--lab-max-width','--lab-photo-height','--lab-tile-height'])assert.ok(source.includes(token),`Missing ${token}`);
 assert.match(source,/--lab-max-width:\s*1440px/);
 assert.doesNotMatch(source,/(?:^|[;{])\s*zoom\s*:|transform:\s*scale\(/);
 assert.match(source,/\.demo-embedded[^{}]*#tile-lab/);
});
test('the embedded bench puts pixels first and reserves real layout space for its dock',()=>{
 const source=css();
 assert.match(source,/\.demo-embedded[^{}]*#photo-stage\s*\{[^}]*order:\s*1/);
 assert.match(source,/\.demo-embedded[^{}]*\.action-row\s*\{[^}]*order:\s*2/);
 assert.match(source,/\.demo-embedded[^{}]*\.instrument-dock\s*\{[^}]*position:\s*static/);
 assert.match(source,/grid-template-rows:\s*minmax\(0,\s*1fr\)\s+auto\s+auto/);
});
test('photo geometry stays contained and tool titles and targets share readable sizes',()=>{
 const source=css();
 assert.match(source,/object-fit:\s*contain/);
 assert.match(source,/aspect-ratio:\s*var\(--tile-aspect\)/);
 assert.match(source,/\.lab-navigation button\s*\{[^}]*min-height:\s*44px/);
 assert.match(source,/\.xlab-heading h2\s*\{[^}]*font-size:\s*36px/);
 assert.match(source,/\.xlab-body\s*\{[^}]*overflow:\s*auto/);
});
test('scanner protection and status share one utility row without shrinking the maps',()=>{
 const source=css();
 assert.match(source,/\[data-kind=scan\] \.xlab-header\s*\{[^}]*display:\s*grid/);
 assert.match(source,/\[data-kind=scan\] \.xlab-configuration\s*\{[^}]*display:\s*contents/);
});
test('new sizing rules cannot change the separate saved presenter or Decision Playground',()=>{
 const policy=css().split("/* The lab's viewport")[1];
 assert.ok(policy);
 assert.doesNotMatch(policy,/\.demo-embedded\s/,'All new sizing selectors require the lab-only root');
});
test('browser sizing QA restores its temporary request guard and viewport even on failure',()=>{
 const source=readFileSync(new URL('../../../tools/workshop/check_workshop_proportions_20261031.mjs',import.meta.url),'utf8');
 assert.match(source,/finally\s*\{[\s\S]*fetch\s*=\s*[^;]*\.original/);
 assert.match(source,/finally\s*\{[\s\S]*Emulation\.clearDeviceMetricsOverride/);
});
test('completed paint responses sit beside the images and bench scores precede the long context',()=>{
 const source=css();
 assert.match(source,/#paint-lab\[data-measured=true\]\[open\]\s*\{[^}]*display:\s*grid/);
 assert.match(source,/#paint-lab\[data-measured=true\] #paint-results\s*\{[^}]*grid-column:\s*2/);
 assert.match(source,/#result:not\(\.result-empty\)>.answer-pair\s*\{[^}]*order:\s*0/);
});
test('actual QA failure path restores fetch and viewport, and a failed page cleanup still clears viewport',async()=>{
 const source=readFileSync(new URL('../../../tools/workshop/check_workshop_proportions_20261031.mjs',import.meta.url),'utf8');
 const AsyncFunction=Object.getPrototypeOf(async function(){}).constructor;
 for(const brokenCleanup of [false,true]){
  const native=()=>{},w={fetch:()=>{},__proportionQA:{original:native}},methods=[];
  const page={async cdp(method){methods.push(method);if(method==='Emulation.setDeviceMetricsOverride')throw Error('Generated viewport interruption');},async evaluate(fn){if(brokenCleanup)throw Error('Generated page unavailable');return fn();}};
  const document={querySelector:()=>({contentWindow:w})};
  const run=new AsyncFunction('taskSpace','document','console',source);
  await assert.rejects(()=>run(async()=>({page:()=>page}),document,{log(){}}),/Generated/);
  assert.equal(methods.at(-1),'Emulation.clearDeviceMetricsOverride');
  if(!brokenCleanup){assert.equal(w.fetch,native);assert.equal(w.__proportionQA.guardRestored,true);}
 }
});
test('bench puts secondary saved-experiment history after the direct image operation',()=>{
 const source=css();
 assert.match(source,/main>\.experiment\s*\{[^}]*order:\s*3/);
 assert.match(source,/main>\.experiment-return\s*\{[^}]*order:\s*4/);
});
test('the embedded workshop highlights the actual image bench instead of several permanently emphasized tools',()=>{
 const source=css();assert.match(source,/\.demo-embedded:has\(#photo-stage\) \.experiment-launcher button\s*\{[^}]*background:\s*#fffdf6/);
 assert.match(source,/\.demo-embedded:has\(#photo-stage\) \.experiment-launcher #open-freeform\s*\{[^}]*background:\s*#e7ddf0/);
});
test('native keyboard and anchor targets reserve space for both fixed navigation rows',()=>{
 const source=readFileSync(new URL('../demo.css',import.meta.url),'utf8');
 assert.match(source,/html\.leaflab-native[^{}]*\{[^}]*scroll-padding-top:calc\(var\(--native-chrome-height,160px\) \+ 80px\)/);
 assert.match(source,/\.leaflab-native :is\(button,input,select,\[tabindex\]\)[^{}]*\{[^}]*scroll-margin-top:calc\(var\(--native-chrome-height,160px\) \+ 80px\)/);
});
