/** Non-quantitative optical ornaments transcribed from the approved concepts.
 * No points, bands or marks are scientific values. Actual data lives in the
 * separately labelled instruments; decorative SVGs are hidden from AT.
 */
const ink='var(--ink, #201b24)',lilac='var(--selection, #b8a4e0)',red='var(--action, #f04a32)';
export function QuestionMotif({kind}:{kind:'fixed'|'adaptive'|'bridge'|'tomato'}){
 return <svg className="contact-question-motif" viewBox="0 0 360 130" aria-hidden="true" focusable="false" style={{width:'100%',height:'auto',display:'block'}}>
 {kind==='fixed'?<>{[28,54,80,106].map((y,i)=><g key={y}><rect x={90-i*12} y={y-13} width={85+i*14} height="25" fill={lilac} opacity={.8-i*.12}/><rect x={175+i*2} y={y-13} width="55" height="25" fill={lilac} opacity=".2"/><path d={`M16 ${y}H344`} stroke={ink} strokeWidth="1.5"/></g>)}</>:kind==='adaptive'?<>{[20,106,192,278].map((x,i)=><g key={x} fill="none" stroke={i===1||i===2?red:ink} strokeWidth="1.5"><path d={`M${x+28} 20H${x}V110H${x+28}`}/><path d={`M${x+44} 20H${x+70}V110H${x+44}`}/></g>)}</>:kind==='bridge'?<><path d="M90 18H266L222 92H46Z" fill="none" stroke={ink} strokeWidth="1.5"/><path d="M156 45H332L288 119H112Z" fill={lilac} opacity=".6"/><path d="M156 45H332L288 119H112Z" fill="none" stroke={lilac} strokeWidth="2"/></>:<><path d="M180 10V120" stroke={ink}/>{Array.from({length:16},(_,i)=><g key={i} strokeWidth="2"><path d={`M${16+i*9} ${16+i*2.2}V${114-i*2.2}`} stroke={lilac}/><path d={`M${207+i*9} ${50-i*2.2}V${80+i*2.2}`} stroke={red} strokeDasharray="4 3"/></g>)}</>}
 </svg>;
}
export function GateMotif({kind}:{kind:'measurement'|'selection'|'recognition'|'cost'}){
 return <svg className="contact-gate-motif" viewBox="0 0 260 150" aria-hidden="true" focusable="false" style={{width:'100%',height:'150px',display:'block'}}>
 <path d="M194 16V134" stroke={ink} strokeDasharray="5 5" opacity=".65"/><path d="M60 75H225" stroke={ink} strokeWidth="1"/><circle cx="225" cy="75" r="3.5" fill={ink}/>
 {kind==='measurement'||kind==='selection'?<><circle cx={kind==='measurement'?121:84} cy="75" r="43" fill={lilac} opacity=".28"/><circle cx={kind==='measurement'?86:123} cy="75" r="42" fill="none" stroke={ink}/><path d={`M${kind==='measurement'?137:122} 15V135`} stroke={ink} strokeWidth="3"/><circle cx="26" cy="75" r="6" fill={lilac}/></>:kind==='recognition'?<><rect x="40" y="49" width="72" height="51" fill={lilac} opacity=".7"/><rect x="129" y="54" width="40" height="42" fill={ink} opacity=".7"/><path d="M144 18V132M144 37H75V113H144" fill="none" stroke={ink} strokeWidth="2"/></>:<>{[1,.72,.44].map((scale,i)=><path key={scale} d="M120 25L187 75L120 125L53 75Z" fill={i===2?ink:lilac} opacity={i===2?.85:.25} transform={`translate(${120*(1-scale)} ${75*(1-scale)}) scale(${scale})`}/>)}<path d="M166 15V135" stroke={ink} strokeWidth="2"/></>}
 </svg>;
}
