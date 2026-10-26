import assert from 'node:assert/strict';
import test from 'node:test';
import {sameWalkScene,studioNext,walkVisitKey} from '../src/studio/structure';

const comparison=(contrast:string)=>'/flowers/phases/fixed?population=canonical&contrast='+contrast+'&mode=effects&score=macro_recall&seed=mean&scale=overview';

test('all four teaching radio choices stay in the same instrument scene, including C-D',()=>{
 for(const from of ['b-a','c-a','c-b','c-d'])for(const to of ['b-a','c-a','c-b','c-d']){
  assert.equal(walkVisitKey(comparison(to)),'fixed');
  assert.equal(sameWalkScene(comparison(from),comparison(to)),true);
 }
 assert.equal(walkVisitKey('/flowers/phases/fixed?contrast=c-d'),'fixed');
});

test('the separate control magnifier remains an explicit scene, not a contrast selection',()=>{
 const control='/flowers/phases/fixed?contrast=c-d&mode=control&scale=detail';
 assert.equal(walkVisitKey(control),'control');
 assert.equal(sameWalkScene(comparison('c-d'),control),false);
 assert.match(studioNext(control)!.path,/phases\/adaptive/);
 assert.equal(walkVisitKey(comparison('c-d')+'&case_outcome=regression'),'harms');
});

test('advanced comparison next actions retain the selected contrast and honest all-seed case scope',()=>{
 const original=studioNext('/flowers/phases/fixed')!;
 assert.match(original.path,/case_record=b-a%3A17%3A4/);
 for(const contrast of ['c-a','c-b','c-d'])for(const path of [comparison(contrast),comparison(contrast).replace('&mode=effects','')]){
  const next=studioNext(path)!,query=new URLSearchParams(next.path.split('?')[1]);
  assert.equal(query.get('contrast'),contrast);
  assert.equal(query.get('case_outcome'),'regression');
  assert.equal(query.get('case_seed'),'all');
  assert.equal(query.get('case_page'),'0');
  assert.equal(query.has('case_record'),false);
  assert.equal(query.get('population'),'canonical');
  assert.equal(query.get('score'),'macro_recall');
 }
});
