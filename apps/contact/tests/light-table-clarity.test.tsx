import test from 'node:test';
import assert from 'node:assert/strict';
import {renderToStaticMarkup} from 'react-dom/server';
import {LightTable} from '../src/light-table/LightTable';
import {LightTableStore} from '../src/light-table/state';

const render=(tool:'microscope'|'teaching'|'flowers'|'surroundings')=>renderToStaticMarkup(<LightTable store={new LightTableStore()} tool={tool} navigate={()=>{}}/>);
test('the visible header explicitly names Tomato and Flowers and identifies the optional check',()=>{
 const html=render('microscope'),header=html.match(/<header class="lt-masthead">[\s\S]*?<\/header>/)![0];
 const nav=header.match(/<nav[\s\S]*?<\/nav>/)![0];
 assert.match(nav,/Inspect/);assert.match(nav,/Teach/);assert.match(nav,/Compare/);assert.match(nav,/Tomato/);assert.match(nav,/Flowers/);
 assert.deepEqual([...nav.matchAll(/data-lt-go="([^"]+)"/g)].map(m=>m[1]),['microscope','teaching','flowers']);
 assert.match(header,/Background check/);assert.match(header,/Optional/);
 assert.match(header,/href="#\/tomato\/light-table\?tool=microscope"/);
 assert.doesNotMatch(header,/The surroundings|The decision|The teaching/);
});
test('the next action explicitly connects Tomato to the Flowers teaching switch and then its saved comparison',()=>{
 const html=render('microscope');
 assert.ok(html.includes('Try the Flowers teaching switch'));
 assert.ok(render('teaching').includes('Inspect the completed A/B study'));
 assert.ok(html.includes('See all 10 public-photo outcomes'));
 assert.ok(html.includes('Selected illustrations, not a representative accuracy sample'));
});
test('Flowers can conclude without requiring the optional background check',()=>{
 assert.ok(render('flowers').includes('Collect your findings'));
 assert.ok(render('surroundings').includes('Return to Flowers'));
});
