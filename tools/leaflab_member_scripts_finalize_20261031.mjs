import fs from 'node:fs/promises';
import path from 'node:path';
import {constants} from 'node:fs';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {ROOT,FINAL_PPT} from './leaflab_member_scripts_20261031.mjs';

const skill='/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const printFit=process.argv.includes('--print-fit');
const textOnly=printFit||process.argv.includes('--text-only');
const notesReady=textOnly||process.argv.includes('--notes-layout-ready');
const exported='/Users/virayatta/Library/Application Support/Codex/artifact-sessions/exports/latest/30243e3e9f6e55ebef47efe14c777fe78a6c14ce2493291df84aa9b471edd884/LeafLab_Member_Scripts_Candidate_20261031.pptx';
const candidate=ROOT+'/.codex-finalizer/'+(printFit?'LeafLab_Member_Scripts_Print_Fit_Candidate_20261031.pptx':textOnly?'LeafLab_Member_Scripts_Text_Notes_Candidate_20261031.pptx':notesReady?'LeafLab_Member_Scripts_Notes_Layout_Candidate_20261031.pptx':'LeafLab_Member_Scripts_Candidate_20261031.pptx');
if(!notesReady)await fs.copyFile(exported,candidate,constants.COPYFILE_EXCL);
const finalPath=printFit?ROOT+'/output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Three_Member_Scripts.pptx':textOnly?ROOT+'/output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Scripts_Final.pptx':notesReady?ROOT+'/output/LeafLab_Complete_Editable_50_Slides_2026-10-31_Scripts_Ready.pptx':FINAL_PPT;
const slides=JSON.parse(await fs.readFile(ROOT+'/fifty-member-scripts-20261031.json','utf8'));
const tableOwners=slides.flatMap((s,i)=>s.tables.length?[i+1]:[]);
const result=await finalizePresentation({
 workspaceDir:ROOT,candidatePath:candidate,finalPath,explicitTotalSlideCount:50,
 requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:[31],
 // Preserve the existing two-literal-value editable chart export policy. No
 // source formulas or new chart data are introduced by the notes-only revision.
 materializeLiteralChartWorkbooks:!notesReady,nativeChartTargetApplication:'portable',
 ...(notesReady?{requiredEmbeddedWorkbookChartOwnerSlides:[31]}:{}),
 fontPolicy:{basis:'reference',families:['Instrument Serif','Instrument Sans'],referencePath:'/Users/virayatta/Downloads/LeafLab_Proof_2026-10-29/LeafLab_8_Slide_Proof.pptx',referenceSha256:'b2b74401f98a09f52bb6af7086383c4d907d74c43457a4cf35a57a06482aabf1'},
 pythonExecutable:'/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3',
 integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
 layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
 layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],
 verifyArtifactToolImport:true,
 receiptPath:ROOT+'/.codex-finalizer/'+(printFit?'LeafLab_Three_Member_Scripts_Native_Fit_20261031.validation.json':textOnly?'LeafLab_Scripts_Final_20261031.validation.json':notesReady?'LeafLab_Scripts_Ready_20261031.validation.json':'LeafLab_Member_Scripts_20261031.validation.json')
});
console.log(JSON.stringify({finalPath:result.finalPath,sha256:result.finalSha256,bytes:result.byteCount,slideCount:result.firstPartyImport.slideCount,packageFindings:result.packageIntegrity.findingCount,layoutFindings:result.presentationLayout.findingCount,chartPassed:result.nativeQuantitativeCharts.report.passed}));
