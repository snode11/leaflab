import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';

const source=JSON.parse(readFileSync(new URL('../../../catalog/research-studies.json',import.meta.url),'utf8'));
const catalog={...source,status:'complete',source:{path:'catalog/research-studies.json',bytes:63846,sha256:'a'.repeat(64)}};
async function subject(){return import('../src/ResearchHome');}
test('home introduces the exact topic, distinct questions and independent study entrances',async()=>{
 const {ResearchHomeView,homeCounts}=await subject();
 const html=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={homeCounts(catalog)}/>);
 assert.match(html,/Image Classification and Analysis Using General Vision-Language Models versus Specialized Models/);
 assert.match(html,/<h1[^>]*>Can a general model match a specialist\?<\/h1>/);
 for(const phrase of ['Direct application comparison','Controlled extension','DINOv2 · vision-only teacher','not a second direct VLM benchmark','unequal pipelines','138 exposed development photographs'])assert.ok(html.includes(phrase),phrase);
 assert.match(html,/href="#\/tomato"[^>]*>Open Tomato study/);
 assert.match(html,/href="#\/flowers"[^>]*>Open Flowers study/);
 assert.ok(!html.includes('working-strip'));assert.ok(!html.includes('mode-rail'));assert.ok(!html.includes('Run model'));
 assert.ok(html.indexOf('Open Tomato study')<html.indexOf('Open Flowers study'));
});
test('home counts come from validated catalog records, never independent experiment totals',async()=>{
 const {homeCounts,ResearchHomeView}=await subject();
 assert.deepEqual(homeCounts(catalog),{all:38,tomato:18,flowers:15,historical:5});
 const html=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={homeCounts(catalog)}/>);
 assert.match(html,/38 retained research records/);assert.match(html,/18 Tomato · 15 Flowers · 5 Historical/);
 assert.ok(!html.includes('38 experiments'));assert.throws(()=>homeCounts({...catalog,status:'invented'}));
});
test('catalog unavailable and initial loading do not fabricate zero or verified record counts',async()=>{
 const {ResearchHomeView}=await subject();
 const unavailable=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={null} failed/>);
 assert.match(unavailable,/Record counts unavailable/);assert.ok(!unavailable.includes('38 retained'));assert.ok(!unavailable.includes('0 records'));
 assert.match(unavailable,/Open Tomato study/);assert.match(unavailable,/Open research archive/);
 const loading=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={null}/>);
 assert.match(loading,/Checking retained record counts/);
});
test('resume is a distinct bounded same-study action, never a substituted Open study destination',async()=>{
 const {ResearchHomeView}=await subject();
 const html=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={null} resume={{tomato:{path:'/tomato/chapters/application-comparison?lens=disease',label:'Disease lens'},flowers:{path:'/flowers/phases/fixed?contrast=c-d',label:'Phase I · C−D'}}}/>);
 assert.match(html,/href="#\/tomato"[^>]*>Open Tomato study/);
 assert.match(html,/Resume Tomato work/);assert.match(html,/Resume Flowers work/);assert.match(html,/Phase I · C−D/);
 for(const path of ['/flowers/live','//external.test','javascript:alert(1)','/tomato/../flowers/live','/tomato/live#bad','/tomato/not-a-route']){
  const bad=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={null} resume={{tomato:{path,label:'bad'}}}/>);
  assert.ok(!bad.includes('Resume Tomato work'),path);
 }
});
test('home artwork is editorial, no historical result or live inference is attached',async()=>{
 const {ResearchHomeView}=await subject();const html=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={null}/>);
 assert.match(html,/Editorial study artwork/);assert.match(html,/src="\/hero-leaf.jpg"/);
 assert.ok(!html.includes('99.61'));assert.ok(!html.includes('96.38'));assert.ok(!html.includes('data:image'));
});

test('research entrance explains the connected questions rather than a pooled ranking',async()=>{
 const {ResearchHomeView}=await subject();
 const html=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={null}/>);
 for(const phrase of ['One project, two different questions','Compare the pipelines','Change the teaching','Test the extra complexity','not one pooled leaderboard'])assert.ok(html.includes(phrase),phrase);
});

test('background comparison is a valid bounded same-study resume destination',async()=>{
 const {ResearchHomeView}=await subject();
 const html=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={null} resume={{tomato:{path:'/tomato/context-trial?case=05&background=dark',label:'Saved background comparison'}}}/>);
 assert.match(html,/Resume Tomato work/);
 assert.ok(html.includes('/tomato/context-trial?case=05&amp;background=dark'));
 const bad=renderToStaticMarkup(<ResearchHomeView navigate={()=>{}} counts={null} resume={{tomato:{path:'/tomato/context-trial/other',label:'bad'}}}/>);
 assert.ok(!bad.includes('Resume Tomato work'));
});
