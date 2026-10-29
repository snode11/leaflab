/** Only a new workspace entry changes; an explicit saved/live URL stays put. */
export function freshFieldGuideEntry(hash:string){
 return ['', '#', '#/'].includes(hash)||hash.startsWith('#token=')?'#/tomato/guide':hash;
}
