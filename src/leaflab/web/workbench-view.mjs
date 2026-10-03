import {escape as e,label,size,date,scoreRows} from './view.mjs';
const enc=encodeURIComponent;
const title=value=>String(value).charAt(0).toUpperCase()+String(value).slice(1);
const known=value=>typeof value==='number'&&Number.isFinite(value);
export const percent=value=>known(value)?(value*100).toFixed(2)+'%':'Not recorded';
const metric=value=>known(value)?value.toFixed(2):'Not recorded';
const button=(text,action,id='',extra='')=>'<button type="button" data-workbench="'+action+'" data-id="'+e(id)+'" '+extra+'>'+e(text)+'</button>';
const option=(value,text,current)=>'<option value="'+e(value)+'" '+(value===current?'selected':'')+'>'+e(text)+'</option>';
const list=value=>Array.isArray(value)?value:[];
const text=value=>typeof value==='string'?value:JSON.stringify(value);
const references=value=>list(value).map(ref=>'<li>'+e(text(ref))+'</li>').join('');
const limits=value=>list(value).map(line=>'<li>'+e(text(line))+'</li>').join('');
const aggregation=row=>!row.aggregation?'Aggregation not recorded':row.aggregation.includes('mean')?'Three-seed mean ± sample SD':'Single checkpoint';
function pages(offset,total,count,prefix){return '<div class="wb-pagination">'+button('← Previous',prefix+'-previous','',''+(offset===0?'disabled':''))+'<span>'+e(count?offset+1:0)+'–'+e(offset+count)+' of '+e(total)+'</span>'+button('Next →',prefix+'-next','',''+(offset+count>=total?'disabled':''))+'</div>';}
export function visibleRows(dataset,state={}){
 const rows=list(dataset?.rows).filter(row=>!state.execution||state.execution==='all'||row.execution===state.execution);
 if(state.order==='accuracy')rows.sort((a,b)=>(known(b.accuracy)?b.accuracy:-1)-(known(a.accuracy)?a.accuracy:-1));
 if(state.order==='f1')rows.sort((a,b)=>(known(b.macro_f1)?b.macro_f1:-1)-(known(a.macro_f1)?a.macro_f1:-1));
 return rows;
}
function selectedDataset(snapshot,state){return list(snapshot?.datasets).find(d=>d.id===state.dataset)||list(snapshot?.datasets)[0];}
function heading(title,description,actions=''){
 return '<header class="wb-heading"><div><h1>'+e(title)+'</h1><p>'+e(description)+'</p></div><div class="actions">'+actions+'</div></header>';
}
function datasetPicker(snapshot,state){return '<label class="field">Comparison source<select id="wb-dataset">'+list(snapshot?.datasets).map(d=>option(d.id,d.name+' · '+d.n_images+' images',selectedDataset(snapshot,state)?.id)).join('')+'</select></label>';}
function exportsForDataset(dataset){return dataset?'<a class="wb-link" download href="/api/workbench/decision/export?dataset='+enc(dataset.id)+'&format=html">Export HTML</a><a class="wb-link" download href="/api/workbench/decision/export?dataset='+enc(dataset.id)+'&format=json">JSON evidence</a>':'';}
function measurement(value,sd){return '<strong>'+percent(value)+'</strong>'+(known(sd)?'<small>± '+(sd*100).toFixed(2)+' pp SD</small>':'');}
function bar(value,name){return known(value)?'<progress max="1" value="'+Math.min(1,Math.max(0,value))+'" aria-label="'+e(name)+' '+percent(value)+'"></progress>':'';}
function modelResources(models){return '<div class="wb-resources">'+list(models).filter(m=>m.execution==='local_cpu').map(m=>'<article><span class="wb-kicker">LOCAL CPU MODEL</span><h3>'+e(m.name)+'</h3><dl><div><dt>Checkpoint</dt><dd>'+e(known(m.checkpoint_bytes)?size(m.checkpoint_bytes):'Not recorded')+'</dd></div><div><dt>Recorded p95</dt><dd>'+e(known(m.cpu_p95_ms)?metric(m.cpu_p95_ms)+' ms':'Not recorded')+'</dd></div></dl><p>'+e(text(m.cpu_scope||'No comparable timing recorded.'))+'</p><details><summary>Measurement scope & sources</summary><ul>'+limits(m.limitations)+references(m.evidence_refs)+'</ul></details></article>').join('')+'</div>';}
export function decisionView(snapshot,state={}){
 const dataset=selectedDataset(snapshot,state),rows=visibleRows(dataset,state);
 const top=heading('Model Decision Desk','Compare measured results. Inspect the trade-offs.',button('Open Robustness Lab','go-lab','','class="primary"'));
 if(!dataset)return top+'<section class="wb-empty"><h2>Comparison evidence unavailable</h2><ul>'+limits(snapshot?.limitations)+'</ul><p>Your saved cases and existing image collection are still available. No scores have been invented.</p>'+button('Reload evidence','reload')+'</section>';
 return top+'<div class="wb-toolbar">'+datasetPicker(snapshot,state)+'<label class="field">Execution<select id="wb-execution">'+option('all','All recorded models',state.execution||'all')+option('local_cpu','Local CPU adapters',state.execution)+option('recorded_only','Recorded runs only',state.execution)+'</select></label><label class="field">Order<select id="wb-order">'+option('recorded','Recorded order',state.order||'recorded')+option('accuracy','Accuracy',state.order)+option('f1','Macro-F1',state.order)+'</select></label><div class="actions wb-push">'+exportsForDataset(dataset)+'</div></div>'+
 '<div class="wb-scope"><span class="wb-tag">'+e(dataset.name)+' · '+e(dataset.n_images)+' images</span><span>'+e(text(dataset.scope))+'</span></div>'+
 '<section class="wb-comparison"><div class="wb-table-wrap"><table class="wb-table"><caption>Recorded leaf-only results on this source; not a pooled leaderboard</caption><thead><tr><th>Model / condition</th><th>Accuracy</th><th>Macro-F1</th><th>Execution</th></tr></thead><tbody>'+rows.map(row=>'<tr><th scope="row"><span>'+e(row.name)+'</span><small>'+e(aggregation(row))+(row.seed!=null?' · Seed '+e(row.seed):'')+'</small><details><summary>Evidence & limitations</summary><ul>'+references(row.evidence_refs)+limits(row.limitations)+'</ul></details></th><td>'+measurement(row.accuracy,row.accuracy_sd)+bar(row.accuracy,row.name+' accuracy')+'</td><td>'+measurement(row.macro_f1,row.macro_f1_sd)+bar(row.macro_f1,row.name+' macro-F1')+'</td><td><span class="wb-tag '+(row.execution==='local_cpu'?'local':'')+'">'+(row.execution==='local_cpu'?'Local CPU':'Recorded only')+'</span></td></tr>').join('')+'</tbody></table></div>'+(rows.length?'':'<p class="wb-empty">No recorded models match this filter.</p>')+'</section>'+
 '<div class="wb-section-heading"><h2>Laptop models, measured separately</h2><span>Hardware and timing scopes matter.</span></div>'+modelResources(snapshot.models)+
 '<section class="wb-next"><div><h2>Look beyond one accuracy number</h2><p>Open an existing source image and test how a controlled change affects the same model.</p></div>'+button('Inspect an image →','go-lab')+'</section>'+
 '<details class="wb-method"><summary>How to read this comparison</summary><ul>'+limits(snapshot.limitations)+'</ul><p>Changing the ordering does not select or promote a model. Dataset labels, checkpoint results and three-seed means remain separate.</p></details>';
}
function numberField(value,name,min,max){if((typeof value!=='string'&&typeof value!=='number')||String(value).trim()===''||!Number.isFinite(Number(value))||Number(value)<min||Number(value)>max)throw Error('Enter a valid '+name+' from '+min+' to '+max+'.');return Number(value);}
export function transformFromFields(fields){
 if(fields.kind==='blur')return {kind:'blur',radius:numberField(fields.radius,'blur radius',0,4)};
 if(fields.kind==='brightness')return {kind:'brightness',factor:numberField(fields.factor,'brightness factor',.5,1.5)};
 if(fields.kind==='crop'){
  const box=['left','top','right','bottom'].map(key=>numberField(fields[key],key,0,100)/100);
  if(box[0]>=box[2]||box[1]>=box[3])throw Error('Crop must have positive width and height.');
  return {kind:'crop',box};
 }
 throw Error('Choose crop, blur or brightness.');
}
export function transformName(transform){
 if(transform?.kind==='blur')return 'Blur · '+transform.radius+' px';
 if(transform?.kind==='brightness')return 'Brightness · '+transform.factor+'×';
 if(transform?.kind==='crop')return 'Crop · '+transform.box.map(x=>Math.round(x*100)+'%').join(', ');
 return 'No transform';
}
function transformControls(state){
 const t=state.transform||{kind:'blur',radius:1};
 const field=(name,fallback)=>e(state.draft?.kind===t.kind&&Object.hasOwn(state.draft,name)?state.draft[name]:fallback);
 const input=t.kind==='crop'?'<div class="wb-coordinates">'+['left','top','right','bottom'].map((name,i)=>'<label class="field">'+title(name)+' %<input name="'+name+'" type="number" min="0" max="100" step="1" value="'+field(name,t.box[i]*100)+'" required></label>').join('')+'</div>':
  '<label class="field">'+(t.kind==='blur'?'Blur radius (pixels)':'Brightness multiplier')+'<input name="'+(t.kind==='blur'?'radius':'factor')+'" type="number" min="'+(t.kind==='blur'?0:.5)+'" max="'+(t.kind==='blur'?4:1.5)+'" step="0.1" value="'+(t.kind==='blur'?field('radius',t.radius):field('factor',t.factor))+'" required></label>';
 return '<form id="wb-transform-form"><div class="wb-transform-fields"><label class="field">Change to test<select name="kind" id="wb-transform">'+['blur','brightness','crop'].map(k=>option(k,title(k),t.kind)).join('')+'</select></label>'+input+'</div><div class="actions"><button type="submit" '+(state.previewBusy||!state.item?'disabled':'')+'>'+(state.previewBusy?'Preparing preview…':'Preview change')+'</button><span class="wb-note">Preview does not run a model.</span></div></form>';
}
function scores(prediction){return '<div class="wb-scores">'+scoreRows(prediction).map(s=>'<div><span>'+e(s.label)+'</span><strong>'+s.value.toFixed(4)+'</strong><meter min="0" max="1" value="'+s.value+'" aria-label="'+e(s.label)+' uncalibrated score"></meter></div>').join('')+'</div>';}
export function runResult(run){
 if(!run)return '<section class="wb-result wb-empty"><h2>No test recorded</h2><p>Preview a change, then choose Run selected test. Both views are evaluated with the same model. Stability is not accuracy.</p></section>';
 const links='<div class="actions"><a class="wb-link" download href="/api/workbench/runs/'+enc(run.id)+'/export?format=html">HTML report</a><a class="wb-link" download href="/api/workbench/runs/'+enc(run.id)+'/export?format=json">JSON evidence</a></div>';
 if(run.status!=='completed'||!run.result)return '<section class="wb-result"><h2>Test '+e(run.status)+'</h2><p>'+e(run.error||'The original and changed view share one local worker. Earlier saved records are retained.')+'</p>'+(run.status==='failed'||run.status==='interrupted'?links:'')+'</section>';
 const r=run.result,verdict=r.changed===true?'Changed':r.changed===false?'Unchanged':'Comparison unavailable';
 return '<section class="wb-result"><header><div><span class="wb-kicker">'+e(run.model_id==='dino'?'PLAIN DINO':'COMPACT')+'</span><h2>Prediction '+verdict.toLowerCase()+'</h2></div><span class="wb-tag '+(r.changed===true?'warn':'')+'">'+verdict+'</span></header><p class="wb-note">'+e(transformName(run.transform))+' · Same model, two views. Stability is not accuracy.</p><div class="wb-pair-results">'+['original','transformed'].map(key=>'<article><h3>'+title(key)+'</h3><strong>'+e(r[key]?.prediction?.status==='success'?label(r[key].prediction.predicted_label):'No valid prediction')+'</strong>'+scores(r[key]?.prediction||{})+'</article>').join('')+'</div><p class="wb-note">Model scores are uncalibrated—not disease probabilities. No healthy / unknown rejection.</p>'+links+'<details><summary>Exact transform, model identity & recorded result</summary><pre>'+e(JSON.stringify({transform:run.transform,result:r},null,2))+'</pre></details></section>';
}
function library(state){const data=state.collection||{items:[],total:0},items=list(data.items),offset=state.offset||0;
 return '<section class="wb-library" aria-label="Existing source image library"><div class="wb-section-heading"><h2>Existing image library</h2><span>'+e(data.total)+' source images · no upload</span></div><form id="wb-search-form" class="wb-search"><label class="sr-label" for="wb-search">Search source images</label><input id="wb-search" name="query" type="search" value="'+e(state.query||'')+'" placeholder="Find a label, source or image…"><button type="submit">Search</button>'+button('Clear','clear-search')+'</form><div class="wb-filmstrip">'+items.map(item=>'<button type="button" class="wb-thumb" data-workbench="item" data-id="'+e(item.id)+'" aria-pressed="'+(state.item?.id===item.id)+'"><img src="/api/evidence/items/'+enc(item.id)+'/preview" alt="'+e(item.title||'Source leaf image')+'" loading="lazy"><span>'+e(label(item.dataset_label||item.label_id))+'</span><small>'+e(item.source)+'</small></button>').join('')+'</div>'+(items.length?'':'<p>No source images match this search.</p>')+'<div class="wb-pagination">'+button('← Previous','previous','',''+(offset===0?'disabled':''))+'<span>'+e(items.length?offset+1:0)+'–'+e(offset+items.length)+' of '+e(data.total)+'</span>'+button('Next →','next','',''+(offset+items.length>=data.total?'disabled':''))+'</div></section>';}
export function labView(state={}){
 const item=state.item,preview=state.preview,active=list(state.runs).find(r=>r.id===state.selectedRun)||list(state.runs)[0];
 const previewSource=preview?.mime==='image/jpeg'&&typeof preview.image_base64==='string'&&/^[A-Za-z0-9+/=]+$/.test(preview.image_base64)?'data:image/jpeg;base64,'+preview.image_base64:null;
 return heading('Robustness Lab','Change the view. Keep the model fixed. Preserve the evidence.')+library(state)+
 (item?'<section class="wb-lab"><div class="wb-section-heading"><div><h2>'+e(item.title||'Selected leaf')+'</h2><span>Dataset label: '+e(label(item.dataset_label||item.label_id))+' · '+e(item.source)+' · source training image</span></div><span class="wb-tag">Local CPU only</span></div><div class="wb-image-pair"><figure><figcaption>Original image</figcaption><img src="/api/evidence/items/'+enc(item.id)+'/preview" alt="Original '+e(item.title||'source leaf')+'"></figure><figure><figcaption>'+e(preview?transformName(state.transform):'Changed view preview')+'</figcaption>'+(previewSource?'<img src="'+previewSource+'" alt="Preview of the selected image transformation">':'<div class="wb-preview-empty"><span>Preview a controlled change</span><small>No model runs while you browse.</small></div>')+'</figure></div><p class="wb-note">Displayed images are metadata-stripped thumbnails. Inference uses the original and full-resolution transformed view.</p>'+transformControls(state)+'<div class="wb-runbar"><label class="field">Model<select id="wb-model">'+option('compact','Compact · current default',state.model||'compact')+option('dino','Plain DINO · explicit alternative',state.model)+'</select></label>'+button(state.submitting?'Submitting…':state.activeRun?'Test running…':'Run selected test','run','','class="primary" '+(state.submitting||state.activeRun||state.uncertain?'disabled':''))+'<span class="wb-note">Two predictions. No training or GPU rental.</span></div>'+(state.uncertain?'<div class="wb-warning" role="alert">Submission could not be confirmed. Do not start another test until saved records are checked. '+button('Check saved runs','reconcile')+'</div>':'')+'</section>'+runResult(active)+
 '<details class="wb-history"><summary>Saved tests for this image ('+list(state.runs).length+')</summary><div class="wb-history-list">'+list(state.runs).map(run=>button(label(run.model_id)+' · '+transformName(run.transform)+' · '+run.status+' · '+date(run.created_at),'select-run',run.id)).join('')+'</div>'+pages(state.runOffset||0,state.runTotal??list(state.runs).length,list(state.runs).length,'runs')+'</details>':'<p class="wb-empty">Select an existing image to inspect it. Stability is not accuracy.</p>');
}
export function reportsView(snapshot,state={}){
 const dataset=selectedDataset(snapshot,state);
 return heading('Evidence reports','Measured comparisons and saved tests, ready to inspect or share.',button('Refresh saved tests','refresh-history'))+
 '<section class="wb-report-card"><h2>Historical model comparison</h2><div class="wb-toolbar">'+datasetPicker(snapshot,state)+'<div class="actions">'+exportsForDataset(dataset)+'</div></div><p>Includes the selected source, denominators, checkpoint / seed aggregation, recorded provenance and limitations. No images or local paths.</p></section>'+
 '<section class="wb-report-card"><h2>Saved robustness tests</h2><p class="wb-note">Local source-image investigations—not new comparison-set accuracy measurements. Failed attempts remain visible.</p>'+(list(state.history).length?'<div class="wb-history-list">'+list(state.history).map(run=>'<article><div><h3>'+e(label(run.model_id))+' · '+e(transformName(run.transform))+'</h3><p>'+e(date(run.created_at))+' · '+e(run.status)+'</p></div><div class="actions">'+button('Inspect','history-item',run.id)+'<a class="wb-link" download href="/api/workbench/runs/'+enc(run.id)+'/export?format=html">HTML</a><a class="wb-link" download href="/api/workbench/runs/'+enc(run.id)+'/export?format=json">JSON</a></div></article>').join('')+'</div>':'<div class="wb-empty"><p>No robustness tests saved yet.</p>'+button('Open Robustness Lab','go-lab')+'</div>')+pages(state.historyOffset||0,state.historyTotal??list(state.history).length,list(state.history).length,'history')+'</section><p class="wb-note">Saved cases, notes and complete workspace backups remain under Tools.</p>';
}
