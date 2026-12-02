import fs from 'node:fs/promises';
import sharp from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp/dist/index.cjs';
import {BUILD,SOURCE_PAGES} from './leaflab_character_proof_contract_20261104.mjs';
const revision=process.argv[2]??'v1';
const original='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-editorial-20261103.aVKg0c/full32-r3-png';
const w=640,h=360,gap=20,label=30;
async function make(name,rows){
 const output=BUILD+'/'+name+'.png';try{await fs.access(output);throw new Error('Existing montage: '+output);}catch(e){if(e.code!=='ENOENT')throw e;}
 const inputs=[];
 for(const [r,row]of rows.entries())for(const [c,item]of row.entries()){
  const left=gap+c*(w+gap),top=gap+r*(h+label+gap);
  inputs.push({input:await sharp(item.path).resize(w,h).png().toBuffer(),left,top});
  inputs.push({input:Buffer.from(`<svg width="${w}" height="${label}"><rect width="100%" height="100%" fill="#e9e5dd"/><text x="8" y="22" font-family="sans-serif" font-size="19" fill="#173c31">${item.label}</text></svg>`),left,top:top+h});
 }
 await sharp({create:{width:gap+2*(w+gap),height:gap+rows.length*(h+label+gap),channels:4,background:'#e9e5dd'}}).composite(inputs).png().toFile(output);
 console.log(output);
}
const current=SOURCE_PAGES.map((n,i)=>({path:BUILD+'/'+revision+'-png/slide-'+(i+1)+'.png',label:'Character proof: source page '+String(n).padStart(2,'0')}));
await make('character-'+revision+'-montage',[current.slice(0,2),current.slice(2,4)]);
await make('character-'+revision+'-comparison',current.map((item,i)=>[{path:original+'/slide-'+String(SOURCE_PAGES[i]).padStart(2,'0')+'.png',label:'Current deck: page '+String(SOURCE_PAGES[i]).padStart(2,'0')},item]));
