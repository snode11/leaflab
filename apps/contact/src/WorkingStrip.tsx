import type {WorkingObject} from './types';
import {Arrow} from './components';

export function workingObjectIsCurrent(object:WorkingObject|undefined,path:string) {
  return object?.returnTo===path;
}
export function tomatoCompareWorking(path:string,hasSpecimen:boolean):WorkingObject|undefined {
  if(path.split('?')[0]!=='/tomato/live'||hasSpecimen)return;
  return {id:'page:/tomato/live',title:'Tomato · Recorded comparison',origin:'saved',task:'tomato',population:'One historical photograph · saved pipeline judgments',selection:'E02 / T013',returnTo:path};
}
export function WorkingStrip({object,thumbnails=[],actionLabel,onAction,disabled=false}:{
  object?:WorkingObject;thumbnails?:Array<{src:string;label:string}>;actionLabel:string;onAction:()=>void;disabled?:boolean;
}) {
  // A statistical/schematic record never borrows a live specimen photograph.
  const liveImage=object?.origin==='live'&&/^(?:job:[a-f0-9]{32}|input:[a-f0-9]{64})$/.test(object.id);
  const thumbnail=liveImage?thumbnails[0]:undefined;
  const origin=object?.origin==='saved'?'Saved evidence':object?.origin==='schematic'?'Schematic':'Live context';
  return <footer className="working-strip" aria-label="Current working object" data-working-id={object?.id}>
    {thumbnail?<img className="working-thumbnail" src={thumbnail.src} alt={thumbnail.label}/>:<span className="working-document" aria-hidden="true">{object?.origin==='schematic'?'△':'▱'}</span>}
    <div className="working-description">
      <strong>{object?.title||'Choose an instrument'}{object?.selection&&<span> · {object.selection}</span>}</strong>
      <span className="working-scope">{object?origin+' · '+object.task+' · '+object.population:'No source-bound working object selected.'}</span>
    </div>
    <button id="working-context-action" onClick={onAction} disabled={disabled}>{actionLabel} <Arrow/></button>
  </footer>;
}
