import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync,mkdtempSync,mkdirSync,writeFileSync,rmSync,realpathSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';

const app=fileURLToPath(new URL('../',import.meta.url));
const read=(path:string)=>readFileSync(join(app,path),'utf8');
function temporary(label:string,run:(root:string)=>void){
 const root=mkdtempSync(join(tmpdir(),label));try{run(root);}finally{rmSync(root,{recursive:true,force:true});}
}
async function helper(){
 assert.ok(existsSync(join(app,'tests/python-fixture.ts')),'the fixture Python selector is missing');
 return import('./python-fixture');
}

test('saved-result tests use the shared Python fixture reader, never a private worktree executable',()=>{
 for(const name of ['claim-flow.test.tsx','claim-test-pages.test.tsx','tomato-review.test.tsx']){
  const code=read('tests/'+name);assert.doesNotMatch(code,/\.worktrees|qwen-paired/);
  assert.match(code,/readTomatoReviewFixture\(root\)/);
 }
});

test('five filesystem fixtures decode file URLs instead of using URL pathname strings',()=>{
 for(const name of ['claim-flow.test.tsx','claim-test-pages.test.tsx','tomato-review.test.tsx','crop-comparison-bench.test.tsx','claim-manifest-output.test.mjs']){
  const code=read('tests/'+name);assert.match(code,/fileURLToPath/);assert.doesNotMatch(code,/\.pathname/);
 }
});

for(const scenario of ['explicit','repository-venv','python3'] as const)test('fixture interpreter selection: '+scenario,async()=>{
 const {resolveFixturePython}=await helper();
 temporary('leaflab python fixture ',root=>{
  const venv=join(root,'.venv','bin','python');
  if(scenario==='repository-venv'){mkdirSync(join(root,'.venv','bin'),{recursive:true});writeFileSync(venv,'#!/bin/sh\nexit 0\n',{mode:0o755});}
  const explicit=join(root,'explicit Python');
  assert.equal(resolveFixturePython(root,scenario==='explicit'?explicit:''),scenario==='explicit'?explicit:scenario==='repository-venv'?venv:'python3');
 });
});

for(const scenario of ['defaults','overrides'] as const)test('generated launcher environment: '+scenario+' without starting the real app',()=>{
 temporary('leaflab launcher café ',root=>{
  const contact=join(root,'apps','contact'),leaflab=join(root,'apps','leaflab'),home=join(root,'generated home');
  mkdirSync(contact,{recursive:true});mkdirSync(leaflab,{recursive:true});mkdirSync(home);
  writeFileSync(join(contact,'Launch CONTACT.command'),read('Launch CONTACT.command'));
  // This generated receiver prints only configuration. It never invokes Python,
  // the application, an evidence reader, a model, browser or native worker.
  writeFileSync(join(leaflab,'Launch LeafLab.command'),'#!/bin/bash\nprintf "%s\\n" "${LEAF_PYTHON:-UNSET}" "$LEAF_WORKSPACE" "$LEAFLAB_CONTACT_BUILD_ROOT"\n');
  mkdirSync(join(root,'.venv','bin'),{recursive:true});writeFileSync(join(root,'.venv','bin','python'),'#!/bin/sh\nexit 0\n',{mode:0o755});
  const custom={python:join(root,'custom Python'),workspace:join(root,'custom workspace'),build:join(root,'custom build')};
  const env={...process.env,HOME:home,LEAF_PYTHON:scenario==='overrides'?custom.python:'',CONTACT_WORKSPACE:scenario==='overrides'?custom.workspace:'',LEAFLAB_CONTACT_BUILD_ROOT:scenario==='overrides'?custom.build:''};
  const lines=execFileSync('/bin/bash',[join(contact,'Launch CONTACT.command')],{env,encoding:'utf8'}).trimEnd().split('\n');
  const canonical=realpathSync(root); // The real launcher intentionally uses pwd -P.
  assert.deepEqual(lines,scenario==='overrides'?[custom.python,custom.workspace,custom.build]:[join(canonical,'.venv','bin','python'),join(home,'.local','share','leaflab','contact-team-demo'),join(canonical,'src','leaflab','web','contact')]);
 });
});

for(const [name,present] of [['leaflab-manifest-portable-',false],['leaflab manifest café ',true]] as const)test('generated isolated manifest tests preserve '+(present?'existing bytes':'canonical absence')+': '+name,()=>{
 temporary(name,root=>{
  const tests=join(root,'apps','contact','tests'),scripts=join(root,'apps','contact','scripts');mkdirSync(tests,{recursive:true});mkdirSync(scripts,{recursive:true});
  writeFileSync(join(tests,'claim-manifest-output.test.mjs'),read('tests/claim-manifest-output.test.mjs'));
  writeFileSync(join(scripts,'write-manifest.mjs'),read('scripts/write-manifest.mjs'));
  const canonical=join(root,'src','leaflab','web','contact','static-manifest.json'),before=present?'Generated canonical manifest sentinel\n':null;
  if(before!==null){mkdirSync(join(root,'src','leaflab','web','contact'),{recursive:true});writeFileSync(canonical,before);}
  assert.equal(existsSync(canonical),present);
  const env:NodeJS.ProcessEnv={...process.env,TMPDIR:root};delete env.NODE_TEST_CONTEXT;
  const output=execFileSync(process.execPath,['--test','--test-reporter=tap',join(tests,'claim-manifest-output.test.mjs')],{stdio:'pipe',env,encoding:'utf8'});
  assert.match(output,/# tests 2\b/,'the child runner must really execute both tests, not inherit the parent test-runner context');
  assert.match(output,/# pass 2\b/);
  assert.equal(existsSync(canonical),present,'isolated tests must preserve existence or absence');
  if(before!==null)assert.equal(readFileSync(canonical,'utf8'),before,'existing generated canonical bytes must remain identical');
 });
});

test('teammate README provisions genuine private evidence first and documents the portable test/launch contract',()=>{
 const text=read('README.md');assert.match(text,/\.\.\/\.\.\/docs\/TEAM_DEMO\.md/);assert.match(text,/LEAF_PYTHON/);assert.match(text,/private saved-evidence pack/);
 assert.doesNotMatch(text,/\/Users\/|Downloads\/|\.worktrees|A074|A082/);
 assert.ok(text.indexOf('private saved-evidence pack')<text.indexOf('\nnpm run build\n'));
 assert.ok(text.indexOf('\nnpm run build\n')<text.indexOf('\nnpm test\n'));
 assert.match(text,/no new inference/i);assert.match(text,/WSL/);
});
