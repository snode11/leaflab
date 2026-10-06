import {escape as e,date,label} from './view.mjs';

const active=job=>['queued','running'].includes(job?.status);
const button=(text,kind,id='',disabled=false,primary=false)=>`<button data-description="${kind}" data-id="${e(id)}" ${disabled?'disabled':''} class="${primary?'primary':''}">${e(text)}</button>`;
const preview=image=>`/api/descriptions/images/${encodeURIComponent(image.image_id)}/preview`;
export function validatePhoto(file){
  if(!file||!/^.+\.(jpe?g|png|webp)$/i.test(file.name||'')||(file.type&&!['image/jpeg','image/png','image/webp'].includes(file.type)))return 'Use JPEG, PNG or WebP. Export HEIC to JPEG first.';
  if(!Number.isSafeInteger(file.size)||file.size<=0||file.size>8*1024**2)return 'Choose a nonempty photo up to 8 MiB.';
  return null;
}
export function jobMessage(job){
  if(active(job)&&(job.cancel_requested||job.phase==='stopping'))return 'Stopping — waiting for the worker to close.';
  if(job?.status==='queued')return 'Waiting for the local worker.';
  if(job?.status==='running'&&job.phase==='finalizing')return 'Saving the description and closing the worker.';
  if(job?.status==='running')return 'Loading model and describing your photo. The first request can take a while.';
  if(job?.status==='completed')return 'Description saved on this device.';
  if(job?.status==='cancelled')return 'Cancelled. This attempt is saved; no description was completed.';
  if(job?.status==='interrupted')return 'Interrupted. This attempt is saved and will not rerun automatically.';
  if(job?.status==='failed')return 'Description did not complete. This attempt is saved.';
  return '';
}
function readinessMessage(readiness){
  if(!readiness)return 'Checking local model availability…';
  if(readiness.worker_busy)return 'Another local task is using the worker. You can still open saved descriptions.';
  const messages={unsupported_platform:'Live description requires a supported Apple Silicon Mac with MPS. Saved descriptions work without a model.',missing_dependencies:'The local Qwen runtime is not installed. Saved descriptions remain available.',missing_assets:'Qwen model files are missing on this device. Saved descriptions remain available.',backend_refused:'This device did not pass the saved Qwen runtime check. Live description is unavailable.',available_unverified:'Local model files are present. Device execution will be checked when you press Describe.',backend_accepted:'The retained Qwen runtime check passed. The current request is verified when it runs.'};
  return messages[readiness.status]||(readiness.can_describe?'Local Qwen model available.':'Live description is unavailable on this device.');
}
function errors(state){return `${state.error?`<p class="banner description-error" role="alert">${e(state.error)}</p>`:''}${state.pending?`<section class="banner"><p>A request has not been confirmed. Check its saved command before another import or description; no duplicate will be sent.</p>${button('Check pending request','reconcile','',state.busy)}</section>`:''}`;}
function resultView(state){
  const job=state.job;
  if(!job)return '<section class="panel description-result description-empty"><p class="eyebrow">VISIBLE CONTENT · NOT A CLASSIFIER</p><h2>Your description will appear here</h2><p>Choose one photo, then press Describe. No label or prompt is needed.</p><p class="hint">The AI describes what it sees. It does not verify identities, diagnose conditions or establish correctness.</p></section>';
  const text=job.status==='completed'&&typeof job.result?.text==='string'?job.result.text:null;
  return `<section class="panel description-result" aria-label="Recorded description"><div class="panel-header"><h2>Saved attempt</h2><span class="chip">${e(label(job.status))}</span></div>${job.image?`<img class="description-recorded-photo" src="${preview(job.image)}" alt="Photo belonging to this recorded attempt">`:''}<p role="status">${e(jobMessage(job))}</p>
    ${text!==null?`<p class="description-ai-note">AI-generated description · may contain mistakes.</p><div class="description-text">${e(text)}</div><div class="actions">${button('Copy description','copy')}</div>${state.copyFallback?`<label class="field">Select and copy description<textarea id="description-copy" readonly rows="7">${e(text)}</textarea></label>`:''}`:''}
    ${active(job)?button(job.cancel_requested?'Stopping…':'Cancel','cancel',job.id,job.cancel_requested||state.cancelling):''}
    ${job.error?`<p class="hint description-error">${e(typeof job.error==='string'?job.error:job.error.message||job.error.code||'The attempt did not complete.')}</p>`:''}
    <details><summary>Recorded model, photo and timing</summary><dl class="description-identity"><dt>Model</dt><dd>${e(job.profile?.model_id||'Qwen')}</dd><dt>Created</dt><dd>${e(date(job.created_at))}</dd><dt>Finished</dt><dd>${e(job.finished_at?date(job.finished_at):'Not finished')}</dd><dt>Photo ID</dt><dd>${e(job.image?.image_id||job.request?.image_id||'Unavailable')}</dd><dt>Elapsed</dt><dd>${Number.isFinite(job.result?.elapsed_seconds)?e(job.result.elapsed_seconds)+' seconds':'Not recorded'}</dd></dl><p class="hint">${e((job.result?.limitations||[]).join(' '))}</p></details></section>`;
}
export function descriptionView(state){
  const locked=state.busy||!!state.pending||active(state.job), image=state.selection;
  return `<div class="page-heading"><div><p class="eyebrow">PRIVATE VISUAL AI</p><h1>Describe image</h1><p class="subtitle">Turn a photo into a useful description. Choose, describe, copy — saved automatically.</p></div><span class="chip">On this device</span></div>${errors(state)}
    <div class="description-grid"><section class="panel description-input"><div id="description-drop" class="description-drop">${image?`<img class="description-selection-photo" src="${preview(image)}" alt="Selected photo, ready to describe">`:'<div class="description-photo-placeholder" aria-hidden="true">↗</div>'}<h2>${image?'Photo ready':'Start with one photo'}</h2><label class="description-file">${image?'Choose another photo':'Choose photo'}<input id="description-file" type="file" accept="image/jpeg,image/png,image/webp" ${locked?'disabled':''}></label><p class="hint">Or drop one photo here · JPEG, PNG, WebP · 8 MiB / 20 MP</p></div>
    ${button(state.busy?'Working…':'Describe','describe','',locked||!image||!state.readiness?.can_describe||state.readiness?.worker_busy,true)}<p class="hint" role="status">${e(readinessMessage(state.readiness))}</p><p class="hint">Originals stay on this device and may retain camera metadata.</p><p class="hint">Saved descriptions retain their photos even if the Library case is removed.</p></section>${resultView(state)}</div>
    <section class="description-history-link"><h2>Saved descriptions</h2><p>Reopen completed, failed or cancelled attempts without running a model.</p>${button('Open saved descriptions','history')}</section>`;
}
export function savedDescriptionsView(state){return `<div class="page-heading"><div><p class="eyebrow">ON THIS DEVICE</p><h1>Saved descriptions</h1><p class="subtitle">Every attempt is kept. Opening a result never loads a model or reruns it.</p></div>${button('Refresh','refresh-saved','',state.loading)}</div>${errors(state)}${state.loading?'<p role="status">Loading saved descriptions…</p>':''}<div class="description-saved-list">${(state.jobs||[]).length?(state.jobs||[]).map(job=>`<article class="panel description-saved-card">${job.image?`<img src="${preview(job.image)}" alt="Saved photo" loading="lazy">`:''}<div><h2>${e(job.status==='completed'?'Photo description':'Description attempt')}</h2><p class="hint">${e(date(job.created_at))}</p><span class="chip">${e(label(job.status))}</span><p class="description-excerpt">${e(job.status==='completed'?(job.result?.text||'').slice(0,180):jobMessage(job))}</p>${button('Open saved attempt','open-saved',job.id)}</div></article>`).join(''):'<section class="panel"><h2>No descriptions yet</h2><p>Describe a photo to save your first result.</p></section>'}</div>${state.hasMore?button('More saved descriptions','more-saved','',state.loading):''}`;}
export async function copyRecorded(job,write){
  if(job?.status!=='completed'||typeof job.result?.text!=='string')throw Error('Only a completed description can be copied.');
  try{await write(job.result.text);return {copied:true,fallback:false};}catch{return {copied:false,fallback:true};}
}
