/* Product navigation only. No inference, score changes or native-client ownership. */
export const WORKBENCH_TOOLS=Object.freeze([
 {id:'crop',workspace:'tomato',label:'Crop comparison',kind:'image'},
 {id:'surroundings',workspace:'tomato',label:'Background',kind:'evidence',path:'/tomato/light-table?tool=surroundings'},
 {id:'microscope',workspace:'tomato',label:'Decision lab',kind:'evidence',path:'/tomato/light-table?tool=microscope'},
 {id:'tomato-outcomes',workspace:'tomato',label:'Model comparison',kind:'evidence',path:'/tomato/chapters/application-comparison/outcomes'},
 {id:'public-check',workspace:'tomato',label:'All 10 public photos',kind:'evidence',path:'/tomato/public-check'},
 {id:'compare',workspace:'flowers',label:'Compare students',kind:'image'},
 {id:'branches',workspace:'flowers',label:'Pull apart',kind:'image'},
 {id:'class-map',workspace:'flowers',label:'All 102 classes',kind:'evidence',path:'/tomato/light-table?tool=flowers'},
 {id:'teaching',workspace:'flowers',label:'Teaching method',kind:'evidence',path:'/tomato/light-table?tool=teaching'},
 {id:'fixed',workspace:'flowers',label:'Study & control',kind:'evidence',path:'/flowers/phases/fixed'},
 {id:'adaptive',workspace:'flowers',label:'Adaptive',kind:'evidence',path:'/flowers/phases/adaptive'},
 {id:'bridge',workspace:'flowers',label:'Bridge',kind:'evidence',path:'/flowers/supplement'},
 {id:'atlas',workspace:'research',label:'All retained studies',kind:'evidence',path:'/research'},
 {id:'method',workspace:'research',label:'Model & methods',kind:'evidence',path:'/flowers/method'},
 {id:'cases',workspace:'research',label:'Saved casebook',kind:'evidence',path:'/flowers/cases'},
]);
const byId=id=>WORKBENCH_TOOLS.find(tool=>tool.id===id);
export function evidenceRoute(path){
 if(typeof path!=='string'||path.length>1800||!path.startsWith('/')||/[\\#\x00-\x20]/.test(path)||path.startsWith('//'))return null;
 let decoded;try{decoded=decodeURIComponent(path);}catch{return null;}
 if(/[\\#\x00-\x1f]/.test(decoded)||decoded.includes('..')||decoded.includes('://'))return null;
 const [route,search='']=path.split('?');const query=new URLSearchParams(search);
 if([...query.keys()].some(key=>/token|auth|command|endpoint|origin|redirect/i.test(key)))return null;
 if(route==='/research')return path;
 if(/^\/(tomato|flowers)\/light-table$/.test(route))return ['surroundings','microscope','teaching','flowers'].includes(query.get('tool'))?path:null;
 if(/^\/(tomato|flowers)\/(archive|method|cases)$/.test(route))return path;
 if(/^\/(tomato|flowers|research)\/records\/[^/]+$/.test(route))return path;
 if(/^\/(tomato|flowers|research)\/stages\/[a-z][a-z0-9_]{0,79}$/.test(route))return path;
 if(/^\/flowers\/cases\/[a-zA-Z0-9_-]{1,128}$/.test(route))return path;
 if(/^\/record\/[^/]+$/.test(route))return path;
 if(['/tomato/context-trial','/tomato/public-check','/tomato/claim-test','/tomato/chapters/application-comparison','/tomato/chapters/application-comparison/outcomes','/flowers/phases/fixed','/flowers/phases/adaptive','/flowers/supplement','/flowers/foundations'].includes(route))return path;
 return null;
}
// The retained router can add defaults and reorder selectors. A requested
// selector must still match, so a late acknowledgement cannot replace it.
export function sameEvidenceDestination(requested,actual){
 if(!evidenceRoute(requested)||!evidenceRoute(actual))return false;
 const [a,qa='']=requested.split('?'),[b,qb='']=actual.split('?');
 if(a!==b)return false;const actualQuery=new URLSearchParams(qb);
 return [...new URLSearchParams(qa)].every(([key,value])=>actualQuery.get(key)===value);
}
export function evidenceScope(path){
 if(!evidenceRoute(path))return 'research';
 if(path.includes('/light-table?'))return ['flowers','teaching'].includes(new URLSearchParams(path.split('?')[1]).get('tool'))?'flowers':'tomato';
 return path.startsWith('/tomato/')?'tomato':path.startsWith('/flowers/')?'flowers':'research';
}
export class WorkbenchNavigation{
 constructor(){this.workspace='tomato';this.tools={tomato:'crop',flowers:'compare',research:'atlas'};this.paths={};this.imageTool='crop';this.current=byId('crop');}
 select(id){const base=byId(id);if(!base)throw new Error('Unknown workbench tool');const tool=this.paths[id]?{...base,path:this.paths[id]}:base;this.workspace=tool.workspace;this.tools[tool.workspace]=id;this.current=tool;if(tool.kind==='image')this.imageTool=id;return tool;}
 switchWorkspace(workspace){if(!Object.hasOwn(this.tools,workspace))throw new Error('Unknown workspace');return this.select(this.tools[workspace]);}
 open(path){if(!evidenceRoute(path))return false;const matching=WORKBENCH_TOOLS.find(tool=>tool.path&&sameEvidenceDestination(tool.path,path));if(matching){this.paths[matching.id]=path;return this.select(matching.id);}this.workspace=evidenceScope(path);this.current={id:'evidence-detail',workspace:this.workspace,label:'Evidence detail',kind:'evidence',path};return this.current;}
 returnToImage(){return this.select(this.imageTool);}
 get evidenceOpen(){return this.current.kind==='evidence';}
}
export function acceptEvidenceMessage(event,frameWindow,origin){
 if(!frameWindow||event.source!==frameWindow||event.origin!==origin)return null;
 const data=event.data;if(!data||typeof data!=='object')return null;
 if(data.type==='leaflab:evidence-return')return {type:data.type};
 if(['leaflab:evidence-ready','leaflab:evidence-route'].includes(data.type)&&evidenceRoute(data.path))return {type:data.type,path:data.path};
 return null;
}
export function renderWorkbenchTabs(nav){
 return ['tomato','flowers','research'].map((name,i)=>`<button class="task-tab" role="tab" data-workspace="${name}" data-task="${name}" data-action="workspace" data-value="${name}" data-focus="workspace-${name}" aria-selected="${nav.workspace===name}" tabindex="${nav.workspace===name?0:-1}" aria-controls="${nav.evidenceOpen?'evidence-workspace':'workspace'}"><span class="journey-number" aria-hidden="true">0${i+1}</span>${name[0].toUpperCase()+name.slice(1)}</button>`).join('');
}
export function renderWorkbenchTools(nav){
 return `<nav class="workbench-tools" id="workbench-tools" aria-label="${nav.workspace} tools"><div class="workbench-tool-list">${WORKBENCH_TOOLS.filter(tool=>tool.workspace===nav.workspace).map(tool=>`<button data-action="tool" data-value="${tool.id}" data-focus="tool-${tool.id}" aria-pressed="${nav.current.id===tool.id}">${tool.label}${tool.id==='branches'?'<span class="tool-star" aria-hidden="true">✳</span>':''}</button>`).join('')}${nav.workspace==='research'?'<button data-action="drawer" data-value="negative" data-focus="tool-followups">Control &amp; follow-ups</button>':''}</div><span class="workbench-continuity">${nav.evidenceOpen?'Saved evidence · image work retained':'One workbench · your results stay here'}</span></nav>`;
}
