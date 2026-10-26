// Human-only review UI. No model, network request, mask proposal or auto-accept.
export function nativePoint(x,y,rect,size){
  if(!rect.width||!rect.height||x<rect.left||y<rect.top||x>=rect.left+rect.width||y>=rect.top+rect.height)throw Error('Click inside the image.');
  return [Math.min(size[0]-1,Math.floor((x-rect.left)*size[0]/rect.width)),Math.min(size[1]-1,Math.floor((y-rect.top)*size[1]/rect.height))];
}
export function decision(id,value,points,diseaseReviewed,uncertainty){
  if(!['accept','reject'].includes(value)||!uncertainty.trim())throw Error('Write any uncertainty, or “none observed”.');
  if(value==='accept'&&(points.length<3||!diseaseReviewed))throw Error('Trace the whole leaf and confirm the disease annotation first.');
  return {id,decision:value,leaf_polygons:value==='accept'?[points.map(p=>[...p])]:[],disease_reviewed:diseaseReviewed,uncertainty:uncertainty.trim()};
}
export function exportReview(queue,sha,reviewer,reviews){
  if(!reviewer.trim())throw Error('Enter the name of the person who actually reviewed these masks.');
  if(queue.items.some(x=>!reviews[x.id]))throw Error('Accept or reject every image before exporting.');
  return {queue_sha256:sha,reviewer:reviewer.trim(),reviewer_type:'human',items:queue.items.map(x=>reviews[x.id])};
}

export function mount(document){
  const {queue,queue_sha256,images}=JSON.parse(document.querySelector('#packet').textContent);
  const $=id=>document.getElementById(id),select=$('case'),image=$('original'),mask=$('disease'),svg=$('outline');
  const storageKey='leaflab-mask-review-'+queue_sha256;let reviews={},points=[],index=0;
  try{const saved=JSON.parse(localStorage.getItem(storageKey)||'{}');reviews=saved.reviews||{};$('reviewer').value=saved.reviewer||'';}catch{}
  function save(){try{localStorage.setItem(storageKey,JSON.stringify({reviews,reviewer:$('reviewer').value}));}catch{$('message').textContent='Browser autosave unavailable; export before closing.';}}
  function progress(){$('progress').textContent=`${Object.keys(reviews).length} / ${queue.items.length} decisions saved in this browser`;
    for(const [i,option] of [...select.options].entries())option.textContent=`${i+1}. ${queue.items[i].label.replaceAll('_',' ')} — ${reviews[queue.items[i].id]?.decision||'not reviewed'}`;}
  function draw(){svg.replaceChildren();if(points.length){const shape=document.createElementNS('http://www.w3.org/2000/svg','polygon');
    shape.setAttribute('points',points.map(p=>p.join(',')).join(' '));shape.setAttribute('fill','rgba(0,210,150,.12)');shape.setAttribute('stroke','#00d296');shape.setAttribute('stroke-width',Math.max(1,image.naturalWidth/250));svg.append(shape);}
    $('point-count').textContent=`${points.length} boundary points`;
  }
  function show(){const item=queue.items[index],review=reviews[item.id];select.value=String(index);points=(review?.leaf_polygons?.[0]||[]).map(p=>[...p]);
    $('uncertainty').value=review?.uncertainty||'';$('checked').checked=review?.disease_reviewed||false;
    $('identity').textContent=`${item.id} · ${item.original_split} · published disease mask`;
    $('message').textContent='';image.src=images[item.id].image;mask.src=images[item.id].disease_mask;draw();progress();
  }
  function edited(){delete reviews[queue.items[index].id];save();draw();progress();}
  for(const [i,item] of queue.items.entries()){const option=document.createElement('option');option.value=String(i);select.append(option);}
  image.onload=()=>{svg.setAttribute('viewBox',`0 0 ${image.naturalWidth} ${image.naturalHeight}`);draw();};
  image.onerror=()=>{$('message').textContent='Image could not be displayed; do not accept.';};
  svg.addEventListener('click',e=>{try{points.push(nativePoint(e.clientX,e.clientY,svg.getBoundingClientRect(),[image.naturalWidth,image.naturalHeight]));edited();}catch(error){$('message').textContent=error.message;}});
  $('undo').onclick=()=>{points.pop();edited();};$('clear').onclick=()=>{points=[];edited();};
  $('overlay').onchange=()=>{mask.hidden=!$('overlay').checked;};
  $('checked').onchange=edited;$('uncertainty').oninput=edited;$('reviewer').oninput=save;
  select.onchange=()=>{index=Number(select.value);show();};
  $('previous').onclick=()=>{index=Math.max(0,index-1);show();};$('next').onclick=()=>{index=Math.min(queue.items.length-1,index+1);show();};
  function record(value){try{reviews[queue.items[index].id]=decision(queue.items[index].id,value,points,$('checked').checked,$('uncertainty').value);
    save();if(index<queue.items.length-1){index++;show();}else{progress();$('message').textContent='Last image reached. Export the completed review when ready.';}}
    catch(error){$('message').textContent=error.message;}}
  $('accept').onclick=()=>record('accept');$('reject').onclick=()=>record('reject');
  $('export').onclick=()=>{try{const result=exportReview(queue,queue_sha256,$('reviewer').value,reviews);
    const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)+'\n'],{type:'application/json'}));const a=document.createElement('a');
    a.href=url;a.download='leaf-mask-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
  }catch(error){$('message').textContent=error.message;}};
  show();
}
if(typeof document!=='undefined'&&document.querySelector('#packet'))mount(document);
