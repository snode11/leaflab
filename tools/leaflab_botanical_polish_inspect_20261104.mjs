import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {FileBlob,PresentationFile} from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';

const source='/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx';
const build='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8';
const hash=crypto.createHash('sha256').update(await fs.readFile(source)).digest('hex');
assert.equal(hash,'6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b');
const p=await PresentationFile.importPptx(await FileBlob.load(source));
const pages=await p.inspect({select:'$.slides[*]',include:['id','index','title','layout','elements.id','elements.name','elements.kind','elements.text','elements.alt','elements.position','elements.style','notes.text']});
assert.equal(pages.records.length,32);
const structure={source,sourceSha256:hash,masters:p.masters.items.map(m=>({id:m.id,name:m.name})),layouts:p.layouts.items.map(l=>({id:l.id,name:l.name,placeholders:l.placeholders.summary()}))};
await fs.writeFile(build+'/source-inspection.json',JSON.stringify(pages.records,null,2),{flag:'wx'});
await fs.writeFile(build+'/source-structure.json',JSON.stringify(structure,null,2),{flag:'wx'});
console.log(JSON.stringify({sourceSha256:hash,slides:pages.records.length,masters:structure.masters.length,layouts:structure.layouts.length,pages:pages.records.map(p=>({page:p.index+1,title:p.title,layout:p.layout.name}))},null,2));
