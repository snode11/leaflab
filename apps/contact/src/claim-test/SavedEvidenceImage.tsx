import {useState} from 'react';

type ImageProps={src:string;alt:string;identity:string};
/** Move only an activated Retry's own focus, before that button disappears.
 * Existing instrument controls remain the owners; no selection or async focus. */
export function focusBeforeExactImageRetry(button:HTMLButtonElement){
 if(button.ownerDocument.activeElement!==button)return;
 const inspector=button.closest('.model-input-instrument'),crop=inspector?null:button.closest('.saved-crop-instrument');
 const control=inspector
  ?inspector.querySelector<HTMLElement>('.mii-contact-sheet button[aria-pressed="true"]')??inspector.querySelector<HTMLElement>('[data-capture-trace]')??inspector.querySelector<HTMLElement>('.mii-heading')
  :crop?.querySelector<HTMLElement>('[data-crop-trace]')??crop?.querySelector<HTMLElement>('.saved-region-controls>button[aria-pressed="true"]')??crop?.querySelector<HTMLElement>('.saved-crop-heading');
 control?.focus({preventScroll:true});
}
/** Pure recovery frame; retry never changes the URL, bytes or saved identity. */
export function SavedEvidenceImageFrame({src,alt,identity,failed,onFail,onRetry,showRetry=true}:ImageProps&{failed:boolean;onFail:()=>void;onRetry:()=>void;showRetry?:boolean}){
 if(failed&&!showRetry)return <span className="saved-image-placeholder" role="status" title={identity}>Exact image unavailable.<code className="sr-only">{identity}</code></span>;
 return failed?<div className="saved-image-missing" role="status"><p>This exact image is unavailable. No substitute. Saved facts remain accessible.</p><code>{identity}</code><button type="button" onClick={event=>{focusBeforeExactImageRetry(event.currentTarget);onRetry();}}>Retry this exact image</button></div>:<img src={src} alt={alt} onError={onFail}/>;
}
export function SavedEvidenceImage(props:ImageProps){
 const [failure,setFailure]=useState<ImageProps>();
 return <SavedEvidenceImageFrame {...props} failed={failure?.src===props.src&&failure?.identity===props.identity} onFail={()=>setFailure(props)} onRetry={()=>setFailure(undefined)}/>;
}
