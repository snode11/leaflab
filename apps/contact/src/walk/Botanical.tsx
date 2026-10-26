import {useEffect,useState} from 'react';
export type BotanicalKind='tomato'|'flowers';
const artwork={tomato:()=>import('../assets/walk-tomato.png?inline'),flowers:()=>import('../assets/walk-flowers.png?inline')};
/** Decorative art only. It accepts no specimen, model or result identity. */
export function Botanical({kind,className=''}:{kind:BotanicalKind;className?:string}) {
 const [source,setSource]=useState('');
 useEffect(()=>{let current=true;setSource('');void artwork[kind]().then(value=>{if(current)setSource(value.default);}).catch(()=>{});return()=>{current=false;};},[kind]);
 return <figure className={`walk-botanical walk-botanical-${kind} ${className}`} data-origin="illustration"><div role="img" aria-label={`${kind==='tomato'?'Tomato vine':'Flowers'} botanical illustration; not a model input`} style={source?{backgroundImage:`url("${source}")`}:undefined}/><figcaption>Illustration · not a model input</figcaption></figure>;
}
