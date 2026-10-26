import type {TomatoExperimentSession} from '../experiment-studio/session';
import type {HeldCropInspection,QuestionHold} from '../demo-experience/state';
import type {ResultPresentationStore} from './presentation';
type CropSession=Pick<TomatoExperimentSession,'getSnapshot'|'selectAttempt'>;
/** Keep references, not an old scientific snapshot or source bytes. */
export function captureCropQuestionSelection(session:CropSession,path:string,presentation:ResultPresentationStore):Pick<QuestionHold,'crop'>{
 if(path.split('?')[0]!=='/tomato/challenge')return {};
 const snapshot=session.getSnapshot(),source=snapshot.source;
 const attempt=snapshot.attempts.find(a=>a.command===snapshot.viewedCommand&&a.phase==='completed'&&a.result&&a.source.imageId===source?.imageId&&a.source.sha256===source.sha256);
 if(!attempt?.result)return {};
 const display=presentation.getSnapshot();
 const crop:HeldCropInspection={command:attempt.command,imageId:attempt.source.imageId,sha256:attempt.source.sha256,inputSha256:attempt.result.input.sha256,modelId:attempt.result.demo_result.model.id,viewIndex:display.inputs[attempt.command]??0,classIndex:display.classes['tomato-score:'+attempt.command],referenceRevealed:display.reveals[attempt.source.imageId+':'+attempt.source.sha256]===true};
 return {crop};
}
/** Rejoin chooses only a still-admitted exact result. New completions stay intact. */
export function restoreCropQuestionSelection(session:CropSession,hold:Pick<QuestionHold,'crop'>,presentation:ResultPresentationStore){
 const saved=hold.crop;if(!saved)return true;
 const a=session.getSnapshot().attempts.find(a=>a.command===saved.command&&a.phase==='completed'&&a.source.imageId===saved.imageId&&a.source.sha256===saved.sha256&&a.result?.input.sha256===saved.inputSha256&&a.result.demo_result.model.id===saved.modelId);
 if(!a?.result||!Number.isInteger(saved.viewIndex)||saved.viewIndex<0||saved.viewIndex>=a.result.demo_result.views.length||saved.viewIndex>9||saved.classIndex!==undefined&&(!Number.isInteger(saved.classIndex)||saved.classIndex<0||saved.classIndex>2)||typeof saved.referenceRevealed!=='boolean')return false;
 session.selectAttempt(saved.command);presentation.selectInput(saved.command,saved.viewIndex);
 if(saved.classIndex!==undefined)presentation.selectClass('tomato-score:'+saved.command,saved.classIndex);
 presentation.setReveal(saved.imageId+':'+saved.sha256,saved.referenceRevealed);return true;
}
