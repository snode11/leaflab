import fs from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {ROOT,OUTPUT,SPEECH,DEMO,HANDOVERS,wordCount,memberMarkdown,timing} from './leaflab_member_scripts_20261031.mjs';

const final=OUTPUT+'/LeafLab_Complete_Editable_50_Slides_2026-10-31_Three_Member_Scripts.pptx';
const qa=ROOT+'/visual-qa-20261031';
const sha=b=>createHash('sha256').update(b).digest('hex');
const list=execFileSync('unzip',['-Z1',final],{encoding:'utf8'}).trim().split('\n');
const read=p=>execFileSync('unzip',['-p',final,p.replaceAll('[','[[]')],{maxBuffer:8*1024*1024});
const original=JSON.parse(await fs.readFile(ROOT+'/.codex-finalizer/notes-layout-source-fingerprints-20261031.json','utf8'));
const visualProof=JSON.parse(await fs.readFile(qa+'/verification.json','utf8'));
const native=[];
for(const part of list)if(!/^ppt\/notes(Masters|Slides)\/.*\.xml$/u.test(part))assert.equal(sha(read(part)),original.parts[part],`non-notes part changed:${part}`);
for(const p of SPEECH){
 const xml=read(`ppt/notesSlides/notesSlide${p.n}.xml`).toString();
 const decode=s=>s.replaceAll('&amp;','&').replaceAll('&lt;','<').replaceAll('&gt;','>').replaceAll('&quot;','"').replaceAll('&apos;',"'");
 const text=[...xml.matchAll(/<a:t(?:\s[^>]*)?>([\s\S]*?)<\/a:t>/gu)].map(m=>decode(m[1])).join('\n');
 assert.ok(text.includes(p.say),`incorrect embedded script:${p.n}`);
 assert.ok(text.includes('Remember: '+p.cue),`incorrect cue:${p.n}`);
 assert.ok(text.includes(p.point),`incorrect pointing instruction:${p.n}`);
 assert.match(xml,/<p:ph[^>]*type="body"[^>]*idx="3"/u);
 assert.equal((xml.match(/<p:ph /gu)||[]).length,1);
 assert.ok(!/type="sldNum"|type="sldImg"/u.test(xml));
}
for(let n=1;n<=50;n++){
 const path=`${qa}/LeafLab_Native_Member_Scripts/Slide${n}.png`,b=await fs.readFile(path);
 const expected=visualProof.nativeExport.records[n-1];
 assert.equal(sha(b),expected.sha256,`native slide appearance changed:${n}`);
 native.push({slide:n,path,bytes:b.length,sha256:sha(b)});
}
const members=[];
for(const member of [1,2,3]){
 const file=`${OUTPUT}/LeafLab_Member_${member}_Easy_Speaking_Script_2026-10-31.md`,b=await fs.readFile(file);
 assert.equal(b.toString(),memberMarkdown(member));
 const pages=SPEECH.filter(p=>p.member===member&&!p.backup&&p.n!==41);
 members.push({member,file,bytes:b.length,sha256:sha(b),narrationWords:pages.reduce((n,p)=>n+wordCount(p.say),0),narrationSeconds:pages.reduce((n,p)=>n+p.seconds,0)});
}
const b=await fs.readFile(final);
const report={schema:'leaflab-three-member-script-check.v1',date:'2026-10-31',file:final,bytes:b.length,sha256:sha(b),notes:50,mainSlides:44,backups:6,members,totalMainNarrationWords:members.reduce((s,m)=>s+m.narrationWords,0),demoWords:DEMO.reduce((s,d)=>s+wordCount(d.say),wordCount(SPEECH[40].say)),handoverWords:Object.values(HANDOVERS).reduce((s,t)=>s+wordCount(t),0),plannedSeconds:timing().total,planningPace:110,minimumMainSlidePointingSeconds:Math.min(...SPEECH.filter(p=>!p.backup&&p.n!==41).map(p=>p.seconds-wordCount(p.say)*60/110)),nativePowerPoint:{opened:true,repairPrompt:false,readableTextOnlyNotesPageVerified:true,notesPagesSpotChecked:[1,41],completeLongRouteFitsPage:true,ordinaryNotesPoints:12,longRouteNotesPoints:8,finalOpenAtSlide:1},visualVerification:{renderedNotesTextRevisionSha256:original.sourceSha256,nativeSlidePngHashesMatchPriorVerifiedDeck:50,finalNonNotesPartsByteIdenticalToThatRenderedRevision:true},nativeRecords:native,limits:['Speaking times are calculated planning targets, not a human timed rehearsal.','Local demo ports and prepared assets must be checked before the talk.','No demo action, inference or training was performed for this script task.']};
await fs.writeFile(qa+'/member-scripts-verification.json',JSON.stringify(report,null,2));
console.log(JSON.stringify({...report,nativeRecords:undefined}));
