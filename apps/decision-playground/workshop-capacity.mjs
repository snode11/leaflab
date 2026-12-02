// Null is not a guessed allowance: only this explicit native policy removes it.
export const unlimitedRuns=server=>server?.run_policy==='local_unlimited'&&server.limit===null&&server.remaining===null;
export function canRunInputs(server,cost){
 return Number.isSafeInteger(cost)&&cost>=0&&(cost===0||unlimitedRuns(server)||
  (Number.isSafeInteger(server?.remaining)&&server.remaining>=cost));
}
export const capacityLabel=server=>unlimitedRuns(server)?'No cumulative run cap':`${server?.remaining??'—'} inputs remaining`;
