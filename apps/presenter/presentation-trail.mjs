/* Copy and navigation only. The existing presenter owns every image and score. */
export const METHOD_LABELS=Object.freeze({A:'Ordinary teaching',B:'View-matched teaching'});
export const PRESENTATION_STOPS=Object.freeze([
 {id:'tomato-whole',label:'The photograph',title:'One leaf. Three supported labels.',task:'tomato',view:0,time:'0:00–0:45',next:'Change the saved view',
  cue:'Choose a view of the leaf. This three-category model has no healthy or unknown option; it always ranks the three studied labels.',
  notes:'Slides 38–41. Begin with compact recognition and its research purpose. Show the whole photograph, its whole-photo source label and all three uncalibrated raw scores. No new inference.'},
 {id:'tomato-crop',label:'Change the view',title:'Same model. Different view.',task:'tomato',view:2,time:'0:45–1:30',next:'Now compare the teaching',
  cue:'Whole, Wider and Close change the input—not the weights. The label can change; crop truth is unknown, so this is not a demonstrated correction.',
  notes:'Slide 41. Keep all three scores visible. The whole-photo reference does not become a crop diagnosis. These are exact saved inputs and outputs, not a new crop experiment.'},
 {id:'flowers-correction',label:'Compare A / B',title:'Same flower. Different teaching.',task:'flowers',caseId:'flowers-74',time:'1:30–2:15',next:'Pull apart this answer',
  cue:'Tomato changed the input. Flowers compares the teaching: the same photograph goes to two differently taught compact students.',
  notes:'Teaching slides 19–21; results slides 29–31; demo slide 41. Same Compact architecture, same photo, separately trained checkpoints. A17: Ordinary teaching. B17: View-matched teaching. B corrects this selected photograph with a lower top score—not a confidence ranking. A17 and B17 are seed-17 examples, not three-seed averages. No teacher or optimizer runs here.'},
 {id:'flowers-branches',label:'Pull apart',title:'Pull apart the answer.',task:'flowers',caseId:'flowers-74',time:'2:15–3:30',next:'See a counterexample',
  cue:'Drag or click Whole → Nine details → Together. The nine captures give one pooled detail output; the final fusion remains fixed ½ + ½.',
  notes:'Method slides 8–15; demo slide 41. Ten actual captured inputs and measured branch vectors. No per-tile predictions, learned localization or adjustable weights. The original instrument owns the gesture and all raw outputs.'},
 {id:'flowers-regression',label:'A counterexample',title:'Better does not mean every time.',task:'flowers',caseId:'flowers-4',time:'3:30–4:15',next:'Check the complete study',
  cue:'Photograph 4 is a retained regression: A matches the source label; B misses. Keep this counterexample beside the correction.',
  notes:'Slide 41. These are selected, previously examined photographs, not a representative performance estimate. Raw scores are uncalibrated and cannot rank correctness across different answers.'},
 {id:'flowers-study',label:'The full study',title:'What happens across the whole study?',task:'flowers',caseId:'flowers-4',drawer:'study',time:'4:15–5:00',next:'Return to the same photograph',
  cue:'86.82% → 91.21% mean macro recall, +4.40 pp: 6,149 photographs, 102 classes and three separately fitted seeds. Then return to the image and slide 42.',
  notes:'Slides 41–43. Macro recall is not overall accuracy. The three fits are not an ensemble. Corrections and regressions count seed–photograph outcomes, not independent unique photographs. Control and negative follow-ups remain in Explore. Finish early; never pad with waits.'},
].map(Object.freeze));

export function stopAt(index){
 if(!Number.isInteger(index)||index<0||index>=PRESENTATION_STOPS.length)throw new Error('Unknown presentation stop');
 return PRESENTATION_STOPS[index];
}
export function adjacentStop(index,direction){stopAt(index);return Math.max(0,Math.min(5,index+direction));}
const esc=value=>String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));

export function renderPresentationTrail({index=0,busy=false,error='',exploring=false,returned=false,notesOpen=false}={}){
 const stop=stopAt(index),disabled=busy?'disabled':'';
 const unconfirmed=!exploring&&(busy||Boolean(error));
 const heading=exploring?'Explore the retained workbench.':busy?'Opening the saved comparison…':error?'This step is not confirmed.':stop.title;
 const cue=exploring?'Exploring the retained workbench. Your selected demonstration stop stays here.':unconfirmed?'The visible selection may have changed before this step was confirmed. Retry the requested stop or choose a step to rejoin. No new inference ran.':stop.cue;
 const primary=error&&!exploring?'<button class="presentation-next" data-presentation-action="retry">Retry this stop →</button>':returned?'<span class="presentation-finish">Same image retained. Continue with slide 42.</span>':index===0&&!busy&&!exploring?'<span class="presentation-first-move">Choose a view on the photograph ↓</span>':`<button class="presentation-next" data-presentation-action="next" ${disabled}>${esc(stop.next)} →</button>`;
 const notes=`<details class="presentation-notes" ${notesOpen?'open':''}><summary title="${unconfirmed?'Retry or rejoin before using the presenter cue':`Presenter cue · ${stop.time} · manual, not a timer`}">Presenter notes</summary><p>${esc(unconfirmed?'The requested state has not been confirmed. The original workbench retains the actual selected pixels and results.':`${stop.time} · speaking guide, not a timer. ${stop.notes}`)}</p></details>`;
 const chapter=(label,start,end)=>`<div class="presentation-chapter"><span>${label}</span><div>${PRESENTATION_STOPS.slice(start,end).map((item,n)=>{const i=start+n;return `<button data-presentation-stop="${i}" ${i===index&&!unconfirmed?'aria-current="step"':''} ${disabled}><span>${i+1}</span>${esc(item.label)}</button>`;}).join('')}</div></div>`;
 return `<div class="presentation-heading"><div><span class="presentation-brand">LeafLab</span><h1 tabindex="-1">${esc(heading)}</h1></div><div class="presentation-meta"><span>Saved evidence · No new inference</span>${notes}<button data-presentation-action="explore" ${disabled}>${exploring?'Return to this stop':'Explore all tools'} ↗</button></div></div>
 <nav class="presentation-stops" aria-label="Six manual demonstration stops">${chapter('Tomato · change the input',0,2)}${chapter('Flowers · change the teaching',2,6)}</nav>
 <div class="presentation-cue"><p>${esc(cue)}</p><div class="presentation-actions"><button data-presentation-action="previous" ${busy||(index===0&&!error)?'disabled':''}>${error?'← Last confirmed step':'← Previous'}</button>${primary}</div></div>
 <div class="presentation-status" role="status" aria-live="polite">${busy?'Opening this exact saved state. No model runs. <button data-presentation-action="cancel">Cancel transition</button>':error?esc(error):''}</div>`;
}
