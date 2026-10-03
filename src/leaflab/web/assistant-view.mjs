import {escape as e,date} from './view.mjs';
const enc=encodeURIComponent;
const preview=id=>'/api/assistant/items/'+enc(id)+'/preview';
const action=(text,name,id='',extra='')=>'<button data-assistant="'+name+'" data-id="'+e(id)+'" '+extra+'>'+e(text)+'</button>';
const busy=s=>s.submitting||s.activeJob&&['queued','running'].includes(s.activeJob.status);
const canSave=s=>!!s.item&&!!(s.descriptionJob&&s.description?.input_sha256===s.item.image_sha256||s.resultJob&&s.result?.matches?.some(x=>x.item_id===s.item.id));
const icon='<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 7h22v18H5zM5 20l7-7 6 6 4-4 5 5" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="22" cy="11" r="2" fill="currentColor"/></svg>';
function jobPanel(s){
 const j=s.activeJob;if(!j)return s.uncertain?'<div class="ai-progress"><p>Confirming the last request. Your saved records are available.</p>'+action('Check request','reconcile')+'</div>':'';
 const done=Number.isFinite(j.done)?Math.max(0,j.done):0,total=Number.isFinite(j.total)?Math.max(1,j.total):1;
 const phases={indexing:'Preparing image search',searching:'Finding related images',loading:'Opening the local model',describing:'Writing the image description',queued:'Waiting to start',processing:'Working on your images'};
 return '<section class="ai-progress" aria-live="polite"><div><strong>'+e(phases[j.phase]||'Working on your request')+'</strong><span>'+e(total>1?done+' / '+total:'This can take a moment')+'</span></div><progress value="'+Math.min(done,total)+'" max="'+total+'" aria-label="Request progress"></progress>'+action('Cancel','cancel')+'</section>';
}
function imageCard(item,index,s){
 const id=item.item_id||item.id;if(!id)return '';
 const selected=s.item?.id===id;
 const match=Number.isFinite(item.similarity);
 return '<article class="ai-image-card'+(selected?' selected':'')+'"><button class="ai-photo-button" data-assistant="open" data-id="'+e(id)+'" aria-label="Open image '+(index+1)+'" aria-pressed="'+selected+'"><img src="'+preview(id)+'" alt="Library image '+(index+1)+'" loading="lazy"></button><div class="ai-card-caption"><span>'+e(match?'Match '+(item.rank||index+1):'Image '+(index+1))+'</span>'+action('Open','open',id,'class="ai-text-button"')+'</div>'+(match?'<details><summary>Match details</summary><p>Cosine similarity: '+e(item.similarity.toFixed(4))+'. This measures visual/text similarity.</p></details>':'')+'</article>';
}
function collectionSelect(s){
 const rows=s.collections||[];
 return '<label class="ai-collection"><span>Image collection</span><select id="ai-collection">'+rows.map(x=>'<option value="'+e(x.id)+'" '+(x.id===s.collectionId?'selected':'')+'>'+e(x.name||'Image library')+' · '+e(x.count??0)+' images</option>').join('')+'</select></label>';
}
function empty(title,body){return '<section class="ai-empty">'+icon+'<h2>'+e(title)+'</h2><p>'+e(body)+'</p></section>';}
export function findView(s){
 const rows=s.result?.matches||s.items||[];const collection=(s.collections||[]).find(x=>x.id===s.collectionId);
 return '<div class="ai-heading"><div><p class="ai-kicker">VISUAL SEARCH</p><h1>Find images by what you see.</h1><p>Describe an image or choose one to find related examples.</p></div>'+collectionSelect(s)+'</div>'+
 '<form id="ai-search-form" class="ai-search"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10" cy="10" r="6" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="m15 15 5 5" stroke="currentColor" stroke-width="1.6"/></svg><label class="sr-label" for="ai-query">Describe the images to find</label><input id="ai-query" type="search" value="'+e(s.query||'')+'" maxlength="512" placeholder="Describe what you are looking for…" autocomplete="off"><button type="submit" class="primary" '+(busy(s)?'disabled':'')+'>Search</button>'+action('Use an image','choose-image','','class="ai-secondary"')+'</form>'+
 jobPanel(s)+(s.error?'<p class="ai-error" role="alert">'+e(s.error)+'</p>':'')+
 '<div class="ai-results-heading"><div><h2>'+e(s.result?'Related images':'Your image collection')+'</h2><p>'+e(s.result?(s.result.query?.query_text||s.query||'Images similar to your selection'):(collection?.count??rows.length)+' images available · choose an image or search above')+'</p></div>'+(s.result?'<div class="actions">'+action('Build collection','build-collection','','class="primary"')+action('Save these results','save-search','','class="ai-secondary"')+'</div>':'')+'</div>'+
 '<div class="ai-find-layout"><div>'+(!rows.length?empty('Your results will appear here',s.loading?'Opening the image collection…':'Select a collection with retained images to begin.'):'<div class="ai-image-grid">'+rows.map((x,i)=>imageCard(x,i,s)).join('')+'</div>')+
 (!s.result&&s.hasMore?action('Show more images','more','','class="ai-load-more"'):'')+'</div>'+inspector(s,true)+'</div>';
}
function inspector(s,compact=false){
 if(!s.item)return '<aside class="ai-inspector ai-inspector-empty">'+icon+'<h2>Pick an image</h2><p>Open an image to see related examples, create a description and save a reference.</p></aside>';
 const id=s.item.id;const generated=s.description?.text;
 return '<aside class="ai-inspector"><div class="ai-inspector-head"><span>Selected image</span><span class="ai-local-pill">On this device</span></div><img class="ai-selected-photo" src="'+preview(id)+'" alt="Selected image"><div class="ai-inspector-body"><h2>'+e(generated?'Image reference':'Explore this image')+'</h2><p>'+(compact?'Find related images or open the full description view.':'Create a short description and keep useful references together.')+'</p><div class="ai-inspector-actions">'+action('Understand image','understand',id,'class="primary"')+action('Find similar','similar',id)+action('Build from this example','build-example',id)+action('Save image reference','save','',''+(!canSave(s)?'disabled title="Search or describe this image first"':''))+'</div><details><summary>Source details</summary><dl><dt>Collection</dt><dd>'+e(s.item.collection_id||'Local library')+'</dd><dt>Image identity</dt><dd class="mono">'+e(s.item.image_sha256||'')+'</dd></dl></details></div></aside>';
}
export function understandView(s){
 if(!s.item)return '<div class="ai-heading"><div><p class="ai-kicker">IMAGE UNDERSTANDING</p><h1>Understand an image.</h1><p>Open an image from Find to create a visual reference.</p></div>'+action('Find an image','find','','class="primary"')+'</div>'+empty('Choose an image to begin','Your existing library is ready to browse.');
 const d=s.description,availability=s.readiness?.describe||s.readiness?.description||{},unavailable=availability.status==='unavailable'||availability.available===false;
 const description=d?'<span class="ai-output-label">AI-GENERATED DESCRIPTION</span><div class="ai-description">'+e(d.text||'The model returned no description.')+'</div><details><summary>Model and source record</summary><pre>'+e(JSON.stringify(d.identity||{},null,2))+'</pre><p>'+e(d.completion_reason==='length'?'The response reached its length limit.':'')+'</p></details>':empty(unavailable?'Description unavailable':'Create an image description',unavailable?(availability.reason||'The local description model is unavailable.'):'The local AI will describe the visible content of this image.');
 return '<div class="ai-heading"><div><p class="ai-kicker">IMAGE UNDERSTANDING</p><h1>A useful reference, from one image.</h1><p>Read the description, explore related examples, and keep the result.</p></div>'+action('Back to Find','find')+'</div>'+jobPanel(s)+(s.error?'<p class="ai-error" role="alert">'+e(s.error)+'</p>':'')+
 '<div class="ai-understand-layout"><section class="ai-focus-image"><img src="'+preview(s.item.id)+'" alt="Image selected for description"><div>'+action('Find related images','similar',s.item.id)+'</div></section><section class="ai-output">'+description+'<div class="ai-output-actions">'+action(d?'Describe again':'Generate description','describe','','class="primary" '+(busy(s)||unavailable?'disabled':''))+action('Save reference card','save','',''+(!canSave(s)?'disabled':''))+'</div><p class="ai-small-note">Generated descriptions can contain mistakes. Source and model details are retained with the result.</p></section></div>'+
 ((s.result?.matches||[]).length?'<div class="ai-results-heading"><h2>Related images in your collection</h2></div><div class="ai-related-strip">'+s.result.matches.slice(0,6).map((x,i)=>imageCard(x,i,s)).join('')+'</div>':'');
}
export function savedView(s){
 const rows=s.saved||[],selected=s.selectedSaved,result=selected?.snapshot?.result||selected?.snapshot;
 const selectedId=selected?.item_id||selected?.snapshot?.item?.id;
 const exports=selected?'<div class="ai-export-actions"><a class="primary" href="/api/assistant/saved/'+enc(selected.id)+'/export?format=html" download>Export HTML</a><a href="/api/assistant/saved/'+enc(selected.id)+'/export?format=json" download>Export JSON</a><a href="/api/assistant/saved/'+enc(selected.id)+'/export?format=html&amp;include_thumbnails=1" download>HTML with thumbnails</a></div>':'';
 return '<div class="ai-heading"><div><p class="ai-kicker">YOUR REFERENCES</p><h1>Saved, ready to use.</h1><p>Reopen useful results and export a reference whenever you need it.</p></div>'+action('Find more images','find')+'</div>'+
 '<div class="ai-saved-layout"><section class="ai-saved-list">'+(rows.length?rows.map(x=>'<button class="ai-saved-card'+(selected?.id===x.id?' selected':'')+'" data-assistant="open-saved" data-id="'+e(x.id)+'"><span class="ai-saved-icon">'+icon+'</span><span><strong>'+e(x.title||'Visual reference')+'</strong><small>'+e(date(x.created_at))+'</small></span><span aria-hidden="true">↗</span></button>').join(''):empty('Your useful results belong here','Save an image or a search result from Find or Understand.'))+'</section><section class="ai-saved-detail">'+(selected?'<h2>'+e(selected.title||'Visual reference')+'</h2><p class="ai-small-note">Saved '+e(date(selected.created_at))+'</p>'+(selectedId?'<img class="ai-saved-photo" src="'+preview(selectedId)+'" alt="Saved reference image">':'')+(result?.kind==='describe'?'<div class="ai-description">'+e(result.text||'')+'</div>':result?.matches?'<p>'+e(result.query?.query_text||'Related image search')+'</p><div class="ai-image-grid">'+result.matches.slice(0,6).map((x,i)=>imageCard(x,i,s)).join('')+'</div>':'')+exports+'<details><summary>Preserved result record</summary><pre>'+e(JSON.stringify(selected.snapshot,null,2))+'</pre></details>':empty('Keep a result within reach','Select a saved reference to read or export it.'))+'</section></div>';
}
