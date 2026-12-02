import fs from 'node:fs/promises';
import sharp from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp/dist/index.cjs';
import {BUILD} from './leaflab_botanical_contract_20261103.mjs';

const tileW=400,tileH=225,pad=16,labelH=26;
const revision=process.argv.includes('--r2')?'r2':'r3';
for(const [name,start,count,columns] of [['botanical-all32-'+revision,1,32,4],['botanical-pages01-16-'+revision,1,16,4],['botanical-pages17-32-'+revision,17,16,4]]){
 const output=BUILD+'/'+name+'.png';
 try {await fs.access(output);throw new Error('Montage exists: '+output);}catch(e){if(e.code!=='ENOENT')throw e;}
 const rows=Math.ceil(count/columns),width=pad+columns*(tileW+pad),height=pad+rows*(tileH+labelH+pad);
 const composites=[];
 for(let i=0;i<count;i++){
  const n=start+i,x=pad+(i%columns)*(tileW+pad),y=pad+Math.floor(i/columns)*(tileH+labelH+pad);
  const png=await sharp(BUILD+`/full32-${revision}-png/slide-${String(n).padStart(2,'0')}.png`).resize(tileW,tileH).png().toBuffer();
  composites.push({input:png,left:x,top:y});
  const label=Buffer.from(`<svg width="${tileW}" height="${labelH}"><rect width="100%" height="100%" fill="#e9e5dd"/><text x="8" y="19" font-family="sans-serif" font-size="16" fill="#173c31">${String(n).padStart(2,'0')}</text></svg>`);
  composites.push({input:label,left:x,top:y+tileH});
 }
 await sharp({create:{width,height,channels:4,background:'#e9e5dd'}}).composite(composites).png().toFile(output);
 console.log(output);
}
