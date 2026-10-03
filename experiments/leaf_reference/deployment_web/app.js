'use strict';
const $ = id => document.getElementById(id);
let info = null, data = null, busy = false, revision = 0, pending = null;
const label = value => value.replaceAll('_', ' ');

function controls() {
  $('run').disabled = busy || !data || !info?.ready;
  $('sample').disabled = busy || !info;
  $('upload').disabled = busy;
}
function clearResult() {
  $('result').hidden = true; $('empty-result').hidden = false;
  $('scores').replaceChildren(); $('views').replaceChildren();
}
function message(text, error = false) {
  $('message').textContent = text; $('message').className = error ? 'error' : '';
}
function reset() {
  revision++; pending?.abort(); pending = null; busy = false; data = null;
  $('upload').value = ''; $('photo').removeAttribute('src'); $('photo').hidden = true;
  $('photo-placeholder').hidden = false; clearResult(); message(''); controls();
}
function readFile(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader(); reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error('Could not read this image.')); reader.readAsDataURL(blob);
  });
}
async function choose(blob, sample = false) {
  const own = ++revision; clearResult(); data = null; controls();
  try {
    if (!blob || !blob.size || blob.size > 8 * 1024 * 1024) throw new Error('Choose a nonempty image under 8 MiB.');
    const url = await readFile(blob);
    if (own !== revision) return;
    const preview = new Image(); preview.src = url; await preview.decode();
    if (own !== revision) return;
    data = url.slice(url.indexOf(',') + 1); $('photo').src = url;
    $('photo').hidden = false; $('photo-placeholder').hidden = true;
    message(sample ? (info.sample_kind === 'source_training' ? 'Authenticated source-training example. Not a held-out result.' : 'Generated illustration: engineering demo only, not a disease photograph.') : 'Ready. No label is supplied to the model.');
  } catch (error) {
    if (own === revision) { data = null; $('photo').hidden = true; $('photo-placeholder').hidden = false; message(error.message, true); }
  } finally { if (own === revision) controls(); }
}
function render(result) {
  $('prediction').textContent = label(result.predicted_label);
  result.labels.forEach((name, i) => {
    const row = document.createElement('div'); row.className = 'score-row' + (name === result.predicted_label ? ' leading' : '');
    const title = document.createElement('span'); title.textContent = label(name);
    const track = document.createElement('div'); track.className = 'score-track';
    const fill = document.createElement('div'); fill.className = 'score-fill'; fill.style.width = `${result.scores[i] * 100}%`; track.append(fill);
    const score = document.createElement('span'); score.className = 'score-value'; score.textContent = `${(result.scores[i] * 100).toFixed(2)}%`;
    row.append(title, track, score); $('scores').append(row);
  });
  result.views.forEach(view => {
    const figure = document.createElement('figure'), img = document.createElement('img'), caption = document.createElement('figcaption');
    caption.textContent = view.kind === 'overview' ? 'Overview · actual resized input' : `Fixed input tile ${view.region_id + 1}`;
    img.src = view.image_data_url; img.alt = caption.textContent; figure.append(img, caption); $('views').append(figure);
  });
  $('runtime').textContent = `CPU · 2 threads · ${result.elapsed_seconds.toFixed(3)} s preparation + forward (upload decode/render excluded).${result.engineering_only ? ' Synthetic checkpoint: engineering output only.' : ''}`;
  $('result').hidden = false; $('empty-result').hidden = true;
}
$('upload').addEventListener('change', () => { if ($('upload').files[0]) choose($('upload').files[0]); });
$('reset').addEventListener('click', reset);
$('sample').addEventListener('click', async () => {
  const own = revision;
  try {
    const response = await fetch('/api/sample'); if (!response.ok) throw new Error('Example unavailable.');
    const blob = await response.blob(); if (own === revision) await choose(blob, true);
  } catch (error) { if (own === revision) message(error.message, true); }
});
$('run').addEventListener('click', async () => {
  if (busy || !data || !info?.ready) return;
  const own = ++revision; busy = true; pending = new AbortController(); clearResult(); controls(); message('Running the fixed ten-view classifier…');
  try {
    const response = await fetch('/api/predict', {method: 'POST', signal: pending.signal,
      headers: {'Content-Type': 'application/json', 'X-Deployment-Token': info.token}, body: JSON.stringify({image_base64: data})});
    const result = await response.json(); if (own !== revision) return;
    if (!response.ok) throw new Error(result.error || 'Prediction failed.');
    render(result); message('Prediction complete. Input inspection is not saliency.');
  } catch (error) { if (own === revision && error.name !== 'AbortError') { clearResult(); message(error.message, true); } }
  finally { if (own === revision) { busy = false; pending = null; controls(); } }
});
(async () => {
  try {
    const response = await fetch('/api/info'); if (!response.ok) throw new Error('Local model information unavailable.');
    info = await response.json(); const checkpoint = info.checkpoint;
    $('model-state').textContent = !checkpoint ? 'Setup only: no checkpoint loaded. Predictions are disabled.' : info.mode === 'engineering_only' ? 'Synthetic checkpoint — engineering demonstration only; no disease-performance claim.' : 'Local research checkpoint loaded. Three known diseases only; scores are uncalibrated.';
    $('model-state').className = 'notice' + (info.mode === 'engineering_only' ? ' engineering' : info.ready ? ' ready' : '');
    $('model-details').textContent = checkpoint ? `${checkpoint.model} · arm ${checkpoint.arm} · seed ${checkpoint.seed} · ${checkpoint.image_size}px · SHA-256 ${checkpoint.sha256}` : 'Start the local server with a verified final checkpoint.';
    $('sample').textContent = info.sample_kind === 'source_training' ? 'Load source-training example' : 'Load generated illustration';
  } catch (error) { message(error.message, true); $('model-state').textContent = 'Local server unavailable.'; }
  controls();
})();
