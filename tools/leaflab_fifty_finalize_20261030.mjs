import fs from 'node:fs/promises';
import path from 'node:path';
import {constants} from 'node:fs';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';

const skill='/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const workspace='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const sourceExport='/Users/virayatta/Library/Application Support/Codex/artifact-sessions/exports/latest/30243e3e9f6e55ebef47efe14c777fe78a6c14ce2493291df84aa9b471edd884/LeafLab_Fifty_Candidate_v1.pptx';
const staging=path.join(workspace,'.codex-finalizer');
const finalPath=path.join(workspace,'output/LeafLab_Complete_Editable_50_Slides_2026-10-30.pptx');
const candidate=path.join(staging,'LeafLab_Fifty_Candidate_v1.pptx');
await fs.mkdir(staging,{recursive:true});
try{await fs.copyFile(sourceExport,candidate,constants.COPYFILE_EXCL);}catch(e){if(e.code!=='EEXIST')throw e;if(!(await fs.readFile(sourceExport)).equals(await fs.readFile(candidate)))throw Error('Candidate differs; inspect rather than overwrite');}
try{await fs.access(finalPath);throw Error('Final already exists; inspect its receipt before repeating finalization');}catch(e){if(e.code!=='ENOENT')throw e;}
const slides=JSON.parse(await fs.readFile(path.join(workspace,'fifty-final.json'),'utf8'));
const tableOwners=slides.flatMap((s,i)=>s.tables.length?[i+1]:[]);
const chartOwners=slides.flatMap((s,i)=>s.charts.length?[i+1]:[]);
const result=await finalizePresentation({
 workspaceDir:workspace,candidatePath:candidate,finalPath,explicitTotalSlideCount:50,
 requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:chartOwners,
 materializeLiteralChartWorkbooks:true,nativeChartTargetApplication:'portable',
 fontPolicy:{basis:'reference',families:['Instrument Serif','Instrument Sans'],referencePath:'/Users/virayatta/Downloads/LeafLab_Proof_2026-10-29/LeafLab_8_Slide_Proof.pptx',referenceSha256:'b2b74401f98a09f52bb6af7086383c4d907d74c43457a4cf35a57a06482aabf1'},
 pythonExecutable:'/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3',
 integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
 layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
 layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],
 verifyArtifactToolImport:true,
 receiptPath:path.join(staging,'LeafLab_Fifty_Final.validation.json')
});
console.log(JSON.stringify({result,tableOwners,chartOwners}));
