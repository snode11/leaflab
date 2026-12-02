import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup as html} from 'react-dom/server';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {validateStudies} from '../src/evidence/data';
import {FlowersResultHeadline,FlowersRecipeResults,FlowersGainSummary,ProjectResultsOpening} from '../src/studies/FlowersResults';
import {TomatoOpening} from '../src/TomatoReview';
import {StudyContent} from '../src/studies/StudyPages';
import {TeachingScene} from '../src/demo-experience/ResearchScenes';
import {StudioConclusion} from '../src/studio/StudioPages';
import {catalogFixture} from './study-fixture';
import {readTomatoReviewFixture} from './python-fixture';

const root=fileURLToPath(new URL('../../../',import.meta.url)),path='docs/finishing/2026-10-20/evidence-register.json',bytes=readFileSync(new URL('../../../'+path,import.meta.url));
const envelope=validateStudies({schema:'leaflab_completed_studies_v1',status:'complete',evidence_kind:'retained',live_inference:false,pooled_leaderboard:false,source:{path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')},register:JSON.parse(bytes.toString())});
const study=envelope.register.studies[1],review=readTomatoReviewFixture(root),navigate=()=>{};
const props=(route:string)=>({route,query:new URLSearchParams(),navigate,onReceipt:()=>{},presentation:true});

test('Headline and all four recipe means are visible without disclosures and retain their saved values',()=>{
 const before=JSON.stringify(envelope),markup=html(<ProjectResultsOpening navigate={navigate} onTomato={()=>{}} envelope={envelope}/>);
 assert.doesNotMatch(markup,/<details|<summary/);
 assert.ok(markup.includes('data-source-version="'+envelope.source.sha256+'"'));
 assert.match(markup,/86\.82/);assert.match(markup,/91\.69/);assert.match(markup,/\+4\.87/);
 for(const arm of ['A','B','C','D'] as const){assert.match(markup,new RegExp('data-achievement-arm="'+arm+'"'));assert.ok(markup.includes('data-value="'+study.populations.canonical.arms[arm].macro_recall.mean*100+'"'));}
 for(const text of ['mean macro recall','6,149','102 classes','3 fitted seeds','not an ensemble','Pairing mechanism remains unresolved'])assert.ok(markup.includes(text),text);
 assert.equal(JSON.stringify(envelope),before);
});

test('Missing headline source never supplies the known result as a fallback',()=>{
 for(const source of [null,undefined]){
  const markup=html(<ProjectResultsOpening navigate={navigate} onTomato={()=>{}} envelope={source}/>);
  assert.match(markup,/data-source-state="(?:loading|unavailable)"/);
  assert.doesNotMatch(markup,/86\.82|91\.69|\+4\.87|data-achievement-arm/);
  assert.match(markup,/Explore Tomato examples/);
 }
});

test('Homepage, Flowers overview and teaching page expose the same admitted result before inspection',()=>{
 const opening=html(<TomatoOpening navigate={navigate} choose={()=>{}} retained={()=>{}} openingExample={false} data={review} studies={envelope}/>);
 const overview=html(<StudyContent {...props('/flowers')} catalog={catalogFixture()} envelope={envelope}/>);
 const teaching=html(<TeachingScene {...props('/flowers/phases/fixed')} envelope={envelope}/>);
 for(const markup of [opening,overview,teaching]){for(const value of ['86.82','91.69','+4.87'])assert.ok(markup.includes(value));assert.match(markup,/<section[^>]*data-achievement-endpoints/);assert.doesNotMatch(markup,/<details[^>]*data-achievement-endpoints/);}
 assert.ok(opening.indexOf('data-flowers-summary')<opening.indexOf('id="tomato-saved-examples"'));
 assert.ok(teaching.indexOf('data-achievement-endpoints')<teaching.indexOf('data-teaching-contrast-choice'));
 assert.ok(teaching.indexOf('data-flowers-gains')<teaching.indexOf('data-teaching-contrast-choice'));
});

test('Contribution controls select only their real saved contrasts without changing evidence',()=>{
 const before=JSON.stringify(study),selected:string[]=[],tree=FlowersGainSummary({study,onSelect:id=>selected.push(id),selected:'c-a'}),buttons:React.ReactElement<any>[]=[];
 function walk(node:React.ReactNode){React.Children.forEach(node,child=>{if(React.isValidElement<{children?:React.ReactNode}>(child)){if(child.type==='button')buttons.push(child);walk(child.props.children);}});}
 walk(tree);assert.deepEqual(buttons.map(b=>b.props['data-result-contrast']),['c-a','b-a','c-b']);
 for(const button of buttons)button.props.onClick();assert.deepEqual(selected,['c-a','b-a','c-b']);assert.equal(JSON.stringify(study),before);
 const markup=html(tree);for(const id of ['C-A','B-A','C-B'] as const)assert.ok(markup.includes((100*study.populations.canonical.contrasts[id].mean_macro_difference).toFixed(2)));
 assert.match(markup,/98\.75%/);assert.match(markup,/interval crosses zero/);
});

test('Result actions open the declared saved comparison and keep the local example action separate',()=>{
 const calls:string[]=[],actions:React.ReactElement<any>[]=[],tree=FlowersResultHeadline({study,navigate:path=>calls.push(path),onTomato:()=>calls.push('examples')});
 function walk(node:React.ReactNode){React.Children.forEach(node,child=>{if(React.isValidElement<{children?:React.ReactNode}>(child)){if(child.type==='button')actions.push(child);walk(child.props.children);}});}
 walk(tree);for(const action of actions)action.props.onClick();assert.deepEqual(calls,['/flowers/phases/fixed?contrast=c-a','examples']);
 assert.doesNotMatch(html(<FlowersRecipeResults study={study}/>),/test accuracy|calibrated confidence/);
});

test('Conclusion keeps quantitative claims outside its optional evidence disclosures',()=>{
 const markup=html(<StudioConclusion navigate={navigate} envelope={envelope} tomatoReview={review}/>);
 const results=[...markup.matchAll(/<p class="claim-finding-result">([\s\S]*?)<\/p>/g)].map(m=>m[1]);
 assert.equal(results.length,3);assert.match(results[0],/86\.82.*91\.69.*4\.87/);assert.match(results[1],/crosses zero/);assert.match(results[2],/5\/10.*4\/7/);
 const missing=html(<StudioConclusion navigate={navigate} envelope={envelope} tomatoReview={null}/>);assert.doesNotMatch(missing.match(/data-claim-finding="tomato"[\s\S]*?<\/section>/)?.[0]||'',/5\/10/);
});

test('Canonical headline is not borrowed by sensitivity, single-seed, score or case views',()=>{
 for(const query of ['population=exact','population=candidate','seed=17','score=accuracy','mode=scores','mode=control&contrast=c-d','case_outcome=regression']){
  const markup=html(<TeachingScene {...props('/flowers/phases/fixed')} query={new URLSearchParams(query)} envelope={envelope}/>);
  assert.doesNotMatch(markup,/data-flowers-summary/,query);
 }
});
