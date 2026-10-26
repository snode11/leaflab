import {createClient,uploadBackup} from './api.mjs';
import {createEvidenceWorkspace} from './evidence.mjs';
import {createWorkbench} from './workbench.mjs';
import {createAssistant} from './assistant.mjs';
import {createCuration} from './curation.mjs';
import {createInspector} from './inspector.mjs';
import {createTestbench,loadTestbenchPreview} from './testbench.mjs';
import {createDescriptions} from './descriptions.mjs';
import {createResearch} from './research.mjs';
import {createGuidance} from './guidance.mjs';
import {createDemoJourney} from './demo-journey.mjs';
import {createAudit} from './audit.mjs';
import {createDemoRecognition} from './demo-recognition.mjs';
import {createStudies} from './studies.mjs';
import {createCompletedStudies} from './completed-studies.mjs';
import {createResearchCatalog} from './research-catalog.mjs';
import {bindDashboardTables} from './dashboard-tables.mjs';
import * as dashboardVisuals from './botanical-viz.mjs';
import {escape as e,label,size,date,scoreRows,analysisSelection,validateFiles,jobProgress,canResume,photoMarkup,controllerWarning} from './view.mjs';
const api=createClient();
const main=document.querySelector('#main'), dialog=document.querySelector('#dialog');
bindDashboardTables(main);
dashboardVisuals.bindVisualInteractions?.(main);
const state={page:'recognize',research:false,cases:[],active:null,selected:[],jobs:[],health:null,trash:false,query:'',backups:[],busy:false,stopped:false,model:'compact'};
const titles={inspector:'Model Change Inspector','inspector-reports':'Saved reports',settings:'Settings',find:'Find',curation:'Collections',understand:'Understand',saved:'Saved image work',decision:'Model lab / Comparisons',lab:'Model lab / Robustness',reports:'Model lab / Reports',collection:'Research image library',review:'Review queue',investigate:'Investigation',practice:'Practice',cases:'Image cases',jobs:'Analysis queue',storage:'Storage & backups',about:'Scope & models'};
const inspectorPages=['inspector','inspector-reports'];
const testbenchPages=['testbench','testbench-saved'];
const descriptionPages=['describe','description-saved'];
Object.assign(titles,{describe:'Describe image','description-saved':'Saved descriptions',testbench:'Leaf comparison','testbench-saved':'Saved leaf tests',inspector:'Evidence / Model Change Inspector'});
Object.assign(titles,{research:'Research',inspector:'Inspect Qwen 4B changes'});
Object.assign(titles,{guidance:'Guided Review'});
Object.assign(titles,{demo:'Demo',testbench:'Check a leaf',research:'Results',history:'Saved work'});
Object.assign(titles,{audit:'Evidence audit'});
Object.assign(titles,{recognize:'Check a leaf',demo:'Saved study',testbench:'Compare classifiers'});
const evidencePages=['collection','review','investigate','practice'];
const workbenchPages=['decision','lab','reports'];
const assistantPages=['find','understand','saved'];
const visualPages=[...assistantPages,'curation'];
const evidence=createEvidenceWorkspace({api,main,notice,isActive:()=>evidencePages.includes(state.page),navigate:page=>{state.page=page;render();window.scrollTo(0,0);}});
const workbench=createWorkbench({api,main,notice,isActive:()=>workbenchPages.includes(state.page),navigate:page=>{state.page=page;render();window.scrollTo(0,0);}});
const curation=createCuration({api,main,notice,isActive:()=>state.page==='curation'});
const inspector=createInspector({api,main,notice,isActive:()=>inspectorPages.includes(state.page),onOpen:()=>{state.page='inspector';render();}});
const testbench=createTestbench({api,main,notice,loadPreview:loadTestbenchPreview,isActive:()=>testbenchPages.includes(state.page),onOpen:()=>{state.page='testbench';render();}});
const descriptions=createDescriptions({api,main,notice,isActive:()=>descriptionPages.includes(state.page),onOpen:()=>{state.page='describe';render();},navigate:page=>navigateTo(page)});
const research=createResearch({api,main,notice,isActive:()=>state.page==='research',navigate:page=>navigateTo(page)});
const guidance=createGuidance({api,main,notice,isActive:()=>state.page==='guidance',navigate:async(page,id)=>{await navigateTo(page);if(id&&page==='investigate')await evidence.open(id);}});
const demo=createDemoJourney({api,main,notice,isActive:()=>state.page==='demo',navigate:page=>navigateTo(page)});
const audit=createAudit({api,main,isActive:()=>state.page==='audit'});
const recognition=createDemoRecognition({api,main,notice,isActive:()=>state.page==='recognize',onCompare:()=>navigateTo('completed-studies')});
let savedPreviewPromise=null;
function loadSavedPreview(){
 if(!savedPreviewPromise)savedPreviewPromise=api('/api/completed-studies').then(value=>recognition.setSavedPreview(value)).catch(()=>recognition.setSavedPreview(null));
 return savedPreviewPromise;
}
const studies=createStudies({api,main,notice,isActive:()=>state.page==='studies'});
const completedStudies=createCompletedStudies({api,main,notice,isActive:()=>state.page==='completed-studies'});
const researchCatalog=createResearchCatalog({api,main,isActive:()=>['research-catalog','methods'].includes(state.page),navigate:async id=>{await navigateTo('completed-studies');completedStudies.chooseStudy(id);}});
Object.assign(titles,{'research-catalog':'Research journey',methods:'Methods & evidence',recognize:'Live demo'});
Object.assign(titles,{studies:'Compare results'});
Object.assign(titles,{'completed-studies':'Completed studies'});
const assistant=createAssistant({api,main,notice,isActive:()=>assistantPages.includes(state.page),navigate:page=>navigateTo(page).catch(error=>notice(error.message,true)),buildCollection:query=>{curation.seed(query);return navigateTo('curation');}});
const ids = value => encodeURIComponent(value);
const post=(path,body={})=>api(path,{method:'POST',body});
const leaf='<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M10 37C2 13 22 5 40 8c2 21-10 32-27 27M10 40l24-25" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
function notice(message,error=false){const box=document.querySelector('#notice');box.textContent=message;box.hidden=!message;box.classList.toggle('error',error);box.setAttribute('role',error?'alert':'status');}
function button(text,action,value='',cls=''){return '<button class="'+cls+'" data-action="'+action+'" data-id="'+e(value)+'">'+e(text)+'</button>';}
function badge(status){return '<span class="chip '+(['failed','error'].includes(status)?'error':(['interrupted','cancelled'].includes(status)?'warn':''))+'">'+e(label(status))+'</span>';}
function current(){return state.cases.find(c=>c.id===state.active?.id)||state.active;}
function empty(title,body){return '<section class="empty compact">'+leaf+'<h2>'+e(title)+'</h2><p>'+e(body)+'</p></section>';}
function render(){
  const primary=state.page==='recognize'?'recognize':['completed-studies','research-catalog'].includes(state.page)?'completed-studies':state.page==='methods'?'methods':null;
  document.querySelectorAll('.rail nav [data-page]').forEach(button=>{button.classList.toggle('primary-selected',button.dataset.page===primary);});
  document.querySelector('#breadcrumb').textContent='LeafLab / '+titles[state.page];
  document.title='LeafLab — '+titles[state.page];
  document.querySelectorAll('[data-page]').forEach(b=>{
    const active=b.dataset.page===state.page||(b.dataset.page==='research'&&state.page==='inspector');
    b.classList.toggle('active',active);
    if(active)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
  });
  document.querySelector('#grower-view').setAttribute('aria-pressed',String(!state.research));
  document.querySelector('#research-view').setAttribute('aria-pressed',String(state.research));
  document.querySelector('#job-count').textContent=state.jobs.filter(j=>['queued','running'].includes(j.status)).length || '';
  document.querySelector('.view-switch').hidden=descriptionPages.includes(state.page)||testbenchPages.includes(state.page)||inspectorPages.includes(state.page)||state.page==='research'||state.page==='settings'||visualPages.includes(state.page)||evidencePages.includes(state.page)||workbenchPages.includes(state.page);
  document.querySelector('footer').textContent=inspectorPages.includes(state.page)?'Retained model evidence · Annotation-relative results · No inference required':visualPages.includes(state.page)?'Private, local visual AI · Selections and descriptions are suggestions, not verified judgments':'Research model lab · Closed-set tomato-leaf evidence · Not a verified diagnosis';
  main.classList.toggle('inspector-workspace',inspectorPages.includes(state.page));
  main.classList.toggle('assistant-workspace',visualPages.includes(state.page));
  main.classList.toggle('workbench',workbenchPages.includes(state.page));
  main.classList.toggle('testbench-page',testbenchPages.includes(state.page));
  main.classList.toggle('descriptions-page',descriptionPages.includes(state.page));
  main.classList.toggle('research-page',state.page==='research');
  main.classList.toggle('completed-studies-page',state.page==='completed-studies');
  if(['research-catalog','methods'].includes(state.page)){
    document.querySelector('.view-switch').hidden=true;
    document.querySelector('footer').textContent='LeafLab · Retained evidence and explicit limits · No models run while browsing';
    researchCatalog.render();return;
  }
  if(state.page==='recognize'){
    document.querySelector('.view-switch').hidden=true;
    document.querySelector('footer').textContent='LeafLab · Explicit Compact task · Local inference · Not a diagnosis';
    recognition.render();return;
  }
  if(state.page==='studies'){
    document.querySelector('.view-switch').hidden=true;
    document.querySelector('footer').textContent='Separate development studies · Saved evidence, not live inference';
    studies.render();return;
  }
  if(state.page==='completed-studies'){
    document.querySelector('.view-switch').hidden=true;
    document.querySelector('footer').textContent='Three separate completed studies · Saved evidence, not live inference · No pooled leaderboard';
    completedStudies.render();return;
  }
  if(state.page==='audit'){
    document.querySelector('.view-switch').hidden=true;
    document.querySelector('footer').textContent='Paired evidence audit · Saved observations only · No automatic model runs';
    audit.render();return;
  }
  if(state.page==='demo'){
    document.querySelector('.view-switch').hidden=true;
    document.querySelector('footer').textContent='Saved development evidence · No model runs while browsing · Not a diagnosis';
    demo.render();return;
  }
  if(state.page==='history'){
    document.querySelector('footer').textContent='Saved on this device · Reopening never starts a model';
    document.querySelector('.view-switch').hidden=true;main.innerHTML=historyPage();return;
  }
  if(state.page==='guidance'){
    document.querySelector('.view-switch').hidden=true;
    document.querySelector('footer').textContent='LeafLab · Preserved classifier evidence · Guided student not yet validated';
    guidance.render();return;
  }
  if(state.page==='research'){
    document.querySelector('footer').textContent='Recorded comparisons · Model-free research view · Not field validation';
    research.render();return;
  }
  if(descriptionPages.includes(state.page)){document.querySelector('footer').textContent='Private local descriptions · AI-generated text may contain mistakes · Reopening never runs a model';descriptions.render();return;}
  if(testbenchPages.includes(state.page)){document.querySelector('footer').textContent='Local image checks · No labels needed · Agreement and stability are not proof of correctness';testbench.render();return;}
  if(inspectorPages.includes(state.page)){inspector.render();return;}
  if(assistantPages.includes(state.page)){assistant.render();return;}
  if(state.page==='curation'){curation.render();return;}
  if(workbenchPages.includes(state.page)){workbench.render();return;}
  if(evidencePages.includes(state.page)){evidence.render();return;}
  main.classList.remove('evidence-workspace');
  main.innerHTML=({settings:settingsPage,cases:casePage,jobs:jobsPage,storage:storagePage,about:aboutPage}[state.page])();
  const model=document.querySelector('#model');if(model)model.value=state.model;
}
function settingsPage(){return '<div class="page-heading"><div><p class="eyebrow">ON THIS DEVICE</p><h1>Settings</h1><p class="subtitle">Manage local storage and understand the scope of the retained models.</p></div></div><div class="split"><section class="panel"><h2>Storage & backups</h2><p>Save a verified backup or restore to a fresh workspace. Models and datasets are referenced, not duplicated.</p>'+button('Open storage & backups','settings-storage')+'</section><section class="panel"><h2>Scope & models</h2><p>Inspect the limitations of the existing model capabilities. The Inspector reads historical evidence without starting inference.</p>'+button('Open scope & models','settings-about')+'</section></div>';}
function historyPage(){
 const links=[['demo','Trained demo','Reopen the complete saved student run. No model is loaded.'],['testbench-saved','Leaf checks','Your uploaded-photo checks, including unfinished attempts.'],['cases','Image cases & notes','Photos, classifier history and your observations.'],['inspector-reports','Model comparisons','Saved before/after evidence and exported comparisons.'],['description-saved','Image descriptions','Previously generated descriptions; reopening is free of inference.'],['reports','Research reports','Historical comparisons and robustness-test reports.']];
 return '<div class="page-heading"><div><p class="eyebrow">SAVED ON THIS DEVICE</p><h1>Pick up where you left off</h1><p class="subtitle">Choose the kind of work you want to reopen. Nothing runs automatically.</p></div></div><div class="saved-work-grid">'+links.map(([page,title,copy])=>'<section class="panel"><h2>'+e(title)+'</h2><p>'+e(copy)+'</p><button data-page="'+page+'">Open '+e(title.toLowerCase())+' →</button></section>').join('')+'</div>';
}
function casePage(){
  return '<div class="page-heading"><div><p class="eyebrow">OBSERVE. RECORD. REVISIT.</p><h1>Your leaf cases</h1><p class="subtitle">'+(state.research?'A durable record of inputs, model outputs, and human observations.':'Keep a leaf photo, its model suggestion, and your observations together.')+'</p></div><div class="actions">'+button('New case','new','','primary')+'</div></div>'+
  '<div class="toolbar"><label class="field"><span class="sr-label">Find a case</span><input id="search" type="search" placeholder="Search cases or plant / plot…" value="'+e(state.query)+'"></label>'+button('Search','search')+'<span class="push">'+button(state.trash?'View active cases':'View trash','toggle-trash')+'</span></div>'+
  '<div class="case-grid"><section class="case-list" aria-label="Saved cases">'+(state.cases.length?state.cases.map(c=>'<button class="case-card" data-action="select" data-id="'+e(c.id)+'" aria-current="'+(c.id===state.active?.id)+'"><strong>'+e(c.title)+'</strong><small>'+e([c.plant,c.plot].filter(Boolean).join(' / ')||'No plant or plot recorded')+'</small><small>'+e(date(c.updated_at||c.created_at))+'</small>'+badge(c.trashed?'trashed':'saved locally')+'</button>').join(''):empty(state.trash?'Trash is empty':'No saved cases yet','Create a case to begin. Your research records and original images will not be modified.'))+'</section><section aria-label="Case detail">'+(state.active?caseDetail(state.active):'<div class="panel">'+empty('A useful record starts with a photo','Create or select a case. Import stays on this device; analysis only runs when you ask for it.')+'<ol class="hint"><li>Add an original leaf image.</li><li>Run a supported model.</li><li>Record observations and revisit later.</li></ol></div>')+'</section></div>';
}
function caseDetail(c){
  const images=c.images||[], runs=c.runs||[], observations=c.observations||[];
  const metadata='<p class="hint">'+e([c.plant,c.plot,c.observed_on].filter(Boolean).join(' · ')||'No plant, plot or observation date recorded')+'</p>';
  if(c.trashed)return '<div class="panel"><h2>'+e(c.title)+'</h2>'+metadata+'<p>This case is in recoverable trash. Its managed images and records still count toward workspace storage.</p><div class="actions">'+button('Restore case','restore-case',c.id,'primary')+button('Permanently delete','purge',c.id,'danger')+'</div></div>';
  return '<div class="panel"><div class="panel-header"><div><h2>'+e(c.title)+'</h2>'+metadata+'</div>'+button('Edit details','edit',c.id,'quiet')+'</div>'+
  '<div class="actions">'+button('Add photos','import','','primary')+button('Add observation','observe')+button('Move to trash','trash',c.id,'quiet')+'</div>'+
  (images.length?'<div class="images">'+images.map((im,i)=>'<article class="image-card">'+photoMarkup(im,i)+'<label><input type="checkbox" data-image="'+e(im.id)+'" '+(state.selected.includes(im.id)?'checked':'')+' '+(!im.retained_original?'disabled':'')+'><span>Photo '+(i+1)+'<small>'+e(im.width)+' × '+e(im.height)+(im.retained_original?' · Original retained':' · Metadata only; no re-analysis')+'</small></span></label></article>').join('')+'</div>':empty('Add your first photo','JPEG, PNG and WebP, up to 8 MiB per image. HEIC must be exported to JPEG first.'))+
  (images.length?'<div class="toolbar"><label class="field"><span>Analysis model</span><select id="model"><option value="compact">Compact · current default</option><option value="dino">Plain DINO · explicit alternative</option></select></label>'+button('Analyze selected','analyze','','primary')+(state.research?button('Compare both models','compare'):'')+'</div>':'')+
  '<div class="banner">Model suggestions cover early blight, late blight and leaf mold only. Healthy leaves, other conditions and unfamiliar images are not reliably rejected. Scores are not calibrated confidence.</div></div>'+
  '<div class="panel"><div class="panel-header"><div><p class="eyebrow">PRESERVED OUTPUTS</p><h2>Analysis history</h2></div><span class="chip">'+runs.length+' recorded</span></div>'+
  (runs.length?'<div class="prediction-grid">'+runs.slice().reverse().map(run=>{
    const r=run.result||run.prediction||(typeof run.result_json==='string'?JSON.parse(run.result_json):run.result_json)||run;
    const index=images.findIndex(im=>im.id===run.image_id)+1;
    return '<article class="prediction"><span class="model">'+e(label(r.model))+' · Photo '+index+'</span><h3>'+e(label(r.predicted_label))+'</h3><p>'+e(r.status==='success'?'Model suggestion, not a confirmed diagnosis':r.error||run.error||r.status||'No successful prediction')+'</p>'+
    (state.research?scoreRows(r).map(s=>'<div class="score"><span>'+e(s.label)+'</span><span>'+s.value.toFixed(4)+'</span><meter value="'+s.value+'" min="0" max="1" aria-label="'+e(s.label)+' uncalibrated score"></meter></div>').join(''):'')+
    '<p>'+e(date(run.created_at))+'</p><details><summary>Recorded identity & raw output</summary><pre>'+e(JSON.stringify(r,null,2))+'</pre></details></article>';
  }).join('')+'</div>':'<p class="muted">No analysis yet. Select retained photos and choose Analyze. Each run will remain here unchanged.</p>')+
  (state.research&&runs.length?'<p class="hint">Compare the two recorded suggestions on the same photo. Agreement is not proof of correctness; no ensemble or automatic winner is created.</p>':'')+'</div>'+
  '<div class="panel"><p class="eyebrow">YOUR OBSERVATIONS</p><h2>Case timeline</h2>'+
  (observations.length?'<ol class="timeline">'+observations.slice().reverse().map(o=>'<li><time>'+e(date(o.created_at))+'</time><p>'+e(o.note)+'</p><small>'+e(o.author||'Local user')+' · Human-authored observation'+(o.suggested_label?' · Suggested: '+e(label(o.suggested_label)):'')+(o.uncertain?' · Unsure':'')+'</small></li>').join('')+'</ol>':'<p class="muted">Record what you saw, or add a follow-up photo. Notes never replace model results.</p>')+'</div>'+
  '<div class="panel"><h2>Export this case</h2><p class="hint">Default reports omit filenames, system paths, EXIF and images. Your case details and observations are included: review them before sharing.</p><div class="report-links">'+['html','json','csv'].map(f=>'<a href="/api/cases/'+ids(c.id)+'/export?format='+f+'" download>Download '+f.toUpperCase()+'</a>').join('')+'</div>'+button('Report including photos…','image-report',c.id,'quiet')+'</div>';
}
function jobsPage(){
  return '<div class="page-heading"><div><p class="eyebrow">ONE LOCAL WORKER</p><h1>Analysis queue</h1><p class="subtitle">Jobs survive tab closure. Interrupted work needs your explicit resume; committed results are preserved.</p></div>'+button('Refresh','refresh-jobs')+'</div>'+
  (state.jobs.length?state.jobs.map(j=>{const p=jobProgress(j);return '<article class="job"><header><div><strong>'+e(state.cases.find(c=>c.id===j.case_id)?.title||'Saved case')+'</strong><p class="mono">'+e(j.id)+'</p></div>'+badge(j.status)+'</header><p>'+e(j.phase==='loading'?'Loading model / first image':label(j.phase||j.status))+' · '+p.done+' / '+p.total+' items accounted for</p><progress value="'+p.done+'" max="'+Math.max(1,p.total)+'" aria-label="Items accounted for"></progress><div class="actions">'+(['queued','running'].includes(j.status)?button('Cancel remaining work','cancel-job',j.id):'')+(canResume(j.status)?button('Resume missing items','resume-job',j.id):'')+button('Open case','job-case',j.case_id,'quiet')+'</div><details><summary>Item outcomes and attempts</summary><div class="table-wrap"><table><thead><tr><th>Photo</th><th>Model</th><th>Status</th><th>Attempt / error</th></tr></thead><tbody>'+(j.items||[]).map(i=>'<tr><td class="mono">'+e(String(i.image_id).slice(0,12))+'</td><td>'+e(label(i.model))+'</td><td>'+e(label(i.status))+'</td><td>'+e(i.attempt||i.attempt_count||'—')+' '+e(i.error||'')+'</td></tr>').join('')+'</tbody></table></div></details></article>';}).join(''): '<div class="panel">'+empty('Nothing in the queue','Start an analysis from a saved case. Selecting Compare both models creates explicit serial work, not an ensemble.')+'</div>');
}
function storagePage(){
 const h=state.health?.storage||{};
 return '<div class="page-heading"><div><p class="eyebrow">LOCAL BY DESIGN</p><h1>Storage & preservation</h1><p class="subtitle">Managed photos are deduplicated. Your original files, datasets and model checkpoints are never deleted by case actions.</p></div>'+button('Refresh storage','health')+'</div>'+
 '<div class="metric-row"><div class="metric"><small>Workspace used</small><strong>'+size(h.used_bytes)+'</strong><small>of '+size(h.quota_bytes)+' quota</small></div><div class="metric"><small>Disk available</small><strong>'+size(h.free_bytes)+'</strong><small>Minimum headroom '+size(h.min_free_bytes)+'</small></div><div class="metric"><small>Queued reservations</small><strong>'+size(h.reserved_bytes||0)+'</strong><small>Reserved for unfinished work</small></div></div>'+
 '<div class="panel"><h2>Create a verified backup</h2><p class="subtitle">A consistent database snapshot and its managed photos, with a checksum manifest. Models and research datasets are referenced, not copied. The backup includes local case information and may include original EXIF.</p><div class="actions">'+button('Create & verify backup','backup','','primary')+button('Import a saved backup…','import-backup')+'</div><p class="hint">Creating a backup needs temporary space. Existing cases remain intact if storage is insufficient. Download it to a location you control.</p>'+
 state.backups.map(b=>'<div class="job"><strong>'+e(b.filename||'Verified workspace backup')+'</strong><p>Backup verified before publication.</p><div class="actions"><a href="/api/backups/'+ids(b.id)+'" download>Download backup</a>'+button('Verify & restore to fresh workspace','restore-backup',b.id)+'</div></div>').join('')+'</div>'+
 '<div class="panel"><h2>Recovery without overwriting</h2><p>Restore creates a fresh sibling workspace; it never overwrites the currently open library. Only verified application backups and known data schemas are accepted. Restored unfinished jobs require explicit resume.</p><p class="hint">This repository-backed release uses the trusted runtime and model assets already on this Mac. A backup is case data, not a portable model installer.</p></div>'+
 '<div class="panel"><h2>Retention and privacy</h2><ul><li>Moving a case to trash is reversible and does not free its storage.</li><li>Permanent deletion needs explicit confirmation and affects app-owned records only.</li><li>Metadata-only photos cannot be analyzed again without re-importing the original.</li><li>Local storage is not encrypted by LeafLab. Protect your OS account and backup location.</li></ul></div>';
}
function aboutPage(){
 const models=state.health?.models||{};
 return '<p class="eyebrow">RESEARCH SUPPORT, NOT FIELD VALIDATION</p><h1>Know what the model can say</h1><p class="subtitle">LeafLab connects a leaf photograph, an immutable model output, and your observations. The application does not add scientific accuracy or invent a diagnosis.</p>'+
 '<div class="split">'+['compact','dino'].map(m=>'<section class="panel"><span class="chip">'+(m==='compact'?'Current default':'Explicit alternative')+'</span><h2>'+label(m)+'</h2><p>'+e(models[m]?.reason||models[m]?.status||'Readiness not available')+'</p><p class="hint">Asset presence is a startup check, not a successful model-load claim. The original decoder, model identity and preprocessing are verified when analysis runs.</p></section>').join('')+'</div>'+
 '<div class="panel"><h2>Supported output labels</h2><p>Early blight · Late blight · Leaf mold</p><p>These are closed-set choices. A healthy leaf or a photo outside the supported setting can still receive one of these labels. A large score does not establish safety, severity, localization or diagnostic certainty.</p></div>'+
 '<div class="panel"><h2>Use a case as a record</h2><ol><li>Photograph one symptomatic tomato leaf clearly in even light.</li><li>Keep the original image and note the plant, date and context.</li><li>Review the model suggestion alongside your observations.</li><li>Add follow-up photos or share a report for qualified review.</li></ol><p class="hint">This is capture guidance, not treatment advice. Human labels stay separate and are never silently used for training. Follow-up photos do not establish disease progression or treatment response.</p></div>';
}
function showDialog(html){document.querySelector('#dialog-body').innerHTML=html;dialog.showModal();dialog.querySelector('input,textarea,select,button[type=submit]')?.focus();}
function confirmAction(action,id,title,message,caption){showDialog('<h2>'+e(title)+'</h2><p>'+e(message)+'</p><form id="confirm-form" data-action="'+e(action)+'" data-id="'+e(id)+'"><button type="submit" class="primary">'+e(caption)+'</button></form>');}
function formError(form,message){let out=form.querySelector('.form-error');if(!out){out=document.createElement('p');out.className='form-error';out.setAttribute('role','alert');form.append(out);}out.textContent=message;}
function caseForm(edit=false){const c=edit?state.active:{};showDialog('<p class="eyebrow">'+(edit?'CASE DETAILS':'START A RECORD')+'</p><h2>'+(edit?'Edit case':'Create a case')+'</h2><form id="case-form" data-edit="'+edit+'"><label class="field">Case title<input name="title" required maxlength="200" value="'+e(c.title||'')+'" placeholder="e.g. Greenhouse row 3"></label><div class="fields"><label class="field">Plant identifier (optional)<input name="plant" maxlength="200" value="'+e(c.plant||'')+'"></label><label class="field">Plot or location (optional)<input name="plot" maxlength="200" value="'+e(c.plot||'')+'"></label></div><label class="field">Observation date (optional)<input type="date" name="observed_on" value="'+e(c.observed_on||'')+'"></label><p class="hint">Case details are stored locally and included in reports. Avoid unnecessary identifying information.</p><button type="submit" class="primary">'+(edit?'Save details':'Create case')+'</button></form>');}
function importForm(){showDialog('<p class="eyebrow">ORIGINALS STAY LOCAL</p><h2>Add photos</h2><form id="import-form"><label class="field">Choose up to 200 images<input type="file" name="photos" accept=".jpg,.jpeg,.png,.webp" multiple required></label><p class="hint">JPEG, PNG or WebP · 8 MiB and 20 million pixels per image. HEIC is not supported. Images are decoded and saved one at a time.</p><label class="check"><input type="checkbox" name="retain" checked><span>Save one managed copy of the original for later analysis. Original bytes may contain EXIF, including location. Uncheck to retain only content identity and dimensions; no photo, preview or re-analysis will be available.</span></label><button type="submit" class="primary">Import and save locally</button><p id="import-progress" role="status"></p></form>');}
function observeForm(){showDialog('<p class="eyebrow">HUMAN OBSERVATION</p><h2>What did you notice?</h2><form id="observe-form"><label class="field">Observation<textarea name="note" required maxlength="8192" placeholder="Describe what you see and any changes since the last photo."></textarea></label><label class="field">Author label<input name="author" value="Local user" maxlength="120"></label><label class="field">Your suggested label (optional)<select name="suggested_label"><option value="">No label / outside supported scope</option><option value="early_blight">Early blight</option><option value="late_blight">Late blight</option><option value="leaf_mold">Leaf mold</option></select></label><label class="check"><input type="checkbox" name="uncertain" checked><span>I am unsure / further review is needed</span></label><p class="hint">Your observation will not overwrite a prediction or become training data.</p><button type="submit" class="primary">Add observation</button></form>');}
async function loadCases(){const r=await api('/api/cases?q='+encodeURIComponent(state.query)+'&trash='+(state.trash?'1':'0'));state.cases=r.cases||[];}
async function loadCase(id,reset=false){state.active=await api('/api/cases/'+ids(id));if(reset)state.selected=(state.active.images||[]).filter(i=>i.retained_original).map(i=>i.id);}
async function loadJobs(){const r=await api('/api/jobs');state.jobs=r.jobs||[];}
async function health(){state.health=await api('/api/health');const warning=controllerWarning(state.health);if(warning)notice(warning,true);}
async function loadBackups(){state.backups=(await api('/api/backups')).backups||[];}
async function refreshCase(){await loadCases();if(state.active)await loadCase(state.active.id);render();}
function download(url){const link=document.createElement('a');link.href=url;link.download='';document.body.append(link);link.click();link.remove();}
async function runAnalysis(compare=false){
 const selected=analysisSelection(state.active.images||[],state.selected);
 if(!selected.length)throw new Error('Select at least one photo with its original retained.');
 const models=compare?['compact','dino']:[document.querySelector('#model')?.value||'compact'];
 const unavailable=models.filter(m=>state.health?.models?.[m]?.ready===false);
 if(unavailable.length)throw new Error('Analysis is unavailable for '+unavailable.map(label).join(', ')+'. Check Scope & models; your cases are still accessible.');
 await post('/api/jobs',{command_id:crypto.randomUUID(),case_id:state.active.id,image_ids:selected,models});
 await loadJobs();state.page='jobs';render();notice('Job saved. You can browse cases or close this tab while it runs.');
}
async function perform(action,id){
 switch(action){
 case 'settings-storage':await navigateTo('storage');break;
 case 'settings-about':await navigateTo('about');break;
 case 'new':caseForm();break;
 case 'edit':caseForm(true);break;
 case 'select':await loadCase(id,true);render();break;
 case 'search':state.query=document.querySelector('#search').value;await loadCases();render();break;
 case 'toggle-trash':state.trash=!state.trash;state.active=null;await loadCases();render();break;
 case 'import':importForm();break;
 case 'observe':observeForm();break;
 case 'analyze':await runAnalysis(false);break;
 case 'compare':await runAnalysis(true);break;
 case 'trash':
   confirmAction('trash-case',id,'Move case to trash?','This is reversible. Original user files and research assets will not be deleted.','Move to recoverable trash');break;
 case 'restore-case':await post('/api/cases/'+ids(id)+'/restore');state.active=null;state.trash=false;await loadCases();render();notice('Case restored.');break;
 case 'purge':
   showDialog('<h2>Permanently delete this case?</h2><p>Only this case and unshared app-owned images are removed. This cannot be undone. Original user files and research assets are not touched.</p><form id="purge-form" data-id="'+e(id)+'"><label class="field">Type DELETE to confirm<input name="confirmation" required pattern="DELETE"></label><button class="danger" type="submit">Delete permanently</button></form>');break;
 case 'job-case':state.page='cases';state.trash=false;await loadCases();await loadCase(id,true);render();break;
 case 'cancel-job':await post('/api/jobs/'+ids(id)+'/cancel');await loadJobs();render();notice('Cancellation requested; committed results are preserved.');break;
 case 'resume-job':await post('/api/jobs/'+ids(id)+'/resume');await loadJobs();render();notice('Missing items explicitly queued again; earlier results stay unchanged.');break;
 case 'refresh-jobs':await loadJobs();render();break;
 case 'health':await Promise.all([health(),loadBackups()]);render();break;
 case 'import-backup':showDialog('<h2>Import a saved backup</h2><p>Choose a LeafLab ZIP backup. It is checked as data only, then stored locally. Import does not overwrite this workspace or automatically run restored jobs.</p><form id="backup-import-form"><label class="field">LeafLab backup<input type="file" name="archive" accept=".zip" required></label><p class="hint">Available workspace quota and the 15 GiB disk margin apply. Archives cannot install models or executable code.</p><button type="submit" class="primary">Import & verify</button></form>');break;
 case 'backup':notice('Creating a consistent backup and verifying its contents…');{const b=await post('/api/backup');state.backups.unshift(b);await health();render();notice('Backup verified. Download it to your chosen location, or test a fresh restore.');}break;
 case 'restore-backup':
   confirmAction('restore-backup-confirmed',id,'Restore into a fresh workspace?','Verify this backup and restore to a new sibling workspace. The current library will not be overwritten, and unfinished jobs will not automatically run.','Verify and restore');break;
 case 'image-report':confirmAction('image-report-confirmed',id,'Include photos in this report?','The HTML report will include metadata-stripped previews as well as your notes. Review it before sharing.','Download report with photos');break;
 }
}
document.addEventListener('click',async event=>{
 const action=event.target.closest('button[data-action]');
 if(!action||action.disabled)return;
 action.disabled=true;
 try{await perform(action.dataset.action,action.dataset.id);}catch(error){notice(error.message,true);}finally{action.disabled=false;}
});
document.addEventListener('change',event=>{if(event.target.id==='model')state.model=event.target.value;const box=event.target.closest('[data-image]');if(box){state.selected=state.selected.filter(x=>x!==box.dataset.image);if(box.checked)state.selected.push(box.dataset.image);}});
document.addEventListener('keydown',event=>{if(event.target.id==='search'&&event.key==='Enter'){event.preventDefault();perform('search').catch(err=>notice(err.message,true));}});
let navigationEpoch=0;
async function navigateTo(page){
 if(!Object.hasOwn(titles,page))return;
 const epoch=++navigationEpoch;
 if(!evidencePages.includes(page))evidence.leave();
 if(!workbenchPages.includes(page))workbench.leave();
 if(!assistantPages.includes(page))assistant.leave();
 if(page!=='curation')curation.leave();
 if(!inspectorPages.includes(page))inspector.leave();
 if(!testbenchPages.includes(page))testbench.leave();
 if(!descriptionPages.includes(page))descriptions.leave();
 if(page!=='research')research.leave();
 if(page!=='guidance')guidance.leave();
 if(page!=='demo')demo.leave();
 if(page!=='audit')audit.leave();
 if(page!=='recognize')recognition.leave();
 if(page!=='completed-studies')completedStudies.leave();
 if(!['research-catalog','methods'].includes(page))researchCatalog.leave();
 document.querySelector('.rail-tools')?.removeAttribute('open');
 state.page=page;notice('');render();
 if(inspectorPages.includes(page))await inspector.enter(page);
 if(testbenchPages.includes(page))await testbench.enter(page);
 if(descriptionPages.includes(page))await descriptions.enter(page);
 if(page==='research')await research.enter();
 if(page==='guidance')await guidance.enter();
 if(page==='demo')await demo.enter();
 if(page==='recognize'){await recognition.enter();void loadSavedPreview();}
 if(['research-catalog','methods'].includes(page))await researchCatalog.enter(page);
 if(page==='studies')await studies.enter();
 if(page==='completed-studies')await completedStudies.enter();
 if(page==='audit')await audit.enter();
 if(assistantPages.includes(page))await assistant.enter(page);
 if(page==='curation')await curation.enter();
 if(workbenchPages.includes(page))await workbench.enter(page);
 if(evidencePages.includes(page))await evidence.enter(page);
 if(page==='jobs')await loadJobs();
 if(page==='storage')await Promise.all([health(),loadBackups()]);
 if(epoch!==navigationEpoch)return;
 render();main.focus();window.scrollTo(0,0);
}
document.addEventListener('click',event=>{const button=event.target.closest('[data-page]');if(button)navigateTo(button.dataset.page).catch(error=>notice(error.message,true));});
document.querySelector('#grower-view').onclick=()=>{state.research=false;render();};
document.querySelector('#research-view').onclick=()=>{state.research=true;render();};
document.addEventListener('submit',async event=>{
 const form=event.target;if(!['case-form','import-form','observe-form','purge-form','quit-form','backup-import-form','confirm-form'].includes(form.id))return;
 event.preventDefault();const submit=form.querySelector('[type=submit]');submit.disabled=true;state.busy=true;
 try{
 const values=Object.fromEntries(new FormData(form));
 if(form.id==='confirm-form'){
   const action=form.dataset.action,id=form.dataset.id;
   if(action==='trash-case'){await post('/api/cases/'+ids(id)+'/trash');state.active=null;await loadCases();dialog.close();render();notice('Case moved to recoverable trash.');}
   if(action==='image-report-confirmed'){download('/api/cases/'+ids(id)+'/export?format=html&include_images=1');dialog.close();}
   if(action==='restore-backup-confirmed'){
     const r=await post('/api/restore',{backup_id:id});dialog.close();
     notice('Backup verified and restored into a fresh workspace. The current library was not overwritten.');
     showDialog('<h2>Fresh restore verified</h2><p>The current workspace was not overwritten. Retain this location for opening the restored library.</p><pre>'+e(JSON.stringify(r,null,2))+'</pre>');
   }
 }else if(form.id==='case-form'){
   const c=form.dataset.edit==='true'?await api('/api/cases/'+ids(state.active.id),{method:'PATCH',body:values}):await post('/api/cases',values);
   state.trash=false;state.query='';await loadCases();await loadCase(c.id,true);dialog.close();render();notice('Case saved locally.');
 }else if(form.id==='import-form'){
   const files=[...form.elements.photos.files], error=validateFiles(files);if(error)throw new Error(error);
   const caseId=state.active.id;let done=0;const errors=[];
   for(const file of files){
     const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(new Error('Could not read selected file.'));reader.readAsDataURL(file);});
     try{await post('/api/cases/'+ids(caseId)+'/images',{data_base64:data,filename:file.name,retain_original:form.elements.retain.checked});done++;}
     catch(err){errors.push(file.name+': '+err.message);}
     document.querySelector('#import-progress').textContent=(done+errors.length)+' / '+files.length+' processed; '+done+' saved.';
   }
   await loadCases();await loadCase(caseId,true);render();
   if(errors.length){formError(form,done+' saved. '+errors.length+' not saved. '+errors.join(' · '));notice('Import completed with errors. Saved photos are retained; review the import details.',true);}
   else{dialog.close();notice(done+' photos saved locally. Select originals to analyze.');}
 }else if(form.id==='observe-form'){
   values.uncertain=form.elements.uncertain.checked;values.suggested_label=values.suggested_label||null;
   await post('/api/cases/'+ids(state.active.id)+'/observations',values);await refreshCase();dialog.close();notice('Human observation added. Model outputs were not changed.');
 }else if(form.id==='purge-form'){
   await post('/api/cases/'+ids(form.dataset.id)+'/purge',values);state.active=null;await loadCases();dialog.close();render();notice('App-owned case data permanently deleted. It cannot be recovered without a backup; unrelated originals were not touched.');
 }else if(form.id==='backup-import-form'){
   const file=form.elements.archive.files[0];
   if(!file||!file.name.toLowerCase().endsWith('.zip'))throw new Error('Choose a LeafLab ZIP backup.');
   await uploadBackup(file);await Promise.all([loadBackups(),health()]);dialog.close();render();notice('Imported backup verified. Restore it to a fresh workspace when ready.');
 }else if(form.id==='quit-form'){
   await post('/api/shutdown',values);state.stopped=true;dialog.close();main.innerHTML=empty('LeafLab is closing','Saved cases are retained. Reopen the launcher to continue. This page cannot confirm process exit until the launcher checks it.');notice('Shutdown requested. No rented GPU was touched.');
 }
 }catch(error){formError(form,error.message);}finally{state.busy=false;submit.disabled=false;}
});
async function start(){
 try{
   const fragment=location.hash.slice(1);const token=new URLSearchParams(fragment).get('token')||(fragment&&!fragment.includes('=')?fragment:null);
   if(token){try{await post('/api/session',{token});}catch(err){await health();}history.replaceState(null,'',location.pathname+location.search);}
   await Promise.all([health(),loadCases(),loadJobs()]);render();
   try{await recognition.enter();void loadSavedPreview();}catch(error){notice(error.message,true);}
   if(state.jobs.some(j=>j.status==='interrupted'))notice('Interrupted jobs are preserved. Open Analysis queue to review and explicitly resume.');
 }catch(error){main.innerHTML=empty('Demo disconnected','Refresh this page. If the server is stopped, reopen LeafLab. Your saved results are unchanged.');notice(error.message,true);}
}
let polling=false;
setInterval(async()=>{
 if(!state.stopped)await recognition.tick();
 if(!state.stopped)await evidence.tick();
 if(!state.stopped)await workbench.tick();
 if(!state.stopped)await assistant.tick();
 if(!state.stopped)await curation.tick();
 if(!state.stopped)await testbench.tick();
 if(!state.stopped)await descriptions.tick();
 if(state.stopped||state.busy||polling||dialog.open||document.activeElement?.matches('input,textarea,select')||main.querySelector('details[open]'))return;
 polling=true;
 try{
   const before=JSON.stringify(state.jobs);await loadJobs();
   if(before!==JSON.stringify(state.jobs)){
     if(state.page==='cases'&&state.active)await loadCase(state.active.id);
     if(['cases','jobs'].includes(state.page))render();
   }
 }catch{/* The next explicit action shows reconnect help; never claim a remote job was stopped. */}
 finally{polling=false;}
},2500);
start();
