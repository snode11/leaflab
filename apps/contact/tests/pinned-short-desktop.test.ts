import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

test('short wide desktop keeps a compact masthead without restoring a clipped fixed-height frame',()=>{
 const css=readFileSync(new URL('../src/walk/walk-shell.css',import.meta.url),'utf8');
 const start=css.indexOf('@media(min-width:1181px) and (max-height:699px)');
 assert.ok(start>=0,'short wide window needs its own header override, not the phone stack');
 const override=css.slice(start);
 assert.match(override,/\.walk-masthead\{[^}]*grid-template-columns:minmax\(230px,1fr\) auto minmax\(280px,1fr\)/);
 assert.match(override,/\.walk-primary\{[^}]*grid-row:auto;grid-column:auto/);
 assert.match(override,/\.walk-orientation\{[^}]*flex-basis:auto/);
 assert.ok(!override.includes('height:100dvh'),'document must keep normal short-window flow');
 assert.match(css,/@media\(max-width:760px\),\(max-height:699px\)\{[\s\S]*?height:auto;min-height:100dvh;overflow:visible/);
});
