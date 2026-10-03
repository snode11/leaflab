'use strict';
const $ = id => document.getElementById(id);
const names = {early_blight:'Early blight',late_blight:'Late blight',leaf_mold:'Leaf mold'};
const policyNames = {learned:'Learned decision policy',random:'Random',fixed:'Fixed order',preview_contrast:'Preview contrast'};
let info, encoded = '', busy = false, trace = null, automaticTrace = null, stepIndex = 0;
let selectedRegions = [], photoURL = null;

function message(text, error = false) { $('message').textContent = text; $('message').classList.toggle('error', error); }
function controls() {
  const allowed = Boolean(info?.ready && encoded && !busy);
  $('run').disabled = !allowed; $('compare').disabled = !allowed;
  $('manual-run').disabled = !(allowed && trace && stepIndex < 3 && selectedRegions.length === 2);
  $('upload').disabled = busy; $('sample').disabled = busy; $('policy').disabled = busy; $('adaptive').disabled = busy;
  $('automatic-return').disabled = busy;
  document.querySelectorAll('#region-picker button, #step-list button').forEach(button => { button.disabled = busy; });
}
function resetResults() {
  trace = null; automaticTrace = null; stepIndex = 0; selectedRegions = [];
  $('result').hidden = true; $('empty-result').hidden = false; $('automatic-return').hidden = true;
  $('overlay-a').hidden = true; $('overlay-b').hidden = true;
  $('comparison').replaceChildren(); $('trace-mode').textContent = 'Waiting for an inspection';
  renderPicker(); controls();
}
async function loadPhoto(blob, kind) {
  busy = true; encoded = ''; resetResults();
  const image = $('photo'); image.hidden = true; $('photo-placeholder').hidden = false;
  $('sample-kind').textContent = 'No photograph loaded';
  if (photoURL) { URL.revokeObjectURL(photoURL); photoURL = null; }
  try {
    if (blob.size > 8 * 1024 * 1024) throw new Error('Choose an image smaller than 8 MiB.');
    const data = await new Promise((resolve,reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = reject; reader.readAsDataURL(blob); });
    photoURL = URL.createObjectURL(blob);
    await new Promise((resolve,reject) => { image.onload = resolve; image.onerror = () => reject(new Error('This image could not be displayed.')); image.src = photoURL; });
    encoded = data.split(',')[1]; image.hidden = false; $('photo-placeholder').hidden = true;
    $('sample-kind').textContent = kind; message('');
  } finally { busy = false; controls(); }
}
async function inspect(options) {
  const response = await fetch('/api/investigate', {method:'POST',headers:{'Content-Type':'application/json','X-Investigator-Token':info.token},body:JSON.stringify({image_base64:encoded,seed:0,max_steps:3,...options})});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Inspection failed.');
  return data.trace;
}
async function perform(options, manual = false) {
  busy = true; controls(); message('Inspecting on this laptop… No photograph is being uploaded to a provider.');
  try {
    const result = await inspect(options); trace = result;
    if (!manual) automaticTrace = result;
    $('automatic-return').hidden = !manual || !automaticTrace;
    stepIndex = 0; selectedRegions = []; renderTrace(); renderPicker();
    message('Inspection complete. Select a step to replay its actual regions and class scores.');
  } catch (error) { message(error.message, true); }
  finally { busy = false; controls(); }
}
function renderPicker() {
  if (!info) return;
  $('region-picker').replaceChildren();
  info.boxes.forEach((box, index) => {
    const button = document.createElement('button'); button.textContent = index + 1;
    button.setAttribute('aria-label', `Region ${index+1}: row ${Math.floor(index/3)+1}, column ${index%3+1}`);
    button.setAttribute('aria-pressed', String(selectedRegions.includes(index)));
    button.onclick = () => { selectedRegions = selectedRegions.includes(index) ? selectedRegions.filter(x=>x!==index) : [...selectedRegions.slice(-1),index]; renderPicker(); controls(); showManualOverlay(); };
    $('region-picker').append(button);
  });
}
function overlay(box, suffix) {
  const element = $('overlay-'+suffix); element.hidden = !box;
  if (box) { element.style.left = `${box[0]*100}%`; element.style.top = `${box[1]*100}%`; element.style.width = `${(box[2]-box[0])*100}%`; element.style.height = `${(box[3]-box[1])*100}%`; }
}
function showManualOverlay() { overlay(info.boxes[selectedRegions[0]], 'a'); overlay(info.boxes[selectedRegions[1]], 'b'); }
function drawCrop(box, suffix, regionId) {
  const canvas = $('crop-'+suffix), context = canvas.getContext('2d'); context.clearRect(0,0,224,224);
  if (box) {
    const photo = $('photo'); context.drawImage(photo, box[0]*photo.naturalWidth, box[1]*photo.naturalHeight, (box[2]-box[0])*photo.naturalWidth, (box[3]-box[1])*photo.naturalHeight, 0,0,224,224);
    $('crop-'+suffix+'-caption').textContent = `${suffix.toUpperCase()} · Region ${regionId+1}`;
  } else $('crop-'+suffix+'-caption').textContent = `${suffix.toUpperCase()} · Not acquired`;
}
function renderTrace() {
  $('empty-result').hidden = true; $('result').hidden = false;
  $('trace-mode').textContent = trace.manual ? 'Manual branch · not benchmark evidence' : 'Automatic · recorded inference';
  $('step-list').replaceChildren();
  trace.steps.forEach((step,index) => { const button = document.createElement('button'); button.textContent = index ? `Pair ${index}` : 'First look'; button.classList.toggle('active', index === stepIndex); button.setAttribute('aria-current',index===stepIndex?'step':'false'); button.onclick=()=>{stepIndex=index;selectedRegions=[];renderTrace();renderPicker();controls();}; $('step-list').append(button); });
  const step = trace.steps[stepIndex];
  $('step-name').textContent = stepIndex ? `INSPECTION ${stepIndex} OF ${trace.steps.length-1}` : 'INITIAL WHOLE-IMAGE VIEW';
  $('prediction').textContent = names[step.predicted_label];
  const sorted = [...step.scores].sort((a,b)=>b-a); $('ambiguity').hidden = sorted[0]-sorted[1] >= .15;
  $('score-list').replaceChildren();
  step.scores.forEach((score,index)=>{const row=document.createElement('div');row.className='score-row'+(trace.labels[index]===step.predicted_label?' leading':'');const name=document.createElement('span');name.textContent=names[trace.labels[index]];const track=document.createElement('div');track.className='score-track';const fill=document.createElement('div');fill.className='score-fill';fill.style.width=`${score*100}%`;track.append(fill);const value=document.createElement('span');value.className='score-value';value.textContent=`${(score*100).toFixed(1)}%`;row.append(name,track,value);$('score-list').append(row);});
  ['a','b'].forEach((suffix,index)=>{overlay(step.boxes[index],suffix);drawCrop(step.boxes[index],suffix,step.region_ids[index]);});
  $('pair-count').textContent=trace.steps.length-1; $('crop-count').textContent=trace.unique_regions.length; $('latency').textContent=`${trace.elapsed_seconds.toFixed(2)} s`;
  const stopText={budget_exhausted:'Stopped at the inspection budget.',nonpositive_utility:'Stopped because the selector predicted no positive benefit from another pair.',manual_complete:'Completed the requested manual branch.'};
  $('stop-reason').textContent=stopText[trace.stop_reason];
}
$('upload').onchange=async event=>{if(!event.target.files.length)return;try{await loadPhoto(event.target.files[0],'Your photograph · held in memory');}catch(error){message(error.message,true);}};
$('sample').onclick=async()=>{try{const response=await fetch('/api/sample');if(!response.ok)throw new Error('Example unavailable.');await loadPhoto(await response.blob(),info.sample_kind==='generated'?'Generated illustration · not a disease photo':'Source-training example · not a test image');}catch(error){message(error.message,true);}};
$('run').onclick=()=>perform({policy:$('policy').value,stop_on_nonpositive:$('adaptive').checked});
$('manual-run').onclick=()=>{const pair=[...selectedRegions].sort((a,b)=>a-b);const pairId=info.pairs.findIndex(p=>p[0]===pair[0]&&p[1]===pair[1]);const prefix=trace.steps.slice(1,stepIndex+1).map(s=>s.pair_id);if(prefix.includes(pairId)){message('That pair is already in this branch. Select a different pair.',true);return;}perform({policy:trace.policy,manual_pairs:[...prefix,pairId],stop_on_nonpositive:false},true);};
$('automatic-return').onclick=()=>{trace=automaticTrace;stepIndex=0;selectedRegions=[];$('automatic-return').hidden=true;renderTrace();renderPicker();controls();};
$('compare').onclick=async()=>{
  busy=true;controls();$('comparison').replaceChildren();
  const table=document.createElement('table');table.className='comparison-table';const head=document.createElement('tr');['Selection policy','Final choice','Unique crops','Time'].forEach(text=>{const th=document.createElement('th');th.textContent=text;head.append(th);});table.append(head);$('comparison').append(table);
  try{for(const policy of ['learned','preview_contrast','fixed','random']){message(`Comparing ${policyNames[policy].toLowerCase()}…`);const result=await inspect({policy,stop_on_nonpositive:false});const row=document.createElement('tr');[policyNames[policy],names[result.predicted_label],String(result.unique_regions.length),`${result.elapsed_seconds.toFixed(2)} s`].forEach(text=>{const cell=document.createElement('td');cell.textContent=text;row.append(cell);});table.append(row);}message('Four fixed-budget runs complete. These are per-photo outputs, not accuracy estimates.');}catch(error){message(error.message,true);}finally{busy=false;controls();}
};
async function start(){try{const response=await fetch('/api/info');if(!response.ok)throw new Error('The local server is unavailable.');info=await response.json();const banner=$('model-state');if(info.mode==='setup'){banner.textContent='Setup needed — no trained Investigator checkpoint is loaded. You can explore the interface, but predictions are disabled.';}else if(info.mode==='engineering_only'){banner.classList.add('engineering');banner.textContent='Engineering checkpoint — trained on generated test images only. Scores below test the software, not tomato-disease accuracy.';}else{banner.classList.add('ready');banner.textContent=`Source-training checkpoint · ${info.checkpoint.classifier_epochs} classifier epoch(s) + ${info.checkpoint.selector_epochs} selector epoch(s). Experimental scores, not validated field accuracy.`;}renderPicker();controls();}catch(error){message(error.message,true);$('model-state').textContent='Local connection unavailable. Start the demo server and reload.';}}
start();
