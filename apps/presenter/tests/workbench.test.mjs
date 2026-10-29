import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

async function api(){
 const file=new URL('../workbench.mjs',import.meta.url);
 assert.ok(fs.existsSync(file),'The unified workbench controller is missing');
 return import(file);
}
test('one workbench exposes all retained task tools with Tomato opening first',async()=>{
 const {WorkbenchNavigation,WORKBENCH_TOOLS}=await api();
 const nav=new WorkbenchNavigation();
 assert.equal(nav.current.id,'crop');assert.equal(nav.workspace,'tomato');
 for(const id of ['crop','surroundings','microscope','tomato-outcomes','public-check','compare','branches','class-map','teaching','fixed','adaptive','bridge','atlas','method','cases'])assert.ok(WORKBENCH_TOOLS.some(tool=>tool.id===id),id);
 assert.equal(WORKBENCH_TOOLS.find(tool=>tool.id==='microscope').path,'/tomato/light-table?tool=microscope');
});
test('evidence detours restore the exact originating image tool, not a new candidate',async()=>{
 const {WorkbenchNavigation}=await api();const nav=new WorkbenchNavigation();
 nav.select('branches');nav.select('class-map');nav.open('/flowers/phases/adaptive');
 assert.equal(nav.current.kind,'evidence');assert.equal(nav.returnToImage().id,'branches');
 nav.select('surroundings');nav.select('crop');nav.select('atlas');
 assert.equal(nav.returnToImage().id,'crop');
});
test('each workspace remembers its last tool and separate evidence routing cannot issue commands',async()=>{
 const {WorkbenchNavigation}=await api();const nav=new WorkbenchNavigation();
 nav.select('surroundings');nav.select('class-map');
 assert.equal(nav.switchWorkspace('tomato').id,'surroundings');
 assert.equal(nav.switchWorkspace('flowers').id,'class-map');
 assert.equal(nav.open('/flowers/live'),false);assert.equal(nav.current.id,'class-map');
 assert.equal(nav.open('/api/demo/flower-guide'),false);
 assert.throws(()=>nav.select('unknown'));
});
test('study selectors survive switching to another tool and back',async()=>{
 const {WorkbenchNavigation}=await api();const nav=new WorkbenchNavigation();
 nav.open('/flowers/phases/fixed?contrast=c-d&seed=43');nav.select('surroundings');
 assert.equal(nav.select('fixed').path,'/flowers/phases/fixed?contrast=c-d&seed=43');
 nav.open('/tomato/chapters/application-comparison/outcomes?outcome=both-wrong');nav.select('compare');
 assert.equal(nav.select('tomato-outcomes').path,'/tomato/chapters/application-comparison/outcomes?outcome=both-wrong');
});
test('only known same-product evidence paths are admitted; Flowers light table keeps Flowers scope',async()=>{
 const {evidenceRoute,evidenceScope}=await api();
 for(const path of ['/tomato/light-table?tool=surroundings','/tomato/light-table?tool=flowers','/flowers/phases/fixed?contrast=b-a','/tomato/public-check','/research','/flowers/records/catalog%3Afixed','/flowers/method'])assert.equal(evidenceRoute(path),path,path);
 for(const path of ['//host/path','/\\evil','https://evil','/flowers/live','/tomato/challenge','/tomato/guide','/api/token','/flowers/../live','/research#token=x','/research?token=x','/tomato/light-table?tool=unknown'])assert.equal(evidenceRoute(path),null,path);
 assert.equal(evidenceScope('/tomato/light-table?tool=flowers'),'flowers');
 assert.equal(evidenceScope('/tomato/light-table?tool=surroundings'),'tomato');
});
test('frame events require the exact frame, exact origin and known read-only message',async()=>{
 const {acceptEvidenceMessage}=await api();const frame={};const origin='http://127.0.0.1:12345';
 const event={source:frame,origin,data:{type:'leaflab:evidence-route',path:'/flowers/phases/fixed'}};
 assert.deepEqual(acceptEvidenceMessage(event,frame,origin),event.data);
 assert.equal(acceptEvidenceMessage({...event,source:{}},frame,origin),null);
 assert.equal(acceptEvidenceMessage({...event,origin:'https://evil'},frame,origin),null);
 assert.equal(acceptEvidenceMessage({...event,data:{type:'leaflab:evidence-navigate',path:'/research'}},frame,origin),null);
 assert.equal(acceptEvidenceMessage({...event,data:{type:'leaflab:evidence-route',path:'/flowers/live'}},frame,origin),null);
});
test('saved-route acknowledgement admits added defaults without accepting a stale filter',async()=>{
 const {sameEvidenceDestination}=await api();
 assert.equal(typeof sameEvidenceDestination,'function');
 assert.equal(sameEvidenceDestination('/tomato/chapters/application-comparison/outcomes','/tomato/chapters/application-comparison/outcomes?outcome=all'),true);
 assert.equal(sameEvidenceDestination('/flowers/method','/flowers/method?layer=training&context=fixed&arm=b'),true);
 assert.equal(sameEvidenceDestination('/flowers/phases/fixed?contrast=b-a&seed=17','/flowers/phases/fixed?seed=17&contrast=b-a'),true);
 assert.equal(sameEvidenceDestination('/flowers/phases/fixed?contrast=b-a','/flowers/phases/fixed?contrast=c-d'),false);
 assert.equal(sameEvidenceDestination('/research','/flowers/live'),false);
});
test('workbench markup names tools and saved evidence without changing any model result',async()=>{
 const {WorkbenchNavigation,renderWorkbenchTabs,renderWorkbenchTools}=await api();const nav=new WorkbenchNavigation();
 const tabs=renderWorkbenchTabs(nav);assert.equal((tabs.match(/role="tab"/g)||[]).length,3);
 assert.match(tabs,/Tomato/);assert.match(tabs,/Flowers/);assert.match(tabs,/Research/);
 assert.match(renderWorkbenchTools(nav),/Background/);nav.select('compare');
 assert.match(renderWorkbenchTools(nav),/Pull apart/);assert.match(renderWorkbenchTools(nav),/All 102 classes/);
 nav.select('atlas');assert.match(renderWorkbenchTools(nav),/Control &amp; follow-ups/);assert.match(renderWorkbenchTools(nav),/data-value="negative"/);
});
test('the evidence frame stays outside the replaced presenter root and starts with no remote navigation',async()=>{
 const html=fs.readFileSync(new URL('../index.html',import.meta.url),'utf8');
 assert.match(html,/id="evidence-workspace"/);
 assert.match(html,/id="evidence-frame"[^>]*title=/);
 assert.doesNotMatch(html,/<iframe[^>]+src="https?:/);
 assert.ok(html.indexOf('id="evidence-workspace"')>html.indexOf('Opening the image workbench'));
});
