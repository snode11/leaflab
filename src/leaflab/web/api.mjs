export function createClient(fetcher=fetch) {
  return async function api(path,{method='GET',body}={}) {
    if(!path.startsWith('/api/') || path.includes('://')) throw new Error('Only local application routes are allowed.');
    let response;
    try { response=await fetcher(path,{method,credentials:'same-origin',headers:{'Content-Type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)})}); }
    catch { throw new Error('Connection lost. Reopen LeafLab to check saved cases and interrupted jobs; this tab cannot confirm their state.'); }
    let result;
    try { result=await response.json(); } catch { throw new Error('The local application returned an unreadable response. Reopen LeafLab.'); }
    if(!response.ok) throw Object.assign(new Error(typeof result.error==='string'?result.error:(result.error?.message || result.message || 'The request could not be completed ('+response.status+').')),{status:response.status});
    return result;
  };
}
export async function uploadBackup(file,fetcher=fetch) {
  if(!file || !Number.isSafeInteger(file.size) || file.size<=0 || file.size>2*1024**3) throw new Error('Choose a nonempty LeafLab ZIP backup up to 2 GiB; available workspace capacity must also permit it.');
  let response;
  try {response=await fetcher('/api/backups/import',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/octet-stream'},body:file});}
  catch {throw new Error('Backup upload was interrupted. Reopen LeafLab and inspect Storage before retrying.');}
  let result;
  try{result=await response.json();}catch{throw new Error('The local application could not confirm this backup upload.');}
  if(!response.ok)throw new Error(typeof result.error==='string'?result.error:(result.message||'Backup could not be verified.'));
  return result;
}
