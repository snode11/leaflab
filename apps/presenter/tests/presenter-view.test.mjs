import test from 'node:test';
import assert from 'node:assert/strict';
import {renderLiveImage,renderLiveTomato,renderLiveFlowers} from '../presenter-view.mjs';
const image={name:'generated.jpg',preview:'data:image/jpeg;base64,eA==',sha256:'a'.repeat(64)},candidate={image,width:800,height:400,source:null};
const base={capture:{kind:'original',candidate,photoVersion:1,region:null},envelope:{requestId:'b'.repeat(32)},result:{region:null,input:{mime:'image/jpeg',data_base64:'eA==',sha256:image.sha256,width:800,height:400},demo_result:{prediction:{class_id:0,display_name:'Early blight',probabilities:[.7,.2,.1]}}}};
const crop={capture:{kind:'crop',candidate,photoVersion:1,region:[100,50,300,200]},envelope:{requestId:'c'.repeat(32)},result:{region:[100,50,300,200],input:{mime:'image/png',data_base64:'eQ==',sha256:'d'.repeat(64),width:200,height:150},demo_result:{prediction:{class_id:1,display_name:'Late blight',probabilities:[.1,.8,.1]}}}};
function session(override={}){const tomato={candidate,selectionVersion:1,draft:[150,80,350,230],ready:true,checking:false,reading:false,inputError:null,original:base,crop:null,...override},flowers={candidate,pair:null,ready:true};return {getSnapshot:()=>({tomato,flowers,working:null,pending:null}),canRun:()=>true,isCurrent:(task,kind)=>kind!=='crop'};}
const icon=()=>'',classLabel=i=>['Early blight','Late blight','Leaf mold'][i];
test('draft stays on the unchanged original and exposes explicit native actions and bounded coordinates',()=>{
 const html=renderLiveImage({task:'tomato',session:session(),fallback:{url:'not-used.jpg',width:1,height:1},icon});assert.ok(html.includes(image.preview));assert.ok(html.includes('run-original'));assert.ok(html.includes('run-crop'));assert.ok(html.includes('Draft'));assert.ok(html.includes('no prediction'));for(const name of ['left','top','right','bottom'])assert.ok(html.includes('id="crop-'+name+'"'));assert.ok(html.includes('Crop truth is unknown'));assert.equal(html.includes('not-used.jpg'),false);
});
test('completed crop uses returned bytes, keeps the baseline and shows all3 scores with a previous-draft warning',()=>{
 const html=renderLiveTomato({session:session({crop}),classLabel,icon});assert.ok(html.includes('data:image/png;base64,eQ=='));assert.ok(html.includes('Pinned whole photograph'));assert.ok(html.includes('Previous completed crop'));for(const score of ['0.7000','0.8000','0.2000','0.1000'])assert.ok(html.includes(score));assert.ok(html.includes('[100, 50, 300, 200]'));assert.ok(html.includes('Crop truth is unknown'));assert.equal(html.includes('Matches source label'),false);
});
test('no completed native output renders no fabricated numeric prediction or saved success',()=>{
 const html=renderLiveTomato({session:session({original:null,crop:null}),classLabel,icon});assert.ok(html.includes('Run the whole photograph'));assert.equal(html.includes('Early blight'),false);assert.equal(html.includes('0.0000'),false);assert.equal(html.includes('Saved replay'),false);
 const flowers=renderLiveFlowers({session:session(),modelCard:()=>{throw new Error('No pair exists');},icon,studyButton:'STUDY'});assert.ok(flowers.includes('compare'));assert.ok(flowers.includes('actual'));assert.equal(flowers.includes('STUDY'),false);
});

test('actual Flowers raw scores are not presented as comparable confidence or study accuracy',()=>{
 const pair={capture:{candidate},envelope:{requestId:'e'.repeat(32)},result:{models:{A:{},B:{}}}};
 const state={flowers:{candidate,pair,ready:true}};
 const html=renderLiveFlowers({session:{getSnapshot:()=>state,isCurrent:()=>true,canRun:()=>true},modelCard:()=>'<article>Generated model output</article>',icon,studyButton:'STUDY'});
 assert.match(html,/uncalibrated/);assert.match(html,/not comparable confidence or study accuracy/);
 assert.match(html,/class="secondary repeat-compare"[^>]*data-action="compare"/,'Repeating a completed fit must not compete with read-only inspection');
 const changed=renderLiveFlowers({session:{getSnapshot:()=>state,isCurrent:()=>false,canRun:()=>true},modelCard:()=>'<article>Generated model output</article>',icon,studyButton:'STUDY'});
 assert.match(changed,/Compare students · actual CPU run/);
 assert.doesNotMatch(changed,/Run A17 \+ B17 again/);
});
test('unavailable native service offers an explicit saved route, never a fabricated result',()=>{
 const inactive=session({ready:false,original:null,crop:null});
 const tomato=renderLiveTomato({session:inactive,classLabel,icon});
 assert.match(tomato,/Open saved Tomato comparison/);assert.match(tomato,/data-action="replay"/);assert.match(tomato,/not available/);
 assert.doesNotMatch(tomato,/0\.7000|Late blight/);
 const flowers=renderLiveFlowers({session:{getSnapshot:()=>({flowers:{ready:false,pair:null}}),canRun:()=>false},modelCard:()=>{throw new Error('No result');},icon,studyButton:''});
 assert.match(flowers,/Open saved Flowers comparison/);assert.doesNotMatch(flowers,/91\.21/);
});
