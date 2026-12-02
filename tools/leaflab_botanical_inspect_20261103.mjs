// Read-only source inspection, saving private diagnostic snapshots.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {FileBlob,PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
const build='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-editorial-20261103.aVKg0c';
const pack='/tmp/leaflab-botanical-review.SORR41/LeafLab_Botanical_Editorial_Proof_Pack';
const inputs={source:'/Users/virayatta/Downloads/LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx',proof:pack+'/LeafLab_8_Editable_Proof_Slides.pptx',template:pack+'/LeafLab_Botanical_Editorial_Template.potx'};
const save=(name,data)=>fs.writeFile(path.join(build,name),JSON.stringify(data,null,2),{flag:'wx'});
for(const [name,file]of Object.entries(inputs)){
  const presentation=await PresentationFile.importPptx(await FileBlob.load(file));
  const inspection=await presentation.inspect({select:'$.slides[*]',include:['id','index','title','layout','elements.id','elements.kind','elements.name','elements.text','elements.position','elements.style','notes.text']});
  await save(name+'-inspection.json',inspection.records);
  await save(name+'-snapshot.json',presentation.slides.items.map(s=>s.toSnapshot()));
  const layouts=presentation.layouts.items.map(l=>({id:l.id,name:l.name,placeholders:l.placeholders.summary()}));
  const masters=presentation.masters.items.map(m=>({id:m.id,name:m.name}));
  await save(name+'-structure.json',{path:file,sha256:crypto.createHash('sha256').update(await fs.readFile(file)).digest('hex'),masters,layouts});
  console.log(JSON.stringify({name,slides:presentation.slides.items.length,masters,layouts}));
}
