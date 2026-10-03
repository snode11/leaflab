'use strict';
const el = id => document.getElementById(id);
const canvas = el('photo'), ctx = canvas.getContext('2d');
let session, index = 0, image, active = 'concern', boxes = {concern:null,reference:null};
let start = null, started = 0, priorSeconds = 0, undoStack = [], loading = false;
const colors = {concern:'#f5b341',reference:'#44b8f0'};
async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Request failed.');
  return data;
}
function message(text) {el('message').textContent = text;}
function redraw() {
  if (!image) return;
  ctx.clearRect(0,0,canvas.width,canvas.height); ctx.drawImage(image,0,0);
  for (const [name,box] of Object.entries(boxes)) {
    if (!box) continue;
    const [x0,y0,x1,y1] = box;
    ctx.strokeStyle=colors[name];ctx.lineWidth=Math.max(2,canvas.width/180);
    ctx.strokeRect(x0*canvas.width,y0*canvas.height,(x1-x0)*canvas.width,(y1-y0)*canvas.height);
  }
  el('concern-state').textContent='Concern: '+(boxes.concern?'marked':'not marked');
  el('reference-state').textContent='Comparison: '+(boxes.reference?'marked':'not marked');
}
function choose(name) {
  active=name;
  for(const field of ['concern','reference']) el(field).classList.toggle('active',field===name);
}
function point(event) {
  const rect=canvas.getBoundingClientRect();
  return [Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width)),Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height))];
}
canvas.addEventListener('pointerdown',event=>{
  if(loading||!image)return;
  start=point(event);undoStack.push(structuredClone(boxes));canvas.setPointerCapture(event.pointerId);
});
canvas.addEventListener('pointermove',event=>{
  if(!start)return;
  const end=point(event);boxes[active]=[Math.min(start[0],end[0]),Math.min(start[1],end[1]),Math.max(start[0],end[0]),Math.max(start[1],end[1])];redraw();
});
canvas.addEventListener('pointerup',event=>{
  if(!start)return;
  const end=point(event);boxes[active]=[Math.min(start[0],end[0]),Math.min(start[1],end[1]),Math.max(start[0],end[0]),Math.max(start[1],end[1])];
  start=null;redraw();
  if(active==='concern')choose('reference');
});
canvas.addEventListener('pointercancel',()=>{start=null;boxes=undoStack.pop()||boxes;redraw();});
el('concern').onclick=()=>choose('concern');el('reference').onclick=()=>choose('reference');
el('undo').onclick=()=>{boxes=undoStack.pop()||boxes;redraw();};
el('clear').onclick=()=>{undoStack.push(structuredClone(boxes));boxes={concern:null,reference:null};redraw();};
async function loadImage(next) {
  if(loading)return;
  loading=true;el('save').disabled=true;message('');
  try {
    index=next;image=null;start=null;boxes={concern:null,reference:null};undoStack=[];priorSeconds=0;
    el('confirmed').checked=false;el('organ').value='';el('availability').value='';choose('concern');
    const item=session.items[index];
    const saved=await api('/api/annotation/'+encodeURIComponent(item.image_id));
    const photo=new Image();
    await new Promise((resolve,reject)=>{photo.onload=resolve;photo.onerror=()=>reject(new Error('Image could not be loaded; do not annotate.'));photo.src='/image/'+encodeURIComponent(item.image_id);});
    image=photo;canvas.width=photo.naturalWidth;canvas.height=photo.naturalHeight;
    if(saved){boxes={concern:saved.concern_box,reference:saved.reference_box};priorSeconds=saved.elapsed_seconds;el('organ').value=saved.organ_target;el('availability').value=saved.reference_status;message('Previously saved. Review before changing.');}
    redraw();started=performance.now();
    el('position').textContent=`Image ${index+1} of ${session.items.length}`;
    el('progress').textContent=`${session.items.filter(x=>x.saved).length} saved`;
    el('previous').disabled=index===0;el('skip').disabled=index===session.items.length-1;
  } catch(error){message(error.message);image=null;ctx.clearRect(0,0,canvas.width,canvas.height);}
  finally {loading=false;el('save').disabled=!image;}
}
el('previous').onclick=()=>loadImage(Math.max(0,index-1));el('skip').onclick=()=>loadImage(Math.min(session.items.length-1,index+1));
el('save').onclick=async()=>{
  if(!image||loading)return;
  if(!el('organ').value||!el('availability').value)return message('Choose the target and reference availability first.');
  if(!el('confirmed').checked)return message('Confirm your own review before saving.');
  const usable=el('availability').value==='usable';
  if(usable&&el('organ').value!=='leaf')return message('Usable pairs require a clear leaf target.');
  if(usable&&(!boxes.concern||!boxes.reference))return message('Mark both areas, or choose None / Uncertain.');
  el('save').disabled=true;
  try {
    const row={image_id:session.items[index].image_id,annotator_id:session.annotator_id,human_confirmed:true,
      organ_target:el('organ').value,reference_status:el('availability').value,
      concern_box:usable?boxes.concern:null,reference_box:usable?boxes.reference:null,
      elapsed_seconds:priorSeconds+(performance.now()-started)/1000};
    await api('/api/annotation',{method:'POST',headers:{'Content-Type':'application/json','X-Session-Token':session.token},body:JSON.stringify(row)});
    session.items[index].saved=true;
    if(index+1<session.items.length)await loadImage(index+1);
    else {message('Saved. All photographs viewed; check the saved count for skipped entries.');el('progress').textContent=`${session.items.filter(x=>x.saved).length} saved`;priorSeconds=row.elapsed_seconds;started=performance.now();}
  } catch(error){message(error.message);}
  finally{el('save').disabled=!image;}
};
(async()=>{
  try {session=await api('/api/session');el('identity').textContent='Annotator: '+session.annotator_id;
    if(!session.items.length)throw new Error('No images are prepared.');
    const first=session.items.findIndex(x=>!x.saved);await loadImage(first<0?0:first);
  }catch(error){message(error.message);el('save').disabled=true;}
})();
