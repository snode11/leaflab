import test from 'node:test';
import assert from 'node:assert/strict';
import {Children,createElement,isValidElement,type ReactNode} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {validateSavedTomatoTrials} from '../src/claim-test/saved-trials';

const api=await import('../src/light-table/DecisionMicroscope');
const math=await import('../src/light-table/microscope-model');
// Reconstruct the existing GET projection in memory, never a new image/result file.
const raw=JSON.parse(readFileSync(new URL('../../../outputs/experiment_studio/20261024/native-session.raw.json',import.meta.url),'utf8'));
const cases=['E01','E02'].map(id=>{
 const source=raw.sources.find((row:any)=>row.caseId===id),attempts=raw.attempts.filter((row:any)=>row.sourceKey===source.key).map((row:any)=>({command:row.command,kind:row.kind,region:row.region,...(row.baselineCommand?{baselineCommand:row.baselineCommand}:{}),role:row.kind==='baseline'?'original':id==='E01'?'crop':row.region[0]===0?(row.region[1]===0?'identity-control':'earlier-crop'):'crop',result:row.result}));
 return {id,alias:source.alias,reference:source.reference,original:{sha256:source.sha256,width:source.width,height:source.height,image_url:'/api/tomato-review/historical/'+source.alias+'.jpg'},baselineCommand:attempts[0].command,defaultComparison:'crop',comparisons:attempts.slice(1).map((row:any)=>({id:row.role,command:row.command})),attempts};
});
const data=await validateSavedTomatoTrials({schema:'leaflab_saved_tomato_trials_v1',status:'complete',origin:'saved',live_inference:false,projection:false,class_order:['early_blight','late_blight','leaf_mold'],source:{path:'outputs/experiment_studio/20261024/native-session.raw.json',bytes:5971429,sha256:'74ca295c9b66714158f8980154912c7056666e286bfca349bb593f83e3a393eb'},cases});
const selection=()=>({...api.DEFAULT_MICROSCOPE});
const props=()=>({selection:selection(),onChange(_next:any){},onObserve(_value:any){},replay:0,reducedMotion:false});
const view=(patch:Record<string,unknown>={})=>api.DecisionMicroscopeView({...props(),data,...patch});
const html=(patch:Record<string,unknown>={})=>renderToStaticMarkup(view(patch));
function elements(tree:ReactNode){const result:any[]=[];const walk=(node:ReactNode)=>Children.forEach(node,child=>{if(isValidElement<{children?:ReactNode}>(child)){result.push(child);if(child.type===(api as any).MicroscopeContactSheet)walk((api as any).MicroscopeContactSheet(child.props));else walk(child.props.children);}});walk(tree);return result;}

test('recorded scores compare the same three classes across original and selected inputs, never hypothetical weights',()=>{
 const before=JSON.stringify(data),order=['early_blight','late_blight','leaf_mold'];
 for(const c of data.cases)for(const choice of c.comparisons){
  const s={...selection(),caseId:c.id,comparisonId:choice.id},resolved=math.resolveMicroscope(data,s);
  const table=(weight:number)=>html({selection:{...s,overviewWeight:weight}}).match(/<table[^>]*data-recorded-score-comparison=""[^>]*>[\s\S]*?<\/table>/)?.[0];
  const markup=table(.5);assert.ok(markup,'a paired recorded-score table must be present');
  assert.equal((markup.match(/data-recorded-score-class=/g)||[]).length,3);
  assert.match(markup,/not diagnostic certainty/);assert.match(markup,/Original/);assert.match(markup,/Selected input/);assert.match(markup,/Δ score pp/);
  for(const [index,label] of order.entries()){
   const row:string|undefined=markup.match(new RegExp('<tr[^>]*data-recorded-score-class="'+label+'"[^>]*>[\\s\\S]*?<\\/tr>'))?.[0];assert.ok(row);
   const original=resolved.baseline.result.demo_result.prediction.probabilities[index]*100,selected=resolved.selected.result.demo_result.prediction.probabilities[index]*100;
   assert.ok(row.includes('data-recorded-score-role="original" data-value="'+original+'"'));
   assert.ok(row.includes('data-recorded-score-role="selected" data-value="'+selected+'"'));
   assert.ok(row.includes('data-recorded-score-role="delta" data-value="'+(selected-original)+'"'));
  }
  assert.equal(table(0),markup);assert.equal(table(1),markup);
 }
 assert.equal(JSON.stringify(data),before);
});

test('the default selects exact E02 close crop, and every recorded comparison resolves without a substitute',()=>{
 assert.deepEqual(selection(),{caseId:'E02',comparisonId:'crop',viewIndex:0,overviewWeight:.5,capturesOpen:false,precisionOpen:false,expectation:'not-sure',revealed:false,weightingOpen:false});
 const before=JSON.stringify(data);for(const c of data.cases)for(const choice of c.comparisons){
  const selected=math.resolveMicroscope(data,{...selection(),caseId:c.id,comparisonId:choice.id});
  assert.equal(selected.caseData,c);assert.equal(selected.selected.command,choice.command);assert.equal(selected.selected.result.request_id,choice.command);
  assert.equal(selected.baseline.command,c.baselineCommand);assert.equal(selected.view.id,choice.command+':0');
 }
 assert.equal(JSON.stringify(data),before);
});
test('the selected saved response can be revealed without guessing and an expectation never changes its scores',()=>{
 const changes:any[]=[],prepared:any[]=[],before=JSON.stringify(data),tree=view({onChange:(next:any)=>changes.push(next),onPrepare:(next:any,kind:string)=>prepared.push({next,kind})}),all=elements(tree);
 assert.ok(all.some(n=>n.props['data-microscope-action']==='reveal-without-guessing'));
 const recorded=all.find(n=>n.props['data-microscope-recorded']!==undefined);assert.equal(recorded.props.hidden,true);
 let focuses=0;const button={ownerDocument:{activeElement:undefined as unknown},closest:()=>({focus(){focuses++;}})};button.ownerDocument.activeElement=button;
 const skip=all.find(n=>n.props['data-microscope-action']==='reveal-without-guessing');skip.props.onClick({currentTarget:button});
 assert.equal(focuses,1,'hand focus to the stable workspace before hiding the activated question');
 assert.equal(prepared.at(-1)?.kind,'dock','reveal reuses the existing cancellable recorded-pixel correspondence');
 assert.equal(changes.at(-1).revealed,true);assert.equal(changes.at(-1).expectation,'not-sure');
 const guesses=['same','different','not-sure'] as const;
 const tables=guesses.map(expectation=>html({selection:{...selection(),expectation,revealed:true}}).match(/<table[^>]*data-recorded-score-comparison=""[^>]*>[\s\S]*?<\/table>/)![0]);
 assert.equal(tables[0],tables[1]);assert.equal(tables[1],tables[2]);assert.equal(JSON.stringify(data),before);
 assert.ok(html().includes('All six saved results'));
});
test('the revealed recorded result can be kept without opening hypothetical weighting',()=>{
 const page=html({selection:{...selection(),revealed:true,weightingOpen:false}});
 const recorded=page.match(/<aside[^>]*data-microscope-recorded[^>]*>[\s\S]*?<\/aside>/)![0];
 const mixture=page.match(/<details class="mm-mixture"[\s\S]*?<\/details>/)![0];
 assert.ok(recorded.includes('data-microscope-action="observe"'),'saving the actual comparison is a direct result action');
 assert.ok(!mixture.includes('data-microscope-action="observe"'),'no required action is buried in optional weighting');
 assert.equal((page.match(/data-microscope-action="observe"/g)||[]).length,1);
 const note=math.microscopeObservation(data,{...selection(),revealed:true,weightingOpen:false});
 assert.ok(note.detail.startsWith('Recorded original'),'the saved comparison leads, not an unopened hypothetical control');
 const css=readFileSync(new URL('../src/light-table/microscope.css',import.meta.url),'utf8');
 assert.match(css,/\.mm-recorded>\.mm-keep\{grid-column:1\/-1;grid-row:5/);
});

test('legacy microscope observations stay revealed and new input choices explicitly reset the optional expectation',()=>{
 const legacy={caseId:'E02' as const,comparisonId:'crop' as const,viewIndex:0,overviewWeight:.5,capturesOpen:false,precisionOpen:false};
 assert.equal(math.isMicroscopeSelection(legacy),true);
 const old=elements(view({selection:legacy})).find(n=>n.props['data-microscope-recorded']!==undefined);assert.equal(old.props.hidden,false);
 const changes:any[]=[],all=elements(view({selection:{...selection(),revealed:true,expectation:'different'},onChange:(next:any)=>changes.push(next)}));
 all.find(n=>n.props['data-microscope-comparison']==='earlier-crop').props.onClick();
 assert.equal(changes.at(-1).revealed,false);assert.equal(changes.at(-1).expectation,'not-sure');
 assert.equal(math.isMicroscopeSelection({...legacy,expectation:'invented'}),false);
 assert.equal(math.isMicroscopeSelection({...legacy,revealed:'true'}),false);
});

test('the opening names Tomato, the frozen model and original-versus-crop scope without promoting the selected illustration',()=>{
 const page=html(),heading=page.match(/<header class="mm-heading">[\s\S]*?<\/header>/)?.[0]??'';
 assert.ok(/<h1>Tomato crops: what changed\?<\/h1>/.test(heading));
 assert.ok(/same frozen model/i.test(heading));assert.ok(/original photograph versus saved crop/i.test(heading));assert.ok(/not a live run/i.test(heading));
 assert.ok(/selected illustrations[\s\S]*not best-case or representative performance/i.test(page));
 assert.ok(/crop ground truth is not supplied/i.test(page));
});

test('both illustrations expose the complete six saved results in fixed input order, including unchanged and unrecorded outcomes',()=>{
 const before=JSON.stringify(data),summary=(patch:Record<string,unknown>={})=>html(patch).match(/<section class="mm-saved-outcomes"[^>]*>[\s\S]*?<\/section>/)?.[0];
 const first=summary();assert.ok(first,'The complete two-case summary must be visible, not hidden in evidence details');
 assert.equal((first.match(/data-saved-result=/g)||[]).length,6);
 const display:Record<string,string>={early_blight:'Early blight',late_blight:'Late blight',leaf_mold:'Leaf mold'};
 for(const c of data.cases)for(const attempt of c.attempts){
  const cell:string|undefined=first.match(new RegExp('<td[^>]*data-saved-result="'+attempt.command+'"[^>]*>[\\s\\S]*?<\\/td>'))?.[0];
  assert.ok(cell,'Missing exact saved result '+attempt.command);assert.ok(cell.includes(display[attempt.result.demo_result.prediction.label]));
 }
 assert.deepEqual([...first.matchAll(/data-saved-result="([^"]+)"/g)].map(match=>match[1]),data.cases.flatMap(c=>c.attempts.map(attempt=>attempt.command)));
 assert.equal((first.match(/Not recorded/g)||[]).length,2);assert.ok(first.includes('All six saved results'));
 assert.ok(first.includes('Whole-photograph reference: Late blight'));assert.ok(first.includes('Whole-photograph reference: Leaf mold'));
 assert.equal(summary({selection:{...selection(),caseId:'E01',viewIndex:9,overviewWeight:.75,capturesOpen:true,precisionOpen:true}}),first,'Selection or weighting must not filter or reorder the complete retained set');
 assert.equal(JSON.stringify(data),before);
});

test('the photograph workspace precedes the complete results table, with a visible keyboard-accessible jump',()=>{
 const page=html();
 assert.ok(page.indexOf('class="mm-workarea"')<page.indexOf('class="mm-saved-outcomes"'),'The all-results table must not push the interactive photograph below the opening');
 assert.ok(page.includes('data-microscope-action="all-results"'));
 assert.ok(page.includes('id="mm-all-results"'));
 assert.equal((page.match(/data-saved-result=/g)||[]).length,6);
});

test('short desktop layouts keep the capture action near the photographs without stretching input geometry',()=>{
 const css=readFileSync(new URL('../src/light-table/microscope.css',import.meta.url),'utf8');
 const short=css.slice(css.indexOf('@media (min-width:1100px) and (max-height:850px)'));
 assert.ok(short.startsWith('@media (min-width:1100px) and (max-height:850px)'));
 assert.match(short,/\.mm-source-pair\{align-items:start\}/);
 assert.match(short,/\.mm-heading\{display:block;position:relative;margin-bottom:10px\}/);
 assert.match(short,/\.mm-original-plane\{max-width:340px;margin-inline:auto\}/);
 assert.match(short,/\.mm-input-plane\{max-width:220px;margin-inline:auto\}/);
 assert.doesNotMatch(short,/\.(?:mm-original-plane|mm-input-plane)\{[^}]*height:/);
});

test('each photograph names its real saved answer before the optional hypothetical weighting',()=>{
 const labels:Record<string,string>={early_blight:'Early blight',late_blight:'Late blight',leaf_mold:'Leaf mold'};
 for(const c of data.cases)for(const choice of c.comparisons){
  const held={...selection(),caseId:c.id,comparisonId:choice.id,overviewWeight:1},r=math.resolveMicroscope(data,held),page=html({selection:held});
  for(const [kind,attempt] of [['original',r.baseline],['selected',r.selected]] as const){
   const label=page.match(new RegExp('<span[^>]*data-recorded-'+kind+'-answer=""[^>]*>[\\s\\S]*?<\\/span>'))?.[0];
   assert.ok(label,'The actual '+kind+' answer must stay next to its photograph');
   assert.ok(label.includes(labels[attempt.result.demo_result.prediction.label]));
   assert.ok(page.indexOf(label)<page.indexOf('class="mm-mixture"'));
  }
 }
});

test('recorded comparison explicitly distinguishes changed and unchanged answers without suggesting a better diagnosis',()=>{
 for(const c of data.cases)for(const choice of c.comparisons){
  const held={...selection(),caseId:c.id,comparisonId:choice.id},r=math.resolveMicroscope(data,held),changed=r.baseline.result.demo_result.prediction.label!==r.selected.result.demo_result.prediction.label;
  const page=html({selection:held}),recorded=page.match(/<aside[^>]*data-microscope-recorded[^>]*>[\s\S]*?<\/aside>/)?.[0]??'';
  assert.ok(recorded.includes('data-recorded-answer-change="'+(changed?'changed':'unchanged')+'"'));
  assert.ok(recorded.includes(changed?'Answer changed':'Answer unchanged'));assert.ok(recorded.includes('Recorded results · never reweighted'));
  assert.ok(changed?/not evidence of improved diagnosis/i.test(recorded):/does not establish correctness/i.test(recorded));
 }
});

test('unfolding actual captures is the direct primary action while score weighting is explicitly optional',()=>{
 const held={...selection(),overviewWeight:.5003},updates:any[]=[],prepared:string[]=[];
 const nodes=elements(view({selection:held,onChange(next:any){updates.push(next);},onPrepare(_next:any,kind:string){prepared.push(kind);}}));
 const captures=nodes.find(node=>node.props.className==='mm-open-captures');assert.ok(captures);assert.equal(captures.props['data-microscope-action'],'captures');
 captures.props.onClick();assert.deepEqual(prepared,['unfold']);assert.deepEqual(updates,[{...held,capturesOpen:true}]);
 const mixture=nodes.find(node=>node.props.className==='mm-mixture');assert.ok(mixture);const panel=renderToStaticMarkup(mixture);
 assert.ok(panel.includes('Optional · hypothetical weighting'));assert.ok(/does not rerun the model/i.test(panel));
 const css=readFileSync(new URL('../src/light-table/microscope.css',import.meta.url),'utf8');
 assert.ok(/\.mm-open-captures\{[^}]*background:var\(--mm-terra\)/.test(css));
});

test('invalid held selection fails closed instead of borrowing another case, region or capture',()=>{
 for(const patch of [{caseId:'E99'},{caseId:'E01',comparisonId:'earlier-crop'},{viewIndex:10},{viewIndex:1.5},{overviewWeight:NaN},{overviewWeight:Infinity},{overviewWeight:-.1},{overviewWeight:1.1},{capturesOpen:'true'}]){
  assert.throws(()=>math.resolveMicroscope(data,{...selection(),...patch} as any));
  const page=html({selection:{...selection(),...patch}});assert.match(page,/Exact saved selection unavailable/);assert.doesNotMatch(page,/data-microscope-request=/);
 }
});

test('hypothetical branch arithmetic yields the E02 crossover without changing the recorded result',()=>{
 const result=math.resolveMicroscope(data,selection()).selected.result,before=JSON.stringify(result),crossings=math.microscopeCrossings(result);
 assert.equal(crossings.length,1);const crossing=crossings[0];assert.deepEqual(crossing.indices,[0,1]);
 assert.equal(crossing.weight*100,50.016781506488975);
 assert.equal(math.microscopeMixture(result,crossing.weight-1e-6).winner,'late_blight');
 assert.equal(math.microscopeMixture(result,crossing.weight+1e-6).winner,'early_blight');
 assert.equal(math.microscopeMixture(result,crossing.weight).winner,null,'Numerical crossover is not a false single winner');
 for(const weight of [0,.25,.5,.75,1]){const mix=math.microscopeMixture(result,weight),b=result.demo_result.branches;
  mix.scores.forEach((value:number,index:number)=>assert.equal(value,weight*b.overview_probabilities![index]+(1-weight)*b.detail_probabilities![index]));
 }
 assert.equal(result.demo_result.prediction.label,'late_blight');assert.equal(JSON.stringify(result),before);
 const lens=math.microscopePrecision(result)!;assert.ok(lens.weightDomain[0]<.5&&lens.weightDomain[1]>.5);assert.equal(lens.crossing.weight,crossing.weight);
});

test('E01 remains a stable disagreement at every overview/detail weight; no crossover is invented',()=>{
 const result=math.resolveMicroscope(data,{...selection(),caseId:'E01'}).selected.result;
 assert.deepEqual(math.microscopeCrossings(result),[]);assert.equal(math.microscopePrecision(result),null);
 for(let i=0;i<=100;i++)assert.equal(math.microscopeMixture(result,i/100).winner,'early_blight');
 const page=html({selection:{...selection(),caseId:'E01'}});assert.match(page,/Stable disagreement/);assert.match(page,/whole-photograph reference: Late blight/);
 assert.match(page,/no winning-label crossover/i);assert.doesNotMatch(page,/50\.016781/);
});

test('the microscope attaches the exact original, crop, capture geometry and ten authentic input images',()=>{
 const held={...selection(),viewIndex:8,capturesOpen:true},resolved=math.resolveMicroscope(data,held),page=html({selection:held});
 assert.match(page,/data-microscope-request="f97ee48bd89d43b99207f4c224ce5fa8"/);
 assert.equal((page.match(/data-microscope-capture=/g)||[]).length,10);
 assert.ok(page.includes('data-microscope-crop-bounds="180,180,440,400"'));
 assert.ok(page.includes('data-selected-input-bounds="'+resolved.view.bounds.join(',')+'"'));
 for(const captured of resolved.selected.result.demo_result.views){const uri='data:'+captured.mime+';base64,'+captured.data_base64;assert.equal(page.includes(uri),true);}
 const source=resolved.baseline.result.input;assert.equal(page.includes('data:'+source.mime+';base64,'+source.data_base64),true);
 assert.match(page,/geometry, not attention/);assert.match(page,/no individual-tile predictions/i);assert.match(page,/crop ground truth is not supplied/i);
});

test('nested recorded crop targets remain reachable above the full-frame control without mutating saved choice order',()=>{
 const before=JSON.stringify(data),regions=elements(view()).filter(node=>node.props.className==='mm-region-choice');
 assert.deepEqual(regions.map(node=>node.props['aria-label'].split(' recorded bounds')[0]),['Full-frame control','Earlier crop','Close crop']);
 assert.equal(JSON.stringify(data),before);
});

test('precision magnification guides originate at the declared full-scale score window, not an approximate fifty-percent decoration',()=>{
 const lens=math.microscopePrecision(math.resolveMicroscope(data,selection()).selected.result)!,page=html({selection:{...selection(),precisionOpen:true}});
 const left=34+lens.scoreDomain[0]/100*532,right=34+lens.scoreDomain[1]/100*532;
 const window=page.match(/data-microscope-score-window="full"[^>]*x="([^"]+)"[^>]*width="([^"]+)"/);
 assert.ok(window,'The full-scale plot must show the same magnified score interval');
 assert.equal(Number(window[1]),left);assert.equal(Number(window[2]),right-left);
 assert.equal(page.includes('d="M'+left+' 0L34 26M'+right+' 0L566 26"'),true);
});

test('all controls manipulate presentation selections only, with keyboard capture alternatives and exact observation identity',()=>{
 const updates:any[]=[],observations:any[]=[],start={...selection(),capturesOpen:true};
 const nodes=elements(view({selection:start,onChange(next:any){updates.push(next);},onObserve(value:any){observations.push(value);}}));
 const choose=(key:string,value:unknown)=>{const found=nodes.find(node=>node.props[key]===value);assert.ok(found);return found;};
 choose('data-microscope-comparison','earlier-crop').props.onClick();assert.equal(updates.at(-1).comparisonId,'earlier-crop');assert.equal(updates.at(-1).overviewWeight,.5);
 choose('data-microscope-case','E01').props.onClick();assert.equal(updates.at(-1).caseId,'E01');assert.equal(updates.at(-1).comparisonId,'crop');assert.equal(updates.at(-1).viewIndex,0);
 choose('data-microscope-capture',8).props.onClick();assert.equal(updates.at(-1).viewIndex,8);assert.equal(updates.at(-1).overviewWeight,.5);
 let prevented=false;choose('data-microscope-capture',0).props.onKeyDown({key:'End',preventDefault(){prevented=true;},currentTarget:{parentElement:{querySelector(){return {focus(){}};}}}});assert.equal(prevented,true);assert.equal(updates.at(-1).viewIndex,9);
 choose('aria-label','Overview weight, full range').props.onChange({target:{value:'75'}});assert.equal(updates.at(-1).overviewWeight,.75);
 choose('data-microscope-action','crossover').props.onClick();assert.equal(updates.at(-1).overviewWeight*100,50.016781506488975);
 choose('data-microscope-action','observe').props.onClick();assert.equal(observations.length,1);assert.deepEqual(Object.keys(observations[0]).sort(),['detail','source','title']);
 assert.match(observations[0].detail,/Hypothetical/);assert.match(observations[0].detail,/recorded/i);assert.match(observations[0].source,/f97ee48bd89d43b99207f4c224ce5fa8/);
 assert.ok(observations[0].source.length<240);assert.doesNotMatch(JSON.stringify(observations),/data_base64|data:image/);
});

test('broad and precision plots move truthful hypothetical markers while the recorded result stays independently pinned',()=>{
 const first=html({selection:{...selection(),precisionOpen:true}}),second=html({selection:{...selection(),precisionOpen:true,overviewWeight:.5003}});
 for(const page of [first,second]){assert.match(page,/Hypothetical mixture of saved scores/);assert.match(page,/Recorded results · never reweighted/);assert.match(page,/Late blight/);assert.match(page,/0–100%/);assert.match(page,/Precision lens/);}
 const recorded=(page:string)=>page.match(/<aside[^>]*data-microscope-recorded[^>]*>[\s\S]*?<\/aside>/)?.[0];
 assert.ok(recorded(first));assert.equal(recorded(first),recorded(second));
 const marks=(page:string)=>[...page.matchAll(/data-hypothetical-marker="[^"]+"[^>]*cx="([^"]+)"/g)].map(match=>match[1]);
 assert.ok(marks(first).length>=3);assert.notDeepEqual(marks(first),marks(second));
 assert.match(first,/Full range/);assert.match(first,/overview.*50\.0168/i);
});

test('source and image failure are explicit, exact-image retries never select another result',()=>{
 const loading=renderToStaticMarkup(createElement(api.DecisionMicroscope,props()));assert.match(loading,/Reading six saved responses/);assert.match(loading,/No inference/);
 const nodes=elements(api.MicroscopeImageFrame({src:'data:image/png;base64,exact',alt:'Exact capture',identity:'capture:8',failed:true,onFail(){},onRetry(){}}));
 const text=renderToStaticMarkup(createElement(api.MicroscopeImageFrame,{src:'data:image/png;base64,exact',alt:'Exact capture',identity:'capture:8',failed:true,onFail(){},onRetry(){}}));
 assert.match(text,/Exact image unavailable/);assert.match(text,/No substitute/);assert.doesNotMatch(text,/<img/);
 assert.ok(nodes.some(node=>node.type==='button'&&node.props['data-retry-image']==='capture:8'));
});

test('retrying a failed nonselected capture is a sibling action in the full instrument and preserves the held choice and mixture',()=>{
 assert.equal(typeof (api as any).MicroscopeContactSheet,'function');
 const held={...selection(),viewIndex:0,overviewWeight:.5003,capturesOpen:true},before=JSON.stringify(held),failed=math.resolveMicroscope(data,held).selected.result.demo_result.views[8];
 const updates:any[]=[],retried:string[]=[],patch={selection:held,failedCaptureIds:[failed.id],onChange(next:any){updates.push(next);},onRetryCapture(id:string){retried.push(id);}};
 const page=html(patch);let depth=0,maxDepth=0;for(const match of page.matchAll(/<button\b[^>]*>|<\/button>/g)){depth+=match[0].startsWith('</')?-1:1;maxDepth=Math.max(maxDepth,depth);}assert.equal(maxDepth,1,'Recovery cannot be nested inside a selection button');
 const nodes=elements(view(patch)),recovery=nodes.find(node=>node.props['data-retry-capture']===failed.id);assert.ok(recovery);
 const sheet=nodes.find(node=>node.props.className==='mm-contact-sheet');assert.ok(sheet);assert.equal(elements(sheet).filter(node=>node.type==='button'&&node.props.tabIndex===0).length,1);assert.equal(elements(sheet).some(node=>node.props['data-retry-capture']),false);
 recovery.props.onClick({currentTarget:{ownerDocument:{activeElement:null}}});assert.deepEqual(retried,[failed.id]);assert.equal(updates.length,0);assert.equal(JSON.stringify(held),before);
 const recovered=html({...patch,failedCaptureIds:[]});assert.equal(recovered.includes('data-retry-capture='),false);assert.equal(recovered.includes('data:'+failed.mime+';base64,'+failed.data_base64),true);
});

test('after reveal the recorded result occupies the visible comparison column and hypothetical weighting is collapsed',()=>{
 const css=readFileSync(new URL('../src/light-table/microscope.css',import.meta.url),'utf8');
 assert.match(css,/data-saved-revealed=true\][^\n]*mm-workarea[^\n]*grid-template-areas:"specimen recorded" "mixture mixture"/);
 assert.ok(/\.mm-reading\{display:contents\}/.test(css));
 for(const area of ['specimen','recorded','mixture'])assert.ok(css.includes('grid-area:'+area));
 const all=elements(view({selection:{...selection(),revealed:true}})),optional=all.find(n=>n.type==='details'&&n.props.className==='mm-mixture');
 assert.ok(optional);assert.equal(optional.props.open,false);assert.equal(optional.props.hidden,false);
 const legacy={caseId:'E02' as const,comparisonId:'crop' as const,viewIndex:0,overviewWeight:.5002,capturesOpen:false,precisionOpen:false};
 assert.equal(elements(view({selection:legacy})).find(n=>n.type==='details'&&n.props.className==='mm-mixture').props.open,true);
});

test('exact original-image recovery is above region hit targets and its retry has no comparison authority',()=>{
 const css=readFileSync(new URL('../src/light-table/microscope.css',import.meta.url),'utf8');
 assert.ok(/\.mm-original-plane>\.mm-image-failure\{[^}]*position:relative[^}]*z-index:3/.test(css),'Original-image recovery must paint above region buttons (1) and geometry (2)');
 const held={...selection(),viewIndex:8,overviewWeight:.5003,capturesOpen:true},updates:any[]=[],before=JSON.stringify(held);
 const plane=elements(view({selection:held,onChange(next:any){updates.push(next);}})).find(node=>node.props.className==='mm-original-plane')!;
 const children=Children.toArray(plane.props.children) as any[],source=children.find(node=>node.props?.tag==='original');assert.ok(source);let retries=0;
 const failed=api.MicroscopeImageFrame({...source.props,failed:true,onFail(){},onRetry(){retries++;}});
 const parent=createElement('section',{className:'decision-microscope'},createElement('div',plane.props,failed,...children.filter(child=>child!==source)));
 const retry=elements(parent).find(node=>node.props['data-retry-image']===source.props.identity);assert.ok(retry);
 assert.equal(elements(parent).filter(node=>node.props.className==='mm-region-choice').length,3);
 retry.props.onClick({currentTarget:{ownerDocument:{activeElement:null}}});assert.equal(retries,1);assert.equal(updates.length,0);assert.equal(JSON.stringify(held),before);
});

for(const focused of [true,false])test('source-read Retry preserves held state and '+(focused?'hands its own focus over before loading':'does not take focus from another control'),async()=>{
 assert.equal(typeof (api as any).MicroscopeSourceFailure,'function');
 const held={...selection(),viewIndex:8,overviewWeight:.5003,capturesOpen:true,precisionOpen:true},before=JSON.stringify(held),calls:string[]=[],focusOptions:unknown[]=[];
 const surface={focus(options:unknown){focusOptions.push(options);calls.push('focus');}},button={ownerDocument:{activeElement:undefined as unknown},closest(selector:string){assert.equal(selector,'#main-workspace');return surface;}};
 button.ownerDocument.activeElement=focused?button:{};
 const tree=(api as any).MicroscopeSourceFailure({onRetry(){calls.push('retry');}}),retry=elements(tree).find(node=>node.type==='button');assert.ok(retry);
 assert.equal(retry.props.children,'Retry the same saved read');
 retry.props.onClick({currentTarget:button});assert.deepEqual(calls,focused?['focus','retry']:['retry']);assert.deepEqual(focusOptions,focused?[{preventScroll:true}]:[]);
 button.ownerDocument.activeElement={};await Promise.resolve();assert.deepEqual(calls,focused?['focus','retry']:['retry']);assert.equal(JSON.stringify(held),before);
 const code=readFileSync(new URL('../src/light-table/DecisionMicroscope.tsx',import.meta.url),'utf8');
 assert.ok(code.includes('if(error)return <MicroscopeSourceFailure onRetry={()=>setRetry(value=>value+1)}/>;'),'The actual source-read error boundary must use this retry control');
});

test('the instrument imports no CSS or native runtime and uses the strict bounded saved reader',()=>{
 const code=readFileSync(new URL('../src/light-table/DecisionMicroscope.tsx',import.meta.url),'utf8');
 assert.match(code,/loadSavedTomatoTrials\(fetch,controller\.signal\)/);assert.match(code,/controller\.abort\(\)/);
 assert.doesNotMatch(code,/import ['"][^'"]+\.css|createExperimentApi|new (?:LiveSession|TomatoExperimentSession)|POST|data\.js/);
 const css=readFileSync(new URL('../src/light-table/microscope.css',import.meta.url),'utf8');
 for(const value of ['.decision-microscope',':focus-visible','prefers-reduced-motion','min-height:44px'])assert.ok(css.includes(value),value);
 assert.doesNotMatch(css,/@import|url\(|@keyframes|animation\s*:/);
});
