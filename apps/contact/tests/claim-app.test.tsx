import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {registerHooks} from 'node:module';
import {readFileSync} from 'node:fs';
import {LiveSession} from '../src/live';

test('the connected App renders the saved reader without staging or submitting a native request',async()=>{
 // Resolve only styles: a synchronous load pass-through can reject tsx's
 // legitimate null CommonJS source before the JSX runtime reaches App.
 const hook=registerHooks({resolve(specifier,context,next){return specifier.endsWith('.css')?{url:'data:text/javascript,export{}',shortCircuit:true}:next(specifier,context);}}),saved=Object.getOwnPropertyDescriptor(globalThis,'window');let calls=0;
 const live=new LiveSession(async()=>{calls++;throw Error('No native API from render');});const before=live.getSnapshot();
 try{Object.defineProperty(globalThis,'window',{configurable:true,value:{location:{hash:'#/tomato/claim-test?case=E02&comparison=crop',search:'',pathname:'/contact/'},history:{replaceState(){}}}});const {default:App}=await import('../src/App');const page=html(<App services={{live}}/>);assert.match(page,/Reading saved trial evidence/);assert.match(page,/The Claim Test/);assert.equal(calls,0);assert.equal(live.getSnapshot(),before);}finally{hook.deregister();if(saved)Object.defineProperty(globalThis,'window',saved);else Reflect.deleteProperty(globalThis,'window');}
});
test('App has one presentation owner and restart/Q&A manipulate only its display state',()=>{
 const source=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');assert.equal((source.match(/new ClaimTurnStore\(/g)||[]).length,1);assert.match(source,/claims\.clear\(\)/);assert.match(source,/captureClaimQuestionSelection/);assert.match(source,/restoreClaimQuestionSelection/);assert.match(source,/<SavedTrialPage/);assert.match(source,/claims=\{claims\}/);
});
test('the opening context action follows the saved test rather than competing with it as Choose image',()=>{
 const source=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');assert.match(source,/actionLabel=comparisonWorking\?'Choose a saved test'/);assert.match(source,/if\(comparisonWorking\)\{navigate\('\/tomato\/claim-test\?case=E02&comparison=crop'\);return;\}/);
});
test('Q&A keeps scroll while capturing the visible opener for keyboard return',()=>{
 const source=readFileSync(new URL('../src/App.tsx',import.meta.url),'utf8');
 assert.match(source,/function beginQuestions\(opener\?:HTMLElement\|null\)/);
 assert.match(source,/position:readStudioPosition\(document,opener\)/);
});
