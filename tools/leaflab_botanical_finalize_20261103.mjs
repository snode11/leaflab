import fs from 'node:fs/promises';
import path from 'node:path';
import {finalizePresentation} from '/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations/container_tools/artifact_tool_utils.mjs';
import {BUILD,CANDIDATE,PROOF,PROOF_SHA,CANVAS,TABLE_PAGES,CHART_PAGES} from './leaflab_botanical_contract_20261103.mjs';

const SKILL='/Users/virayatta/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const PYTHON='/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3';
const revision=process.argv.includes('--r3')?'-r3':process.argv.includes('--r2')?'-r2':'';
const finalPath=revision?CANDIDATE.replace('.pptx','_'+revision.slice(1)+'.pptx'):CANDIDATE;
await fs.mkdir(path.dirname(finalPath),{recursive:true});
try {await fs.access(finalPath);throw new Error('Candidate already exists; use a new private revision.');} catch(e) {if(e.code!=='ENOENT')throw e;}
const result=await finalizePresentation({
  workspaceDir:BUILD,
  candidatePath:BUILD+'/full32'+(revision==='-r2'?'-r2-final':revision)+'.preserved.pptx',
  finalPath,
  explicitTotalSlideCount:32,
  requiredNativeTableOwnerSlides:TABLE_PAGES,
  requiredNativeChartOwnerSlides:CHART_PAGES,
  requiredEmbeddedWorkbookChartOwnerSlides:CHART_PAGES,
  materializeLiteralChartWorkbooks:false,
  nativeChartTargetApplication:'powerpoint',
  fontPolicy:{basis:'reference',families:['Instrument Serif','Instrument Sans'],referencePath:PROOF,referenceSha256:PROOF_SHA},
  pythonExecutable:PYTHON,
  integrityValidatorPath:SKILL+'/container_tools/inspect_presentation_package_integrity.py',
  layoutValidatorPath:SKILL+'/container_tools/inspect_presentation_layout_geometry.py',
  layoutArgs:['--expected-slide-size-emu',CANVAS.join(','),'--validate-bullet-geometry','--validate-heading-fit',...TABLE_PAGES.flatMap(n=>['--require-native-table-slide',String(n)])],
  verifyArtifactToolImport:true,
  receiptPath:BUILD+'/botanical-finalization'+revision+'.validation.json',
});
console.log(JSON.stringify(result,null,2));
