import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const api=()=>import('../presentation-trail.mjs');
test('six immutable stops match the final deck route and keep correction, measured branches and regression',async()=>{
 const {PRESENTATION_STOPS,stopAt,adjacentStop}=await api();
 assert.deepEqual(PRESENTATION_STOPS.map(stop=>stop.id),['tomato-whole','tomato-crop','flowers-correction','flowers-branches','flowers-regression','flowers-study']);
 assert.deepEqual(PRESENTATION_STOPS.map(stop=>stop.time),['0:00–0:45','0:45–1:30','1:30–2:15','2:15–3:30','3:30–4:15','4:15–5:00']);
 assert.equal(stopAt(0).view,0);assert.equal(stopAt(1).view,2);
 assert.equal(stopAt(2).caseId,'flowers-74');assert.equal(stopAt(3).caseId,'flowers-74');assert.equal(stopAt(4).caseId,'flowers-4');
 assert.match(stopAt(2).notes,/19–21.*29–31.*41/);assert.match(stopAt(3).notes,/8–15.*41/);
 assert.equal(stopAt(5).caseId,'flowers-4');assert.equal(stopAt(5).drawer,'study');
 assert.ok(Object.isFrozen(PRESENTATION_STOPS));for(const stop of PRESENTATION_STOPS){assert.ok(Object.isFrozen(stop));assert.ok(stop.cue&&stop.next&&stop.notes&&stop.title);}
 assert.throws(()=>stopAt(-1));assert.throws(()=>stopAt(6));assert.throws(()=>stopAt('1'));
 assert.equal(adjacentStop(0,-1),0);assert.equal(adjacentStop(5,1),5);assert.equal(adjacentStop(2,-1),1);
});
test('the trail states the real scientific boundaries, not crop diagnoses or confidence rankings',async()=>{
 const {PRESENTATION_STOPS,METHOD_LABELS}=await api(),all=PRESENTATION_STOPS.map(stop=>[stop.title,stop.cue,stop.notes].join(' ')).join(' ');
 assert.deepEqual(METHOD_LABELS,{A:'Ordinary teaching',B:'View-matched teaching'});
 for(const phrase of ['three-category','crop truth is unknown','lower top score','uncalibrated','Whole','Nine details','Together','½ + ½','102 classes','6,149','three separately fitted','86.82','91.21','4.40','not an ensemble','regression'])assert.ok(all.includes(phrase),phrase);
 assert.doesNotMatch(all,/attention map|diagnosis confirmed|countdown|live training/);
 const manifest=readFileSync(new URL('../../../tools/presenter/leaflab_fifty_manifest_20261030.mjs',import.meta.url),'utf8');
 for(const stop of PRESENTATION_STOPS)assert.ok(manifest.includes(stop.time),stop.time);
});
test('one image-operated rail has manual stops, one primary next, speaking notes and full-workbench exploration',async()=>{
 const {renderPresentationTrail}=await api(),html=renderPresentationTrail({index:2});
 assert.equal((html.match(/data-presentation-stop="\d"/g)||[]).length,6);
 assert.equal((html.match(/class="presentation-next"/g)||[]).length,1);
 for(const text of ['Saved evidence','No new inference','Explore','Presenter cue','Previous','data-presentation-action="next"','aria-current="step"'])assert.ok(html.includes(text),text);
 assert.doesNotMatch(html,/data-action="(?:run|compare|native-mode|native-recover)|<img|prediction-score|setTimeout/);
 const failure=renderPresentationTrail({index:1,error:'Missing <receipt>'});
 assert.ok(failure.includes('Missing &lt;receipt&gt;'));assert.ok(failure.includes('data-presentation-action="retry"'));
 assert.ok(!failure.includes('Missing <receipt>'));
});
test('the story groups six stops into explicit Tomato input and Flowers teaching scopes',async()=>{
 const {renderPresentationTrail,PRESENTATION_STOPS}=await api(),html=renderPresentationTrail({index:2});
 assert.equal((html.match(/class="presentation-chapter"/g)||[]).length,2);
 assert.match(html,/Tomato[^<]*change the input/i);assert.match(html,/Flowers[^<]*change the teaching/i);
 assert.match(PRESENTATION_STOPS[2].cue,/Tomato.*input.*Flowers.*teaching/i);
 assert.match(html,/class="presentation-brand"/);assert.doesNotMatch(html,/presentation-kicker/);
});
test('the first saved move is on the photograph instead of a duplicate rail primary',async()=>{
 const {renderPresentationTrail}=await api(),html=renderPresentationTrail({index:0});
 assert.match(html,/Choose a view on the photograph/i);
 assert.doesNotMatch(html,/data-presentation-action="next"/);
 assert.match(renderPresentationTrail({index:1}),/data-presentation-action="next"/);
});
test('optional presenter notes live in the header, not an extra audience-facing row',async()=>{
 const {renderPresentationTrail}=await api(),html=renderPresentationTrail({index:2,notesOpen:true});
 assert.ok(html.indexOf('class="presentation-notes"')<html.indexOf('class="presentation-stops"'));
 assert.match(html,/<summary[^>]*>Presenter notes<\/summary>/);assert.match(html,/1:30–2:15/);
});
