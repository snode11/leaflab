import {escape as e} from './view.mjs';

const CATEGORIES={correction:'Correction',regression:'Regression',both_correct:'Both correct',both_wrong:'Both wrong'};
const safeId=id=>typeof id==='string'&&/^[A-Za-z0-9_-]{1,128}$/.test(id);
const classId=value=>Number.isSafeInteger(value)&&value>=0&&value<102;
const exact=value=>'<pre>'+e(JSON.stringify(value,null,2)??'Not recorded')+'</pre>';
const identity=value=>value?.display_name?e(value.display_name)+' · Class ID '+value.class_id:'Class ID '+value?.class_id;
const details=(label,value)=>'<details><summary>'+e(label)+'</summary>'+exact(value)+'</details>';

// HTTP service authenticates source bytes and pair identity; these checks keep
// saved objects and non-case image routes out of the presentation boundary.
export function requireDemoCasesEnvelope(value){
 if(!value||typeof value.schema!=='string'||value.status!=='complete'||!value.pair||!Array.isArray(value.cases)||value.cases.length>4||
    value.cases.some(item=>!safeId(item.id)||!Object.hasOwn(CATEGORIES,item.category)||item.origin!=='saved_study_prediction')||
    new Set(value.cases.map(item=>item.id)).size!==value.cases.length)
  throw Error(typeof value?.reason==='string'?value.reason:'No verified saved case list is available.');
 return value;
}
function requireCase(item,envelope){
 const route=safeId(item?.id)?'/api/demo/cases/'+encodeURIComponent(item.id)+'/image':null;
 if(!route||!envelope.cases.some(value=>value.id===item.id&&value.category===item.category)||item.origin!=='saved_study_prediction'||
    typeof item.source_id!=='string'||typeof item.split!=='string'||typeof item.exposure!=='string'||!classId(item.reference?.class_id)||
    !classId(item.baseline?.class_id)||!classId(item.candidate?.class_id)||typeof item.baseline.correct!=='boolean'||typeof item.candidate.correct!=='boolean'||
    !item.baseline.model||!item.candidate.model||item.image?.url!==route||!Number.isSafeInteger(item.image.bytes)||item.image.bytes<=0||
    typeof item.image.sha256!=='string'||!/^[a-f0-9]{64}$/.test(item.image.sha256))throw Error('Saved case unavailable: the saved identity or bound image route is incomplete.');
 return route;
}
function prediction(name,value){
 const probabilities=value.probabilities;
 const recorded=Array.isArray(probabilities)&&probabilities.length===102&&probabilities.every(v=>typeof v==='number'&&Number.isFinite(v)&&v>=0&&v<=1);
 return '<section><h4>'+e(name)+'</h4><p>'+identity(value)+' · '+(value.correct?'Correct':'Incorrect')+'</p>'+details('Saved model identity',value.model)+
  (recorded?details('Actual saved probabilities · class order',probabilities):'<p>Saved probabilities not retained; no scores reconstructed.</p>')+'</section>';
}

export function renderDemoCases(state={}){
 if(!state.open)return '<section class="demo-cases"><h3>Saved A17/B17 photographs</h3><p>Curated exposed-validation examples, not a representative sample. Opening them makes no model or inference calls.</p><button type="button" data-demo-cases-action="open" aria-expanded="false" aria-controls="demo-saved-cases">Browse A17/B17 saved cases</button></section>';
 const start='<section class="demo-cases" id="demo-saved-cases" aria-labelledby="demo-cases-title"><h3 id="demo-cases-title">Saved A17/B17 cases</h3><button type="button" data-demo-cases-action="close">Close saved cases</button>';
 if(state.loading)return start+'<p role="status" aria-live="polite">Reading authenticated saved cases… No model run.</p></section>';
 if(state.error)return start+'<p role="alert">Saved case unavailable: '+e(state.error)+'</p><p>No fallback or synthetic case was substituted.</p></section>';
 let envelope;
 try{envelope=requireDemoCasesEnvelope(state.envelope);}catch(error){return start+'<p role="alert">Saved case unavailable: '+e(error.message)+'</p></section>';}
 const choices=Object.entries(CATEGORIES).map(([id,label])=>{
  const item=envelope.cases.find(value=>value.category===id);
  return item?'<button type="button" data-demo-case="'+e(item.id)+'" aria-pressed="'+(state.selected?.id===item.id)+'" aria-controls="demo-case-detail">'+e(label)+'</button>':'<span>'+e(label)+' unavailable</span>';
 }).join('');
 const description='<p class="completed-exposure">Curated, not representative. Deterministically chosen from exposed validation; no new inference or model calls. Reference labels belong to saved evidence only and are never forwarded to recognition.</p>'+
  details('Exact saved pair and case-selection provenance',{pair:envelope.pair,selection:envelope.selection,source:envelope.source});
 if(!state.selected)return start+description+'<div class="demo-case-choices" role="group" aria-label="Saved outcome category">'+choices+'</div><p>Choose a retained outcome category to read its bound image and predictions.</p></section>';
 try{
  const item=state.selected,route=requireCase(item,envelope);
  return start+description+'<div class="demo-case-choices" role="group" aria-label="Saved outcome category">'+choices+'</div><section id="demo-case-detail" aria-live="polite" aria-atomic="true">'+
   '<h4>'+e(CATEGORIES[item.category])+' · '+e(item.id)+'</h4><p><code>saved_study_prediction</code> · '+e(item.split)+' · '+e(item.exposure)+'</p>'+
   '<div class="demo-case-layout"><figure><img src="'+e(route)+'" alt="Authenticated saved validation photograph '+e(item.id)+'" loading="lazy"><figcaption>Reference: '+identity(item.reference)+'<br>Image SHA-256: '+e(item.image.sha256)+'<br>'+item.image.bytes+' retained bytes</figcaption></figure><div>'+prediction('A17 · ordinary baseline',item.baseline)+prediction('B17 · view-matched candidate',item.candidate)+'</div></div>'+
   details('Exact saved case and source provenance',item)+'</section></section>';
 }catch(error){return start+description+'<p role="alert">'+e(error.message)+'</p></section>';}
}
