import {escape as e} from './view.mjs';
const labels={early_blight:'Early blight',late_blight:'Late blight',leaf_mold:'Leaf mold'};
const busy=s=>['queued','running','uploading'].includes(s.phase);

export function renderRecognition(s){
 const working=busy(s),result=s.result;
 const regions=result&&s.showRegions!==false?'<svg class="recognition-overlay" viewBox="0 0 '+result.width+' '+result.height+'" aria-label="Two automatically selected detail regions">'+result.regions.map((b,i)=>'<rect x="'+b[0]+'" y="'+b[1]+'" width="'+(b[2]-b[0])+'" height="'+(b[3]-b[1])+'" class="region-'+i+'"/>').join('')+'</svg>':'';
 return '<section class="recognition"><div class="page-heading"><div><p class="eyebrow">LEAFLAB</p><h1>Check a leaf</h1><p class="subtitle">One photo. Automatic analysis.</p></div></div>'+
 '<div class="recognition-layout"><section class="panel recognition-photo">'+
 (s.preview?'<div class="recognition-stage"><img src="'+e(s.preview)+'" alt="Your uploaded leaf photo">'+regions+'</div>':
 '<label class="recognition-drop" for="recognition-file"><span aria-hidden="true">＋</span><strong>Upload a leaf photo</strong><small>JPEG, PNG or WebP · up to 8 MiB</small></label>')+
 '<div class="actions"><label class="button" for="recognition-file">'+(s.preview?'Change photo':'Choose photo')+'</label><input id="recognition-file" class="recognition-file" type="file" accept="image/jpeg,image/png,image/webp" '+(working?'disabled':'')+'>'+
 '<button class="primary" data-recognition="analyze" '+(!s.ready||!s.preview||working?'disabled':'')+'>'+(working?'Analyzing…':'Analyze leaf')+'</button></div></section>'+
 '<section class="panel recognition-result" aria-live="polite">'+(result?
 '<p class="eyebrow">MODEL PREDICTION</p><h2>'+e(labels[result.label]||'No valid prediction')+'</h2><p>Regions used for recognition</p><label class="check"><input type="checkbox" data-recognition="regions" '+(s.showRegions!==false?'checked':'')+'> Show selected regions</label><button data-recognition="export" class="quiet">Download result</button>':
 working?'<p class="eyebrow">ANALYZING</p><h2>Finding regions and reading the leaf…</h2><progress aria-label="Analysis running"></progress>':
 s.phase==='failed'?'<h2>Analysis unavailable</h2><p role="alert">'+e(s.error||'No result was returned.')+'</p>':
 s.checking?'<h2>Checking availability…</h2><p>Checking the saved model and inference backend.</p>':
 s.ready?'<h2>Ready when you are</h2><p>Your result will appear here.</p>':
 '<h2>'+e(s.readiness?.backend?.status==='loading'?'Inference loading':s.readiness?.backend?.status==='inference_failed'?'Inference failed':'Inference offline')+'</h2><p>'+
 (s.readiness?.model_artifact?.status==='available'?'The model is saved, but its inference backend is unavailable.':s.readiness?.model_artifact?.status==='verification_failed'?'Saved model verification failed.':'No verified model artifact is available here.')+
 ' Saved research results remain available.</p><button data-recognition="compare">Compare results</button>')+
 '<p class="recognition-scope">Tomato leaves · Early blight, late blight or leaf mold. Other conditions are not detected.</p></section></div></section>';
}

export function createRecognition({api,main,isActive,notice,onCompare}){
 const state={ready:false,checking:true,phase:'idle',preview:null,encoded:null,result:null,showRegions:true};
 let reading=0;
 const render=()=>{if(isActive())main.innerHTML=renderRecognition(state);};
 async function enter(){state.checking=true;render();try{const readiness=await api('/api/recognition/readiness');state.ready=readiness.ready===true;state.readiness=readiness;}catch(error){state.ready=false;state.phase='failed';state.error=error.message;}finally{state.checking=false;render();}}
 async function select(file){
  if(busy(state))return;
  const version=++reading;
  if(!file||!['image/jpeg','image/png','image/webp'].includes(file.type)||!file.size||file.size>8*1024**2){notice('Choose a JPEG, PNG or WebP up to 8 MiB.',true);return;}
  const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(new Error('Photo could not be read.'));reader.readAsDataURL(file);});
  if(version!==reading)return;
  Object.assign(state,{preview:data,encoded:data.split(',')[1],result:null,phase:'idle',showRegions:true});render();
 }
 async function analyze(){
  if(!state.ready||!state.encoded||busy(state))return;
  state.phase='uploading';state.result=null;render();
  const command_id=crypto.randomUUID().replaceAll('-','');
  try{const job=await api('/api/recognition/jobs',{method:'POST',body:{command_id,data_base64:state.encoded}});state.job=job.id;state.phase=job.status;render();}
  catch(error){state.phase='failed';state.error=error.message;render();}
 }
 async function tick(){
  if(!state.job||!['queued','running'].includes(state.phase))return;
  try{const job=await api('/api/recognition/jobs/'+state.job);state.phase=job.status;state.result=job.result||null;state.error=job.error;render();}
  catch(error){state.phase='failed';state.error=error.message+' No automatic retry was made.';render();}
 }
 main.addEventListener('change',event=>{
  if(!isActive())return;
  if(event.target.id==='recognition-file')select(event.target.files?.[0]).catch(error=>notice(error.message,true));
  if(event.target.dataset.recognition==='regions'){state.showRegions=event.target.checked;render();}
 });
 main.addEventListener('click',event=>{
  if(!isActive())return;
  const action=event.target.closest('[data-recognition]')?.dataset.recognition;
  if(action==='analyze')analyze();
  if(action==='compare')onCompare?.();
  if(action==='export'&&state.result){const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([JSON.stringify(state.result,null,2)],{type:'application/json'}));link.download='leaflab-result.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),0);}
 });
 return {enter,render,tick};
}
