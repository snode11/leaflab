'use strict';
const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name="session-token"]').content;
let uploadId = null, record = null, busy = false, generation = 0, original = null, drag = null;
const label = value => value.replaceAll('_', ' ');
async function api(path, payload = {}) {
  const response = await fetch('/api/' + path, {method:'POST', headers:{'Content-Type':'application/json','X-Session-Token':token},body:JSON.stringify(payload)});
  const value = await response.json();
  if (!response.ok) throw new Error(value.error || 'Request failed.');
  return value;
}
function status(message, error=false) { $('status').textContent=message; $('status').className=error?'error':''; }
function controls() {
  $('analyze').disabled=busy||!uploadId||!!record?.baseline;
  $('focus').disabled=busy||!record?.baseline||record.focus_attempts>=2;
  $('undo').disabled=busy||!record?.baseline;
  $('export').disabled=busy||!record?.baseline;
  $('upload').disabled=busy;
}
function scores(target, result) {
  target.replaceChildren();
  if (!result) return;
  const title=document.createElement('p'); title.className='prediction';title.textContent=label(result.predicted_label);target.append(title);
  result.labels.forEach((name,index)=>{
    const row=document.createElement('div');row.className='score-row';
    const text=document.createElement('span');text.textContent=label(name);
    const bar=document.createElement('progress');bar.max=1;bar.value=result.scores[index];bar.setAttribute('aria-label',label(name));
    const value=document.createElement('span');value.textContent=(result.scores[index]*100).toFixed(1)+'%';row.append(text,bar,value);target.append(row);
  });
  const timing=document.createElement('p');timing.className='hint';timing.textContent=`CPU · ${result.timing_ms.toFixed(1)} ms · uncalibrated`;target.append(timing);
}
function renderViews(target, views) {
  target.replaceChildren();
  for (const view of views) {
    const figure=document.createElement('figure');
    const image=document.createElement('img');image.src=view.image_data_url;
    image.alt=`Actual ${view.kind} classifier input, ${view.width} by ${view.height}`;
    const caption=document.createElement('figcaption');
    caption.textContent=`${view.region_id===null?'Whole image':'Tile '+(view.region_id+1)} · ${view.width}×${view.height}`;
    figure.append(image,caption);target.append(figure);
  }
}
async function refresh(epoch) {
  const next=await api('export');if(epoch!==generation)return;
  record=next;scores($('baseline'),record.baseline?.result);
  const active=record.events.find(e=>e.event_id===record.active_event_id&&e.kind==='focus');
  scores($('focus-result'),active?.result);
  if(active?.disagreement){const note=document.createElement('p');note.className='disagreement';note.textContent='Focus disagrees with the baseline. Neither result replaces the other.';$('focus-result').append(note);}
  $('focus-views').replaceChildren();
  if(active){const preview=await api('preview',{event_id:active.event_id});if(epoch!==generation)return;renderViews($('focus-views'),preview.previews);}
  $('attempts').textContent=`${record.focus_attempts} of 2 focus attempts used. Failed attempts count.`;
  $('history').textContent=record.events.map(e=>`${e.sequence+1}. ${e.kind} — ${e.status}`).join(' · ');
  $('provenance').textContent=JSON.stringify(record.model,null,2);
  $('input-recipe').textContent=JSON.stringify(record.model.preprocess_identity);
  $('reference-relationship').textContent=record.model.reference_relationship || 'References use the frozen feature recipe; labels do not alter the prediction.';
  $('reference-status').textContent=({ready:'Training-only references. Unknown upload groups cannot be excluded except by exact byte match.',unavailable:'Reference bank unavailable. This workflow is incomplete.',error:'Reference bank error. Prediction remains separate; references unavailable.',incomplete:'Insufficient eligible references after group/exact-copy exclusion.',not_requested:'References have not been requested.'})[record.reference_status];
  $('references').replaceChildren();
  for(const card of record.references){
    const node=document.createElement('div');node.className='reference';
    const heading=document.createElement('strong');heading.textContent=label(card.label);
    const provenance=document.createElement('p');provenance.textContent=`${card.source} · train · cosine ${card.similarity.toFixed(3)}`;
    node.append(heading,provenance);$('references').append(node);
    try{const image=await api('reference',{image_id:card.image_id});if(epoch!==generation)return;const img=document.createElement('img');img.src=image.preview;img.alt=`Training reference: ${label(card.label)}`;node.prepend(img);}
    catch{const missing=document.createElement('p');missing.textContent='Reference image unavailable — incomplete workflow.';node.append(missing);}
  }
  controls();
}
async function work(action) {
  if(busy)return;const epoch=generation;busy=true;controls();status('Working locally… Please wait. Reset can discard this session.');
  try{await action(epoch);if(epoch===generation){await refresh(epoch);status('Ready. Review all scores and limitations before interpreting a result.');}}
  catch(error){if(epoch===generation){status(error.message,true);await refresh(epoch).catch(()=>{});}}
  finally{busy=false;controls();}
}
function bounds(){return ['left','top','right','bottom'].map(id=>Number($(id).value));}
function draw(){if(!original)return;const canvas=$('canvas');canvas.width=original.width;canvas.height=original.height;const ctx=canvas.getContext('2d');ctx.drawImage(original,0,0);const [l,t,r,b]=bounds();ctx.strokeStyle='#efb24f';ctx.lineWidth=Math.max(2,original.width/180);ctx.strokeRect(l*canvas.width,t*canvas.height,(r-l)*canvas.width,(b-t)*canvas.height);}
$('upload').addEventListener('change',()=>{const file=$('upload').files[0];if(!file)return;work(async epoch=>{
  if(file.size>8*1024*1024)throw new Error('Image exceeds 8 MiB.');
  const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(file);});
  const result=await api('upload',{image:data});if(epoch!==generation)return;uploadId=result.upload_id;
  original=new Image();original.src=result.preview;await original.decode();if(epoch!==generation)return;draw();$('empty').hidden=true;
  renderViews($('input-views'),result.model_previews);
});});
$('analyze').onclick=()=>work(()=>api('baseline',{upload_id:uploadId}));
$('focus').onclick=()=>work(()=>api('focus',{upload_id:uploadId,parent_event_id:record.events.at(-1).event_id,box:bounds()}));
$('undo').onclick=()=>work(()=>api('undo',{upload_id:uploadId}));
$('reset').onclick=async()=>{generation++;uploadId=null;record=null;original=null;await api('reset');$('canvas').getContext('2d').clearRect(0,0,$('canvas').width,$('canvas').height);$('empty').hidden=false;$('upload').value='';$('input-views').replaceChildren();$('focus-views').replaceChildren();await refresh(generation);status('Session reset. Load a new image.');controls();};
$('export').onclick=async()=>{try{const data=await api('export');const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='leaf-inspection-session.json';a.click();URL.revokeObjectURL(url);}catch(error){status(error.message,true);}};
['left','top','right','bottom'].forEach(id=>$(id).addEventListener('input',draw));
function point(event){const rect=$('canvas').getBoundingClientRect();return [Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width)),Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height))];}
$('canvas').onpointerdown=event=>{if(!original)return;drag=point(event);$('canvas').setPointerCapture(event.pointerId);};
$('canvas').onpointermove=event=>{if(!drag)return;const end=point(event);const box=[Math.min(drag[0],end[0]),Math.min(drag[1],end[1]),Math.max(drag[0],end[0]),Math.max(drag[1],end[1])];['left','top','right','bottom'].forEach((id,i)=>$(id).value=box[i].toFixed(4));draw();};
$('canvas').onpointerup=()=>{drag=null;};
