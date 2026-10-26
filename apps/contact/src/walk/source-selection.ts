import type {ResultPresentationStore} from '../result-effects/presentation';
import {reportPaths,sourceCandidates} from './assets';
import pins from './data/pins.json';

export type HeldSourceReport={path:string;binding:string;reportPath:string;open:boolean};
const receiptPath=(path:string)=>/^\/(?:tomato|flowers|research)\/records\//.test(path.split('?')[0]);
export const sourceReportPointer=(path:string)=>'source-reader:active:'+path;
export const sourceReportReturnPointer=(path:string)=>'source-reader:return:'+path;
/** UI identity only; the source library still verifies the actual report bytes. */
export function sourceReportBinding(source:unknown,receiptId:string):string|undefined{
 const hashes=new Set<string>(),queue=[source],seen=new Set<object>();let count=0;
 while(queue.length&&count++<400){const value=queue.shift();
  if(typeof value==='string'&&/^[a-f0-9]{64}$/.test(value))hashes.add(value);
  else if(value&&typeof value==='object'&&!seen.has(value)){seen.add(value);queue.push(...Object.values(value).slice(0,100));}
 }
 const identity=JSON.stringify([receiptId,sourceCandidates(source).sort(),[...hashes].sort()]);
 const binding='source-report:'+pins.reports.sha256+':'+identity;
 return binding.length<=512&&!/[\u0000-\u001f\u007f]/.test(binding)?binding:undefined;
}
export function captureSourceReportSelection(presentation:ResultPresentationStore,path:string):{sourceReport?:HeldSourceReport}{
 if(!receiptPath(path))return {};
 const refs=presentation.getSnapshot().references,binding=refs[sourceReportPointer(path)],reportPath=binding?refs[binding]:undefined;
 if(!binding||!reportPath||!reportPaths.includes(reportPath))return {};
 return {sourceReport:{path,binding,reportPath,open:presentation.isPanelOpen(binding,'reports')}};
}
export function restoreSourceReportSelection(presentation:ResultPresentationStore,hold:{sourceReport?:HeldSourceReport}):boolean{
 const saved=hold.sourceReport;if(!saved)return true;
 if(!receiptPath(saved.path)||!reportPaths.includes(saved.reportPath)||typeof saved.open!=='boolean'
   ||presentation.getSnapshot().references[sourceReportPointer(saved.path)]!==saved.binding)return false;
 presentation.selectReference(saved.binding,saved.reportPath);presentation.setPanel(saved.binding,'reports',saved.open);
 presentation.selectReference(sourceReportReturnPointer(saved.path),saved.binding);return true;
}
