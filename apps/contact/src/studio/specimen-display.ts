import type {LiveSession,PreparedImage} from '../live';

export type SpecimenDisplay={fit:boolean;zoom:number};

// Display metadata only. Weak keys neither keep an evicted original alive nor
// collect a second image/history store; the admitted session owns those bytes.
export class SpecimenDisplayMemory {
 private images=new WeakMap<PreparedImage,SpecimenDisplay>();
 get(image?:PreparedImage):SpecimenDisplay {
  return {...(image&&this.images.get(image)||{fit:true,zoom:1})};
 }
 set(image:PreparedImage,patch:Partial<SpecimenDisplay>){
  if(!Object.entries(patch).every(([key,value])=>key==='fit'?typeof value==='boolean':key==='zoom'&&typeof value==='number'&&Number.isFinite(value)&&value>=.5&&value<=4))throw Error('Invalid specimen display state.');
  this.images.set(image,{...this.get(image),...patch});
 }
}
const sessions=new WeakMap<LiveSession,SpecimenDisplayMemory>();
export function specimenDisplay(session:LiveSession):SpecimenDisplayMemory {
 let memory=sessions.get(session);
 if(!memory){memory=new SpecimenDisplayMemory();sessions.set(session,memory);}
 return memory;
}
