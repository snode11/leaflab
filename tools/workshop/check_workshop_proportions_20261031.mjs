// Run only through ego-browser nodejs in the already owned sizing task45.
// This is read-only UI QA: it cannot submit model jobs.
const task=await taskSpace(45),page=task.page('p1');
const reports=[];
try {
for(const [width,height] of [[1294,853],[1440,900],[1600,1000],[1920,1080]]){
 await page.cdp('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
 const report=await page.evaluate(async()=>{
  const frame=document.querySelector('#demo-lab'),w=frame.contentWindow,d=w.document;
  if(!w.__proportionQA||w.__proportionQA.guardRestored){
   const previous=w.__proportionQA,original=w.fetch,nonGet=previous?.nonGet||[];
   w.__proportionQA={...previous,original,nonGet,guardRestored:false};
   w.fetch=function(input,options){const method=String(options?.method||input?.method||'GET').toUpperCase();if(method!=='GET'){nonGet.push({method,path:String(input)});return Promise.reject(Error('Sizing QA cannot run models'));}return original.apply(this,arguments);};
  }
  const box=node=>{const r=node?.getBoundingClientRect();return r?{x:r.x,y:r.y,width:r.width,height:r.height,bottom:r.bottom,right:r.right}:null;};
  const checks=[],tools=[];
  const check=(name,passed,actual)=>checks.push({name,passed,actual});
  for(const tool of ['bench','paint','duel','scan','zoom','tiles','reel']){
   await w.LEAFLAB_DEMO_LAB.open({scene:'lab',caseId:'flowers-74',tool});
   await d.fonts.ready;await new Promise(r=>w.requestAnimationFrame(()=>w.requestAnimationFrame(r)));
   const modal=d.querySelector('dialog[open]'),body=modal?.querySelector('.xlab-body')||d.querySelector('main');
   if(body)body.scrollTop=0;if(modal)modal.scrollTop=0;
   const b=box(body),m=box(modal),title=modal?.querySelector('h2'),control=modal?.querySelector('.lab-navigation button')||d.querySelector('#test');
   const selectors={bench:'#photo-wrap',paint:'.paint-image-well',duel:'.xlab-duel-preview',scan:'.xlab-map',zoom:'.xlab-focal-plane',tiles:'#tile-grid',reel:'.reel-image-well'};
   const photos=[...d.querySelectorAll(selectors[tool])].filter(n=>n.getBoundingClientRect().width>0).map(box);
   const bounds=modal&&!modal.classList.contains('experiment-lab')?m:b;
   check(tool+':no horizontal overflow',d.documentElement.scrollWidth<=w.innerWidth+1,[d.documentElement.scrollWidth,w.innerWidth]);
   if(m){
    check(tool+':bounded dialog width',m.width<=1441,m.width);
    const size=parseFloat(w.getComputedStyle(title).fontSize);
    check(tool+':consistent readable heading',size>=32&&size<=40,size);
   }
   check(tool+':readable control',parseFloat(w.getComputedStyle(control).fontSize)>=15,w.getComputedStyle(control).fontSize);
   check(tool+':usable control target',box(control).height>=43.5,box(control).height);
   check(tool+':principal photos visible at opening',photos.length>0&&photos.every(p=>p.y>=bounds.y-1&&p.bottom<=bounds.bottom+1),{photos,bounds});
   check(tool+':usable photo height',photos.length>0&&photos.every(p=>p.height>=170),photos.map(p=>p.height));
   if(tool==='bench'||tool==='paint'){
    const scores=[...d.querySelectorAll(tool==='bench'?'.answer .number':'.paint-answer-top strong')].filter(n=>n.getBoundingClientRect().width>0).map(box);
    if(scores.length)check(tool+':both measured scores visible',scores.length===2&&scores.every(p=>p.bottom<=bounds.bottom+1),scores);
   }
   if(tool==='bench')check('bench:explicit test action visible',box(d.querySelector('#test')).bottom<=b.bottom+1,box(d.querySelector('#test')));
   tools.push({tool,modal:m,body:b,heading:title?parseFloat(w.getComputedStyle(title).fontSize):null,photos});
  }
  const state=await(await w.fetch('/workshop/state')).json();
  check('no model requests',w.__proportionQA.nonGet.length===0,w.__proportionQA.nonGet);
  check('native allowance unchanged',state.used===60&&state.remaining===4&&state.rows.every(r=>r.status==='completed'),[state.used,state.remaining]);
  const result={viewport:[innerWidth,innerHeight],child:[w.innerWidth,w.innerHeight],checks,tools};
  (w.__proportionQA.reports??=[]).push(result);return result;
 });
 reports.push(report);
}
const failed=reports.flatMap(r=>r.checks.filter(c=>!c.passed).map(c=>({viewport:r.viewport,...c})));
console.log(JSON.stringify({checks:reports.reduce((n,r)=>n+r.checks.length,0),failed},null,2));
if(failed.length)throw Error(`${failed.length} actual layout checks failed`);
} finally {
 try {
  await page.evaluate(()=>{const w=document.querySelector('#demo-lab')?.contentWindow;if(w?.__proportionQA){w.fetch=w.__proportionQA.original;w.__proportionQA.guardRestored=true;}});
 } finally {
  await page.cdp('Emulation.clearDeviceMetricsOverride',{});
 }
}
