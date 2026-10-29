/* Navigation and presenter handoff only. These functions cannot run a model. */
export function renderJourneyTabs({task='tomato',branchOpen=false,canPullApart=false}={}){
  const current=task==='tomato'?'tomato':branchOpen?'branches':'flowers';
  return [{key:'tomato',label:'Tomato',number:'01',action:'task',value:'tomato'},
    {key:'flowers',label:'Flowers',number:'02',action:'task',value:'flowers'},
    {key:'branches',label:'Pull apart',number:'03',action:'ten-view',value:''}].map(step=>{
      const locked=step.key==='branches'&&!canPullApart,active=step.key===current;
      return `<button class="task-tab journey-tab" role="tab" data-journey-step="${step.key}" aria-selected="${active}" tabindex="${active?0:-1}" aria-controls="workspace" ${locked?'disabled title="Compare a Flowers photograph first"':''} ${step.key!=='branches'?`data-task="${step.key}"`:''} data-action="${step.action}" data-value="${step.value}" data-focus="tab-${step.key}"><span class="journey-number" aria-hidden="true">${step.number}</span>${step.label}</button>`;
    }).join('');
}

export function nextJourneyStep(current,key,canPullApart=false){
  const steps=canPullApart?['tomato','flowers','branches']:['tomato','flowers'];
  const index=Math.max(0,steps.indexOf(current));
  if(key==='Home')return steps[0];
  if(key==='End')return steps.at(-1);
  return steps[(index+(key==='ArrowLeft'?-1:1)+steps.length)%steps.length];
}

export function shouldFocusBranchEntry(pending,activeId,drawerOpen){
  return Boolean(pending&&activeId==='workspace'&&!drawerOpen);
}

export function branchReceiptTitle(context){
  if(context.loading)return 'Reading the saved branch receipt';
  if(context.unavailableKind==='missing-receipt')return 'Branch receipt not included';
  if(context.unavailableKind==='read-failed')return 'Saved branch receipt could not be opened';
  return 'No branch receipt available';
}

export function renderJourneyHandoff({task,completed=false,replay=false}={}){
  if(task!=='tomato'||!completed)return '';
  return `<aside class="journey-handoff" aria-label="Continue the connected experiment"><div><span class="eyebrow">Next experiment · Flowers</span><h3>From the view to the lesson.</h3><p>Tomato: different input, one frozen model.<br>Flowers: the same photograph, two differently taught students.</p></div><button type="button" class="primary purple journey-next" data-action="journey-flowers" data-focus="journey-flowers"><span>Continue to Flowers<small>${replay?'Saved replay · no model run':'Local controls · explicit Compare'}</small></span><span aria-hidden="true">→</span></button></aside>`;
}
