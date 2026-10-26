// Presentation-only sorting and row highlighting. Never edits source objects,
// exported populations, prediction values, or server records.
const collator=new Intl.Collator('en',{numeric:true,sensitivity:'base'});
function key(value){
 const text=String(value??'').trim().replaceAll('−','-');
 if(!text||/^(?:not (?:recorded|supplied|retained|available)|unavailable|n\/a|—)$/i.test(text))return {missing:true};
 const ratio=text.replaceAll(',','').match(/^(\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)$/);
 if(ratio)return Number(ratio[2])===0?{missing:true}:{number:Number(ratio[1])/Number(ratio[2]),text};
 const match=text.replaceAll(',','').match(/^([+-]?\d+(?:\.\d+)?)(?:\s*(?:%|pp|ms|seconds|s))?$/);
 return match?{number:Number(match[1]),text}:{text};
}
export function sortDisplayRows(rows,column,direction='ascending'){
 const sign=direction==='descending'?-1:1;
 return rows.map((row,index)=>({row,index,k:key(row.values[column])})).sort((a,b)=>{
  if(a.k.missing||b.k.missing)return a.k.missing===b.k.missing?a.index-b.index:a.k.missing?1:-1;
  const difference=a.k.number!==undefined&&b.k.number!==undefined?a.k.number-b.k.number:collator.compare(a.k.text,b.k.text);
  return difference*sign||a.index-b.index;
 }).map(item=>item.row);
}
export function sortDisplayedTable(table,column){
 const headers=[...table.tHead.rows[0].cells],header=headers[column],body=table.tBodies[0];if(!header||!body)return;
 const direction=header.getAttribute('aria-sort')==='ascending'?'descending':'ascending';
 const rows=[...body.rows].map(node=>({node,values:[...node.cells].map(cell=>cell.dataset?.sortValue??cell.textContent)}));
 body.append(...sortDisplayRows(rows,column,direction).map(item=>item.node));
 headers.forEach(cell=>cell.setAttribute('aria-sort',cell===header?direction:'none'));
 const status=table.querySelector('[data-table-sort-status]');if(status)status.textContent='Sorted '+direction+'. Display order only; downloads retain the full source order.';
}
export function bindDashboardTables(root){
 function prepare(){
  for(const table of root.querySelectorAll('table')){
   if(table.dataset.dashboardEnhanced||table.closest('.viz-interactive')||!table.tHead?.rows[0]||!table.tBodies[0])continue;
   table.dataset.dashboardEnhanced='true';table.classList.add('interactive-table');
   const document=table.ownerDocument;
   [...table.tHead.rows[0].cells].forEach((cell,index)=>{
    if(cell.colSpan>1||cell.querySelector('button,a,input'))return;
    const button=document.createElement('button');button.type='button';button.dataset.tableSort=String(index);button.className='table-sort-trigger';
    button.textContent=cell.textContent.trim();button.setAttribute('aria-label','Sort by '+button.textContent);cell.textContent='';cell.append(button);cell.setAttribute('aria-sort','none');
   });
   for(const row of table.tBodies[0].rows){
    row.dataset.dashboardRow='';row.tabIndex=0;row.setAttribute('aria-selected','false');
    for(const cell of row.cells){
     const match=cell.textContent.trim().match(/^(\d+(?:\.\d+)?)%$/);
     if(match&&Number(match[1])<=100){
      cell.classList.add('cell-percent');const meter=document.createElement('meter');meter.min=0;meter.max=100;meter.value=Number(match[1]);meter.setAttribute('aria-hidden','true');cell.append(meter);
     }else if(/^[-+\d.,]+(?:\s*pp)?$/.test(cell.textContent.trim()))cell.classList.add('cell-number');
    }
   }
   const caption=table.caption;
   if(caption){const status=document.createElement('span');status.dataset.tableSortStatus='';status.className='sr-only';status.setAttribute('role','status');status.setAttribute('aria-live','polite');caption.append(status);}
  }
 }
 function highlight(row){const selected=row.classList.toggle('is-selected');row.setAttribute('aria-selected',String(selected));}
 root.addEventListener('click',event=>{
  const sort=event.target.closest('[data-table-sort]');if(sort){sortDisplayedTable(sort.closest('table'),Number(sort.dataset.tableSort));return;}
  if(event.target.closest('a,button,input,select,summary'))return;
  const row=event.target.closest('tr[data-dashboard-row]');if(row)highlight(row);
 });
 root.addEventListener('keydown',event=>{
  if(!['Enter',' '].includes(event.key)||event.target.closest('a,button,input,select,summary'))return;
  const row=event.target.closest('tr[data-dashboard-row]');if(row){event.preventDefault();highlight(row);}
 });
 prepare();
 const observer=typeof MutationObserver==='function'?new MutationObserver(prepare):null;
 observer?.observe(root,{childList:true,subtree:true});
 return ()=>observer?.disconnect();
}
