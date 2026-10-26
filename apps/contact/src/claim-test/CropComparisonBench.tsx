import type {SavedTrialCase,SavedTrialAttempt,SavedComparisonId} from './saved-trials';
import {SavedEvidenceImage as RetainedImage} from './SavedEvidenceImage';
import {useResultPresentation} from '../result-effects/context';
import {useRecordedCropFlight} from './crop-correspondence';

type SelectionProps={caseData:SavedTrialCase;comparison:SavedComparisonId;onChoose:(id:SavedComparisonId)=>void};
type Props=SelectionProps&{selected:SavedTrialAttempt;revealed:boolean};
const names:Record<SavedComparisonId,string>={crop:'Selected crop','earlier-crop':'Earlier crop','identity-control':'Full-frame control'};
const shortNames:Record<SavedComparisonId,string>={crop:'Crop','earlier-crop':'Earlier','identity-control':'Control'};
const unavailable='This exact recorded region is unavailable. No substitute image or response is shown.';

/** Hit targets are the retained rectangles, never a user-drawn inference request. */
function recordedRegions(caseData:SavedTrialCase){
 const choices=caseData.comparisons.map(choice=>({choice,attempt:caseData.attempts.find(a=>a.command===choice.command&&a.role===choice.id)}));
 if(choices.some(({attempt})=>!attempt?.region||attempt.baselineCommand!==caseData.baselineCommand))return undefined;
 return choices.map(({choice,attempt})=>({id:choice.id,attempt:attempt!,bounds:attempt!.region!})).sort((a,b)=>{
  const area=(r:typeof a)=>(r.bounds[2]-r.bounds[0])*(r.bounds[3]-r.bounds[1]);
  return area(b)-area(a); // Small rectangles stay clickable above the full-frame control.
 });
}

export function RecordedRegionControls({caseData,comparison,onChoose}:SelectionProps){
 const choices=recordedRegions(caseData);
 return <div className="saved-region-controls" role="group" aria-label="Select a recorded region directly on the photograph">{choices?.map(({id,attempt,bounds:[x,y,right,bottom]})=>
  <button key={attempt.command} type="button" data-recorded-region={id} data-recorded-command={attempt.command}
   aria-label={names[id]+', recorded bounds ['+attempt.region!.join(', ')+']'} aria-pressed={comparison===id}
   style={{left:x/caseData.original.width*100+'%',top:y/caseData.original.height*100+'%',width:(right-x)/caseData.original.width*100+'%',height:(bottom-y)/caseData.original.height*100+'%'}}
   onClick={()=>onChoose(id)}><span aria-hidden="true">{shortNames[id]}{comparison===id?' ✓':''}</span></button>
 )}</div>;
}

/** A presentation over admitted saved evidence; neither coordinates nor outputs are generated here. */
export function CropComparisonBench({caseData,comparison,selected,revealed,onChoose}:Props){
 const match=recordedRegions(caseData)?.find(c=>c.id===comparison),input=selected.result.input;
 const {store,state}=useResultPresentation(),binding='saved-crop:'+caseData.original.sha256+':'+selected.command+':'+input.sha256,replay=state.replays[binding]||0;
 const flight=useRecordedCropFlight(selected.result,caseData.original.sha256,revealed,replay);
 if(!match||match.attempt!==selected||selected.result.request_id!==selected.command)return <p role="status">{unavailable}</p>;
 const bounds=match.bounds;
 function choose(id:SavedComparisonId){
  const next=recordedRegions(caseData)?.find(choice=>choice.id===id)?.attempt;
  if(revealed&&next){flight.prepare(next.result,'select');store.replay('saved-crop:'+caseData.original.sha256+':'+next.command+':'+next.result.input.sha256);}
  onChoose(id);
 }
 return <section ref={flight.ref} className="saved-crop-instrument" data-polish-instrument="trace" aria-label="Recorded crop comparison bench">
  <div className="saved-crop-heading" tabIndex={-1}><p className="eyebrow">Instrument 01 / Crop comparison</p><span>Saved regions only</span></div>
  <figure className="saved-original">
   <div className="saved-crop-stage-label"><strong>01 / Original photograph</strong><span>{caseData.original.width} × {caseData.original.height}</span></div>
   <div className="saved-original-plane" style={{aspectRatio:caseData.original.width+'/'+caseData.original.height}}>
    <RetainedImage key={caseData.original.sha256} src={caseData.original.image_url} alt={caseData.id+' / '+caseData.alias+' original photograph'} identity={caseData.original.sha256}/>
    <svg viewBox={'0 0 '+caseData.original.width+' '+caseData.original.height} aria-hidden="true"><rect x={bounds[0]} y={bounds[1]} width={bounds[2]-bounds[0]} height={bounds[3]-bounds[1]}/></svg>
    <RecordedRegionControls caseData={caseData} comparison={comparison} onChoose={choose}/>
   </div>
   <figcaption><strong>{caseData.id+' / '+caseData.alias}</strong><span>Recorded bounds [{bounds.join(', ')}] · geometry, not lesion annotation.</span></figcaption>
  </figure>
  <p className="saved-region-hint">Select a marked region on the photo or use the comparison buttons above. Tab to a region; Enter or Space selects it. No drawing or new inference.</p>
  {revealed?<div className="saved-crop-correspondence" data-crop-correspondence data-crop-source-bounds={bounds.join(',')} data-saved-input={selected.result.request_id}>
   <figure className="saved-crop-returned">
    <div className="saved-crop-stage-label"><strong>02 / Returned input</strong><span>{input.width} × {input.height}</span></div>
    <div className="saved-crop-mount"><RetainedImage key={selected.command+':'+input.sha256} src={'data:'+input.mime+';base64,'+input.data_base64} alt="Actual returned selected input; retained bytes" identity={input.sha256}/></div>
    <figcaption>Not a redraw of the original. Display sizes differ; bounds and pixels are exact.</figcaption>
   </figure>
   <div className="saved-crop-link"><svg viewBox="0 0 80 32" preserveAspectRatio="none" aria-hidden="true"><path d="M0 16H74M65 7L74 16L65 25" pathLength="1" data-score-connector="crop-to-saved-answer"/></svg><p><strong>{names[comparison]}</strong></p><button type="button" data-crop-trace onClick={()=>{flight.prepare();store.replay(binding);}}>Trace these pixels</button></div>
  </div>:<div className="saved-crop-locked"><span aria-hidden="true">02 → 03</span><p>The returned input and its saved answer appear together after reveal.</p></div>}
 </section>;
}
