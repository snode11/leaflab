import fs from 'node:fs/promises';
import path from 'node:path';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {BUILD,OUTPUT,SOURCE,SOURCE_SHA,CANVAS,FONTS,TABLE_PAGES,CHART_PAGES,PAGE_COUNT} from './leaflab_botanical_polish_contract_20261104.mjs';
const SKILL='/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const PYTHON='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3';
const revision=process.argv[2]??'v1';if(!/^v\d+$/.test(revision))throw new Error('Expected private revision');
const finalPath=OUTPUT.replace('.pptx','_'+revision+'.pptx');await fs.mkdir(path.dirname(finalPath),{recursive:true});
try{await fs.access(finalPath);throw new Error('Existing final output; choose a fresh revision');}catch(e){if(e.code!=='ENOENT')throw e;}
const result=await finalizePresentation({workspaceDir:BUILD,candidatePath:BUILD+'/polish-'+revision+'.workbook.pptx',finalPath,explicitTotalSlideCount:PAGE_COUNT,requiredNativeTableOwnerSlides:TABLE_PAGES,requiredNativeChartOwnerSlides:CHART_PAGES,requiredEmbeddedWorkbookChartOwnerSlides:CHART_PAGES,materializeLiteralChartWorkbooks:false,nativeChartTargetApplication:'powerpoint',fontPolicy:{basis:'reference',families:FONTS,referencePath:SOURCE,referenceSha256:SOURCE_SHA},pythonExecutable:PYTHON,integrityValidatorPath:SKILL+'/container_tools/inspect_presentation_package_integrity.py',layoutValidatorPath:SKILL+'/container_tools/inspect_presentation_layout_geometry.py',layoutArgs:['--expected-slide-size-emu',CANVAS.join(','),'--validate-bullet-geometry','--validate-heading-fit',...TABLE_PAGES.flatMap(n=>['--require-native-table-slide',String(n)])],verifyArtifactToolImport:true,receiptPath:BUILD+'/polish-'+revision+'-finalization.validation.json'});
console.log(JSON.stringify(result,null,2));
