import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,readFile,rm,symlink} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const script=fileURLToPath(new URL('../scripts/write-manifest.mjs',import.meta.url));
async function snapshot(path){
 try{return await readFile(path);}catch(error){if(error.code==='ENOENT')return null;throw error;}
}
test('an isolated manifest target leaves the active canonical build untouched',async()=>{
 const directory=await mkdtemp(join(tmpdir(),'leaflab-claim-manifest-'));
 const canonical=new URL('../../../src/leaflab/web/contact/static-manifest.json',import.meta.url);
 try{const before=await snapshot(canonical);await writeFile(join(directory,'index.html'),'<html>Isolated generated fixture</html>');execFileSync(process.execPath,[script,'--root',directory]);const manifest=JSON.parse(await readFile(join(directory,'static-manifest.json'),'utf8'));assert.equal(manifest.assets.length,1);assert.equal(manifest.assets[0].path,'index.html');assert.deepEqual(await snapshot(canonical),before);}finally{await rm(directory,{recursive:true});}
});
test('an isolated manifest target refuses a symlink root and relative or malformed arguments',async()=>{
 const directory=await mkdtemp(join(tmpdir(),'leaflab-claim-root-'));
 try{await symlink(directory,join(directory,'alias'));for(const args of [['--root','relative'],['--other',directory],['--root',join(directory,'alias')]])assert.throws(()=>execFileSync(process.execPath,[script,...args],{stdio:'pipe'}));}finally{await rm(directory,{recursive:true});}
});
