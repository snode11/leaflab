import path from 'node:path';import fs from 'node:fs/promises';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {ROOT,FINAL} from './leaflab_demo_aligned_20261101.mjs';
const skill='/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations',snap=JSON.parse(await fs.readFile(ROOT+'/fifty-demo-aligned-20261101.json','utf8')),tables=snap.flatMap((s,i)=>s.tables.length?[i+1]:[]);
const result=await finalizePresentation({workspaceDir:ROOT,candidatePath:ROOT+'/.codex-finalizer/LeafLab_Demo_Aligned_Print_Final_Candidate_20261101.pptx',finalPath:FINAL,explicitTotalSlideCount:50,requiredNativeTableOwnerSlides:tables,requiredNativeChartOwnerSlides:[31],
 // Continue the established two-literal-count workbook export policy. The
 // current live artifact contains exactly1182/417, with no source formulas.
 materializeLiteralChartWorkbooks:true,nativeChartTargetApplication:'portable',
 fontPolicy:{basis:'reference',families:['Instrument Serif','Instrument Sans'],referencePath:'/Users/virayatta/Downloads/LeafLab_Proof_2026-10-29/LeafLab_8_Slide_Proof.pptx',referenceSha256:'b2b74401f98a09f52bb6af7086383c4d907d74c43457a4cf35a57a06482aabf1'},
 pythonExecutable:'/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3',integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
 layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...tables.flatMap(n=>['--require-native-table-slide',String(n)])],verifyArtifactToolImport:true,receiptPath:ROOT+'/.codex-finalizer/LeafLab_Final_Editable_20261101.validation.json'});
console.log(JSON.stringify({finalPath:result.finalPath,sha256:result.finalSha256,bytes:result.byteCount,slides:result.firstPartyImport.slideCount,packageFindings:result.packageIntegrity.findingCount,layoutFindings:result.presentationLayout.findingCount,chartPassed:result.nativeQuantitativeCharts.report.passed}));
