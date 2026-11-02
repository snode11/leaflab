/* Additive instrument for already completed LeafLab Flowers outputs.
 * Switching a view selects an existing probability vector. It never changes
 * fusion weights, runs a model, assigns tile scores, or interprets attention.
 */
const MODES = Object.freeze(['overview', 'detail', 'fused']);
const LABELS = Object.freeze({overview:'Whole', detail:'Nine details', fused:'Together'});
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, character => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[character]));
const percent = value => `${(value * 100).toFixed(2)}%`;
const title = value => String(value ?? '').replace(/^./, character => character.toUpperCase());
const topTwo = values => values.map((score, id) => ({score, id})).sort((a,b) => b.score-a.score || a.id-b.id).slice(0,2);
const validVector = values => Array.isArray(values) && values.length===102 && values.every(value => Number.isFinite(value) && value>=0 && value<=1);

export class TenViewInstrument {
  constructor({classNames=[], onClose=()=>{}, onRetry=()=>{}}={}) {
    this.classNames=classNames;
    this.onClose=onClose;
    this.onRetry=onRetry;
    this.mode='fused';
    this.key=null;
    this.context=null;
    this.workspace=null;
    this.drag=null;
    this.suppressClick=false;
  }

  render(context) {
    const key=`${context.photoId || ''}:${context.requestId || context.result?.request_id || ''}:${context.image?.sha256 || ''}`;
    if(key!==this.key) { this.mode='fused'; this.key=key; }
    this.context=context;
    this.drag=null;
    if(!this.hasResult()) return this.renderUnavailable();
    return `<section class="tv-photo-surface image-surface" aria-label="Ten captured views of the current photograph">
      <div class="tv-heading"><div><span class="eyebrow">Same photograph · same completed run</span><h2>Pull apart the answer.</h2></div><button type="button" class="tv-back" data-ten-close aria-label="Return to the original photograph workspace">↖ Back to photo</button></div>
      <div class="tv-tabs" role="group" aria-label="Choose one measured output">${this.renderTabs()}</div>
      <div class="tv-stage" tabindex="0" role="button" aria-label="Click photo for the next saved view. Drag or use the named buttons to choose a view. No models running.">
        <div class="tv-board" data-ten-board>${this.renderBoard()}</div>
        <div class="tv-gesture"><div data-ten-track aria-hidden="true">${this.renderTrack()}</div><p data-ten-next>${this.nextAction()}</p></div>
      </div>
      <div class="tv-source"><img src="${escapeHTML(context.image.url)}" alt="Original source photograph" draggable="false"><div><strong>${escapeHTML(context.title || 'Current photograph')}</strong><span>${context.reference?`Source label: ${escapeHTML(title(context.reference.display_name || this.classNames[context.reference.class_id]))}`:'Own photograph · source label unknown'}</span></div><span class="tv-same-pixels">Identical input<br>to A17 + B17</span></div>
      <div class="tv-receipt">${escapeHTML(context.evidenceLabel || 'Completed CPU result · no new inference')}</div>
    </section>
    <section class="tv-results result-surface" aria-label="Measured A17 and B17 branch results">
      <div class="tv-result-heading"><span class="eyebrow" data-ten-output-label>${this.outputLabel()}</span><span class="model-chip">Saved A17 + B17 · No models running</span></div>
      <div class="tv-cards" data-ten-cards>${this.renderCards()}</div>
      <div class="tv-takeaway" data-ten-takeaway>${this.renderTakeaway()}</div>
      <p class="tv-limit">Uncalibrated scores among 102 classes.<br>One selected photograph is not an accuracy estimate.</p>
      <p class="tv-action-status" role="status" aria-live="polite" aria-atomic="true" data-ten-announcement>Click the photograph to change the displayed saved output.</p>
    </section>`;
  }

  hasResult() {
    const result=this.context?.result;
    return !!result && ['A','B'].every(key=>{
      const model=result.models?.[key];
      return model && validVector(model.prediction?.probabilities) && validVector(model.branches?.overview_probabilities) && validVector(model.branches?.detail_probabilities) && Array.isArray(model.views) && model.views.length===10 && model.views.every(view=>typeof view.data_base64==='string' && view.data_base64.length>0);
    });
  }

  renderUnavailable() {
    const context=this.context;
    if(context.loading)return `<section class="tv-photo-surface image-surface tv-unavailable" aria-busy="true"><div class="tv-heading"><div><span class="eyebrow">Same photograph · saved result</span><h2>Pull apart the answer.</h2></div><button type="button" class="tv-back" data-ten-close>↖ Back to photo</button></div><div class="tv-unavailable-photo">${context.image?.url?`<img src="${escapeHTML(context.image.url)}" alt="Current photograph; reading its saved branch receipt" draggable="false">`:''}</div><div class="tv-receipt">Reading this photograph’s bound receipt. No model runs.</div></section><section class="tv-results result-surface tv-unavailable-copy tv-loading-copy" role="status"><span class="tv-loading-mark" aria-hidden="true">↗</span><span class="eyebrow">Opening the saved branch outputs</span><h2>The same photo.<br>Its measured views.</h2><p>Reading the recorded Whole, Nine details and Together outputs. The results appear when their exact receipt is verified.</p><button type="button" class="secondary" data-ten-close>Back to photo</button></section>`;
    const missing=context.unavailableKind==='missing-receipt',failed=context.unavailableKind==='read-failed';
    return `<section class="tv-photo-surface image-surface tv-unavailable"><div class="tv-heading"><div><span class="eyebrow">Ten-view instrument</span><h2>Pull apart the answer.</h2></div><button type="button" class="tv-back" data-ten-close>↖ Back to photo</button></div><div class="tv-unavailable-photo">${context.image?.url?`<img src="${escapeHTML(context.image.url)}" alt="Current photograph; no branch results available" draggable="false">`:''}</div><div class="tv-receipt">No scores have been substituted.</div></section><section class="tv-results result-surface tv-unavailable-copy"><span class="eyebrow">${missing?'Branch receipt not included':failed?'Saved receipt could not be opened':'No measured branch output'}</span><h2>${missing?'The final comparison remains available.':failed?'Keep the result. Retry its receipt.':'This photograph needs its own result.'}</h2><p>${escapeHTML(context.unavailableReason || 'This record does not contain the current photograph’s ten captures and measured branch scores.')}</p><p>The original photo and existing tools remain available.</p>${failed?'<button type="button" class="primary purple" data-ten-retry>Retry saved receipt · no model run</button>':''}<button type="button" class="secondary" data-ten-close>Back to photo</button></section>`;
  }

  renderTrack(){return `<div class="tv-drag-track" style="--stop:${MODES.indexOf(this.mode)}"><i></i><span>Whole</span><span>Nine details</span><span>Together</span></div>`;}
  nextAction(){return `Click photo → ${LABELS[MODES[(MODES.indexOf(this.mode)+1)%3]]} · or drag to choose`;}

  outputLabel() {
    return {overview:'Whole-view result',detail:'Pooled detail result · all nine',fused:'Final result · fixed ½ + ½'}[this.mode];
  }

  renderTabs() {
    return MODES.map((mode,index)=>`<button type="button" class="tv-tab" data-ten-mode="${mode}" aria-pressed="${this.mode===mode}"><span class="tv-step">${index+1}</span><span>${LABELS[mode]}<small>${{overview:'One overview',detail:'One pooled output',fused:'Fixed combination'}[mode]}</small></span></button>`).join('');
  }

  capture(view, caption='') {
    return `<figure class="tv-capture"><img src="data:image/png;base64,${escapeHTML(view.data_base64)}" alt="${escapeHTML(caption || `Captured detail ${view.index}`)}" draggable="false">${caption?`<figcaption>${escapeHTML(caption)}</figcaption>`:''}</figure>`;
  }

  detailGrid(compact=false) {
    return `<div class="tv-grid ${compact?'tv-grid-compact':''}" aria-label="Nine actual overlapping detail captures, pooled together into one output">${this.context.result.models.A.views.slice(1).map(view=>`<figure><img src="data:image/png;base64,${escapeHTML(view.data_base64)}" alt="Captured detail ${view.index}, original bounds ${escapeHTML(view.bounds?.join(', ') || '')}" draggable="false"><span aria-hidden="true">${view.index}</span></figure>`).join('')}</div>`;
  }

  renderBoard() {
    const overview=this.context.result.models.A.views[0];
    if(this.mode==='overview') return `<div class="tv-whole-layout">${this.capture(overview,'Whole photograph · actual 224 × 224 input')}<div class="tv-board-caption"><span class="tv-number">1</span><strong>The whole view</strong><p>Both students receive these same pixels.</p></div></div>`;
    if(this.mode==='detail') return `<div class="tv-detail-layout">${this.detailGrid()}<div class="tv-board-caption"><span class="tv-number">9</span><strong>Overlapping details</strong><p>One pooled detail result.<br>No individual tile scores.</p></div></div>`;
    return `<div class="tv-fusion-layout"><div class="tv-fusion-half">${this.capture(overview)}<div class="tv-weight"><b>½</b><span>Whole-view<br>scores</span></div></div><span class="tv-plus" aria-hidden="true">+</span><div class="tv-fusion-half">${this.detailGrid(true)}<div class="tv-weight"><b>½</b><span>Pooled detail<br>scores</span></div></div><p class="tv-fusion-note">The original fixed combination. No weight is being adjusted.</p></div>`;
  }

  vector(model, mode=this.mode) {
    if(mode==='overview') return model.branches.overview_probabilities;
    if(mode==='detail') return model.branches.detail_probabilities;
    return model.prediction.probabilities;
  }

  className(id) { return title(this.classNames[id] || `Class ${id}`); }

  renderCards() {
    const reference=this.context.reference;
    return ['A','B'].map(key=>{
      const [winner,next]=topTwo(this.vector(this.context.result.models[key]));
      const matches=reference && winner.id===reference.class_id;
      const badge=reference?(matches?'Matches source label':'Doesn’t match source label'):'No reference label';
      return `<article class="tv-card tv-card-${key.toLowerCase()}" data-ten-model="${key}"><div class="tv-card-top"><strong>${key==='A'?'Ordinary teaching':'Corresponding-view teaching'}</strong><span>${key}17</span></div><div class="tv-prediction"><h3>${escapeHTML(this.className(winner.id))}</h3><div class="tv-score">${percent(winner.score)}<small>raw score</small></div></div><div class="tv-card-bottom"><span class="tv-match ${reference?(matches?'is-match':'is-miss'):'is-unknown'}">${reference?(matches?'✓':'−'):'−'} ${badge}</span><p class="tv-runner">Next: ${escapeHTML(this.className(next.id))} <b>${percent(next.score)}</b></p></div></article>`;
    }).join('');
  }

  renderTakeaway() {
    const reference=this.context.reference;
    if(!reference) return '<strong>Follow the measured competition.</strong><p>The three positions expose completed outputs. Without a reference label, this photo cannot establish which answer is correct.</p>';
    const models=this.context.result.models;
    const matches=(key,mode)=>topTwo(this.vector(models[key],mode))[0].id===reference.class_id;
    let heading, text;
    if(this.mode==='overview') {
      if(matches('A','overview') && matches('B','overview')) {
        heading='Both whole views match.';
        text=!matches('A','fused')?'Watch what happens to A17 when the detail scores join the whole view.':'Now compare the pooled details with these whole-view outputs.';
      } else {
        heading=matches('A','overview')&&!matches('B','overview')?'B17’s whole-view answer misses.':'A whole-view output can already fail.';
        text='Keep the source label in sight as you move to the nine details.';
      }
    } else if(this.mode==='detail') {
      if(!matches('A','detail') && !matches('B','detail')) {
        heading='Both detail winners are wrong.';
        text='B17’s pooled detail answer is still wrong. These are two outputs across all nine details.';
      } else if(matches('A','detail') && !matches('B','detail')) {
        heading='More views do not guarantee a correction.';
        text='A17’s pooled details match the source. B17’s pooled details still miss it.';
      } else {
        heading='Details change the competition.';
        text='This is one pooled output per student, not nine independently scored flower predictions.';
      }
    } else if(!matches('A','fused') && matches('B','fused')) {
      heading='A correction, with a visible weakness.';
      text=!matches('B','detail')?`B17’s final answer matches, even though its detail winner is wrong.${matches('A','overview')?' A17’s detail scores overturn its whole-view answer.':''}`:'B17 matches this source label; A17 does not. The completed study measures how often that happens.';
    } else if(matches('A','fused') && !matches('B','fused')) {
      heading='The regression remains.';
      const bWhole=topTwo(this.vector(models.B,'overview'))[0].id,bDetail=topTwo(this.vector(models.B,'detail'))[0].id;
      text=bWhole===bDetail?`Both B17 branches favor ${this.className(bWhole).toLowerCase()}. Combining them keeps that wrong answer.`:'B17’s combined answer misses the source label. Better on average does not mean every photograph improves.';
    } else {
      heading=matches('A','fused')?'Both final answers match.':'Both final answers miss.';
      text='The three positions expose how the completed branch scores combine. This photograph is one selected example.';
    }
    return `<strong>${escapeHTML(heading)}</strong><p>${escapeHTML(text)}</p>`;
  }

  bind(workspace) {
    this.workspace=workspace;
    workspace.querySelectorAll('[data-ten-close]').forEach(button=>button.addEventListener('click',()=>this.onClose()));
    workspace.querySelectorAll('[data-ten-retry]').forEach(button=>button.addEventListener('click',()=>this.onRetry()));
    if(!this.hasResult()) return;
    workspace.querySelectorAll('[data-ten-mode]').forEach(button=>button.addEventListener('click',()=>this.setMode(button.dataset.tenMode)));
    const stage=workspace.querySelector('.tv-stage');
    stage.addEventListener('click',event=>{
      if(this.suppressClick){this.suppressClick=false;return;}
      event.preventDefault();this.setMode(MODES[(MODES.indexOf(this.mode)+1)%3]);
    });
    stage.addEventListener('keydown',event=>{
      const key=event.key;
      if(key==='Enter'||key===' '){event.preventDefault();event.stopPropagation();this.setMode(MODES[(MODES.indexOf(this.mode)+1)%3]);return;}
      if(!['ArrowLeft','ArrowRight','Home','End'].includes(key)) return;
      event.preventDefault(); event.stopPropagation();
      const index=MODES.indexOf(this.mode);
      this.setMode(MODES[key==='Home'?0:key==='End'?2:Math.max(0,Math.min(2,index+(key==='ArrowRight'?1:-1)))]);
    });
    stage.addEventListener('pointerdown',event=>{
      if(event.button!==0) return;
      event.preventDefault();
      stage.focus({preventScroll:true});
      stage.setPointerCapture(event.pointerId);
      this.suppressClick=false;this.drag={id:event.pointerId,startX:event.clientX,moved:false};
    });
    stage.addEventListener('pointermove',event=>{if(this.drag?.id===event.pointerId&&(this.drag.moved||Math.abs(event.clientX-this.drag.startX)>=8)){this.drag.moved=true;stage.classList.add('is-dragging');this.selectPosition(event.clientX);}});
    const finish=event=>{
      if(this.drag?.id!==event.pointerId) return;
      this.suppressClick=this.drag.moved;this.drag=null; stage.classList.remove('is-dragging');
      if(stage.hasPointerCapture(event.pointerId))stage.releasePointerCapture(event.pointerId);
    };
    stage.addEventListener('pointerup',finish);
    stage.addEventListener('pointercancel',finish);
    stage.addEventListener('lostpointercapture',()=>{this.drag=null;stage.classList.remove('is-dragging');});
  }

  selectPosition(clientX) {
    const bounds=this.workspace.querySelector('.tv-stage').getBoundingClientRect();
    if(bounds.width<=0)return;
    const index=Math.min(2,Math.max(0,Math.floor((clientX-bounds.left)/bounds.width*3)));
    this.setMode(MODES[index]);
  }

  setMode(mode) {
    if(!MODES.includes(mode) || !this.hasResult())return;
    if(mode===this.mode){if(this.workspace?.isConnected)this.workspace.querySelector('[data-ten-announcement]').textContent=`Already showing ${LABELS[mode]}. ${this.nextAction()}. No models ran.`;return;}
    this.mode=mode;
    const workspace=this.workspace;
    if(!workspace?.isConnected)return;
    // The gesture surface is retained, so pointer capture survives an update.
    workspace.querySelector('[data-ten-board]').innerHTML=this.renderBoard();
    workspace.querySelector('[data-ten-cards]').innerHTML=this.renderCards();
    workspace.querySelector('[data-ten-takeaway]').innerHTML=this.renderTakeaway();
    workspace.querySelector('[data-ten-output-label]').textContent=this.outputLabel();
    workspace.querySelector('[data-ten-track]').innerHTML=this.renderTrack();
    workspace.querySelector('[data-ten-next]').textContent=this.nextAction();
    workspace.querySelectorAll('[data-ten-mode]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.tenMode===mode)));
    const a=topTwo(this.vector(this.context.result.models.A))[0], b=topTwo(this.vector(this.context.result.models.B))[0];
    workspace.querySelector('[data-ten-announcement]').textContent=`${LABELS[mode]}. A17: ${this.className(a.id)}, ${percent(a.score)}. B17: ${this.className(b.id)}, ${percent(b.score)}. No new inference.`;
  }
}
