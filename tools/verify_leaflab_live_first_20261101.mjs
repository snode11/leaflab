import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {LIVE_SOURCE,LIVE_SOURCE_SHA,LIVE_BUILD,LIVE_CANDIDATE,LIVE_SPEECH,LIVE_VISIBLE_REPLACEMENTS,liveNotesText,liveMemberMarkdown,LIVE_DEMO,liveTiming} from './leaflab_demo_aligned_20261101.mjs';

const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const cache=new Map();
function part(file,name){const key=file+'::'+name;if(!cache.has(key))cache.set(key,execFileSync('unzip',['-p',file,name]));return cache.get(key);}
const xml=(file,name)=>part(file,name).toString('utf8');
const names=file=>execFileSync('unzip',['-Z1',file],{encoding:'utf8'}).trim().split('\n');
const decode=s=>s.replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"').replace(/&apos;/g,"'").replace(/&amp;/g,'&');
function text(s){return [...s.matchAll(/<a:p(?:\s[^>]*)?>([\s\S]*?)<\/a:p>/gu)].map(p=>[...p[1].matchAll(/<a:t(?:\s[^>]*)?>([\s\S]*?)<\/a:t>|<a:br\s*\/?\s*>/gu)].map(m=>m[1]===undefined?'\n':decode(m[1])).join('')).filter(Boolean).join('\n');}
function shapes(s){return [...s.matchAll(/<p:sp(?:\s[^>]*)?>([\s\S]*?)<\/p:sp>/gu)].map(m=>({name:decode(m[1].match(/<p:cNvPr\b[^>]*\bname="([^"]*)"/u)?.[1]||''),text:text(m[1])}));}
const normalize=s=>s.replace(/\s+/gu,' ').trim();
const endpointTuples=s=>[...s.matchAll(/<p:cxnSp>([\s\S]*?)<\/p:cxnSp>/gu)].map(m=>['stCxn','endCxn'].map(tag=>m[1].match(new RegExp('<a:'+tag+'\\b[^>]*'))?.[0].match(/(?:id|idx)="[^"]*"/gu)));

const candidateNames=names(LIVE_CANDIDATE),sourceNames=names(LIVE_SOURCE);
assert.equal(sha(await fs.readFile(LIVE_SOURCE)),LIVE_SOURCE_SHA);
const counts={slides:candidateNames.filter(n=>/^ppt\/slides\/slide\d+\.xml$/u.test(n)).length,masters:candidateNames.filter(n=>/^ppt\/slideMasters\/slideMaster\d+\.xml$/u.test(n)).length,layouts:candidateNames.filter(n=>/^ppt\/slideLayouts\/slideLayout\d+\.xml$/u.test(n)).length,workbooks:candidateNames.filter(n=>n.endsWith('.xlsx')).length};
assert.deepEqual(counts,{slides:50,masters:2,layouts:11,workbooks:1});
const hidden=[],nativeMap=[];let tables=0,connectors=0;
for(const p of LIVE_SPEECH){
 const before=xml(LIVE_SOURCE,`ppt/slides/slide${p.sourceN}.xml`),after=xml(LIVE_CANDIDATE,`ppt/slides/slide${p.n}.xml`);
 const expected=shapes(before);
 for(const s of expected){if(s.name==='folio')s.text=String(p.n).padStart(2,'0');for(const [old,value]of LIVE_VISIBLE_REPLACEMENTS[p.sourceN]||[])if(s.text===old)s.text=value;}
 assert.deepEqual(shapes(after),expected,'all visible shape words '+p.n);
 const tableText=s=>[...s.matchAll(/<a:tbl>([\s\S]*?)<\/a:tbl>/gu)].map(m=>text(m[1]));
 assert.deepEqual(tableText(after),tableText(before),'all exact table words '+p.n);
 const beforeNotes=text(xml(LIVE_SOURCE,`ppt/notesSlides/notesSlide${p.sourceN}.xml`)),afterNotes=text(xml(LIVE_CANDIDATE,`ppt/notesSlides/notesSlide${p.n}.xml`));
 const citations=beforeNotes.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0];assert.ok(citations,'source block '+p.n);
 assert.equal(normalize(afterNotes),normalize(liveNotesText(p,citations)),'complete note '+p.n);
 const connectorsOnPage=[...after.matchAll(/<p:cxnSp>([\s\S]*?)<\/p:cxnSp>/gu)];
 assert.deepEqual(endpointTuples(after),endpointTuples(before),'native endpoint tuples '+p.n);
 for(const c of connectorsOnPage){assert.match(c[1],/<a:stCxn\b/u);assert.match(c[1],/<a:endCxn\b/u);}
 const pageTables=tableText(after).length;tables+=pageTables;connectors+=connectorsOnPage.length;
 if(/<p:sld\b[^>]*\bshow="(?:0|false)"/u.test(after))hidden.push(p.n);
 const preview=await fs.readFile(`${LIVE_BUILD}/rendered/slide-${String(p.n).padStart(2,'0')}.png`);
 assert.equal(preview.readUInt32BE(16),1600);assert.equal(preview.readUInt32BE(20),900);
 nativeMap.push({slide:p.n,sourceSlide:p.sourceN,tables:pageTables,connectors:connectorsOnPage.length,photos:(after.match(/<p:pic>/gu)||[]).length,renderSha256:sha(preview)});
}
assert.deepEqual(hidden,[45,46,47,48,49,50]);assert.equal(tables,17);assert.equal(connectors,50);
const chartParts=sourceNames.filter(n=>/^ppt\/(?:slides\/)?charts\/chart\d+\.xml$/u.test(n));assert.equal(chartParts.length,1);
for(const name of chartParts.concat(sourceNames.filter(n=>n.endsWith('.xlsx')||/charts\/_rels\/.*\.rels$/u.test(n))))assert.ok(part(LIVE_SOURCE,name).equals(part(LIVE_CANDIDATE,name)),'verbatim chart/workbook '+name);
for(const member of [1,2,3])assert.equal(await fs.readFile(`/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/output/LeafLab_Member_${member}_Live_First_Script_2026-11-01.md`,'utf8'),liveMemberMarkdown(member));
assert.equal(liveTiming().total,1380);assert.equal(LIVE_DEMO.at(-1).end,300);
const note41=text(xml(LIVE_CANDIDATE,'ppt/notesSlides/notesSlide41.xml'));assert.ok(note41.length<4350);
const proof=JSON.parse(await fs.readFile(LIVE_BUILD+'/proof.json','utf8'));assert.equal(proof.sha256,sha(await fs.readFile(LIVE_CANDIDATE)));assert.equal(proof.packageFindings,0);assert.equal(proof.layoutFindings,0);
const report={candidate:LIVE_CANDIDATE,sha256:proof.sha256,counts,main:44,hidden,tables,connectors,all50VisibleTextsExact:true,all50NotesAndSourcesExact:true,allTablesExact:true,originalChartAndWorkbookByteIdentical:true,notes41Characters:note41.length,plannedSeconds:1380,demoSeconds:300,nativeMap,limits:['Artifact previews, not native PowerPoint/projector acceptance.','No new scientific review or inference.']};
await fs.writeFile(LIVE_BUILD+'/verification.json',JSON.stringify(report,null,2));
console.log(JSON.stringify({...report,nativeMap:'50 page records in verification.json'}));
