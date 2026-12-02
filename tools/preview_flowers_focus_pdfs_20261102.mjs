import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const sharp=require('/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp');
const root=path.resolve('tmp/pdfs/flowers-focus-20261102');
const proofs='/Users/virayatta/Library/Application Support/LeafLab-Flowers-Focus-Team-Pack-20261102';
for(const name of (await fs.readdir(proofs)).filter(n=>n.endsWith('.json')&&n.startsWith('LeafLab_'))){
 const proof=JSON.parse(await fs.readFile(path.join(proofs,name),'utf8'));
 if(!proof.pdf||!proof.pages)continue;
 const stem=path.basename(proof.pdf,'.pdf');
 const pages=(await fs.readdir(root)).filter(n=>n.startsWith(stem+'-')&&/-\d+\.png$/.test(n)&&!n.includes('-review-'))
  .sort((a,b)=>Number(a.match(/-(\d+)\.png$/)[1])-Number(b.match(/-(\d+)\.png$/)[1])).slice(0,proof.pages);
 for(let start=0;start<pages.length;start+=4){
  const tiles=[];
  for(const [i,n]of pages.slice(start,start+4).entries())tiles.push({input:await sharp(path.join(root,n)).resize({width:595,height:842,fit:'contain',background:'#f1f0e8'}).toBuffer(),left:20+i%2*615,top:20+Math.floor(i/2)*862});
  const dest=path.join(root,`${stem}-review-${String(1+start/4).padStart(2,'0')}.png`);
  await sharp({create:{width:1250,height:1764,channels:3,background:'#d5d8d2'}}).composite(tiles).png().toFile(dest);
  console.log(dest);
 }
}
