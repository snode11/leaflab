import test from 'node:test';
import assert from 'node:assert/strict';
import * as nav from '../src/navigation';

const job='a'.repeat(32),application='/tomato/chapters/application-comparison';
const resolve=(path:string,binding:unknown={})=>(nav as any).resolveRoute(path,binding);
test('neutral home never inherits a task preference or an inference destination',()=>{
  for(const path of ['', '#/', '#/bench', '#/bench?task=invalid','#/evidence?task=all']){
    const value=resolve(path);assert.equal(value.route,'/');assert.equal(value.scope,'all');assert.equal(value.query.size,0);
  }
  assert.equal(resolve('#/bench?task=flowers').route,'/flowers/live');
  assert.equal(resolve('#/bench?task=tomato').route,'/tomato/live');
});
test('study namespaces and Research / Tools destinations replace counterpart mapping',()=>{
  assert.equal(resolve('/tomato').kind,'overview');assert.equal(resolve('/flowers/foundations').chapter,'foundations');
  assert.equal(resolve('/tomato/live?task=flowers').scope,'tomato');assert.equal(resolve('/tomato/live?task=flowers').query.has('task'),false);
  assert.equal(resolve('/tomato/chapters/not-a-chapter').kind,'unavailable');
  assert.equal(resolve('/flowers/phases/third').kind,'unavailable');
  assert.equal(nav.taskSwitchDestination('flowers','/compare/tomato',new URLSearchParams(),'/flowers/cases/correction'),'/flowers');
});
test('Tomato aliases have explicit lens/outcome precedence and canonical selectors',()=>{
  assert.equal(resolve('/evidence/tomato?view=classes').route,application);assert.equal(resolve('/evidence/tomato?view=classes').query.get('lens'),'disease');
  const paired=resolve('/evidence/tomato?view=paired&lens=source&outcome=compact_only_correct');
  assert.equal(paired.route,application+'/outcomes');assert.equal(paired.query.get('outcome'),'compact-only');assert.equal(paired.query.has('lens'),false);
  assert.equal(resolve('/evidence/tomato?lens=source&view=classes').query.get('lens'),'source');
  assert.equal(resolve('/compare/tomato?outcome=surprise').query.get('outcome'),'all');
});
test('legacy Method defaults are preserved while new Tomato entry defaults deployment',()=>{
  assert.equal(resolve('/method').route,'/flowers/method');assert.equal(resolve('/method').query.get('context'),'fixed');
  assert.equal(resolve('/method?context=tomato').query.get('layer'),'training');
  assert.equal(resolve('/tomato/method').query.get('layer'),'deployment');
  assert.equal(resolve('/method?context=unsupported').route,'/');
});
test('archive aliases retain global/study scopes without transplanting task selectors',()=>{
  assert.equal(resolve('/atlas?task=flowers&q=teacher').route,'/flowers/archive');
  assert.equal(resolve('/atlas?task=flowers&q=teacher').query.has('task'),false);
  assert.equal(resolve('/atlas?task=historical').route,'/research');assert.equal(resolve('/atlas?task=historical').scope,'historical');
  assert.equal(resolve('/tomato/archive?task=flowers').scope,'tomato');
});
test('exact known-job authority corrects study and Tomato inputs without a POST or preference guess',()=>{
  const pending=resolve('/flowers/live/jobs/'+job);assert.equal(pending.kind,'resolving');assert.equal(pending.scope,'unknown');
  assert.equal(resolve('/bench/jobs/'+job,{jobId:'b'.repeat(32),jobTask:'tomato'}).kind,'resolving');
  const value=resolve('/flowers/live/jobs/'+job+'/inputs',{jobId:job,jobTask:'tomato'});
  assert.equal(value.route,'/tomato/live/jobs/'+job);assert.equal(value.kind,'result');assert.match(value.notice,/not supplied/);
  assert.equal(resolve('/bench/jobs/'+job+'/views',{jobId:job,jobTask:'flowers'}).route,'/flowers/live/jobs/'+job+'/inputs');
});
test('stage ownership uses exact admitted source identity, including Historical and wrong-prefix links',()=>{
  assert.equal(resolve('/tomato/stages/flowers_fixed').kind,'resolving');
  assert.equal(resolve('/tomato/stages/flowers_fixed',{recordId:'different',recordTask:'flowers102'}).kind,'resolving');
  assert.equal(resolve('/tomato/stages/flowers_fixed',{recordId:'flowers_fixed',recordTask:'flowers102'}).route,'/flowers/stages/flowers_fixed');
  assert.equal(resolve('/atlas/historical_attempt',{recordId:'historical_attempt',recordTask:'historical'}).route,'/research/stages/historical_attempt');
  assert.equal(resolve('/flowers/stages/future_record',{recordId:'future_record',recordTask:'tomato_three_disease'}).route,'/tomato/stages/future_record');
});
test('receipt namespaces retain exact identity and source-derived scope/return selectors',()=>{
  assert.equal(resolve('/flowers/records/study%3Atomato_case').route,'/tomato/records/study%3Atomato_case');
  assert.equal(resolve('/record/catalog%3Asynthetic').kind,'resolving');
  assert.equal(resolve('/record/catalog%3Asynthetic',{recordId:'catalog:synthetic',recordTask:'historical'}).route,'/research/records/catalog%3Asynthetic');
  assert.equal(resolve('/record/job%3A'+job,{jobId:job,jobTask:'flowers'}).route,'/flowers/records/job%3A'+job);
  const path=nav.receiptContextPath('study:flowers_fixed',new URLSearchParams('metric=macro_recall&contrast=c-d'));
  assert.match(path,/^\/flowers\/phases\/fixed\?/);assert.match(path,/score=macro_recall/);
  assert.equal(nav.receiptContextPath('job:'+job,new URLSearchParams(),'tomato'),'/tomato/live/jobs/'+job);
  assert.equal(nav.receiptContextPath('job:'+job,new URLSearchParams(),'flowers'),'/flowers/live/jobs/'+job+'/inputs');
});
test('canonical resolver is idempotent after authenticated correction',()=>{
  for(const path of ['/evidence/fixed?contrast=c-d','/method','/atlas?task=tomato&q=leaf','/evidence/tomato?view=sources']){
    const a=resolve(path),b=resolve(a.path);assert.equal(b.path,a.path);assert.equal(b.kind,a.kind);
  }
});

test('adaptive workbench selections survive its page and exact study receipt only',()=>{
  const bench='bench_mode=paired&bench_metric=accuracy&bench_seed=29&bench_arm=C';
  for(const route of ['/flowers/phases/adaptive','/evidence/adaptive','/flowers/records/study%3Aflowers_adaptive']){
    const value=resolve(route+'?gate=recognition&'+bench);
    assert.equal(value.scope,'flowers');
    for(const [key,expected] of new URLSearchParams(bench))assert.equal(value.query.get(key),expected,route+' '+key);
    assert.equal(resolve(value.path).path,value.path);
  }
  for(const route of ['/flowers/phases/fixed','/flowers/records/study%3Aflowers_fixed','/tomato/live']){
    const value=resolve(route+'?'+bench);
    for(const key of new URLSearchParams(bench).keys())assert.equal(value.query.has(key),false,route+' '+key);
  }
});
