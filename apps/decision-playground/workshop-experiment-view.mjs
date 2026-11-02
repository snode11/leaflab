// Presentation only: Main supplies frozen plans and measured receipts.
import {labNavigation} from './workshop-navigation.mjs';
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const finite=Number.isFinite;
const rate=value=>finite(value)&&value>=0&&value<=1;
const pct=value=>rate(value)?(value*100).toFixed(2)+'%':'Unavailable';
const signed=(value,digits=2)=>finite(value)?`${value<0?'−':value>0?'+':''}${Math.abs(value).toFixed(digits)}`:'Unavailable';
const disabled=value=>value?' disabled':'';
const receipt=step=>step?.status==='completed'&&/^[a-f0-9]{32}$/.test(step.row_id||'');
const stepStatus=step=>step?.skipped?'skipped':step?.status||'missing';
const statusLabels={missing:'Not measured',skipped:'Protected / skipped',queued:'Queued',running:'Running',admission_uncertain:'Awaiting recovery',custody_failed:'Receipt custody failed',failed:'Failed',invalid:'Invalid receipt',completed:'Measured'};
const statusLabel=step=>statusLabels[stepStatus(step)]||'Unavailable';
const className=(names,id)=>Number.isInteger(id)&&id>=0&&id<names.length?names[id]:'Class unavailable';
const inputURL=step=>receipt(step)?'/workshop/inputs/'+step.row_id:null;
const boundsText=step=>Array.isArray(step?.bounds)?'['+step.bounds.join(', ')+']':'Bounds unavailable';
const areaText=step=>rate(step?.area_fraction)?pct(step.area_fraction):'Unavailable';
const clamp=(value,min,max)=>Math.max(min,Math.min(max,value));
const sameBounds=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function validWindow(bounds,s){return Array.isArray(bounds)&&bounds.length===4&&bounds.every(Number.isInteger)&&bounds[0]>=0&&bounds[1]>=0&&bounds[2]<=s.protocol.width&&bounds[3]<=s.protocol.height&&bounds[2]-bounds[0]>=32&&bounds[3]-bounds[1]>=32;}
function defaultWindow(s){const w=s.protocol.width,h=s.protocol.height,width=Math.max(32,Math.round(w*.5)),height=Math.max(32,Math.round(h*.5)),x=clamp(Math.round((w-width)/2),0,w-width),y=clamp(Math.round((h-height)/2),0,h-height);return [x,y,x+width,y+height];}
function duelWindow(s){return validWindow(s.previewBounds,s)?s.previewBounds:s.protocol.options.bounds;}
function windowFromPoints(a,b,s){const w=s.protocol.width,h=s.protocol.height,x=clamp(Math.round(Math.min(a[0],b[0])),0,w-32),y=clamp(Math.round(Math.min(a[1],b[1])),0,h-32);return [x,y,clamp(Math.round(Math.max(a[0],b[0])),x+32,w),clamp(Math.round(Math.max(a[1],b[1])),y+32,h)];}
function moveWindow(bounds,dx,dy,s){const width=bounds[2]-bounds[0],height=bounds[3]-bounds[1],x=clamp(bounds[0]+dx,0,s.protocol.width-width),y=clamp(bounds[1]+dy,0,s.protocol.height-height);return [x,y,x+width,y+height];}
function tightenedWindow(bounds,s){const width=Math.max(32,Math.round((bounds[2]-bounds[0])*.7)),height=Math.max(32,Math.round((bounds[3]-bounds[1])*.7)),x=clamp(Math.round((bounds[0]+bounds[2]-width)/2),0,s.protocol.width-width),y=clamp(Math.round((bounds[1]+bounds[3]-height)/2),0,s.protocol.height-height);return [x,y,x+width,y+height];}
function sourcePoint(plane,event,s,allowOutside=false){
 const svg=plane.nodeName?.toLowerCase()==='svg'?plane:plane.querySelector('svg');
 if(!svg||!finite(event.clientX)||!finite(event.clientY))return null;
 const {width,height}=s.protocol,matrix=svg.getScreenCTM?.();let x,y;
 if(matrix&&[matrix.a,matrix.b,matrix.c,matrix.d,matrix.e,matrix.f].every(finite)&&Math.abs(matrix.a*matrix.d-matrix.b*matrix.c)>1e-12){
  // Invert the SVG-to-screen transform, including borders and letterboxing.
  const det=matrix.a*matrix.d-matrix.b*matrix.c,dx=event.clientX-matrix.e,dy=event.clientY-matrix.f;
  x=(matrix.d*dx-matrix.c*dy)/det;y=(-matrix.b*dx+matrix.a*dy)/det;
 }else{
  const rect=svg.getBoundingClientRect();if(!rect?.width||!rect.height)return null;
  const scale=Math.min(rect.width/width,rect.height/height),left=rect.left+(rect.width-width*scale)/2,top=rect.top+(rect.height-height*scale)/2;
  x=(event.clientX-left)/scale;y=(event.clientY-top)/scale;
 }
 if(!allowOutside&&(x<0||x>width||y<0||y>height))return null;
 return [clamp(x,0,width),clamp(y,0,height)];
}

function sourceURL(source){
 const url=source?.image?.url;
 if(typeof url!=='string')return null;
 if(/^\/(?!\/)[A-Za-z0-9_./%-]+$/.test(url)&&!url.split('/').includes('..'))return url;
 if(/^blob:[A-Za-z0-9:/._%-]+$/.test(url))return url;
 return null;
}
function context(snapshot={}){
 const protocol=snapshot.protocol,source=snapshot.source;
 const mismatch=Boolean(protocol&&(!source||source.id!==protocol.case_id||source.image?.width!==protocol.width||source.image?.height!==protocol.height||(source.image?.sha256&&source.image.sha256!==protocol.source_sha256)));
 const steps=mismatch?[]:(snapshot.view?.steps||protocol?.steps||[]);
 return {...snapshot,protocol,source,mismatch,steps,names:Array.isArray(snapshot.names)?snapshot.names:[],kind:['zoom','duel'].includes(protocol?.kind)?protocol.kind:'scan',selected:steps.find(step=>step.id===snapshot.selectedStep)||steps[0]||null};
}
function canConfigure(s){return Boolean(s.protocol&&s.ready&&!s.busy&&!s.pending&&!s.mismatch);}
function duelContext(s){
 const c=s.contextView,p=s.protocol;
 return !s.mismatch&&c&&c.case_id===p?.case_id&&c.source_sha256===p.source_sha256
  &&c.width===p.width&&c.height===p.height&&sameBounds(c.bounds,p.options.bounds)
  &&Array.isArray(c.views)&&c.views.length===3
  &&c.views.every((view,i)=>view.request?.kind===['control','keep','cover'][i])?c:null;
}
function duelViews(s){
 return duelContext(s)?.views||['control','keep','cover'].map(kind=>({id:'duel-'+kind,
  request:{case_id:s.protocol?.case_id,kind,bounds:kind==='control'?null:s.protocol?.options.bounds},
  bounds:kind==='control'?[0,0,s.protocol?.width,s.protocol?.height]:s.protocol?.options.bounds,
  row_id:null,status:'missing',A:null,B:null}));
}
function duelReceipts(s){const c=duelContext(s);return [...duelViews(s),...(c?.auxiliary?[c.auxiliary]:[])];}
function commandState(s){
 if(s.kind==='duel'&&duelReceipts(s).some(row=>row.status==='invalid'))return {phase:'invalid',blocked:true};
 if(s.command)return s.command;
 if(s.steps.some(r=>['queued','running','admission_uncertain','custody_failed'].includes(r.status)))return {phase:'pending',blocked:true};
 if(s.steps.some(r=>r.status==='failed'))return {phase:'failed',blocked:true};
 return {phase:s.needed>0?'new':s.steps.filter(r=>!r.skipped).every(receipt)?'completed':'recorded',blocked:false};
}
function scanCommandLabel(s){
 const {phase}=commandState(s);
 return phase==='failed'?'Recorded failure · see attempts':phase==='pending'?'Recover existing request':phase==='completed'?s.kind==='scan'?'Load completed scan':'Load completed ladder':phase==='recorded'?'Review recorded attempts':s.kind==='scan'?'Run scan · A17 + B17':'Run zoom ladder · A17 + B17';
}
function actionModelNote(s){
 if(!s.steps.some(step=>!step.skipped))return 'No valid samples: no controls or models will run.';
 if(s.pending)return 'The existing request must finish or be recovered. No replacement is submitted.';
 if(s.busy)return 'Plan in progress · A17 + B17 · local CPU. Close pauses after the accepted pair.';
 if(commandState(s).blocked)return 'Inspect the recorded attempt. No automatic retry.';
 if(s.needed===0)return '0 new inputs · saved A17 + B17 responses. No models run.';
 return 'A17 ordinary teaching + B17 view-matched teaching · local CPU. Completed inputs are reused.';
}
function canRun(s){
 const available=canConfigure(s)||(s.sourceReady&&s.needed===0&&!s.busy&&!s.pending&&!s.mismatch);
 return available&&!commandState(s).blocked&&!s.gestureActive&&s.steps.some(step=>!step.skipped)&&finite(s.needed)&&finite(s.remaining)&&s.needed<=s.remaining&&(s.kind!=='duel'||validWindow(s.protocol.options.bounds,s)&&(s.previewBounds==null||sameBounds(s.previewBounds,s.protocol.options.bounds)));
}
function winner(step,arm){
 const value=step?.[arm];return receipt(step)&&value&&Number.isInteger(value.class_id)&&rate(value.score)?value:null;
}
function delta(step,arm){
 const value=winner(step,arm);
 return value&&Number.isInteger(value.tracked_class_id)&&rate(value.tracked_score)&&rate(value.baseline_score)&&finite(value.delta_pp)?value:null;
}
function sharedDomain(s){
 const domain=s.view?.domain;
 return Array.isArray(domain)&&domain.length===2&&domain.every(finite)&&domain[1]>=0&&domain[0]===-domain[1]?domain:null;
}
function geometry(step,s){
 const b=step.bounds;
 return Array.isArray(b)&&b.length===4&&b.every(finite)&&b[0]>=0&&b[1]>=0&&b[2]>b[0]&&b[3]>b[1]&&b[2]<=s.protocol.width&&b[3]<=s.protocol.height;
}
function baseline(s,arm){
 const value=s.view?.tracked?.[arm];
 return value&&Number.isInteger(value.class_id)&&rate(value.score)?value:null;
}
function baselineMarkup(s,arm){
 const value=baseline(s,arm);
 return value?`<p class="xlab-baseline">Tracking: ${esc(className(s.names,value.class_id))}<strong>${pct(value.score)} <span>whole-image score</span></strong></p>`:'<p class="xlab-baseline xlab-unavailable">Whole-image baseline unavailable</p>';
}
function mapFill(step,arm,s){
 const value=delta(step,arm),domain=sharedDomain(s);
 if(!value||!domain)return `url(#xlab-missing-${arm})`;
 if(value.delta_pp===0)return 'rgba(252,250,243,.62)';
 const alpha=.22+.57*Math.min(1,Math.abs(value.delta_pp)/(domain[1]||1));
 return value.delta_pp<0?`rgba(177,76,53,${alpha})`:`rgba(32,76,63,${alpha})`;
}
function mapCell(s,step,arm){
 if(!geometry(step,s))return '';
 const [x,y,x2,y2]=step.bounds,value=delta(step,arm),status=stepStatus(step),selected=step.id===s.selected?.id;
 const label=value?`${signed(value.delta_pp)} pp`:receipt(step)?'Control unavailable':statusLabel(step);
 const exact=value?`Recorded delta ${value.delta_pp} percentage points; tracked score ${value.tracked_score}; baseline score ${value.baseline_score}; ${value.label_changed?'winning label changed':'winning label held'}`:label;
 return `<g class="xlab-map-cell${selected?' is-selected':''}" role="button" tabindex="0" data-step="${esc(step.id)}" data-map-step="${esc(step.id)}" data-focus-key="map-${arm}-${esc(step.id)}" data-status="${esc(status)}" aria-pressed="${selected}" aria-label="${arm}, ${esc(step.label)}. ${esc(exact)}. Bounds ${esc(boundsText(step))}. Actual area ${areaText(step)}"${value?` data-delta-pp="${value.delta_pp}"`:''}><title>${esc(exact)}</title><rect x="${x}" y="${y}" width="${x2-x}" height="${y2-y}" fill="${mapFill(step,arm,s)}" vector-effect="non-scaling-stroke"/><text class="xlab-map-value" x="${(x+x2)/2}" y="${(y+y2)/2}" font-size="${s.protocol.width/(value?15:23)}" text-anchor="middle">${esc(label)}</text><text class="xlab-map-caption" x="${(x+x2)/2}" y="${(y+y2)/2+s.protocol.height/12}" font-size="${s.protocol.width/30}" text-anchor="middle">${value?(value.label_changed?'label changed':'label held'):esc(step.label)}</text></g>`;
}
function scanMap(s,arm){
 const url=sourceURL(s.source),w=s.protocol.width,h=s.protocol.height;
 return `<section class="xlab-map-panel xlab-arm-${arm.toLowerCase()}"><div class="xlab-panel-title"><span>${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'} TEACHING</span><h3>Cover a tile. Track its class.</h3></div>${baselineMarkup(s,arm)}${url?`<svg class="xlab-map" viewBox="0 0 ${w} ${h}" role="group" aria-label="${arm} source-anchored signed score changes"><defs><pattern id="xlab-missing-${arm}" width="12" height="12" patternUnits="userSpaceOnUse"><rect width="12" height="12" fill="#fcfaf3" fill-opacity=".7"/><path d="M-3 3L3-3M0 12L12 0M9 15L15 9" stroke="#82927c" stroke-opacity=".45"/></pattern></defs><image href="${esc(url)}" width="${w}" height="${h}" aria-hidden="true"/>${s.steps.map(step=>mapCell(s,step,arm)).join('')}</svg>`:'<div class="xlab-image-missing">Verified source image unavailable</div>'}<p class="xlab-map-foot">Δ score for this model’s named whole-image class. Select a tile to read its actual covered input.</p></section>`;
}
function scaleMarkup(s){
 const domain=sharedDomain(s);
 return `<div class="xlab-scale"><div><strong>Shared symmetric scale</strong><span>${domain?`${signed(domain[0])} to ${signed(domain[1])} pp`:'Scale unavailable · no measured deltas'}</span></div><div class="xlab-color-key" aria-hidden="true"><span>Score falls</span><i></i><span>Score rises</span></div><p>Same scale for A and B. Hatched = unavailable; failed / protected cells are not zero. Colour is not attention or improvement.</p></div>`;
}
function measurementCard(s,step,arm){
 const value=winner(step,arm),change=delta(step,arm);
 if(!value)return `<section class="xlab-reading xlab-arm-${arm.toLowerCase()}"><span>${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'}</span><h4>${esc(statusLabel(step))}</h4><p>No score has been substituted.</p></section>`;
 return `<section class="xlab-reading xlab-arm-${arm.toLowerCase()}"><span>${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'}</span><h4>${esc(className(s.names,value.class_id))}</h4><strong class="xlab-winning-score">${pct(value.score)}</strong><p>Actual winning-class score · uncalibrated</p>${change?`<div class="xlab-delta"><strong>${signed(change.delta_pp)} pp</strong><span>${change.label_changed?'Winning label changed':'Winning label held'}</span></div><p>Tracked: ${esc(className(s.names,change.tracked_class_id))}<br>${pct(change.baseline_score)} → ${pct(change.tracked_score)}</p><details><summary>Exact recorded values</summary><p>Δ ${esc(change.delta_pp)} pp<br>Baseline ${esc(change.baseline_score)}<br>Tracked ${esc(change.tracked_score)}<br>Winner ${esc(value.score)}</p></details>`:'<p class="xlab-unavailable">Control unavailable · no tracked-class delta</p>'}</section>`;
}
function selectedInput(s){
 const step=s.selected;
 if(!step)return '<aside class="xlab-selected"><h3>No samples configured</h3><p>Configure a valid plan before running.</p></aside>';
 const url=inputURL(step),cover=s.kind==='scan';
 return `<aside class="xlab-selected"><div class="xlab-panel-title"><span>SELECTED / ${esc(step.label)}</span><h3>${cover?'Actual covered input':'Actual sampled input'}</h3></div>${url?`<img class="xlab-actual-input" src="${url}" alt="Actual ${cover?'covered':'sampled'} input, ${esc(step.label)}, source ${esc(s.source.id)}">`:`<div class="xlab-image-missing" role="status"><strong>${esc(statusLabel(step))}</strong><span>No completed input receipt is substituted.</span></div>`}<p class="xlab-geometry" data-area-fraction="${esc(step.area_fraction)}">Actual area: ${areaText(step)}<br>Source bounds ${esc(boundsText(step))}</p><div class="xlab-readings">${['A','B'].map(arm=>measurementCard(s,step,arm)).join('')}</div><button type="button" data-action="inspect" data-row="${esc(step.row_id)}" data-focus-key="inspect"${disabled(!url||s.busy||s.pending)}>Return to this completed trial ↗</button></aside>`;
}
function scanMarkup(s){
 return `<div class="xlab-scan-grid">${scaleMarkup(s)}${['A','B'].map(arm=>scanMap(s,arm)).join('')}${selectedInput(s)}</div>`;
}
function focusPoint(s){
 const focus=s.protocol?.options?.focus;return Array.isArray(focus)&&focus.length===2&&focus.every(v=>finite(v)&&v>=0&&v<=1)?focus:[.5,.5];
}
function focalMarkup(s){
 const [fx,fy]=focusPoint(s),{width:w,height:h}=s.protocol,url=sourceURL(s.source),locked=!canConfigure(s);
 return `<section class="xlab-focal-panel"><div class="xlab-panel-title"><span>01 / CHOOSE THE POINT · NO MODELS RUN</span><h3>Follow a detail into the image.</h3></div><button type="button" class="xlab-focal-plane" data-focus-plane="true" data-focus-key="focus-plane" aria-label="Zoom focal point. Click the image, or use arrow keys to move 2%; Shift moves 10%. Home centres."${disabled(locked)}>${url?`<svg viewBox="0 0 ${w} ${h}" aria-hidden="true"><image href="${esc(url)}" width="${w}" height="${h}"/>${s.steps.filter(step=>geometry(step,s)).map(step=>`<rect class="xlab-zoom-boundary${step.id===s.selected?.id?' is-selected':''}" data-zoom-boundary="${esc(step.id)}" x="${step.bounds[0]}" y="${step.bounds[1]}" width="${step.bounds[2]-step.bounds[0]}" height="${step.bounds[3]-step.bounds[1]}" vector-effect="non-scaling-stroke"/>`).join('')}<circle class="xlab-focus-halo" cx="${fx*w}" cy="${fy*h}" r="${w/45}" vector-effect="non-scaling-stroke"/><path class="xlab-focus-cross" d="M${fx*w-w/25} ${fy*h}h${w/12.5}M${fx*w} ${fy*h-h/25}v${h/12.5}" vector-effect="non-scaling-stroke"/></svg>`:'<span>Verified source image unavailable</span>'}</button><div class="xlab-focal-controls">${[['x',fx,'Horizontal'],['y',fy,'Vertical']].map(([axis,value,label])=>`<label>${label} ${Math.round(value*100)}%<input type="range" min="0" max="100" step="1" value="${value*100}" data-action="focus-${axis}" data-focus-key="focus-${axis}" aria-label="${label} focal point percentage"${disabled(locked)}></label>`).join('')}</div><p>Click or use arrows to move the focal point. Outlined bounds are the declared samples, not an attention map. Only Run requests measurements.</p></section>`;
}
function trackMarkup(s,arm){
 const x=area=>44+(1-area)*446,y=score=>130-score*105;
 const segments=[];let segment=[];
 for(const step of s.steps){const value=winner(step,arm);if(value&&rate(value.tracked_score)&&rate(step.area_fraction))segment.push({step,value});else{if(segment.length)segments.push(segment);segment=[];}}
 if(segment.length)segments.push(segment);
 return `<section class="xlab-track xlab-arm-${arm.toLowerCase()}"><div class="xlab-track-heading"><strong>${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'}</strong><span>Tracked whole-image class score</span></div>${baselineMarkup(s,arm)}<svg viewBox="0 0 520 170" role="group" aria-label="${arm} tracked class score by actual retained image area"><path class="xlab-track-grid" d="M44 25H490M44 77.5H490M44 130H490"/><g class="xlab-axis"><text x="4" y="30">100%</text><text x="10" y="82">50%</text><text x="18" y="135">0%</text><text x="44" y="158">100% area</text><text x="248" y="158">50%</text><text x="472" y="158">0%</text></g>${segments.map(part=>part.length>1?`<polyline class="xlab-score-line" points="${part.map(({step,value})=>`${x(step.area_fraction)},${y(value.tracked_score)}`).join(' ')}"/>`:'').join('')}${segments.flat().map(({step,value})=>`<g role="button" tabindex="0" data-step="${esc(step.id)}" data-focus-key="track-${arm}-${esc(step.id)}" class="xlab-track-point${step.id===s.selected?.id?' is-selected':''}" data-track-score="${value.tracked_score}" aria-label="${arm}, ${esc(step.label)}, actual area ${areaText(step)}, tracked score ${pct(value.tracked_score)}, winning label ${esc(className(s.names,value.class_id))}"><title>Actual area ${areaText(step)}; tracked score ${esc(value.tracked_score)}; winner ${esc(className(s.names,value.class_id))} ${pct(value.score)}</title><circle cx="${x(step.area_fraction)}" cy="${y(value.tracked_score)}" r="6"/></g>`).join('')}</svg>${segments.length?'':'<p class="xlab-track-empty">No completed tracked-class measurements.</p>'}</section>`;
}
function firstChangeMarkup(s,arm){
 const step=s.view?.firstChanges?.[arm];
 return `<p><strong>${arm}</strong> ${step&&receipt(step)?`First observed sampled change: ${esc(step.label)} · ${areaText(step)} actual area`:'No sampled change reported among completed steps.'}</p>`;
}
function filmstripMarkup(s){
 return `<section class="xlab-replay"><div class="xlab-replay-heading"><div><span>REPLAY · MEASURED RESULTS ONLY</span><h3>Recorded input filmstrip.</h3></div></div><div class="xlab-filmstrip" data-scroll-key="filmstrip" aria-label="Sampled inputs, including unavailable steps">${s.steps.map(step=>`<button type="button" class="xlab-film-step${step.id===s.selected?.id?' is-selected':''}" data-step="${esc(step.id)}" data-film-step="${esc(step.id)}" data-focus-key="film-${esc(step.id)}" aria-pressed="${step.id===s.selected?.id}" data-status="${esc(stepStatus(step))}">${inputURL(step)?`<img src="${inputURL(step)}" alt="Actual ${esc(step.label)} input">`:`<span class="xlab-film-missing">${esc(statusLabel(step))}</span>`}<strong>${esc(step.label)}</strong><span>${areaText(step)} actual area</span><small>${esc(statusLabel(step))}</small></button>`).join('')}</div><p class="xlab-replay-status">Use the footer to scrub or play completed receipts. Missing and failed steps stay in this filmstrip.</p></section>`;
}
function zoomMarkup(s){
 return `<div class="xlab-zoom-grid">${focalMarkup(s)}${selectedInput(s)}<div class="xlab-tracks">${['A','B'].map(arm=>trackMarkup(s,arm)).join('')}<div class="xlab-first-change">${['A','B'].map(arm=>firstChangeMarkup(s,arm)).join('')}<p>This is not an exact decision boundary or an optimal crop. Lines connect sampled measurements only; unsampled scales are unknown.</p></div></div>${filmstripMarkup(s)}</div>`;
}
function duelResultState(s,bounds){
 const views=duelViews(s),completed=views.filter(receipt).length,auxiliary=duelContext(s)?.auxiliary;
 if(!sameBounds(bounds,s.protocol.options.bounds))return views.slice(1).some(receipt)?`Previous measured input [${s.protocol.options.bounds.join(', ')}] · displayed keep/remove scores are not this draft. Whole control stays source-bound.`:'Draft pixels only · no completed response for this window. Whole control, if measured, remains this exact source.';
 if(completed===3)return receipt(auxiliary)?'Completed response · 3 primary views · 6 model responses. The original-byte auxiliary is recorded separately below.':`3 primary views measured · original-byte auxiliary ${statusLabel(auxiliary).toLowerCase()}. Review its separate receipt before calling the declared plan complete.`;
 if(s.busy)return `Comparison in progress · ${completed} of 3 primary views complete. Results appear as each actual pair finishes.`;
 if(s.pending)return `Awaiting the accepted request · ${completed} of 3 primary views complete. Recover that request; do not submit it again.`;
 if(completed)return `Partial response · ${completed} of 3 primary views complete. Complete the missing declared inputs.`;
 return 'Draft preview · not run yet. Run the 3-view comparison to obtain actual A17 and B17 responses.';
}
function duelRunMarkup(s){
 const completed=duelViews(s).filter(receipt).length,finished=completed===3&&receipt(duelContext(s)?.auxiliary)&&sameBounds(duelWindow(s),s.protocol.options.bounds);
 const phase=commandState(s).phase;
 const label=finished?'Completed · 3 primary views':s.busy?'Request in progress…':phase==='failed'?'Recorded failure · see attempts':phase==='invalid'?'Invalid receipt · inspect attempts':completed===3?'Complete auxiliary check':completed?'Complete missing views':'Run 3-view comparison';
 return `<button type="button" class="xlab-run" data-action="run" data-focus-key="run" aria-describedby="xlab-action-note"${disabled(finished||!canRun(s))}>${label}${finished?'':' ↗'}</button>`;
}
function windowSummary(bounds,s){return `[${bounds.join(', ')}] · ${bounds[2]-bounds[0]} × ${bounds[3]-bounds[1]} px · ${pct((bounds[2]-bounds[0])*(bounds[3]-bounds[1])/(s.protocol.width*s.protocol.height))} selected window area`;}
function duelSourceMarkup(s,bounds){
 const {width:w,height:h}=s.protocol,url=sourceURL(s.source),[x,y,x2,y2]=bounds,handle=w/7,whole=duelViews(s)[0],actual=inputURL(whole);
 return `<section class="xlab-duel-editor" data-context-view="control"><div class="xlab-panel-title"><span>01 / WHOLE IMAGE</span><h3>Whole image · PNG control</h3></div>${duelWinnerSummary(s,whole,bounds)}<svg class="xlab-duel-source" data-duel-plane="true" data-focus-key="duel-plane" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid meet" tabindex="${canConfigure(s)?0:-1}" role="group" aria-disabled="${!canConfigure(s)}" aria-label="Source window editor. Drag outside the window to draw, inside to move; bottom-right handle resizes. Arrows move 10 pixels; Shift plus arrows resize.">${url?`<image href="${esc(url)}" width="${w}" height="${h}" aria-hidden="true"/>`:''}<rect data-duel-window="source" data-duel-move="true" x="${x}" y="${y}" width="${x2-x}" height="${y2-y}" vector-effect="non-scaling-stroke"/><rect class="xlab-duel-resize-hit" data-duel-handle="true" x="${x2-handle/2}" y="${y2-handle/2}" width="${handle}" height="${handle}"/><path data-duel-grip="true" d="M${x2-w/30} ${y2}H${x2}V${y2-h/30}" vector-effect="non-scaling-stroke"/></svg><p class="xlab-preview-tag">Source editor preview · not the completed PNG receipt</p><p class="xlab-duel-geometry" data-duel-bounds="true">${windowSummary(bounds,s)}</p><p>Choose a manual rectangle: draw, drag or resize its corner. Arrows move10px; Shift + arrows resize. This is not semantic segmentation.</p>${actual?`<div class="xlab-duel-receipt-line"><img src="${actual}" alt="Actual completed whole-image PNG input"><span>Whole PNG receipt<br>${esc(whole.row_id)}</span></div>`:`<p class="xlab-duel-receipt-missing">${esc(statusLabel(whole))} · no completed whole-image score or input substituted</p>`}<button type="button" data-action="inspect" data-row="${esc(whole.row_id)}" data-focus-key="inspect-control"${disabled(!actual||s.busy||s.pending)}>Inspect whole-image receipt ↗</button></section>`;
}
function duelSummaryContext(s,step,bounds){return step?.request?.kind==='control'?receipt(step)?'Whole-image control · this exact source':'Whole-image control unavailable':receipt(step)?sameBounds(bounds,s.protocol.options.bounds)?'Measured response':'Previous measured input · not this draft':'No completed response · draft preview only';}
function duelWinnerSummary(s,step,bounds){
 return `<div class="xlab-duel-summary"><p class="xlab-duel-summary-context" data-duel-summary-step="${esc(step?.id)}">${esc(duelSummaryContext(s,step,bounds))}</p><div class="xlab-duel-summary-pair">${['A','B'].map(arm=>{const value=winner(step,arm);return `<section class="xlab-duel-summary-arm xlab-arm-${arm.toLowerCase()}"><span>${arm} / ${arm==='A'?'ORDINARY':'VIEW-MATCHED'} TEACHING</span>${value?`<h4>${esc(className(s.names,value.class_id))}</h4><strong class="xlab-duel-summary-score">${pct(value.score)}</strong>`:`<h4>${step?esc(statusLabel(step)):'Not measured'}</h4><p>No score substituted</p>`}</section>`;}).join('')}</div></div>`;
}
function duelSideMarkup(s,bounds,kind){
 const {width:w,height:h}=s.protocol,url=sourceURL(s.source),[x,y,x2,y2]=bounds,step=duelViews(s).find(value=>value.id==='duel-'+kind),dirty=!sameBounds(bounds,s.protocol.options.bounds),actual=step&&inputURL(step);
 const preview=kind==='keep'?`<defs><clipPath id="xlab-duel-keep-clip"><rect data-duel-window="keep" x="${x}" y="${y}" width="${x2-x}" height="${y2-y}"/></clipPath></defs><rect width="${w}" height="${h}" fill="#808080"/>${url?`<image href="${esc(url)}" width="${w}" height="${h}" clip-path="url(#xlab-duel-keep-clip)"/>`:''}`:`${url?`<image href="${esc(url)}" width="${w}" height="${h}"/>`:''}<rect data-duel-window="cover" x="${x}" y="${y}" width="${x2-x}" height="${y2-y}" fill="#808080"/>`;
 return `<section class="xlab-duel-side xlab-duel-${kind}" data-context-view="${kind}"><div class="xlab-panel-title"><span>${kind==='keep'?'02 / KEEP · GREY OUTSIDE':'03 / REMOVE · GREY INSIDE'}</span><h3>${kind==='keep'?'Selected region retained':'Surroundings retained'}</h3></div>${duelWinnerSummary(s,step,bounds)}<svg class="xlab-duel-preview" data-duel-preview="${kind}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Source preview: ${kind==='keep'?'retain inside, grey outside':'grey inside, retain outside'} the same window">${preview}</svg><p class="xlab-preview-tag" data-duel-preview-note="true">${dirty||!actual?'Draft preview · no new model response':'Declared-input preview · actual receipt below'}</p><p class="xlab-duel-record-bounds">Recorded bounds ${esc(boundsText(step))}</p>${actual?`<div class="xlab-duel-receipt-line"><img class="xlab-duel-receipt" src="${actual}" alt="Actual completed ${kind} input, ${esc(s.source.id)}"><span>Actual completed input<br>${esc(step.row_id)}</span></div>`:`<p class="xlab-duel-receipt-missing">${step?esc(statusLabel(step)):'Not measured'} · no completed input substituted</p>`}<details class="xlab-context-readings"><summary>Whole-class score changes and exact values</summary><div class="xlab-readings">${step?['A','B'].map(arm=>measurementCard(s,step,arm)).join(''):''}</div></details><button type="button" data-action="inspect" data-row="${esc(step?.row_id)}" data-focus-key="inspect-${kind}"${disabled(!actual||s.busy||s.pending)}>Return to this completed trial ↗</button></section>`;
}
function matchingRounds(s){return (s.duelRounds||[]).filter(round=>Number.isInteger(round.index)&&round.index>=0&&round.protocol?.kind==='duel'&&round.protocol.case_id===s.protocol.case_id&&round.protocol.source_sha256===s.protocol.source_sha256&&round.protocol.width===s.protocol.width&&round.protocol.height===s.protocol.height);}
function duelRoundsMarkup(s){
 const rounds=matchingRounds(s);
 return `<section class="xlab-duel-rounds"><div class="xlab-panel-title"><span>EVERY DECLARED ROUND / THIS EXACT SOURCE</span><h3>Keep the investigation, not a best score.</h3></div><div class="xlab-round-strip" data-scroll-key="rounds">${rounds.length?rounds.map(round=>`<button type="button" data-action="restore-round" data-index="${round.index}" data-round-index="${round.index}" data-focus-key="round-${round.index}" aria-pressed="${round.index===s.activeExperiment}"${disabled(s.busy||s.pending||s.canRestore===false)}><strong>Saved round ${round.index+1}</strong><span>${esc('['+round.protocol.options.bounds.join(', ')+']')}</span><span>${round.context?.completed??round.view?.completed??'—'} / ${round.context?.total??2} ${round.context?'primary views':'measured'} · ${round.context?.failed??round.view?.failed??'—'} failed</span></button>`).join(''):'<p>No saved rounds for this source yet. Moving a draft does not create a result.</p>'}</div><p>Restore is model-free. All declared rounds remain; no outcome ranking or hidden search.</p></section>`;
}
function duelAuxiliaryMarkup(s){
 const c=duelContext(s),aux=c?.auxiliary,counts=c?.request_counts,url=inputURL(aux);
 return `<section class="xlab-context-custody"><p><strong>3 primary views · 4 declared paired inputs</strong> A17 + B17 process each input. The unchanged original-byte auxiliary is an extra condition, not a fourth primary view.</p><p class="xlab-context-counts" role="status">For declared bounds ${esc('['+s.protocol.options.bounds.join(', ')+']')}: ${counts?`${counts.new} new · ${counts.reused} reused${counts.recorded?` · ${counts.recorded} recorded incomplete/failed`:''} · ${counts.total} declared conditions`:'Full receipt counts unavailable'}. Reuse does not run a model again.</p><details class="xlab-context-auxiliary"><summary>Original-byte auxiliary control · ${esc(statusLabel(aux))}</summary><p>Original encoded bytes are retained separately from the whole-image PNG control. Both remain in the existing declared plan and full export.</p>${url?`<div class="xlab-duel-receipt-line"><img src="${url}" alt="Actual completed original-byte auxiliary input"><span>Actual auxiliary receipt<br>${esc(aux.row_id)}</span></div><button type="button" data-action="inspect" data-row="${esc(aux.row_id)}" data-focus-key="inspect-original"${disabled(s.busy||s.pending)}>Inspect auxiliary receipt ↗</button>`:'<p>No completed auxiliary receipt substituted. Missing or failed work is not zero and is not retried automatically.</p>'}</details></section>`;
}
function duelMarkup(s){
 const bounds=duelWindow(s);if(!validWindow(bounds,s))return '<section class="xlab-failure" role="alert">The declared source window is unavailable. No substitute geometry or response is shown.</section>';
 return `<div class="xlab-duel-grid" data-preview-dirty="${!sameBounds(bounds,s.protocol.options.bounds)}">${duelSourceMarkup(s,bounds)}${['keep','cover'].map(kind=>duelSideMarkup(s,bounds,kind)).join('')}${duelAuxiliaryMarkup(s)}${duelRoundsMarkup(s)}</div>`;
}
function configurationMarkup(s){
 const locked=!canConfigure(s),protectedBounds=s.protocol?.options?.protectedBounds,draft=s.draftBounds;
 const hasDraft=Array.isArray(draft)&&draft.length===4&&draft.every(finite);
 return `<div class="xlab-configuration">${labNavigation(s.kind,Boolean(s.navigationLocked||s.busy||s.pending||s.mismatch))}${s.kind==='scan'?`<label class="xlab-protect"><input type="checkbox" data-action="protect" data-focus-key="protect"${protectedBounds?' checked':''}${disabled(locked||!hasDraft&&!protectedBounds)}>Protect current workbench region<span>${protectedBounds?esc('['+protectedBounds.join(', ')+']'):'Intersecting tiles will be skipped'}</span></label>`:`<p class="xlab-configuration-note">${s.kind==='duel'?'One full-canvas window. Grey outside versus grey inside. Only Run requests measurements.':'Nested samples · fixed 1 / .8 / .6 / .4 / .2 side fractions; actual clipped areas shown below.'}</p>`}</div>`;
}
function footerMarkup(s){
 const pending=Boolean(s.pending),valid=s.steps.some(step=>!step.skipped),completed=s.steps.filter(receipt),index=completed.findIndex(step=>step.id===s.selected?.id);
 const replay=s.kind==='zoom'&&completed.length>=2?`<div class="xlab-quick-replay"><label class="xlab-scrub">Scrub measured inputs<input type="range" data-action="scrub" data-focus-key="scrub" min="0" max="${completed.length-1}" value="${Math.max(0,index)}" step="1" aria-label="Scrub completed measured inputs" aria-valuetext="${index>=0?esc(completed[index].label):'No completed step selected'}"></label><button type="button" data-action="play" data-focus-key="play" aria-pressed="false"${disabled(s.busy||s.pending)}>Play measured</button><p data-replay-status="true" role="status">Replay selects stored measurements only. It cannot run models.</p></div>`:'';
 const note=s.kind==='duel'?!valid?'No valid samples: no controls or models will run.':pending?'An existing request must finish or be recovered.':s.busy?'Plan in progress. Close pauses after the accepted pair.':'Raw class scores—not certainty. Only Run requests measurements.':actionModelNote(s)+' Raw class scores—not certainty.';
 return `<footer class="xlab-footer${replay?' has-replay':''}"><div class="xlab-execution-state"><strong>${finite(s.needed)?s.needed:'—'} new paired ${s.needed===1?'test':'tests'} · ${finite(s.remaining)?s.remaining:'—'} inputs remaining</strong><span${s.kind==='duel'?'':' id="xlab-action-note"'}>${note}</span></div>${replay}<div class="xlab-run-actions">${s.kind==='duel'?`<button type="button" data-action="tighten" data-focus-key="tighten"${disabled(!canConfigure(s))}>Tighten window · 0.7× sides</button>`:`<button type="button" class="xlab-run" data-action="run" data-focus-key="run" aria-describedby="xlab-action-note"${disabled(!canRun(s))}>${scanCommandLabel(s)} ↗</button>`}<button type="button" data-action="stop" data-focus-key="stop"${disabled(!s.busy)}${s.busy?'':' hidden'}>Stop after this pair</button><button type="button" data-action="recover" data-focus-key="recover"${disabled(!pending||s.busy)}${pending?'':' hidden'}>Recover existing request</button></div></footer>`;
}
function headerFeedback(s){
 if(s.kind!=='duel'||!s.protocol||s.mismatch||!validWindow(s.protocol.options.bounds,s))return s.message?`<p class="xlab-message${s.error?' is-error':''}" role="${s.error?'alert':'status'}">${esc(s.message)}</p>`:'';
 const bounds=duelWindow(s),state=`<p class="xlab-duel-state" data-duel-result-state="true" data-draft="${!sameBounds(bounds,s.protocol.options.bounds)}" role="status">${esc(duelResultState(s,bounds))}</p>`;
 const message=!s.message?'':s.error||s.busy||s.pending?`<p class="xlab-message${s.error?' is-error':''}" role="${s.error?'alert':'status'}">${esc(s.message)}</p>`:`<details class="xlab-execution-note" data-focus-key="execution-note"><summary>Execution note</summary><p>${esc(s.message)}</p></details>`;
 return `<div class="xlab-duel-feedback"><p class="xlab-context-question">How does retaining the selected region or its surroundings change each student's answer?</p><div class="xlab-completion-action">${state}${duelRunMarkup(s)}</div><p id="xlab-action-note" class="xlab-run-models">${actionModelNote(s)}</p>${message}</div>`;
}
function headerMarkup(s){
 const views=s.kind==='duel'?duelViews(s):null,view=views?{completed:views.filter(receipt).length,total:3,failed:views.filter(v=>['failed','custody_failed'].includes(v.status)).length}:s.view,title=s.kind==='scan'?'Region Scanner':s.kind==='duel'?'Keep / Remove':'Zoom Ladder';
 return `<header class="xlab-header${s.kind==='duel'?' xlab-header-duel':''}"><div class="xlab-heading"><div><p class="xlab-eyebrow">FLOWERS / INDEPENDENT INPUT EXPERIMENT</p><h2 id="xlab-title">${title}</h2><p class="xlab-source">${esc(s.source?.title||'Source unavailable')} · ${esc(s.protocol?.case_id||'No source')} · ${esc(s.protocol?.width||'—')} × ${esc(s.protocol?.height||'—')} px</p></div><div class="xlab-heading-actions"><div class="xlab-completion"><strong>${view?.completed??'—'}<span> / ${view?.total??'—'}</span></strong><span>measured · ${view?.failed??'—'} failed</span></div><button type="button" data-action="close" data-focus-key="close">${s.busy?'Close · pause after pair':'Close ×'}</button></div></div>${configurationMarkup(s)}${headerFeedback(s)}</header>`;
}
export function experimentMarkup(snapshot={}){
 // One closed, focus-only hook per active instrument; no new handler/Run.
 const target={scan:'type="checkbox" data-action="protect"',zoom:'data-focus-plane="true"',duel:'data-duel-plane="true"'}[snapshot.protocol?.kind];
 const markup=renderExperimentMarkup(snapshot);
 return target?markup.replace(target,target+' data-guide-editor="true"'):markup;
}
function renderExperimentMarkup(snapshot={}){
 const s=context(snapshot),view=s.view,hash=s.protocol?.source_sha256;
 const body=s.mismatch?'<section class="xlab-failure" role="alert"><h3>Source/protocol mismatch</h3><p>No measurements are shown for a substitute image. Close and restore the exact source through the workbench.</p></section>':!s.protocol?'<section class="xlab-failure"><h3>No experiment configured</h3><p>Open a source-bound experiment from the workbench.</p></section>':s.kind==='scan'?scanMarkup(s):s.kind==='duel'?duelMarkup(s):zoomMarkup(s);
 return `<div class="xlab-shell" data-kind="${s.kind}" data-reduced="${Boolean(s.reduced)}">${headerMarkup(s)}<div class="xlab-body" data-scroll-key="body">${body}<div class="xlab-boundary" id="xlab-boundary"><p><strong>Input sensitivity, not attention, explanation or improvement.</strong> Crop truth is unverified. This Flowers model must choose among 102 flower classes, even for unrelated images; scores are uncalibrated.</p><details><summary>Source / measurement identity</summary><p>Source ${esc(s.protocol?.case_id)}<br>SHA256 ${esc(hash||'Unavailable')}<br>Measurement values and input thumbnails require an actual completed receipt. Source previews are explicitly labelled drafts or declared-input previews. Failed, missing, skipped and unresolved steps are not zero; no automatic retry is performed.</p></details></div></div>${footerMarkup(s)}</div>`;
}

// While a native range is active, patch the surrounding DOM in place. Keeping
// only focus is insufficient: detaching the input (or an ancestor) cancels drag.
function syncAttributes(live,wanted,range){
 for(const attr of [...live.attributes])if(!(live===range&&attr.name==='value')&&!wanted.hasAttribute(attr.name))live.removeAttribute(attr.name);
 for(const attr of wanted.attributes)if(!(live===range&&attr.name==='value')&&live.getAttribute(attr.name)!==attr.value)live.setAttribute(attr.name,attr.value);
 if(live.nodeName==='INPUT'&&live!==range){live.value=wanted.value;live.checked=wanted.checked;}
}
function patchSiblings(parent,live,wanted,anchor,range,nextRange){
 for(let i=0;i<Math.max(live.length,wanted.length);i++){
  if(!wanted[i])live[i].remove();
  else if(!live[i])parent.insertBefore(wanted[i].cloneNode(true),anchor);
  else patchNode(live[i],wanted[i],range,nextRange);
 }
}
function patchNode(live,wanted,range,nextRange){
 if(live===range){syncAttributes(live,wanted,range);return;}
 if(live.isEqualNode(wanted))return;
 if(live.nodeType!==wanted.nodeType||live.nodeName!==wanted.nodeName){live.replaceWith(wanted.cloneNode(true));return;}
 if(live.nodeType===3){live.nodeValue=wanted.nodeValue;return;}
 syncAttributes(live,wanted,range);
 const children=[...live.childNodes],nextChildren=[...wanted.childNodes];
 if(live.contains(range)){
  const branch=children.findIndex(node=>node.contains(range)),nextBranch=nextChildren.findIndex(node=>node.contains(nextRange));
  patchSiblings(live,children.slice(0,branch),nextChildren.slice(0,nextBranch),children[branch],range,nextRange);
  patchNode(children[branch],nextChildren[nextBranch],range,nextRange);
  patchSiblings(live,children.slice(branch+1),nextChildren.slice(nextBranch+1),null,range,nextRange);
 }else patchSiblings(live,children,nextChildren,null,range,nextRange);
}
function updateViewTree(root,markup,held){
 if(!root.open||!root.firstElementChild||!root.ownerDocument.createElement)return false;
 const template=root.ownerDocument.createElement('template');template.innerHTML=markup;
 const range=held&&root.contains(held)&&held.dataset.focusKey?held:null;
 const nextRange=range?[...template.content.querySelectorAll('[data-focus-key]')].find(node=>node.dataset.focusKey===range.dataset.focusKey):null;
 // Keep images/graphs attached on normal selections too; only protect a live
 // pointer target when it still exists in the next view.
 patchNode(root.firstElementChild,template.content.firstElementChild,nextRange?range:null,nextRange);return true;
}

export function mountExperimentLab({root,onConfigure=()=>{},onRun=()=>{},onStop=()=>{},onRecover=()=>{},onInspect=()=>{},onSelect=()=>{},onClose=()=>{},onRestore=null}){
 if(!root)throw new Error('An empty native experiment dialog is required.');
 let snapshot=null,playing=false,timer=null,replayIndex=0,replayIds=[],opener=null,closeNotified=true,signature='',requestedFocus=null,rangeInput=null,gesture=null,previewBounds=null,previewFrame=null;
 const frameAPI=root.ownerDocument.defaultView||globalThis,preloaded=new Map();
 root.classList.add('experiment-lab');root.setAttribute('aria-labelledby','xlab-title');root.setAttribute('aria-describedby','xlab-boundary');
 const current=()=>context(snapshot||{});
 const completed=()=>current().steps.filter(receipt);
 function replayUI(){const button=root.querySelector('[data-action="play"]');if(button){button.textContent=playing?'Pause replay':'Play measured';button.setAttribute('aria-pressed',String(playing));}const note=root.querySelector('[data-replay-status]');if(note)note.textContent=playing?'Replaying measured receipts only. No models are running for replay.':'Replay selects stored measurements only. It cannot run models.';}
 function stopReplay(){if(timer!==null)clearInterval(timer);timer=null;playing=false;replayUI();}
 function notifyClose(){if(!closeNotified){closeNotified=true;onClose();}}
 function cancelPreview(){if(previewFrame!==null)frameAPI.cancelAnimationFrame?.(previewFrame);previewFrame=null;gesture=null;previewBounds=null;}
 function close(){rangeInput=null;cancelPreview();stopReplay();if(!root.open)return;notifyClose();root.close();}
 function open(){if(!snapshot)render({});if(root.open)return;opener=root.ownerDocument?.activeElement;closeNotified=false;root.showModal();root.querySelector('[data-action="close"]')?.focus({preventScroll:true});}
 function render(next){
  const nextContext=context(next),previous=current();
  if(nextContext.kind!=='duel'||!canConfigure(nextContext)||previous.protocol?.case_id!==next.protocol?.case_id||previous.protocol?.source_sha256!==next.protocol?.source_sha256)cancelPreview();
  if(!gesture&&previewBounds&&sameBounds(previewBounds,next.protocol?.options?.bounds))previewBounds=null;
  const nextSignature=JSON.stringify([next.protocol?.case_id,next.protocol?.source_sha256,next.protocol?.kind,next.protocol?.options,next.protocol?.steps.map(step=>[step.id,step.bounds])]);
  if(nextSignature!==signature||next.busy||next.pending)stopReplay();signature=nextSignature;snapshot=next;
  const active=root.ownerDocument?.activeElement,focusKey=requestedFocus||(root.contains(active)?active?.dataset?.focusKey:null);requestedFocus=null;
  const positions=[...root.querySelectorAll('[data-scroll-key]')].map(node=>({key:node.dataset.scrollKey,top:node.scrollTop,left:node.scrollLeft}));
  const range=gesture?.plane||rangeInput|| (active?.nodeName==='INPUT'&&active.type==='range'?active:null),markup=experimentMarkup({...next,previewBounds,gestureActive:Boolean(gesture),canRestore:typeof onRestore==='function'});
  root.classList.toggle('xlab-reduced',Boolean(next.reduced));const kept=updateViewTree(root,markup,range);
  if(!kept){rangeInput=null;root.innerHTML=markup;}
  for(const node of root.querySelectorAll('[data-scroll-key]')){const saved=positions.find(value=>value.key===node.dataset.scrollKey);if(saved){node.scrollTop=saved.top;node.scrollLeft=saved.left;}}
  if(focusKey&&!(kept&&range&&focusKey===range.dataset.focusKey))[...root.querySelectorAll('[data-focus-key]')].find(node=>node.dataset.focusKey===focusKey)?.focus({preventScroll:true});
  replayUI();preloadNearby();
 }
 function select(id){if(current().steps.some(step=>step.id===id))onSelect(id);}
 function configure(patch,kind=current().kind){
  const s=current();if(!canConfigure(s)||gesture)return;
  if(kind==='duel'){const bounds=patch.bounds||(s.kind==='duel'?s.protocol.options.bounds:validWindow(s.draftBounds,s)?s.draftBounds:defaultWindow(s));if(validWindow(bounds,s))onConfigure(kind,{bounds:[...bounds]});}
  else onConfigure(kind,{...(s.kind==='duel'?{protectedBounds:null,focus:[.5,.5]}:s.protocol.options),...patch});
 }
 function preloadNearby(){
  const ImageConstructor=root.ownerDocument.defaultView?.Image;if(!ImageConstructor)return;
  const all=completed(),selected=all.findIndex(step=>step.id===current().selected?.id),urls=all.slice(Math.max(0,selected-1),Math.max(0,selected-1)+3).map(inputURL);
  for(const [url,image] of preloaded)if(!urls.includes(url)){image.src='';preloaded.delete(url);}
  for(const url of urls)if(!preloaded.has(url)){const image=new ImageConstructor();image.decoding='async';image.src=url;preloaded.set(url,image);}
 }
 function paintPreview(){
  previewFrame=null;const s=current(),bounds=previewBounds;if(s.kind!=='duel'||!bounds)return;
  const [x,y,x2,y2]=bounds;
  for(const rect of root.querySelectorAll('[data-duel-window]'))for(const [name,value] of Object.entries({x,y,width:x2-x,height:y2-y}))rect.setAttribute(name,String(value));
  const handle=s.protocol.width/7;for(const node of root.querySelectorAll('[data-duel-handle]')){node.setAttribute('x',String(x2-handle/2));node.setAttribute('y',String(y2-handle/2));}
  for(const node of root.querySelectorAll('[data-duel-grip]'))node.setAttribute('d',`M${x2-s.protocol.width/30} ${y2}H${x2}V${y2-s.protocol.height/30}`);
  for(const node of root.querySelectorAll('[data-duel-bounds]'))node.textContent=windowSummary(bounds,s);
  for(const node of root.querySelectorAll('[data-duel-result-state]')){node.textContent=duelResultState(s,bounds);node.setAttribute('data-draft',String(!sameBounds(bounds,s.protocol.options.bounds)));}
  for(const node of root.querySelectorAll('[data-duel-summary-step]')){const step=duelViews(s).find(value=>value.id===node.dataset.duelSummaryStep);node.textContent=duelSummaryContext(s,step,bounds);}
  for(const node of root.querySelectorAll('[data-duel-preview-note]'))node.textContent=sameBounds(bounds,s.protocol.options.bounds)?'Declared-input preview · read actual receipts below':'Draft preview · no new model response';
  const run=root.querySelector('[data-action="run"]'),tighten=root.querySelector('[data-action="tighten"]');if(run)run.disabled=!canRun({...s,previewBounds,gestureActive:Boolean(gesture)});if(tighten)tighten.disabled=Boolean(gesture)||!canConfigure(s);
  root.querySelector('.xlab-duel-grid')?.setAttribute('data-preview-dirty',String(!sameBounds(bounds,s.protocol.options.bounds)));
 }
 function queuePreview(){if(previewFrame!==null)return;if(frameAPI.requestAnimationFrame)previewFrame=frameAPI.requestAnimationFrame(paintPreview);else paintPreview();}
 function commitWindow(bounds){previewBounds=[...bounds];paintPreview();configure({bounds:[...bounds]},'duel');}
 function updateGesture(event){
  if(!gesture||event.pointerId!==gesture.pointerId)return;
  const s=current(),point=sourcePoint(gesture.plane,event,s,true);if(!point)return;
  if(gesture.mode==='move')previewBounds=moveWindow(gesture.bounds,Math.round(point[0]-gesture.start[0]),Math.round(point[1]-gesture.start[1]),s);
  else if(gesture.mode==='resize')previewBounds=[gesture.bounds[0],gesture.bounds[1],clamp(Math.round(point[0]),gesture.bounds[0]+32,s.protocol.width),clamp(Math.round(point[1]),gesture.bounds[1]+32,s.protocol.height)];
  else previewBounds=windowFromPoints(gesture.start,point,s);
  queuePreview();
 }
 function toggleReplay(){
  if(playing){stopReplay();return;}
  const s=current();replayIds=completed().map(step=>step.id);if(s.busy||s.pending||s.mismatch||replayIds.length<2)return;
  replayIndex=replayIds.indexOf(s.selected?.id);if(replayIndex<0||replayIndex===replayIds.length-1){replayIndex=0;select(replayIds[0]);}
  playing=true;replayUI();timer=setInterval(()=>{replayIndex++;if(!root.open||replayIndex>=replayIds.length){stopReplay();return;}select(replayIds[replayIndex]);if(replayIndex===replayIds.length-1)stopReplay();},1500);
 }
 root.addEventListener('click',event=>{
  const step=event.target.closest('[data-step]');if(step){step.focus?.({preventScroll:true});select(step.dataset.step);return;}
  const button=event.target.closest('[data-action]');if(!button||button.disabled)return;
  const action=button.dataset.action,s=current();
  if(action==='close')close();else if(action==='run'&&canRun({...s,previewBounds,gestureActive:Boolean(gesture)}))onRun();else if(action==='stop'&&s.busy)onStop();else if(action==='recover'&&s.pending&&!s.busy)onRecover();
  else if(action==='inspect'&&!s.busy&&!s.pending&&(s.kind==='duel'?duelReceipts(s):s.steps).some(value=>receipt(value)&&value.row_id===button.dataset.row))onInspect(button.dataset.row);
  else if(action==='tighten'&&s.kind==='duel'&&!gesture&&canConfigure(s))commitWindow(tightenedWindow(previewBounds||s.protocol.options.bounds,s));
  else if(action==='restore-round'&&s.kind==='duel'&&!s.busy&&!s.pending&&typeof onRestore==='function'){const index=Number(button.dataset.index);if(matchingRounds(s).some(round=>round.index===index))onRestore(index);}
  else if(action==='play')toggleReplay();else if(['mode-scan','mode-zoom','mode-duel'].includes(action)){stopReplay();configure({},action.slice(5));}
 });
 root.addEventListener('change',event=>{if(event.target.type==='range')rangeInput=null;if(event.target.dataset.action==='protect'){const s=current();if(!event.target.checked||Array.isArray(s.draftBounds))configure({protectedBounds:event.target.checked?[...s.draftBounds]:null},'scan');}});
 root.addEventListener('input',event=>{
  if(event.target.type==='range')rangeInput=event.target;
  const action=event.target.dataset.action;if(action==='scrub'){stopReplay();const step=completed()[Number(event.target.value)];if(step)select(step.id);}
  else if(action==='focus-x'||action==='focus-y'){const point=[...focusPoint(current())];point[action==='focus-x'?0:1]=Math.max(0,Math.min(1,Number(event.target.value)/100));configure({focus:point},'zoom');}
 });
 root.addEventListener('pointerdown',event=>{
  if(event.target.type==='range')rangeInput=event.target;
  const duelPlane=event.target.closest('[data-duel-plane]'),s=current();
  if(duelPlane&&event.button===0&&s.kind==='duel'&&canConfigure(s)&&!gesture){
   const point=sourcePoint(duelPlane,event,s);if(!point)return;event.preventDefault();duelPlane.focus?.({preventScroll:true});
   const bounds=[...(previewBounds||s.protocol.options.bounds)],mode=event.target.closest('[data-duel-handle]')?'resize':event.target.closest('[data-duel-move]')?'move':'draw';
   gesture={plane:duelPlane,pointerId:event.pointerId,start:point,bounds,mode};duelPlane.setPointerCapture?.(event.pointerId);
   previewBounds=mode==='draw'?windowFromPoints(point,point,s):bounds;queuePreview();return;
  }
  const plane=event.target.closest('[data-focus-plane]');if(!plane||event.button!==0||!canConfigure(current()))return;
  const point=sourcePoint(plane,event,s);if(point)configure({focus:[point[0]/s.protocol.width,point[1]/s.protocol.height]},'zoom');
 });
 root.addEventListener('pointermove',updateGesture);
 root.addEventListener('pointerup',event=>{rangeInput=null;if(!gesture||event.pointerId!==gesture.pointerId)return;updateGesture(event);const bounds=[...previewBounds],plane=gesture.plane;gesture=null;if(previewFrame!==null)frameAPI.cancelAnimationFrame?.(previewFrame);previewFrame=null;plane.releasePointerCapture?.(event.pointerId);commitWindow(bounds);});
 root.addEventListener('pointercancel',()=>{rangeInput=null;if(gesture){cancelPreview();render(snapshot);}});
 root.addEventListener('lostpointercapture',event=>{if(gesture&&event.pointerId===gesture.pointerId){cancelPreview();render(snapshot);}});
 root.addEventListener('keydown',event=>{
  const duelPlane=event.target.closest('[data-duel-plane]');
  if(duelPlane&&event.key==='Escape'&&gesture){event.preventDefault();cancelPreview();render(snapshot);return;}
  if(duelPlane&&current().kind==='duel'&&canConfigure(current())&&['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key)){
   event.preventDefault();const s=current(),bounds=[...(previewBounds||s.protocol.options.bounds)],dx=event.key==='ArrowLeft'?-10:event.key==='ArrowRight'?10:0,dy=event.key==='ArrowUp'?-10:event.key==='ArrowDown'?10:0;
   commitWindow(event.shiftKey?[bounds[0],bounds[1],clamp(bounds[2]+dx,bounds[0]+32,s.protocol.width),clamp(bounds[3]+dy,bounds[1]+32,s.protocol.height)]:moveWindow(bounds,dx,dy,s));return;
  }
  const plane=event.target.closest('[data-focus-plane]');
  if(plane&&canConfigure(current())&&['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home'].includes(event.key)){event.preventDefault();const point=[...focusPoint(current())],amount=event.shiftKey ? .1 : .02;if(event.key==='Home')point.splice(0,2,.5,.5);else{const axis=['ArrowLeft','ArrowRight'].includes(event.key)?0:1;point[axis]=Math.max(0,Math.min(1,point[axis]+(['ArrowLeft','ArrowUp'].includes(event.key)?-amount:amount)));}configure({focus:point},'zoom');return;}
  const step=event.target.closest('[data-step]');if(!step)return;
  if((event.key==='Enter'||event.key===' ')&&step.tagName?.toLowerCase()!=='button'){event.preventDefault();select(step.dataset.step);}
  if(step.dataset.filmStep&&['ArrowLeft','ArrowRight'].includes(event.key)){event.preventDefault();const steps=current().steps,index=steps.findIndex(value=>value.id===step.dataset.step),next=steps[index+(event.key==='ArrowRight'?1:-1)];if(next){requestedFocus='film-'+next.id;select(next.id);}}
 });
 root.addEventListener('cancel',event=>{event.preventDefault();close();});
 root.addEventListener('close',()=>{if(root.open)return;rangeInput=null;cancelPreview();stopReplay();notifyClose();if(opener?.isConnected&&!opener.disabled)opener.focus({preventScroll:true});});
 return {render,open,close,getDraftContext:()=>Object.freeze({bounds:previewBounds?Object.freeze([...previewBounds]):null,
  gesture:Boolean(gesture),rangeActive:Boolean(rangeInput)})};
}
