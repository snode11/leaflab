import fs from 'node:fs/promises';
import {isDeepStrictEqual} from 'node:util';

export const root='/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029';
const repo='/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification';
const marker='LeafLab editable v1 / ';
const C={paper:'#F5F2E9',green:'#163E32',ink:'#193D34',lilac:'#9980AF',pale:'#E5DCEE',red:'#B44E35',rule:'#BFC9BA'};
const plain=x=>JSON.parse(JSON.stringify(x));
const words=s=>s.trim().split(/\s+/u).filter(Boolean).length;
const time=s=>`${Math.floor(s/60)}:${String(s%60).padStart(2,'0')}`;

async function readInputs(){
  const [config,outline,before]=await Promise.all([
    fs.readFile(repo+'/docs/presentation/refinement-20261029.json','utf8').then(JSON.parse),
    fs.readFile(root+'/outline.json','utf8').then(JSON.parse),
    fs.readFile(root+'/presentation-polish-before.json','utf8').then(JSON.parse),
  ]);
  if(before.length!==40||outline.slides.length!==40||config.main_narration_seconds!==1020
      ||config.demo_seconds!==300||config.buffer_seconds!==60)throw Error('Frozen presentation contract changed');
  for(const spec of outline.slides.filter(s=>s.number<35&&s.number!==32)){
    if(words(config.scripts[spec.number]||spec.script)>Math.ceil(spec.seconds*110/60))throw Error('Narration over budget: '+spec.number);
  }
  if(config.demo.reduce((n,d)=>n+d.seconds,0)!==300||config.demo.reduce((n,d)=>n+words(d.say),0)>400)throw Error('Demo action/narration budget changed');
  return {config,outline,before};
}

function expectedSnapshot(snapshot){
  const value=plain(snapshot);
  value.tables.forEach(x=>delete x.cellsReadback);
  value.charts.forEach(x=>{delete x.categoriesReadback;delete x.seriesReadback;});
  return value;
}

function replace(s,from,to){
  const matches=s.shapes.items.filter(x=>x.toSnapshot().text===from);
  if(matches.length!==1)throw Error('Expected one source text on '+s.toSnapshot().aid+': '+from);
  matches[0].text=to;return matches[0];
}

function addText(s,value,x,y,w,h,size=27,color=C.ink){
  const sh=s.shapes.add({geometry:'textbox',name:'LeafLab presentation refinement / '+value.slice(0,60),
    position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
  sh.text=value;sh.text.style={typeface:'Arial',fontSize:size,color,verticalAlignment:'middle',
    alignment:'left',insets:0,wrap:'square',autoFit:'shrinkText'};return sh;
}

function recipeMatrix(p,s){
  const source=s.toSnapshot().tables;
  if(source.length!==1)throw Error('Expected only the old objective matrix');
  p.delete(source[0].aid);
  const values=[
    ['Recipe','Labels + global','Matched views','Relative term'],
    ['A Ordinary','Yes','No','None'],
    ['B View-matched','Yes','Yes','None'],
    ['C + relative','Yes','Yes','Matched'],
    ['D Control','Yes','Yes','Disrupted'],
  ];
  const t=s.tables.add({rows:5,columns:4,left:42,top:245,width:1196,height:295,
    columnWidths:[286,330,300,280],values});
  t.styleOptions={headerRow:true,bandedRows:false};t.borders.assign({fill:C.rule,width:.7,style:'solid'});
  for(let r=0;r<5;r++)for(let c=0;c<4;c++){
    const cell=t.getCell(r,c);cell.fill=r===2?C.pale:C.paper;
    cell.text.style={typeface:'Arial',fontSize:r?26:25,color:C.green,bold:r===0||c===0,
      alignment:c?'center':'left',verticalAlignment:'middle',insets:10,autoFit:'shrinkText',wrap:'square'};
  }
  for(const sh of s.shapes.items){
    const a=sh.toSnapshot();if(a.text==='20 epochs per fit'||a.text==='3 fitted seeds: 17, 29, 43')sh.position={...a.frame,top:563,height:55};
  }
}

function visible(p,s,n,c){
  const title=c.titles[n];
  if(title){
    const sh=s.shapes.items.find(x=>x.name===marker+'title');if(!sh)throw Error('Native title missing: '+n);
    sh.text=title;sh.position={left:42,top:34,width:1196,height:110};
    sh.text.style={typeface:'Didot',fontSize:title.length>35?56:64,bold:true,color:C.green,
      alignment:'left',verticalAlignment:'middle',insets:0,wrap:'square',autoFit:'shrinkText'};
  }
  if(n===5){
    replace(s,'Input sensitivity','Application and input sensitivity');
    replace(s,'Controlled teaching comparison','Controlled teaching experiment');
  }
  if(n===6)replace(s,'Keep the recognizer fixed','Same small architecture');
  if(n===15)replace(s,'Same ten student views','One global target guides the final answer');
  if(n===16){
    replace(s,'B retains all A guidance','B keeps labels and global guidance');
    replace(s,'10 corresponding view targets','10 extra training connections');
    replace(s,'Teacher targets','Teacher class-score targets');
  }
  if(n===19)recipeMatrix(p,s);
  if(n===30){
    const breakdown=s.shapes.items.find(x=>x.toSnapshot().text?.startsWith('Late blight  4 / 7'));
    if(!breakdown)throw Error('Public-photo class breakdown missing');
    breakdown.position={left:42,top:382,width:665,height:143};breakdown.text.fontSize=26;
    addText(s,'No healthy / background category\nInput rejection is not validated',42,541,665,82,27,C.red);
  }
  if(n===31){
    replace(s,'Benefit requirements were not met','No verified benefit: retain the simpler fixed recipe');
    replace(s,'Extra relative benefit remains uncertain','View-guided recipes exceeded Nested, with uncertain extra relative gain');
  }
  if(n===32){
    replace(s,'Change the input.\nPull apart the answer.\nReturn to the whole study.','Compare one input.\nPull apart the answer.\nKeep a failure visible.');
    replace(s,'Original → crop → branches → complete evidence','Tomato → Flowers → inputs, outputs and evidence');
    replace(s,'Presenter operates actual local inference or explicitly selected saved replay · No training in the demo.','Saved replay or an explicit local run, clearly labelled. No training or disease localisation.');
  }
  if(n===33){
    replace(s,'Measured result','Measured benefit');
    replace(s,'Added view guidance improved Flowers recognition','A better Flowers student, without a teacher at deployment');
    replace(s,'Bounded explanation','Practical tool');
    replace(s,'Regressions and the unresolved pairing explanation remain','Inspect actual inputs and branch outputs, including failures');
    replace(s,'Next evaluation','Next repair');
    replace(s,'Tomato reliability needs stronger independent testing','Tomato: validate healthy/background rejection and independent recognition');
  }
  if(n===34){
    replace(s,'Mean macro recall','Mean Flowers macro recall');
    replace(s,'Next: independent Tomato evaluation','Next: reject unsupported Tomato inputs');
  }
}

const backupAnswers={
  35:'Use this table for exact comparisons. Macro recall averages 102 class recalls. Accuracy weights photos. The four macro contrasts use prespecified 98.75% conditional intervals, adjusted as one four-comparison family. They condition on the fitted models, not all possible future training runs. The full C-A gain is +4.8712 pp. C-D crosses zero, so do not claim equivalence or a demonstrated pairing mechanism.',
  36:'A already uses label learning H and global distillation K. B adds matching-view supervision V. C adds relative changes R. D disrupts only the teacher detail pairing in R, while correctly matched V remains. Temperature is 4 and weights are frozen as shown. Do not describe D as removing all corresponding-view teaching.',
  37:'These are separate exposed-validation studies, not the official test. Qualifying adaptive episodes are measurement events, not correct image predictions. The 20% per-stage and 30 distinct-anchor requirements remain frozen and were missed. Bridge view-guided recipes exceed Nested in that separate comparison, while REL-VM uncertainty includes zero. It does not repair failed adaptive criteria.',
  38:'The feature-transfer primary F-C difference is -0.45751633986928103 pp, with 95% interval [-1.1111111111111112, 0.19607843137254888]. All three seed differences are negative. This follow-up did not establish improvement and was not promoted. Its 1,020 exposed validation images are not the official 6,149-image test population. No selective retry or replacement result is implied.',
  39:'Keep all four Tomato evidence populations separate. The historical cohort is exposed and uses unequal pipelines. Public-photo labels are publisher/community references, not new pathology adjudication. Saved crop truth is unavailable. The twelve-background study changes surroundings around approximate preserved regions; it is not twelve leaf-free negative examples and establishes no validated healthy/background rejection. No pooled field-accuracy claim follows.',
  40:'Distillation, MobileNetV3, DINOv2 and consistent view supervision are prior methods. Our contribution is implementation, controlled recipe comparisons, repeated fits, audited evidence and the inspectable workbench. The controls leave the pairing-specific explanation unresolved. Use the full cited papers in the source records for attribution. Disclose AI assistance under institutional rules and do not present internal AI review as independent scientific or human approval.',
};

function demoNotes(c){
  let elapsed=0;
  const lines=['Member 3. Demo slot: 300 seconds, including spoken commentary and actions.',
    'Presenter cue: '+c.cues[32],
    'Open http://127.0.0.1:64834/presenter/connected-v4.html. Default rehearsal route: explicitly labelled saved replay. No new inference is required. Live inference is an optional explicit action, never replay labelled live.',
    'Budget is not a required wait. Finish early when the investigation is complete. Do not pad with menus, repeated inspections or fabricated progress.'];
  for(const segment of c.demo){
    const start=elapsed;elapsed+=segment.seconds;
    lines.push(`${time(start)}–${time(elapsed)} ${segment.title}\nAction: ${segment.action}\n\nSay:\n${segment.say}\n`);
  }
  lines.push('Recovery: keep the latest completed result visible. A draft remains unscored. Never repeat an uncertain native POST; recover its known ID. If local inference is unavailable, explicitly choose saved replay. Do not promise a healthy/background rejection capability, a live teacher, training, a new benchmark result or per-tile predictions. The current demo remains unchanged while the presentation is refined.');
  return lines.join('\n\n');
}

function note(spec,before,c){
  const sourceAt=(before.notes?.text||'').indexOf('Source:');
  if(sourceAt<0)throw Error('Original source attribution missing: '+spec.number);
  const sources=before.notes.text.slice(sourceAt);
  if(spec.number===32)return demoNotes(c)+'\n\n'+sources;
  if(spec.number>34)return `Question-only backup.\n\nPresenter cue: ${c.titles[spec.number]||spec.title}\n\nAnswer guide:\n${backupAnswers[spec.number]}\n\n${sources}`;
  const script=c.scripts[spec.number]||spec.script;
  return `${spec.speaker}. Narration budget: ${spec.seconds} seconds at 110 words/minute.\n\nPresenter cue: ${c.cues[spec.number]}\n\nSpoken script:\n${script}\n\nPresenter action:\nPoint to the visible elements in the cue order. Advance after the main point; the timing is a rehearsal budget.\n\n${sources}${[4,30,33,34].includes(spec.number)?'\n\nTomato scope: the deployed class map is early_blight / late_blight / leaf_mold (src/leaflab/demo/assets.py). The runtime chooses the maximum of those three scores. Healthy/background/unknown rejection is not validated. A future rejection repair is a proposed next step, not a completed capability.':''}`;
}

export async function applyRefinement({presentation,input}){
  const {config,outline,before}=await readInputs();
  if(presentation.slides.items.length!==40)throw Error('Expected the same forty-slide deck');
  const numbers=input.slides;
  if(!Array.isArray(numbers)||new Set(numbers).size!==numbers.length||numbers.some(n=>!Number.isInteger(n)||n<1||n>40))throw Error('Invalid bounded edit set');
  const work=numbers.map(n=>{
    const s=presentation.slides.getItem(n-1),current=s.toSnapshot();
    if(!isDeepStrictEqual(plain(current),expectedSnapshot(before[n-1])))throw Error('Slide changed since preservation; inspect before retry: '+n);
    return {n,s};
  });
  for(const {n,s} of work){visible(presentation,s,n,config);s.speakerNotes.text=note(outline.slides[n-1],before[n-1],config);}
  return {edited:numbers,slides:40,hidden:presentation.slides.items.filter(s=>s.hidden).length,imagesChanged:0,modelsRun:0};
}

export async function auditRefinement({presentation,input}){
  const rows=presentation.slides.items.map(s=>{
    const snap=s.toSnapshot();
    snap.tables.forEach((t,i)=>{const tb=s.tables.items[i];t.cellsReadback=Array.from({length:t.rows},(_,r)=>Array.from({length:t.cols},(_,c)=>tb.getCell(r,c).value));});
    snap.charts.forEach((c,i)=>{const ch=s.charts.items[i];c.categoriesReadback=ch.categories;c.seriesReadback=ch.series.items.map(x=>({name:x.name,values:x.values,categories:x.categories}));});
    return snap;
  });
  const file=root+'/'+(input?.file||'presentation-refined-saved.json');
  if(!/^presentation-refined-[a-z0-9-]+\.json$/.test(input?.file||'presentation-refined-saved.json'))throw Error('Unexpected audit name');
  await fs.writeFile(file,JSON.stringify(rows,null,2));
  return {file,count:rows.length,hidden:rows.filter(s=>s.hidden).map(s=>s.index+1),
    shapes:rows.reduce((n,s)=>n+s.shapes.length,0),images:rows.reduce((n,s)=>n+s.images.length,0),
    tables:rows.reduce((n,s)=>n+s.tables.length,0),charts:rows.reduce((n,s)=>n+s.charts.length,0)};
}

export async function writeRehearsalGuide(){
  const {config:c,outline}=await readInputs();
  const parts=['# LeafLab presenter guide','The existing editable deck: https://chatgpt.com/space/'+c.page_id,
    'Three presenters. 34 main slides plus six hidden backups. 23-minute budget: 17 minutes slide narration, five minutes operated demo, one minute transitions/buffer. Speaking estimate: 110 words per minute. Actual timing needs human rehearsal.',
    '## Run of show'];
  let elapsed=0,spoken=0;
  const rows=[];
  for(const spec of outline.slides.filter(s=>s.number<35)){
    const start=elapsed,duration=spec.number===32?300:spec.seconds;elapsed+=duration;
    rows.push(`| ${spec.number} | ${time(start)}–${time(elapsed)} | ${spec.speaker} | ${c.titles[spec.number]||spec.title} |`);
    if(spec.number!==32)spoken+=words(c.scripts[spec.number]||spec.script);
  }
  parts.push('| Slide | Content clock* | Speaker | Topic |\n|---|---|---|---|\n'+rows.join('\n'));
  parts.push('*Content clock excludes the one-minute buffer. Reserve 20 seconds around the first handover, 20 around the second, and 20 before/after the demo. Member 1: 7:20 allocation. Member 2: 7:20. Member 3: 8:20 including the demo. Do not manufacture pauses if ready to finish.');
  parts.push(`Slide narration: ${spoken} words, approximately ${(spoken/110).toFixed(2)} minutes. Demo narration: ${c.demo.reduce((n,d)=>n+words(d.say),0)} words; the remaining demo time is for operations, observation and transition, not artificial waiting.`);
  parts.push('## Script and visible memory cues');
  for(const spec of outline.slides.filter(s=>s.number<35)){
    parts.push(`### ${String(spec.number).padStart(2,'0')} ${c.titles[spec.number]||spec.title}\n\n${spec.speaker} · ${spec.number===32?'five-minute demo':spec.seconds+' seconds'}\n\nCue: ${c.cues[spec.number]}\n\n${spec.number===32?demoNotes(c):c.scripts[spec.number]||spec.script}`);
  }
  parts.push('## Backup answers');
  for(const n of [35,36,37,38,39,40])parts.push(`### ${n} ${c.titles[n]||outline.slides[n-1].title}\n\n${backupAnswers[n]}`);
  parts.push('## Before presenting','Replace Member 1/2/3 with your actual names in the editable deck. Rehearse on the presentation laptop and check the real projector. Keep one correction and one regression. Say when results are saved replay. Do not call raw model scores disease certainty, an attention explanation, or a healthy/background check. No new training or demo changes are part of this presentation revision.');
  const file=root+'/LEAFLAB_PRESENTER_GUIDE_20261029.md';
  await fs.writeFile(file,parts.join('\n\n')+'\n');
  return {file,mainWords:spoken,demoWords:c.demo.reduce((n,d)=>n+words(d.say),0),contentSeconds:elapsed,totalWithBufferSeconds:elapsed+60};
}
