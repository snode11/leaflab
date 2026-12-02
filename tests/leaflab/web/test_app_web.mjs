import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync, readFileSync} from 'node:fs';
const url = new URL('../../../src/leaflab/web/view.mjs', import.meta.url);
test('the offline view module exists', () => assert.ok(existsSync(url)));
const v = existsSync(url) ? await import(url) : {};
test('human text is escaped, never executable markup', () => {
  assert.equal(v.escape?.('<img onerror="x">&\''), '&lt;img onerror=&quot;x&quot;&gt;&amp;&#39;');
});
test('uncalibrated scores remain three ordered values and missing output is not healthy', () => {
  assert.deepEqual(v.scoreRows?.({labels:['early_blight','late_blight','leaf_mold'],probabilities:[.1,.7,.2]}), [
    {label:'Early blight',value:.1},{label:'Late blight',value:.7},{label:'Leaf mold',value:.2}]);
  assert.deepEqual(v.scoreRows?.({error:'invalid_image'}), []);
  assert.equal(v.label?.(null), 'No prediction');
});
test('selected images must retain originals and duplicates collapse', () => {
  assert.deepEqual(v.analysisSelection?.([{id:'a',retained_original:true},{id:'b',retained_original:false}], ['a','a','b']), ['a']);
});
test('metadata-only imports never request a preview that was not retained', () => {
  assert.match(v.photoMarkup?.({id:'abc',retained_original:false},0)??'',/No image retained/);
  assert.doesNotMatch(v.photoMarkup?.({id:'abc',retained_original:false},0)??'',/<img/);
  assert.match(v.photoMarkup?.({id:'abc',retained_original:true},0)??'',/\/api\/images\/abc\/preview/);
});
test('file preflight bounds count bytes and formats with actionable errors', () => {
  assert.equal(v.validateFiles?.([{name:'leaf.PNG',size:100}]), null);
  assert.match(v.validateFiles?.([{name:'photo.heic',size:100}]) ?? '', /JPEG/);
  assert.match(v.validateFiles?.([{name:'leaf.png',size:8*1024**2+1}]) ?? '', /8 MiB/);
  assert.match(v.validateFiles?.(Array(201).fill({name:'leaf.png',size:1})) ?? '', /200/);
});
test('job progress includes failures and cancellation without claiming success', () => {
  assert.deepEqual(v.jobProgress?.({items:[{status:'completed'},{status:'failed'},{status:'queued'}]}), {done:2,total:3,percent:67});
  assert.equal(v.canResume?.('interrupted'),true);
  assert.equal(v.canResume?.('running'),false);
  assert.equal(v.canResume?.('completed_with_errors'),false);
  assert.equal(v.canResume?.('cancelled'),false);
});
test('offline entry supplies persistent landmarks and no CDN dependencies', () => {
  const htmlurl = new URL('../../../src/leaflab/web/index.html', import.meta.url);
  assert.ok(existsSync(htmlurl));
  const html=readFileSync(htmlurl,'utf8');
  assert.match(html,/id="main"/); assert.match(html,/role="status"/);
  assert.doesNotMatch(html,/(?:src|href)=["']https?:/);
});
test('workflow confirmations use the accessible application dialog, not blocking browser dialogs',()=>{
  const app=readFileSync(new URL('../../../src/leaflab/web/app.mjs',import.meta.url),'utf8');
  assert.doesNotMatch(app,/\bconfirm\(/);
  assert.match(app,/id="confirm-form"/);
});
test('controller failure gives recovery guidance without hiding saved cases',()=>{
  assert.equal(v.controllerWarning?.({controller_error:null}),'');
  assert.match(v.controllerWarning?.({controller_error:'controller_failure'})??'',/reopen.*explicitly resume/i);
});
