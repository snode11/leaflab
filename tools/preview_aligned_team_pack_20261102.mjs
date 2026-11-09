import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const sharp = require('/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp');

const root = path.resolve('tmp/pdfs/aligned-team-20261102');
const names = (await fs.readdir(root)).filter(n => /^LeafLab_.*-\d+\.png$/.test(n) && !n.includes('-review-')).sort();
const groups = new Map();
for (const n of names) {
  const key = n.replace(/-\d+\.png$/, '');
  if (!groups.has(key)) groups.set(key, []);
  groups.get(key).push(n);
}
for (const [key, files] of groups) {
  const proof=JSON.parse(await fs.readFile(path.join('/Users/virayatta/Library/Application Support/LeafLab-Aligned-Team-Pack-20261102',key+'.json'),'utf8'));
  const current=files.filter(n=>Number(n.match(/-(\d+)\.png$/)[1])<=proof.pages);
  for (let start=0; start<current.length; start+=4) {
    const batch=current.slice(start,start+4), tiles=[];
    for (const [index,name] of batch.entries()) {
      tiles.push({input:await sharp(path.join(root,name)).resize({width:595,height:842,fit:'contain',background:'#e6e7e2'}).toBuffer(),
        left:20+(index%2)*615,top:20+Math.floor(index/2)*862});
    }
    const dest=path.join(root,`${key}-review-${String(1+start/4).padStart(2,'0')}.png`);
    await sharp({create:{width:1250,height:1764,channels:3,background:'#d5d8d2'}}).composite(tiles).png().toFile(dest);
    process.stdout.write(dest+'\n');
  }
}
