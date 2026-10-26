import {useState} from 'react';
export function requestTextDownload(text:string,name:string,type='text/plain;charset=utf-8') {
 const href=URL.createObjectURL(new Blob([text],{type}));
 try{const link=document.createElement('a');link.href=href;link.download=name;link.click();}
 finally{setTimeout(()=>URL.revokeObjectURL(href),1000);}
}
export function ExportPanel({text,name,label='Download exact text',scope}:{text:string;name:string;label?:string;scope:string}) {
 const [notice,setNotice]=useState(''),[manual,setManual]=useState(false);
 function download(){try{requestTextDownload(text,name);setNotice('Download requested. The browser controls where the file is saved.');}catch{setManual(true);setNotice('Download unavailable. The exact text is available below; retrying does not change the source.');}}
 return <div className="walk-export-panel"><p>{scope}</p><div className="button-row"><button onClick={download}>{label} ↗</button><button aria-expanded={manual} onClick={()=>setManual(x=>!x)}>{manual?'Hide selectable text':'Show selectable exact text'}</button></div>{notice&&<p role="status">{notice}</p>}{manual&&<label>Exact export text<textarea readOnly value={text} aria-label="Selectable exact export text" rows={10}/></label>}</div>;
}
