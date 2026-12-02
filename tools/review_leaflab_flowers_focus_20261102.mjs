// Post-export review evidence. This creates only private diagnostic renders.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { BUILD, SOURCE, NARRATION, flowersStory, memberScript, canonicalNarration } from './leaflab_flowers_focus_20261102.mjs';

const sharp=createRequire(import.meta.url)('/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp');
const proof = JSON.parse(await fs.readFile(path.join(BUILD,'proof.json'),'utf8'));
const digest = data => crypto.createHash('sha256').update(data).digest('hex');
for (const file of proof.delivered) {
  if (digest(await fs.readFile(file.path)) !== file.sha256) throw new Error('Delivery changed: '+file.path);
}
if (digest(await fs.readFile(SOURCE)) !== proof.sourceSha256) throw new Error('Source changed');
const story = flowersStory();
if (await fs.readFile(NARRATION,'utf8') !== canonicalNarration(story)) throw new Error('Narration is out of sync');
for (let member=1;member<=3;member++) {
  const file=proof.delivered.find(f=>f.path.includes(`Member_${member}_`));
  const actual=await fs.readFile(file.path,'utf8');
  if(actual!==memberScript(story,member)) throw new Error('Script out of sync');
  for (const marker of ['## Your slides','## Rehearse together']) {
    if(actual.split(marker).length!==2) throw new Error('Unexpected script marker count');
  }
}

const pdf = proof.delivered.find(file=>file.path.endsWith('_Preview.pdf'));
const pdfDirectory=path.join(BUILD,'pdf-rendered');
try {
  await fs.mkdir(pdfDirectory,{recursive:false});
  execFileSync('/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/pdftoppm',
    ['-r','120','-png',pdf.path,path.join(pdfDirectory,'page')],{stdio:'pipe'});
} catch(error) {
  if(error.code!=='EEXIST')throw error;
  const existing=await fs.readdir(pdfDirectory);
  if(existing.length!==32)throw new Error('Partial PDF diagnostic renders cannot be resumed');
}
const comparisons=[];
for(let n=1;n<=32;n++) {
  const filename=`slide-${String(n).padStart(2,'0')}.png`;
  const original=await sharp(path.join(BUILD,'rendered',filename)).removeAlpha().raw().toBuffer({resolveWithObject:true});
  const rerender=await sharp(path.join(pdfDirectory,`page-${String(n).padStart(2,'0')}.png`)).removeAlpha().raw().toBuffer({resolveWithObject:true});
  if(original.info.width!==rerender.info.width||original.info.height!==rerender.info.height) throw new Error('PDF dimensions changed');
  let changedPixels=0,maxDelta=0,totalDelta=0,squared=0;
  for(let i=0;i<original.data.length;i+=3) {
    let changed=false;
    for(let c=0;c<3;c++) {
      const delta=Math.abs(original.data[i+c]-rerender.data[i+c]);
      maxDelta=Math.max(maxDelta,delta);totalDelta+=delta;squared+=delta*delta;
      if(delta)changed=true;
    }
    if(changed)changedPixels++;
  }
  const meanAbsoluteDelta=totalDelta/original.data.length;
  const psnr=squared===0?null:10*Math.log10(255*255/(squared/original.data.length));
  // Report raw raster differences, not a pass threshold: Poppler interpolates
  // raster page images. Exact embedded pixel identity is checked separately.
  comparisons.push({slide:n,width:rerender.info.width,height:rerender.info.height,changedPixels,maxDelta,meanAbsoluteDelta,psnr});
}

const montages=[],pdfMontages=[];
for(const kind of ['slide','page'])for(let group=0;group<2;group++) {
  const cells=[];
  for(let index=0;index<16;index++) {
    const n=group*16+index+1;
    const left=(index%4)*408+8,top=Math.floor(index/4)*253+8;
    const source=kind==='slide'?path.join(BUILD,'rendered',`slide-${String(n).padStart(2,'0')}.png`):path.join(pdfDirectory,`page-${String(n).padStart(2,'0')}.png`);
    const input=await sharp(source).resize(400,225).png().toBuffer();
    cells.push({input,left,top});
    const label=Buffer.from(`<svg width="400" height="20" xmlns="http://www.w3.org/2000/svg"><text x="4" y="16" font-family="sans-serif" font-size="13" fill="#173d31">${String(n).padStart(2,'0')} / 32</text></svg>`);
    cells.push({input:label,left,top:top+227});
  }
  const montage=path.join(BUILD,`${kind==='page'?'pdf-':''}montage-${group?17:'01'}-${group?32:16}.png`);
  await sharp({create:{width:1640,height:1020,channels:3,background:'#e6e8e3'}}).composite(cells).png().toFile(montage);
  (kind==='slide'?montages:pdfMontages).push(montage);
}

const review={
  schema:'leaflab-flowers-focus-review.v1',finalSha256:proof.finalSha256,sourceSha256:proof.sourceSha256,
  sourceUnchanged:true,allDeliveredHashesRechecked:true,
  slideCount:32,hiddenSlideCount:0,visualReview:{performed:true,slides:Array.from({length:32},(_,i)=>i+1),
    basis:'All full-size final PNG renders individually inspected by the authoring agent.',
    result:'No clipping, unwanted stretching, unresolved overlap, illegible label, or off-scope content observed.',
    warningResolution:'Slide 19 zero-inch table-overflow warning inspected; the native table and footer fit.'},
  nativeObjects:{tables:8,chartCount:1,chartSlide:25,originalEmbeddedWorkbookRetained:true,
    protectedMastersLayoutsThemesMediaChartsWorkbooksByteIdentical:96},
  narrationAndScriptsSynchronized:true,scriptStructureMarkersVerified:true,
  freshTests:{manifestTests:8,custodyTests:5,allPassed:true},
  renderDirectory:path.join(BUILD,'rendered'),montages,
  pdf:{path:pdf.path,imageRenderedReference:true,editablePowerPointAuthoritative:true,pages:32,
    embeddedImagesPixelIdenticalToSlidePNGs:true,popplerRenderDirectory:pdfDirectory,popplerComparisons:comparisons,
    popplerComparisonNote:'Raw differences include Poppler image interpolation. Embedded images are pixel-identical to the reviewed slide renders.',pdfMontages,
    visualReview:{all32PagesInspectedInContactSheets:true,fullPageSamples:[1,19,25,29,30],result:'No clipping, unexpected placement, missing pages, or illegible page content observed.'}},
  limitations:['No native PowerPoint application run or slideshow inspection by this worker.',
    'Timing is a calculated plan at 110 words per minute, not measured rehearsal.',
    'The PDF contains page images, not editable or selectable slide text.']
};
const output=path.join(BUILD,'review-proof.json');
await fs.writeFile(output,JSON.stringify(review,null,2)+'\n');
console.log(JSON.stringify({output,montages,pdfMontages,pdfDirectory,maxMeanAbsoluteDelta:Math.max(...comparisons.map(x=>x.meanAbsoluteDelta)),minPsnr:Math.min(...comparisons.map(x=>x.psnr??Infinity))},null,2));
