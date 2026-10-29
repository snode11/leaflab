import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import * as shell from '../src/demo-experience/Shell';
import {StudioConclusion} from '../src/studio/StudioPages';
import * as working from '../src/WorkingStrip';

const source=(path:string)=>readFileSync(new URL('../src/'+path,import.meta.url),'utf8');

test('App owns one persistent experiment session, isolated from LiveSession and without an automatic inference loop',()=>{
 const app=source('App.tsx');
 assert.equal((app.match(/new TomatoExperimentSession\(/g)||[]).length,1);
 assert.match(app,/useSyncExternalStore\(experiment\.subscribe,experiment\.getSnapshot,experiment\.getSnapshot\)/);
 assert.match(app,/kind==='challenge'.*TomatoChallengePage/);
 assert.match(app,/session=\{experiment\}.*externalBusy=\{session\.busy\(\)\|\|fieldGuide\.busy\(\)\}/);
 assert.doesNotMatch(app,/experiment\.(?:run|poll)\(/);
 assert.match(app,/experiment\.check\(\)/);
 assert.match(source('main.tsx'),/experiment-studio\/studio\.css/);
});

test('A known experiment returns to its own work surface, never a legacy live-job URL',()=>{
 assert.equal(typeof (shell as any).knownJobDestination,'function');
 const destination=(shell as any).knownJobDestination;
 assert.equal(destination({task:'tomato',command:'a'.repeat(32),phase:'running',path:'/tomato/challenge?case=T007'}),'/tomato/challenge?case=T007');
 assert.equal(destination({task:'flowers',command:'b'.repeat(32),phase:'running'}),'/flowers/live/jobs/'+'b'.repeat(32));
 const html=renderToStaticMarkup(createElement(shell.EvidenceTableShell,{path:'/flowers/phases/fixed',navigate:()=>{},children:'content',activeJob:{task:'tomato',command:'a'.repeat(32),phase:'running',path:'/tomato/challenge?case=T007'} as any}));
 assert.match(html,/href="#\/tomato\/challenge\?case=T007"/);
 assert.doesNotMatch(html,new RegExp('/tomato/live/jobs/'+'a'.repeat(32)));
});

test('Finish reports held crop responses separately, never as research accuracy or a lifetime counter',()=>{
 const html=renderToStaticMarkup(createElement(StudioConclusion,{navigate:()=>{},envelope:null,session:{fresh:1,retained:0,experiment:{completedInputs:3,regionAttempts:2,failedRequests:0,active:false}} as any}));
 assert.match(html,/3 completed crop-experiment input responses/);
 assert.match(html,/2 region attempts/);
 assert.match(html,/not lifetime execution totals/);
 assert.match(html,/not.*accuracy|not.*recognition accuracy/);
});

test('Both native entry surfaces share a visible busy boundary without mutating the other pending input',()=>{
 const app=source('App.tsx'),live=source('LivePages.tsx');
 assert.match(app,/Bench[^\n]*externalBusy=\{experiment\.busy\(\)\|\|fieldGuide\.busy\(\)\}/);
 assert.match(app,/ReadinessConsole[^\n]*experiment=/);
 assert.match(live,/externalBusy/);assert.match(live,/crop experiment is running/);
});

test('The saved Tomato comparison never claims an empty live input in its working strip',()=>{
 assert.equal(typeof (working as any).tomatoCompareWorking,'function');
 const context=(working as any).tomatoCompareWorking;
 assert.deepEqual(context('/tomato/live',false),{id:'page:/tomato/live',title:'Tomato · Recorded comparison',origin:'saved',task:'tomato',population:'One historical photograph · saved pipeline judgments',selection:'E02 / T013',returnTo:'/tomato/live'});
 assert.equal(context('/tomato/live',true),undefined);
 assert.equal(context('/flowers/live',false),undefined);
 const app=source('App.tsx');
 assert.match(app,/comparisonWorking=tomatoCompareWorking/);
 assert.ok(app.indexOf('else if(comparisonWorking)working=comparisonWorking')<app.indexOf("else if(kind==='live'||viewJob||resultJob)working="));
});
