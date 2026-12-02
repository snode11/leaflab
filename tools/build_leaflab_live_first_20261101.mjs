import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {FileBlob,PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {LIVE_SOURCE,LIVE_SOURCE_SHA,LIVE_BUILD,LIVE_CANDIDATE,LIVE_SPEECH,LIVE_VISIBLE_REPLACEMENTS,applyLiveFirst,liveMemberMarkdown,liveDemoText,liveOperatorNotes,liveTiming} from './leaflab_demo_aligned_20261101.mjs';

const SKILL='/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const PYTHON='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3';
const WORKSPACE='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
process.env.RUNTIME_NODE_MODULES??='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules';
process.env.RUNTIME_NODE??='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node';
process.env.RUNTIME_PYTHON??=PYTHON;
process.env.RUNTIME_BIN_DIR??='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override';
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const saveBlob=async(file,blob)=>fs.writeFile(file,new Uint8Array(await blob.arrayBuffer()));

function readback(presentation){
 return presentation.slides.items.map(slide=>{
  const s=slide.toSnapshot();
  s.tableData=s.tables.map((t,i)=>Array.from({length:t.rows},(_,r)=>Array.from({length:t.cols},(_,c)=>slide.tables.items[i].getCell(r,c).value)));
  s.chartData=slide.charts.items.map(c=>({categories:c.categories,series:c.series.items.map(v=>({name:v.name,values:v.values}))}));
  s.boundConnectors=slide.shapes.items.filter(s=>s.connector).map(s=>({...s.connector,head:s.connectorHead,tail:s.connectorTail}));
  return s;
 });
}

function checkObjects(before,after){
 for(const p of LIVE_SPEECH){
  const a=before[p.sourceN-1],b=after[p.n-1];
  assert.equal(b.aid,a.aid,'slide identity '+p.n);
  assert.deepEqual(b.tableData,a.tableData,'exact table '+p.n);
  assert.deepEqual(b.chartData,a.chartData,'chart values '+p.n);
  assert.deepEqual(b.boundConnectors,a.boundConnectors,'connector endpoints '+p.n);
  assert.deepEqual(b.images,a.images,'photos '+p.n);
  assert.deepEqual(b.shapes.map(s=>[s.aid,s.frame,s.geometry]),a.shapes.map(s=>[s.aid,s.frame,s.geometry]),'shape geometry '+p.n);
  assert.deepEqual(b.tables.map(t=>[t.aid,t.frame]),a.tables.map(t=>[t.aid,t.frame]),'table geometry '+p.n);
  assert.equal(b.notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0],a.notes.text.match(/Sources \(not spoken\):[\s\S]*$/u)?.[0],'source citations '+p.n);
  assert.equal(b.hidden,p.backup,'hidden '+p.n);
 }
 assert.equal(after.reduce((s,p)=>s+p.tables.length,0),17);
 assert.equal(after.reduce((s,p)=>s+p.charts.length,0),1);
 assert.equal(after.reduce((s,p)=>s+p.boundConnectors.length,0),50);
}

async function main(){
 assert.equal(sha(await fs.readFile(LIVE_SOURCE)),LIVE_SOURCE_SHA,'accepted source changed');
 await assert.rejects(fs.access(LIVE_CANDIDATE),'preserve the existing candidate if already present');
 await fs.mkdir(LIVE_BUILD,{recursive:true});
 const rendered=path.join(LIVE_BUILD,'rendered'),beforeDir=path.join(LIVE_BUILD,'source-changed-pages');
 await fs.mkdir(rendered,{recursive:true});await fs.mkdir(beforeDir,{recursive:true});
 const presentation=await PresentationFile.importPptx(await FileBlob.load(LIVE_SOURCE));
 assert.equal(presentation.slides.items.length,50);assert.equal(presentation.masters.items.length,2);
 // The public layout collection also exposes the two masters; native package
 // counts are checked separately by the finalizer/verifier.
 const template={masters:presentation.masters.items.map(x=>({id:x.id,name:x.name})),layouts:presentation.layouts.items.map(x=>({id:x.id,name:x.name,slots:x.placeholders.summary()}))};
 const before=readback(presentation);
 for(const sourcePage of Object.keys(LIVE_VISIBLE_REPLACEMENTS).map(Number)){
  await saveBlob(path.join(beforeDir,`source-${sourcePage}.png`),await presentation.export({slide:presentation.slides.items[sourcePage-1],format:'png',scale:1.25}));
 }
 console.log('Source template and changed-page previews rendered; applying bounded object edits.');
 const {changes}=await applyLiveFirst({presentation}),after=readback(presentation);
 checkObjects(before,after);
 const raw=path.join(LIVE_BUILD,'live-first.raw.pptx'),adapted=path.join(LIVE_BUILD,'live-first.notes.pptx'),packaged=path.join(LIVE_BUILD,'live-first.package.pptx');
 await (await PresentationFile.exportPptx(presentation)).save(raw);
 const adapter=fileURLToPath(new URL('./repair_live_first_notes_20261101.py',import.meta.url));
 const notesAdapter=JSON.parse(execFileSync(PYTHON,['-B',adapter,raw,adapted],{encoding:'utf8',env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}}));
 const chartAdapter=fileURLToPath(new URL('./restore_leaflab_chart_workbook_20261101.py',import.meta.url));
 const chartPreservation=JSON.parse(execFileSync(PYTHON,['-B',chartAdapter,LIVE_SOURCE,adapted,packaged],{encoding:'utf8',env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}}));
 const tableOwners=after.flatMap((s,i)=>s.tables.length?[i+1]:[]);
 const finalized=await finalizePresentation({
  workspaceDir:WORKSPACE,candidatePath:packaged,finalPath:LIVE_CANDIDATE,explicitTotalSlideCount:50,
  requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:[31],
  // Preserve the accepted chart/workbook verbatim; no new workbook snapshot.
  materializeLiteralChartWorkbooks:false,nativeChartTargetApplication:'portable',
  requiredEmbeddedWorkbookChartOwnerSlides:[31],
  fontPolicy:{basis:'reference',families:['Instrument Serif','Instrument Sans'],referencePath:LIVE_SOURCE,referenceSha256:LIVE_SOURCE_SHA},
  pythonExecutable:PYTHON,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],
  verifyArtifactToolImport:true,receiptPath:path.join(LIVE_BUILD,path.basename(LIVE_CANDIDATE)+'.validation.json')
 });
 console.log('Editable candidate finalized; rendering all 50 pages.');
 // Render a fresh import of the durable final candidate, not an unsaved state.
 const finalPresentation=await PresentationFile.importPptx(await FileBlob.load(LIVE_CANDIDATE));
 for(const [i,slide]of finalPresentation.slides.items.entries()){
  const stem=`slide-${String(i+1).padStart(2,'0')}`;
  await saveBlob(path.join(rendered,stem+'.png'),await finalPresentation.export({slide,format:'png',scale:1.25}));
  await fs.writeFile(path.join(rendered,stem+'.layout.json'),await (await slide.export({format:'layout'})).text());
  if((i+1)%10===0)console.log(`Rendered ${i+1}/50`);
 }
 const scripts=[];
 for(const member of [1,2,3]){
  const file=path.join(WORKSPACE,'output',`LeafLab_Member_${member}_Live_First_Script_2026-11-01.md`);
  // These are this assignment's generated companions, not earlier deliverables.
  await fs.writeFile(file,liveMemberMarkdown(member));scripts.push(file);
 }
 const operator=path.join(WORKSPACE,'output','LeafLab_Live_First_Operator_Route_2026-11-01.md');
 await fs.writeFile(operator,'# LeafLab live-first operator route\n\n'+liveDemoText()+'\n\n'+liveOperatorNotes());
 const proof={assignment:'LIVE-FIRST-P',source:LIVE_SOURCE,sourceSha256:LIVE_SOURCE_SHA,candidate:LIVE_CANDIDATE,sha256:finalized.finalSha256,bytes:finalized.byteCount,slides:50,main:44,hidden:[45,46,47,48,49,50],nativeTables:17,nativeCharts:1,boundConnectors:50,template,changes,notesAdapter,chartPreservation,plannedSeconds:liveTiming().total,demoSeconds:300,tableOwners,packageFindings:finalized.packageIntegrity.findingCount,layoutFindings:finalized.presentationLayout.findingCount,scripts,operator,limits:['Private candidate; Main still reconciles final UI names and native PowerPoint fit.','No runtime/model/browser or new scientific validation was performed.','Timing is planned, not a measured rehearsal.']};
 await fs.writeFile(path.join(LIVE_BUILD,'proof.json'),JSON.stringify(proof,null,2));
 await fs.writeFile(path.join(LIVE_BUILD,'before.json'),JSON.stringify(before,null,2));
 await fs.writeFile(path.join(LIVE_BUILD,'after.json'),JSON.stringify(after,null,2));
 console.log(JSON.stringify({candidate:LIVE_CANDIDATE,sha256:proof.sha256,bytes:proof.bytes,packageFindings:proof.packageFindings,layoutFindings:proof.layoutFindings,rendered:50,scripts,operator}));
}

main().catch(error=>{console.error(error);process.exitCode=1;});
