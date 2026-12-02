import fs from 'node:fs/promises';
import sharp from '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp/dist/index.cjs';
import crypto from 'node:crypto';
import {BUILD,CHANGED_PAGES} from './leaflab_botanical_polish_contract_20261104.mjs';
const revision=process.argv[2]??'v1';
const source='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-editorial-20261103.aVKg0c/full32-r3-png';
const current=BUILD+'/'+revision+'-png';
const filename=n=>'slide-'+String(n).padStart(2,'0')+'.png';
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
async function montage(target,rows,width=480){
 const height=width*9/16,gap=16,label=24,inputs=[];
 for(const [r,row]of rows.entries())for(const [c,item]of row.entries()){
  const left=gap+c*(width+gap),top=gap+r*(height+label+gap);
  inputs.push({input:await sharp(item.path).resize(width,height).png().toBuffer(),left,top});
  inputs.push({input:Buffer.from(`<svg width="${width}" height="${label}"><rect width="100%" height="100%" fill="#e9e5dd"/><text x="5" y="18" font-family="sans-serif" font-size="16" fill="#173c31">${item.label}</text></svg>`),left,top:top+height});
 }
 const cols=Math.max(...rows.map(r=>r.length));
 await sharp({create:{width:gap+cols*(width+gap),height:gap+rows.length*(height+label+gap),channels:4,background:'#e9e5dd'}}).composite(inputs).png().toFile(target);
}
const final=[];
for(let n=1;n<=32;n++)final.push({path:current+'/'+filename(n),label:String(n).padStart(2,'0')});
await montage(BUILD+'/polish-'+revision+'-montage.png',Array.from({length:8},(_,i)=>final.slice(i*4,i*4+4)),320);
await montage(BUILD+'/polish-'+revision+'-changed-comparison.png',CHANGED_PAGES.map(n=>[{path:source+'/'+filename(n),label:'Original '+String(n).padStart(2,'0')},{path:current+'/'+filename(n),label:'Refined '+String(n).padStart(2,'0')}]),640);
const comparisons=[];
for(let n=1;n<=32;n++){
 const before=hash(await fs.readFile(source+'/'+filename(n))),after=hash(await fs.readFile(current+'/'+filename(n)));
 comparisons.push({page:n,beforePngSha256:before,afterPngSha256:after,identical:before===after});
}
await fs.writeFile(BUILD+'/polish-'+revision+'-render-comparison.json',JSON.stringify({schemaVersion:'leaflab.botanical-polish-render-comparison.v1',revision,sourceRenderDirectory:source,renderDirectory:current,comparisons},null,2),{flag:'wx'});
console.log(JSON.stringify({changedPages:comparisons.filter(p=>!p.identical).map(p=>p.page),unchangedPages:comparisons.filter(p=>p.identical).map(p=>p.page)}));
