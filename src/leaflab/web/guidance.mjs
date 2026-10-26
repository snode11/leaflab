import {guidanceView,demoRows} from './guidance-view.mjs';
export function createGuidance({api,main,notice,isActive=()=>true,navigate=()=>{}}){
 const state={items:[],total:0,offset:0,query:'',disagreement:false,item:null,references:[],loading:false,error:'',saving:false,report:null,demoIndex:0,demoFilter:'all',demoSource:''};
 let epoch=0;
 function render(){if(isActive())main.innerHTML=guidanceView(state);}
 async function loadDemo(){
  const stamp=epoch;
  try{
   const value=await api('/api/guidance/report');if(stamp!==epoch)return;
   state.report=value.status==='available'?value.report:null;state.demoIndex=0;
   if(!state.report)notice('No trained development run has been admitted.');
  }catch(error){if(stamp===epoch){state.report=null;notice('Saved guided results unavailable: '+error.message,true);}}
  render();
 }
 async function enter(){
  const stamp=++epoch;state.loading=true;state.error='';render();
  try{
   const query=new URLSearchParams({offset:String(state.offset),limit:'12',q:state.query});
   if(state.disagreement)query.set('disagreement','1');
   const page=await api('/api/evidence/collection?'+query);
   if(stamp!==epoch)return;
   state.items=page.items||[];state.total=page.total||0;
   if(state.item&&!state.items.some(x=>x.id===state.item.id)){state.item=null;state.references=[];}
  }catch(error){if(stamp===epoch)state.error=error.message;}
  finally{if(stamp===epoch){state.loading=false;render();}}
 }
 async function open(id){
  const stamp=++epoch;state.loading=true;state.error='';state.item=null;state.references=[];render();
  try{
   const [item,refs]=await Promise.all([api('/api/evidence/items/'+encodeURIComponent(id)),
    api('/api/evidence/items/'+encodeURIComponent(id)+'/references').catch(()=>({cards:[]}))]);
   if(stamp!==epoch)return;
   state.item=item;state.references=refs.cards||[];
  }catch(error){if(stamp===epoch)state.error=error.message;}
  finally{if(stamp===epoch){state.loading=false;render();}}
 }
 async function saveNote(text){
  if(!state.item||state.saving||typeof text!=='string'||!text.trim()||text.length>8192)throw Error('Enter a bounded review note.');
  const id=state.item.id,stamp=epoch;state.saving=true;render();
  try{
   await api('/api/evidence/notes',{method:'POST',body:{item_id:id,note:text.trim()}});
   if(stamp===epoch){await open(id);notice('Review note saved. Model outputs are unchanged.');}
  }finally{state.saving=false;if(stamp===epoch||state.item?.id===id)render();}
 }
 main.addEventListener('click',event=>{
  if(!isActive())return;const button=event.target.closest('[data-guidance]');if(!button)return;
  const action=button.dataset.guidance;
  const work=async()=>{
   if(action==='open')await open(button.dataset.id);
   if(action==='demo')await loadDemo();
   if(action==='demoPrevious'||action==='demoNext'){
    state.demoIndex=Math.max(0,Math.min((demoRows(state).length||1)-1,state.demoIndex+(action==='demoNext'?1:-1)));render();
   }
   if(action==='refresh')await enter();
   if(action==='previous'||action==='next'){state.offset=Math.max(0,state.offset+(action==='next'?12:-12));await enter();}
   if(action==='compare')await navigate('testbench');
   if(action==='investigate')await navigate('investigate',state.item?.id);
  };work().catch(error=>notice(error.message,true));
 });
 main.addEventListener('submit',event=>{
  if(!isActive()||!['guidance-search','guidance-note','guidance-demo-filter','guidance-demo-coverage'].includes(event.target.id))return;
  event.preventDefault();const data=new FormData(event.target);
  if(event.target.id==='guidance-demo-coverage'){
   const value=Number(data.get('coverage'));
   if(!Number.isInteger(value)||value<1||value>100){notice('Enter coverage from 1 to 100%.',true);return;}
   state.demoCoverage=value;render();return;
  }
  if(event.target.id==='guidance-demo-filter'){
   state.demoFilter=['all','errors','review','missed'].includes(data.get('kind'))?data.get('kind'):'all';
   state.demoSource=String(data.get('source')||'');state.demoIndex=0;render();return;
  }
  if(event.target.id==='guidance-note'){saveNote(data.get('note')).catch(error=>notice(error.message,true));return;}
  state.query=String(data.get('q')||'');state.disagreement=data.get('disagreement')==='on';state.offset=0;
  enter().catch(error=>notice(error.message,true));
 });
 return {state,render,enter,open,saveNote,loadDemo,leave(){epoch++;state.loading=false;}};
}
