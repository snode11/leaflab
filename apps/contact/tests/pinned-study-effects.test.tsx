import test from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {TeachingScene,AdaptiveScene} from '../src/demo-experience/ResearchScenes';
import {TeachingCases,teachingCasePath,type TeachingCasesData} from '../src/demo-experience/TeachingCases';
import {OutcomeBoard} from '../src/demo-experience/OutcomeBoard';
import {BridgePage} from '../src/evidence/pages';
import {bridgeModel,bridgeSelectors,fixedModel,fixedSelectors,validateStudies} from '../src/evidence/data';
import {validateContactDetails} from '../src/evidence/tomato';
import {detailFixture} from './tomato-fixture';
import {FIXED_CLASSES} from '../src/walk/fixed-classes';

const root=new URL('../../../',import.meta.url);
function pinned(path:string){const bytes=readFileSync(new URL(path,root));return {raw:JSON.parse(bytes.toString()),source:{path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')}};}
function evidence(){const r=pinned('docs/finishing/2026-10-20/evidence-register.json'),b=pinned('outputs/final_demo/20261021/bridge-projection.json');return validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',live_inference:false,pooled_leaderboard:false,evidence_kind:'retained',source:r.source,register:r.raw,supplements:{flowers_adaptive_bridge:{...b.raw,source:b.source}}});}
const props=(query='',route='/flowers/phases/fixed')=>({route,query:new URLSearchParams(query),navigate:()=>{},onReceipt:()=>{},presentation:true});
const teaching=(query='')=>renderToStaticMarkup(createElement(TeachingScene,{...props(query),envelope:evidence()}));

function cases():TeachingCasesData{
 const base='outputs/preservation/flowers102_final_test_56274021_20261017/retained/';
 const c=pinned(base+'test/run/canonical.json'),l=pinned(base+'admission/run/scoring-labels.json');
 const labels=new Map<number,number>(l.raw.rows.map((r:any)=>[r.image_id,r.label]));
 const ids=c.raw.metrics.contrasts['B-A'].seeds[0].regression_ids.slice(0,25) as number[];
 return {schema:'leaflab_teaching_cases_v1',status:'complete',origin:'saved',live_inference:false,
  population:{id:'canonical',photographs:6149,seeds:[17,29,43],classes:102,paired_records:18447},
  selection:{contrast:'b-a',outcome:'regression',seed:'17',page:0},counts:{corrections:1182,regressions:417,net:765},total_selected:146,pages:6,page_size:25,
  records:ids.map(id=>({id:'b-a:17:'+id,image_id:id,seed:17,outcome:'regression',reference_class:labels.get(id)!,reference_name:FIXED_CLASSES.names[labels.get(id)!],reference_match:{baseline:true,candidate:false},image_status:'not_attached'})),sources:[c.source,l.source],limitations:['Saved final-test IDs only; photograph/wrong-class detail not attached.']};
}

test('Pinned Flowers exposes all four endpoint means before paired-comparison inspection',()=>{
 const html=teaching(),m=fixedModel(evidence(),fixedSelectors(new URLSearchParams()));
 assert.match(html,/data-achievement-effects/);
 assert.ok(html.indexOf('data-achievement-endpoints')<html.indexOf('data-achievement-effects'));
 assert.match(html,/shared axis -1 to 6 pp/);assert.match(html,/View teaching and pairing control/);
 const endpoints=html.match(/<section[^>]*data-achievement-endpoints[^>]*>/)?.[0];
 assert.ok(endpoints);assert.doesNotMatch(html,/<details[^>]*data-achievement-endpoints/);
 for(const arm of ['A','B','C','D'] as const){const mean=m.study.populations.canonical.arms[arm].macro_recall.mean*100;assert.ok(html.includes(mean.toFixed(4)+'%'));}
 assert.match(html,/98\.75%/);assert.match(html,/6,149/);assert.match(html,/conditional on three fitted seeds/);
 assert.equal((html.match(/class="primary"/g)||[]).length,1);
});

test('The single Claim Test next action is in the achievement header before the paired plot and lower statistics',()=>{
 const html=teaching(),header=html.match(/<div class="achievement-heading">[\s\S]*?<button class="primary"[^>]*>What did this gain cost individual cases[^<]*<\/button><\/div>/)?.[0];
 assert.ok(header,'The next action must be reachable with the instrument heading, not after the statistics');
 const action=html.indexOf('What did this gain cost individual cases');
 assert.ok(action<html.indexOf('data-achievement-effects'));
 assert.ok(action<html.indexOf('data-claim-recipe-depth'));
 assert.equal((html.match(/class="primary"/g)||[]).length,1);
 const css=readFileSync(new URL('../src/demo-experience/research-scenes.css',import.meta.url),'utf8');
 assert.match(css,/\.evidence-table \.pinned-achievement \.achievement-heading\s*\{[^}]*flex-wrap:wrap/);
 assert.match(css,/\.evidence-table \.pinned-achievement \.achievement-heading>\.primary\s*\{[^}]*min-height:44px[^}]*font-size:16px/);
});

test('Control panel axes reserve a real plot lane and label numbers without repeated units',()=>{
 const html=teaching('mode=control&contrast=c-d&scale=detail');
 const labels=[...html.matchAll(/<div class="ev-axis-labels" data-tick-units="false">([\s\S]*?)<\/div>/g)];
 assert.equal(labels.length,2,'Both the retained overview and magnifier need compact numeric tick labels');
 for(const label of labels){assert.doesNotMatch(label[1],/ pp/);for(const role of ['low','zero','high'])assert.ok(label[1].includes('data-axis-role="'+role+'"'));}
 assert.equal((html.match(/Difference in percentage points \(pp\)/g)||[]).length,2);
 assert.match(teaching(),/>-1 pp<\/span>/,'The default broad instrument retains its legacy tick units');
 const css=readFileSync(new URL('../src/demo-experience/research-scenes.css',import.meta.url),'utf8');
 const grid=css.match(/\.evidence-table \.pinned-control-layout \.et-contrast-chart \.ev-axis-grid,[^{]+\{([^}]+)\}/)?.[1];
 assert.ok(grid);assert.match(grid,/grid-template-columns:minmax\(0,1fr\) 124px/);
 assert.match(css,/\.pinned-control-layout \.ev-effect-label\s*\{[^}]*grid-column:1\/-1/);
 assert.match(css,/\.pinned-control-layout \.ev-axis-labels\s*\{[^}]*font-size:14px/);
});

test('Control magnifier retains a visible common overview, unchanged exact estimate and held caller',()=>{
 const caller='/flowers/phases/fixed?population=canonical&contrast=c-b&seed=mean&case_outcome=regression&case_seed=17&case_page=0&case_record=c-b%3A17%3A4';
 const html=renderToStaticMarkup(createElement(TeachingScene,{...props('mode=control&contrast=c-d&scale=detail'),depthReturnPath:caller,envelope:evidence()}));
 assert.match(html,/data-study-overview/);assert.match(html,/data-control-magnifier="c-d"/);
 assert.match(html,/shared axis -1 to 6 pp/);assert.match(html,/shared axis -0.5 to 0.5 pp/);
 assert.match(html,/Same C−D estimate · zoomed display −0\.50 to \+0\.50 pp/);
 assert.match(html,/\+0\.176404/);assert.match(html,/-0\.069206/);assert.match(html,/\+0\.419414/);
 assert.match(html,/not equivalence/);assert.ok(html.includes('#'+caller.replaceAll('&','&amp;')));
 assert.equal((html.match(/data-teaching-contrast=/g)||[]).length,4);
});

test('Case group, exact row and inspector repeat the same identity without substituting a photograph',()=>{
 const query='contrast=b-a&case_outcome=regression&case_seed=17&case_record=b-a%3A17%3A4';
 const html=renderToStaticMarkup(createElement(TeachingCases,{...props(query),contrast:'b-a',initialData:cases()}));
 assert.match(html,/data-case-trail/);assert.match(html,/Regressions · seed 17/);
 assert.match(html,/25 shown \/ 146 matching/);
 assert.ok((html.match(/data-evidence-identity="b-a:17:4"/g)||[]).length>=2);
 assert.match(html,/id="teaching-row-b-a:17:4"/);assert.match(html,/Test photograph not attached/);
 assert.match(html,/passion flower/);assert.match(html,/Export all matching rows/);
 assert.doesNotMatch(html,/<img|data:image|wrong class:|validation photograph:/i);
});

test('An excluded case remains an explicit identity with clear selection and no substituted active row',()=>{
 const query='contrast=b-a&case_outcome=regression&case_seed=17&case_record=b-a%3A29%3A999';
 const html=renderToStaticMarkup(createElement(TeachingCases,{...props(query),contrast:'b-a',initialData:cases()}));
 assert.match(html,/data-excluded-record="b-a:29:999"/);assert.match(html,/outside this page or filter/);
 assert.match(html,/Clear selection/);assert.doesNotMatch(html,/data-case-selected/);
 const next=teachingCasePath('/flowers/phases/fixed',new URLSearchParams(query),'b-a',{case_seed:'29',case_page:'0'});
 assert.equal(new URLSearchParams(next.split('?')[1]).get('case_record'),'b-a:29:999');
 const source=readFileSync(new URL('../src/demo-experience/TeachingCases.tsx',import.meta.url),'utf8');
 assert.doesNotMatch(source,/case_seed:e\.target\.value,case_page:'0',case_record:null/,'Seed filtering must not silently replace the held ID');
});

test('Historical group-to-row-to-case keeps the full record identity and all 138 source records',()=>{
 const detail=validateContactDetails(detailFixture()),row=detail.tomato.audit!.records.find(r=>r.alias==='T013')!;
 const query='seed=43&outcome=qwen-only&view=ledger&inspect=open&record='+encodeURIComponent(row.id);
 const html=renderToStaticMarkup(createElement(OutcomeBoard,{...props(query,'/tomato/chapters/application-comparison/outcomes'),details:detail,reviewData:null}));
 assert.match(html,/data-outcome-trail/);assert.ok((html.match(new RegExp('data-evidence-identity="'+row.id+'"','g'))||[]).length>=2);
 assert.match(html,/Qwen A43/);assert.match(html,/Original photograph not included/);
 assert.match(html,/Complete 138-row evidence/);assert.match(html,/selected of 138/);
 const excluded=renderToStaticMarkup(createElement(OutcomeBoard,{...props(query.replace('qwen-only','both-correct'),'/tomato/chapters/application-comparison/outcomes'),details:detail,reviewData:null}));
 assert.ok(excluded.includes('data-excluded-record="'+row.id+'"'));assert.match(excluded,/Clear selection/);
 assert.doesNotMatch(excluded,/<tr[^>]*aria-selected="true"/);
});

test('Each adaptive criterion has requirement, observation and consequence with the passing Additive subcheck intact',()=>{
 for(const gate of ['measurement','selection','recognition','cost']){
  const html=renderToStaticMarkup(createElement(AdaptiveScene,{...props('gate='+gate,'/flowers/phases/adaptive'),envelope:evidence()}));
  assert.match(html,/data-adaptive-reading=".+"/);assert.match(html,/<dt>Required<\/dt>/);assert.match(html,/<dt>Observed<\/dt>/);assert.match(html,/<dt>Consequence<\/dt>/);
  assert.equal((html.match(/data-adaptive-gate=/g)||[]).length,4);assert.match(html,/Overall benefit criteria not met/);
  if(gate==='selection'){assert.match(html,/data-selection-subcheck="additive"[^>]*data-passed="true"/);assert.match(html,/data-selection-subcheck="cubic"[^>]*data-passed="false"/);assert.match(html,/utility.*not accuracy/i);}
 }
});

test('Bridge families stay distinct and tickets count fits/endpoints rather than photographs or time',()=>{
 const e=evidence(),before=JSON.stringify(e);
 for(const [view,count,family] of [['primary',2,'97.5%'],['exploratory',7,'95%']] as const){
  const html=renderToStaticMarkup(createElement(BridgePage,{...props('view='+view,'/flowers/supplement'),envelope:e}));
  assert.ok(html.includes('data-inference-family="'+view+'"'));assert.ok(html.includes(count+' '+view+' contrasts · '+family+' intervals'));
  assert.equal((html.match(/data-fit-origin="new"/g)||[]).length,6);assert.equal((html.match(/data-fit-origin="reused"/g)||[]).length,12);
  assert.match(html,/Endpoint tickets, not time or independent photographs/);
  assert.match(html,/original adaptive failure unchanged|not a repair of the original adaptive/);
  assert.equal((html.match(/data-bridge-contrast=/g)||[]).length,9);
 }
 assert.equal(JSON.stringify(e),before);
});

test('Bridge rulers, tick anchors, zero and both primary rows share one affine plot lane',()=>{
 const envelope=evidence(),before=JSON.stringify(envelope);
 const attrs=(tag:string)=>Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(m=>[m[1],m[2]]));
 for(const view of ['primary','exploratory']){
  const query=new URLSearchParams('view='+view),model=bridgeModel(envelope,bridgeSelectors(query))!;
  const html=renderToStaticMarkup(createElement(BridgePage,{...props(query.toString(),'/flowers/supplement'),envelope}));
  const plot=html.match(/<section[^>]*aria-label="(?:Two primary contrasts · 97\.5% intervals|Exploratory 95% intervals)"[\s\S]*?<\/section>/)?.[0];
  assert.ok(plot);assert.match(plot,/data-shared-axis="true"/);
  const axis=plot.match(/<svg[^>]*class="ev-axis"[^>]*>[\s\S]*?<\/svg>/)?.[0];assert.ok(axis);
  assert.match(axis,/preserveAspectRatio="none"/);assert.match(plot,/data-axis-role="zero"/);
  const marks=[...axis.matchAll(/<line\s+[^>]+>/g)].map(m=>attrs(m[0]));
  const anchors=[...plot.matchAll(/data-axis-role="[^"]+"[^>]*style="[^"]*left:([^%;]+)%/g)].map(m=>Number(m[1])/100);
  assert.equal(anchors.length,marks.length-1);
  const rowSvgs=[...plot.matchAll(/<svg[^>]*aria-hidden="true"[^>]*>[\s\S]*?<\/svg>/g)].map(m=>m[0]);
  assert.equal(rowSvgs.length,model.rows.length);assert.equal(rowSvgs.length,view==='primary'?2:7);
  for(const width of [137.25,246.5,737.844,1200.875]){
   marks.slice(1).forEach((tick,index)=>assert.ok(Math.abs(Number(tick.x1)*width/610-anchors[index]*width)<1e-8));
   model.rows.forEach((row,index)=>{
    const svg=rowSvgs[index];assert.match(svg,/preserveAspectRatio="none"/);
    const point=attrs(svg.match(/<circle[^>]*>/)![0]),zero=attrs(svg.match(/<line[^>]*class="ev-zero"[^>]*>/)![0]),interval=attrs(svg.match(/<line[^>]*class="ev-ci"[^>]*>/)![0]);
    const expected=(value:number)=>(44+(value-model.domain[0])/(model.domain[1]-model.domain[0])*520)*width/610;
    for(const [actual,value] of [[Number(point.cx),row.point],[Number(zero.x1),0],[Number(interval.x1),Math.max(model.domain[0],row.low)],[Number(interval.x2),Math.min(model.domain[1],row.high)]])assert.ok(Math.abs(actual*width/610-expected(value))<1e-8);
    for(const value of [row.point,row.low,row.high])assert.ok(plot.includes(String(value)),'Exact source value must remain available');
   });
  }
 }
 assert.equal(JSON.stringify(envelope),before);
 const css=readFileSync(new URL('../src/demo-experience/research-scenes.css',import.meta.url),'utf8');
 assert.match(css,/\.pinned-study-bridge \[data-shared-axis\] \.ev-axis-labels\s*\{[^}]*position:relative[^}]*display:block[^}]*padding:0/);
 assert.match(css,/\.pinned-study-bridge \[data-shared-axis\] \.ev-axis[^{}]*\{[^}]*width:100%[^}]*padding:0[^}]*border:0/);
 assert.match(css,/\.pinned-study-bridge \[data-shared-axis\] \.ev-axis-grid,[^{]+\.ev-effect-row\s*\{[^}]*grid-template-columns:140px minmax\(0,1fr\) 220px/);
 assert.match(css,/@container bridge-plot \(max-width:620px\)/);
 const narrow=css.slice(css.indexOf('@container bridge-plot (max-width:620px)'));
 assert.match(narrow,/\.ev-axis-grid>span:last-child\s*\{display:none\}/,'Narrow placeholder hiding must outrank the wide last-child display rule');
});

test('The aligned Bridge NLL instrument remains log loss, never percentage points',()=>{
 const envelope=evidence(),query='view=exploratory&metric=nll&contrast=rel-vm';
 const html=renderToStaticMarkup(createElement(BridgePage,{...props(query,'/flowers/supplement'),envelope}));
 const plot=html.match(/<section[^>]*aria-label="Exploratory 95% · REL − VM NLL"[\s\S]*?<\/section>/)?.[0];assert.ok(plot);
 assert.match(plot,/NLL · lower is better/);assert.match(plot,/Difference in NLL/);
 assert.match(plot,/data-shared-axis="true"/);assert.match(plot,/data-tick-units="false"/);
 assert.doesNotMatch(plot,/percentage points|Percentage points| pp/);
 assert.equal((plot.match(/class="ev-effect-row/g)||[]).length,1);
 const model=bridgeModel(envelope,bridgeSelectors(new URLSearchParams(query)))!;assert.equal(model.unit,'NLL');
 for(const value of [model.rows[0].point,model.rows[0].low,model.rows[0].high])assert.ok(plot.includes(String(value)));
});

test('Pinned scene styles provide real narrow side-panel reflow and reduced-motion equivalent content',()=>{
 const css=readFileSync(new URL('../src/demo-experience/research-scenes.css',import.meta.url),'utf8');
 assert.match(css,/\.pinned-control-layout/);assert.match(css,/\.pinned-control-magnifier/);assert.match(css,/\.study-evidence-trail/);
 assert.match(css,/300ms|0\.3s/);assert.match(css,/120ms|0\.12s/);assert.match(css,/prefers-reduced-motion/);
 const sources=['ResearchScenes.tsx','TeachingAchievement.tsx','TeachingCases.tsx','OutcomeBoard.tsx'].map(p=>readFileSync(new URL('../src/demo-experience/'+p,import.meta.url),'utf8')).join('\n');
 assert.doesNotMatch(sources,/session\.(?:run|recover)\(|method:\s*['"]POST['"]/);
});

test('Exact selected rows use the shared linked-emphasis hook, not a new animation or request owner',()=>{
 for(const file of ['TeachingCases.tsx','OutcomeBoard.tsx']){
  const source=readFileSync(new URL('../src/demo-experience/'+file,import.meta.url),'utf8');
  assert.match(source,/useBoundVisual<HTMLTableRowElement>/,file+' must emphasize the actual selected row');
  assert.match(source,/ref=\{selected\?\.id===(row|record)\.id\?rowRef:undefined\}/);
  const start=source.indexOf('export function '+file.replace('.tsx',''));assert.ok(start>=0);
  // The pre-existing export helper may schedule URL revocation; it is not motion.
  assert.doesNotMatch(source.slice(start),/setTimeout|requestAnimationFrame|\.animate\(/,'Shared helper owns visual cancellation and reduced motion');
 }
});
