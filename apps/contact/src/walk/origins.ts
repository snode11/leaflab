import type {Attempt} from '../live';
export function attemptOrigin(attempt?:Pick<Attempt,'recovered'|'presentationOrigin'>) {
 return attempt?.presentationOrigin==='retained'?'Retained example · recorded result':attempt?.recovered?'Saved run':'Fresh run';
}
export function recordedTiming(attempt?:Pick<Attempt,'presentationOrigin'>) {return attempt?.presentationOrigin==='retained'?'recorded total':'total';}
