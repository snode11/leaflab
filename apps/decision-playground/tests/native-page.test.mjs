import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const model=()=>import('../demo-model.mjs');
const hash='a'.repeat(64),upload={task:'flowers',caseId:'upload-example',sourceHash:hash,verified:true,locked:false,tool:'paint'};

test('primary destinations are real fixed local pages, not embedded applications',async()=>{
 const {pageURL}=await model();assert.equal(typeof pageURL,'function');
 assert.equal(pageURL('tomato'),'/demo-presenter/#tomato');assert.equal(pageURL('branches'),'/demo-presenter/#branches');
 assert.equal(pageURL('lab','reel'),'/workshop#reel');assert.equal(pageURL('mixer'),'/demo-mixer.html#mixer');
 assert.throws(()=>pageURL('https://elsewhere'));assert.throws(()=>pageURL('lab','run'));
 const html=readFileSync(new URL('../demo.html',import.meta.url),'utf8');assert.doesNotMatch(html,/<iframe\b/);
});
test('page memory preserves exact library/upload source and tool independently from Tomato',async()=>{
 const {readPageMemory,rememberPage,pageRequest}=await model();assert.equal(typeof readPageMemory,'function');
 let memory=readPageMemory(null);memory=rememberPage(memory,'lab','lab',upload);
 memory=rememberPage(memory,'story','tomato',{task:'tomato',caseId:'T013',view:2,locked:false});
 const request=pageRequest(memory,'lab',{task:'tomato',caseId:'T013',locked:false});
 assert.equal(request.caseId,'upload-example');assert.equal(request.sourceHash,hash);assert.equal(request.tool,'paint');
 assert.equal(pageRequest(memory,'tomato',upload).view,2);assert.equal(memory.last.flowers,'lab');
 assert.equal(JSON.parse(JSON.stringify(memory)).lab.caseId,'upload-example');
});
test('saved views require compatible sources and never borrow results without an explicit choice',async()=>{
 const {readPageMemory,pageRequest}=await model();assert.equal(typeof pageRequest,'function');const memory=readPageMemory(null);
 assert.throws(()=>pageRequest(memory,'branches',upload),e=>e.code==='saved-source-required');
 assert.equal(pageRequest(memory,'branches',upload,{savedExample:true}).caseId,'flowers-74');
 const selected={...upload,caseId:'flowers-4'};const request=pageRequest(memory,'lab',selected);assert.equal(request.caseId,'flowers-4');assert.equal(request.sourceHash,hash);
 assert.throws(()=>pageRequest(memory,'tomato',{...upload,locked:true}),/request|recover|Finish/i);
});
test('whole-study detour accepts any current photo and returns to its exact workshop source',async()=>{
 const {readPageMemory,rememberPage,pageRequest}=await model();
 let memory=rememberPage(readPageMemory(null),'lab','lab',upload);
 const request=pageRequest(memory,'study',upload);
 assert.equal(request.scene,'study');
 assert.equal(request.caseId,'flowers-74','Aggregate renderer uses its own retained context, never the uploaded photo');
 assert.equal(request.sourceHash,undefined,'Never borrow the upload hash for a retained example');
 const aggregate={task:'flowers',scene:'study',caseId:'flowers-74',sourceHash:'b'.repeat(64),verified:true,locked:false};
 memory=rememberPage(memory,'story','study',aggregate);
 const back=pageRequest(memory,'lab',aggregate);
 assert.equal(back.caseId,upload.caseId);assert.equal(back.sourceHash,upload.sourceHash);assert.equal(back.tool,'paint');
 const anatomy=pageRequest(memory,'anatomy',aggregate);
 assert.equal(anatomy.caseId,upload.caseId);assert.equal(anatomy.sourceHash,upload.sourceHash);assert.equal(anatomy.tool,'compare');
 assert.throws(()=>pageRequest(memory,'branches',upload),e=>e.code==='saved-source-required','Per-image saved evidence remains guarded');
 assert.throws(()=>pageRequest(memory,'study',{...upload,locked:true}),/request|recover|Finish/i);
});
test('corrupt navigation state cannot install a URL, unsupported view or invented native action',async()=>{
 const {readPageMemory,pageRequest}=await model();assert.equal(typeof readPageMemory,'function');
 for(const raw of ['{bad',JSON.stringify({schema:'wrong',last:{flowers:'https://elsewhere'}})])assert.equal(readPageMemory(raw).last.flowers,'lab');
 const memory=readPageMemory(JSON.stringify({schema:'leaflab.native-pages.v1',last:{flowers:'run'},lab:{...upload,tool:'run'},handoff:{scene:'run',url:'https://elsewhere'}}));
 assert.equal(memory.last.flowers,'lab');assert.equal(memory.lab,null);assert.equal(memory.handoff,null);
 assert.equal(pageRequest(memory,'lab',{task:'tomato',locked:false}).tool,'bench');
});

function panelFixture(){
 const attrs=new Map(),events=[];const root={tagName:'SECTION',id:'paint-lab',dataset:{labPanel:'paint'},hidden:true,
 setAttribute(k,v){attrs.set(k,v);},removeAttribute(k){attrs.delete(k);},hasAttribute:k=>attrs.has(k),
 dispatchEvent:e=>events.push(e.type),scrollIntoView(){},focus(){this.focused=true;},getAttribute:k=>attrs.get(k)};
 const doc={body:{dataset:{}},querySelectorAll:s=>s==='[data-lab-panel]'?[root]:[],querySelector:s=>s==='main'?{append(node){node.parentElement=this;}}:null};
 return {root,doc,events,attrs};
}
test('principal tools are page sections with no modal/top-layer lifecycle or duplicate close event',async()=>{
 const {initializeToolPanels}=await import('../workshop-navigation.mjs');assert.equal(typeof initializeToolPanels,'function');
 const f=panelFixture();initializeToolPanels(f.doc);assert.equal(f.root.open,false);f.root.showModal();
 assert.equal(f.root.open,true);assert.equal(f.root.hidden,false);assert.equal(f.root.getAttribute('role'),'region');assert.equal(f.root.getAttribute('aria-modal'),undefined);
 assert.equal(f.root.getAttribute('tabindex'),'-1');assert.equal(f.root.focused,true);
 assert.equal(f.doc.body.dataset.labTool,'paint');f.root.close();f.root.close();assert.equal(f.root.hidden,true);assert.deepEqual(f.events,['close']);
 const html=readFileSync(new URL('../workshop.html',import.meta.url),'utf8');
 for(const id of ['paint-lab','tile-lab','response-reel','experiment-lab'])assert.match(html,new RegExp(`<section[^>]*id="${id}"[^>]*data-lab-panel`));
 assert.match(html,/<dialog id="inspection"/,'Optional inspectors remain distinct from principal tools');
 const css=readFileSync(new URL('../demo.css',import.meta.url),'utf8');assert.match(css,/\.xlab-header \[data-action=close\]/,'Nested experiment heading actions are not direct header children');
 assert.match(css,/#paint-lab\[data-measured=true\]>\.paint-footer\{grid-row:5\}/,'Removing the internal navigation must not let the footer auto-place above the images');
 assert.match(css,/\[data-lab-panel\]\{[^}]*scroll-margin-top:72px/,'The document already budgets the sticky header; the panel adds only its tool strip');
});
