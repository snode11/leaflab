import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import React,{Children,type ReactElement} from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import type {SavedTrialCase,SavedComparisonId} from '../src/claim-test/saved-trials';

// Read the one retained source in memory. No generation, decoding or copied payload.
const root=fileURLToPath(new URL('../../../',import.meta.url));
const raw=JSON.parse(readFileSync(root+'outputs/experiment_studio/20261024/native-session.raw.json','utf8'));
function fixture(id:'E01'|'E02'='E02'):SavedTrialCase{
 const source=raw.sources.find((s:any)=>s.caseId===id);
 const attempts=raw.attempts.filter((a:any)=>a.sourceKey===source.key).map((a:any)=>({command:a.command,kind:a.kind,region:a.region,baselineCommand:a.baselineCommand,role:a.kind==='baseline'?'original':a.region[0]===0&&a.region[1]===0?'identity-control':a.region[0]===0?'earlier-crop':'crop',result:a.result}));
 return {id,alias:source.alias,reference:source.reference,original:{sha256:source.sha256,width:source.width,height:source.height,image_url:'/api/tomato-review/historical/'+source.alias+'.jpg'},baselineCommand:attempts.find((a:any)=>a.role==='original').command,defaultComparison:'crop',comparisons:attempts.filter((a:any)=>a.role!=='original').map((a:any)=>({id:a.role,command:a.command})),attempts};
}
async function module_(){
 assert.ok(existsSync(new URL('../src/claim-test/CropComparisonBench.tsx',import.meta.url)),'recorded crop bench is not implemented');
 return import('../src/claim-test/CropComparisonBench');
}
test('photo controls are native buttons mapped to only the exact recorded regions',async()=>{
 const m=await module_(),caseData=fixture(),tree=m.RecordedRegionControls({caseData,comparison:'crop',onChoose(){}});
 const buttons=Children.toArray(tree.props.children) as ReactElement<any>[];
 assert.equal(buttons.length,3);
 // Outer controls come first so a full-frame hit target cannot cover smaller regions.
 assert.deepEqual(buttons.map(b=>b.props['data-recorded-region']),['identity-control','earlier-crop','crop']);
 for(const b of buttons){
  const choice=caseData.comparisons.find(c=>c.id===b.props['data-recorded-region'])!;
  const attempt=caseData.attempts.find(a=>a.command===choice.command)!,[x,y,right,bottom]=attempt.region!;
  assert.equal(b.type,'button');assert.equal(b.props.type,'button');
  assert.equal(b.props['data-recorded-command'],choice.command);
  assert.equal(b.props['aria-pressed'],choice.id==='crop');
  assert.deepEqual(b.props.style,{left:x/caseData.original.width*100+'%',top:y/caseData.original.height*100+'%',width:(right-x)/caseData.original.width*100+'%',height:(bottom-y)/caseData.original.height*100+'%'});
  assert.ok(b.props['aria-label'].includes('['+attempt.region!.join(', ')+']'));
 }
});
test('direct and rapid button activation selects exact recorded IDs without editing bounds or results',async()=>{
 const m=await module_(),caseData=fixture(),before=JSON.stringify(caseData),selected:SavedComparisonId[]=[];
 const tree=m.RecordedRegionControls({caseData,comparison:'crop',onChoose:id=>selected.push(id)});
 const buttons=Children.toArray(tree.props.children) as ReactElement<any>[];
 for(const i of [2,0,1,2,0])buttons[i].props.onClick();
 assert.deepEqual(selected,['crop','identity-control','earlier-crop','crop','identity-control']);
 assert.equal(JSON.stringify(caseData),before);
 assert.equal(Children.count(m.RecordedRegionControls({caseData:fixture('E01'),comparison:'crop',onChoose(){}}).props.children),1);
});
test('crop bench hides returned bytes and predictions until reveal, but permits recorded geometry selection',async()=>{
 const m=await module_(),caseData=fixture(),selected=caseData.attempts.find(a=>a.role==='crop')!;
 const markup=html(<m.CropComparisonBench caseData={caseData} comparison="crop" selected={selected} revealed={false} onChoose={()=>{}}/>);
 assert.equal((markup.match(/data-recorded-region=/g)||[]).length,3);
 assert.match(markup,/geometry, not lesion annotation/);
 assert.doesNotMatch(markup,/data:image|data-saved-input=|data-saved-score=|50\.012600|Late blight/);
});
test('revealed crop corresponds to exact original geometry and retained input bytes, not a CSS redraw',async()=>{
 const m=await module_();
 for(const id of ['E01','E02'] as const){const caseData=fixture(id);
  for(const choice of caseData.comparisons){
   const selected=caseData.attempts.find(a=>a.command===choice.command)!,result=selected.result;
   const markup=html(<m.CropComparisonBench caseData={caseData} comparison={choice.id} selected={selected} revealed onChoose={()=>{}}/>);
   assert.ok(markup.includes('data:'+result.input.mime+';base64,'+result.input.data_base64));
   assert.ok(markup.includes('data-saved-input="'+result.request_id+'"'));
   assert.ok(markup.includes('data-crop-source-bounds="'+selected.region!.join(',')+'"'));
   assert.ok(markup.includes(result.input.width+' × '+result.input.height));
   assert.match(markup,/data-crop-correspondence/);assert.match(markup,/Not a redraw of the original/);
   assert.doesNotMatch(markup,/clip-path|object-position|data-saved-score=|<animate/);
  }
 }
});
test('bench refuses mismatched command or unavailable region without borrowing another returned image',async()=>{
 const m=await module_(),caseData=fixture(),selected=caseData.attempts.find(a=>a.role==='earlier-crop')!;
 const markup=html(<m.CropComparisonBench caseData={caseData} comparison="crop" selected={selected} revealed onChoose={()=>{}}/>);
 assert.match(markup,/exact recorded region is unavailable/i);assert.doesNotMatch(markup,/data:image|data-saved-input=/);
 const missing={...caseData,attempts:caseData.attempts.filter(a=>a.role!=='crop')};
 const other=html(<m.CropComparisonBench caseData={missing} comparison="crop" selected={selected} revealed onChoose={()=>{}}/>);
 assert.match(other,/exact recorded region is unavailable/i);assert.doesNotMatch(other,/data:image/);
});
test('crop UI uses source-bound cancellable correspondence and keeps exact failure/motion limits',async()=>{
 await module_();const source=readFileSync(new URL('../src/claim-test/CropComparisonBench.tsx',import.meta.url),'utf8');
 assert.match(source,/useRecordedCropFlight/);assert.match(source,/selected\.command/);assert.match(source,/input\.sha256/);
 const image=readFileSync(new URL('../src/claim-test/SavedEvidenceImage.tsx',import.meta.url),'utf8');
 assert.match(source,/SavedEvidenceImage/);assert.match(image,/onError=/);assert.match(image,/No substitute/);
 assert.doesNotMatch(source,/setTimeout|requestAnimationFrame|fetch\(|canvas|\.run\(|\.recover\(|onPointerMove|onMouseMove/);
 const css=readFileSync(new URL('../src/claim-test/saved-trial.css',import.meta.url),'utf8');
 assert.match(css,/\.saved-region-controls[^}]*button[^}]*\{[^}]*position:absolute/);
 assert.match(css,/\.saved-region-controls[^}]*button:focus-visible/);
 assert.match(css,/prefers-reduced-motion:reduce/);
});
test('parent styles do not repaint inspector masks or override its dedicated controls',()=>{
 const css=readFileSync(new URL('../src/claim-test/saved-trial.css',import.meta.url),'utf8');
 assert.doesNotMatch(css,/\.saved-returned-plane rect|\.saved-captures h2/);
 assert.match(css,/\.saved-trial-page button:where\(:not\(\.model-input-instrument button\)\)/);
});
test('keyboard focus cannot lift the full-frame hit target above smaller recorded crops',()=>{
 const css=readFileSync(new URL('../src/claim-test/saved-trial.css',import.meta.url),'utf8');
 const focus=css.match(/\.saved-region-controls>button:focus-visible\{([^}]*)\}/)?.[1];
 assert.ok(focus);assert.match(focus,/outline:/);assert.doesNotMatch(focus,/z-index/);
});
test('unselected crop hover defeats the shared opaque fill while selected tint and keyboard outline remain',()=>{
 const shared=readFileSync(new URL('../src/demo-experience/evidence-table.css',import.meta.url),'utf8');
 const css=readFileSync(new URL('../src/claim-test/saved-trial.css',import.meta.url),'utf8');
 // The real ancestor hover is (0,3,1). The photo override must explicitly own
 // this property at (0,4,1), not merely change its border or shadow.
 assert.match(shared,/\.evidence-table button:hover:not\(:disabled\)\{[^}]*background:#e3e8df/);
 const override=css.match(/\.research-studio \.saved-region-controls>button:hover:not\(\[aria-pressed=true\]\)\{([^}]*)\}/)?.[1];
 assert.ok(override,'unselected photo hover needs its own higher-specificity transparent fill');
 assert.match(override,/(?:^|;)background:transparent(?:;|$)/);
 assert.doesNotMatch(override,/!important|opacity:|position:|z-index:|pointer-events:/);
 // Excluding pressed buttons keeps the existing ~4.7% tint in idle, hover and
 // focus states; the existing hover border/shadow and focus outline stay exact.
 assert.match(css,/\.research-studio \.saved-region-controls>button\[aria-pressed=true\]\{border:2px solid var\(--oxide\);background:#c9bae80c;box-shadow:0 0 0 1px #faf7edcc\}/);
 assert.match(css,/\.research-studio \.saved-region-controls>button:hover\{border-style:solid;box-shadow:0 0 0 2px #e1cef6\}/);
 assert.match(css,/\.research-studio \.saved-region-controls>button:focus-visible\{outline:3px solid #e1cef6;outline-offset:3px\}/);
});
