/* Exact receipt adapter. No prediction, interpolation, new model or training.
 * Saved responses are admitted only by their complete retained byte hash.
 * Native responses have already passed NativeClient and are checked again here.
 */
import {MODEL_PINS, sha256} from './native-client.js';

export const TEN_VIEW_RECEIPTS = Object.freeze({
  'flowers-74': Object.freeze({file:'flowers-74.json', sha256:'ddc5ed559d8f9af70de736df81f1d1ca56cdb5e7750559901bd0305d64f0906c', input:'9bbb15fcc064710d9f4ea3544a9c9ee32b42ef3f70f21dcb4c10c297b19b3eac'}),
  'flowers-4': Object.freeze({file:'flowers-4-recovered.json', sha256:'b2f261a218582b805f6d420230ea1ece16c62c0db772671b47a8edefc99ffd51', input:'ba2b88d5a1152c1612a9c702f898b97ca0b9b6853c0c9e05d899e5a560ec5906'})
});
const requireThat=(ok,message)=>{if(!ok)throw new Error(message);};
const hash=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const vector=x=>Array.isArray(x)&&x.length===102&&x.every(v=>Number.isFinite(v)&&v>=0&&v<=1)&&Math.abs(x.reduce((a,b)=>a+b,0)-1)<1e-5;
const close=(a,b)=>a.length===b.length&&a.every((v,i)=>Math.abs(v-b[i])<1e-6);
const softmax=x=>{const top=Math.max(...x),e=x.map(v=>Math.exp(v-top)),s=e.reduce((a,b)=>a+b,0);return e.map(v=>v/s);};

export function validateTenViewResult(result, expectedInput) {
  requireThat(result?.schema==='leaflab_flower_guide_v1'&&result.origin==='live_inference'&&result.task_id==='flowers','No measured Flowers pair is available.');
  requireThat(hash(expectedInput)&&result.input?.sha256===expectedInput,'The branch receipt belongs to another photograph.');
  requireThat(/^[a-f0-9]{32}$/.test(result.request_id),'The request identity is missing.');
  requireThat(result.execution?.student_forward_calls===2&&result.execution.teacher_forward_calls===0&&result.execution.controller_calls===0,'The receipt is not the frozen-student comparison.');
  for(const key of ['A','B']) {
    const m=result.models?.[key],b=m?.branches,p=m?.prediction;
    requireThat(m?.request_id===result.request_id&&JSON.stringify(m.input)===JSON.stringify(result.input),'A student is bound to another input or request.');
    requireThat(Object.entries(MODEL_PINS[key]).every(([k,v])=>m.model?.[k]===v),'The student differs from its retained checkpoint.');
    requireThat(vector(p?.probabilities)&&vector(b?.overview_probabilities)&&vector(b?.detail_probabilities),'A measured 102-class branch vector is unavailable.');
    requireThat(p.class_id===p.probabilities.indexOf(Math.max(...p.probabilities)),'The final class and vector disagree.');
    for(const part of ['overview','detail']) {
      const logits=b[part+'_logits'];
      requireThat(Array.isArray(logits)&&logits.length===102&&logits.every(Number.isFinite)&&close(softmax(logits),b[part+'_probabilities']),'A branch score differs from its recorded logits.');
    }
    requireThat(close(p.probabilities,b.overview_probabilities.map((v,i)=>(v+b.detail_probabilities[i])/2)),'The final vector is not the recorded fixed 50/50 probability fusion.');
    requireThat(Array.isArray(m.views)&&m.views.length===10,'Ten captures of this exact photograph are unavailable.');
    for(const [i,v] of m.views.entries()) {
      const w=result.input.width,h=result.input.height,r=Math.floor((i-1)/3),c=(i-1)%3;
      const bounds=i===0?[0,0,w,h]:[Math.floor(c*w/4),Math.floor(r*h/4),Math.ceil((c+2)*w/4),Math.ceil((r+2)*h/4)];
      requireThat(v.index===i&&v.id===result.request_id+':'+i&&v.kind===(i?'detail':'overview')&&v.origin==='live_preprocessing'&&v.width===224&&v.height===224&&v.mime==='image/png'&&hash(v.rgb_sha256)&&JSON.stringify(v.bounds)===JSON.stringify(bounds)&&typeof v.data_base64==='string'&&v.data_base64.length>100,'An exact current-image capture is missing or invalid.');
    }
  }
  requireThat(result.models.A.views.every((v,i)=>{const b=result.models.B.views[i];return v.rgb_sha256===b.rgb_sha256&&v.data_base64===b.data_base64&&JSON.stringify(v.bounds)===JSON.stringify(b.bounds);}), 'A and B did not receive the same ten captures.');
  return result;
}

export async function loadTenViewReceipt(photoId, fetcher=fetch) {
  const spec=TEN_VIEW_RECEIPTS[photoId];
  requireThat(spec,'This photograph has no bound branch receipt in this pack. Its existing student comparison remains available.');
  const response=await fetcher(new URL('data/ten-view/'+spec.file,import.meta.url),{credentials:'same-origin'});
  requireThat(response.ok,'The stored branch receipt could not be read. No score was substituted.');
  const bytes=new Uint8Array(await response.arrayBuffer());
  requireThat(await sha256(bytes)===spec.sha256,'The stored branch receipt changed. Its scores are not being displayed.');
  const receipt=JSON.parse(new TextDecoder().decode(bytes));
  requireThat(receipt.status==='completed'&&receipt.id===receipt.result?.request_id,'The stored request is not a completed result.');
  validateTenViewResult(receipt.result,spec.input);
  return Object.freeze({result:receipt.result,receiptSha256:spec.sha256,wallSeconds:receipt.wall_seconds});
}
