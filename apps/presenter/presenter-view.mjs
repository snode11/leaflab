/* Pure HTML views; calling a renderer cannot prepare, POST or recover a job. */
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const raw=value=>Number(value).toFixed(4),short=value=>String(value??'').slice(0,12);
const picture=(image,alt,attrs='')=>`<img src="${esc(image.url??image.preview)}" alt="${esc(alt)}" ${attrs}>`;
const inputImage=record=>({...record.result.input,url:'data:'+record.result.input.mime+';base64,'+record.result.input.data_base64});
const label=record=>record.result.demo_result.prediction.display_name||record.result.demo_result.prediction.label;

/** Read-only presenter guidance. The stamp compares display facts, not request
 * authority. Actions name existing controls; this function never operates them. */
export function presenterNextAction({session,task='tomato',view=0,tool='crop',inspecting=false,editing=false}){
 const snapshot=session.getSnapshot(),row=snapshot[task]||{},candidate=row.candidate,working=snapshot.working,pending=snapshot.pending,request=session.client?.request;
 const key=(value,limit=96)=>typeof value==='string'?value.slice(0,limit):null;
 const number=value=>Number.isSafeInteger(value)?value:null;
 const region=value=>Array.isArray(value)?value.slice(0,4).map(number):null;
 const capture=value=>value?[key(value.candidate?.image.sha256,64),number(value.photoVersion),number(value.draftRevision),number(value.intent),region(value.region)]:null;
 const completion=value=>value?[key(value.envelope?.requestId,32),capture(value.capture)]:null;
 const job=value=>value?[key(value.task,16),key(value.kind,16),key(value.status,24),key(value.requestId,32),capture(value.capture)]:null;
 const wholeCurrent=task==='tomato'&&session.isCurrent('tomato','original'),cropCurrent=task==='tomato'&&session.isCurrent('tomato','crop');
 const stamp='presenter-action-v1:'+JSON.stringify([
  key(task,16),number(view),key(tool,48),Boolean(inspecting),Boolean(editing),key(candidate?.source?.id),key(candidate?.image.sha256,64),number(candidate?.width),number(candidate?.height),
  number(row.selectionVersion),number(row.draftRevision),region(row.draft),['original','crop','pair'].map(kind=>number(row.intents?.[kind])),
  Boolean(row.replay),Boolean(row.ready),Boolean(row.checking),Boolean(row.reading),Boolean(row.inputError),Boolean(row.error),wholeCurrent,cropCurrent,
  completion(row.original),completion(row.crop),completion(row.pair),job(working),job(pending),Boolean(session.running),Boolean(session.busy),Boolean(session.client?._working),
  request?[key(request.id,32),key(request.task,16),key(request.sha256,64),key(request.status,24),region(request.region)]:null
 ]);
 const descriptor=(phase,title,detail,action=null)=>Object.freeze({phase,title,detail,stamp,action:action?Object.freeze(action):null});
 const control=(id,label)=>({kind:'control',id,label});
 if(working||session.running||session.client?._working){
  const status=working?.status||request?.status;
  const states={
   checking:['Preparing the request','Wait for the existing request preparation. Do not submit another Run.'],
   submitting:['Submitting the request','Wait for acceptance of this explicit request. Do not submit another Run.'],
   queued:['Request queued','The existing request is queued, not yet confirmed processing. No extra action is needed.'],
   running:['Processing the input','Wait for the current local CPU request. Do not submit another Run.'],
   recovering:['Recovering the known request','Reading the same request by GET only; no new request is submitted.'],
   completed:['Checking the returned result','Wait for the existing owner to validate and retain its result. No extra action is needed.']
  };
  const [title,detail]=states[status]||['Waiting for the current operation','Keep this page while the existing operation settles. Do not submit another Run.'];
  return descriptor('waiting',title,detail);
 }
 if(pending){
  const matched=session.pendingCapture&&/^[a-f0-9]{32}$/.test(pending.requestId)&&request?.id===pending.requestId&&pending.capture?.candidate.image.sha256===request.sha256;
  return matched?descriptor('recover','Recover the known request','Required: read the same known request by GET. Recovery does not submit a new Run and does not need fresh ready metadata.',control('tomato-recover','Recover known request')):descriptor('blocked','Retain the unresolved request','The exact recovery owner is not available. Keep this page; no fresh Run or substitute result is permitted.');
 }
 if(session.busy)return descriptor('blocked','Retain the unresolved request','The existing native owner is unresolved. No fresh Run is available; keep its request and previous results.');
 if(inspecting)return task==='tomato'?descriptor('inspect','Inspect this retained panel','Optional: inspect the evidence, or return to the same photo, draft and results. Returning does not run a model.',{kind:'scene',id:'tomato',label:'Return to my photo'}):descriptor('inspect','Inspect the Flowers evidence','Optional: inspect this panel or open the Flowers comparison. Navigation does not run a model.',{kind:'tool',id:'duel',label:'Open Flowers comparison'});
 if(row.replay)return descriptor('inspect','Saved replay · no model run','Optional: inspect exact saved replay. Switching to real controls does not run a model.',task==='tomato'?control('tomato-native','Use real controls'):{kind:'tool',id:'duel',label:'Open Flowers comparison'});
 if(row.reading)return descriptor('waiting','Preparing the photograph','Wait while the selected bytes and dimensions are prepared. Selection does not run a model.');
 if(row.checking)return descriptor('waiting','Checking local availability','Checking metadata only; this does not run a model. Wait before choosing a Run.');
 if(editing)return descriptor('waiting','Finish the crop edit','Release the pointer to commit the draft. Editing does not run a model.');
 if(task!=='tomato')return descriptor('inspect','Explore the Flowers comparison','Optional: use the Flowers image tools for explicit A17 + B17 actions. Navigation and inspection do not run a model.',{kind:'tool',id:'duel',label:'Open Flowers comparison'});
 if(row.inputError)return descriptor('blocked','Choose another photograph','Required: use Own photo to choose a valid image. Previous source/results are retained, but cannot be run as the rejected new photo.',control('choose-source','Choose a photograph'));
 if(!candidate)return descriptor('edit','Choose a photograph','Required: choose a photograph using Own photo or a supplied starting point. Selection does not run a model.',control('choose-source','Choose a photograph'));
 const exactPair=wholeCurrent&&cropCurrent&&row.original.capture.photoVersion===row.crop.capture.photoVersion&&row.original.capture.candidate.image.sha256===row.crop.capture.candidate.image.sha256&&candidate.image.sha256===row.original.capture.candidate.image.sha256;
 if(exactPair&&!row.error)return descriptor('complete','Complete · whole photo and crop','Complete: this whole photograph and exact crop have results. Continue is optional and does not run another model.',{kind:'tool',id:'duel',label:'Continue to Flowers'});
 if(!row.ready)return descriptor('blocked','Check the local service','Required: check local metadata before running Tomato Compact. This check does not run a model. Saved replay remains an explicit alternative.',control('tomato-check','Check local service'));
 const failed=row.error?'The previous attempt failed. Only an explicit new click submits another request. ':'';
 if(!wholeCurrent)return session.canRun('tomato','original')?descriptor('ready','Run whole photograph',failed+'Required: run this whole photograph with Tomato Compact before any crop. One explicit local CPU request; no automatic Run.',control('tomato-whole','Run whole photograph')):descriptor('blocked','Whole-photo Run unavailable','The existing owner has not enabled this Run. Keep the photo and previous results; no request was submitted.');
 if(!row.draft)return descriptor('edit','Draw a crop','Required: create an editable rectangle, then drag it or focus it and use arrow keys. Creating or editing the rectangle does not run a model.',control('tomato-draw','Create crop rectangle'));
 if(!cropCurrent)return session.canRun('tomato','crop')?descriptor('ready','Run this crop',failed+'Required: this draft has no prediction. Run this crop with Tomato Compact explicitly; any previous crop keeps its own bounds and scores.',control('tomato-crop','Run this crop')):descriptor('blocked','Crop Run unavailable','The existing owner has not enabled this crop Run. Keep the draft and previous results; no request was submitted.');
 return descriptor('blocked','Inspect the retained results','The current failure or input binding needs attention. No new result or automatic Run is claimed.');
}

export function renderLiveImage({task,session,fallback,icon}){
 const snapshot=session.getSnapshot(),row=snapshot[task],candidate=row.candidate,image=candidate?{...candidate.image,url:candidate.image.preview,width:candidate.width,height:candidate.height}:fallback,region=task==='tomato'?row.draft:null;
 const previous=row.reading||row.inputError,reference=candidate?.source?.reference;
 const wholeCurrent=task==='tomato'&&session.isCurrent('tomato','original'),cropCurrent=task==='tomato'&&session.isCurrent('tomato','crop');
 const canWhole=task==='tomato'&&session.canRun(task,'original'),canCrop=task==='tomato'&&session.canRun(task,'crop');
 const frame=region&&candidate?`<div class="crop-frame free-crop-frame" id="free-crop-frame" tabindex="0" role="group" aria-label="${cropCurrent?'Completed crop, results beside photo':'Crop draft, no prediction'}. Arrow keys move; Shift moves10 pixels; Alt plus arrows resizes." style="left:${region[0]/candidate.width*100}%;top:${region[1]/candidate.height*100}%;width:${(region[2]-region[0])/candidate.width*100}%;height:${(region[3]-region[1])/candidate.height*100}%"><span class="crop-frame-label">${cropCurrent?'Completed crop · results beside photo':'Draft · no prediction'}</span></div>`:'';
 // Styling follows existing admission/current-input facts; repeat Runs remain available, but secondary.
 const buttons=task==='tomato'?`<button type="button" class="${canWhole&&!wholeCurrent?'primary':'secondary'}" data-action="run-original" data-focus="run-original" ${canWhole?'':'disabled'}>Run whole photograph</button><button type="button" class="${canCrop&&wholeCurrent&&!cropCurrent?'primary':'secondary'}" data-action="run-crop" data-focus="run-crop" ${canCrop?'':'disabled'}>Run this crop</button><button type="button" class="text-button" data-action="center-crop" ${candidate&&!previous?'':'disabled'}>Draw / reset crop</button>`:`<span>Same exact bytes → A17 + B17. Press Compare to run.</span>`;
 const help=task==='tomato'?'<p class="native-action-help">Tomato Compact · fixed checkpoint · local CPU. Edits stay drafts until you run them.</p>':'';
 const coordinates=task==='tomato'?`<details class="coordinate-controls"><summary>Exact crop bounds / keyboard controls</summary><p>Draw on the photo, or enter oriented integer pixels. Minimum32×32. Arrow keys move the focused rectangle; Alt+arrows resize; Shift uses10px.</p><div class="coordinate-fields">${['left','top','right','bottom'].map((name,i)=>`<label>${name}<input id="crop-${name}" type="number" step="1" min="0" max="${i%2?(candidate?.height??0):(candidate?.width??0)}" value="${region?.[i]??''}" ${candidate&&!previous?'':'disabled'}></label>`).join('')}<button type="button" class="secondary" data-action="apply-bounds">Apply draft</button></div></details>`:'';
 const note=row.checking?'Checking metadata only…':row.ready?'Local metadata available · no automatic inference':'Native unavailable · saved replay is an explicit alternative';
 return `<section class="image-surface" aria-label="Original oriented photograph and real experiment controls"><div class="surface-top"><span>${previous?'Previous photograph · new selection pending/rejected':candidate?esc(candidate.image.name):'Preparing supplied photograph…'}</span><span class="image-id">${candidate?.source?'SUPPLIED EXAMPLE':'OWN PHOTO · NO REFERENCE'}</span></div><div class="experiment-toolbar">${buttons}<label class="own-file">${icon('upload',16)}Own photo<input type="file" id="experiment-file" accept="image/jpeg,image/png,image/webp" aria-label="Choose an own photograph"></label>${help}</div>${coordinates}<div class="photo-stage" id="photo-stage"><div class="photo-wrap ${task==='tomato'&&candidate&&!previous?'crop-draw-area':''}" id="photo-wrap">${picture(image,'Unchanged oriented original photograph','class="photo-main" draggable="false" id="main-photo"')}${frame}${task==='flowers'?`<div class="source-tag">${reference?'Supplied dataset reference: '+esc(reference.display_name):'Own photograph · source label unknown'}</div>`:''}</div></div><div class="view-note"><span>${candidate?candidate.width+' × '+candidate.height+' oriented px · SHA '+short(candidate.image.sha256):'No verified native input yet'}</span><button data-action="drawer" data-value="pixels">Actual input receipt</button></div><div class="native-availability"><span>${esc(note)}</span><button type="button" data-action="check-native">Check service</button><button type="button" data-action="replay">Saved replay</button></div>${task==='tomato'?'<p class="crop-truth">Crop truth is unknown. A whole-photo source reference is not a verified crop diagnosis.</p>':''}</section>`;
}

function completedCard(done,title,current){
 if(!done)return `<div class="completed-input empty"><strong>${esc(title)}</strong><p>No completed prediction for this input.</p></div>`;
 const input=inputImage(done),prediction=done.result.demo_result.prediction;
 return `<article class="completed-input ${current?'':'previous'}">${picture(input,title)}<div><span class="eyebrow">${esc(title)}</span><h2>${esc(label(done))}</h2><strong>${raw(prediction.probabilities[prediction.class_id])}<small> raw score · 0–1</small></strong><p>${done.capture.region?'['+done.capture.region.join(', ')+']':'Whole original'} · ${input.width}×${input.height}</p><p>Request ${short(done.envelope.requestId)} · input ${short(input.sha256)}</p></div></article>`;
}
function scoreMatrix(original,crop,classLabel){
 return `<table class="live-score-matrix"><caption>All three uncalibrated class scores · 0–1</caption><thead><tr><th>Class</th><th>Original</th><th>Completed crop</th></tr></thead><tbody>${[0,1,2].map(i=>`<tr><th scope="row">${esc(classLabel(i))}</th><td>${original?raw(original.result.demo_result.prediction.probabilities[i]):'—'}</td><td>${crop?raw(crop.result.demo_result.prediction.probabilities[i]):'—'}</td></tr>`).join('')}</tbody></table>`;
}

/** Presentation only: retain the native winner, including exact ties. Never
 * rank rounded display values, change a vector, or apply a confidence cutoff. */
function tomatoRanking(done,classLabel){
 const prediction=done?.result?.demo_result?.prediction,scores=prediction?.probabilities,winner=prediction?.class_id;
 if(!Array.isArray(scores)||scores.length!==3||!scores.every(value=>Number.isFinite(value)&&value>=0&&value<=1)||!Number.isInteger(winner)||winner<0||winner>2)return null;
 // Equal runner-up scores use the existing class order; the native winner is
 // not recomputed or tie-broken here.
 const others=[0,1,2].filter(index=>index!==winner),runner=others.reduce((best,index)=>scores[index]>scores[best]?index:best);
 if(scores[winner]<scores[runner])return null;
 return {winner,runner,winnerLabel:label(done)||classLabel(winner),runnerLabel:classLabel(runner),winnerScore:scores[winner],runnerScore:scores[runner],gap:scores[winner]-scores[runner]};
}
const percentage=value=>(value*100).toFixed(4);
function tomatoRankingRow(ranking,title,input,pending=false){
 const heading=`<th scope="row">${esc(title)}</th>`;
 if(pending)return `<tr data-result-input="${input}">${heading}<td class="tomato-ranking-pending" colspan="3">No completed crop prediction yet.</td></tr>`;
 if(!ranking)return `<tr data-result-input="${input}">${heading}<td class="tomato-ranking-unavailable" colspan="3">Ranking unavailable; a finite three-class native result is required.</td></tr>`;
 return `<tr data-result-input="${input}">${heading}<td><b>${esc(ranking.winnerLabel)}</b><span>${percentage(ranking.winnerScore)}%</span></td><td><b>${esc(ranking.runnerLabel)}</b><span>${percentage(ranking.runnerScore)}%</span></td><td class="tomato-rank-gap"><b>${percentage(ranking.gap)}</b></td></tr>`;
}
function tomatoExactGap(ranking,title,pending=false){
 return `<div><dt>${esc(title)}</dt><dd>${ranking?`<code>${ranking.winnerScore} − ${ranking.runnerScore} = ${ranking.gap}</code> (raw 0–1)`:pending?'No completed prediction':'Unavailable'}</dd></div>`;
}
function tomatoResultMeaning({original,crop,paired,originalCurrent,cropCurrent,hasDraft,canRunCrop,classLabel}){
 const whole=tomatoRanking(original,classLabel),detail=tomatoRanking(crop,classLabel),sourceHash=original?.capture.candidate.image.sha256;
 const sameOriginal=paired&&typeof sourceHash==='string'&&sourceHash===crop?.capture.candidate.image.sha256;
 let interpretation;
 if(sameOriginal&&originalCurrent&&cropCurrent&&whole&&detail){
  const winner=whole.winner===detail.winner?`Top choice stayed ${esc(whole.winnerLabel)}.`:`Top choice: ${esc(whole.winnerLabel)} → ${esc(detail.winnerLabel)}.`;
  const runner=whole.runner===detail.runner?`Runner-up stayed ${esc(whole.runnerLabel)}.`:`Runner-up: ${esc(whole.runnerLabel)} → ${esc(detail.runnerLabel)}.`;
  const gap=`Gap: ${percentage(whole.gap)} → ${percentage(detail.gap)} pp.`;
  interpretation=`<p class="tomato-result-takeaway">${winner} ${runner} ${gap}</p>`;
 }else if(originalCurrent&&whole&&!crop){
  const next=hasDraft?(canRunCrop?'Run this crop to compare its answer.':'This draft has no completed prediction yet.'):'Draw a crop, then run it to compare its answer.';
  interpretation=`<p class="tomato-result-boundary">${next}</p>`;
 }else{
  const boundary=!sameOriginal?'Paired interpretation unavailable: a completed whole photograph and crop from the same original are required.':!originalCurrent?'Previous completed inputs only; no takeaway is assigned to the current photograph.':!cropCurrent?'The current rectangle is an unscored draft. The previous completed crop keeps its own bounds and scores.':'Paired interpretation unavailable: a finite three-class native result is required.';
  interpretation=`<p class="tomato-result-boundary">${boundary}</p>`;
 }
 const wholeTitle=original&&!originalCurrent?'Previous whole photograph':'Whole photograph';
 const cropTitle=!crop?'Crop · no result yet':sameOriginal&&cropCurrent?'Completed crop':sameOriginal?'Previous completed crop · not this draft':'Previous completed crop · different original';
 const tie=whole?.gap===0||detail?.gap===0?' Exact tie; native winner retained.':'';
 return `<section class="tomato-result-meaning" aria-label="Completed score interpretation"><h3>How close was the top choice?</h3><table class="tomato-ranking-table" aria-label="Native winner, runner-up and raw score gap"><thead><tr><th scope="col">Input</th><th scope="col">Native winner</th><th scope="col">Runner-up</th><th scope="col" aria-label="Gap in percentage points">Gap (pp)</th></tr></thead><tbody>${tomatoRankingRow(whole,wholeTitle,'original')}${tomatoRankingRow(detail,cropTitle,'crop',!crop)}</tbody></table>${interpretation}<details class="tomato-exact-gaps"><summary>Exact score gaps</summary><dl>${tomatoExactGap(whole,wholeTitle)}${tomatoExactGap(detail,cropTitle,!crop)}</dl></details><p class="tomato-meaning-limit">Uncalibrated scores—not diagnostic confidence.${tie}</p></section>`;
}
export function renderLiveTomato({session,classLabel,icon}){
 const row=session.getSnapshot().tomato,original=row.original,crop=row.crop,paired=!!original&&!!crop&&original.capture.photoVersion===crop.capture.photoVersion;
 if(!original&&!crop&&!row.ready&&!row.checking)return `<section class="result-surface"><div class="result-topline"><span class="eyebrow">Native service unavailable</span><span class="model-chip">NO NEW INFERENCE</span></div><div class="empty-pair"><h2>Explore the recorded<br/>input experiment.</h2><p>New inference is not available here. You can still compare the exact saved whole photograph and crops, then explore background changes and all public outcomes.</p><button class="primary" data-action="replay" data-focus="saved-entry">Open saved Tomato comparison ${icon('arrow',18)}</button><p>Explicit saved replay. Your native draft and any completed results stay separate.</p></div></section>`;
 if(!original&&!crop)return `<section class="result-surface"><div class="result-topline"><span class="eyebrow">Real input experiment</span><span class="model-chip">COMPACT · FROZEN</span></div><div class="empty-pair"><h2>The answer appears here.</h2><p>The whole-photo result stays pinned beside completed crop results. A draft has no prediction.</p><p>No model runs on startup, selection, a crop drag, saved replay or a research detour.</p></div></section>`;
 const originalCurrent=session.isCurrent('tomato','original'),cropCurrent=session.isCurrent('tomato','crop');
 const source=original?.capture.candidate.source?.reference;
 return `<section class="result-surface live-comparison" id="result-surface"><div class="result-topline"><span class="eyebrow">Actual completed CPU outputs</span><span class="model-chip">FIXED CHECKPOINT</span></div><div class="result-sheet"><div class="comparison-inputs">${completedCard(original,originalCurrent?'Pinned whole photograph':'Previous completed whole photograph',originalCurrent)}${paired?completedCard(crop,cropCurrent?'Completed crop':'Previous completed crop · not this draft',cropCurrent):'<div class="completed-input empty"><strong>Crop draft · no prediction</strong><p>Explicitly run a crop for this original.</p></div>'}</div>${tomatoResultMeaning({original,crop,paired,originalCurrent,cropCurrent,hasDraft:Boolean(row.draft),canRunCrop:session.canRun('tomato','crop'),classLabel})}${scoreMatrix(original,paired?crop:null,classLabel)}<p class="score-meaning">Crop truth is unknown. ${source?'Whole-photo reference: '+esc(source.display_name)+'. It is not a verified crop diagnosis.':'This own photograph has no automatic reference label.'} Raw closed-set scores are not diagnostic confidence.</p>${crop&&!paired?`<details class="previous-crop"><summary>Previous crop from a different original · not paired above</summary>${completedCard(crop,'Previous completed crop',false)}${scoreMatrix(null,crop,classLabel)}</details>`:''}</div><div class="insight"><h3>${cropCurrent?'A real change in input.':'The next rectangle is only a draft.'}</h3><p>The weights stayed fixed. Completed crop pixels above come from the native response, not a guessed result or a browser-generated prediction.</p></div></section>`;
}
export function renderLiveFlowers({session,modelCard,icon,studyButton}){
 const row=session.getSnapshot().flowers,done=row.pair,current=done&&session.isCurrent('flowers','pair'),reference=done?.capture.candidate.source?.reference;
 if(!done&&!row.ready&&!row.checking)return `<section class="result-surface" id="result-surface"><div class="result-topline"><span class="eyebrow">Native service unavailable</span><span class="model-chip">NO NEW INFERENCE</span></div><div class="empty-pair"><h2>One photo.<br/>Two saved answers.</h2><p>New inference is not available here. Open the retained A17/B17 comparison, pull apart its measured branches, then explore the full teaching study.</p><button class="primary purple" data-action="replay" data-focus="saved-entry">Open saved Flowers comparison ${icon('arrow',18)}</button><p>Corrections and a regression remain available. Saved results are never assigned to a new upload.</p></div></section>`;
 return `<section class="result-surface" id="result-surface" aria-label="Actual A17 B17 comparison"><div class="result-topline"><span class="eyebrow">One photo · two real students</span><span class="model-chip">A17 ↔ B17</span></div><button type="button" class="${current?'secondary repeat-compare':'primary purple'}" data-action="compare" data-focus="compare" ${session.canRun('flowers','pair')?'':'disabled'}>${current?'Run A17 + B17 again':'Compare students · actual CPU run'} ${icon('arrow',18)}</button>${done?`${!current?'<div class="note warning">Previous completed pair, not an answer for the current candidate.</div>':''}<div class="pair-input-binding">${picture({preview:done.capture.candidate.image.preview},'Exact photograph for this completed pair')}<span>Completed input ${short(done.capture.candidate.image.sha256)} · request ${short(done.envelope.requestId)}</span></div><div class="pair-results">${modelCard('A',done.result.models.A,reference,true)}${modelCard('B',done.result.models.B,reference,true)}<p class="pair-footnote">Identical image bytes, two separately trained students. No teacher or optimizer runs. ${reference?'Correctness here is only this supplied example’s dataset reference.':'Own-photo truth is unknown.'} Raw, uncalibrated scores are not comparable confidence or study accuracy. Selected examples do not establish whole-study performance.</p></div>${studyButton}`:'<div class="empty-pair"><h2>Give both students<br/>the same photograph.</h2><p>Compare runs the admitted local A17 and B17 models. An actual paired response is required; saved success never substitutes for a failed request.</p><p>Supplied cases include corrections and a regression. The completed6,149-photo study remains separate.</p></div>'}</section>`;
}
