import {researchView} from './research-view.mjs';
const SOURCES=['plantcity','plantseg','imtiaz'];
const SECTIONS=['comparison','timing','studies'];
const DOCUMENTS={
  'core-narrative':{cap:32*1024,mime:'text/plain; charset=utf-8',filename:'leaf-core-comparison.md'},
  'second-opinion-narrative':{cap:32*1024,mime:'text/plain; charset=utf-8',filename:'second-opinion-readout.md'},
  'second-opinion-all-arms':{cap:256*1024,mime:'text/csv; charset=utf-8',filename:'second-opinion-all-arms.csv'}
};
function saveDocument(bytes,mime,filename){
  const url=URL.createObjectURL(new Blob([bytes],{type:mime}));
  const a=document.createElement('a');a.href=url;a.download=filename;
  document.body.append(a);a.click();a.remove();
  // Keep the bounded blob alive while the browser dispatches the download.
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export async function downloadResearchDocument(id,fetcher=fetch,save=saveDocument){
  if(!Object.hasOwn(DOCUMENTS,id))throw Error('Unknown evidence document.');
  const entry=DOCUMENTS[id];
  const response=await fetcher('/api/research/documents/'+id,
    {method:'GET',credentials:'same-origin'});
  const length=response.headers.get('Content-Length');
  if(!response.ok||!length||!/^[1-9][0-9]*$/.test(length)||
    Number(length)>entry.cap||response.headers.get('Content-Type')!==entry.mime)
    throw Error('Evidence document unavailable.');
  const bytes=new Uint8Array(await response.arrayBuffer());
  if(bytes.length!==Number(length)||bytes.length>entry.cap)
    throw Error('Evidence document unavailable.');
  save(bytes,entry.mime,entry.filename);
}
export function createResearch({api,main,notice,isActive=()=>true,navigate=()=>{},download=downloadResearchDocument}){
  const state={snapshot:null,sourceId:'plantcity',section:'comparison',
    loading:false,error:'',downloading:''};
  let epoch=0,documentPending=false;
  function render(){
    if(!isActive())return;
    const focus=main.querySelector(':focus'),action=focus?.dataset?.researchAction,
      id=focus?.dataset?.id;
    main.innerHTML=researchView(state);
    if(action)Array.from(main.querySelectorAll('[data-research-action]'))
      .find(node=>node.dataset.researchAction===action&&node.dataset.id===id)
      ?.focus({preventScroll:true});
  }
  async function enter(){
    const stamp=++epoch;state.snapshot=null;state.error='';state.loading=true;render();
    try{
      const value=await api('/api/research/snapshot');
      if(stamp===epoch)state.snapshot=value;
    }catch{
      if(stamp===epoch){state.error='Research evidence unavailable. Saved reports remain accessible.';
        notice(state.error,true);}
    }finally{if(stamp===epoch){state.loading=false;render();}}
  }
  function leave(){epoch++;state.loading=false;}
  function setSource(id){
    if(!SOURCES.includes(id))throw Error('Unknown research source.');
    state.sourceId=id;render();
  }
  function setSection(id){
    if(!SECTIONS.includes(id))throw Error('Unknown research section.');
    state.section=id;render();
  }
  async function downloadDocument(id){
    if(!Object.hasOwn(DOCUMENTS,id))throw Error('Unknown evidence document.');
    if(documentPending)return;
    const stamp=epoch;documentPending=true;state.downloading=id;render();
    try{await download(id);}catch{
      if(stamp===epoch&&isActive())notice('Evidence document unavailable. Research numbers and saved reports are unchanged.',true);
    }finally{documentPending=false;state.downloading='';if(stamp===epoch)render();}
  }
  main.addEventListener('click',event=>{
    const node=event.target.closest('[data-research-action]');
    if(!node||node.disabled||!isActive())return;
    const action=node.dataset.researchAction,id=node.dataset.id;
    if(action==='source')setSource(id);
    if(action==='section')setSection(id);
    if(action==='refresh')enter();
    if(action==='document')downloadDocument(id)
      .catch(()=>notice('Evidence document unavailable.',true));
    if(action==='inspector')Promise.resolve(navigate('inspector'))
      .catch(()=>notice('Inspector unavailable. Saved reports remain accessible.',true));
  });
  return {state,render,enter,leave,setSource,setSection,downloadDocument};
}
