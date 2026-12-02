import fs from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import path from 'node:path';

const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const before=root+'/output/LeafLab_Complete_Editable_50_Slides_2026-10-30.pptx';
const after=root+'/output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Visual_Checked.pptx';
const qa=root+'/visual-qa-20261031';
const changed=[9,10,20,31,47];
const sha=b=>createHash('sha256').update(b).digest('hex');
const members=p=>execFileSync('unzip',['-Z1',p],{encoding:'utf8'}).trim().split('\n');
const read=(p,n)=>execFileSync('unzip',['-p',p,n],{maxBuffer:8*1024*1024});
// The exporter chooses fresh relationship IDs on every export. Compare resolved
// targets, not arbitrary ID spellings, while leaving all visual/text XML intact.
function semanticPart(p,part){
  const value=read(p,part);
  if(!part.endsWith('.xml')&&!part.endsWith('.rels'))return value;
  const xml=value.toString();
  const relations=s=>[...s.matchAll(/<Relationship\b[^>]*\/>/gu)].map(m=>{
    const attrs=Object.fromEntries([...m[0].matchAll(/(\w+)="([^"]*)"/gu)].map(a=>[a[1],a[2]]));return attrs;
  });
  if(part.endsWith('.rels'))return Buffer.from(JSON.stringify(relations(xml).map(({Id,...v})=>v).sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)))));
  const relpart=path.posix.join(path.posix.dirname(part),'_rels',path.posix.basename(part)+'.rels');
  const inventory=members(p);
  const refs=new Map(inventory.includes(relpart)?relations(read(p,relpart).toString()).map(({Id,...v})=>[Id,JSON.stringify(v)]):[]);
  return Buffer.from(xml.replace(/\br:(id|embed|link)="([^"]+)"/gu,(full,attr,id)=>refs.has(id)?`r:${attr}=${refs.get(id)}`:full));
}

const files=members(after);
const slideParts=files.filter(n=>/^ppt\/slides\/slide\d+\.xml$/u.test(n));
assert.equal(slideParts.length,50);
assert.equal(files.filter(n=>/^ppt\/slideMasters\/slideMaster\d+\.xml$/u.test(n)).length,2);
assert.equal(files.filter(n=>/^ppt\/slideLayouts\/slideLayout\d+\.xml$/u.test(n)).length,11);
const preserved=[];
for(const part of files.filter(n=>/^ppt\/(slideMasters|slideLayouts|notesSlides|media)\//u.test(n))){
  assert.ok(semanticPart(before,part).equals(semanticPart(after,part)),`template, note or image changed: ${part}`);
  preserved.push(part);
}
let tables=0,connectors=0,hidden=[];
const xmlChanged=[];
for(let n=1;n<=50;n++){
  const part=`ppt/slides/slide${n}.xml`,xml=read(after,part).toString();
  if(!semanticPart(before,part).equals(semanticPart(after,part)))xmlChanged.push(n);
  tables+=(xml.match(/<a:tbl>/gu)||[]).length;
  if(/<p:sld\b[^>]*\bshow="0"/u.test(xml))hidden.push(n);
  const ids=new Set([...xml.matchAll(/<p:cNvPr\b[^>]*\bid="(\d+)"/gu)].map(m=>m[1]));
  for(const match of xml.matchAll(/<p:cxnSp\b[\s\S]*?<\/p:cxnSp>/gu)){
    const a=match[0].match(/<a:stCxn\b[^>]*\bid="(\d+)"/u)?.[1];
    const b=match[0].match(/<a:endCxn\b[^>]*\bid="(\d+)"/u)?.[1];
    assert.ok(a&&b&&a!==b&&ids.has(a)&&ids.has(b),`invalid connector: slide ${n}`);connectors++;
  }
}
assert.deepEqual(xmlChanged,[9,10,20,47]);
assert.equal(tables,17);assert.equal(connectors,50);assert.deepEqual(hidden,[45,46,47,48,49,50]);
const chartPart=files.find(n=>/^ppt\/(slides\/)?charts\/chart\d+\.xml$/u.test(n));
const chart=read(after,chartPart).toString();
assert.match(chart,/<c:dLbls>[\s\S]*?<c:numFmt formatCode="0" sourceLinked="0"/u);
assert.match(chart,/<c:valAx>[\s\S]*?<c:numFmt formatCode="0"/u);
assert.match(chart,/<c:v>1182<\/c:v>/u);assert.match(chart,/<c:v>417<\/c:v>/u);
assert.equal(files.filter(n=>/^ppt\/embeddings\/.*\.xlsx$/u.test(n)).length,1);

const native=[];
for(let n=1;n<=50;n++){
  const a=await fs.readFile(`${qa}/LeafLab_Native_Proportion_Baseline/Slide${n}.png`);
  const b=await fs.readFile(`${qa}/LeafLab_Native_Proportion_Final/Slide${n}.png`);
  assert.equal(b.readUInt32BE(16),1600);assert.equal(b.readUInt32BE(20),900);
  const equal=a.equals(b);assert.equal(equal,!changed.includes(n),`unexpected native visual difference on slide ${n}`);
  native.push({slide:n,bytes:b.length,sha256:sha(b),unchanged:equal});
}
const data=await fs.readFile(after);
const report={schema:'leaflab-ppt-visual-check.v1',date:'2026-10-31',finalPath:after,bytes:data.length,sha256:sha(data),nativePowerPointOpened:true,nativeRepairPrompt:false,nativeExport:{slides:50,width:1600,height:900,byteIdenticalUnchangedSlides:45,changedSlides:changed,records:native},package:{slides:50,masters:2,layouts:11,tables,connectors,hidden,slideXmlChanged:xmlChanged,preservedParts:preserved.length,chartCounts:[1182,417],countFormat:'0'},limitations:['Physical projector readability and human rehearsal are not verified.','No blanket guarantee of every PowerPoint interaction is implied.']};
if(process.argv.includes('--clean-temporary')){
  const targets=[];
  for(let n=1;n<=50;n++)if(!changed.includes(n))for(const folder of ['LeafLab_Native_Proportion_Baseline','LeafLab_Native_Proportion_Final'])targets.push(`${qa}/${folder}/Slide${n}.png`);
  const candidateHash='f08836d33958676518c2e550910b1581174911bc83d25337ab410c5dd0408c36';
  for(const candidate of [root+'/.codex-finalizer/LeafLab_Visual_Polish_Candidate_20261031.pptx','/Users/virayatta/Library/Application Support/Codex/artifact-sessions/exports/latest/30243e3e9f6e55ebef47efe14c777fe78a6c14ce2493291df84aa9b471edd884/LeafLab_Visual_Polish_Candidate_20261031.pptx']){
    assert.equal(sha(await fs.readFile(candidate)),candidateHash);targets.push(candidate);
  }
  const sizes=await Promise.all(targets.map(async p=>(await fs.stat(p)).size));
  for(const p of targets)await fs.unlink(p);
  report.cleanup={files:targets.length,bytes:sizes.reduce((a,b)=>a+b,0),keptNativeProofSlides:changed,scope:'Only task-created redundant renders and identical unfinalized candidates; regenerable from retained presentation/source.'};
}
await fs.writeFile(qa+'/verification.json',JSON.stringify(report,null,2));
console.log(JSON.stringify({...report,nativeExport:{...report.nativeExport,records:undefined}}));
