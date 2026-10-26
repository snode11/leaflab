import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const css=readFileSync(new URL('../src/evidence/evidence.css',import.meta.url),'utf8');

test('desktop Evidence Index has a compact scoped four-band reading layout',()=>{
 assert.match(css,/@media\s*\(min-width:\s*1250px\)[\s\S]*?\.ev-index\s+\.ev-head/);
 assert.match(css,/\.ev-index\s+\.ev-band>div:nth-child\(2\)\s*\{[^}]*display:\s*grid/);
 assert.match(css,/\.ev-index\s+\.ev-band\s*\{[^}]*padding:\s*14px 0/);
 assert.match(css,/\.ev-index\s+\.ev-band h2\s*\{[^}]*font-size:\s*36px/);
 assert.match(css,/\.ev-index\s+\.ev-band>div:nth-child\(2\)>p:nth-child\(3\)\s*\{[^}]*grid-column:\s*2/);
 assert.doesNotMatch(css,/\.ev-index[^{}]*\{[^}]*(?:line-clamp|overflow:\s*hidden|max-height)/);
});

test('desktop evidence header and adaptive board leave room for the instruments',()=>{
 assert.match(css,/\.ev-page\s+\.ev-head h1\s*\{[^}]*font-size:\s*64px/);
 assert.match(css,/\.ev-page\s+\.ev-toolbar\s*\{[^}]*margin-bottom:\s*18px/);
 assert.match(css,/\.ev-page\s+\.ev-gates>button\s*\{[^}]*min-height:\s*300px/);
 assert.match(css,/\.ev-page\s+\.ev-gates\s+\.contact-gate-motif\s*\{[^}]*height:\s*66px/);
});

test('adaptive nested grid items can shrink and exact endpoint tables scroll locally',()=>{
 assert.match(css,/\.ev-adaptive-bottom>section\s*\{[^}]*min-width:\s*0/);
 assert.match(css,/\.ev-adaptive-bottom>section>table\s*\{[^}]*width:\s*100%[^}]*overflow-x:\s*auto/);
 assert.match(css,/\.ev-measurement-row>\*[^{}]*\{[^}]*min-width:\s*0/);
 assert.doesNotMatch(css,/\.ev-adaptive[^{}]*\{[^}]*overflow(?:-x)?:\s*(?:hidden|clip)/);
});

test('control mode has its own wide optical/pale receipt composition and full-width chart labels',()=>{
 assert.match(css,/\.ev-control-stage\s*\{[^}]*grid-template-columns:\s*minmax\(0,1\.9fr\) minmax\(340px,1fr\)/);
 assert.match(css,/\.ev-control-optical\s*\{[^}]*background:\s*var\(--ink/);
 assert.match(css,/\.ev-control-receipt\s*\{[^}]*background:\s*var\(--paper/);
 assert.match(css,/\.ev-control-comparisons\s+\.ev-effect-row[^{}]*\{[^}]*grid-template-columns:\s*180px/);
});
test('Teaching and Atlas pilots have explicit laptop budgets rather than globally shrunken labels',()=>{
 assert.match(css,/\.ev-teaching-pilot\s*\{[^}]*--teaching-intro:\s*204px/);
 assert.match(css,/\.ev-teaching-pilot\s+\.ev-teaching-question\s*\{[^}]*font-style:\s*italic/);
 assert.match(css,/\.ev-atlas-pilot\s+\.ev-atlas-index tbody tr\s*\{[^}]*height:\s*46px/);
 assert.match(css,/\.ev-atlas-pilot\.ev-atlas-open\s+\.ev-atlas-layout\s*\{[^}]*grid-template-columns:\s*minmax\(0,3fr\) minmax\(0,2fr\)/);
});
test('pilot menu disclosures opt out of inherited margins and Atlas cell borders fit the row budget',()=>{
 assert.match(css,/\.ev-teaching-options,\.ev-atlas-export,\.ev-atlas-status-menu\s*\{[^}]*margin:\s*0/);
 assert.match(css,/\.ev-teaching-options\[open\]>summary,\.ev-atlas-export\[open\]>summary,\.ev-atlas-status-menu\[open\]>summary\s*\{[^}]*margin:\s*0/);
 assert.match(css,/\.ev-atlas-controls\s+\.ev-select\s*\{[^}]*line-height:\s*18px/);
 assert.match(css,/\.ev-atlas-pilot\s+\.ev-atlas-index th,\.ev-atlas-pilot\s+\.ev-atlas-index td\s*\{[^}]*padding:\s*0 8px/);
});
test('remaining hierarchy is scoped and recipe emphasis cannot impersonate comparison selection',()=>{
 for(const name of ['ev-index-hierarchy','ev-tomato-hierarchy','ev-adaptive-hierarchy','ev-bridge-hierarchy'])assert.ok(css.includes('.'+name),name);
 assert.match(css,/\.ev-teaching-pilot \.ev-teaching-recipes>button\[aria-pressed=true\]\s*\{[^}]*background:\s*transparent/);
 assert.match(css,/\.ev-tomato-hierarchy[^{}]*\.ev-tally[^{}]*\{[^}]*transition:\s*background-color 120ms/);
 assert.match(css,/@media\(prefers-reduced-motion:reduce\)[^}]*\.ev-page \*\{[^}]*transition:none!important/);
});
test('Bridge primary laptop rows retain separate readable value columns above the strip',()=>{
 assert.match(css,/\.ev-bridge-primary \.ev-effect-row,\.ev-bridge-primary \.ev-axis-grid\s*\{[^}]*grid-template-columns:\s*140px minmax\(180px,1fr\) 220px/);
 assert.match(css,/\.ev-bridge-primary \.ev-effect-row\s*\{[^}]*min-height:\s*80px/);
 assert.match(css,/\.ev-bridge-primary \.ev-effect-numbers\s*\{[^}]*grid-column:\s*auto[^}]*font-size:\s*16px/);
});
test('Atlas narrow scroll contains its absolute accessible header and the whole open action',()=>{
 assert.match(css,/\.ev-atlas-pilot \.ev-table-scroll\s*\{[^}]*position:\s*relative/);
 assert.match(css,/\.ev-atlas-pilot \.ev-atlas-index thead \.ev-sr-only\s*\{[^}]*left:\s*0[^}]*top:\s*0/);
 assert.match(css,/\.ev-atlas-pilot \.ev-atlas-col-open\s*\{[^}]*width:\s*64px/);
 assert.doesNotMatch(css,/(?:^|\})\s*(?:html|body|\.ev-atlas-pilot)\s*\{[^}]*overflow(?:-x)?:\s*(?:hidden|clip)/);
});
test('joint Tomato layouts keep an equal-zone matrix, deliberate text drawer and narrow reflow',()=>{
 assert.match(css,/\.ev-tomato-comparison-spread\s*\{[^}]*grid-template-columns:\s*minmax\(0,2\.55fr\) minmax\(270px,1fr\)/);
 assert.match(css,/\.ev-outcome-cell\s*\{[^}]*height:\s*150px/);
 assert.match(css,/\.ev-tomato-record-drawer\s*\{[^}]*width:\s*48%/);
 assert.match(css,/\.ev-record-list\s*\{[^}]*overflow:\s*auto/);
 assert.match(css,/\.ev-tomato-evidence-spread\s*\{[^}]*grid-template-columns:\s*minmax\(0,1\.65fr\) minmax\(280px,1fr\)/);
 assert.match(css,/@media\(max-width:760px\)[\s\S]*\.ev-tomato-record-drawer\s*\{[^}]*position:\s*relative/);
});
test('joint Teaching reserves masthead space with full-width recipe header and paired ledger',()=>{
 assert.match(css,/\.ev-teaching-joint \.ev-teaching-sheet\s*\{[^}]*display:\s*contents/);
 assert.match(css,/\.ev-teaching-joint \.ev-teaching-intro\s*\{[^}]*grid-column:\s*1\/-1/);
 assert.match(css,/\.ev-teaching-joint \.ev-teaching-ledger\s*\{[^}]*grid-column:\s*1\/-1/);
 assert.match(css,/\.ev-atlas-heading h1\s*\{[^}]*font-style:\s*italic/);
});
test('measured teaching correction prevents interpretation overflow from occluding paired counts',()=>{
 assert.match(css,/\.ev-teaching-joint \.ev-teaching-primary\s*\{[^}]*grid-template-rows:auto minmax\(var\(--teaching-chart\),auto\) auto/);
 assert.match(css,/\.ev-teaching-technical\s*\{[^}]*display:grid/);
 assert.match(css,/\.ev-teaching-joint\s*\{[^}]*--teaching-intro:132px/);
});
test('measured adaptive correction keeps compact primary stages/anchor and readable summary cards',()=>{
 assert.match(css,/\.ev-adaptive-hierarchy \.ev-gates>button\s*\{[^}]*min-height:176px/);
 assert.match(css,/\.ev-adaptive-hierarchy \.ev-measurement-row\s*\{[^}]*min-height:44px/);
 assert.match(css,/\.ev-adaptive-hierarchy \.ev-drawer-head\s*\{[^}]*display:grid/);
});
test('r3 adaptive correction overrides inline decorative display and inherited disclosure/footer space',()=>{
 assert.match(css,/\.ev-adaptive-hierarchy \.ev-gate-index,\.ev-adaptive-hierarchy \.ev-gates \.contact-gate-motif\s*\{display:none!important/);
 assert.match(css,/\.ev-adaptive-hierarchy \.ev-measurement-rules\s*\{margin:0/);
 assert.match(css,/\.ev-adaptive-hierarchy \.ev-adaptive-receipt\s*\{display:flex/);
});
test('narrow fixed axis labels stagger without shrinking type or wrapping endpoint units',()=>{
 const narrow=css.slice(css.indexOf('/* Narrow fixed ruler labels'));
 assert.match(narrow,/@media\(max-width:760px\)/);
 assert.match(narrow,/\.ev-teaching-pilot \.ev-effects-pilot \.ev-axis-labels\s*\{[^}]*height:62px/);
 assert.match(narrow,/\.ev-axis-labels>span\s*\{[^}]*white-space:nowrap/);
 assert.match(narrow,/\[data-axis-role=zero\]\s*\{top:20px/);
 assert.match(narrow,/\[data-axis-role=middle\]\s*\{top:40px/);
 assert.match(narrow,/\[data-axis-role=high\]\s*\{transform:translateX\(-100%\)!important/);
 assert.doesNotMatch(narrow,/font-size:(?:[0-9]|1[0-3])px/);
});
