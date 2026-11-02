/* One per-tab/per-origin browser display record, not a scientific result store. */
export class PresenterDisplayStore {
 constructor(storage,{maxBytes=4*1024**2}={}){
  if(!Number.isSafeInteger(maxBytes)||maxBytes<1||maxBytes>4*1024**2)throw new Error('Invalid display storage bound.');
  this.storage=storage;this.maxBytes=maxBytes;this.key='leaflab.presenter-display.v1';this.blocked=false;
 }
 save(session,view){
  try{
   if(this.blocked)throw new Error('Unresolved stored snapshot.');
   const text=JSON.stringify(session.exportDisplay(view));
   if(new TextEncoder().encode(text).length>this.maxBytes)throw new Error('Display snapshot exceeds its bound.');
   this.storage.setItem(this.key,text);if(this.storage.getItem(this.key)!==text)throw new Error('Display write was not confirmed.');
  }catch{throw new Error('Cannot preserve this native display session. Keep this page and export its source/results before leaving; no work was discarded.');}
 }
 async restore(session,options){
  try{
   const raw=this.storage.getItem(this.key);if(raw===null)return null;
   if(typeof raw!=='string'||new TextEncoder().encode(raw).length>this.maxBytes)throw new Error('Invalid stored size.');
   return await session.restoreDisplay(JSON.parse(raw),options);
  }catch{this.blocked=true;throw new Error('The retained native display snapshot is corrupt or could not be restored. Keep/export it; it has not been deleted or replaced.');}
 }
}
