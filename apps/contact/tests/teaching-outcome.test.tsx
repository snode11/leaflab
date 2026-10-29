import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {FlowersTeachingBody} from '../src/light-table/FlowersTeaching';
import {flowersStudy} from '../src/light-table/flowers-data';

const render=(recipe:'A'|'B',viewIndex=5,extra:Record<string,unknown>={})=>html(FlowersTeachingBody({
 selection:{recipe,viewIndex},onChange(){},onObserve(){},onContinue(){},replay:0,reducedMotion:true,...extra,
}));

test('the teaching page leads with real A/B outcomes, not an unmeasured diagram',()=>{
 const markup=render('A');
 assert.match(markup,/data-teaching-outcome/);
 assert.ok(markup.indexOf('data-teaching-outcome')<markup.indexOf('class="ltt-workspace"'));
 const result=markup.match(/<section[^>]*data-teaching-outcome[\s\S]*?<\/section>/)![0];
 const study=flowersStudy('b-a');
 for(const value of [study.referenceRecall,study.candidateRecall])assert.ok(result.includes(value.toFixed(2)+'%'));
 assert.match(result,/\+4\.40/);assert.match(result,/percentage points/);
 assert.match(result,/mean macro recall/);assert.match(result,/6,149/);assert.match(result,/102 classes/);assert.match(result,/3 fitted seeds/);
 assert.match(result,/1,182 corrections/);assert.match(result,/417 regressions/);
 assert.match(result,/seed.photo outcomes/);assert.match(result,/not.*this photograph/i);
 assert.ok(markup.indexOf('data-teaching-continue')<markup.indexOf('class="ltt-workspace"'));
});

test('recipe and capture choices never change completed whole-study outcomes',()=>{
 const result=(r:'A'|'B',i:number)=>render(r,i).match(/<section[^>]*data-teaching-outcome[\s\S]*?<\/section>/)![0];
 const expected=result('A',0);assert.ok(expected);
 for(const r of ['A','B'] as const)for(let i=0;i<10;i++)assert.equal(result(r,i),expected);
});

test('a presenter can explain the action, result and limit without inventing a per-view score',()=>{
 const markup=render('B');
 assert.match(markup,/What to say/);assert.match(markup,/Same small model/);
 assert.match(markup,/Switch to B/);assert.match(markup,/not.*training/i);
 assert.match(markup,/Inspect.*gains.*losses/i);
 assert.match(markup,/Interval source pending/);
 assert.match(render('A',5,{summaryError:true}),/Interval unavailable/);
});

test('failed interval refresh explicitly labels the prior verified interval and recovery clears the warning',()=>{
 // Generated controlled-view fixture: no source fetch or statistical recalculation.
 const effect={point:4.4,low:3.68,high:5.1,confidence:.9875,corrections:1182,regressions:417,
  source:{path:'generated-prior-interval.json',bytes:1,sha256:'0'.repeat(64)}};
 const failed=render('B',5,{effect,summaryError:true});
 assert.match(failed,/98\.75% interval: \+3\.68 to \+5\.10 pp/);
 assert.match(failed,/Latest source read failed/);
 assert.match(failed,/previously verified interval/);
 assert.match(failed,/role="status"/);
 const recovered=render('B',5,{effect,summaryError:false});
 assert.doesNotMatch(recovered,/Latest source read failed|previously verified interval/);
 assert.match(recovered,/98\.75% interval: \+3\.68 to \+5\.10 pp/);
});
