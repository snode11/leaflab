import {playgroundReady} from './app.mjs';
await import('./studio.mjs');
const base=await playgroundReady;
if(base){
 const context=()=>{const selected=base.current(),source=base.data.flowers.cases.find(c=>c.id===selected.caseId);return {task:'flowers',caseId:source?.id,title:`Photograph ${source?.imageId} · Flowers`,imageURL:source?.image.url?.startsWith('/')?source.image.url:'/presenter/'+source?.image.url,sourceHash:source?.image.sha256,locked:document.querySelector('#app')?.dataset.ready!=='true'};};
 Object.defineProperty(window,'LEAFLAB_DEMO_MIXER',{value:Object.freeze({getContext:context,async open({scene,caseId,sourceHash}){
  if(scene!=='mixer'||!['flowers-74','flowers-4'].includes(caseId))throw new Error('No matching retained branch receipt.');
  if(sourceHash&&base.data.flowers.cases.find(c=>c.id===caseId)?.image.sha256!==sourceHash)throw new Error('The carried source photograph hash does not match.');
  if(context().locked)throw new Error('This branch photograph is still opening.');
  if(base.current().caseId!==caseId){document.querySelectorAll('dialog[open]').forEach(dialog=>dialog.close());await base.selectCase(caseId);}
  if(context().locked)throw new Error('The exact branch receipt is unavailable.');return context();
 }})});
 if(window.top===window){const {installNativeNavigation}=await import('./demo.mjs');await installNativeNavigation({engine:'mixer',bridge:window.LEAFLAB_DEMO_MIXER});}
}
