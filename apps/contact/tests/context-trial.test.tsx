import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import * as data from '../src/context-trial';
import {ContextTrialEntry,ContextTrialPage,ContextTrialView,ContextTrialUnavailable} from '../src/ContextTrial';
import {resolveRoute,pageTitle,connectStudioHistory} from '../src/navigation';
import {studioSections} from '../src/studio/structure';
import {LiveSession} from '../src/live';

const labels=['early_blight','late_blight','leaf_mold'],names=['Early blight','Late blight','Leaf mold'];
function fixture():any{
 const cases=Array.from({length:12},(_,index)=>{
  const id=String(index+1).padStart(2,'0'),cls=Math.floor(index/4),vector=(peak:number)=>labels.map((_,i)=>i===cls?peak:(1-peak)/2);
  return {id,image_id:'synthetic-photo-'+id,label_id:labels[cls],display_name:names[cls],group_id:'synthetic-group-'+id,split:'train',conditions:Object.fromEntries(['original','light','dark'].map((condition,j)=>[condition,{image_url:'/api/context-trial/images/'+id+'/'+condition+'.png',predicted_label:labels[cls],probabilities:vector(index===4&&j===2?.62:.8),input_sha256:String(j+1).repeat(64)}]))};
 });
 return {schema:'leaflab_context_demo_v1',status:'complete',origin:'saved',live_inference:false,default_case_id:'05',classes:labels.map((id,i)=>({id,display_name:names[i]})),conditions:[{id:'original',label:'Original',background_rgb:null},{id:'light',label:'Light gray',background_rgb:[128,128,128]},{id:'dark',label:'Dark gray',background_rgb:[32,32,32]}],cases,
  summary:{photos:12,model_calls:36,elapsed_seconds:10.512032249942422,correct_by_condition:{original:12,light:12,dark:12},label_flips:0},
  model:{id:'tomato_compact:cross_source:20260926',checkpoint_sha256:'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad',source_sha256:'100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f',preprocessing_id:'leaf_cross_source_ten224_v1',class_map_sha256:'9863dd79de64b332b7791d192f6fec5c644fb6dbeba06c8d1476b7b2b2c4f749',arm:'cross_source',primary_seed:20260926,checkpoint_receipt_sha256:'c81c32c284dbcba3999aa82e55f816cf9adf8103ca0489ab7d7a49f98da91f7b',selection_sha256:'75e573d1d69b7f04109823abc720775e16492b517b111e073da081a2ba364c08'},
  source:{result_path:'outputs/context_trial/20261023/run12',cohort_sha256:'a'.repeat(64),outlines_sha256:'b'.repeat(64),scores_sha256:'c'.repeat(64),summary_sha256:'d'.repeat(64)},
  limitations:['Previously exposed public development photographs.','Approximate manually traced regions, not expert segmentation.','Uncalibrated scores; no independent field accuracy or new training.'],exports:{csv:'/api/context-trial/export?format=csv',json:'/api/context-trial/export?format=json'}};
}
const props=(query='case=05&background=dark')=>({route:'/tomato/context-trial',query:new URLSearchParams(query),navigate(){},onReceipt(){},tomatoLiveReturnPath:'/tomato/live/jobs/'+'9'.repeat(32)});

test('context source validates all twelve cases, exact model and original vectors without mutation',()=>{
 const raw=fixture(),before=JSON.stringify(raw),value=data.requireContextTrial(raw);
 assert.equal(value.cases.length,12);assert.equal(value.default_case_id,'05');assert.equal(value.model.preprocessing_id,'leaf_cross_source_ten224_v1');assert.equal(JSON.stringify(raw),before);
});
for(const [name,mutate] of [
 ['live origin',(v:any)=>{v.origin='live';}],['inference flag',(v:any)=>{v.live_inference=true;}],['missing case',(v:any)=>{v.cases.pop();}],['duplicate case',(v:any)=>{v.cases[1].id='01';}],['class order',(v:any)=>{v.classes.reverse();}],['condition order',(v:any)=>{v.conditions.reverse();}],['background RGB',(v:any)=>{v.conditions[1].background_rgb=[255,255,255];}],['external image',(v:any)=>{v.cases[0].conditions.dark.image_url='https://example.test/image.png';}],['wrong image binding',(v:any)=>{v.cases[0].conditions.dark.image_url='/api/context-trial/images/02/dark.png';}],['nonfinite score',(v:any)=>{v.cases[0].conditions.dark.probabilities[0]=NaN;}],['wrong score sum',(v:any)=>{v.cases[0].conditions.dark.probabilities=[.4,.4,.4];}],['prediction mismatch',(v:any)=>{v.cases[0].conditions.dark.predicted_label='late_blight';}],['unknown reference',(v:any)=>{v.cases[0].label_id='healthy';}],['invalid hash',(v:any)=>{v.source.scores_sha256='bad';}],['model mismatch',(v:any)=>{v.model.checkpoint_sha256='f'.repeat(64);}],['summary mismatch',(v:any)=>{v.summary.correct_by_condition.dark=11;}],['export path',(v:any)=>{v.exports.json='/api/demo/jobs';}],['empty group',(v:any)=>{v.cases[0].group_id='';}]
] as const)test('context source refuses '+name,()=>{const raw=fixture();mutate(raw);assert.throws(()=>data.requireContextTrial(raw),/Context Trial.*unavailable/);});

test('context loader makes only a same-origin GET and refuses unavailable or malformed records',async()=>{
 const calls:any[]=[],fetcher=async(path:any,init:any)=>{calls.push([path,init]);return {ok:true,text:async()=>JSON.stringify(fixture())} as Response;};
 assert.equal((await data.loadContextTrial(fetcher as typeof fetch)).cases.length,12);assert.equal(calls.length,1);assert.equal(calls[0][0],'/api/context-trial');assert.equal(calls[0][1].method,'GET');assert.equal(calls[0][1].credentials,'same-origin');assert.equal(calls[0][1].body,undefined);
 for(const response of [{ok:false,text:async()=>''},{ok:true,text:async()=>'{broken'},{ok:true,text:async()=>JSON.stringify({})}])await assert.rejects(data.loadContextTrial((async()=>response as Response) as typeof fetch),/Context Trial.*unavailable/);
});
test('context selection and deltas retain the unmodified original baseline through every background',()=>{
 const value=data.requireContextTrial(fixture()),before=JSON.stringify(value);
 for(const background of ['original','light','dark'] as const){
  const selection=data.contextTrialSelection(new URLSearchParams('case=05&background='+background)),rows=data.contextTrialRows(value,selection);
  assert.equal(rows[1].original,.8);assert.equal(rows[1].value,background==='dark'?.62:.8);assert.ok(Math.abs(rows[1].deltaPP-(background==='dark'?-18:0))<1e-10);
  assert.equal(data.contextTrialPath(selection.caseId,background),'/tomato/context-trial?case=05&background='+background);
 }
 assert.equal(JSON.stringify(value),before);
});
test('context route is canonical, selection-bounded, titled and scoped to Tomato',()=>{
 const route=resolveRoute('/tomato/context-trial?case=12&background=light&task=flowers&image_url=bad');
 assert.equal(route.kind,'context-trial');assert.equal(route.scope,'tomato');assert.equal(route.path,'/tomato/context-trial?case=12&background=light');assert.match(pageTitle(route.route),/Context Trial/);
 assert.equal(resolveRoute('/tomato/context-trial').path,'/tomato/context-trial?case=05&background=original');
 assert.equal(resolveRoute('/tomato/context-trial?case=13&background=purple').path,'/tomato/context-trial?case=05&background=original');
 assert.equal(resolveRoute('/flowers/context-trial').kind,'unavailable');
});
test('context view displays selected scored pixels, ghost baseline, exact deltas and saved limits',()=>{
 const value=data.requireContextTrial(fixture()),page=html(<ContextTrialView {...props()} value={value}/>);
 for(const text of ['Context Trial','Saved recorded results','No new inference','Original','Light gray','Dark gray','Original baseline','-18.0000 pp','approximate','uncalibrated','12/12','0 label changes','synthetic-group-05','Previously exposed','Back to Tomato','Exact scores and source'])assert.ok(page.includes(text),text);
 assert.match(page,/src="\/api\/context-trial\/images\/05\/dark.png"/);assert.equal((page.match(/data-context-score=/g)||[]).length,3);assert.equal((page.match(/class="context-baseline"/g)||[]).length,3);assert.equal((page.match(/<option /g)||[]).length,12);assert.match(page,/aria-pressed="true">Dark gray/);assert.match(page,/format=csv/);assert.match(page,/format=json/);
 assert.doesNotMatch(page,/data:image|data_base64|Run specialist|Submit/);
});
test('context view switches all twelve identities and backgrounds without fabricated or live images',()=>{
 const value=data.requireContextTrial(fixture());
 for(const item of value.cases)for(const background of ['original','light','dark']){
  const page=html(<ContextTrialView {...props('case='+item.id+'&background='+background)} value={value}/>);
  assert.ok(page.includes('/api/context-trial/images/'+item.id+'/'+background+'.png'));assert.ok(page.includes(item.image_id));assert.ok(page.includes(item.group_id));
 }
});
test('context unavailable composition has retry and no image, score or substitute answer',()=>{
 const page=html(<ContextTrialUnavailable retry={()=>{}}/>);assert.match(page,/Context Trial.*unavailable/);assert.match(page,/Retry saved source/);assert.doesNotMatch(page,/<img|data-context-score|12\/12|class="context-baseline"/);
});
test('context loading render and all projections leave existing native input/result objects untouched',()=>{
 let calls=0;const session=new LiveSession(async()=>{calls++;throw Error('No native API');}),image:any={sha256:'1'.repeat(64),encoded:'private-held-by-session-only'},result:any={unchanged:true};session.snapshot={...session.snapshot,image,pending:{tomato:image},attempts:[{command:'2'.repeat(32),task:'tomato',sha256:image.sha256,phase:'completed',submitted:1,image,result}]};const before=session.snapshot;
 const page=html(<ContextTrialPage {...props()}/>);assert.match(page,/Checking saved Context Trial/);html(<ContextTrialView {...props()} value={data.requireContextTrial(fixture())}/>);assert.equal(session.snapshot,before);assert.equal(session.snapshot.image,image);assert.equal(session.snapshot.attempts[0].result,result);assert.equal(calls,0);
 const source=readFileSync(new URL('../src/ContextTrial.tsx',import.meta.url),'utf8');assert.doesNotMatch(source,/LiveSession|session\.(?:submit|select|recover|setTask)|method:['"]POST|data_base64/);
});
test('context trial remains reachable through opening study context, overview and Tomato tools',()=>{
 const entry=html(<ContextTrialEntry navigate={()=>{}}/>);assert.match(entry,/Open Context Trial/);assert.match(entry,/\/tomato\/context-trial/);
 assert.match(readFileSync(new URL('../src/studies/StudyPages.tsx',import.meta.url),'utf8'),/<ContextTrialEntry /);
 assert.match(readFileSync(new URL('../src/LivePages.tsx',import.meta.url),'utf8'),/<TomatoOpening /);
 assert.match(readFileSync(new URL('../src/TomatoReview.tsx',import.meta.url),'utf8'),/navigate\('\/tomato\/context-trial\?case=05&background=original'\)/);
 assert.ok(studioSections('tomato').some(row=>row.path==='/tomato/context-trial'));
 const app=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');assert.match(app,/kind==='context-trial'.*<ContextTrialPage/);assert.equal((app.match(/new LiveSession\(/g)||[]).length,1);
});
test('context query is restored by actual history Back without a new native attempt',()=>{
 const original='/tomato/context-trial?case=07&background=dark',listeners=new Map<string,Set<()=>void>>(),entries:any[]=[{state:null,url:'/demo#'+original}];let index=0,current:any={path:original,frames:[],callers:{flowersTeaching:'/flowers/phases/fixed',adaptiveTeaching:'/flowers/phases/fixed',bridgeAdaptive:'/flowers/phases/adaptive',depthActive:false}};
 const host:any={location:{pathname:'/demo',search:'',get hash(){return entries[index].url.slice(entries[index].url.indexOf('#'));}},history:{scrollRestoration:'auto',get state(){return entries[index].state;},replaceState(state:any,_:string,url:string){entries[index]={state:structuredClone(state),url};},pushState(state:any,_:string,url:string){entries.push({state:structuredClone(state),url});index++;}},addEventListener(name:string,fn:()=>void){if(!listeners.has(name))listeners.set(name,new Set());listeners.get(name)!.add(fn);},removeEventListener(name:string,fn:()=>void){listeners.get(name)?.delete(fn);}};
 const history=connectStudioHistory(()=>current,next=>{current=next;},host);history.push({...current,path:'/research?task=tomato'});index--;for(const name of ['popstate','hashchange'])for(const fn of listeners.get(name)||[])fn();assert.equal(current.path,original);history.dispose();
});
test('context style is scoped, responsive and imported only at the application entry',()=>{
 const css=readFileSync(new URL('../src/context-trial.css',import.meta.url),'utf8');assert.match(css,/\.context-trial-page/);assert.match(css,/context-baseline/);assert.match(css,/@media/);assert.doesNotMatch(css,/overflow-x:\s*(?:hidden|clip)/);
 assert.match(readFileSync(new URL('../src/main.tsx',import.meta.url),'utf8'),/import '\.\/context-trial\.css'/);
 const selected=css.match(/\.evidence-walk \.context-backgrounds button\[aria-pressed=true\]:hover,\s*\.evidence-walk \.context-backgrounds button\[aria-pressed=true\]:focus-visible\{([^}]+)\}/)?.[1]||'';
 assert.match(selected,/background:var\(--ink\)/);assert.match(selected,/color:var\(--paper-bright\)/);
 assert.match(css,/\.evidence-walk \.context-backgrounds button\[aria-pressed=true\]:focus-visible\{[^}]*outline:3px solid/);
});
test('context desktop composition budgets the first fold for controls, photograph and all three scores',()=>{
 const page=html(<ContextTrialView {...props()} value={data.requireContextTrial(fixture())}/>),heading=page.match(/<h1[^>]*>([\s\S]*?)<\/h1>/)?.[1]||'';
 assert.doesNotMatch(heading,/<br\s*\/?\s*>/,'desktop title must not force a second line');assert.match(page,/class="context-controls"/);
 const css=readFileSync(new URL('../src/context-trial.css',import.meta.url),'utf8'),desktop=css.match(/@media\(min-width:761px\)\{([\s\S]*?)\n\}/)?.[1]||'';
 assert.match(desktop,/\.context-heading\{[^}]*display:grid/);assert.match(desktop,/\.context-controls\{[^}]*display:grid/);
 assert.match(desktop,/\.context-image-field\{[^}]*height:clamp\(280px,40dvh,360px\)/);
 assert.match(desktop,/\.context-scores li\{[^}]*padding:8px 0/);assert.match(css,/\.context-trial-page button\{min-height:44px\}/);
 assert.equal((page.match(/data-context-score=/g)||[]).length,3);assert.match(css,/@media\(max-width:760px\)/);
});
test('context comparison tells the audience what to notice without treating stable labels as field reliability',()=>{
 const original=html(<ContextTrialView {...props('case=05&background=original')} value={data.requireContextTrial(fixture())}/>);
 for(const text of ['What to notice','dashed original baseline','same outlined RGB','What this changes','not independent reliability','Continue to the 138-photo comparison'])assert.ok(original.includes(text),text);
 assert.match(original,/0 label changes/);assert.match(original,/12\/12/);
});
test('context selected-background explanation joins the saved label to its actual raw-score change',()=>{
 const value=data.requireContextTrial(fixture()),before=JSON.stringify(value),dark=html(<ContextTrialView {...props()} value={value}/>);
 assert.match(dark,/saved label stayed the same/);assert.match(dark,/-18\.0000 pp/);assert.match(dark,/A moved score is not a new diagnosis/);assert.equal(JSON.stringify(value),before);
});
