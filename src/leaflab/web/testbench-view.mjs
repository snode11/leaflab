import {escape as e,label,date,scoreRows} from './view.mjs';

export const VIEWS={original:'Original',encoding_control:'Encoding control',darker:'Darker · 0.85×',brighter:'Brighter · 1.15×',mild_blur:'Mild blur'};
const enc=encodeURIComponent;
const action=(text,kind,id='',disabled=false,css='')=>`<button type="button" data-bench="${kind}" data-id="${e(id)}" class="${css}" ${disabled?'disabled':''}>${e(text)}</button>`;
export const ready=model=>model?.available===true||model?.ready===true;
export const stepFor=(run,image,model,view)=>run?.steps?.find(s=>s.image_id===image&&s.model_id===model&&s.view_id===view);
const valid=step=>step?.status==='valid'&&step.prediction?.status==='success'&&typeof step.prediction.predicted_label==='string';
export function validateSelection(files){
 if(!files?.length)throw Error('Choose at least one image.');
 if(files.length>8)throw Error('Choose up to 8 images per check.');
 const accepted=[],rejected=[];
 for(const file of files){let reason='';
  if(!/\.(jpe?g|png|webp)$/i.test(file.name)||file.type&&!['image/jpeg','image/png','image/webp'].includes(file.type))reason='Use JPEG, PNG or WebP. Export HEIC to JPEG first.';
  else if(!Number.isSafeInteger(file.size)||file.size<=0||file.size>8*1024**2)reason='Choose a nonempty file up to 8 MiB.';
  if(reason)rejected.push({filename:file.name,reason});else accepted.push(file);
 }return {accepted,rejected};
}
export function modelSummary(run,image,model){
 const original=stepFor(run,image,model,'original'),control=stepFor(run,image,model,'encoding_control');
 const compared=['darker','brighter','mild_blur'].map(view=>stepFor(run,image,model,view)).filter(s=>valid(control)&&valid(s));
 return {changed:compared.filter(s=>s.prediction.predicted_label!==control.prediction.predicted_label).length,valid:compared.length,requested:3,
  pipelineChanged:valid(original)&&valid(control)?original.prediction.predicted_label!==control.prediction.predicted_label:null};
}
function disagreement(run,image){const originals=(run.models||[]).map(model=>stepFor(run,image,model,'original'));return originals.length===2&&originals.every(valid)?originals[0].prediction.predicted_label!==originals[1].prediction.predicted_label:null;}
export function orderedImages(run,order='differences'){
 const images=[...(run?.images||[])];
 if(order==='upload')return images;
 const rank=image=>{const rows=(run.steps||[]).filter(s=>s.image_id===image.image_id);if(rows.some(s=>s.status!=='valid'||!valid(s)))return 0;
  if(disagreement(run,image.image_id))return 1;
  if((run.models||[]).some(m=>modelSummary(run,image.image_id,m).changed>0))return 2;return 3;};
 return images.map((image,index)=>({image,index})).sort((a,b)=>rank(a.image)-rank(b.image)||a.index-b.index).map(row=>row.image);
}
function predictionView(step){
 if(step?.model_id==='qwen'&&step.status==='valid'&&step.prediction?.parse_status==='valid')return `<strong class="bench-label">${e(label(step.prediction.label))}</strong><p class="hint">Exact classifier output · not a verified diagnosis</p>`;
 if(!step)return '<p class="muted">Not attempted</p>';
 if(['pending','queued'].includes(step.status))return '<p class="muted">Waiting for the local worker</p>';
 if(step.status==='running')return '<p role="status">Processing image — the model may still be loading…</p>';
 if(!valid(step))return `<p class="bench-unavailable">${e(label(step.error||step.prediction?.error||step.status))} · prediction unavailable</p>`;
 return `<strong class="bench-label">${e(label(step.prediction.predicted_label))}</strong>`;
}
function modelView(run,image,model){
 const original=stepFor(run,image,model,'original'),summary=modelSummary(run,image,model);
 return `<section class="bench-model"><h3>${e(label(model))}</h3>${predictionView(original)}<p class="hint">Original prediction · not a confirmed diagnosis</p>
 <div class="bench-check-count">${summary.valid?`${summary.changed} changed / ${summary.valid} valid checks`:'Check comparison unavailable'}</div>
 <p class="hint">${summary.requested} requested checks · ${summary.requested-summary.valid} unavailable or unattempted</p>
 <p class="hint">Encoding control: ${summary.pipelineChanged===null?'unavailable':summary.pipelineChanged?'prediction changed during re-encoding':'same predicted class as original'}</p>
 <div class="bench-views">${Object.entries(VIEWS).map(([view,title])=>{const step=stepFor(run,image,model,view);return `<button data-bench="preview" data-id="${e(image)}" data-view="${view}" class="bench-view"><span>${e(title)}</span><small>${valid(step)?e(label(step.prediction.predicted_label)):e(label(step?.error||step?.status||'not_attempted'))}</small></button>`;}).join('')}</div>
 <details><summary>Uncalibrated scores & recorded model identity</summary>${scoreRows(original?.prediction).map(s=>`<div class="score"><span>${e(s.label)}</span><span>${s.value.toFixed(4)}</span></div>`).join('')}<pre>${e(JSON.stringify(original?.prediction?.identity||{},null,2))}</pre></details></section>`;
}
function qwenView(run,image,state){
 const children=(run.children||[]).filter(child=>child.images?.some(i=>i.image_id===image));
 const enabled=state.capabilities?.qwen?.runtime_verified===true&&ready(state.capabilities?.qwen);
 return `<section class="bench-qwen"><div><h3>Compare with Qwen</h3><p class="hint">Pretrained 4B · same original photo · separate local generation, up to 5 minutes. Not a correctness judge.</p></div>${action('Compare with Qwen','qwen',image,state.busy||!enabled||['queued','running'].includes(run.status)||(run.children||[]).some(c=>['queued','running'].includes(c.status)))}
 ${!enabled?'<p class="hint">Live Qwen classification unavailable until its own local runtime checks pass. Historical answers are only in Evidence.</p>':''}
 ${children.map(child=>`<article class="bench-child"><strong>Qwen · ${e(label(child.status))}</strong>${(child.steps||[]).map(step=>`${predictionView(step)}<details><summary>Raw response & identity</summary><pre>${e(JSON.stringify(step.prediction||{error:step.error},null,2))}</pre></details>`).join('')}${['queued','running'].includes(child.status)?action('Cancel Qwen','cancel-child',child.id):''}</article>`).join('')}</section>`;
}
function runView(state){
 const run=state.run;if(!run)return '';
 const counts=run.counts||{},total=counts.requested??run.steps?.length??0,done=(run.steps||[]).filter(s=>!['pending','running'].includes(s.status)).length;
 return `<section class="panel bench-results" aria-label="Recorded test"><div class="panel-header"><div><p class="eyebrow">RECORDED TEST · SAVED AUTOMATICALLY</p><h2>${e(run.title||'Image check')}</h2><p class="hint">${e(date(run.created_at))} · ${e(run.id)}</p></div><span class="chip">${e(label(run.status))}</span></div>
 <details><summary>Rename saved test</summary><form id="bench-title-form" class="bench-title-form"><label>Local title<input name="title" value="${e(run.title||'Image check')}" maxlength="200" required></label><button type="submit">Save title</button></form><p class="hint">This display-only title is omitted from exports. Recorded inputs and predictions never change.</p></details>\n <p role="status">${e(label(run.phase||run.status))} · ${done} / ${total} view results accounted for</p><progress max="${Math.max(1,total)}" value="${done}" aria-label="Test progress"></progress>
 <p class="hint">${counts.attempted??0} attempted · ${counts.valid??0} valid · ${counts.failed??0} failed · ${counts.cancelled??0} cancelled · ${counts.unattempted??0} unattempted. A failed or unfinished check is not stable.</p>
 <div class="actions">${['queued','running'].includes(run.status)?action('Cancel remaining work','cancel',run.id):action('Export HTML','export','html')+action('Export JSON','export','json')}<label class="bench-inline">Order<select id="bench-order"><option value="differences" ${state.order!=='upload'?'selected':''}>Differences first</option><option value="upload" ${state.order==='upload'?'selected':''}>Upload order</option></select></label></div>
 <label class="check"><input type="checkbox" id="bench-include-images" ${state.includeImages?'checked':''}>Include metadata-stripped images in export (up to 64 MiB). Share only images you have permission to share.</label>
 <p class="hint">Differences first: incomplete cases, original model differences, changed checks, then the rest. This is not an error-risk ranking.</p>
 ${orderedImages(run,state.order).map((image,index)=>{const diff=disagreement(run,image.image_id);return `<article class="bench-result-card"><div class="bench-image-heading"><img src="/api/testbench/images/${enc(image.image_id)}/preview" alt="Recorded input ${index+1}" loading="lazy"><div><h3>Photo ${(run.images||[]).indexOf(image)+1}</h3><span class="chip ${diff?'warn':''}">${diff===null?'Comparison unavailable':diff?'Models differ':'Models agree'}</span><p class="hint">${e(image.origin)} · ${e(image.width)} × ${e(image.height)}</p><p class="hint mono">${e(image.image_id)}</p></div></div><div class="bench-model-grid">${(run.models||[]).map(model=>modelView(run,image.image_id,model)).join('')}</div>${qwenView(run,image.image_id,state)}</article>`;}).join('')}
 <p class="banner">Agreement and stability do not prove correctness. These checks do not measure accuracy, disease severity or symptom location. Only this recorded input and recipe are represented.</p></section>`;
}
export function selectiveView(job){
 if(!job)return '';
 const result=job.result,status=result?.status||job.phase||job.status;
 const messages={predicted:'Supported check passed; unchanged Compact label.',withheld_scope:'Task scope not confirmed; no disease answer issued',withheld_uncertainty:'Insufficient classifier support; no disease answer issued',unavailable:'Check unavailable: no admitted operational calibration.',invalid_image:'Invalid image: no label issued.',failed:'Check failed: no label issued.',cancelled:'Check cancelled: no label issued.',interrupted:'Check interrupted: no label issued.'};
 // Never render label-like fields from an unsuccessful envelope, even in details.
 const evidence=result?{verification:result.verification,input_sha256:result.input_sha256,
  bank_id:result.bank_id,policy:result.policy,scope_identity:result.scope_identity,
  specialist_identity:result.specialist_identity,cosines:result.cosines,
  probabilities:result.probabilities,signals:result.signals,counts:result.counts,timings:result.timings,error:result.error}:{};
 return `<section class="panel bench-selective" aria-label="Supported-leaf check"><h2>Supported-leaf check</h2><p class="hint">Saved input ${e(job.image?.image_id||'')} · ${e(job.id)}</p><p role="status" aria-live="polite">${e(messages[status]||'Local check in progress; no label published yet.')}</p>${status==='predicted'?`<strong class="bench-label">${e(label(result.predicted_label))}</strong>`:''}<p class="hint">Not a diagnosis, healthy screening or treatment recommendation. Percentiles are not correctness probabilities.</p><details><summary>Uncalibrated evidence & recorded identity</summary><pre>${e(JSON.stringify(evidence,null,2))}</pre></details><div class="actions">${['queued','running'].includes(job.status)?action('Cancel check','cancel-selective',job.id):action('Export check HTML','export-selective','html')+action('Export check JSON','export-selective','json')}</div></section>`;
}
export function testbenchView(state){
 const selected=state.selection?.images||[],models=state.models||[],caps=state.capabilities?.models||{};
 return `<div class="page-heading"><div><p class="eyebrow">NEW-PHOTO CHECK · EXISTING CLASSIFIERS</p><h1>Check a leaf</h1><p class="subtitle">Choose photos, select a classifier, then run a local check. Results save automatically.</p></div><span class="chip">Private · on this device</span></div>
 <p class="banner">This runs the existing tomato-leaf classifiers. Guided student decisions are currently available only in the saved Demo, not for new uploads.</p>
 <section class="panel bench-start"><div class="bench-upload" id="bench-drop"><svg viewBox="0 0 48 48" aria-hidden="true"><rect x="7" y="7" width="34" height="34" rx="6" fill="none" stroke="currentColor" stroke-width="2"/><path d="m10 34 12-13 8 8 8-7M24 4v11m-4-4 4 4 4-4" fill="none" stroke="currentColor" stroke-width="2"/></svg><h2>Drop your photos here</h2><label class="bench-file">Choose photos<input id="bench-files" type="file" multiple accept="image/jpeg,image/png,image/webp" ${state.busy?'disabled':''}></label><p class="hint">Up to 8 photos · JPEG, PNG or WebP · 8 MiB / 20 MP each</p>${action('Try a sample','samples','',state.busy)}<p class="hint">Originals stay on this Mac and may retain camera metadata. Nothing is uploaded to a cloud.</p></div>
 <div class="bench-setup"><h3>Tomato leaf · 3 classes</h3><p>Early blight · Late blight · Leaf mold</p><p class="hint">These models are not validated for other photos; healthy or unfamiliar images are not reliably rejected.</p><fieldset><legend>Local specialist checks</legend>${['compact','dino'].map(model=>`<label class="check"><input type="checkbox" data-bench-model="${model}" ${models.includes(model)?'checked':''} ${state.busy||!ready(caps[model])?'disabled':''}><span>${e(label(model))}<small>${ready(caps[model])?'Local assets present · verified when run':'Unavailable on this device'}</small></span></label>`).join('')}</fieldset><p class="hint">Original + encoding control + three mild checks. Models remain separate; no combined answer.</p>${action(state.busy?'Working…':'Check images','run','',state.busy||!selected.length||!models.length||!!state.pending,'primary')}<p class="hint">Your results save automatically. Browsing never starts a model.</p></div></section>
 ${state.loading?'<p role="status">Loading local records…</p>':''}
 ${state.error?`<p role="alert" class="banner bench-error">${e(state.error)}</p>`:''}
 ${state.pending?`<section class="banner"><p>A request could not be confirmed. Check its saved command before submitting again; no duplicate has been sent.</p>${action('Check pending request','reconcile','',state.busy)}</section>`:''}
 ${(state.rejected||[]).length?`<section class="banner"><strong>These files were not imported</strong><ul>${state.rejected.map(r=>`<li>${e(r.filename)}: ${e(r.reason||r.error)}</li>`).join('')}</ul></section>`:''}
 ${(state.samples||[]).length?`<section class="panel"><h2>Choose an existing sample</h2><p class="hint">Recorded source-training examples; not a new accuracy test.</p><div class="actions">${state.samples.map((s,i)=>`<label class="check"><input type="checkbox" data-bench-sample="${e(s.id||s.item_id)}" ${(state.sampleIds||[]).includes(s.id||s.item_id)?'checked':''} ${state.busy?'disabled':''}>${e(s.title||`Sample ${i+1}`)}</label>`).join('')}${action('Use selected samples','import-samples','',state.busy||!state.sampleIds?.length)}</div></section>`:''}
 ${selected.length?`<section class="panel"><div class="panel-header"><h2>${selected.length} photo${selected.length===1?'':'s'} ready</h2>${action('Clear selection','clear','',state.busy)}</div><div class="bench-selection">${selected.map((image,index)=>`<figure><img src="/api/testbench/images/${enc(image.image_id||image.id)}/preview" alt="Selected photo ${index+1}"><figcaption>${e(image.filename||`Photo ${index+1}`)}</figcaption></figure>`).join('')}</div><p class="hint">Changing the selection does not replace a previously recorded test.</p></section>`:''}
 ${state.preview?`<section class="panel bench-preview"><div class="panel-header"><h2>${e(VIEWS[state.preview.view_id]||'Recorded view')}</h2>${action('Close preview','close-preview')}</div><img src="${e(state.preview.url||`data:${state.preview.mime};base64,${state.preview.image_base64}`)}" alt="${e(VIEWS[state.preview.view_id]||'Recorded view')} of recorded photo"><p class="hint">Display thumbnail, not the exact model tensor. Full-view identity is recorded.</p></section>`:''}
 <details class="panel bench-selective-action"><summary>Advanced: one-photo supported-leaf check</summary><p id="selective-readiness" class="hint">${e(state.capabilities?.selective?.reason||'No operational policy admitted. Saving a check records unavailability; no model runs.')}</p><button type="button" data-bench="selective" data-id="${e(selected[0]?.image_id||'')}" aria-describedby="selective-readiness" ${selected.length!==1||state.busy||state.pending||state.capabilities?.worker_busy||['queued','running'].includes(state.selective?.status)||['queued','running'].includes(state.run?.status)?'disabled':''}>Check supported leaf</button><p class="hint">Choose exactly one photo. No scope-safe prediction is available until independent calibration and native acceptance are admitted.</p></details>
 ${selectiveView(state.selective)}
 ${runView(state)}`;
}
export function savedTestsView(state){return `<div class="page-heading"><div><p class="eyebrow">ON THIS DEVICE</p><h1>Saved tests</h1><p class="subtitle">Every attempt is preserved, including failed, cancelled and unfinished checks. Reopening never runs a model.</p></div>${action('Refresh','refresh-saved','',state.loading)}</div>${state.loading?'<p role="status">Loading saved tests…</p>':''}${state.error?`<p role="alert">${e(state.error)}</p>`:''}${(state.runs||[]).map(run=>`<article class="panel"><div class="panel-header"><div><h2>${e(run.title||'Image check')}</h2><p class="hint">${e(date(run.created_at))} · ${run.images?.length??0} photos · ${e(run.kind)}</p></div><span class="chip">${e(label(run.status))}</span></div>${action('Open saved test','open-run',run.id)}</article>`).join('')||'<section class="panel"><h2>No tests yet</h2><p>Check a photo to create your first saved result.</p></section>'}${state.hasMore?action('More saved tests','more-saved'):''}<section class="panel"><h2>Saved supported-leaf checks</h2>${(state.selectiveJobs||[]).map(job=>`<article><p>${e(date(job.created_at))} · ${e(label(job.result?.status||job.status))}</p>${action('Open saved check','open-selective',job.id)}</article>`).join('')||'<p>No saved supported-leaf checks.</p>'}${state.selectiveMore?action('More saved checks','more-selective'):''}</section>`;}
