// Run the unchanged public gate on the red predecessor or the new v8 candidate.
import fs from 'node:fs/promises';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {BUILD,OUTPUT,SOURCE,SOURCE_SHA,CANVAS,FONTS,TABLE_PAGES,CHART_PAGES,PAGE_COUNT} from './leaflab_botanical_polish_contract_20261104.mjs';
const SKILL='/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const PYTHON='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3';
const red=process.argv[2]==='v7-red';
if(process.argv[2]&&!red)throw new Error('Only optional mode is v7-red');
const candidatePath=red?OUTPUT.replace('.pptx','_v7.pptx'):BUILD+'/polish-v8.native-cache-patched.pptx';
const finalPath=red?BUILD+'/unexpected-v7-gate-pass.pptx':OUTPUT.replace('.pptx','_v8.pptx');
try{await fs.access(finalPath);throw new Error('Existing output; no overwrite permitted');}catch(e){if(e.code!=='ENOENT')throw e;}
try{
 const result=await finalizePresentation({workspaceDir:BUILD,candidatePath,finalPath,explicitTotalSlideCount:PAGE_COUNT,requiredNativeTableOwnerSlides:TABLE_PAGES,requiredNativeChartOwnerSlides:CHART_PAGES,requiredEmbeddedWorkbookChartOwnerSlides:CHART_PAGES,materializeLiteralChartWorkbooks:false,nativeChartTargetApplication:'powerpoint',fontPolicy:{basis:'reference',families:FONTS,referencePath:SOURCE,referenceSha256:SOURCE_SHA},pythonExecutable:PYTHON,integrityValidatorPath:SKILL+'/container_tools/inspect_presentation_package_integrity.py',layoutValidatorPath:SKILL+'/container_tools/inspect_presentation_layout_geometry.py',layoutArgs:['--expected-slide-size-emu',CANVAS.join(','),'--validate-bullet-geometry','--validate-heading-fit',...TABLE_PAGES.flatMap(n=>['--require-native-table-slide',String(n)])],verifyArtifactToolImport:true,receiptPath:BUILD+(red?'/polish-v8-predecessor-unexpected-pass.json':'/polish-v8-finalization.validation.json')});
 if(red)throw new Error('The unmodified predecessor unexpectedly passed the red gate');
 console.log(JSON.stringify(result,null,2));
}catch(error){
 if(red){
  await fs.writeFile(BUILD+'/polish-v8-predecessor-finalizer-red.json',JSON.stringify({schemaVersion:'leaflab.botanical-native-cache-finalizer-red.v1',candidatePath,passed:false,validator:error.validator,code:error.code,exitCode:error.exitCode,report:error.report},null,2)+'\n',{flag:'wx'});
 }
 throw error;
}
