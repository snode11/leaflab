export const LABELS = ['early_blight','late_blight','leaf_mold'];
export const label = value => ({early_blight:'Early blight',late_blight:'Late blight',leaf_mold:'Leaf mold',compact:'Compact',dino:'Plain DINO'}[value] || (value ? String(value).replaceAll('_',' ') : 'No prediction'));
export const escape = value => String(value ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const size = bytes => !Number.isFinite(bytes) ? 'Unavailable' : bytes >= 1024**3 ? (bytes/1024**3).toFixed(2)+' GiB' : bytes >= 1024**2 ? (bytes/1024**2).toFixed(1)+' MiB' : (bytes/1024).toFixed(1)+' KiB';
export const date = value => !value ? 'Not recorded' : new Date(value).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'});
export const scoreRows = result => Array.isArray(result?.probabilities) && result.probabilities.length===3 && result.probabilities.every(x=>Number.isFinite(x)&&x>=0&&x<=1) ? LABELS.map((id,i)=>({label:label(id),value:result.probabilities[i]})) : [];
export const analysisSelection = (images,selected) => [...new Set(selected)].filter(id=>images.some(i=>i.id===id && i.retained_original));
export const photoMarkup = (image,index) => image.retained_original ? '<img src="/api/images/'+encodeURIComponent(image.id)+'/preview" alt="Saved leaf photo '+(index+1)+'" loading="lazy">' : '<div class="no-photo">No image retained</div>';
export const canResume = status => ['interrupted','failed'].includes(status);
export const controllerWarning = health => health?.controller_error ? 'The analysis worker stopped unexpectedly. Saved cases remain available. Quit and reopen LeafLab, then review interrupted jobs and explicitly resume missing items.' : '';
export const jobProgress = job => {
  const items=job.items || [];
  const done=items.filter(i=>['completed','failed','cancelled','invalid_image'].includes(i.status)).length;
  const total=items.length || job.total_items || 0;
  return {done,total,percent:total ? Math.round(done/total*100) : 0};
};
export function validateFiles(files) {
  if(!files.length) return 'Choose at least one JPEG, PNG or WebP image.';
  if(files.length>200) return 'Choose at most 200 images per import.';
  if(files.some(f=>!(/\.(jpe?g|png|webp)$/i).test(f.name))) return 'Use JPEG, PNG or WebP. Export HEIC photos to JPEG first.';
  if(files.some(f=>f.size<=0 || f.size>8*1024**2)) return 'Each image must be non-empty and at most 8 MiB.';
  return null;
}
